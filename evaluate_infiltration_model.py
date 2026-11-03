import datetime as dt
from pathlib import Path

import streamlit as st
from style import page_header, placeholder_content
import db
import gru_common as gru
from i18n import t

page_header(
    t("Evaluasi Model Infiltrasi"),
)

st.caption(t(
    "Pilih model GRU yang akan diuji, lalu pilih kecamatan sebagai data uji. Data uji diambil dari deret waktu "
    "hasil klasifikasi tutupan lahan yang tersimpan di database; nilai aktual yang dibandingkan adalah S "
    "(Potential Maximum Retention, mm) tiap periode. Evaluasi model SVM dilakukan di modul Evaluasi Model Klasifikasi."
))

EVAL_HISTORY_PATH = Path(__file__).resolve().parent / "evaluation_history_gru.csv"
EVAL_HISTORY_COLUMNS = [
    "Waktu", "Model", "Kecamatan", "Jumlah Data", "MAE", "RMSE", "MAPE (%)", "R2", "Durasi (detik)",
]

try:
    models = db.list_models_db(jenis_model="GRU")
    daftar_kec = db.list_kecamatan()
except Exception as e:
    models, daftar_kec = [], []
    st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

# ------------------------------------------------------------
# Input: model (kiri) + data uji (kanan) — sama seperti Evaluate Classification Model
# ------------------------------------------------------------
col1, col2 = st.columns(2)

model_id_terpilih = None
uploaded = None
model_label = None
with col1:
    sumber = st.radio(
        t("Sumber model"), ["Model tersimpan", "Upload file (.joblib)"], format_func=t,
        horizontal=True, key="eval_gru_sumber",
    ) if models else "Upload file (.joblib)"

    if not models:
        st.info(t("Belum ada model GRU tersimpan. Latih model di halaman Latih Model Infiltrasi, atau upload file model."))

    if sumber == "Model tersimpan":
        pilihan = {
            t("{nama}  (ID {id}, dilatih {waktu})", nama=m['nama_model'], id=m['model_id'], waktu=str(m['tanggal_dilatih'])[:19]): m
            for m in models
        }
        label = st.selectbox(t("Model GRU terlatih"), options=list(pilihan.keys()), key="eval_gru_pilih")
        model_id_terpilih = pilihan[label]["model_id"]
        model_label = pilihan[label]["nama_model"]
    else:
        uploaded = st.file_uploader(t("Model GRU terlatih (.joblib)"), type=["joblib"], key="eval_gru_upload")
        model_label = uploaded.name if uploaded else None

with col2:
    nama_kec_eval = st.selectbox(
        t("Kecamatan untuk data uji (riwayat klasifikasi dari database)"),
        options=[k["nama_kecamatan"] for k in daftar_kec] if daftar_kec else [],
        key="eval_gru_kecamatan",
    ) if daftar_kec else None
    if not daftar_kec:
        st.info(t("Belum ada data riwayat klasifikasi di database."))

# ------------------------------------------------------------
# Proses evaluasi
# ------------------------------------------------------------
if st.button(t("Evaluasi Model"), type="primary"):
    if sumber == "Model tersimpan" and model_id_terpilih is None:
        st.error(t("Pilih model terlebih dahulu."))
    elif sumber != "Model tersimpan" and uploaded is None:
        st.error(t("Upload file model terlebih dahulu."))
    elif not nama_kec_eval:
        st.error(t("Pilih kecamatan untuk data uji."))
    else:
        try:
            import time
            import numpy as np
            import pandas as pd
            from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

            t0 = time.perf_counter()

            with st.spinner(t("Memuat model...")):
                if model_id_terpilih is not None:
                    bundle_bytes = db.load_model_from_db(model_id_terpilih)
                else:
                    bundle_bytes = uploaded.getvalue()
                loaded = gru.deserialize_bundle(bundle_bytes)

            if not gru.model_tahunan(loaded):
                st.error(t("Model ini dilatih dengan format lama (per citra). Latih ulang model dengan data tahunan terlebih dahulu."))
                st.stop()

            kec = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec_eval)
            hist = db.get_klasifikasi_history(kec["kecamatan_id"])
            X, y, tahun_target = gru.build_sequences(hist, lookback=loaded["lookback"])

            if len(X) == 0:
                st.error(t(
                    "Data historis kecamatan ini tidak cukup untuk lookback={lookback} (tersedia {n} tahun).",
                    lookback=loaded['lookback'], n=len(gru.rata_tahunan(hist)),
                ))
                st.stop()

            X_s = loaded["x_scaler"].transform(X.reshape(-1, X.shape[-1])).reshape(X.shape)
            pred_s = loaded["model"].predict(X_s, verbose=0).ravel()
            pred = loaded["y_scaler"].inverse_transform(pred_s.reshape(-1, 1)).ravel()

            mae = float(mean_absolute_error(y, pred))
            rmse = float(mean_squared_error(y, pred) ** 0.5)
            r2 = float(r2_score(y, pred)) if len(y) > 1 else float("nan")
            mape = float(np.mean(np.abs((y - pred) / np.where(y == 0, 1e-6, y))) * 100)
            durasi = time.perf_counter() - t0
            waktu = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            st.session_state["eval_gru_result"] = {
                "waktu": waktu, "model": model_label, "kecamatan": nama_kec_eval,
                "n": len(X), "durasi": durasi,
                "mae": mae, "rmse": rmse, "mape": mape, "r2": r2,
                "tahun_target": [str(th) for th in tahun_target],
                "y_actual": [float(v) for v in y], "y_pred": [float(v) for v in pred],
            }

            # Riwayat evaluasi (file CSV lokal, seperti Evaluate Classification Model)
            try:
                baris = pd.DataFrame([{
                    "Waktu": waktu, "Model": model_label, "Kecamatan": nama_kec_eval,
                    "Jumlah Data": len(X), "MAE": round(mae, 3), "RMSE": round(rmse, 3),
                    "MAPE (%)": round(mape, 2), "R2": round(r2, 3) if r2 == r2 else None,
                    "Durasi (detik)": round(durasi, 2),
                }], columns=EVAL_HISTORY_COLUMNS)
                if EVAL_HISTORY_PATH.exists():
                    baris.to_csv(EVAL_HISTORY_PATH, mode="a", header=False, index=False)
                else:
                    baris.to_csv(EVAL_HISTORY_PATH, index=False)
            except Exception:
                pass

            # Catat juga ke tabel Pengujian di database (hanya untuk model dari database)
            if model_id_terpilih is not None:
                try:
                    db.save_pengujian(
                        model_id=model_id_terpilih, accuracy=None, precision=None, recall=None,
                        f1_score=None, jumlah_data=len(X), durasi_detik=durasi,
                        kecamatan_id=kec["kecamatan_id"],
                    )
                except Exception:
                    pass

        except ImportError as e:
            st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install tensorflow scikit-learn pandas numpy"))
        except Exception as e:
            st.error(t("Terjadi kesalahan saat evaluasi: {e}", e=e))

# ------------------------------------------------------------
# Tab hasil / informasi / riwayat
# ------------------------------------------------------------
tab_hasil, tab_info, tab_history = st.tabs([t("Hasil Evaluasi"), t("Informasi Model"), t("Riwayat")])

with tab_hasil:
    if "tahun_target" in st.session_state.get("eval_gru_result", {}):
        import pandas as pd

        r = st.session_state["eval_gru_result"]
        st.success(t(
            "Model '{model}' diuji dengan data kecamatan {kec} ({n} tahun) pada {waktu} — selesai dalam {durasi} detik.",
            model=r['model'], kec=r['kecamatan'], n=r['n'], waktu=r['waktu'], durasi=f"{r['durasi']:.2f}",
        ))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("MAE (mm)", f"{r['mae']:.3f}")
        m2.metric("RMSE (mm)", f"{r['rmse']:.3f}")
        m3.metric("MAPE", f"{r['mape']:.2f}%")
        m4.metric("R²", f"{r['r2']:.3f}" if r["r2"] == r["r2"] else "–")
        if r["n"] < 3:
            st.caption(t("Data uji masih sedikit, sehingga metrik (terutama R²) belum stabil."))

        kol_akt, kol_pred = t("S Aktual (mm)"), t("S Prediksi (mm)")
        df_bandingkan = pd.DataFrame({
            "Tahun": r["tahun_target"],
            kol_akt: r["y_actual"],
            kol_pred: r["y_pred"],
        })

        st.write(t("**Perbandingan S Aktual vs Prediksi**"))
        import altair as alt

        long = df_bandingkan.melt("Tahun", var_name="Jenis", value_name="S (mm)")
        chart = (
            alt.Chart(long)
            .mark_line(point=True)
            .encode(
                x=alt.X("Tahun:O", title=t("Tahun"), axis=alt.Axis(labelAngle=0)),
                y=alt.Y("S (mm):Q", title="S (mm)", scale=alt.Scale(zero=False)),
                color=alt.Color("Jenis:N", title=t("Sumber")),
                tooltip=[alt.Tooltip("Tahun:O", title=t("Tahun")), alt.Tooltip("Jenis:N", title=t("Jenis")), "S (mm):Q"],
            )
            .interactive()
        )
        st.altair_chart(chart, use_container_width=True)

        with st.expander(t("Lihat dalam bentuk tabel")):
            tabel = df_bandingkan.copy()
            tabel[t("Selisih (mm)")] = (tabel[kol_pred] - tabel[kol_akt]).round(4)
            st.dataframe(tabel.rename(columns={"Tahun": t("Tahun")}), hide_index=True, width="stretch")
    else:
        placeholder_content(t("Pilih model dan kecamatan, lalu klik \"Evaluasi Model\" — hasilnya tampil di sini."))

with tab_info:
    _info = None
    try:
        if model_id_terpilih is not None:
            _info = next((m for m in models if m["model_id"] == model_id_terpilih), None)
        elif uploaded is not None:
            _b = gru.deserialize_bundle(uploaded.getvalue())
            _info = {
                "nama_model": uploaded.name,
                "hyperparameter": {"lookback": _b.get("lookback"), "hidden_size": _b.get("hidden_size")},
            }
    except Exception as e:
        st.warning(t("Informasi model tidak bisa dibaca: {e}", e=e))
    if _info is None:
        placeholder_content(t("Pilih model di atas untuk melihat informasinya."))
        gru.render_gru_info(None)
    else:
        st.write(t("**Model:** {nama}", nama=_info.get('nama_model')))
        gru.render_gru_info(_info)

with tab_history:
    import pandas as pd

    if EVAL_HISTORY_PATH.exists():
        riwayat = pd.read_csv(EVAL_HISTORY_PATH)
        if riwayat.empty:
            placeholder_content(t("Belum ada riwayat evaluasi."))
        else:
            st.dataframe(riwayat.sort_values("Waktu", ascending=False).reset_index(drop=True).rename(columns=t), width="stretch")
    else:
        placeholder_content(t("Belum ada riwayat evaluasi."))