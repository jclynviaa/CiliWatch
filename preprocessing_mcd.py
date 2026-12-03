import streamlit as st
from style import page_header, placeholder_content
from i18n import t
from input_data import input_banyak_file, input_file

page_header(
    t("Pra-pemrosesan (MCD)"),
)

st.caption(t(
    "Input: file parquet atau CSV ground truth (kolom NDVI, MNDWI, EVI, ENDISI, LABEL, dan KECAMATAN bila ada). "
    "Bisa lewat path atau browse file; untuk file besar (GB-an) gunakan path karena upload dibatasi ukurannya."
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
        # jumlah batch yang benar-benar dibaca iter_batches (bukan jumlah row group file)
        self.n_groups = max(-(-self.pf.metadata.num_rows // BATCH), 1)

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
    ["File per kecamatan", "File gabungan"], format_func=t,
    horizontal=True, key="mcd_mode",
)

file_path = ""
kec_pilihan = None  # None = tanpa filter
upload_files = {}   # {nama kecamatan: UploadedFile}
folder_files = {}   # {nama kecamatan: path file di disk}

def _kunci(teks):
    return "".join(ch for ch in str(teks).upper().replace(" ", "_") if ch.isalnum() or ch in "_-")


if mode == "File per kecamatan":
    import os as _osf
    _file_kec = input_banyak_file(
        t("Path folder berisi file per kecamatan (parquet/csv)"),
        t("File per kecamatan (parquet/csv), boleh beberapa sekaligus"),
        key="mcd_folder", types=["parquet", "csv"],
        placeholder=r"C:\SKRIPSI\DATA\Per_Kecamatan\parquet",
        help=t("Folder hasil Colab (Per_Kecamatan/parquet atau /csv). File dibaca langsung dari disk, "
               "tanpa upload, jadi aman untuk file berukuran GB."),
    )
    _peta = {}
    for _p in _file_kec:
        _peta.setdefault(_kunci(_osf.path.basename(_p).rsplit(".", 1)[0]), _p)

    # Kecamatan terisi otomatis dari nama file (mis. BOJONG_GEDE.parquet -> Bojong Gede); tetap bisa dikurangi/ditambah.
    _cocok = [k for k in DAFTAR_KECAMATAN if _kunci(k) in _peta]
    _kunci_daftar = {_kunci(k) for k in DAFTAR_KECAMATAN}
    _tak_dikenal = [_osf.path.basename(p) for kc, p in _peta.items() if kc not in _kunci_daftar]
    _dipilih = st.multiselect(
        t("Kecamatan yang dipakai"), options=DAFTAR_KECAMATAN, default=_cocok,
        key=f"mcd_kec_folder_{abs(hash(tuple(sorted(_peta))))}",
        help=t("Terisi otomatis sesuai nama file yang diunggah atau yang ada di folder "
               "(mis. BOJONG_GEDE.parquet untuk Bojong Gede). Hapus kecamatan yang tidak ingin diproses."),
    )
    if _tak_dikenal:
        st.warning(t("Nama file tidak cocok dengan kecamatan mana pun, jadi dilewati: ") + ", ".join(_tak_dikenal))
    _hilang_pilih = []
    for _k in _dipilih:
        if _kunci(_k) in _peta:
            folder_files[_k] = _peta[_kunci(_k)]
        else:
            _hilang_pilih.append(_k)
    if _dipilih and not _file_kec:
        st.caption(t("Isi path folder atau upload file di atas supaya file kecamatan terpilih bisa ditemukan."))
    if _file_kec and _hilang_pilih:
        st.warning(t("File tidak ditemukan untuk: ") + ", ".join(_hilang_pilih))
    if folder_files:
        _mb = sum(_osf.path.getsize(v) for v in folder_files.values()) / 1e6
        st.caption(t("{n} kecamatan siap — total {mb} MB, dibaca bertahap dari disk.", n=len(folder_files), mb=f"{_mb:,.0f}"))

else:
    file_path = input_file(
        t("File ground truth (parquet/csv)"), key="mcd_file_path", types=["parquet", "csv"],
        placeholder=r"C:\SKRIPSI\DATA\groundtruth_gabungan.parquet",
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
if mode == "File gabungan" and file_path and _os.path.isfile(file_path):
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

import tempfile as _tmp
from pathlib import Path as _Path

_FOLDER_TERAKHIR = _Path(__file__).resolve().parent / "mcd_folder_terakhir.txt"  # folder output MCD terakhir


def _rekomendasi_output():
    """Path output yang disarankan: folder output terakhir (atau folder data input), nama file sesuai data terpilih."""
    folder = ""
    try:
        folder = _FOLDER_TERAKHIR.read_text(encoding="utf-8").strip()
    except OSError:
        pass
    if not _os.path.isdir(folder):
        sumber = next(iter(folder_files.values()), "") if mode == "File per kecamatan" else file_path
        folder = _os.path.dirname(sumber) if sumber else ""
        # file hasil upload ada di folder sementara, jangan disarankan sebagai tempat simpan
        if not folder or _os.path.abspath(folder).startswith(_os.path.join(_tmp.gettempdir(), "ciliwatch_upload")):
            folder = r"C:\SKRIPSI\DATA"
    if mode == "File per kecamatan":
        if not folder_files:
            return ""
        nama = (_kunci(next(iter(folder_files))) if len(folder_files) == 1
                else f"groundtruth_{len(folder_files)}kec")
    else:
        if not file_path:
            return ""
        nama = _os.path.splitext(_os.path.basename(file_path))[0]
        if kec_pilihan:
            nama += f"_{_kunci(kec_pilihan[0])}" if len(kec_pilihan) == 1 else f"_{len(kec_pilihan)}kec"
    dasar = _os.path.join(folder, f"{nama}_bersih_mcd")
    path, i = dasar + ".parquet", 2
    while _os.path.exists(path):  # jangan menimpa hasil sebelumnya
        path, i = f"{dasar}_{i}.parquet", i + 1
    return path


# Isi otomatis dengan rekomendasi; kalau path sudah diubah sendiri, isiannya tidak ditimpa.
_rekom = _rekomendasi_output()
if st.session_state.get("mcd_output_path", "") in ("", st.session_state.get("_mcd_output_rekom")):
    st.session_state["mcd_output_path"] = _rekom
st.session_state["_mcd_output_rekom"] = _rekom
output_path = st.text_input(
    t("Path untuk menyimpan hasil bersih (inlier saja) — (parquet/csv)"),
    placeholder=r"C:\SKRIPSI\DATA\groundtruth_bersih_mcd.parquet",
    key="mcd_output_path",
    help=t("Terisi otomatis: folder mengikuti tempat simpan terakhir, nama file mengikuti data yang dipilih. "
           "Boleh diubah sesuai kebutuhan."),
).strip().strip('"')
# Tanpa ekstensi, file tetap ditulis sebagai parquet tapi tidak terlihat di Browse file (filter parquet/csv)
if output_path and not output_path.lower().endswith((".parquet", ".csv")):
    output_path += ".parquet"
    st.caption(t("Hasil akan disimpan sebagai `{path}`.", path=output_path))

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
    if mode == "File gabungan" and not file_path:
        st.error(t("Isi path file parquet terlebih dahulu."))
    elif mode == "File per kecamatan" and not folder_files:
        st.error(t("Isi path folder lalu pilih minimal satu kecamatan."))
    else:
        try:
            import os
            if mode == "File gabungan" and not os.path.isfile(file_path):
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

            if mode == "File gabungan":
                sources = [(None, buka_sumber(file_path, file_path, os.path.getsize(file_path)))]
                kec_dipakai = kec_pilihan
            elif mode == "File per kecamatan":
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

            def _teks_batch(tahap, i):
                # total batch CSV hanya perkiraan dari ukuran file; bila terlampaui, tampilkan nomor batch saja
                if i <= n_row_groups:
                    return t("{tahap} — batch {i}/{n}", tahap=tahap, i=i, n=n_row_groups)
                return t("{tahap} — batch {i}", tahap=tahap, i=i)

            tahap1 = t("Tahap 1/3: membaca & sampling data")
            progress = st.progress(0.0, text=tahap1 + "...")
            for i, df in enumerate(iter_frames(sources, kec_dipakai, want_kec=False)):
                df = df.dropna(subset=FEATURES + ["LABEL"])
                X_b = df[FEATURES].to_numpy(dtype=np.float64)
                n_stat += len(X_b)
                jumlah_jml += X_b.sum(axis=0)
                jumlah_kuadrat += (X_b ** 2).sum(axis=0)
                label = normalize_label(df["LABEL"]).to_numpy()
                for c in CLASSES:
                    res.tambah(c, X_b[label == c])
                progress.progress(min((i + 1) / n_row_groups, 1.0), text=_teks_batch(tahap1, i + 1))
            progress.progress(1.0, text=t("Tahap 2/3: fitting MCD per kelas..."))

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
                "kecamatan": (list(folder_files) if mode == "File per kecamatan" else (kec_pilihan if kec_pilihan is not None else "semua")),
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
            progress.empty()

            # --- Tahap 3: scan ulang SELURUH file, terapkan ambang, simpan semua inlier ---
            if mcd_models and output_path:
                total_inlier = {c: 0 for c in CLASSES}
                total_outlier = {c: 0 for c in CLASSES}
                writer = None

                tahap3 = t("Tahap 3/3: menerapkan threshold & menyimpan inlier")
                progress2 = st.progress(0.0, text=tahap3 + "...")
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

                    progress2.progress(min((i + 1) / n_row_groups, 1.0), text=_teks_batch(tahap3, i + 1))

                if writer is not None and writer != "csv":
                    writer.close()
                progress2.empty()

                result["total_inlier"] = total_inlier
                result["total_outlier"] = total_outlier
                try:  # folder ini jadi rekomendasi tempat simpan berikutnya
                    _FOLDER_TERAKHIR.write_text(_os.path.dirname(_os.path.abspath(output_path)), encoding="utf-8")
                except OSError:
                    pass
            elif mcd_models and not output_path:
                st.warning(t("Isi path output untuk menjalankan tahap penerapan threshold ke seluruh dataset."))

            # Simpan ke session_state supaya tetap tampil walau pindah halaman
            st.session_state["mcd_result"] = result

        except ImportError as e:
            st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install pyarrow scikit-learn scipy pandas numpy"))
        except Exception as e:
            st.error(t("Terjadi kesalahan: {e}", e=e))
        finally:
            # bar kemajuan jangan tertinggal bila proses berhenti di tengah (error / dibatalkan)
            for _bar in ("progress", "progress2"):
                if _bar in locals():
                    locals()[_bar].empty()

# Tampilkan hasil terakhir (tetap ada walau pindah halaman & balik lagi,
# karena disimpan di session_state — hilang cuma kalau browser di-refresh)
if "mcd_result" in st.session_state:
    render_result(st.session_state["mcd_result"])