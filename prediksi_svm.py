"""Pembacaan citra dan prediksi SVM per piksel, sama dengan alur klasifikasi di Colab.

Prediksi dibagi menjadi potongan lalu dikerjakan bersamaan dengan thread (libsvm melepas GIL),
sehingga hasilnya identik dengan clf.predict(X) biasa, hanya lebih cepat."""
import os

import numpy as np

MIN_PER_POTONG = 20_000  # di bawah ini overhead thread tidak sebanding
BANDS = ["B02", "B03", "B04", "B08", "B11", "B12"]


def _awal_file(sumber):
    """File upload harus digulung ke awal supaya bisa dibuka lebih dari sekali."""
    if hasattr(sumber, "seek"):
        sumber.seek(0)
    return sumber


def siapkan_citra(sumber):
    """Baca 6 band lalu hitung 4 fitur SVM. sumber = {band: path atau file upload}.

    Semua band disamakan ke ukuran B04 (bilinear) dan dibagi 10000 bila maksimumnya > 10.
    Nodata = B02, B03, B04, B08 semuanya 0. Tidak ada penyaringan awan.
    Return dict berisi band, ndvi/mndwi/evi/endisi/lswi, fitur (h, w, 4), nodata, dan valid.
    """
    import rasterio
    from rasterio.enums import Resampling
    from i18n import t

    with rasterio.open(_awal_file(sumber["B04"])) as src:
        ukuran = (src.height, src.width)

    c = {}
    for b in BANDS:
        with rasterio.open(_awal_file(sumber[b])) as src:
            arr = src.read(1, out_shape=ukuran, resampling=Resampling.bilinear).astype("float32")
        c[b] = arr / 10000.0 if np.nanmax(arr) > 10 else arr

    kosong = [b for b in BANDS if not (c[b] > 0).any()]
    if kosong:
        raise ValueError(t(
            "Citra ini tidak punya piksel valid, jadi tidak bisa diklasifikasi. "
            "Band yang kosong: {band}. Periksa atau unduh ulang file tersebut.",
            band=", ".join(kosong),
        ))

    eps = 1e-10
    blue, green, red, nir, swir1 = c["B02"], c["B03"], c["B04"], c["B08"], c["B11"]
    c["ndvi"] = (nir - red) / (nir + red + eps)
    c["mndwi"] = (green - swir1) / (green + swir1 + eps)
    c["evi"] = 2.5 * (nir - red) / (nir + 6 * red - 7.5 * blue + 1 + eps)
    c["endisi"] = (blue - (swir1 + nir) / 2) / (blue + (swir1 + nir) / 2 + eps)
    c["lswi"] = (nir - swir1) / (nir + swir1 + eps)  # Subbab 2.3.6.5, bukan fitur SVM

    c["fitur"] = np.stack([c["ndvi"], c["mndwi"], c["evi"], c["endisi"]], axis=-1)  # urutan wajib sama dengan training
    c["nodata"] = (blue == 0) & (green == 0) & (red == 0) & (nir == 0)
    c["valid"] = ~c["nodata"] & np.isfinite(c["fitur"]).all(axis=-1)
    return c


def prediksi_svm(clf, X):
    """Sama dengan clf.predict(X), tetapi dikerjakan paralel untuk data besar."""
    n_core = os.cpu_count() or 1
    n_potong = min(n_core * 4, len(X) // MIN_PER_POTONG)
    if n_core == 1 or n_potong < 2:
        return clf.predict(X)
    from joblib import Parallel, delayed
    hasil = Parallel(n_jobs=n_core, backend="threading")(
        delayed(clf.predict)(p) for p in np.array_split(X, n_potong)
    )
    return np.concatenate(hasil)
