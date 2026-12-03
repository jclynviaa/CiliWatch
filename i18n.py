"""i18n.py — pilihan bahasa (Indonesia / English) untuk seluruh UI CiliWatch.

Teks UI ditulis dalam bahasa Indonesia di kode dan dibungkus t("..."). Bila bahasa = English,
t() mengembalikan terjemahannya dari kamus EN di bawah. Teks yang belum ada di EN tetap tampil
dalam bahasa Indonesia (tidak error). Teks berisi nilai dinamis memakai placeholder:
    t("Akun {nama} dihapus.", nama=u)
"""
import streamlit as st
import streamlit.components.v1 as components

BAHASA = {"id": "Indonesia", "en": "English"}
COOKIE_BAHASA = "ciliwatch_lang"


def bahasa() -> str:
    """Kode bahasa aktif: 'id' atau 'en'. Sesi baru mengambil pilihan terakhir dari cookie."""
    if "bahasa" not in st.session_state:
        try:
            dari_cookie = st.context.cookies.get(COOKIE_BAHASA)
        except Exception:
            dari_cookie = None
        st.session_state["bahasa"] = dari_cookie if dari_cookie in BAHASA else "id"
    return st.session_state["bahasa"]


def t(teks: str, **isi) -> str:
    if bahasa() == "en":
        teks = EN.get(teks, teks)
    return teks.format(**isi) if isi else teks


def pilih_bahasa(key: str = "pilih_bahasa"):
    """Dua tombol ID / EN. Pilihan disimpan di session_state + cookie browser.
    Key-nya diawali "pilih_bahasa" supaya kena gaya tombol di style.py / auth.py."""
    st.session_state[key] = bahasa()

    def _ganti():
        st.session_state["bahasa"] = st.session_state[key]
        st.session_state["_cookie_bahasa"] = st.session_state[key]

    st.segmented_control(
        "Bahasa / Language", list(BAHASA), format_func=str.upper, required=True,
        key=key, on_change=_ganti, label_visibility="collapsed", width="stretch",
    )


def terapkan_cookie_bahasa():
    """Panggil di MyApp.py setiap run: simpan pilihan bahasa ke cookie supaya bertahan setelah refresh."""
    kode = st.session_state.pop("_cookie_bahasa", None)
    if kode:
        components.html(
            f'<script>window.parent.document.cookie = "{COOKIE_BAHASA}={kode}; path=/; '
            f'max-age={365 * 86400}; SameSite=Lax";</script>',
            height=0,
        )


# Teks bawaan st.file_uploader ditulis langsung di frontend Streamlit (selalu bahasa Inggris),
# jadi diterjemahkan di browser: teks asli disimpan supaya bisa dikembalikan saat bahasa = English.
_UPLOADER_JS = r"""
<script>
const w = window.parent, d = w.document;
const id = "@@BAHASA@@" === "id";
// Pesan error tampil sebagai tooltip di luar kotak uploader, jadi dicari di seluruh halaman.
const PESAN = [
  [/^File must be (.+) or smaller\.$/, "Ukuran file melebihi batas $1."],
  [/^(.+) files are not allowed\.$/, "File $1 tidak diizinkan."],
  [/^File size is too small\.$/, "Ukuran file terlalu kecil."],
  [/^Only one file is allowed\.$/, "Hanya boleh satu file."],
  [/^Unexpected error\. Please try again\.$/, "Terjadi kesalahan. Silakan coba lagi."],
];
// Teks umum ini hanya diganti di dalam kotak uploader.
const UPLOADER = [
  [/^Drag and drop (files|a file) here$/, "Seret dan lepas file di sini"],
  [/^Drag and drop directories here$/, "Seret dan lepas folder di sini"],
  [/^Upload directories$/, "Unggah folder"],
  [/^Upload$/, "Unggah"],
  [/^Add files$/, "Tambah file"],
  [/^(.+) per file$/, "Maks. $1 per file"],
];
const diganti = w.__cwDiganti || (w.__cwDiganti = new Set());
const ganti = (n, aturan) => {
  const asli = n.__cwAsli !== undefined && n.nodeValue === n.__cwHasil ? n.__cwAsli : n.nodeValue;
  for (const [re, isi] of aturan) {
    if (re.test(asli.trim())) {
      const hasil = asli.trim().replace(re, isi);
      if (n.nodeValue !== hasil) { n.__cwAsli = asli; n.__cwHasil = hasil; n.nodeValue = hasil; diganti.add(n); }
      return;
    }
  }
};
const telusuri = (akar, aturan) => {
  if (akar.nodeType === 3) return ganti(akar, aturan);
  const it = d.createTreeWalker(akar, w.NodeFilter.SHOW_TEXT);
  for (let n = it.nextNode(); n; n = it.nextNode()) ganti(n, aturan);
};
const semuaUploader = () =>
  d.querySelectorAll('[data-testid="stFileUploader"]').forEach(el => telusuri(el, PESAN.concat(UPLOADER)));
// Observer dipasang ulang tiap rerun: iframe lama bisa sudah dibuang beserta fungsinya.
if (w.__cwObserver) w.__cwObserver.disconnect();
if (id) {
  w.__cwObserver = new w.MutationObserver(catatan => {
    for (const c of catatan) {
      if (c.type === "characterData") telusuri(c.target, PESAN);
      c.addedNodes.forEach(n => telusuri(n, PESAN));
    }
    semuaUploader();
  });
  w.__cwObserver.observe(d.body, {childList: true, subtree: true, characterData: true});
  telusuri(d.body, PESAN);
  semuaUploader();
} else {
  w.__cwObserver = null;
  diganti.forEach(n => { if (n.nodeValue === n.__cwHasil) n.nodeValue = n.__cwAsli; });
  diganti.clear();
}
</script>
"""


def terjemahkan_uploader():
    """Panggil di MyApp.py setiap run: terjemahkan teks bawaan st.file_uploader sesuai bahasa aktif."""
    components.html(_UPLOADER_JS.replace("@@BAHASA@@", bahasa()), height=0)


# ============================================================
# KAMUS TERJEMAHAN — teks Indonesia (persis seperti di kode) -> English
# ============================================================
EN = {
    # ---------------- Umum / menu / header / footer ----------------
    "Klasifikasi & Prediksi Infiltrasi DAS Ciliwung": "Ciliwung Watershed Infiltration Classification & Prediction",
    "Klasifikasi & Prediksi Infiltrasi Air DAS Ciliwung": "Ciliwung Watershed Water Infiltration Classification & Prediction",
    "Teknik Informatika, Universitas Tarumanagara": "Informatics Engineering, Tarumanagara University",
    "Umum": "General",
    "Informasi": "Information",
    "Kelola Pengguna": "Manage Users",
    "Peran: {peran}": "Role: {peran}",
    "Keluar": "Logout",
    "👤 Masuk": "👤 Log In",
    "Konten modul ini masih dalam pengembangan.": "This module's content is still under development.",
    "Latih": "Train",
    "Riwayat": "History",
    "Beranda": "Home",
    "Tentang": "About",
    "Bantuan": "Help",
    "Persiapan Data": "Data Preparation",
    "Klasifikasi": "Classification",
    "Pra-pemrosesan (MCD)": "Pre-processing (MCD)",
    "Latih Model Klasifikasi": "Train Classification Model",
    "Evaluasi Model Klasifikasi": "Evaluate Classification Model",
    "Klasifikasi Tutupan Lahan": "Land Cover Classification",
    "Latih Model Infiltrasi": "Train Infiltration Model",
    "Evaluasi Model Infiltrasi": "Evaluate Infiltration Model",
    "Prediksi Infiltrasi": "Infiltration Prediction",
    "Informasi Model": "Model Information",
    "2. Latih Model Klasifikasi": "2. Train Classification Model",
    "3. Evaluasi Model Klasifikasi": "3. Evaluate Classification Model",
    "4. Klasifikasi Tutupan Lahan": "4. Land Cover Classification",
    "1. Latih Model Infiltrasi": "1. Train Infiltration Model",
    "2. Evaluasi Model Infiltrasi": "2. Evaluate Infiltration Model",
    "3. Prediksi Infiltrasi": "3. Infiltration Prediction",
    "Prediksi": "Prediction",
    "Aktual": "Actual",
    "Kecamatan": "District",
    "Jumlah Data": "Data Count",
    "Kelas": "Class",
    "Nilai": "Value",
    "Metrik": "Metric",
    "Periode": "Period",
    "Tanggal": "Date",
    "Tahun": "Year",
    "Sumber": "Source",
    "Jenis": "Type",
    "Waktu": "Time",
    "Nama Model": "Model Name",
    "Sampel/Kelas (maks)": "Samples/Class (max)",
    "Train Ratio (%)": "Train Ratio (%)",
    "Data Uji": "Test Data",
    "Durasi (detik)": "Duration (seconds)",
    "Tanggal Dilatih": "Trained On",
    "Tidak dapat terhubung ke database: {e}": "Could not connect to the database: {e}",
    "Terjadi kesalahan: {e}": "An error occurred: {e}",
    "Citra ini tidak punya piksel valid, jadi tidak bisa diklasifikasi. "
    "Band yang kosong: {band}. Periksa atau unduh ulang file tersebut.":
        "This image has no valid pixels, so it cannot be classified. "
        "Empty bands: {band}. Check or re-download those files.",
    "Library belum lengkap ({e}). Jalankan: `{cmd}`.": "Missing libraries ({e}). Run: `{cmd}`.",
    "Lihat dalam bentuk tabel": "View as table",
    "Aktual: {c}": "Actual: {c}",
    "Prediksi: {c}": "Predicted: {c}",
    "Pilih minimal satu kecamatan.": "Select at least one district.",
    "File tidak ditemukan: `{path}`": "File not found: `{path}`",
    "Kecamatan yang dipakai": "Districts to use",
    "Membaca daftar kecamatan dari file...": "Reading the district list from the file...",
    "Gagal membaca daftar kecamatan: {e}": "Failed to read the district list: {e}",
    "Sumber data": "Data source",
    "Sumber model": "Model source",
    "Model tersimpan": "Saved model",
    "Upload file (.joblib)": "Upload file (.joblib)",
    "Download Model (.joblib)": "Download Model (.joblib)",
    "Folder tidak ditemukan.": "Folder not found.",
    "Kecamatan / Segmen DAS": "District / Watershed Segment",
    "Belum ada riwayat evaluasi.": "No evaluation history yet.",
    "Pilih model di atas untuk melihat informasinya.": "Select a model above to see its information.",
    "**Model:** {nama}": "**Model:** {nama}",
    "Evaluasi Model": "Evaluate Model",
    "Hasil Evaluasi": "Evaluation Results",
    "Gagal menyimpan model ke database: {e}": "Failed to save the model to the database: {e}",
    "Terjadi kesalahan saat melatih model: {e}": "An error occurred while training the model: {e}",
    "Tahap 1/3: membaca & sampling data": "Step 1/3: reading & sampling data",
    "Tahap 2/3: fitting MCD per kelas...": "Step 2/3: fitting MCD per class...",
    "Tahap 3/3: menerapkan threshold & menyimpan inlier": "Step 3/3: applying the threshold & saving inliers",
    "{tahap} — batch {i}/{n}": "{tahap} — batch {i}/{n}",
    "{tahap} — batch {i}": "{tahap} — batch {i}",
    "**Performa Saat Pelatihan (Benchmark)**": "**Training Performance (Benchmark)**",
    "#### 💡 Penjelasan Hasil (Output Explanation)": "#### 💡 Output Explanation",

    # ---------------- Login / Register / auth ----------------
    "Masuk": "Sign in",
    "Daftar": "Register",
    "Selamat datang di": "Welcome to",
    "Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung berdasarkan tutupan lahan, "
    "menggunakan SVM untuk klasifikasi dan GRU untuk prediksi, dengan pre-processing "
    "Minimum Covariance Determinant (MCD).":
        "Land-cover-based water infiltration classification and prediction for the Ciliwung watershed, "
        "using SVM for classification and GRU for prediction, with Minimum Covariance Determinant (MCD) "
        "pre-processing.",
    "Email atau Username": "Email or Username",
    "Password kamu": "Your password",
    "MASUK": "LOG IN",
    "Belum punya akun?": "Don't have an account yet?",
    "Daftar di sini!": "Register here!",
    "Buat akun": "Create account",
    "Username kamu": "Your username",
    "Minimal 8 karakter": "Minimum 8 characters",
    "Konfirmasi Password": "Confirm Password",
    "Ulangi password kamu": "Repeat your password",
    "DAFTAR": "REGISTER",
    "Sudah punya akun?": "Already have an account?",
    "Masuk di sini!": "Log in here!",
    "← Kembali ke Beranda": "← Back to Home",
    "Akun berhasil dibuat. Silakan login.": "Account created. Please log in.",
    "Akun berhasil dibuat. Email konfirmasi sudah dikirim, silakan login.":
        "Account created. A confirmation email has been sent, please log in.",
    "Username minimal 3 karakter.": "Username must be at least 3 characters.",
    "Username hanya boleh huruf, angka, titik, strip, dan underscore.":
        "Username may only contain letters, numbers, dots, hyphens, and underscores.",
    "Format email tidak valid.": "Invalid email format.",
    "Password minimal 8 karakter.": "Password must be at least 8 characters.",
    "Konfirmasi password tidak sama.": "Password confirmation does not match.",
    "Username atau email sudah terdaftar.": "Username or email is already registered.",
    "Gagal menyimpan akun ke database: {e}": "Failed to save the account to the database: {e}",
    "Isi username/email dan password.": "Enter your username/email and password.",
    "Username/email atau password salah.": "Incorrect username/email or password.",
    "Pengguna tidak ditemukan.": "User not found.",
    "Akun admin tidak bisa dihapus.": "The admin account cannot be deleted.",
    "Akun {nama} dihapus.": "Account {nama} deleted.",

    # ---------------- Kelola Pengguna ----------------
    "Halaman ini hanya untuk admin.": "This page is for admins only.",
    "Tidak dapat membaca daftar pengguna: {e}": "Could not read the user list: {e}",
    "**{n} akun terdaftar**": "**{n} registered accounts**",
    "Peran": "Role",
    "Dibuat": "Created",
    "Peran ditentukan dari username: hanya akun bernama `admin` yang menjadi admin, akun lain berperan user.":
        "The role is determined by the username: only the account named `admin` is an admin; all other accounts are users.",
    "Pilih akun": "Select account",
    "**Hapus akun**": "**Delete account**",
    "Ya, hapus akun {nama}": "Yes, delete account {nama}",
    "Hapus Akun": "Delete Account",

    # ---------------- Home / About / Help ----------------
    "Halaman utama sistem: akses ke seluruh modul serta gambaran umum sistem.":
        "The system's main page: access to every module and an overview of the system.",
    "Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung": "Ciliwung Watershed Water Infiltration Classification and Prediction",
    "Berdasarkan tutupan lahan, menggunakan Support Vector Machine (SVM) untuk klasifikasi tutupan lahan dan "
    "Gated Recurrent Unit (GRU) untuk prediksi infiltrasi, dengan pre-processing Minimum Covariance Determinant "
    "(MCD) untuk menangani outlier pada data ground truth.":
        "Based on land cover, using a Support Vector Machine (SVM) for land cover classification and a Gated "
        "Recurrent Unit (GRU) for infiltration prediction, with Minimum Covariance Determinant (MCD) pre-processing "
        "to handle outliers in the ground truth data.",
    "Pra-pemrosesan MCD membersihkan outlier dari dataset ground truth (NDVI, MNDWI, EVI, ENDISI) sebelum dipakai "
    "untuk training.":
        "MCD pre-processing removes outliers from the ground truth dataset (NDVI, MNDWI, EVI, ENDISI) before it is "
        "used for training.",
    "Melatih dan mengevaluasi model SVM, lalu mengklasifikasikan tutupan lahan (pervious, half-pervious, "
    "impervious) dari citra Sentinel-2.":
        "Train and evaluate SVM models, then classify land cover (pervious, half-pervious, impervious) from "
        "Sentinel-2 imagery.",
    "Melatih dan mengevaluasi model GRU, lalu memprediksi nilai infiltrasi (S) DAS Ciliwung per kecamatan untuk "
    "tahun berikutnya.":
        "Train and evaluate GRU models, then predict the infiltration value (S) of the Ciliwung watershed per "
        "district for the next year.",
    "Informasi mengenai sistem dan penelitian ini.": "Information about this system and research.",
    "<b>Judul:</b> Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung Berdasarkan Tutupan Lahan Menggunakan "
    "SVM dan GRU dengan Pre-Processing Minimum Covariance Determinant":
        "<b>Title:</b> Land-Cover-Based Water Infiltration Classification and Prediction for the Ciliwung "
        "Watershed Using SVM and GRU with Minimum Covariance Determinant Pre-Processing",
    "<b>Disusun oleh:</b> Jocelyn Novia — Program Studi Teknik Informatika, Fakultas Teknologi Informasi, "
    "Universitas Tarumanagara":
        "<b>Author:</b> Jocelyn Novia — Informatics Engineering Study Program, Faculty of Information Technology, "
        "Tarumanagara University",
    "Sistem ini dikembangkan untuk mengklasifikasikan tutupan lahan (Pervious, Half-Pervious, Impervious) dan "
    "memprediksi kondisi infiltrasi air pada DAS Ciliwung menggunakan citra Sentinel-2, dengan model SVM untuk "
    "klasifikasi dan GRU untuk prediksi infiltrasi.":
        "This system was developed to classify land cover (Pervious, Half-Pervious, Impervious) and predict water "
        "infiltration conditions in the Ciliwung watershed using Sentinel-2 imagery, with an SVM model for "
        "classification and a GRU model for infiltration prediction.",
    "<b>Dosen Pembimbing:</b>": "<b>Supervisors:</b>",
    "<b>Sumber Data:</b>": "<b>Data Sources:</b>",
    "Citra multispektral Sentinel-2 Level-2A dari program {link}":
        "Sentinel-2 Level-2A multispectral imagery from the {link} programme",
    "Shapefile batas administrasi kecamatan di wilayah DAS Ciliwung":
        "Administrative district boundary shapefile of the Ciliwung watershed area",
    "Panduan penggunaan sistem CiliWatch: klasifikasi tutupan lahan dan prediksi infiltrasi.":
        "CiliWatch user guide: land cover classification and infiltration prediction.",
    "Panduan Klasifikasi": "Classification Guide",
    "Panduan Prediksi": "Prediction Guide",
    "#### Klasifikasi Tutupan Lahan (SVM)": "#### Land Cover Classification (SVM)",
    "Bagian ini dipakai untuk memetakan tutupan lahan satu kecamatan menjadi tiga kelas — Pervious, "
    "Half-Pervious, dan Impervious — lalu menghitung luas, CN komposit, dan nilai S (infiltrasi).":
        "This section maps the land cover of one district into three classes — Pervious, Half-Pervious, and "
        "Impervious — then computes the area, composite CN, and S value (infiltration).",
    "**Alur singkat:** Persiapan Data → Latih → Evaluasi → Klasifikasi Tutupan Lahan → Simpan ke Database":
        "**Quick flow:** Data Preparation → Train → Evaluate → Land Cover Classification → Save to Database",
    "1. Persiapan Data — Pra-pemrosesan (MCD)": "1. Data Preparation — Pre-processing (MCD)",
    "- Buka menu **Persiapan Data → Pra-pemrosesan (MCD)**.\n"
    "- Halaman ini membersihkan outlier dari dataset ground truth (NDVI, MNDWI, EVI, ENDISI) sebelum dipakai "
    "untuk melatih model.\n"
    "- Hasilnya dipakai sebagai data latih di langkah berikutnya.":
        "- Open **Data Preparation → Pre-processing (MCD)**.\n"
        "- This page removes outliers from the ground truth dataset (NDVI, MNDWI, EVI, ENDISI) before it is used "
        "to train models.\n"
        "- The result is used as training data in the next step.",
    "- Buka **Klasifikasi → Latih Model Klasifikasi**.\n"
    "- Atur parameter SVM (misalnya **C**, **gamma**, dan **rasio train:test**), lalu latih model.\n"
    "- Model otomatis tersimpan dan muncul di daftar *Model tersimpan* pada halaman lain.\n"
    "- Gunakan nama model yang jelas supaya mudah dibedakan.":
        "- Open **Classification → Train Classification Model**.\n"
        "- Set the SVM parameters (e.g. **C**, **gamma**, and the **train:test ratio**), then train the model.\n"
        "- The model is saved automatically and appears in the *Saved model* list on other pages.\n"
        "- Use a clear model name so models are easy to tell apart.",
    "- Buka **Klasifikasi → Evaluasi Model Klasifikasi**.\n"
    "- Pilih model terlatih, lalu uji pada data uji. Hasilnya berupa Accuracy, Precision, Recall, F1-score, dan "
    "confusion matrix.\n"
    "- Bandingkan dengan nilai *benchmark* saat pelatihan; kalau jauh lebih rendah, latih ulang model.":
        "- Open **Classification → Evaluate Classification Model**.\n"
        "- Select a trained model, then test it on test data. The results are Accuracy, Precision, Recall, "
        "F1-score, and a confusion matrix.\n"
        "- Compare with the *benchmark* values from training; if they are much lower, retrain the model.",
    "- Buka **Klasifikasi → Klasifikasi Tutupan Lahan**, tab **Klasifikasi**.\n"
    "- Isi **nama kecamatan** dan **tanggal citra**. Lokasi folder bersifat opsional.\n"
    "- Pilih **model SVM** terlatih.\n"
    "- Pilih sumber data:\n"
    "  - **Upload citra baru**: upload 6 band Sentinel-2 yang sudah di-mask ke area kecamatan (B02, B03, B04, "
    "B08, B11, B12), lalu klik **Jalankan Klasifikasi**.\n"
    "  - **Gunakan data tersimpan (database)**: lihat kembali hasil klasifikasi yang pernah disimpan, tanpa "
    "upload ulang.\n"
    "- Hasilnya: peta klasifikasi, luas dan water content per kelas, CN komposit, dan S (mm).":
        "- Open **Classification → Land Cover Classification**, **Classification** tab.\n"
        "- Fill in the **district name** and **image date**. The folder location is optional.\n"
        "- Select a trained **SVM model**.\n"
        "- Choose the data source:\n"
        "  - **Upload new imagery**: upload the 6 Sentinel-2 bands already masked to the district area (B02, B03, "
        "B04, B08, B11, B12), then click **Run Classification**.\n"
        "  - **Use saved data (database)**: view previously saved classification results again, without "
        "re-uploading.\n"
        "- The output: a classification map, area and water content per class, composite CN, and S (mm).",
    "Pastikan keenam band diupload pada slot yang benar. Band yang tertukar membuat hasil klasifikasi tidak masuk "
    "akal (misalnya NDVI area hutan terlalu rendah).":
        "Make sure all six bands are uploaded to the correct slots. Swapped bands produce nonsensical "
        "classification results (e.g. NDVI that is far too low for forest areas).",
    "5. Simpan ke Database & Riwayat": "5. Save to Database & History",
    "- Setelah klasifikasi selesai, klik **Simpan ke Database**. Hasil dan gambar peta tersimpan.\n"
    "- Satu hasil tersimpan = satu titik data deret waktu yang nantinya dipakai untuk melatih dan menjalankan "
    "prediksi GRU.\n"
    "- Tab **Riwayat** menampilkan seluruh periode yang sudah tersimpan untuk tiap kecamatan. User biasa hanya melihat "
    "riwayat miliknya sendiri, dan hasilnya tidak ikut ke data bersama.\n"
    "- Semakin banyak periode yang disimpan, semakin baik data untuk model prediksi.":
        "- When classification finishes, click **Save to Database**. The results and the map image are saved.\n"
        "- One saved result = one time-series data point, later used to train and run GRU predictions.\n"
        "- The **History** tab shows every saved period for each district. Regular users see only their own "
        "history, and their results are not added to the shared data.\n"
        "- The more periods you save, the better the data for the prediction model.",
    "#### Prediksi Infiltrasi (GRU)": "#### Infiltration Prediction (GRU)",
    "Bagian ini memprediksi nilai infiltrasi (S, mm) satu tahun ke depan dari rata-rata tahunan hasil klasifikasi tutupan "
    "lahan yang sudah tersimpan di database.":
        "This section predicts the infiltration value (S, mm) one year ahead from the yearly averages of the land "
        "cover classification results saved in the database.",
    "Prasyarat: setiap kecamatan sudah punya beberapa periode hasil klasifikasi tersimpan di database (lakukan "
    "Panduan Klasifikasi sampai langkah *Simpan ke Database* untuk tiap tahun/periode citra). Untuk melatih model, "
    "tiap kecamatan butuh lebih banyak tahun daripada nilai lookback.":
        "Prerequisite: each district already has several periods of classification results saved in the database "
        "(follow the Classification Guide through the *Save to Database* step for each image year/period). To train "
        "a model, each district needs more years than the lookback value.",
    "**Alur singkat:** Latih Model Infiltrasi → Evaluasi → Prediksi Infiltrasi → Perbarui Model":
        "**Quick flow:** Train Infiltration Model → Evaluate → Infiltration Prediction → Update Model",
    "- Buka **Prediksi → Latih Model Infiltrasi**, tab **Latih**.\n"
    "- Pilih kecamatan yang datanya dipakai. Menggabungkan beberapa kecamatan memperbanyak data latih.\n"
    "- Atur hyperparameter: **lookback**, **hidden size**, **epochs**, **train ratio**, **learning rate**. "
    "Arahkan kursor ke tanda (?) untuk penjelasan tiap parameter.\n"
    "- Titik awal yang disarankan: lookback 3, hidden size 3, epochs 100, train ratio 80%, learning rate 0,01.\n"
    "- Klik **Latih Model GRU**. Model dan metriknya (MAE, RMSE, MAPE, R²) tersimpan di database.\n"
    "- Tab **Riwayat** menampilkan semua model GRU yang pernah dilatih.":
        "- Open **Prediction → Train Infiltration Model**, **Train** tab.\n"
        "- Select the districts whose data to use. Combining several districts increases the training data.\n"
        "- Set the hyperparameters: **lookback**, **hidden size**, **epochs**, **train ratio**, **learning rate**. "
        "Hover over the (?) icon for an explanation of each parameter.\n"
        "- Suggested starting point: lookback 3, hidden size 3, epochs 100, train ratio 80%, learning rate 0.01.\n"
        "- Click **Train GRU Model**. The model and its metrics (MAE, RMSE, MAPE, R²) are saved to the database.\n"
        "- The **History** tab shows every GRU model that has been trained.",
    "- Buka **Prediksi → Evaluasi Model Infiltrasi**.\n"
    "- Pilih model GRU lalu uji kinerjanya. Metrik error yang kecil dan R² yang tinggi menandakan model "
    "memprediksi dengan baik.\n"
    "- Kalau datanya masih sedikit, metrik uji bisa tidak stabil atau tidak tersedia.":
        "- Open **Prediction → Evaluate Infiltration Model**.\n"
        "- Select a GRU model and test its performance. Small error metrics and a high R² mean the model "
        "predicts well.\n"
        "- If there is still little data, the test metrics may be unstable or unavailable.",
    "- Buka **Prediksi → Prediksi Infiltrasi**, tab **Prediksi**.\n"
    "- Pilih **kecamatan**, **tahun target**, dan **model GRU**. Tahun target dibatasi maksimal 1 tahun setelah "
    "data observasi terakhir.\n"
    "- Pilih **model SVM** dan upload **6 band citra** kecamatan tersebut (untuk menggambar peta).\n"
    "- Klik **Jalankan Prediksi Infiltrasi**. Hasilnya:\n"
    "  - nilai **S prediksi** untuk tahun berikutnya,\n"
    "  - peta infiltrasi **kondisi saat ini** (per piksel),\n"
    "  - peta **prediksi** tahun berikutnya (hanya visualisasi: pola citra diskalakan, karena GRU memprediksi satu "
    "nilai per kecamatan).\n"
    "- Grafik **Analisis Temporal** menampilkan garis Aktual dan Prediksi dalam satu grafik.":
        "- Open **Prediction → Infiltration Prediction**, **Prediction** tab.\n"
        "- Select the **district**, **target year**, and **GRU model**. The target year is limited to at most 1 "
        "year after the last observation.\n"
        "- Select an **SVM model** and upload the district's **6 image bands** (used to draw the maps).\n"
        "- Click **Run Infiltration Prediction**. The output:\n"
        "  - the **predicted S** value for the next period,\n"
        "  - an infiltration map of the **current condition** (per pixel),\n"
        "  - a **predicted** map for the next year (visualization only: the image pattern is scaled, because GRU "
        "predicts one value per district).\n"
        "- The **Temporal Analysis** chart shows the Actual and Prediction lines in one chart.",
    "Prediksi tidak diperpanjang lebih dari 1 tahun karena kesalahan akan menumpuk jika hasil prediksi dipakai "
    "lagi sebagai input.":
        "Predictions are not extended beyond 1 year because errors accumulate when predictions are fed back in "
        "as input.",
    "4. Riwayat & Perbarui Model":"4. History & Update Model",
    "- Tab **Riwayat** menampilkan tabel S per periode (aktual dan prediksi). Jika ada baris prediksi duplikat, "
    "tersedia tombol untuk membersihkannya. User biasa hanya melihat riwayat prediksi miliknya sendiri.\n"
    "- Tab **Perbarui Model (Semi-Otomatis)** dipakai setelah ada data klasifikasi baru: pilih model acuan, klik "
    "**Latih Ulang & Evaluasi**, bandingkan metrik model lama dan baru, lalu putuskan apakah model baru disimpan.\n"
    "- Menyimpan model baru **tidak** menghapus model lama; keduanya tetap bisa dipilih.":
        "- The **History** tab shows a table of S per period (actual and predicted). If there are duplicate "
        "prediction rows, a button is available to clean them up. Regular users see only their own prediction "
        "history.\n"
        "- The **Update Model (Semi-Automatic)** tab is used once new classification data exists: pick a reference "
        "model, click **Retrain & Evaluate**, compare the old and new model metrics, then decide whether to save "
        "the new model.\n"
        "- Saving a new model does **not** delete the old one; both remain selectable.",
    "Butuh informasi tentang sistem? Lihat halaman Tentang.": "Need information about the system? See the About page.",

    # ---------------- Model SVM (model_store) ----------------
    "Model SVM terlatih": "Trained SVM model",
    "Belum ada model tersimpan. Latih model di halaman Latih Model Klasifikasi, atau upload file model.":
        "No saved models yet. Train a model on the Train Classification Model page, or upload a model file.",
    "isi file bukan bundle model + scaler dari halaman Latih Model Klasifikasi":
        "the file is not a model + scaler bundle from the Train Classification Model page",
    "File model tidak bisa dibaca: {e}": "The model file could not be read: {e}",
    "#### Tentang Metode: Support Vector Machine (SVM)": "#### About the Method: Support Vector Machine (SVM)",
    "**SVM** adalah metode *supervised learning* untuk klasifikasi. Ia mencari **hyperplane** (garis/bidang "
    "pemisah) yang memisahkan kelas-kelas data dengan **margin** selebar mungkin. Data yang tepat berada di tepi "
    "margin disebut **support vector** — hanya titik-titik inilah yang menentukan posisi hyperplane. Pada sistem "
    "ini, SVM mengklasifikasikan tiap piksel citra menjadi **Pervious**, **Half-Pervious**, atau **Impervious** "
    "berdasarkan empat fitur: NDVI, MNDWI, EVI, dan ENDISI.":
        "**SVM** is a *supervised learning* method for classification. It looks for a **hyperplane** (a separating "
        "line/plane) that separates the data classes with the widest possible **margin**. The data points lying "
        "exactly on the edge of the margin are called **support vectors** — only these points determine the "
        "hyperplane's position. In this system, SVM classifies each image pixel as **Pervious**, "
        "**Half-Pervious**, or **Impervious** based on four features: NDVI, MNDWI, EVI, and ENDISI.",
    "**1. Hyperplane dan margin**": "**1. Hyperplane and margin**",
    "w = vektor bobot, b = bias. Lebar margin = 2/‖w‖, sehingga memaksimalkan margin sama dengan meminimalkan ‖w‖.":
        "w = weight vector, b = bias. Margin width = 2/‖w‖, so maximizing the margin is the same as minimizing ‖w‖.",
    "**2. Soft margin (parameter C)**": "**2. Soft margin (parameter C)**",
    "dengan": "subject to",
    "ξ (slack) membolehkan sebagian data melanggar margin. **C** mengatur kompromi: C besar → hukuman kesalahan "
    "besar, margin sempit, risiko overfitting; C kecil → margin lebar, model lebih longgar.":
        "ξ (slack) lets some data points violate the margin. **C** controls the trade-off: large C → heavy penalty "
        "for errors, narrow margin, risk of overfitting; small C → wide margin, a looser model.",
    "**3. Kernel RBF (parameter gamma)**": "**3. RBF kernel (parameter gamma)**",
    "Kernel memetakan data ke ruang berdimensi lebih tinggi sehingga kelas yang tidak bisa dipisah garis lurus "
    "menjadi terpisah. **gamma** mengatur jangkauan pengaruh tiap titik: gamma besar → batas keputusan sangat "
    "lekuk (rawan overfitting); gamma kecil → batas lebih halus. Pada pengaturan 'scale', gamma = 1 / (jumlah "
    "fitur × varians data).":
        "The kernel maps the data into a higher-dimensional space so that classes that cannot be separated by a "
        "straight line become separable. **gamma** controls how far each point's influence reaches: large gamma → "
        "a very curved decision boundary (prone to overfitting); small gamma → a smoother boundary. With the "
        "'scale' setting, gamma = 1 / (number of features × data variance).",
    "**4. Klasifikasi lebih dari dua kelas**": "**4. Classification with more than two classes**",
    "SVM pada dasarnya biner. Untuk 3 kelas dipakai strategi **one-vs-one**: dibuat K(K−1)/2 = 3 pengklasifikasi "
    "(Pervious–Half, Pervious–Impervious, Half–Impervious), lalu kelas akhir ditentukan lewat voting terbanyak.":
        "SVM is inherently binary. For 3 classes the **one-vs-one** strategy is used: K(K−1)/2 = 3 classifiers are "
        "built (Pervious–Half, Pervious–Impervious, Half–Impervious), and the final class is decided by majority "
        "vote.",
    "**5. Fitur masukan (dihitung dari band Sentinel-2)**": "**5. Input features (computed from Sentinel-2 bands)**",
    "Fitur distandarisasi (scaler) sebelum masuk ke SVM, karena SVM sensitif terhadap skala fitur.":
        "Features are standardized (scaler) before entering the SVM, because SVM is sensitive to feature scale.",
    "**6. Metrik evaluasi**": "**6. Evaluation metrics**",
    "Untuk 3 kelas, Precision/Recall/F1 dihitung per kelas lalu dirata-rata (macro). Confusion matrix menunjukkan "
    "jumlah prediksi benar dan salah tiap kelas.":
        "For 3 classes, Precision/Recall/F1 are computed per class and then averaged (macro). The confusion matrix "
        "shows the number of correct and incorrect predictions for each class.",
    "Model ini memakai C = {c} dan gamma = {g}.": "This model uses C = {c} and gamma = {g}.",
    "Informasi pelatihan tidak tersedia untuk model ini.": "Training information is not available for this model.",
    "**Metode & Parameter**": "**Method & Parameters**",
    " (nilai efektif {v})": " (effective value {v})",
    "{v} detik": "{v} seconds",
    "**Data Latih & Support Vector per Kelas**": "**Training Data & Support Vectors per Class**",
    "Data Train": "Train Data",
    "Data Test": "Test Data",
    "Gunakan sebagai tolok ukur: hasil evaluasi pada data baru yang jauh lebih rendah dari nilai Test di atas "
    "menandakan model perlu dilatih ulang.":
        "Use this as a benchmark: evaluation results on new data that are much lower than the Test values above "
        "mean the model needs retraining.",
    "Metode": "Method",
    "Fitur": "Features",
    "Dilatih pada": "Trained on",
    "Durasi training": "Training duration",
    "Sumber dataset": "Dataset source",
    "Maks. sampel per kelas": "Max. samples per class",
    "Metode sampling": "Sampling method",
    "Tidak ada data yang bisa disampling dari file ini.": "There is no data to sample from this file.",
    "Label di luar 3 kelas standar ikut dilatih (sama seperti Colab): {label}":
        "Labels outside the 3 standard classes are included in training (same as Colab): {label}",
    "Data kelas berikut kurang dari {n} baris, dipakai apa adanya: {kelas}":
        "These classes have fewer than {n} rows and are used as-is: {kelas}",
    "Rasio train : test": "Train : test ratio",

    # ---------------- Model GRU (gru_common) ----------------
    "#### Tentang Metode: Gated Recurrent Unit (GRU)": "#### About the Method: Gated Recurrent Unit (GRU)",
    "**GRU** adalah jenis *recurrent neural network* untuk data berurutan (deret waktu). Ia membaca beberapa "
    "tahun sebelumnya secara berurutan sambil membawa *hidden state* sebagai 'ingatan', lalu dipakai untuk "
    "memprediksi tahun berikutnya. GRU memakai dua gerbang — **update gate** dan **reset gate** — untuk "
    "memutuskan informasi lama mana yang dipertahankan atau dilupakan. Pada sistem ini, GRU memprediksi nilai "
    "**S (infiltrasi, mm)** satu tahun ke depan dari rata-rata tahunan hasil klasifikasi tutupan lahan tiap kecamatan.":
        "**GRU** is a type of *recurrent neural network* for sequential (time-series) data. It reads several "
        "previous years in order while carrying a *hidden state* as 'memory', which is then used to predict the "
        "next year. GRU uses two gates — the **update gate** and the **reset gate** — to decide which old "
        "information to keep or forget. In this system, GRU predicts the **S (infiltration, mm)** value one year "
        "ahead from the yearly averages of the land cover classification results for each district.",
    "**1. Persamaan GRU pada tiap langkah waktu t**": "**1. GRU equations at each time step t**",
    "kandidat state": "candidate state",
    "x_t = fitur tahun ke-t, h_t = hidden state, σ = sigmoid, ⊙ = perkalian elemen. Jumlah elemen h_t adalah "
    "**hidden size**.":
        "x_t = features of year t, h_t = hidden state, σ = sigmoid, ⊙ = element-wise product. The number of "
        "elements in h_t is the **hidden size**.",
    "**2. Arsitektur model di sistem ini**": "**2. Model architecture in this system**",
    "- **Input sekuens**: `lookback` tahun berturut-turut × 4 fitur rata-rata tahunan (%Impervious, %Half-Pervious, "
    "%Pervious, CN komposit).\n"
    "- **Lapisan GRU** (`hidden size` unit) → menghasilkan hidden state terakhir.\n"
    "- **Dense (1 unit)** → nilai S tahun berikutnya.\n"
    "- Dilatih dengan loss **MSE** dan optimizer **Adam**.":
        "- **Input sequence**: `lookback` consecutive years × 4 yearly average features (%Impervious, %Half-Pervious, "
        "%Pervious, composite CN).\n"
        "- **GRU layer** (`hidden size` units) → produces the last hidden state.\n"
        "- **Dense (1 unit)** → the next year's S value.\n"
        "- Trained with **MSE** loss and the **Adam** optimizer.",
    "**3. Standardisasi data (Z-score)**": "**3. Data standardization (Z-score)**",
    "μ dan σ dihitung dari data latih saja, lalu dipakai juga untuk data uji dan prediksi.":
        "μ and σ are computed from the training data only, then also applied to test data and predictions.",
    "**4. Nilai yang diprediksi: S (Potential Maximum Retention)**": "**4. Predicted value: S (Potential Maximum Retention)**",
    "CN per kelas (HSG kelas C): Pervious = 74, Half-Pervious = 85, Impervious = 98. S makin kecil berarti lahan "
    "makin kedap.":
        "CN per class (HSG class C): Pervious = 74, Half-Pervious = 85, Impervious = 98. A smaller S means a more "
        "impervious surface.",
    "**5. Metrik evaluasi**": "**5. Evaluation metrics**",
    "MAE, RMSE, dan MAPE: makin kecil makin baik. R²: makin mendekati 1 makin baik (bisa negatif jika model lebih "
    "buruk dari sekadar rata-rata).":
        "MAE, RMSE, and MAPE: smaller is better. R²: closer to 1 is better (it can be negative if the model is "
        "worse than simply using the mean).",
    "#### Informasi Model Terpilih": "#### Selected Model Information",
    "Pilih model di tab Evaluasi untuk melihat parameter dan metrik pelatihannya.":
        "Select a model in the Evaluation tab to see its parameters and training metrics.",
    "Gunakan sebagai tolok ukur: hasil evaluasi yang jauh lebih buruk dari nilai Test di atas menandakan model "
    "perlu dilatih ulang.":
        "Use this as a benchmark: evaluation results much worse than the Test values above mean the model needs "
        "retraining.",
    "Nama model": "Model name",
    "Lookback": "Lookback",
    "Hidden size": "Hidden size",
    "Epochs": "Epochs",
    "Learning rate": "Learning rate",
    "Train ratio (%)": "Train ratio (%)",
    "Kecamatan dataset": "Dataset districts",

    # ---------------- Pre-processing (MCD) ----------------
    "Input: file parquet atau CSV ground truth (kolom NDVI, MNDWI, EVI, ENDISI, LABEL, dan KECAMATAN bila ada). "
    "Bisa lewat path atau browse file; untuk file besar (GB-an) gunakan path karena upload dibatasi ukurannya.":
        "Input: a ground truth parquet or CSV file (columns NDVI, MNDWI, EVI, ENDISI, LABEL, and KECAMATAN if "
        "available). Use a path or browse for the file; for large (GB-sized) files use a path, since uploads are "
        "size-limited.",
    "Dijalankan pada {waktu} — selesai membaca {n} baris dari file.": "Ran at {waktu} — finished reading {n} rows from the file.",
    "Kecamatan dipakai: ": "Districts used: ",
    "semua kecamatan di file": "all districts in the file",
    "**Hasil Fitting MCD per Kelas (dari sampel)**": "**MCD Fitting Results per Class (from sample)**",
    "{c} — Outlier (di sampel)": "{c} — Outliers (in sample)",
    "{c}: sampel terlalu sedikit.": "{c}: too few samples.",
    "**Hasil Akhir — Inlier vs Outlier (seluruh dataset)**": "**Final Result — Inliers vs Outliers (entire dataset)**",
    "Dataset bersih (semua inlier, {n} baris) disimpan ke: `{path}` — siap dipakai di Latih Model Klasifikasi.":
        "The clean dataset (all inliers, {n} rows) was saved to: `{path}` — ready to use in Train Classification Model.",
    "File per kecamatan": "File per district",
    "File per kecamatan (parquet/csv), boleh beberapa sekaligus": "Per-district files (parquet/csv), several at once",
    "File gabungan": "Combined file",
    "Hasil akan disimpan sebagai `{path}`.": "The result will be saved as `{path}`.",
    "Path folder berisi file per kecamatan (parquet/csv)": "Path to the folder of per-district files (parquet/csv)",
    "Folder hasil Colab (Per_Kecamatan/parquet atau /csv). File dibaca langsung dari disk, tanpa upload, jadi aman "
    "untuk file berukuran GB.":
        "The Colab output folder (Per_Kecamatan/parquet or /csv). Files are read straight from disk without "
        "uploading, so GB-sized files are fine.",
    "Terisi otomatis sesuai nama file yang diunggah atau yang ada di folder "
    "(mis. BOJONG_GEDE.parquet untuk Bojong Gede). Hapus kecamatan yang tidak ingin diproses.":
        "Filled automatically from the names of the uploaded files or the files in the folder "
        "(e.g. BOJONG_GEDE.parquet for Bojong Gede). Remove any district you don't want to process.",
    "Nama file tidak cocok dengan kecamatan mana pun, jadi dilewati: ":
        "These file names don't match any district, so they are skipped: ",
    "Isi path folder atau upload file di atas supaya file kecamatan terpilih bisa ditemukan.":
        "Fill in the folder path or upload the files above so the selected districts' files can be found.",
    "File tidak ditemukan untuk: ": "No file found for: ",
    "{n} kecamatan siap — total {mb} MB, dibaca bertahap dari disk.": "{n} districts ready — {mb} MB in total, read from disk in batches.",
    "File ground truth (parquet/csv)": "Ground truth file (parquet/csv)",
    "Hanya baris dari kecamatan terpilih yang diproses MCD dan masuk ke file hasil bersih. Hasil ini otomatis "
    "menjadi input Latih Model Klasifikasi.":
        "Only rows from the selected districts are processed by MCD and written to the clean output file. This "
        "output automatically becomes the input for Train Classification Model.",
    "File ini tidak memiliki kolom KECAMATAN — seluruh data diproses.": "This file has no KECAMATAN column — all data is processed.",
    "Path untuk menyimpan hasil bersih (inlier saja) — (parquet/csv)": "Path to save the clean output (inliers only) — (parquet/csv)",
    "Terisi otomatis: folder mengikuti tempat simpan terakhir, nama file mengikuti data yang dipilih. "
    "Boleh diubah sesuai kebutuhan.":
        "Filled in automatically: the folder follows the last save location and the file name follows the selected data. "
        "You can change it as needed.",
    "Maks. sampel per kelas untuk fitting MCD": "Max. samples per class for MCD fitting",
    "Dataset bisa ratusan juta baris, tidak mungkin di-load penuh. MCD di-fit dari sampel acak representatif per "
    "kelas agar tetap ringan diproses.":
        "The dataset can have hundreds of millions of rows and cannot be loaded in full. MCD is fitted on a "
        "representative random sample per class to keep processing light.",
    "Minimum Covariance Determinant (MCD) mengestimasi pusat dan sebaran data secara robust terhadap outlier. "
    "Setiap observasi dinilai dari jarak Mahalanobis robust terhadap distribusi kelasnya, dan ditandai sebagai "
    "outlier jika melampaui ambang chi-square pada tingkat signifikansi 2,5%. Parameter metode ini bersifat tetap.":
        "Minimum Covariance Determinant (MCD) estimates the center and spread of the data robustly against "
        "outliers. Each observation is scored by its robust Mahalanobis distance to its class distribution, and "
        "is flagged as an outlier if it exceeds the chi-square threshold at the 2.5% significance level. The "
        "method's parameters are fixed.",
    "Jalankan Deteksi Outlier (MCD)": "Run Outlier Detection (MCD)",
    "Isi path file parquet terlebih dahulu.": "Fill in the parquet file path first.",
    "Isi path folder lalu pilih minimal satu kecamatan.": "Fill in the folder path, then select at least one district.",
    "Isi path output untuk menjalankan tahap penerapan threshold ke seluruh dataset.":
        "Fill in the output path to run the step that applies the threshold to the entire dataset.",

    # ---------------- Train Classification Model ----------------
    "Dataset input adalah hasil Pra-pemrosesan (MCD) — data ground truth (NDVI, MNDWI, EVI, ENDISI, LABEL) yang "
    "sudah dibersihkan dari outlier. Data displit train-test di sini sebelum pemodelan; \"maks. sampel per kelas\" "
    "murni batas komputasi, bukan balancing paksa.":
        "The input dataset is the Pre-processing (MCD) output — ground truth data (NDVI, MNDWI, EVI, ENDISI, LABEL) "
        "with outliers removed. The data is split into train and test here before modeling; \"max. samples per "
        "class\" is purely a computation limit, not forced balancing.",
    "Dataset hasil MCD (parquet/csv)": "MCD output dataset (parquet/csv)",
    "Hanya baris dari kecamatan terpilih yang disampling untuk training model.":
        "Only rows from the selected districts are sampled to train the model.",
    "File ini tidak memiliki kolom KECAMATAN — seluruh data dipakai.": "This file has no KECAMATAN column — all data is used.",
    "Maks. sampel per kelas (batas komputasi)": "Max. samples per class (computation limit)",
    "Latih Model": "Train Model",
    "Isi path dataset hasil MCD terlebih dahulu.": "Fill in the MCD output dataset path first.",
    "Membaca & sampling dataset (csv, per chunk)...": "Reading & sampling the dataset (csv, per chunk)...",
    "Membaca & sampling dataset (parquet, per row-group)...": "Reading & sampling the dataset (parquet, per row group)...",
    "Melatih SVM (C={C}, gamma={gamma}, kernel=RBF)...": "Training SVM (C={C}, gamma={gamma}, kernel=RBF)...",
    "Model belum bisa disimpan otomatis ke folder models/ ({e}). Gunakan tombol download.":
        "The model could not be saved automatically to the models/ folder ({e}). Use the download button.",
    "Model '{nama}' terakhir dilatih pada {waktu} — {n_train} data train, {n_test} data test.":
        "Model '{nama}' was last trained at {waktu} — {n_train} training rows, {n_test} test rows.",
    "Model tersimpan otomatis di folder models/ dengan nama **{nama}**. Model ini bisa langsung dipilih di halaman "
    "Evaluasi Model Klasifikasi dan Klasifikasi Tutupan Lahan.":
        "The model was saved automatically to the models/ folder as **{nama}**. It can be selected right away on "
        "the Evaluate Classification Model and Land Cover Classification pages.",
    "**Confusion Matrix (data test)**": "**Confusion Matrix (test data)**",
    "Salinan model untuk dibagikan atau disimpan di tempat lain. Di aplikasi ini model sudah bisa dipilih langsung "
    "dari daftar model tersimpan.":
        "A copy of the model to share or store elsewhere. Within this app, the model can already be selected "
        "directly from the saved model list.",
    "Detail model (Informasi Model)": "Model details (Model Information)",
    "Download Data Test (.csv)": "Download Test Data (.csv)",
    "Upload file ini ke Evaluasi Model Klasifikasi sebagai data uji — supaya evaluasinya benar-benar pakai data "
    "yang belum pernah dilihat model.":
        "Upload this file to Evaluate Classification Model as test data — so the evaluation truly uses data the "
        "model has never seen.",
    "Download Data Train (.csv)": "Download Training Data (.csv)",
    "Untuk rekam jejak/reproducibility — bukan untuk dipakai lagi sebagai data uji.":
        "For record-keeping/reproducibility — not for reuse as test data.",
    "Belum ada riwayat training. Latih model di tab \"Latih\" terlebih dahulu.":
        "No training history yet. Train a model in the \"Train\" tab first.",

    # ---------------- Evaluate Classification Model ----------------
    "Pilih model yang akan diuji, lalu unggah data uji berupa 4 indeks spektral (NDVI, MNDWI, EVI, ENDISI) beserta "
    "LABEL asli — data yang belum pernah dipakai training. Evaluasi model GRU dilakukan di modul Evaluasi Model Infiltrasi (MAE, RMSE, MAPE, R²).":
        "Select the model to test, then upload test data with the 4 spectral indices (NDVI, MNDWI, EVI, ENDISI) "
        "and the true LABEL — data never used in training. GRU models are evaluated in the Evaluate Infiltration "
        "Model module (MAE, RMSE, MAPE, R²).",
    "Data Uji (parquet/csv — kolom: NDVI, MNDWI, EVI, ENDISI, LABEL)":
        "Test Data (parquet/csv — columns: NDVI, MNDWI, EVI, ENDISI, LABEL)",
    "Pilih model dan isi data uji terlebih dahulu.": "Select a model and provide test data first.",
    "Kolom berikut tidak ada di data uji: {kolom}.": "These columns are missing from the test data: {kolom}.",
    "Label berikut tidak dikenali dan tidak masuk perhitungan confusion matrix: {label}.":
        "These labels were not recognized and are excluded from the confusion matrix: {label}.",
    "Model '{model}' diuji dengan '{data}' ({n} data) pada {waktu} — selesai dalam {durasi} detik.":
        "Model '{model}' was tested on '{data}' ({n} rows) at {waktu} — finished in {durasi} seconds.",
    "Pilih model dan data uji, lalu klik \"Evaluasi Model\" — hasilnya tampil di sini.":
        "Select a model and test data, then click \"Evaluate Model\" — the results will appear here.",
    "Informasi model tidak bisa ditampilkan: {e}": "The model information could not be displayed: {e}",

    # ---------------- Train Infiltration Model ----------------
    "Hasil klasifikasi tiap citra dirata-ratakan per kecamatan per tahun karena tanggal citra tidak teratur. "
    "Fitur per tahun: persentase Impervious/Half-pervious/Pervious dan CN komposit. Dengan sliding window, "
    "beberapa tahun berturut-turut dipakai untuk memprediksi S (Potential Maximum Retention, mm) tahun berikutnya. "
    "Sekuens dibagi acak menjadi 20% uji (mengikuti Train Ratio), lalu sisanya 80% latih dan 20% validasi.":
        "Each image's classification results are averaged per district per year because image dates are irregular. "
        "Features per year: the Impervious/Half-pervious/Pervious percentages and composite CN. With a sliding "
        "window, several consecutive years are used to predict S (Potential Maximum Retention, mm) for the next year. "
        "The sequences are randomly split into 20% test (following Train Ratio), then the rest into 80% training and "
        "20% validation.",
    "Butuh minimal 3 sekuens untuk membagi data latih, validasi, dan uji (tersedia {n}).":
        "At least 3 sequences are needed to split the training, validation, and test data ({n} available).",
    "Belum ada data riwayat klasifikasi tutupan lahan di database. Jalankan Klasifikasi Tutupan Lahan dan simpan "
    "hasilnya ke database terlebih dahulu sebelum melatih model GRU.":
        "There is no land cover classification history in the database yet. Run Land Cover Classification and "
        "save the results to the database before training a GRU model.",
    "Kecamatan (gabungkan beberapa kecamatan untuk memperbanyak data sekuens)":
        "Districts (combine several districts to get more sequence data)",
    "Panjang sekuens (lookback)": "Sequence length (lookback)",
    "Berapa tahun berturut-turut yang dipakai sebagai input untuk memprediksi S tahun berikutnya. "
    "Makin besar nilainya, makin sedikit sekuens yang bisa dibentuk dari data tahunan.":
        "How many consecutive years are used as input to predict the next year's S. The larger the value, the "
        "fewer sequences can be built from the yearly data.",
    "Jumlah unit memori di lapisan GRU. Terlalu kecil → model kurang mampu menangkap pola; terlalu besar → mudah "
    "overfitting pada data sedikit. Data latih di sini sedikit, jadi ukuran kecil seperti 3 sudah cukup.":
        "The number of memory units in the GRU layer. Too small → the model struggles to capture patterns; too "
        "large → it easily overfits on little data. The training data here is small, so a small size such as 3 is enough.",
    "Berapa kali seluruh data latih dilewatkan ke model. Terlalu sedikit → underfitting; terlalu banyak → "
    "overfitting. Biasanya 100–200 sudah cukup.":
        "How many times the full training data is passed through the model. Too few → underfitting; too many → "
        "overfitting. Usually 100–200 is enough.",
    "Persentase data untuk melatih model; sisanya jadi data uji. 80:20 adalah pembagian yang umum dipakai.":
        "The percentage of data used to train the model; the rest becomes test data. 80:20 is a common split.",
    "Besar langkah pembaruan bobot tiap iterasi. 0,01 dipakai sebagai nilai awal; 0,1 cenderung tidak stabil, "
    "0,0001 sangat lambat (butuh epochs banyak).":
        "The step size of each weight update. 0.01 is used as the starting value; 0.1 tends to be unstable, and 0.0001 "
        "is very slow (needs many epochs).",
    "Nilai yang disarankan sebagai titik awal: lookback 3 · hidden size 3 · epochs 100 · train ratio 80% · "
    "learning rate 0,01. Arahkan kursor ke tanda (?) di tiap parameter untuk penjelasannya.":
        "Suggested starting values: lookback 3 · hidden size 3 · epochs 100 · train ratio 80% · learning rate "
        "0.01. Hover over the (?) icon on each parameter for an explanation.",
    "Latih Model GRU": "Train GRU Model",
    "Mengambil riwayat klasifikasi dari database & menyusun sekuens...":
        "Fetching the classification history from the database & building sequences...",
    "Tidak cukup data untuk membentuk sekuens. Setiap kecamatan butuh lebih dari {lookback} tahun berturut-turut. "
    "Jumlah tahun saat ini: {n}":
        "Not enough data to build sequences. Each district needs more than {lookback} consecutive years. Current "
        "number of years: {n}",
    "Melatih GRU ({epochs} epochs, hidden_size={hidden})...": "Training GRU ({epochs} epochs, hidden_size={hidden})...",
    "Gagal menyimpan model ke database ({e}) — model tetap tersedia untuk diunduh di bawah.":
        "Failed to save the model to the database ({e}) — the model is still available to download below.",
    "Model '{nama}' terakhir dilatih pada {waktu} (lookback={lookback}, hidden_size={hidden}, epochs={epochs}).":
        "Model '{nama}' was last trained at {waktu} (lookback={lookback}, hidden_size={hidden}, epochs={epochs}).",
    " Tersimpan di database dengan model_id={id}.": " Saved in the database with model_id={id}.",
    "**Metrik Data Latih**": "**Training Data Metrics**",
    "**Metrik Data Uji**": "**Test Data Metrics**",
    "Metrik data validasi: MAE {mae}, RMSE {rmse}, R² {r2}. Jumlah sekuens: latih {latih}, validasi {val}, uji {uji}.":
        "Validation metrics: MAE {mae}, RMSE {rmse}, R² {r2}. Sequences: {latih} training, {val} validation, {uji} test.",
    "Tidak ada data uji (train ratio 100% atau data terlalu sedikit).": "No test data (train ratio 100% or too little data).",
    "Bundel berisi model GRU + scaler. Bisa diunggah di Evaluasi/Prediksi Infiltrasi bila database tidak dipakai.":
        "A bundle containing the GRU model + scaler. It can be uploaded in Evaluate/Infiltration Prediction when "
        "the database is not used.",
    "Belum ada riwayat training GRU tersimpan di database.": "No GRU training history saved in the database yet.",

    # ---------------- Evaluate Infiltration Model ----------------
    "Pilih model GRU yang akan diuji, lalu pilih satu, beberapa, atau semua kecamatan sebagai data uji. Data uji diambil dari deret waktu "
    "hasil klasifikasi tutupan lahan yang tersimpan di database; nilai aktual yang dibandingkan adalah S (Potential "
    "Maximum Retention, mm) tiap periode. Evaluasi model SVM dilakukan di modul Evaluasi Model Klasifikasi.":
        "Select the GRU model to test, then select one, several, or all districts as test data. The test data comes from the land "
        "cover classification time series saved in the database; the actual value compared is S (Potential Maximum "
        "Retention, mm) for each period. SVM models are evaluated in the Evaluate Classification Model module.",
    "Belum ada model GRU tersimpan. Latih model di halaman Latih Model Infiltrasi, atau upload file model.":
        "No saved GRU models yet. Train a model on the Train Infiltration Model page, or upload a model file.",
    "{nama}  (ID {id}, dilatih {waktu})": "{nama}  (ID {id}, trained {waktu})",
    "Model GRU terlatih": "Trained GRU model",
    "Model GRU terlatih (.joblib)": "Trained GRU model (.joblib)",
    "Kecamatan untuk data uji (riwayat klasifikasi dari database)": "District for test data (classification history from the database)",
    "Belum ada data riwayat klasifikasi di database.": "No classification history in the database yet.",
    "Pilih model terlebih dahulu.": "Select a model first.",
    "Upload file model terlebih dahulu.": "Upload a model file first.",
    "Pilih minimal satu kecamatan untuk data uji.": "Select at least one district for the test data.",
    "Bisa satu, beberapa, atau semua kecamatan; bila lebih dari satu, metrik dihitung dari gabungan seluruh data uji.":
        "One, several, or all districts; with more than one, the metrics are computed from all the test data combined.",
    "Data historis semua kecamatan terpilih tidak cukup untuk lookback={lookback}.":
        "None of the selected districts has enough historical data for lookback={lookback}.",
    "Dilewati karena data historisnya kurang untuk lookback={lookback}: {kec}":
        "Skipped because their historical data is not enough for lookback={lookback}: {kec}",
    "{n} kecamatan": "{n} districts",
    "Model '{model}' diuji dengan data {jml} kecamatan ({n} data uji) pada {waktu} — selesai dalam {durasi} detik.":
        "Model '{model}' was tested on data from {jml} districts ({n} test samples) at {waktu} — finished in {durasi} seconds.",
    "Setiap titik adalah satu kecamatan pada satu tahun. Titik yang makin dekat ke garis "
    "putus-putus berarti prediksinya makin mendekati nilai aktual.":
        "Each point is one district in one year. The closer a point is to the dashed line, "
        "the closer the prediction is to the actual value.",
    "Memuat model...": "Loading model...",
    "Membaca data uji...": "Reading test data...",
    "Memprediksi data uji... {sudah} / {total} baris": "Predicting test data... {sudah} / {total} rows",
    "Menghitung metrik evaluasi...": "Computing evaluation metrics...",
    "Menyusun data uji {kec} ({i}/{n})...": "Preparing test data for {kec} ({i}/{n})...",
    "Memprediksi S dengan model GRU...": "Predicting S with the GRU model...",
    "Data historis kecamatan ini tidak cukup untuk lookback={lookback} (tersedia {n} tahun).":
        "This district's historical data is not enough for lookback={lookback} ({n} years available).",
    "Terjadi kesalahan saat evaluasi: {e}": "An error occurred during evaluation: {e}",
    "Model '{model}' diuji dengan data kecamatan {kec} ({n} tahun) pada {waktu} — selesai dalam {durasi} detik.":
        "Model '{model}' was tested on {kec} district data ({n} years) at {waktu} — finished in {durasi} seconds.",
    "Data uji masih sedikit, sehingga metrik (terutama R²) belum stabil.":
        "There is still little test data, so the metrics (especially R²) are not yet stable.",
    "S Aktual (mm)": "Actual S (mm)",
    "S Prediksi (mm)": "Predicted S (mm)",
    "**Perbandingan S Aktual vs Prediksi**": "**Actual vs Predicted S**",
    "Selisih (mm)": "Difference (mm)",
    "Pilih model dan kecamatan, lalu klik \"Evaluasi Model\" — hasilnya tampil di sini.":
        "Select a model and district, then click \"Evaluate Model\" — the results will appear here.",
    "Informasi model tidak bisa dibaca: {e}": "The model information could not be read: {e}",

    # ---------------- Infiltration Prediction ----------------
    "**1. Nilai S Prediksi**  \n"
    "S (Potential Maximum Retention, mm) adalah kemampuan lahan menahan air hujan, dihitung dari CN komposit: "
    "S = 25400/CN − 254. Semakin besar S, semakin besar potensi infiltrasi; semakin kecil S, semakin kedap lahannya.":
        "**1. Predicted S Value**  \n"
        "S (Potential Maximum Retention, mm) is the land's capacity to retain rainwater, computed from the "
        "composite CN: S = 25400/CN − 254. A larger S means greater infiltration potential; a smaller S means a "
        "more impervious surface.",
    "**2. Peta Infiltrasi Kondisi Saat Ini (per piksel)**  \n"
    "Dihitung langsung dari kelas tutupan lahan tiap piksel (klasifikasi SVM dari band yang diupload). CN tetap "
    "per kelas (Pervious 74, Half-Pervious 85, Impervious 98), lalu S dihitung dari CN tersebut. Peta ini "
    "menggambarkan kondisi saat ini, bukan prediksi.":
        "**2. Current Condition Infiltration Map (per pixel)**  \n"
        "Computed directly from each pixel's land cover class (SVM classification of the uploaded bands). CN is "
        "fixed per class (Pervious 74, Half-Pervious 85, Impervious 98), and S is computed from that CN. This map "
        "shows the current condition, not a prediction.",
    "**3. Peta Prediksi Infiltrasi Tahun Berikutnya (per kecamatan)**  \n"
    "Peta ini hanya visualisasi, bukan keluaran model. GRU memprediksi satu nilai S per kecamatan, jadi pola citra "
    "acuan diskalakan agar rata-ratanya sama dengan S prediksi. GRU tidak memprediksi sebaran spasial kelas lahan di "
    "masa depan.":
        "**3. Next-Year Infiltration Prediction Map (per district)**  \n"
        "This map is only a visualization, not a model output. GRU predicts one S value per district, so the "
        "reference image pattern is scaled so its mean equals the predicted S. GRU does not predict the future "
        "spatial distribution of land classes.",
    "**4. Warna pada Peta**  \n"
    "Kedua peta memakai skala warna tetap S = 5–90 mm (rentang teoretis untuk CN 74–98) agar bisa dibandingkan:":
        "**4. Map Colors**  \n"
        "Both maps use a fixed color scale of S = 5–90 mm (the theoretical range for CN 74–98) so they can be "
        "compared:",
    "- **Biru tua** (S mendekati 5 mm): lahan sangat kedap, infiltrasi kecil; dominan Impervious (aspal, beton, "
    "bangunan).\n"
    "- **Biru kehijauan / tosca** (S menengah): infiltrasi sedang; campuran Half-Pervious dan Pervious.\n"
    "- **Kuning pucat** (S mendekati 90 mm): lahan banyak meresapkan air, infiltrasi besar; dominan Pervious "
    "(vegetasi, tanah terbuka).\n"
    "- **Transparan**: piksel di luar batas kecamatan (NoData), tidak ikut dihitung.":
        "- **Dark blue** (S near 5 mm): very impervious land, low infiltration; mostly Impervious (asphalt, "
        "concrete, buildings).\n"
        "- **Blue-green / teal** (medium S): moderate infiltration; a mix of Half-Pervious and Pervious.\n"
        "- **Pale yellow** (S near 90 mm): land that absorbs a lot of water, high infiltration; mostly Pervious "
        "(vegetation, open soil).\n"
        "- **Transparent**: pixels outside the district boundary (NoData), not counted.",
    "**5. Analisis Temporal dan Riwayat**  \n"
    "Garis/baris **Aktual** adalah rata-rata tahunan hasil klasifikasi yang tersimpan di database, sedangkan "
    "**Prediksi** berasal dari model GRU. Prediksi dibatasi 1 tahun setelah tahun data terakhir.":
        "**5. Temporal Analysis and History**  \n"
        "The **Actual** line/rows are the yearly averages of the classification results saved in the database, while "
        "**Prediction** comes from the GRU model. Predictions are limited to 1 year after the last data year.",
    "Perbarui Model (Semi-Otomatis)": "Update Model (Semi-Automatic)",
    "Tahun target prediksi": "Prediction target year",
    "Dibatasi maksimal 1 tahun setelah data observasi terakhir, karena error akan menumpuk kalau hasil prediksi "
    "dipakai lagi sebagai input prediksi berikutnya.":
        "Limited to at most 1 year after the last observation, because errors accumulate when predictions are fed "
        "back in as input for the next prediction.",
    "Data observasi terakhir: {last}. Prediksi maksimal sampai tahun {tahun}.":
        "Last observation: {last}. Predictions go up to the year {tahun} at most.",
    "{nama} (ID {id}, dilatih {waktu})": "{nama} (ID {id}, trained {waktu})",
    "Model GRU Terlatih": "Trained GRU Model",
    "Model SVM (untuk peta per-piksel)": "SVM model (for the per-pixel map)",
    "**6 Band Citra Kecamatan Ini (wajib, sama seperti di Klasifikasi Tutupan Lahan)**":
        "**This District's 6 Image Bands (required, same as in Land Cover Classification)**",
    "Dipakai untuk menggambar 2 peta: infiltrasi KONDISI SAAT INI per piksel (dari klasifikasi SVM band ini) dan "
    "visualisasi PREDIKSI tahun berikutnya (pola citra ini diskalakan agar rata-ratanya sama dengan S prediksi GRU, "
    "karena GRU hanya memprediksi satu nilai per kecamatan).":
        "Used to draw 2 maps: CURRENT CONDITION infiltration per pixel (from the SVM classification of these bands) "
        "and a visualization of the NEXT-YEAR PREDICTION (this image's pattern is scaled so its mean equals the "
        "predicted S, because GRU predicts only one value per district).",
    "Jalankan Prediksi Infiltrasi": "Run Infiltration Prediction",
    "Belum ada data klasifikasi tutupan lahan tersimpan di database. Jalankan Klasifikasi Tutupan Lahan dan simpan "
    "hasilnya terlebih dahulu.":
        "There is no land cover classification data saved in the database yet. Run Land Cover Classification and "
        "save its results first.",
    "Belum ada model GRU tersimpan. Latih model di modul Latih Model Infiltrasi terlebih dahulu.":
        "No saved GRU models yet. Train a model in the Train Infiltration Model module first.",
    "Pilih kecamatan dan model GRU terlebih dahulu.": "Select a district and a GRU model first.",
    "Pilih model SVM terlebih dahulu (dipakai untuk peta per-piksel).": "Select an SVM model first (used for the per-pixel map).",
    "Lengkapi band yang belum diisi: {band}.": "Provide the missing bands: {band}.",
    "Kecamatan ini tidak punya data {lookback} tahun berturut-turut sampai {tahun} (sesuai lookback model).":
        "This district does not have {lookback} consecutive years of data up to {tahun} (the model's lookback).",
    "Model ini dilatih dengan format lama (per citra). Latih ulang model dengan data tahunan terlebih dahulu.":
        "This model was trained with the old per-image format. Retrain the model with yearly data first.",
    "Prediksi infiltrasi untuk {kec} — tahun {tahun}": "Infiltration prediction for {kec} — year {tahun}",
    "Diprediksi dari rata-rata {lookback} tahun terakhir (data terakhir {tgl}). Horizon prediksi dibatasi sampai "
    "tahun {tahun} — prediksi tidak diperpanjang lebih jauh karena kesalahan akan terakumulasi jika memakai hasil "
    "prediksi sebelumnya sebagai input berikutnya.":
        "Predicted from the averages of the last {lookback} years (latest data {tgl}). The prediction horizon is "
        "limited to the year {tahun} — predictions are not extended further because errors accumulate when previous "
        "predictions are used as the next input.",
    "**Infiltrasi Kondisi Saat Ini (per piksel)**": "**Current Condition Infiltration (per pixel)**",
    "Infiltrasi Saat Ini (per piksel) — {kec}": "Current Infiltration (per pixel) — {kec}",
    "**Prediksi Infiltrasi Tahun Berikutnya (per kecamatan)**": "**Next-Year Infiltration Prediction (per district)**",
    "Prediksi Infiltrasi Tahun {tahun} — {kec}\n(GRU)": "Infiltration Prediction for {tahun} — {kec}\n(GRU)",
    "Gagal menggambar peta spasial: {e}": "Failed to draw the spatial maps: {e}",
    "Terjadi kesalahan saat memprediksi: {e}": "An error occurred while predicting: {e}",
    "**Analisis Temporal**": "**Temporal Analysis**",
    "Menampilkan tren S tahunan untuk kecamatan yang sama dengan di atas: {kec}. Garis 'Aktual' adalah rata-rata "
    "tahunan data klasifikasi tutupan lahan tersimpan, garis putus-putus 'Prediksi' dari hasil GRU untuk tahun "
    "setelah data aktual terakhir.":
        "Showing the yearly S trend for the same district as above: {kec}. The 'Actual' line is the yearly average of "
        "the saved land cover classification data, and the dashed 'Prediction' line comes from GRU results for the "
        "year after the last actual data.",
    "Belum ada data klasifikasi maupun prediksi untuk kecamatan ini.": "There is no classification or prediction data for this district yet.",
    "Pilih kecamatan di atas untuk melihat tren perubahan infiltrasi antar periode.":
        "Select a district above to see how infiltration changes between periods.",
    "Pilih kecamatan di tab Prediksi untuk melihat riwayat S per periode.":
        "Select a district in the Prediction tab to see the S history per period.",
    "**Riwayat S per Periode — {kec}**": "**S History per Period — {kec}**",
    "Ditemukan {n} baris prediksi duplikat (sisa dari sebelum anti-duplikat diterapkan).":
        "Found {n} duplicate prediction rows (left over from before de-duplication was added).",
    "Bersihkan Baris Prediksi Duplikat": "Clean Up Duplicate Prediction Rows",
    "{n} baris duplikat dihapus.": "{n} duplicate rows deleted.",
    "Gagal membersihkan duplikat: {e}": "Failed to clean up duplicates: {e}",
    "Pembaruan model GRU bersifat semi-otomatis: sistem menggabungkan seluruh data historis (termasuk klasifikasi "
    "tutupan lahan terbaru yang sudah disimpan ke database) lalu melatih ulang model dari awal (retraining penuh, "
    "bukan pembelajaran bertahap). Pembaruan dilakukan per tahun, setelah data satu tahun lengkap — bukan setiap "
    "kali ada citra baru. Model baru TIDAK langsung dipakai; metriknya ditampilkan dulu untuk dievaluasi, dan kamu "
    "yang memutuskan apakah model ini dipakai menggantikan model lama atau tidak.":
        "Updating the GRU model is semi-automatic: the system combines all historical data (including the latest "
        "land cover classifications saved to the database) and retrains the model from scratch (full retraining, "
        "not incremental learning). Updates are done once a year, after a full year of data — not every time a new "
        "image arrives. The new model is NOT used right away; its metrics are shown first for evaluation, and you "
        "decide whether it replaces the old model.",
    "Belum ada data klasifikasi tutupan lahan di database.": "There is no land cover classification data in the database yet.",
    "Model GRU yang akan diperbarui (sebagai acuan hyperparameter)": "GRU model to update (used as the hyperparameter reference)",
    "Kecamatan yang datanya diikutkan": "Districts whose data is included",
    "Nama model hasil pembaruan": "Name for the updated model",
    "Latih Ulang & Evaluasi (belum menggantikan model lama)": "Retrain & Evaluate (does not replace the old model yet)",
    "Pilih model acuan dan minimal satu kecamatan terlebih dahulu.": "Select a reference model and at least one district first.",
    "Menggabungkan data historis terbaru dari database...": "Combining the latest historical data from the database...",
    "Tidak cukup data untuk melatih ulang.": "Not enough data to retrain.",
    "Melatih ulang model ({epochs} epochs)...": "Retraining the model ({epochs} epochs)...",
    "Terjadi kesalahan saat melatih ulang: {e}": "An error occurred while retraining: {e}",
    "**Hasil evaluasi model baru vs. model lama**": "**New model vs. old model evaluation**",
    "*Model lama (test)*": "*Old model (test)*",
    "Tidak ada metrik tersimpan untuk model lama.": "No saved metrics for the old model.",
    "*Model baru (test)*": "*New model (test)*",
    "Bandingkan metrik di atas sebelum memutuskan. Menyimpan model baru TIDAK menghapus model lama — keduanya tetap "
    "tersimpan dan bisa dipilih manual di modul Prediksi maupun Latih/Evaluasi Model Infiltrasi.":
        "Compare the metrics above before deciding. Saving the new model does NOT delete the old one — both stay "
        "saved and can be selected manually in the Prediction module as well as Train/Evaluate Infiltration Model.",
    "Simpan Model Baru ke Database": "Save New Model to Database",
    "Model baru '{nama}' tersimpan dengan model_id={id}. Pilih model ini di tab Prediksi untuk memakainya.":
        "New model '{nama}' saved with model_id={id}. Select it in the Prediction tab to use it.",

    # ---------------- Land Cover Classification ----------------
    "**Citra Input**": "**Input Image**",
    "**Hasil Klasifikasi**": "**Classification Result**",
    "Citra Input": "Input Image",
    "Hasil Klasifikasi": "Classification Result",
    "Opacity klasifikasi (%)": "Classification opacity (%)",
    "0% = hanya citra asli, 100% = hanya warna klasifikasi. Di antaranya, peta klasifikasi ditimpa di atas citra asli.":
        "0% = original image only, 100% = classification colors only. In between, the classification map is "
        "overlaid on the original image.",
    "#### 💡 Penjelasan Warna Peta": "#### 💡 Map Color Legend",
    "Hijau": "Green",
    "Kuning": "Yellow",
    "Merah": "Red",
    "Permukaan yang meresapkan air, seperti tanah terbuka, rumput, dan vegetasi.":
        "Surfaces that absorb water, such as open soil, grass, and vegetation.",
    "Peresapan air sebagian, seperti permukaan campuran atau area semi-kedap.":
        "Partial water absorption, such as mixed surfaces or semi-impervious areas.",
    "Permukaan yang tidak meresapkan air, seperti aspal, beton, dan atap bangunan.":
        "Surfaces that do not absorb water, such as asphalt, concrete, and roofs.",
    "Area transparan (kosong) pada peta adalah piksel di luar batas kecamatan (NoData), tidak ikut dihitung.":
        "Transparent (empty) areas on the map are pixels outside the district boundary (NoData) and are not counted.",
    "**1. Peta Klasifikasi Tutupan Lahan**  \n"
    "Dihasilkan oleh model SVM terlatih, dengan 3 kelas tutupan lahan yang ditampilkan dalam warna berbeda:":
        "**1. Land Cover Classification Map**  \n"
        "Produced by the trained SVM model, with 3 land cover classes shown in different colors:",
    "**2. Luas dan Water Content per Kelas**  \n"
    "Luas tiap kelas dihitung dari jumlah piksel valid (1 piksel = 100 m²). **Water Content** adalah luas piksel "
    "dengan nilai LSWI (Land Surface Water Index) di atas 0,2 pada masing-masing kelas, yang menandakan adanya "
    "kandungan air di permukaan.":
        "**2. Area and Water Content per Class**  \n"
        "Each class's area is computed from its number of valid pixels (1 pixel = 100 m²). **Water Content** is the "
        "area of pixels in each class with an LSWI (Land Surface Water Index) above 0.2, indicating surface water.",
    "**3. Persentase, CN Komposit, dan S**  \n"
    "Persentase tiap kelas dipakai untuk menghitung **CN komposit** (Pervious = 74, Half-Pervious = 85, "
    "Impervious = 98), lalu **S** (Potential Maximum Retention, mm). Semakin kecil nilai S, semakin kedap lahan "
    "tersebut, sehingga potensi infiltrasinya semakin rendah. Nilai S per periode inilah yang menjadi data deret "
    "waktu untuk prediksi GRU.":
        "**3. Percentage, Composite CN, and S**  \n"
        "Each class's percentage is used to compute the **composite CN** (Pervious = 74, Half-Pervious = 85, "
        "Impervious = 98), then **S** (Potential Maximum Retention, mm). The smaller the S value, the more "
        "impervious the land, and the lower its infiltration potential. These per-period S values form the time "
        "series used for GRU prediction.",
    "Import Massal": "Bulk Import",
    "Belum ada hasil klasifikasi tersimpan di database.": "No classification results saved in the database yet.",
    "Belum ada klasifikasi tersimpan untuk {kec}.": "No saved classifications for {kec} yet.",
    "Lihat peta periode": "View map for period",
    "Peta periode ini disimpan sebelum fitur overlay ada, jadi opacity tidak bisa diatur. Jalankan ulang "
    "klasifikasinya lalu simpan lagi agar overlay tersedia.":
        "This period's map was saved before the overlay feature existed, so its opacity cannot be adjusted. Re-run "
        "its classification and save it again to enable the overlay.",
    "Peta untuk periode ini belum tersimpan.": "No map has been saved for this period yet.",
    "**Riwayat Klasifikasi per Periode**": "**Classification History per Period**",
    "Luas Pervious (km2)": "Pervious Area (km2)",
    "Luas Half-Pervious (km2)": "Half-Pervious Area (km2)",
    "Luas Impervious (km2)": "Impervious Area (km2)",
    "CN Komposit": "Composite CN",
    "Klasifikasi banyak tanggal sekaligus dari folder, lalu simpan ke database sebagai riwayat untuk GRU. Struktur "
    "folder: folder induk → folder kabupaten/kota (mis. `Kabupaten_Bogor`) → folder kecamatan (mis. "
    "`BABAKAN_MADANG` atau `Babakan Madang`) → folder tanggal (mis. `2023-01-05`) berisi 6 band (B02, B03, B04, "
    "B08, B11, B12).":
        "Classify many dates at once from a folder, then save them to the database as history for GRU. Folder "
        "structure: parent folder → regency/city folder (e.g. `Kabupaten_Bogor`) → district folder (e.g. "
        "`BABAKAN_MADANG` or `Babakan Madang`) → date folder (e.g. `2023-01-05`) containing the 6 bands (B02, B03, "
        "B04, B08, B11, B12).",
    "Path folder induk": "Parent folder path",
    "Kecamatan yang diimport": "Districts to import",
    "Lewati tanggal yang sudah ada di database": "Skip dates already in the database",
    "Hasil klasifikasi dari band dan model yang sama akan identik, jadi melewati lebih hemat waktu. Matikan kalau "
    "mau menimpa (mis. setelah mengganti model SVM).":
        "Classifying the same bands with the same model gives identical results, so skipping saves time. Turn this "
        "off to overwrite (e.g. after switching SVM models).",
    "TIDAK ADA": "MISSING",
    "Tanggal ditemukan": "Dates found",
    "Lengkap (6 band)": "Complete (6 bands)",
    "Jalankan Import Massal": "Run Bulk Import",
    "Isi path folder induk dan pilih kecamatan yang folder-nya ada.":
        "Fill in the parent folder path and select districts whose folders exist.",
    "Pilih model SVM terlebih dahulu.": "Select an SVM model first.",
    "Memulai...": "Starting...",
    "Selesai: {ok} tersimpan, {skip} dilewati, {gagal} gagal.": "Done: {ok} saved, {skip} skipped, {gagal} failed.",
    "tersimpan": "saved",
    "dilewati: sudah ada": "skipped: already exists",
    "dilewati: band tidak lengkap": "skipped: incomplete bands",
    "GAGAL: {e}": "FAILED: {e}",
    "Upload citra baru": "Upload new imagery",
    "Gunakan data tersimpan (database)": "Use saved data (database)",
    "Belum ada hasil klasifikasi tersimpan. Pilih 'Upload citra baru', jalankan klasifikasi, lalu simpan ke database.":
        "No saved classification results yet. Choose 'Upload new imagery', run the classification, then save it "
        "to the database.",
    "Periode (tanggal citra)": "Period (image date)",
    "Menampilkan hasil klasifikasi tersimpan — {kec}, periode {tgl}.": "Showing saved classification results — {kec}, period {tgl}.",
    "CN komposit: {cn}": "Composite CN: {cn}",
    "**Peta Hasil Klasifikasi**": "**Classification Map**",
    "Peta untuk periode ini belum tersimpan. Peta hanya tersimpan untuk klasifikasi yang disimpan setelah fitur ini "
    "ada — jalankan ulang klasifikasi citra periode ini (mode 'Upload citra baru') lalu klik 'Simpan ke Database' "
    "agar petanya ikut tersimpan.":
        "No map has been saved for this period yet. Maps are only saved for classifications saved after this "
        "feature was added — re-run the classification for this period's imagery ('Upload new imagery' mode), then "
        "click 'Save to Database' to save its map as well.",
    "**Luas & Water Content per Kelas**": "**Area & Water Content per Class**",
    "Luas (km2)": "Area (km2)",
    "Nama Kecamatan / Segmen DAS": "District / Watershed Segment Name",
    "Pilih kecamatan": "Select a district",
    "Tanggal Citra": "Image Date",
    "Lokasi folder citra (opsional, untuk dicatat di database)": "Image folder location (optional, recorded in the database)",
    "**6 Band Citra (sudah di-mask ke area kecamatan)**": "**6 Image Bands (already masked to the district area)**",
    "Jalankan Klasifikasi": "Run Classification",
    "Pilih kecamatan terlebih dahulu.": "Select a district first.",
    "Lengkapi model dan band yang belum diisi: {kurang}.": "Provide the missing model and bands: {kurang}.",
    "Cara input data": "Data input method",
    "Path file": "File path",
    "Path folder": "Folder path",
    "Browse file": "Browse file",
    "Batas ukuran upload {mb} MB per file. Kalau file lebih besar, pilih {alt}.":
        "Upload size limit is {mb} MB per file. For larger files, choose {alt}.",
    "Membaca band & menghitung indeks spektral...": "Reading bands & computing spectral indices...",
    "Menjalankan klasifikasi SVM (piksel valid saja)...": "Running SVM classification (valid pixels only)...",
    "Klasifikasi terakhir untuk {kec} dijalankan pada {waktu} dengan model '{model}'.":
        "The last classification for {kec} ran at {waktu} with model '{model}'.",
    "**CN Komposit & S (Potential Maximum Retention)**": "**Composite CN & S (Potential Maximum Retention)**",
    "Persentase Pervious": "Pervious Percentage",
    "CN per kelas (HSG kelas C): Pervious=74, Half-pervious=85, Impervious=98. CN komposit = Σ(%luas × CN) / 100 "
    "(eq 2.21). S = 25400/CN − 254, mm (eq 2.22) — nilai inilah yang jadi target training GRU.":
        "CN per class (HSG class C): Pervious=74, Half-pervious=85, Impervious=98. Composite CN = Σ(%area × CN) / "
        "100 (eq 2.21). S = 25400/CN − 254, mm (eq 2.22) — this value is the GRU training target.",
    "Simpan ke Database": "Save to Database",
    "Hasil prediksi ini tersimpan di tab Riwayat milikmu dan tidak ikut masuk ke data bersama.":
        "This prediction is saved in your History tab and is not added to the shared data.",
    "Hasil ini tersimpan di tab Riwayat milikmu dan tidak ikut masuk ke data bersama.":
        "This result is saved in your History tab and is not added to the shared data.",
    "Hasil tampil, tapi gagal disimpan ke riwayatmu: {e}": "The result is shown, but it could not be saved to your history: {e}",
    "Belum ada riwayat klasifikasi milikmu.": "You have no classification history yet.",
    "Masuk untuk menyimpan hasil klasifikasi dan melihat riwayatmu.": "Log in to save classification results and see your history.",
    "Masuk untuk menyimpan hasil prediksi dan melihat riwayatmu.": "Log in to save prediction results and see your history.",
    "Hasil ini tidak disimpan. Masuk untuk menyimpannya ke riwayatmu.": "This result is not saved. Log in to save it to your history.",
    "Hasil prediksi ini tidak disimpan. Masuk untuk menyimpannya ke riwayatmu.": "This prediction is not saved. Log in to save it to your history.",
    "Belum ada riwayat prediksi milikmu.": "You have no prediction history yet.",
    "Data tersimpan, tapi gambar peta gagal disimpan: {e}": "The data was saved, but the map image could not be saved: {e}",
    "Tersimpan ke database — {kec}, periode {tgl}. Data ini sekarang bisa dipakai sebagai riwayat untuk "
    "training/prediksi GRU.":
        "Saved to the database — {kec}, period {tgl}. This data can now be used as history for GRU "
        "training/prediction.",
    "Gagal menyimpan ke database: {e}": "Failed to save to the database: {e}",
    "Diagnostik: rata-rata nilai indeks per kelas hasil prediksi": "Diagnostics: average index values per predicted class",
    "Acuan label ground truth: NDVI ≥ 0,6 → Pervious; 0,2 ≤ NDVI < 0,6 → Pervious/Half-pervious tergantung ENDISI; "
    "0,1 ≤ NDVI < 0,2 → Half-pervious; NDVI < 0,1 → Impervious. Kalau kelas Pervious di tabel bawah rata-rata "
    "NDVI-nya ternyata jauh di bawah 0,6 padahal piksel itu area hutan lebat, kemungkinan besar ada band yang "
    "tertukar slot upload-nya (cek urutan B02/B03/B04/B08/B11/B12), bukan masalah di model.":
        "Ground truth labeling rules: NDVI ≥ 0.6 → Pervious; 0.2 ≤ NDVI < 0.6 → Pervious/Half-pervious depending on "
        "ENDISI; 0.1 ≤ NDVI < 0.2 → Half-pervious; NDVI < 0.1 → Impervious. If the Pervious class in the table "
        "below has an average NDVI far below 0.6 even though those pixels are dense forest, a band was most likely "
        "uploaded to the wrong slot (check the B02/B03/B04/B08/B11/B12 order) — it is not a model problem.",
    "N Piksel": "Pixel Count",
    "NDVI (rata-rata)": "NDVI (mean)",
    "MNDWI (rata-rata)": "MNDWI (mean)",
    "EVI (rata-rata)": "EVI (mean)",
    "ENDISI (rata-rata)": "ENDISI (mean)",
    "Perbandingan citra input & hasil klasifikasi, beserta tabel luas per kelas, akan tampil di sini.":
        "A comparison of the input image & classification result, along with the area table per class, will "
        "appear here.",
}
