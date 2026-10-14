import streamlit as st
from style import page_header, placeholder_content

page_header(
    "Pre-processing (MCD)",
    "Mendeteksi outlier per kelas dari dataset ground truth (NDVI, MNDWI, EVI, ENDISI) menggunakan Minimum Covariance Determinant.",
)

st.caption(
    "Dataset ground truth kamu berupa gabungan seluruh data (tanpa identitas kecamatan/tanggal). "
    "Karena ukurannya besar (GB-an), diarahkan lewat path file, bukan upload."
)

FEATURES = ["NDVI", "MNDWI", "EVI", "ENDISI"]
CLASSES = ["Pervious", "Half-Pervious", "Impervious"]
_NORM_MAP = {c.strip().lower().replace(" ", "-"): c for c in CLASSES}


def normalize_label(series):
    """Cocokkan label apa adanya (beda kapitalisasi/spasi/strip) ke 3 kelas standar."""
    return series.astype(str).str.strip().str.lower().str.replace(" ", "-").map(_NORM_MAP)


def render_result(r):
    """Render hasil MCD dari dict (dipakai baik langsung setelah proses maupun dari session_state)."""
    st.success(f"Dijalankan pada {r['waktu']} — selesai membaca {r['total_baris']:,} baris dari file parquet.")

    st.write("**Hasil Fitting MCD per Kelas (dari sampel)**")
    cols = st.columns(len(CLASSES))
    for col, c in zip(cols, CLASSES):
        with col:
            if c in r["sample_outlier"]:
                st.metric(f"{c} — Outlier (di sampel)", f"{r['sample_outlier'][c]:,} / {r['sample_size'][c]:,}")
            else:
                st.warning(f"{c}: sampel terlalu sedikit.")

    if r.get("total_inlier"):
        st.write("**Hasil Akhir — Inlier vs Outlier (seluruh dataset)**")
        cols2 = st.columns(len(CLASSES))
        for col, c in zip(cols2, CLASSES):
            with col:
                st.metric(f"{c} — Inlier", f"{r['total_inlier'].get(c, 0):,}")
                st.metric(f"{c} — Outlier", f"{r['total_outlier'].get(c, 0):,}")

        st.info(
            f"Dataset bersih (semua inlier, {sum(r['total_inlier'].values()):,} baris) "
            f"disimpan ke: `{r['output_path']}` — siap dipakai di Train Classification Model."
        )


file_path = st.text_input(
    "Path file parquet ground truth",
    placeholder=r"C:\SKRIPSI\DATA\groundtruth_gabungan.parquet",
    key="mcd_file_path",
)

output_path = st.text_input(
    "Path untuk menyimpan hasil bersih (inlier saja)",
    placeholder=r"C:\SKRIPSI\DATA\groundtruth_bersih_mcd.parquet",
    key="mcd_output_path",
)

sample_per_class = st.select_slider(
    "Maks. sampel per kelas untuk fitting MCD",
    options=[5000, 10000, 20000, 50000, 100000],
    value=20000,
    key="mcd_sample_per_class",
    help="Dataset bisa ratusan juta baris, tidak mungkin di-load penuh. MCD di-fit dari sampel acak "
         "representatif per kelas agar tetap ringan diproses.",
)

st.caption(
    "Minimum Covariance Determinant (MCD) mengestimasi pusat dan sebaran data secara robust terhadap outlier. "
    "Setiap observasi dinilai dari jarak Mahalanobis robust terhadap distribusi kelasnya, dan ditandai sebagai "
    "outlier jika melampaui ambang chi-square pada tingkat signifikansi 2,5%. Parameter metode ini bersifat tetap."
)

if st.button("Jalankan Deteksi Outlier (MCD)", type="primary"):
    if not file_path:
        st.error("Isi path file parquet terlebih dahulu.")
    else:
        try:
            import os
            if not os.path.isfile(file_path):
                st.error(f"File tidak ditemukan: `{file_path}`")
                st.stop()

            import datetime
            import numpy as np
            import pandas as pd
            import pyarrow as pa
            import pyarrow.parquet as pq
            from sklearn.covariance import MinCovDet
            from scipy.stats import chi2

            pf = pq.ParquetFile(file_path)
            n_row_groups = pf.metadata.num_row_groups
            per_batch_cap = max(sample_per_class // n_row_groups + 5, 5)
            rng = np.random.default_rng(42)

            reservoirs = {c: [] for c in CLASSES}
            seen = {c: 0 for c in CLASSES}

            progress = st.progress(0.0, text="Membaca & sampling data dari parquet...")
            for i, batch in enumerate(pf.iter_batches(batch_size=250_000, columns=FEATURES + ["LABEL"])):
                df = batch.to_pandas()
                df["LABEL"] = normalize_label(df["LABEL"])
                counts = df["LABEL"].value_counts()
                for c in CLASSES:
                    seen[c] += int(counts.get(c, 0))
                    if len(reservoirs[c]) >= sample_per_class:
                        continue
                    sub = df.loc[df["LABEL"] == c, FEATURES].to_numpy()
                    if len(sub) == 0:
                        continue
                    take = min(per_batch_cap, len(sub), sample_per_class - len(reservoirs[c]))
                    idx = rng.choice(len(sub), size=take, replace=False)
                    reservoirs[c].extend(sub[idx])
                progress.progress(min((i + 1) / n_row_groups, 1.0), text=f"Row group {i+1}/{n_row_groups}")
            progress.empty()

            result = {
                "waktu": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_baris": sum(seen.values()),
                "sample_outlier": {},
                "sample_size": {},
                "output_path": output_path,
            }

            mcd_models = {}
            thresholds = {}
            for c in CLASSES:
                X = np.array(reservoirs[c])
                if len(X) < 20:
                    continue
                mcd = MinCovDet(support_fraction=None, random_state=42).fit(X)  # None = h = (n+p+1)/2, sesuai skripsi
                dist2 = mcd.mahalanobis(X)
                threshold = chi2.ppf(0.975, df=X.shape[1])
                mcd_models[c] = mcd
                thresholds[c] = threshold
                result["sample_outlier"][c] = int((dist2 > threshold).sum())
                result["sample_size"][c] = len(X)

            # --- Tahap 2: scan ulang SELURUH file, terapkan threshold, simpan semua inlier ---
            if mcd_models and output_path:
                total_inlier = {c: 0 for c in CLASSES}
                total_outlier = {c: 0 for c in CLASSES}
                writer = None

                progress2 = st.progress(0.0, text="Menerapkan threshold ke seluruh dataset...")
                for i, batch in enumerate(pf.iter_batches(batch_size=250_000, columns=FEATURES + ["LABEL"])):
                    df = batch.to_pandas()
                    df["LABEL"] = normalize_label(df["LABEL"])
                    keep_mask = np.zeros(len(df), dtype=bool)
                    for c in CLASSES:
                        if c not in mcd_models:
                            continue
                        idx_c = df["LABEL"] == c
                        if idx_c.sum() == 0:
                            continue
                        dist2_full = mcd_models[c].mahalanobis(df.loc[idx_c, FEATURES].to_numpy())
                        is_out = dist2_full > thresholds[c]
                        total_outlier[c] += int(is_out.sum())
                        total_inlier[c] += int((~is_out).sum())
                        keep_idx = df.index[idx_c][~is_out]
                        keep_mask[df.index.get_indexer(keep_idx)] = True

                    clean_batch = df.loc[keep_mask]
                    if len(clean_batch) > 0:
                        table = pa.Table.from_pandas(clean_batch, preserve_index=False)
                        if writer is None:
                            writer = pq.ParquetWriter(output_path, table.schema)
                        writer.write_table(table)

                    progress2.progress(min((i + 1) / n_row_groups, 1.0), text=f"Row group {i+1}/{n_row_groups}")

                if writer is not None:
                    writer.close()
                progress2.empty()

                result["total_inlier"] = total_inlier
                result["total_outlier"] = total_outlier
            elif mcd_models and not output_path:
                st.warning("Isi path output untuk menjalankan tahap penerapan threshold ke seluruh dataset.")

            # Simpan ke session_state supaya tetap tampil walau pindah halaman
            st.session_state["mcd_result"] = result

        except ImportError as e:
            st.error(f"Library belum lengkap ({e}). Jalankan: `pip install pyarrow scikit-learn scipy pandas numpy`.")
        except Exception as e:
            st.error(f"Terjadi kesalahan: {e}")

# Tampilkan hasil terakhir (tetap ada walau pindah halaman & balik lagi,
# karena disimpan di session_state — hilang cuma kalau browser di-refresh)
if "mcd_result" in st.session_state:
    render_result(st.session_state["mcd_result"])