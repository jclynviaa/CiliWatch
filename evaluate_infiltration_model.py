import streamlit as st
from style import page_header, placeholder_content
import db
import gru_common as gru

page_header(
    "Evaluate Infiltration Model",
    "Menguji performa model GRU terhadap data riwayat tersimpan, menggunakan MAE, RMSE, MAPE, dan R².",
)

st.caption(
    "Model GRU dievaluasi terhadap deret waktu hasil klasifikasi tutupan lahan satu kecamatan yang tersimpan "
    "di database. Nilai aktual yang dibandingkan adalah S (Potential Maximum Retention, mm) hasil CN komposit "
    "pada tiap periode."
)

tab_eval, tab_history = st.tabs(["Evaluasi", "History"])

with tab_eval:
    try:
        models = db.list_models_db(jenis_model="GRU")
        daftar_kec = db.list_kecamatan()
    except Exception as e:
        models, daftar_kec = [], []
        st.error(f"Tidak dapat terhubung ke database: {e}")

    sumber = st.radio(
        "Sumber model", ["Model tersimpan (database)", "Upload file (.joblib)"],
        horizontal=True, key="eval_gru_sumber",
    ) if models else "Upload file (.joblib)"

    model_id_terpilih = None
    uploaded = None
    if sumber == "Model tersimpan (database)":
        pilihan = {f"{m['nama_model']} (ID {m['model_id']}, dilatih {m['tanggal_dilatih']})": m["model_id"] for m in models}
        label = st.selectbox("Pilih Model GRU", options=list(pilihan.keys()), key="eval_gru_pilih")
        model_id_terpilih = pilihan.get(label)
    else:
        uploaded = st.file_uploader("Upload Model GRU Terlatih (.joblib)", type=["joblib"], key="eval_gru_upload")

    nama_kec_eval = st.selectbox(
        "Kecamatan untuk data uji", options=[k["nama_kecamatan"] for k in daftar_kec] if daftar_kec else [],
        key="eval_gru_kecamatan",
    ) if daftar_kec else None

    if st.button("Evaluasi Model", type="primary"):
        if sumber == "Model tersimpan (database)" and model_id_terpilih is None:
            st.error("Pilih model terlebih dahulu.")
        elif sumber == "Upload file (.joblib)" and uploaded is None:
            st.error("Upload file model terlebih dahulu.")
        elif not nama_kec_eval:
            st.error("Pilih kecamatan untuk data uji.")
        else:
            try:
                import time
                t0 = time.time()

                with st.spinner("Memuat model..."):
                    if model_id_terpilih is not None:
                        bundle_bytes = db.load_model_from_db(model_id_terpilih)
                    else:
                        bundle_bytes = uploaded.read()
                    loaded = gru.deserialize_bundle(bundle_bytes)

                kec = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec_eval)
                hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                X, m, y, tanggal_target = gru.build_sequences(hist, lookback=loaded["lookback"])

                if len(X) == 0:
                    st.error(
                        f"Data historis kecamatan ini tidak cukup untuk lookback={loaded['lookback']} "
                        f"(tersedia {len(hist)} periode)."
                    )
                    st.stop()

                import numpy as np
                from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

                X_s = loaded["x_scaler"].transform(X.reshape(-1, X.shape[-1])).reshape(X.shape)
                pred_s = loaded["model"].predict([X_s, m], verbose=0).ravel()
                pred = loaded["y_scaler"].inverse_transform(pred_s.reshape(-1, 1)).ravel()

                mae = mean_absolute_error(y, pred)
                rmse = mean_squared_error(y, pred) ** 0.5
                r2 = r2_score(y, pred) if len(y) > 1 else float("nan")
                mape = float(np.mean(np.abs((y - pred) / np.where(y == 0, 1e-6, y))) * 100)
                durasi = time.time() - t0

                st.session_state["eval_gru_result"] = {
                    "mae": mae, "rmse": rmse, "mape": mape, "r2": r2, "n": len(X),
                    "kecamatan": nama_kec_eval, "tanggal_target": tanggal_target,
                    "y_actual": y.tolist(), "y_pred": pred.tolist(),
                }

                try:
                    import datetime as dt
                    log = {
                        "Waktu": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Model": f"ID {model_id_terpilih}" if model_id_terpilih else "Upload",
                        "Kecamatan": nama_kec_eval, "Jumlah Data": len(X),
                        "MAE": round(mae, 3), "RMSE": round(rmse, 3),
                        "MAPE": round(mape, 2), "R2": round(r2, 3),
                        "Durasi (detik)": round(durasi, 2),
                    }
                    if model_id_terpilih is not None:
                        db.save_pengujian(
                            model_id=model_id_terpilih, accuracy=None, precision=None, recall=None,
                            f1_score=None, jumlah_data=len(X), durasi_detik=durasi,
                            kecamatan_id=kec["kecamatan_id"],
                        )
                except Exception:
                    pass

            except Exception as e:
                st.error(f"Terjadi kesalahan saat evaluasi: {e}")

    if "eval_gru_result" in st.session_state:
        r = st.session_state["eval_gru_result"]
        st.success(f"Evaluasi selesai — {r['n']} periode di kecamatan {r['kecamatan']}.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("MAE (mm)", f"{r['mae']:.3f}")
        m2.metric("RMSE (mm)", f"{r['rmse']:.3f}")
        m3.metric("MAPE", f"{r['mape']:.2f}%")
        m4.metric("R²", f"{r['r2']:.3f}")

        import pandas as pd
        df_bandingkan = pd.DataFrame({
            "Tanggal": r["tanggal_target"], "S Aktual (mm)": r["y_actual"], "S Prediksi (mm)": r["y_pred"],
        })
        st.dataframe(df_bandingkan, width='stretch')
        st.line_chart(df_bandingkan.set_index("Tanggal"))

with tab_history:
    placeholder_content(
        "Riwayat pengujian model GRU tersimpan di tabel Pengujian pada database (sama seperti Evaluate "
        "Classification Model). Tambahkan tampilan tabel di sini bila dibutuhkan."
    )