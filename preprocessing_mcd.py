import streamlit as st
from style import page_header, placeholder_content
from i18n import t

page_header(
    t("Pra-pemrosesan (MCD)"),
)

st.caption(t(
    "Input: file parquet atau CSV ground truth (kolom NDVI, MNDWI, EVI, ENDISI, LABEL, dan KECAMATAN bila ada). "
    "Karena ukurannya besar (GB-an), diarahkan lewat path file, bukan upload."
))

FEATURES = ["NDVI", "MNDWI", "EVI", "ENDISI"]
CLASSES = ["Pervious", "Half-Pervious", "Impervious"]
BATCH = 200_000  # sama dengan BATCH_SIZE di notebook Colab (batas batch ikut menentukan urutan angka acak)
_NORM_MAP = {c.strip().lower().replace(" ", "-"): c for c in CLASSES}


def normalize_label(series):
    """Cocokkan label apa adanya (beda kapitalisasi/spasi/strip) ke 3 kelas standar."""
    return series.astype(str).str.strip().str.lower().str.replace(" ", "-").map(_NORM_MAP)


from daftar_kecamatan import DAFTAR_KECAMATAN


class _PQSource:
    """Sumber parquet (path atau bytes) — dibaca per batch."""
    def __init__(self, src):
        import pyarrow.parquet as pq
        self.pf = pq.ParquetFile(src)
        self.names = list(self.pf.schema_arrow.names)
        self.n_groups = self.pf.metadata.num_row_groups

    def frames(self, cols):
        for batch in self.pf.iter_batches(batch_size=BATCH, columns=cols):
            yield batch.to_pandas()


class _CSVSource:
    """Sumber CSV (path atau bytes) — dibaca per chunk."""
    def __init__(self, src, ukuran):
        import pandas as pd
        self.src = src
        self.names = list(pd.read_csv(src, nrows=0).columns)
        if hasattr(src, "seek"):
            src.seek(0)
        self.n_groups = max(int(ukuran // (60 * BATCH)), 1)  # perkiraan jumlah chunk

    def frames(self, cols):
        import pandas as pd
        if hasattr(self.src, "seek"):
            self.src.seek(0)
        for chunk in pd.read_csv(self.src, usecols=cols, chunksize=BATCH):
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
    st.success(t("Dijalankan pada {waktu} — selesai membaca {n} baris dari file.", waktu=r['waktu'], n=f"{r['total_baris']:,}"))
    _kc = r.get("kecamatan", "semua")
    st.caption(t("Kecamatan dipakai: ") + (t("semua kecamatan di file") if _kc == "semua" else ", ".join(_kc)))

    st.write(t("**Hasil Fitting MCD per Kelas (dari sampel)**"))
    cols = st.columns(len(CLASSES))
    for col, c in zip(cols, CLASSES):
        with col:
            if c in r["sample_outlier"]:
                st.metric(t("{c} — Outlier (di sampel)", c=c), f"{r['sample_outlier'][c]:,} / {r['sample_size'][c]:,}")
            else:
                st.warning(t("{c}: sampel terlalu sedikit.", c=c))

    if r.get("total_inlier"):
        st.write(t("**Hasil Akhir — Inlier vs Outlier (seluruh dataset)**"))
        cols2 = st.columns(len(CLASSES))
        for col, c in zip(cols2, CLASSES):
            with col:
                st.metric(f"{c} — Inlier", f"{r['total_inlier'].get(c, 0):,}")
                st.metric(f"{c} — Outlier", f"{r['total_outlier'].get(c, 0):,}")

        st.info(t(
            "Dataset bersih (semua inlier, {n} baris) "
            "disimpan ke: `{path}` — siap dipakai di Latih Model Klasifikasi.",
            n=f"{sum(r['total_inlier'].values()):,}", path=r['output_path'],
        ))


mode = st.radio(
    t("Sumber data"),
    ["Folder per kecamatan (path)", "Path file gabungan"], format_func=t,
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
        t("Path folder berisi file per kecamatan (parquet/csv)"),
        placeholder=r"C:\SKRIPSI\DATA\Per_Kecamatan\parquet",
        key="mcd_folder",
        help=t("Folder hasil Colab (Per_Kecamatan/parquet atau /csv). File dibaca langsung dari disk, "
               "tanpa upload, jadi aman untuk file berukuran GB."),
    )
    _peta = {}
    _folder_ok = bool(_folder) and _osf.path.isdir(_folder)
    if _folder_ok:
        for _fn in sorted(_osf.listdir(_folder)):
            if _fn.lower().endswith((".parquet", ".csv")):
                _peta.setdefault(_kunci(_fn.rsplit(".", 1)[0]), _osf.path.join(_folder, _fn))
    elif _folder:
        st.error(t("Folder tidak ditemukan."))

    # Dropdown selalu tampil dengan 42 kecamatan; kecamatan tanpa file di folder ditandai saat dipilih.
    _dipilih = st.multiselect(
        t("Kecamatan yang dipakai"), options=DAFTAR_KECAMATAN, key="mcd_kec_folder",
        help=t("Pilih satu atau beberapa kecamatan. File-nya dicari di folder di atas "
               "(mis. BOJONG_GEDE.parquet untuk Bojong Gede)."),
    )
    _hilang_pilih = []
    for _k in _dipilih:
        if _kunci(_k) in _peta:
            folder_files[_k] = _peta[_kunci(_k)]
        else:
            _hilang_pilih.append(_k)
    if _dipilih and not _folder_ok and not _folder:
        st.caption(t("Isi path folder di atas supaya file kecamatan terpilih bisa ditemukan."))
    if _folder_ok and _hilang_pilih:
        st.warning(t("File tidak ditemukan di folder untuk: ") + ", ".join(_hilang_pilih))
    if folder_files:
        _mb = sum(_osf.path.getsize(v) for v in folder_files.values()) / 1e6
        st.caption(t("{n} kecamatan siap — total {mb} MB, dibaca bertahap dari disk.", n=len(folder_files), mb=f"{_mb:,.0f}"))

else:
    file_path = st.text_input(
        t("Path file ground truth — (parquet/csv)"),
        placeholder=r"C:\SKRIPSI\DATA\groundtruth_gabungan.parquet",
        key="mcd_file_path",
    )

@st.cache_data(show_spinner=t("Membaca daftar kecamatan dari file..."))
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
        st.warning(t("Gagal membaca daftar kecamatan: {e}", e=_e))
    if _daftar:
        kec_pilihan = st.multiselect(
            t("Kecamatan yang dipakai"),
            options=_daftar,
            default=_daftar,
            key=f"mcd_kecamatan_{abs(hash(file_path))}",
            help=t("Hanya baris dari kecamatan terpilih yang diproses MCD dan masuk ke file hasil bersih. "
                   "Hasil ini otomatis menjadi input Latih Model Klasifikasi."),
        )
        if len(kec_pilihan) == len(_daftar):
            kec_pilihan = None  # semua dipilih = tanpa filter
    else:
        st.caption(t("File ini tidak memiliki kolom KECAMATAN — seluruh data diproses."))

output_path = st.text_input(
    t("Path untuk menyimpan hasil bersih (inlier saja) — (parquet/csv)"),
    placeholder=r"C:\SKRIPSI\DATA\groundtruth_bersih_mcd.parquet",
    key="mcd_output_path",
)

sample_per_class = st.select_slider(
    t("Maks. sampel per kelas untuk fitting MCD"),
    options=[5000, 10000, 20000, 50000, 100000],
    value=20000,
    key="mcd_sample_per_class",
    help=t("Dataset bisa ratusan juta baris, tidak mungkin di-load penuh. MCD di-fit dari sampel acak "
           "representatif per kelas agar tetap ringan diproses."),
)

st.caption(t(
    "Minimum Covariance Determinant (MCD) mengestimasi pusat dan sebaran data secara robust terhadap outlier. "
    "Setiap observasi dinilai dari jarak Mahalanobis robust terhadap distribusi kelasnya, dan ditandai sebagai "
    "outlier jika melampaui ambang chi-square pada tingkat signifikansi 2,5%. Parameter metode ini bersifat tetap."
))

if st.button(t("Jalankan Deteksi Outlier (MCD)"), type="primary"):
    if mode == "Path file gabungan" and not file_path:
        st.error(t("Isi path file parquet terlebih dahulu."))
    elif mode == "Folder per kecamatan (path)" and not folder_files:
        st.error(t("Isi path folder lalu pilih minimal satu kecamatan."))
    else:
        try:
            import os
            if mode == "Path file gabungan" and not os.path.isfile(file_path):
                st.error(t("File tidak ditemukan: `{path}`", path=file_path))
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
                st.error(t("Pilih minimal satu kecamatan."))
                st.stop()
            # Alur disamakan PERSIS dengan notebook Colab (MCD full-streaming):
            #  Tahap 1: satu kali scan -> mean/std GLOBAL semua baris + reservoir sampling per kelas
            #           (kapasitas = sample_per_class, seed 42, urutan kelas = CLASSES di tiap batch);
            #  Tahap 2: fitur sampel distandarisasi pakai mean/std global, lalu MinCovDet(random_state=42) per kelas;
            #  Tahap 3: scan ulang, jarak robust dari fitur float32 terstandarisasi, outlier bila RD > sqrt(chi2 0,975);
            #           inlier ditulis per batch, dikelompokkan per kelas (urutan CLASSES) — sama seperti file Colab.
            from sampling import Reservoir
            res = Reservoir(sample_per_class, len(FEATURES), seed=42, dtype=np.float64)
            jumlah_jml = np.zeros(len(FEATURES), dtype=np.float64)
            jumlah_kuadrat = np.zeros(len(FEATURES), dtype=np.float64)
            n_stat = 0

            def _siapkan(df):
                df = df.dropna(subset=FEATURES + ["LABEL"])
                df["LABEL"] = normalize_label(df["LABEL"])
                return df

            progress = st.progress(0.0, text=t("Membaca & sampling data..."))
            for i, df in enumerate(iter_frames(sources, kec_dipakai, want_kec=False)):
                df = df.dropna(subset=FEATURES + ["LABEL"])
                X_b = df[FEATURES].to_numpy(dtype=np.float64)
                n_stat += len(X_b)
                jumlah_jml += X_b.sum(axis=0)
                jumlah_kuadrat += (X_b ** 2).sum(axis=0)
                label = normalize_label(df["LABEL"]).to_numpy()
                for c in CLASSES:
                    res.tambah(c, X_b[label == c])
                progress.progress(min((i + 1) / n_row_groups, 1.0), text=f"Batch {i+1}/{n_row_groups}")
            progress.empty()

            if n_stat == 0:
                st.error(t("Tidak ada data yang bisa disampling dari file ini."))
                st.stop()
            mean_global = jumlah_jml / n_stat
            std_global = np.sqrt(jumlah_kuadrat / n_stat - mean_global ** 2)
            ambang_rd = np.sqrt(chi2.ppf(0.975, df=len(FEATURES)))
            sampel = res.hasil()

            result = {
                "waktu": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_baris": int(n_stat),
                "sample_outlier": {},
                "sample_size": {},
                "output_path": output_path,
                "kecamatan": (list(folder_files) if mode == "Folder per kecamatan (path)" else (kec_pilihan if kec_pilihan is not None else "semua")),
            }

            mcd_models = {}
            for c in CLASSES:
                X = sampel.get(c)
                if X is None or len(X) < 20:
                    continue
                X_s = (X - mean_global) / std_global
                mcd = MinCovDet(random_state=42).fit(X_s)  # support_fraction bawaan: h = (n+p+1)/2, sesuai skripsi
                mcd_models[c] = mcd
                result["sample_outlier"][c] = int((np.sqrt(mcd.mahalanobis(X_s)) > ambang_rd).sum())
                result["sample_size"][c] = len(X)

            # --- Tahap 3: scan ulang SELURUH file, terapkan ambang, simpan semua inlier ---
            if mcd_models and output_path:
                total_inlier = {c: 0 for c in CLASSES}
                total_outlier = {c: 0 for c in CLASSES}
                writer = None

                progress2 = st.progress(0.0, text=t("Menerapkan threshold ke seluruh dataset..."))
                for i, df in enumerate(iter_frames(sources, kec_dipakai, want_kec=True)):
                    df = _siapkan(df)
                    bagian = []
                    for c in CLASSES:
                        if c not in mcd_models:
                            continue
                        sub = df[df["LABEL"] == c]
                        if len(sub) == 0:
                            continue
                        X_s = ((sub[FEATURES].to_numpy(dtype=np.float32) - mean_global) / std_global).astype(np.float32)
                        is_out = np.sqrt(mcd_models[c].mahalanobis(X_s)) > ambang_rd
                        total_outlier[c] += int(is_out.sum())
                        total_inlier[c] += int((~is_out).sum())
                        bagian.append(sub[~is_out])

                    clean_batch = pd.concat(bagian, ignore_index=True) if bagian else None
                    if clean_batch is not None and len(clean_batch) > 0:
                        clean_batch = clean_batch.astype({f: np.float32 for f in FEATURES})
                        if output_path.lower().endswith(".csv"):
                            clean_batch.to_csv(output_path, mode="a" if writer else "w",
                                               header=writer is None, index=False)
                            writer = writer or "csv"
                        else:
                            table = pa.Table.from_pandas(clean_batch, preserve_index=False)
                            if writer is None:
                                writer = pq.ParquetWriter(output_path, table.schema)
                            writer.write_table(table)

                    progress2.progress(min((i + 1) / n_row_groups, 1.0), text=f"Batch {i+1}/{n_row_groups}")

                if writer is not None and writer != "csv":
                    writer.close()
                progress2.empty()

                result["total_inlier"] = total_inlier
                result["total_outlier"] = total_outlier
            elif mcd_models and not output_path:
                st.warning(t("Isi path output untuk menjalankan tahap penerapan threshold ke seluruh dataset."))

            # Simpan ke session_state supaya tetap tampil walau pindah halaman
            st.session_state["mcd_result"] = result

        except ImportError as e:
            st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install pyarrow scikit-learn scipy pandas numpy"))
        except Exception as e:
            st.error(t("Terjadi kesalahan: {e}", e=e))

# Tampilkan hasil terakhir (tetap ada walau pindah halaman & balik lagi,
# karena disimpan di session_state — hilang cuma kalau browser di-refresh)
if "mcd_result" in st.session_state:
    render_result(st.session_state["mcd_result"])