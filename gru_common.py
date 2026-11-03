"""
gru_common.py — Modul bersama untuk prediksi infiltrasi (GRU).

Dipakai oleh train_infiltration_model.py, evaluate_infiltration_model.py,
dan infiltration_prediction.py supaya logika CN/S, pembentukan sekuens,
arsitektur model, dan serialisasi tidak diduplikasi di 3 halaman.

Desain mengikuti:
- Subbab 2.3.14 (SCS-CN): CN_komposit = sum(%luas_i * CN_i) / 100,
  S = 25400 / CN - 254 (Potential Maximum Retention, mm) — S inilah
  nilai "infiltrasi" yang diprediksi GRU.
- Data deret waktu tahunan: observasi dengan jumlah persentase ketiga
  kelas < 95% dibuang, lalu nilainya dirata-ratakan per kecamatan per
  tahun karena tanggal citra tidak teratur. Sekuens dibentuk dengan
  sliding window 3 tahun: 4 fitur (%Impervious, %Half-pervious,
  %Pervious, CN_komposit) -> S tahun berikutnya. Sekuens dibagi acak
  (random_state=42) 20% uji, sisanya 80% latih dan 20% validasi.
  Standardisasi Z-score memakai mean/std data latih saja.
- Subbab 3.1 (update semi-otomatis): retraining penuh (bukan incremental
  learning) memakai seluruh data historis + data tahun berjalan, satuan
  waktu = tahun, horizon prediksi dibatasi 1 tahun ke depan dari data
  observasi terakhir.
"""

from __future__ import annotations

import io
import datetime as dt
import numpy as np

# CN per kelas, HSG kelas C (Subbab 2.3.14)
CN_PER_KELAS = {"Pervious": 74, "Half-Pervious": 85, "Impervious": 98}

FEATURES = ["persen_impervious", "persen_half_pervious", "persen_pervious", "cn_komposit"]
PERSEN_MINIMUM = 95.0  # observasi dengan jumlah persentase kelas di bawah ini dianggap tidak lengkap
VAL_RATIO = 0.2  # porsi validasi dari data non-uji
RANDOM_STATE = 42  # sama dengan pembagian data di Colab
LOOKBACK_DEFAULT = 3
TAHUN_FORECAST = 2027  # batas prediksi satu langkah; data historis sampai 2026


def compute_cn_s(persen_pervious: float, persen_half_pervious: float, persen_impervious: float) -> tuple[float, float]:
    """
    CN_komposit = sum(%luas_i * CN_i) / 100  (eq 2.21)
    S = 25400 / CN - 254                      (eq 2.22, mm)
    Persentase dalam skala 0-100.
    """
    cn = (
        persen_pervious * CN_PER_KELAS["Pervious"]
        + persen_half_pervious * CN_PER_KELAS["Half-Pervious"]
        + persen_impervious * CN_PER_KELAS["Impervious"]
    ) / 100.0
    s = 25400.0 / cn - 254.0
    return cn, s


# ============================================================
# PEMBENTUKAN SEKUENS
# ============================================================

def rata_tahunan(history: list[dict]) -> list[dict]:
    """
    history: list dict dari db.get_klasifikasi_history() satu kecamatan.
    Return list dict {tahun, <FEATURES>, s_mm} terurut tahun ASC, tiap nilai = rata-rata citra tahun itu.
    """
    per_tahun = {}
    for h in history:
        if h["persen_pervious"] + h["persen_half_pervious"] + h["persen_impervious"] >= PERSEN_MINIMUM:
            per_tahun.setdefault(h["tanggal_citra"].year, []).append(h)
    return [
        {"tahun": tahun, **{f: float(np.mean([h[f] for h in baris])) for f in FEATURES + ["s_mm"]}}
        for tahun, baris in sorted(per_tahun.items())
    ]


def build_sequences(history: list[dict], lookback: int = LOOKBACK_DEFAULT):
    """
    Sliding window pada deret tahunan: fitur `lookback` baris tahunan -> S baris berikutnya.
    Seperti di Colab, tahun tanpa data tidak memutus jendela (418 baris tahunan -> 292 sekuens).

    Return X (N, lookback, n_fitur), y (N,) berupa s_mm tahun target, dan tahun_target (N,).
    """
    tahunan = rata_tahunan(history)
    X, y, tahun_target = [], [], []
    for i in range(len(tahunan) - lookback):
        window, target = tahunan[i:i + lookback], tahunan[i + lookback]
        X.append([[h[f] for f in FEATURES] for h in window])
        y.append(target["s_mm"])
        tahun_target.append(target["tahun"])

    if not X:
        return np.empty((0, lookback, len(FEATURES))), np.empty((0,)), []
    return np.array(X), np.array(y), tahun_target


def window_terakhir(history: list[dict], lookback: int):
    """X (1, lookback, n_fitur) dari `lookback` tahun terakhir, atau None kalau tidak berturut-turut,
    kurang, atau tidak berakhir tepat setahun sebelum TAHUN_FORECAST."""
    window = rata_tahunan(history)[-lookback:]
    if len(window) < lookback or window[-1]["tahun"] - window[0]["tahun"] != lookback - 1:
        return None
    if window[-1]["tahun"] != TAHUN_FORECAST - 1:
        return None
    return np.array([[[h[f] for f in FEATURES] for h in window]])


# ============================================================
# MODEL (Keras Functional API)
# ============================================================

def build_gru_model(lookback: int, n_features: int, hidden_size: int, learning_rate: float = 0.001):
    import tensorflow as tf
    from tensorflow.keras import layers, Model as KerasModel

    seq_input = layers.Input(shape=(lookback, n_features), name="sekuens")
    gru_out = layers.GRU(hidden_size, name="gru")(seq_input)
    output = layers.Dense(1, name="prediksi_S")(gru_out)

    model = KerasModel(inputs=seq_input, outputs=output)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate), loss="mse")
    return model


class ZScoreScaler:
    """Standardisasi Z-score sederhana, fit pada data training saja."""

    def __init__(self):
        self.mean_ = None
        self.std_ = None

    def fit(self, X: np.ndarray):
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0)
        self.std_[self.std_ == 0] = 1e-8
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean_) / self.std_

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)

    def inverse_transform(self, X: np.ndarray) -> np.ndarray:
        return X * self.std_ + self.mean_


def train_gru(X: np.ndarray, y: np.ndarray, train_ratio: float,
              lookback: int, hidden_size: int, epochs: int, learning_rate: float):
    """
    Split acak per sekuens seperti di Colab (random_state=42): data uji dulu,
    sisanya dibagi lagi menjadi latih dan validasi. Standardisasi Z-score fit
    pada data latih saja, latih model, kembalikan model + scaler + metrik
    latih/validasi/uji.
    """
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    from sklearn.model_selection import train_test_split
    from i18n import t

    if len(X) < 3:
        raise ValueError(t("Butuh minimal 3 sekuens untuk membagi data latih, validasi, dan uji (tersedia {n}).", n=len(X)))

    X_sisa, X_test, y_sisa, y_test = train_test_split(
        X, y, test_size=round(1 - train_ratio, 10), random_state=RANDOM_STATE,
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_sisa, y_sisa, test_size=VAL_RATIO, random_state=RANDOM_STATE,
    )

    n_features = X.shape[-1]
    x_scaler = ZScoreScaler().fit(X_train.reshape(-1, n_features))
    X_train_s = x_scaler.transform(X_train.reshape(-1, n_features)).reshape(X_train.shape)

    y_scaler = ZScoreScaler().fit(y_train.reshape(-1, 1))
    y_train_s = y_scaler.transform(y_train.reshape(-1, 1)).ravel()

    model = build_gru_model(lookback, n_features, hidden_size, learning_rate)
    data_val = None
    if len(X_val) > 0:
        X_val_s = x_scaler.transform(X_val.reshape(-1, n_features)).reshape(X_val.shape)
        data_val = (X_val_s, y_scaler.transform(y_val.reshape(-1, 1)).ravel())
    model.fit(X_train_s, y_train_s, validation_data=data_val, epochs=epochs, verbose=0)

    def _metrik(X_part, y_part):
        if len(X_part) == 0:
            return None
        X_part_s = x_scaler.transform(X_part.reshape(-1, n_features)).reshape(X_part.shape)
        pred_s = model.predict(X_part_s, verbose=0).ravel()
        pred = y_scaler.inverse_transform(pred_s.reshape(-1, 1)).ravel()
        mae = mean_absolute_error(y_part, pred)
        rmse = mean_squared_error(y_part, pred) ** 0.5
        r2 = r2_score(y_part, pred) if len(y_part) > 1 else float("nan")
        mape = float(np.mean(np.abs((y_part - pred) / np.where(y_part == 0, 1e-6, y_part))) * 100)
        return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape, "n": len(X_part)}

    metrik_train = _metrik(X_train, y_train)
    metrik_val = _metrik(X_val, y_val)
    metrik_test = _metrik(X_test, y_test)

    return model, x_scaler, y_scaler, metrik_train, metrik_val, metrik_test


def predict_next(model, x_scaler, y_scaler, X_last: np.ndarray) -> float:
    """X_last shape (1, lookback, n_features) — window lookback-terakhir yang tersedia."""
    n_features = X_last.shape[-1]
    X_last_s = x_scaler.transform(X_last.reshape(-1, n_features)).reshape(X_last.shape)
    pred_s = model.predict(X_last_s, verbose=0).ravel()
    pred = y_scaler.inverse_transform(pred_s.reshape(-1, 1)).ravel()
    return float(pred[0])


# ============================================================
# SERIALISASI MODEL (untuk disimpan sebagai objek biner — kolom Model.file_biner)
# ============================================================

def serialize_bundle(model, x_scaler: ZScoreScaler, y_scaler: ZScoreScaler, lookback: int, hidden_size: int) -> bytes:
    """
    Keras 3 tidak lagi mendukung model.save(BytesIO(), save_format="h5") — harus
    lewat path file (.keras). Jadi disimpan dulu ke file temporer, dibaca lagi
    sebagai bytes, baru dihapus.
    """
    import joblib
    import tempfile
    import os

    with tempfile.TemporaryDirectory() as tmpdir:
        model_path = os.path.join(tmpdir, "model.keras")
        model.save(model_path)
        with open(model_path, "rb") as f:
            model_bytes = f.read()

    bundle_buf = io.BytesIO()
    joblib.dump({
        "model_keras_bytes": model_bytes,
        "x_scaler": x_scaler,
        "y_scaler": y_scaler,
        "lookback": lookback,
        "hidden_size": hidden_size,
        "features": FEATURES,
    }, bundle_buf)
    return bundle_buf.getvalue()


def deserialize_bundle(data: bytes):
    import joblib
    import tempfile
    import os
    import tensorflow as tf

    bundle = joblib.load(io.BytesIO(data))

    # Kompatibel dengan bundle lama (kunci "model_h5_bytes") maupun baru ("model_keras_bytes")
    model_bytes = bundle.get("model_keras_bytes") or bundle.get("model_h5_bytes")
    suffix = ".keras" if "model_keras_bytes" in bundle else ".h5"

    with tempfile.TemporaryDirectory() as tmpdir:
        model_path = os.path.join(tmpdir, f"model{suffix}")
        with open(model_path, "wb") as f:
            f.write(model_bytes)
        model = tf.keras.models.load_model(model_path)

    return {
        "model": model,
        "x_scaler": bundle["x_scaler"],
        "y_scaler": bundle["y_scaler"],
        "lookback": bundle["lookback"],
        "hidden_size": bundle["hidden_size"],
        "features": bundle["features"],
    }


def model_tahunan(loaded: dict) -> bool:
    """False untuk model lama (per citra, dengan input bulan) yang harus dilatih ulang."""
    return loaded["features"] == FEATURES


def next_year_capped(last_date: dt.date) -> int:
    """Horizon prediksi dibatasi 1 tahun setelah observasi terakhir (Subbab 3.1)."""
    return last_date.year + 1


def sanitize_json(obj):
    """
    PostgreSQL (beda dari Python) tidak menerima NaN/Infinity sebagai JSON valid.
    NaN muncul wajar saat R2 dihitung dari 1 titik data (data historis masih sedikit).
    Panggil ini sebelum menyimpan dict metrik/hyperparameter ke kolom JSON di database.
    """
    import math

    if isinstance(obj, dict):
        return {k: sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


# ============================================================
# TAMPILAN MODEL INFORMATION (dipakai di halaman Evaluate Infiltration Model)
# ============================================================

def render_gru_info(info: dict | None = None):
    """Penjelasan GRU + rumus, plus ringkasan parameter model terpilih.

    info (opsional): {"nama_model", "tanggal_dilatih", "hyperparameter": {...},
                      "metrik_training": {"train": {...}, "test": {...}}, "sumber_dataset"}
    Tanpa expander, jadi aman dipanggil dari dalam expander.
    """
    import pandas as pd
    import streamlit as st
    from i18n import t

    info = info or {}
    st.markdown(t("#### Tentang Metode: Gated Recurrent Unit (GRU)"))
    st.markdown(t(
        "**GRU** adalah jenis *recurrent neural network* untuk data berurutan (deret waktu). Ia membaca "
        "beberapa tahun sebelumnya secara berurutan sambil membawa *hidden state* sebagai 'ingatan', lalu "
        "dipakai untuk memprediksi tahun berikutnya. GRU memakai dua gerbang — **update gate** dan "
        "**reset gate** — untuk memutuskan informasi lama mana yang dipertahankan atau dilupakan. Pada sistem "
        "ini, GRU memprediksi nilai **S (infiltrasi, mm)** satu tahun ke depan dari rata-rata tahunan hasil "
        "klasifikasi tutupan lahan tiap kecamatan."
    ))

    st.markdown(t("**1. Persamaan GRU pada tiap langkah waktu t**"))
    st.latex(r"z_t = \sigma\big(W_z x_t + U_z h_{t-1} + b_z\big)\quad\text{(update gate)}")
    st.latex(r"r_t = \sigma\big(W_r x_t + U_r h_{t-1} + b_r\big)\quad\text{(reset gate)}")
    st.latex(r"\tilde{h}_t = \tanh\big(W_h x_t + U_h (r_t \odot h_{t-1}) + b_h\big)\quad\text{(" + t("kandidat state") + ")}")
    st.latex(r"h_t = (1 - z_t)\odot h_{t-1} + z_t \odot \tilde{h}_t")
    st.caption(t(
        "x_t = fitur tahun ke-t, h_t = hidden state, σ = sigmoid, ⊙ = perkalian elemen. "
        "Jumlah elemen h_t adalah **hidden size**."
    ))

    st.markdown(t("**2. Arsitektur model di sistem ini**"))
    st.markdown(t(
        "- **Input sekuens**: `lookback` tahun berturut-turut × 4 fitur rata-rata tahunan (%Impervious, "
        "%Half-Pervious, %Pervious, CN komposit).\n"
        "- **Lapisan GRU** (`hidden size` unit) → menghasilkan hidden state terakhir.\n"
        "- **Dense (1 unit)** → nilai S tahun berikutnya.\n"
        "- Dilatih dengan loss **MSE** dan optimizer **Adam**."
    ))
    st.latex(r"\hat{S}_{t+1} = W_o\,h_t + b_o")

    st.markdown(t("**3. Standardisasi data (Z-score)**"))
    st.latex(r"z = \frac{x-\mu}{\sigma}")
    st.caption(t("μ dan σ dihitung dari data latih saja, lalu dipakai juga untuk data uji dan prediksi."))

    st.markdown(t("**4. Nilai yang diprediksi: S (Potential Maximum Retention)**"))
    st.latex(r"CN_{komposit} = \frac{\sum_i \%luas_i \times CN_i}{100}\qquad S = \frac{25400}{CN_{komposit}} - 254")
    st.caption(t("CN per kelas (HSG kelas C): Pervious = 74, Half-Pervious = 85, Impervious = 98. S makin kecil berarti lahan makin kedap."))

    st.markdown(t("**5. Metrik evaluasi**"))
    st.latex(r"MAE = \frac{1}{n}\sum_{i=1}^{n}|y_i-\hat{y}_i|\qquad RMSE = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}")
    st.latex(r"MAPE = \frac{100\%}{n}\sum_{i=1}^{n}\left|\frac{y_i-\hat{y}_i}{y_i}\right|\qquad R^2 = 1-\frac{\sum (y_i-\hat{y}_i)^2}{\sum (y_i-\bar{y})^2}")
    st.caption(t("MAE, RMSE, dan MAPE: makin kecil makin baik. R²: makin mendekati 1 makin baik (bisa negatif jika model lebih buruk dari sekadar rata-rata)."))

    st.divider()
    st.markdown(t("#### Informasi Model Terpilih"))
    hp = info.get("hyperparameter") or {}
    if not info and not hp:
        st.info(t("Pilih model di tab Evaluasi untuk melihat parameter dan metrik pelatihannya."))
        return

    rows = []

    def add(item, val):
        if val not in (None, "", []):
            rows.append({"Item": t(item), t("Nilai"): str(val)})

    add("Nama model", info.get("nama_model"))
    add("Metode", "GRU")
    add("Dilatih pada", info.get("tanggal_dilatih"))
    add("Lookback", hp.get("lookback"))
    add("Hidden size", hp.get("hidden_size"))
    add("Epochs", hp.get("epochs"))
    add("Learning rate", hp.get("learning_rate"))
    add("Train ratio (%)", hp.get("train_ratio"))
    add("Kecamatan dataset", info.get("sumber_dataset"))
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    mt = (info.get("metrik_training") or {})
    train_m, test_m = mt.get("train"), mt.get("test")
    if train_m or test_m:
        st.write(t("**Performa Saat Pelatihan (Benchmark)**"))
        nama = {"mae": "MAE", "rmse": "RMSE", "mape": "MAPE (%)", "r2": "R²"}

        def _v(d, k):
            v = (d or {}).get(k)
            return round(v, 4) if isinstance(v, (int, float)) else None

        st.dataframe(
            pd.DataFrame([{t("Metrik"): lbl, "Train": _v(train_m, k), "Test": _v(test_m, k)} for k, lbl in nama.items()]),
            hide_index=True, width="stretch",
        )
        st.caption(t("Gunakan sebagai tolok ukur: hasil evaluasi yang jauh lebih buruk dari nilai Test di atas menandakan model perlu dilatih ulang."))