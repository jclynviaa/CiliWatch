import os

import streamlit as st
from input_data import input_file
from style import page_header, placeholder_content, confusion_matrix_png
from model_store import (
    model_picker, render_model_info, append_eval_history, read_eval_history,
)
from i18n import t

page_header(
    t("Evaluasi Model Klasifikasi"),
)

st.caption(t(
    "Pilih model yang akan diuji, lalu unggah data uji berupa 4 indeks spektral "
    "(NDVI, MNDWI, EVI, ENDISI) beserta LABEL asli — data yang belum pernah dipakai training. "
    "Evaluasi model GRU dilakukan di modul Evaluasi Model Infiltrasi (MAE, RMSE, MAPE, R²)."
))

FEATURES = ["NDVI", "MNDWI", "EVI", "ENDISI"]
CLASSES = ["Pervious", "Half-Pervious", "Impervious"]

col1, col2 = st.columns(2)
with col1:
    handle = model_picker("eval_svm")
with col2:
    test_file = input_file(
        t("Data Uji (parquet/csv — kolom: NDVI, MNDWI, EVI, ENDISI, LABEL)"),
        key="eval_svm_data", types=["parquet", "csv"],
        placeholder=r"C:\SKRIPSI\DATA\data_uji.parquet",
    )

if st.button(t("Evaluasi Model"), type="primary"):
    if handle is None or not test_file:
        st.error(t("Pilih model dan isi data uji terlebih dahulu."))
    elif not os.path.isfile(test_file):
        st.error(t("File tidak ditemukan: `{path}`", path=test_file))
    else:
        progress = st.progress(0.0, text=t("Memuat model..."))
        try:
            import time
            import datetime
            import numpy as np
            import pandas as pd
            from sklearn.metrics import (
                confusion_matrix, accuracy_score, precision_score,
                recall_score, f1_score,
            )

            t0 = time.perf_counter()
            bundle = handle.load()
            clf, scaler = bundle["model"], bundle["scaler"]

            progress.progress(0.1, text=t("Membaca data uji..."))
            df = pd.read_csv(test_file) if test_file.lower().endswith(".csv") else pd.read_parquet(test_file)
            kolom_hilang = [c for c in FEATURES + ["LABEL"] if c not in df.columns]
            if kolom_hilang:
                st.error(t("Kolom berikut tidak ada di data uji: {kolom}.", kolom=', '.join(kolom_hilang)))
                st.stop()

            y_test = df["LABEL"].to_numpy()
            tak_dikenal = sorted(set(np.unique(y_test)) - set(CLASSES))
            if tak_dikenal:
                st.warning(t("Label berikut tidak dikenali dan tidak masuk perhitungan confusion matrix: {label}.", label=', '.join(map(str, tak_dikenal))))

            X_test = scaler.transform(df[FEATURES].to_numpy())
            # Prediksi per potongan supaya kemajuannya terlihat (data uji bisa jutaan baris)
            n, potong = len(X_test), 100_000
            y_pred = []
            for i in range(0, n, potong):
                progress.progress(0.2 + 0.7 * i / max(n, 1), text=t(
                    "Memprediksi data uji... {sudah} / {total} baris",
                    sudah=f"{i:,}", total=f"{n:,}"))
                y_pred.append(clf.predict(X_test[i:i + potong]))
            y_pred = np.concatenate(y_pred) if y_pred else np.array([])
            progress.progress(0.95, text=t("Menghitung metrik evaluasi..."))
            durasi = time.perf_counter() - t0

            acc = float(accuracy_score(y_test, y_pred))
            prec = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
            rec = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
            f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
            cm = confusion_matrix(y_test, y_pred, labels=CLASSES)
            waktu = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            st.session_state["eval_svm_result"] = {
                "waktu": waktu,
                "model": handle.name,
                "data_uji": os.path.basename(test_file),
                "n_data": len(df),
                "durasi": durasi,
                "accuracy": acc,
                "precision": prec,
                "recall": rec,
                "f1": f1,
                "confusion_matrix": cm.tolist(),
                "cm_png": confusion_matrix_png(cm, CLASSES),
            }

            append_eval_history({
                "Waktu": waktu,
                "Model": handle.name,
                "Data Uji": os.path.basename(test_file),
                "Jumlah Data": len(df),
                "Accuracy": round(acc, 4),
                "Precision": round(prec, 4),
                "Recall": round(rec, 4),
                "F1-score": round(f1, 4),
                "Durasi (detik)": round(durasi, 2),
            })

        except ImportError as e:
            st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install joblib pandas scikit-learn pyarrow"))
        except Exception as e:
            st.error(t("Terjadi kesalahan: {e}", e=e))
        finally:
            progress.empty()

tab_hasil, tab_info, tab_history = st.tabs([t("Hasil Evaluasi"), t("Informasi Model"), t("Riwayat")])

# --- Hasil evaluasi terakhir (tetap ada walau pindah halaman & balik lagi) ---
with tab_hasil:
    if "eval_svm_result" in st.session_state:
        import pandas as pd

        r = st.session_state["eval_svm_result"]
        st.success(t(
            "Model '{model}' diuji dengan '{data}' ({n} data) pada {waktu} — selesai dalam {durasi} detik.",
            model=r['model'], data=r['data_uji'], n=f"{r['n_data']:,}", waktu=r['waktu'], durasi=f"{r['durasi']:.2f}",
        ))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Accuracy", f"{r['accuracy']:.3f}")
        m2.metric("Precision (macro)", f"{r['precision']:.3f}")
        m3.metric("Recall (macro)", f"{r['recall']:.3f}")
        m4.metric("F1-score (macro)", f"{r['f1']:.3f}")

        st.write("**Confusion Matrix**")
        st.image(r.get("cm_png") or confusion_matrix_png(r["confusion_matrix"], CLASSES), width=520)
        with st.expander(t("Lihat dalam bentuk tabel")):
            st.dataframe(
                pd.DataFrame(
                    r["confusion_matrix"],
                    index=[t("Aktual: {c}", c=c) for c in CLASSES],
                    columns=[t("Prediksi: {c}", c=c) for c in CLASSES],
                )
            )
    else:
        placeholder_content(t("Pilih model dan data uji, lalu klik \"Evaluasi Model\" — hasilnya tampil di sini."))

# --- Informasi model yang sedang dipilih ---
with tab_info:
    if handle is None:
        placeholder_content(t("Pilih model di atas untuk melihat informasinya."))
    else:
        st.write(t("**Model:** {nama}", nama=handle.name))
        try:
            render_model_info(handle.info())
        except Exception as e:
            st.error(t("Informasi model tidak bisa ditampilkan: {e}", e=e))

# --- Riwayat semua evaluasi ---
with tab_history:
    riwayat = read_eval_history()
    if riwayat is None or riwayat.empty:
        placeholder_content(t("Belum ada riwayat evaluasi."))
    else:
        st.dataframe(riwayat.rename(columns=t), width="stretch")