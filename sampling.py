"""Reservoir sampling (Algoritma R) per kelas — hasilnya identik dengan loop per-baris di notebook Colab,
tapi divektorkan supaya cepat. Dipakai di Pra-pemrosesan (MCD) dan Latih Model Klasifikasi.

Seperti di Colab, SATU generator acak dipakai bersama semua kelas, jadi urutan pemanggilan tambah()
(urutan batch & urutan kelas di dalam batch) ikut menentukan hasilnya."""
import numpy as np


class Reservoir:
    def __init__(self, kapasitas: int, n_fitur: int, seed: int = 42, dtype=np.float32):
        self.kapasitas, self.n_fitur, self.dtype = kapasitas, n_fitur, dtype
        self.rng = np.random.default_rng(seed)
        self._data, self._isi, self.dilihat = {}, {}, {}

    def tambah(self, kelas, X):
        """Masukkan baris-baris X (berurutan) ke reservoir kelas tsb."""
        if kelas not in self._data:
            self._data[kelas] = np.empty((self.kapasitas, self.n_fitur), dtype=self.dtype)
            self._isi[kelas], self.dilihat[kelas] = 0, 0
        isi = self._isi[kelas]
        n_isi = min(len(X), self.kapasitas - isi)                 # reservoir belum penuh: langsung masuk
        self._data[kelas][isi:isi + n_isi] = X[:n_isi]
        self._isi[kelas] += n_isi
        self.dilihat[kelas] += n_isi
        sisa = X[n_isi:]
        if len(sisa):                                              # sudah penuh: ganti slot acak j < kapasitas
            awal = self.dilihat[kelas]
            j = self.rng.integers(0, np.arange(awal + 1, awal + len(sisa) + 1))
            self.dilihat[kelas] += len(sisa)
            kena = np.flatnonzero(j < self.kapasitas)
            if len(kena):
                # slot yang kena berkali-kali: baris TERAKHIR yang menang (sama seperti loop Colab)
                _, idx_terakhir = np.unique(j[kena][::-1], return_index=True)
                pilih = kena[len(kena) - 1 - idx_terakhir]
                self._data[kelas][j[pilih]] = sisa[pilih]

    def hasil(self):
        """{kelas: array baris reservoir}"""
        return {k: self._data[k][:self._isi[k]] for k in self._data}
