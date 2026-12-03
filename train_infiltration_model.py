import datetime as dt
import streamlit as st
from style import page_header, placeholder_content
import db
import gru_common as gru
from i18n import t

page_header(
    t("Latih Model Infiltrasi"),
)

st.caption(t(
    "Hasil klasifikasi tiap citra dirata-ratakan per kecamatan per tahun karena tanggal citra tidak teratur. "
    "Fitur per tahun: persentase Impervious/Half-pervious/Pervious dan CN komposit. Dengan sliding window, "
    "beberapa tahun berturut-turut dipakai untuk memprediksi S (Potential Maximum Retention, mm) tahun berikutnya. "
    "Sekuens dibagi acak menjadi 20% uji (mengikuti Train Ratio), lalu sisanya 80% latih dan 20% validasi."
))

tab_train, tab_history = st.tabs([t("Latih"), t("Riwayat")])

with tab_train:
    try:
        daftar_kec = db.list_kecamatan()
    except Exception as e:
        daftar_kec = []
        st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

    if not daftar_kec:
        placeholder_content(t(
            "Belum ada data riwayat klasifikasi tutupan lahan di database. Jalankan Klasifikasi Tutupan Lahan "
            "dan simpan hasilnya ke database terlebih dahulu sebelum melatih model GRU."
        ))
    else:
        nama_kec_terpilih = st.multiselect(
            t("Kecamatan (gabungkan beberapa kecamatan untuk memperbanyak data sekuens)"),
            options=[k["nama_kecamatan"] for k in daftar_kec],
            default=[k["nama_kecamatan"] for k in daftar_kec],
            key="gru_train_kecamatan",
        )

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            nama_model = st.text_input(t("Nama Model"), value="GRU-v1.0", key="gru_nama_model")
        with c2:
            lookback = st.select_slider(
                t("Panjang sekuens (lookback)"), options=[2, 3, 4, 5, 6], value=gru.LOOKBACK_DEFAULT, key="gru_lookback",
                help=t("Berapa tahun berturut-turut yang dipakai sebagai input untuk memprediksi S tahun berikutnya. "
                       "Makin besar nilainya, makin sedikit sekuens yang bisa dibentuk dari data tahunan."),
            )
        with c3:
            hidden_size = st.select_slider(
                "Hidden size GRU", options=[3, 5, 8, 10, 16, 32], value=3, key="gru_hidden",
                help=t("Jumlah unit memori di lapisan GRU. Terlalu kecil → model kurang mampu menangkap pola; "
                       "terlalu besar → mudah overfitting pada data sedikit. Data latih di sini sedikit, jadi ukuran kecil seperti 3 sudah cukup."),
            )
        with c4:
            epochs = st.select_slider(
                "Epochs", options=[20, 50, 100, 150, 200, 300], value=100, key="gru_epochs",
                help=t("Berapa kali seluruh data latih dilewatkan ke model. Terlalu sedikit → underfitting; "
                       "terlalu banyak → overfitting. Biasanya 100–200 sudah cukup."),
            )

        c5, c6 = st.columns(2)
        with c5:
            train_ratio = st.select_slider(
                "Train Ratio (%)", options=[50, 60, 70, 80], value=80, key="gru_train_ratio",
                help=t("Persentase data untuk melatih model; sisanya jadi data uji. 80:20 adalah pembagian yang umum dipakai."),
            )
        with c6:
            learning_rate = st.select_slider(
                "Learning rate", options=[0.1, 0.01, 0.001, 0.0001], value=0.01, key="gru_lr",
                help=t("Besar langkah pembaruan bobot tiap iterasi. 0,01 dipakai sebagai nilai awal; "
                       "0,1 cenderung tidak stabil, 0,0001 sangat lambat (butuh epochs banyak)."),
            )

        st.caption(t(
            "Nilai yang disarankan sebagai titik awal: lookback 3 · hidden size 3 · epochs 100 · "
            "train ratio 80% · learning rate 0,01. Arahkan kursor ke tanda (?) di tiap parameter untuk penjelasannya."
        ))

        if st.button(t("Latih Model GRU"), type="primary"):
            if not nama_kec_terpilih:
                st.error(t("Pilih minimal satu kecamatan."))
            else:
                try:
                    import numpy as np

                    with st.spinner(t("Mengambil riwayat klasifikasi dari database & menyusun sekuens...")):
                        X_all, y_all = [], []
                        n_periode_per_kec = {}
                        for kec in daftar_kec:
                            if kec["nama_kecamatan"] not in nama_kec_terpilih:
                                continue
                            hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                            n_periode_per_kec[kec["nama_kecamatan"]] = len(gru.rata_tahunan(hist))
                            X, y, _ = gru.build_sequences(hist, lookback=lookback)
                            if len(X) > 0:
                                X_all.append(X)
                                y_all.append(y)

                        if not X_all:
                            st.error(t(
                                "Tidak cukup data untuk membentuk sekuens. Setiap kecamatan butuh lebih dari "
                                "{lookback} tahun berturut-turut. Jumlah tahun saat ini: {n}",
                                lookback=lookback, n=n_periode_per_kec,
                            ))
                            st.stop()

                        X = np.concatenate(X_all, axis=0)
                        y = np.concatenate(y_all, axis=0)

                    with st.spinner(t("Melatih GRU ({epochs} epochs, hidden_size={hidden})...", epochs=epochs, hidden=hidden_size)):
                        model, x_scaler, y_scaler, metrik_train, metrik_val, metrik_test = gru.train_gru(
                            X, y, train_ratio=train_ratio / 100, lookback=lookback,
                            hidden_size=hidden_size, epochs=epochs, learning_rate=learning_rate,
                        )

                    bundle_bytes = gru.serialize_bundle(model, x_scaler, y_scaler, lookback, hidden_size)

                    meta = {
                        "nama_model": nama_model,
                        "metode": "GRU",
                        "lookback": lookback,
                        "hidden_size": hidden_size,
                        "epochs": epochs,
                        "learning_rate": learning_rate,
                        "train_ratio": train_ratio,
                        "kecamatan": nama_kec_terpilih,
                        "metrik_train": metrik_train,
                        "metrik_val": metrik_val,
                        "metrik_test": metrik_test,
                        "waktu": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    }

                    # Simpan ke database (objek biner) — Tabel Model, per ERD Subbab 3.1.8
                    model_id = None
                    try:
                        model_id = db.save_model_to_db(
                            nama_model=nama_model, jenis_model="GRU", file_bytes=bundle_bytes,
                            hyperparameter=gru.sanitize_json({
                                "lookback": lookback, "hidden_size": hidden_size,
                                "epochs": epochs, "learning_rate": learning_rate, "train_ratio": train_ratio,
                            }),
                            metrik_training=gru.sanitize_json({"train": metrik_train, "val": metrik_val, "test": metrik_test}),
                            sumber_dataset=", ".join(nama_kec_terpilih),
                        )
                    except Exception as e:
                        st.warning(t("Gagal menyimpan model ke database ({e}) — model tetap tersedia untuk diunduh di bawah.", e=e))

                    st.session_state["gru_train_result"] = {
                        **meta, "model_id": model_id, "bundle_bytes": bundle_bytes,
                    }

                except ImportError as e:
                    st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install tensorflow scikit-learn numpy sqlalchemy psycopg2-binary"))
                except Exception as e:
                    st.error(t("Terjadi kesalahan saat melatih model: {e}", e=e))

        if "gru_train_result" in st.session_state:
            r = st.session_state["gru_train_result"]
            st.success(
                t("Model '{nama}' terakhir dilatih pada {waktu} (lookback={lookback}, hidden_size={hidden}, epochs={epochs}).",
                  nama=r['nama_model'], waktu=r['waktu'], lookback=r['lookback'], hidden=r['hidden_size'], epochs=r['epochs'])
                + (t(" Tersimpan di database dengan model_id={id}.", id=r['model_id']) if r.get("model_id") else "")
            )

            # 8 kotak metrik dalam satu baris -> kotak & angka dikecilkan supaya angkanya muat utuh
            st.markdown(
                """<style>
                .st-key-metrik_gru [data-testid="stMetric"] { padding: 6px 8px; }
                .st-key-metrik_gru [data-testid="stMetricValue"] { font-size: 1.15rem; }
                .st-key-metrik_gru [data-testid="stMetricLabel"] p { font-size: 0.8rem; }
                </style>""",
                unsafe_allow_html=True,
            )
            col_a, col_b = st.container(key="metrik_gru").columns(2)
            with col_a:
                st.markdown(t("**Metrik Data Latih**"))
                mt = r["metrik_train"]
                if mt:
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("MAE", f"{mt['mae']:.3f}")
                    m2.metric("RMSE", f"{mt['rmse']:.3f}")
                    m3.metric("MAPE", f"{mt['mape']:.2f}%")
                    m4.metric("R²", f"{mt['r2']:.3f}")
            with col_b:
                st.markdown(t("**Metrik Data Uji**"))
                me = r["metrik_test"]
                if me:
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("MAE", f"{me['mae']:.3f}")
                    m2.metric("RMSE", f"{me['rmse']:.3f}")
                    m3.metric("MAPE", f"{me['mape']:.2f}%")
                    m4.metric("R²", f"{me['r2']:.3f}")
                else:
                    st.caption(t("Tidak ada data uji (train ratio 100% atau data terlalu sedikit)."))

            mv = r.get("metrik_val")
            if mv:
                st.caption(t(
                    "Metrik data validasi: MAE {mae}, RMSE {rmse}, R² {r2}. "
                    "Jumlah sekuens: latih {latih}, validasi {val}, uji {uji}.",
                    mae=f"{mv['mae']:.3f}", rmse=f"{mv['rmse']:.3f}", r2=f"{mv['r2']:.3f}",
                    latih=r["metrik_train"]["n"], val=mv["n"], uji=(r["metrik_test"] or {}).get("n", 0),
                ))

            st.download_button(
                t("Download Model (.joblib)"),
                data=r["bundle_bytes"],
                file_name=f"{r['nama_model']}.joblib",
                help=t("Bundel berisi model GRU + scaler. Bisa diunggah di Evaluasi/Prediksi Infiltrasi bila database tidak dipakai."),
            )

with tab_history:
    try:
        models = db.list_models_db(jenis_model="GRU")
    except Exception as e:
        models = []
        st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

    def _safe_round(val, nd=3):
        return round(val, nd) if isinstance(val, (int, float)) else None

    if models:
        import pandas as pd
        rows = []
        for m in models:
            mt = (m.get("metrik_training") or {}).get("test") or {}
            rows.append({
                "Model ID": m["model_id"],
                "Nama Model": m["nama_model"],
                "Tanggal Dilatih": m["tanggal_dilatih"],
                "Lookback": (m.get("hyperparameter") or {}).get("lookback"),
                "Hidden Size": (m.get("hyperparameter") or {}).get("hidden_size"),
                "MAE (test)": _safe_round(mt.get("mae")),
                "RMSE (test)": _safe_round(mt.get("rmse")),
                "R² (test)": _safe_round(mt.get("r2")),
            })
        st.dataframe(pd.DataFrame(rows).sort_values("Tanggal Dilatih", ascending=False).rename(columns=t), width='stretch')
    else:
        placeholder_content(t("Belum ada riwayat training GRU tersimpan di database."))