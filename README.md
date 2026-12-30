# CiliWatch

## Sistem Pemantauan Tutupan Lahan dan Infiltrasi Air DAS Ciliwung

CiliWatch merupakan aplikasi berbasis web yang dikembangkan untuk melakukan klasifikasi tutupan lahan dan prediksi infiltrasi potensial pada 42 kecamatan di DAS Ciliwung menggunakan citra satelit Sentinel-2.

Sistem ini mengintegrasikan metode Minimum Covariance Determinant (MCD), Support Vector Machine (SVM), Soil Conservation Service Curve Number (SCS-CN), dan Gated Recurrent Unit (GRU).

## Fitur Aplikasi

- Pra-pemrosesan data menggunakan MCD.
- Pelatihan dan evaluasi model klasifikasi SVM.
- Klasifikasi tutupan lahan.
- Pelatihan dan evaluasi model prediksi GRU.
- Prediksi infiltrasi potensial.
- Visualisasi peta, tabel, dan grafik temporal.
- Pengelolaan pengguna.
- Antarmuka dalam Bahasa Indonesia dan Bahasa Inggris.

## Spesifikasi Perangkat

### Perangkat Keras

- Prosesor Intel Core i5 atau setara.
- RAM minimal 8 GB (disarankan 16 GB).
- Ruang penyimpanan kosong minimal 5 GB.

### Perangkat Lunak

- Windows 10/11 64-bit.
- Python 3.10 atau lebih baru (sesuai kompatibilitas library).
- PostgreSQL.
- pgAdmin 4.
- Browser Chrome, Edge, atau Firefox.

## Panduan Instalasi

### 1. Unduh Program

Unduh repository melalui tombol Code > Download ZIP, kemudian ekstrak folder CiliWatch.

### 2. Membuat Virtual Environment

Buka Command Prompt pada folder CiliWatch, kemudian jalankan:

```bash
python -m venv venv
```

Aktifkan virtual environment:

```bash
.\venv\Scripts\activate
```

### 3. Instalasi Library

Jalankan perintah berikut:

```bash
pip install -r requirements.txt
```

### 4. Konfigurasi Database

1. Buka pgAdmin 4.
2. Hubungkan pgAdmin dengan server PostgreSQL lokal.
3. Buat database baru dengan nama `das_ciliwung`.
4. Impor backup database yang tersedia pada folder `database`
   sesuai format file backup.
5. Buat file `secrets.toml` pada folder `.streamlit`.
6. Masukkan konfigurasi berikut:

```toml
[postgres]
url = "postgresql+psycopg2://postgres:PASSWORD@localhost:5432/das_ciliwung"
```

Ganti PASSWORD dengan password PostgreSQL lokal.

### 5. Menjalankan Aplikasi

Jalankan perintah berikut pada terminal:

```bash
streamlit run MyApp.py
```

Aplikasi dapat diakses melalui browser pada alamat:

http://localhost:8501

## Data yang Dibutuhkan

Citra satelit Sentinel-2 yang telah dipotong sesuai wilayah kecamatan dalam format .tif atau .jp2.

Band yang digunakan:

| Band | Keterangan                    |
| ---- | ----------------------------- |
| B02  | Blue                          |
| B03  | Green                         |
| B04  | Red                           |
| B08  | Near Infrared (NIR)           |
| B11  | Shortwave Infrared 1 (SWIR-1) |
| B12  | Shortwave Infrared 2 (SWIR-2) |

Gunakan citra yang telah diseleksi dan tidak tertutup awan.

Untuk pelatihan model klasifikasi, diperlukan data ground truth dalam format Parquet atau CSV yang memuat kolom NDVI, MNDWI, EVI, ENDISI, dan LABEL.

## Hak Akses Pengguna

### Admin

- Pra-pemrosesan MCD.
- Pelatihan dan evaluasi model SVM dan GRU.
- Klasifikasi tutupan lahan.
- Impor massal data citra.
- Prediksi infiltrasi.
- Penyimpanan hasil ke database bersama.
- Pembaruan model.
- Pengelolaan pengguna.

### User

- Klasifikasi tutupan lahan.
- Prediksi infiltrasi.
- Mengakses data yang telah tersedia.
- Mengakses riwayat pribadi setelah login.
- Mengakses halaman Bantuan dan Tentang.

User tidak memiliki hak akses untuk menambahkan hasil pengolahan ke database bersama yang digunakan untuk pelatihan.

Aplikasi juga dapat digunakan tanpa login, tetapi hasil pengolahan tidak tersimpan dalam riwayat pribadi.

## Akun Administrator

Akun administrator dibuat secara otomatis ketika sistem melakukan inisialisasi dan belum terdapat akun admin.

Username: admin
Password: admin123

Akun bawaan hanya ditujukan untuk pengujian aplikasi secara lokal. Untuk penggunaan lainnya, tentukan password admin melalui environment variable CILIWATCH_ADMIN_PASSWORD sebelum akun pertama kali dibuat.

Pengguna biasa dapat membuat akun melalui halaman Daftar.

## Batasan Sistem

- Wilayah penelitian mencakup 42 kecamatan di DAS Ciliwung.
- Data historis mencakup periode 2017–2026.
- Tahun target prediksi adalah 2027.
- Prediksi menggunakan data historis tiga tahun.
- Sistem tidak melakukan penyaringan awan secara otomatis.
- Nilai infiltrasi potensial direpresentasikan oleh nilai potensi retensi maksimum (S) dalam satuan milimeter, bukan pengukuran infiltrasi secara langsung.

## Manual Penggunaan

Panduan lengkap penggunaan aplikasi tersedia pada:

[MANUAL BOOK CILIWATCH](docs/MANUAL%20BOOK%20CILIWATCH.pdf)

Python version: Python 3.12.6

## Instalasi Otomatis (Windows)

1. Pastikan Python dan PostgreSQL telah terinstal.
2. Jalankan file `install.bat` untuk menginstal library.
3. Restore database dari folder `database`.
4. Salin `.streamlit/secrets.example.toml` menjadi
   `.streamlit/secrets.toml`.
5. Sesuaikan konfigurasi koneksi PostgreSQL.
6. Jalankan file `run.bat` untuk membuka aplikasi CiliWatch.
