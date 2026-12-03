import streamlit as st
from style import page_header, placeholder_content, confusion_matrix_png
from model_store import save_model, render_model_info
from i18n import t
from input_data import input_file

page_header(
    t("Latih Model Klasifikasi"),
)


FEATURES = ["NDVI", "MNDWI", "EVI", "ENDISI"]
CLASSES = ["Pervious", "Half-Pervious", "Impervious"]

# Sampling disamakan PERSIS dengan notebook Colab (grid search ukuran sampel x rasio split):
#  1) reservoir sampling (Algoritma R) berkapasitas tetap RESERVOIR_MAKS baris per kelas atas SELURUH file,
#     dibaca berurutan per CHUNK_COLAB baris, satu rng default_rng(42) dipakai bersama semua kelas;
#  2) dari reservoir diambil n per kelas: sample(n, random_state=42) per kelas (urut nama kelas).
# Batas chunk & urutan baris ikut menentukan urutan angka acak, jadi hasilnya identik dengan Colab
# bila file-nya sama (mis. data_train_mcd.csv yang sama) dan tanpa filter kecamatan.
RESERVOIR_MAKS = 10_000
CHUNK_COLAB = 200_000
SEED = 42


def reservoir_colab(chunks):
    """chunks: iterator DataFrame (FEATURES float32 + LABEL) berurutan per CHUNK_COLAB baris.
    Di Colab tiap chunk diproses lewat groupby(LABEL) (urut nama kelas)."""
    import numpy as np
    from sampling import Reservoir
    r = Reservoir(RESERVOIR_MAKS, len(FEATURES), seed=SEED, dtype=np.float32)
    for chunk in chunks:
        for kelas, sub in chunk.groupby("LABEL"):
            r.tambah(kelas, sub[FEATURES].to_numpy(dtype=np.float32))
    return r.hasil()

tab_train, tab_history = st.tabs([t("Latih"), t("Riwayat")])

with tab_train:
    st.caption(t(
        "Dataset input adalah hasil Pra-pemrosesan (MCD) — data ground truth (NDVI, MNDWI, EVI, ENDISI, LABEL) "
        "yang sudah dibersihkan dari outlier. Data displit train-test di sini sebelum pemodelan; "
        "\"maks. sampel per kelas\" murni batas komputasi, bukan balancing paksa."
    ))

    dataset_path = input_file(
        t("Dataset hasil MCD (parquet/csv)"), key="train_dataset_path", types=["parquet", "csv"],
        placeholder=r"C:\SKRIPSI\DATA\groundtruth_bersih_mcd.parquet",
    )

    @st.cache_data(show_spinner=t("Membaca daftar kecamatan dari file..."))
    def info_kecamatan(path, mtime):
        """{KECAMATAN: [indeks row group yang memuatnya]} — dibaca per row group (hanya kolom KECAMATAN).
        Untuk csv daftar row group kosong. Dict kosong = file tidak punya kolom KECAMATAN."""
        info = {}
        if path.lower().endswith(".csv"):
            import pandas as pd
            if "KECAMATAN" not in pd.read_csv(path, nrows=0).columns:
                return {}
            for ch in pd.read_csv(path, usecols=["KECAMATAN"], chunksize=1_000_000):
                for k in ch["KECAMATAN"].dropna().astype(str).unique():
                    info.setdefault(k, [])
            return dict(sorted(info.items()))
        import pyarrow.parquet as pq
        pf0 = pq.ParquetFile(path)
        if "KECAMATAN" not in pf0.schema_arrow.names:
            return {}
        for g in range(pf0.metadata.num_row_groups):
            col = pf0.read_row_group(g, columns=["KECAMATAN"]).column(0)
            for k in col.unique().to_pylist():
                if k is not None:
                    info.setdefault(str(k), []).append(g)
        return dict(sorted(info.items()))

    import os as _os
    kec_info = {}
    kec_pilihan = None  # None = tidak ada filter (semua kecamatan)
    if dataset_path and _os.path.isfile(dataset_path):
        try:
            kec_info = info_kecamatan(dataset_path, _os.path.getmtime(dataset_path))
        except Exception as _e:
            st.warning(t("Gagal membaca daftar kecamatan: {e}", e=_e))
        if kec_info:
            _daftar = list(kec_info)
            kec_pilihan = st.multiselect(
                t("Kecamatan yang dipakai"),
                options=_daftar,
                default=_daftar,
                key=f"train_kecamatan_{abs(hash(dataset_path))}",
                help=t("Hanya baris dari kecamatan terpilih yang disampling untuk training model."),
            )
            if len(kec_pilihan) == len(_daftar):
                kec_pilihan = None  # semua dipilih = tanpa filter
        else:
            st.caption(t("File ini tidak memiliki kolom KECAMATAN — seluruh data dipakai."))

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        nama_model = st.text_input(t("Nama Model"), value="SVM-v1.0", key="train_nama_model")
    with c2:
        jumlah_sampel = st.select_slider(
            t("Maks. sampel per kelas (batas komputasi)"),
            options=[500, 1000, 1500, 2500, 5000, 7500, 10000],
            value=5000,
            key="train_jumlah_sampel",
        )
    with c3:
        train_ratio = st.select_slider(
            "Train Ratio (%)", options=[50, 60, 70, 80], value=70, key="train_ratio",
        )
    with c4:
        C = st.select_slider("C", options=[0.1, 1, 10, 100, 1000], value=1, key="train_C")
    with c5:
        gamma = st.select_slider(
            "Gamma (γ)", options=["scale", "auto", 1, 0.1, 0.01, 0.001, 0.0001], value="scale", key="train_gamma",
        )

    if st.button(t("Latih Model"), type="primary"):
        if not dataset_path:
            st.error(t("Isi path dataset hasil MCD terlebih dahulu."))
        else:
            try:
                import os
                if not os.path.isfile(dataset_path):
                    st.error(t("File tidak ditemukan: `{path}`", path=dataset_path))
                    st.stop()
                if kec_pilihan is not None and len(kec_pilihan) == 0:
                    st.error(t("Pilih minimal satu kecamatan."))
                    st.stop()

                import io
                import time
                import datetime
                import numpy as np
                import pandas as pd
                import joblib
                from sklearn.preprocessing import StandardScaler
                from sklearn.svm import SVC

                # --- Sampling sama dengan Colab (lihat reservoir_colab di atas), streaming tanpa load semua ke RAM ---
                kolom = FEATURES + ["LABEL"] + (["KECAMATAN"] if kec_pilihan is not None else [])
                tipe = {f: np.float32 for f in FEATURES}

                def _saring(df):
                    if kec_pilihan is not None:
                        df = df[df["KECAMATAN"].astype(str).isin(kec_pilihan)]
                    return df

                def _chunk_csv():
                    for ch in pd.read_csv(dataset_path, usecols=kolom, dtype=tipe, chunksize=CHUNK_COLAB):
                        yield _saring(ch)

                def _chunk_parquet(progress):
                    # dipotong ulang tepat per CHUNK_COLAB baris (batch parquet bisa terpotong di batas row group)
                    import pyarrow.parquet as pq
                    pf = pq.ParquetFile(dataset_path)
                    row_groups = (list(range(pf.metadata.num_row_groups)) if kec_pilihan is None
                                  else sorted({g for k in kec_pilihan for g in kec_info[k]}))
                    total = max(sum(pf.metadata.row_group(g).num_rows for g in row_groups), 1)
                    buf, dibaca = [], 0
                    for batch in pf.iter_batches(batch_size=CHUNK_COLAB, row_groups=row_groups, columns=kolom):
                        buf.append(batch.to_pandas().astype(tipe))
                        dibaca += batch.num_rows
                        gabung = pd.concat(buf, ignore_index=True)
                        while len(gabung) >= CHUNK_COLAB:
                            yield _saring(gabung.iloc[:CHUNK_COLAB])
                            gabung = gabung.iloc[CHUNK_COLAB:].reset_index(drop=True)
                        buf = [gabung]
                        progress.progress(min(dibaca / total, 1.0), text=f"{dibaca:,} / {total:,}")
                    if buf and len(buf[0]):
                        yield _saring(buf[0])

                if dataset_path.lower().endswith(".csv"):
                    with st.spinner(t("Membaca & sampling dataset (csv, per chunk)...")):
                        reservoir = reservoir_colab(_chunk_csv())
                else:
                    progress = st.progress(0.0, text=t("Membaca & sampling dataset (parquet, per row-group)..."))
                    reservoir = reservoir_colab(_chunk_parquet(progress))
                    progress.empty()

                if not reservoir:
                    st.error(t("Tidak ada data yang bisa disampling dari file ini."))
                    st.stop()
                label_asing = sorted(set(reservoir) - set(CLASSES))
                if label_asing:
                    st.warning(t("Label di luar 3 kelas standar ikut dilatih (sama seperti Colab): {label}",
                                 label=", ".join(map(str, label_asing))))

                # ambil n per kelas dari reservoir, urut nama kelas (setara groupby(LABEL).apply(sample) di Colab)
                data = pd.concat([
                    pd.DataFrame(reservoir[k], columns=FEATURES)
                    .assign(LABEL=k)
                    .pipe(lambda g: g.sample(n=min(len(g), jumlah_sampel), random_state=SEED))
                    for k in sorted(reservoir)
                ], ignore_index=True)
                kurang = {k: len(v) for k, v in reservoir.items() if len(v) < jumlah_sampel}
                if kurang:
                    st.warning(t("Data kelas berikut kurang dari {n} baris, dipakai apa adanya: {kelas}",
                                 n=jumlah_sampel, kelas=", ".join(f"{k} ({v})" for k, v in kurang.items())))

                X = data[FEATURES].to_numpy()
                y = data["LABEL"].to_numpy()

                from sklearn.model_selection import train_test_split
                from sklearn.metrics import (
                    confusion_matrix, accuracy_score, precision_score,
                    recall_score, f1_score,
                )

                # test_size (bukan train_size) seperti di Colab — pembulatan jumlah data uji jadi sama persis
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=(100 - train_ratio) / 100, stratify=y, random_state=SEED,
                )

                # Standardisasi Z-score (Subbab 2.1 / 3.1.5) — fit di data train saja
                scaler = StandardScaler().fit(X_train)
                X_train_s = scaler.transform(X_train)
                X_test_s = scaler.transform(X_test)

                with st.spinner(t("Melatih SVM (C={C}, gamma={gamma}, kernel=RBF)...", C=C, gamma=gamma)):
                    t0 = time.perf_counter()
                    clf = SVC(C=C, gamma=gamma, kernel="rbf", random_state=42)
                    clf.fit(X_train_s, y_train)
                    durasi = time.perf_counter() - t0

                def _metrik(y_true, y_hat):
                    return {
                        "accuracy": float(accuracy_score(y_true, y_hat)),
                        "precision": float(precision_score(y_true, y_hat, average="macro", zero_division=0)),
                        "recall": float(recall_score(y_true, y_hat, average="macro", zero_division=0)),
                        "f1": float(f1_score(y_true, y_hat, average="macro", zero_division=0)),
                    }

                y_pred = clf.predict(X_test_s)
                m_test = _metrik(y_test, y_pred)
                m_train = _metrik(y_train, clf.predict(X_train_s))
                acc, prec, rec, f1 = m_test["accuracy"], m_test["precision"], m_test["recall"], m_test["f1"]
                cm = confusion_matrix(y_test, y_pred, labels=CLASSES)

                gamma_nilai = getattr(clf, "_gamma", None)
                meta = {
                    "waktu": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "metode": "SVM (kernel RBF)",
                    "C": float(C),
                    "gamma_setting": gamma,
                    "gamma_nilai": float(gamma_nilai) if isinstance(gamma_nilai, (int, float)) else None,
                    "fitur": FEATURES,
                    "kelas": CLASSES,
                    "sampel_per_kelas_maks": int(jumlah_sampel),
                    "metode_sampling": f"reservoir {RESERVOIR_MAKS}/kelas (seed {SEED}, chunk {CHUNK_COLAB}) "
                                       f"+ sample per kelas (random_state={SEED}) — sama dengan notebook Colab",
                    "train_ratio": int(train_ratio),
                    "n_train": {c: int((y_train == c).sum()) for c in CLASSES},
                    "n_test": {c: int((y_test == c).sum()) for c in CLASSES},
                    "n_support": {str(c): int(n) for c, n in zip(clf.classes_, clf.n_support_)},
                    "metrik_train": m_train,
                    "metrik_test": m_test,
                    "durasi_training_detik": round(float(durasi), 2),
                    "sumber_dataset": os.path.basename(dataset_path),
                    "kecamatan": kec_pilihan if kec_pilihan is not None else "semua",
                }

                # Simpan otomatis ke folder models/ supaya bisa dipilih di halaman lain
                try:
                    nama_final, bundle = save_model(nama_model, {"model": clf, "scaler": scaler}, meta)
                    tersimpan = True
                except Exception as e:
                    st.warning(t("Model belum bisa disimpan otomatis ke folder models/ ({e}). Gunakan tombol download.", e=e))
                    nama_final, bundle, tersimpan = nama_model, {"model": clf, "scaler": scaler, "meta": meta}, False

                buf = io.BytesIO()
                joblib.dump(bundle, buf)

                # Simpan train & test set sebagai file terpisah (dipakai lagi di Evaluate Model)
                train_df = pd.DataFrame(X_train, columns=FEATURES)
                train_df["LABEL"] = y_train
                test_df = pd.DataFrame(X_test, columns=FEATURES)
                test_df["LABEL"] = y_test

                train_csv = train_df.to_csv(index=False).encode("utf-8")
                test_csv = test_df.to_csv(index=False).encode("utf-8")

                # Simpan hasil ke session_state supaya tetap tampil walau pindah halaman
                st.session_state["train_result"] = {
                    "nama_model": nama_final,
                    "tersimpan": tersimpan,
                    "meta": bundle["meta"],
                    "n_train": len(X_train),
                    "n_test": len(X_test),
                    "C": C,
                    "gamma": gamma,
                    "accuracy": acc,
                    "precision": prec,
                    "recall": rec,
                    "f1": f1,
                    "confusion_matrix": cm.tolist(),
                    "cm_png": confusion_matrix_png(cm, CLASSES),
                    "model_bytes": buf.getvalue(),
                    "train_csv": train_csv,
                    "test_csv": test_csv,
                    "waktu": meta["waktu"],
                }

                # Simpan riwayat training ke log lokal (dipakai tab History)
                log_row = pd.DataFrame([{
                    "Waktu": st.session_state["train_result"]["waktu"],
                    "Nama Model": nama_final,
                    "Kecamatan": "semua" if kec_pilihan is None else ", ".join(kec_pilihan),
                    "Sampel/Kelas (maks)": jumlah_sampel,
                    "Train Ratio (%)": train_ratio,
                    "C": C,
                    "Gamma": gamma,
                    "Accuracy": round(acc, 3),
                    "Precision": round(prec, 3),
                    "Recall": round(rec, 3),
                    "F1-score": round(f1, 3),
                }])
                log_path = "model_training_history.csv"
                if os.path.exists(log_path):
                    lama = pd.read_csv(log_path)
                    if list(lama.columns) == list(log_row.columns):
                        log_row.to_csv(log_path, mode="a", header=False, index=False)
                    else:
                        # log lama belum punya kolom Kecamatan -> tulis ulang dengan kolom baru
                        pd.concat([lama, log_row], ignore_index=True)[log_row.columns].to_csv(log_path, index=False)
                else:
                    log_row.to_csv(log_path, index=False)

            except ImportError as e:
                st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install pandas scikit-learn pyarrow joblib"))
            except Exception as e:
                st.error(t("Terjadi kesalahan saat melatih model: {e}", e=e))

    # Tampilkan hasil training terakhir (tetap ada walau pindah halaman & balik lagi,
    # karena disimpan di session_state — hilang cuma kalau browser di-refresh)
    if "train_result" in st.session_state:
        r = st.session_state["train_result"]
        st.success(t(
            "Model '{nama}' terakhir dilatih pada {waktu} — {n_train} data train, {n_test} data test.",
            nama=r['nama_model'], waktu=r['waktu'], n_train=r['n_train'], n_test=r['n_test'],
        ))
        if r.get("tersimpan"):
            st.info(t(
                "Model tersimpan otomatis di folder models/ dengan nama **{nama}**. "
                "Model ini bisa langsung dipilih di halaman Evaluasi Model Klasifikasi dan Klasifikasi Tutupan Lahan.",
                nama=r['nama_model'],
            ))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Accuracy", f"{r['accuracy']:.3f}")
        m2.metric("Precision (macro)", f"{r['precision']:.3f}")
        m3.metric("Recall (macro)", f"{r['recall']:.3f}")
        m4.metric("F1-score (macro)", f"{r['f1']:.3f}")

        import pandas as pd
        st.write(t("**Confusion Matrix (data test)**"))
        st.image(r.get("cm_png") or confusion_matrix_png(r["confusion_matrix"], CLASSES), width=520)
        with st.expander(t("Lihat dalam bentuk tabel")):
            st.dataframe(
                pd.DataFrame(
                    r["confusion_matrix"],
                    index=[t("Aktual: {c}", c=c) for c in CLASSES],
                    columns=[t("Prediksi: {c}", c=c) for c in CLASSES],
                )
            )

        st.download_button(
            t("Download Model (.joblib)"),
            data=r["model_bytes"],
            file_name=f"{r['nama_model']}.joblib",
            help=t("Salinan model untuk dibagikan atau disimpan di tempat lain. Di aplikasi ini model sudah bisa dipilih langsung dari daftar model tersimpan."),
        )

        with st.expander(t("Detail model (Informasi Model)")):
            render_model_info(r.get("meta"))

        dl_col1, dl_col2 = st.columns(2)
        with dl_col1:
            st.download_button(
                t("Download Data Test (.csv)"),
                data=r["test_csv"],
                file_name=f"{r['nama_model']}_test.csv",
                help=t("Upload file ini ke Evaluasi Model Klasifikasi sebagai data uji — "
                       "supaya evaluasinya benar-benar pakai data yang belum pernah dilihat model."),
            )
        with dl_col2:
            st.download_button(
                t("Download Data Train (.csv)"),
                data=r["train_csv"],
                file_name=f"{r['nama_model']}_train.csv",
                help=t("Untuk rekam jejak/reproducibility — bukan untuk dipakai lagi sebagai data uji."),
            )

with tab_history:
    import os
    import pandas as pd

    log_path = "model_training_history.csv"
    if os.path.exists(log_path):
        history_df = pd.read_csv(log_path)
        st.dataframe(history_df.sort_values("Waktu", ascending=False).rename(columns=t), width='stretch')
    else:
        placeholder_content(t("Belum ada riwayat training. Latih model di tab \"Latih\" terlebih dahulu."))
