import streamlit as st
from style import page_header
from i18n import t

page_header(
    t("Bantuan"),
    t("Panduan penggunaan sistem CiliWatch: klasifikasi tutupan lahan dan prediksi infiltrasi."),
)

tab_klas, tab_pred = st.tabs([t("Panduan Klasifikasi"), t("Panduan Prediksi")])

# ============================================================
# PANDUAN KLASIFIKASI
# ============================================================
with tab_klas:
    st.markdown(t("#### Klasifikasi Tutupan Lahan (SVM)"))
    st.write(t(
        "Bagian ini dipakai untuk memetakan tutupan lahan satu kecamatan menjadi tiga kelas — "
        "Pervious, Half-Pervious, dan Impervious — lalu menghitung luas, CN komposit, dan nilai S (infiltrasi)."
    ))

    st.markdown(t("**Alur singkat:** Persiapan Data → Latih → Evaluasi → Klasifikasi Tutupan Lahan → Simpan ke Database"))

    with st.expander(t("1. Persiapan Data — Pra-pemrosesan (MCD)"), expanded=True):
        st.markdown(t(
            "- Buka menu **Persiapan Data → Pra-pemrosesan (MCD)**.\n"
            "- Halaman ini membersihkan outlier dari dataset ground truth (NDVI, MNDWI, EVI, ENDISI) "
            "sebelum dipakai untuk melatih model.\n"
            "- Hasilnya dipakai sebagai data latih di langkah berikutnya."
        ))

    with st.expander(t("2. Latih Model Klasifikasi"), expanded=True):
        st.markdown(t(
            "- Buka **Klasifikasi → Latih Model Klasifikasi**.\n"
            "- Atur parameter SVM (misalnya **C**, **gamma**, dan **rasio train:test**), lalu latih model.\n"
            "- Model otomatis tersimpan dan muncul di daftar *Model tersimpan* pada halaman lain.\n"
            "- Gunakan nama model yang jelas supaya mudah dibedakan."
        ))

    with st.expander(t("3. Evaluasi Model Klasifikasi"), expanded=True):
        st.markdown(t(
            "- Buka **Klasifikasi → Evaluasi Model Klasifikasi**.\n"
            "- Pilih model terlatih, lalu uji pada data uji. Hasilnya berupa Accuracy, Precision, "
            "Recall, F1-score, dan confusion matrix.\n"
            "- Bandingkan dengan nilai *benchmark* saat pelatihan; kalau jauh lebih rendah, latih ulang model."
        ))

    with st.expander(t("4. Klasifikasi Tutupan Lahan"), expanded=True):
        st.markdown(t(
            "- Buka **Klasifikasi → Klasifikasi Tutupan Lahan**, tab **Klasifikasi**.\n"
            "- Isi **nama kecamatan** dan **tanggal citra**. Lokasi folder bersifat opsional.\n"
            "- Pilih **model SVM** terlatih.\n"
            "- Pilih sumber data:\n"
            "  - **Upload citra baru**: upload 6 band Sentinel-2 yang sudah di-mask ke area kecamatan "
            "(B02, B03, B04, B08, B11, B12), lalu klik **Jalankan Klasifikasi**.\n"
            "  - **Gunakan data tersimpan (database)**: lihat kembali hasil klasifikasi yang pernah disimpan, "
            "tanpa upload ulang.\n"
            "- Hasilnya: peta klasifikasi, luas dan water content per kelas, CN komposit, dan S (mm)."
        ))
        st.warning(t(
            "Pastikan keenam band diupload pada slot yang benar. Band yang tertukar membuat hasil "
            "klasifikasi tidak masuk akal (misalnya NDVI area hutan terlalu rendah)."
        ))

    with st.expander(t("5. Simpan ke Database & Riwayat"), expanded=True):
        st.markdown(t(
            "- Setelah klasifikasi selesai, klik **Simpan ke Database**. Hasil dan gambar peta tersimpan.\n"
            "- Satu hasil tersimpan = satu titik data deret waktu yang nantinya dipakai untuk melatih "
            "dan menjalankan prediksi GRU.\n"
            "- Tab **Riwayat** menampilkan seluruh periode yang sudah tersimpan untuk tiap kecamatan. "
            "User biasa hanya melihat riwayat miliknya sendiri, dan hasilnya tidak ikut ke data bersama.\n"
            "- Semakin banyak periode yang disimpan, semakin baik data untuk model prediksi."
        ))

# ============================================================
# PANDUAN PREDIKSI
# ============================================================
with tab_pred:
    st.markdown(t("#### Prediksi Infiltrasi (GRU)"))
    st.write(t(
        "Bagian ini memprediksi nilai infiltrasi (S, mm) satu tahun ke depan dari rata-rata tahunan hasil klasifikasi "
        "tutupan lahan yang sudah tersimpan di database."
    ))

    st.info(t(
        "Prasyarat: setiap kecamatan sudah punya beberapa periode hasil klasifikasi tersimpan di database "
        "(lakukan Panduan Klasifikasi sampai langkah *Simpan ke Database* untuk tiap tahun/periode citra). "
        "Untuk melatih model, tiap kecamatan butuh lebih banyak tahun daripada nilai lookback."
    ))

    st.markdown(t("**Alur singkat:** Latih Model Infiltrasi → Evaluasi → Prediksi Infiltrasi → Perbarui Model"))

    with st.expander(t("1. Latih Model Infiltrasi"), expanded=True):
        st.markdown(t(
            "- Buka **Prediksi → Latih Model Infiltrasi**, tab **Latih**.\n"
            "- Pilih kecamatan yang datanya dipakai. Menggabungkan beberapa kecamatan memperbanyak data latih.\n"
            "- Atur hyperparameter: **lookback**, **hidden size**, **epochs**, **train ratio**, **learning rate**. "
            "Arahkan kursor ke tanda (?) untuk penjelasan tiap parameter.\n"
            "- Titik awal yang disarankan: lookback 3, hidden size 10, epochs 100, train ratio 80%, "
            "learning rate 0,001.\n"
            "- Klik **Latih Model GRU**. Model dan metriknya (MAE, RMSE, MAPE, R²) tersimpan di database.\n"
            "- Tab **Riwayat** menampilkan semua model GRU yang pernah dilatih."
        ))

    with st.expander(t("2. Evaluasi Model Infiltrasi"), expanded=True):
        st.markdown(t(
            "- Buka **Prediksi → Evaluasi Model Infiltrasi**.\n"
            "- Pilih model GRU lalu uji kinerjanya. Metrik error yang kecil dan R² yang tinggi "
            "menandakan model memprediksi dengan baik.\n"
            "- Kalau datanya masih sedikit, metrik uji bisa tidak stabil atau tidak tersedia."
        ))

    with st.expander(t("3. Prediksi Infiltrasi"), expanded=True):
        st.markdown(t(
            "- Buka **Prediksi → Prediksi Infiltrasi**, tab **Prediksi**.\n"
            "- Pilih **kecamatan**, **tahun target**, dan **model GRU**. Tahun target dibatasi maksimal "
            "1 tahun setelah data observasi terakhir.\n"
            "- Pilih **model SVM** dan upload **6 band citra** kecamatan tersebut (untuk menggambar peta).\n"
            "- Klik **Jalankan Prediksi Infiltrasi**. Hasilnya:\n"
            "  - nilai **S prediksi** untuk tahun berikutnya,\n"
            "  - peta infiltrasi **kondisi saat ini** (per piksel),\n"
            "  - peta **prediksi** tahun berikutnya (hanya visualisasi: pola citra diskalakan, karena GRU "
            "memprediksi satu nilai per kecamatan).\n"
            "- Grafik **Analisis Temporal** menampilkan garis Aktual dan Prediksi dalam satu grafik."
        ))
        st.caption(t(
            "Prediksi tidak diperpanjang lebih dari 1 tahun karena kesalahan akan menumpuk jika hasil "
            "prediksi dipakai lagi sebagai input."
        ))

    with st.expander(t("4. Riwayat & Perbarui Model"), expanded=True):
        st.markdown(t(
            "- Tab **Riwayat** menampilkan tabel S per periode (aktual dan prediksi). Jika ada baris "
            "prediksi duplikat, tersedia tombol untuk membersihkannya. User biasa hanya melihat riwayat "
            "prediksi miliknya sendiri.\n"
            "- Tab **Perbarui Model (Semi-Otomatis)** dipakai setelah ada data klasifikasi baru: pilih "
            "model acuan, klik **Latih Ulang & Evaluasi**, bandingkan metrik model lama dan baru, lalu "
            "putuskan apakah model baru disimpan.\n"
            "- Menyimpan model baru **tidak** menghapus model lama; keduanya tetap bisa dipilih."
        ))

st.caption(t("Butuh informasi tentang sistem? Lihat halaman Tentang."))
