import streamlit as st
from style import page_header, placeholder_content

page_header(
    "Pre-processing (MCD)",
    "Mendeteksi outlier per kelas dari dataset ground truth (NDVI, MNDWI, EVI, ENDISI) menggunakan Minimum Covariance Determinant.",
)

st.caption(
    "Input: file parquet atau CSV ground truth (kolom NDVI, MNDWI, EVI, ENDISI, LABEL, dan KECAMATAN bila ada). "
    "Karena ukurannya besar (GB-an), diarahkan lewat path file, bukan upload."
)

FEATURES = ["NDVI", "MNDWI", "EVI", "ENDISI"]
CLASSES = ["Pervious", "Half-Pervious", "Impervious"]
_NORM_MAP = {c.strip().lower().replace(" ", "-"): c for c in CLASSES}


def normalize_label(series):
    """Cocokkan label apa adanya (beda kapitalisasi/spasi/strip) ke 3 kelas standar."""
    return series.astype(str).str.strip().str.lower().str.replace(" ", "-").map(_NORM_MAP)


DAFTAR_KECAMATAN = [
    "Sukamakmur",
    "Babakan Madang",
    "Cisarua",
    "Megamendung",
    "Ciawi",
    "Cibinong",
    "Sukaraja",
    "Bojong Gede",
    "Bogor Selatan",
    "Tanah Sareal",
    "Bogor Utara",
    "Bogor Timur",
    "Bogor Tengah",
    "Cipanas",
    "Tapos",
    "Cimanggis",
    "Pancoran Mas",
    "Sukmajaya",
    "Cilodong",
    "Beji",
    "Cipayung",
    "Taman Sari",
    "Gambir",
    "Kemayoran",
    "Menteng",
    "Sawah Besar",
    "Cempaka Putih",
    "Senen",
    "Johar Baru",
    "Jagakarsa",
    "Pasar Minggu",
    "Tebet",
    "Pancoran",
    "Setiabudi",
    "Ciracas",
    "Kramatjati",
    "Pasar Rebo",
    "Jatinegara",
    "Matraman",
    "Tanjung Priok",
    "Pademangan",
    "Kadudampit",
]


class _PQSource:
    """Sumber parquet (path atau bytes) — dibaca per batch."""
    def __init__(self, src):
        import pyarrow.parquet as pq
        self.pf = pq.ParquetFile(src)
        self.names = list(self.pf.schema_arrow.names)
        self.n_groups = self.pf.metadata.num_row_groups

    def frames(self, cols):
        for batch in self.pf.iter_batches(batch_size=250_000, columns=cols):
            yield batch.to_pandas()


class _CSVSource:
    """Sumber CSV (path atau bytes) — dibaca per chunk."""
    def __init__(self, src, ukuran):
        import pandas as pd
        self.src = src
        self.names = list(pd.read_csv(src, nrows=0).columns)
        if hasattr(src, "seek"):
            src.seek(0)
        self.n_groups = max(int(ukuran // (60 * 250_000)), 1)  # perkiraan jumlah chunk

    def frames(self, cols):
        import pandas as pd
        if hasattr(self.src, "seek"):
            self.src.seek(0)
        for chunk in pd.read_csv(self.src, usecols=cols, chunksize=250_000):
            yield chunk


def buka_sumber(src, nama, ukuran):
    """Pilih pembaca sesuai ekstensi (.csv / .parquet)."""
    return _CSVSource(src, ukuran) if str(nama).lower().endswith(".csv") else _PQSource(src)


def iter_frames(sources, kec_filter, want_kec):
    """Baca semua sumber (parquet) per batch -> DataFrame. sources = [(label_kecamatan|None, ParquetFile)].
    Bila file tidak punya kolom KECAMATAN, label dari dropdown dipakai."""
    for label, pf_ in sources:
        have = "KECAMATAN" in pf_.names
        cols = FEATURES + ["LABEL"] + (["KECAMATAN"] if (have and (want_kec or kec_filter is not None)) else [])
        for df in pf_.frames(cols):
            if want_kec:
                if "KECAMATAN" in df.columns:
                    df["KECAMATAN"] = df["KECAMATAN"].astype(str)
                elif label is not None:
                    df["KECAMATAN"] = label
            if kec_filter is not None and "KECAMATAN" in df.columns:
                df = df[df["KECAMATAN"].astype(str).isin(kec_filter)].reset_index(drop=True)
            yield df


def render_result(r):
    """Render hasil MCD dari dict (dipakai baik langsung setelah proses maupun dari session_state)."""
    st.success(f"Dijalankan pada {r['waktu']} — selesai membaca {r['total_baris']:,} baris dari file.")
    _kc = r.get("kecamatan", "semua")
    st.caption("Kecamatan dipakai: " + ("semua kecamatan di file" if _kc == "semua" else ", ".join(_kc)))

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


mode = st.radio(
    "Sumber data",
    ["Folder per kecamatan (path)", "Path file gabungan"],
    horizontal=True, key="mcd_mode",
)

file_path = ""
kec_pilihan = None  # None = tanpa filter
upload_files = {}   # {nama kecamatan: UploadedFile}
folder_files = {}   # {nama kecamatan: path file di disk}

def _kunci(teks):
    return "".join(ch for ch in str(teks).upper().replace(" ", "_") if ch.isalnum() or ch in "_-")


if mode == "Folder per kecamatan (path)":
    import os as _osf
    _folder = st.text_input(
        "Path folder berisi file per kecamatan (parquet/csv)",
        placeholder=r"C:\SKRIPSI\DATA\Per_Kecamatan\parquet",
        key="mcd_folder",
        help="Folder hasil Colab (Per_Kecamatan/parquet atau /csv). File dibaca langsung dari disk, "
             "tanpa upload, jadi aman untuk file berukuran GB.",
    )
    _peta = {}
    _folder_ok = bool(_folder) and _osf.path.isdir(_folder)
    if _folder_ok:
        for _fn in sorted(_osf.listdir(_folder)):
            if _fn.lower().endswith((".parquet", ".csv")):
                _peta.setdefault(_kunci(_fn.rsplit(".", 1)[0]), _osf.path.join(_folder, _fn))
    elif _folder:
        st.error("Folder tidak ditemukan.")

    # Dropdown selalu tampil dengan 42 kecamatan; kecamatan tanpa file di folder ditandai saat dipilih.
    _dipilih = st.multiselect(
        "Kecamatan yang dipakai", options=DAFTAR_KECAMATAN, key="mcd_kec_folder",
        help="Pilih satu atau beberapa kecamatan. File-nya dicari di folder di atas "
             "(mis. BOJONG_GEDE.parquet untuk Bojong Gede).",
    )
    _hilang_pilih = []
    for _k in _dipilih:
        if _kunci(_k) in _peta:
            folder_files[_k] = _peta[_kunci(_k)]
        else:
            _hilang_pilih.append(_k)
    if _dipilih and not _folder_ok and not _folder:
        st.caption("Isi path folder di atas supaya file kecamatan terpilih bisa ditemukan.")
    if _folder_ok and _hilang_pilih:
        st.warning("File tidak ditemukan di folder untuk: " + ", ".join(_hilang_pilih))
    if folder_files:
        _mb = sum(_osf.path.getsize(v) for v in folder_files.values()) / 1e6
        st.caption(f"{len(folder_files)} kecamatan siap — total {_mb:,.0f} MB, dibaca bertahap dari disk.")

else:
    file_path = st.text_input(
        "Path file ground truth (parquet/csv)",
        placeholder=r"C:\SKRIPSI\DATA\groundtruth_gabungan.parquet",
        key="mcd_file_path",
    )

@st.cache_data(show_spinner="Membaca daftar kecamatan dari file...")
def daftar_kecamatan(path, mtime):
    """Daftar KECAMATAN unik — dibaca per row group (hanya kolom KECAMATAN), ringan di RAM."""
    uniq = set()
    if path.lower().endswith(".csv"):
        import pandas as pd
        if "KECAMATAN" not in pd.read_csv(path, nrows=0).columns:
            return []
        for ch in pd.read_csv(path, usecols=["KECAMATAN"], chunksize=1_000_000):
            uniq.update(ch["KECAMATAN"].dropna().astype(str).unique())
        return sorted(uniq)
    import pyarrow.parquet as pq
    pf0 = pq.ParquetFile(path)
    if "KECAMATAN" not in pf0.schema_arrow.names:
        return []
    for g in range(pf0.metadata.num_row_groups):
        col = pf0.read_row_group(g, columns=["KECAMATAN"]).column(0)
        uniq.update(str(x) for x in col.unique().to_pylist() if x is not None)
    return sorted(uniq)


kec_pilihan = None  # None = tidak ada filter (semua data)
import os as _os
if mode == "Path file gabungan" and file_path and _os.path.isfile(file_path):
    try:
        _daftar = daftar_kecamatan(file_path, _os.path.getmtime(file_path))
    except Exception as _e:
        _daftar = []
        st.warning(f"Gagal membaca daftar kecamatan: {_e}")
    if _daftar:
        kec_pilihan = st.multiselect(
            "Kecamatan yang dipakai",
            options=_daftar,
            default=_daftar,
            key=f"mcd_kecamatan_{abs(hash(file_path))}",
            help="Hanya baris dari kecamatan terpilih yang diproses MCD dan masuk ke file hasil bersih. "
                 "Hasil ini otomatis menjadi input Train Classification Model.",
        )
        if len(kec_pilihan) == len(_daftar):
            kec_pilihan = None  # semua dipilih = tanpa filter
    else:
        st.caption("File ini tidak memiliki kolom KECAMATAN — seluruh data diproses.")

output_path = st.text_input(
    "Path untuk menyimpan hasil bersih (inlier saja) — (parquet/csv)",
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
    if mode == "Path file gabungan" and not file_path:
        st.error("Isi path file parquet terlebih dahulu.")
    elif mode == "Folder per kecamatan (path)" and not folder_files:
        st.error("Isi path folder lalu pilih minimal satu kecamatan.")
    else:
        try:
            import os
            if mode == "Path file gabungan" and not os.path.isfile(file_path):
                st.error(f"File tidak ditemukan: `{file_path}`")
                st.stop()

            import datetime
            import numpy as np
            import pandas as pd
            import pyarrow as pa
            import io
            import pyarrow.parquet as pq
            from sklearn.covariance import MinCovDet
            from scipy.stats import chi2

            if mode == "Path file gabungan":
                sources = [(None, buka_sumber(file_path, file_path, os.path.getsize(file_path)))]
                kec_dipakai = kec_pilihan
            elif mode == "Folder per kecamatan (path)":
                sources = [(k, buka_sumber(v, v, os.path.getsize(v))) for k, v in folder_files.items()]
                kec_dipakai = None
            n_row_groups = max(sum(p_.n_groups for _, p_ in sources), 1)
            if kec_dipakai is not None and len(kec_dipakai) == 0:
                st.error("Pilih minimal satu kecamatan.")
                st.stop()
            per_batch_cap = max(sample_per_class // n_row_groups + 5, 5)
            rng = np.random.default_rng(42)

            reservoirs = {c: [] for c in CLASSES}
            seen = {c: 0 for c in CLASSES}

            progress = st.progress(0.0, text="Membaca & sampling data...")
            for i, df in enumerate(iter_frames(sources, kec_dipakai, want_kec=False)):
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
                "kecamatan": (list(folder_files) if mode == "Folder per kecamatan (path)" else (kec_pilihan if kec_pilihan is not None else "semua")),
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
                for i, df in enumerate(iter_frames(sources, kec_dipakai, want_kec=True)):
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
                        if output_path.lower().endswith(".csv"):
                            clean_batch.to_csv(output_path, mode="a" if writer else "w",
                                               header=writer is None, index=False)
                            writer = writer or "csv"
                        else:
                            table = pa.Table.from_pandas(clean_batch, preserve_index=False)
                            if writer is None:
                                writer = pq.ParquetWriter(output_path, table.schema)
                            writer.write_table(table)

                    progress2.progress(min((i + 1) / n_row_groups, 1.0), text=f"Row group {i+1}/{n_row_groups}")

                if writer is not None and writer != "csv":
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