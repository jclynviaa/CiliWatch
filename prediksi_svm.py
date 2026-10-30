"""Prediksi SVM per piksel secara paralel di semua core CPU.

Data dibagi menjadi potongan lalu diprediksi bersamaan dengan thread (libsvm melepas GIL),
sehingga hasilnya identik dengan clf.predict(X) biasa, hanya lebih cepat."""
import os

import numpy as np

MIN_PER_POTONG = 20_000  # di bawah ini overhead thread tidak sebanding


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
