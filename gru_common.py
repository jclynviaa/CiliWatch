"""
gru_common.py — Modul bersama untuk prediksi infiltrasi (GRU).

Dipakai oleh train_infiltration_model.py, evaluate_infiltration_model.py,
dan infiltration_prediction.py supaya logika CN/S, pembentukan sekuens,
arsitektur model, dan serialisasi tidak diduplikasi di 3 halaman.

Desain mengikuti:
- Subbab 2.3.14 (SCS-CN): CN_komposit = sum(%luas_i * CN_i) / 100,
  S = 25400 / CN - 254 (Potential Maximum Retention, mm) — S inilah
  nilai "infiltrasi" yang diprediksi GRU.
- Lampiran 12 (arsitektur GRU): fitur input per timestep = (%Pervious,
  %Half-pervious, %Impervious, CN_komposit), lookback default 3,
  sin(bulan) & cos(bulan) dari periode target digabung (concat) dengan
  hidden state akhir GRU sebelum Dense output, standardisasi Z-score
  memakai mean/std data training.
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

FEATURES = ["persen_pervious", "persen_half_pervious", "persen_impervious", "cn_komposit"]
LOOKBACK_DEFAULT = 3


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

def build_sequences(history: list[dict], lookback: int = LOOKBACK_DEFAULT):
    """
    history: list dict terurut tanggal_citra ASC, tiap dict berisi
    tanggal_citra, persen_pervious, persen_half_pervious, persen_impervious,
    cn_komposit, s_mm (format sama seperti db.get_klasifikasi_history()).

    Return X (N, lookback, 4), month_sincos (N, 2) dari bulan periode target,
    y (N,) berupa s_mm periode target, dan tanggal_target (N,) untuk pelaporan.
    """
    if len(history) <= lookback:
        return np.empty((0, lookback, 4)), np.empty((0, 2)), np.empty((0,)), []

    X, month_sincos, y, tanggal_target = [], [], [], []
    for i in range(len(history) - lookback):
        window = history[i:i + lookback]
        target = history[i + lookback]

        feats = np.array([[h[f] for f in FEATURES] for h in window])
        X.append(feats)

        bulan = target["tanggal_citra"].month if hasattr(target["tanggal_citra"], "month") else 1
        month_sincos.append([np.sin(2 * np.pi * bulan / 12), np.cos(2 * np.pi * bulan / 12)])

        y.append(target["s_mm"])
        tanggal_target.append(target["tanggal_citra"])

    return np.array(X), np.array(month_sincos), np.array(y), tanggal_target


def next_month_sincos(last_date) -> np.ndarray:
    """sin/cos bulan untuk 1 periode setelah last_date (dipakai saat prediksi ke depan)."""
    bulan_next = (last_date.month % 12) + 1
    return np.array([[np.sin(2 * np.pi * bulan_next / 12), np.cos(2 * np.pi * bulan_next / 12)]])


# ============================================================
# MODEL (Keras Functional API — 2 input: sekuens + sin/cos bulan)
# ============================================================

def build_gru_model(lookback: int, n_features: int, hidden_size: int, learning_rate: float = 0.001):
    import tensorflow as tf
    from tensorflow.keras import layers, Model as KerasModel

    seq_input = layers.Input(shape=(lookback, n_features), name="sekuens")
    month_input = layers.Input(shape=(2,), name="sin_cos_bulan")

    gru_out = layers.GRU(hidden_size, name="gru")(seq_input)
    merged = layers.Concatenate(name="gabung_hidden_bulan")([gru_out, month_input])
    output = layers.Dense(1, name="prediksi_S")(merged)

    model = KerasModel(inputs=[seq_input, month_input], outputs=output)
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


def train_gru(X: np.ndarray, month_sincos: np.ndarray, y: np.ndarray, train_ratio: float,
              lookback: int, hidden_size: int, epochs: int, learning_rate: float):
    """
    Split berdasarkan urutan waktu (bukan acak — wajar untuk time-series),
    standardisasi Z-score fit pada train saja, latih model, kembalikan
    model + scaler + metrik train/test.
    """
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    n = len(X)
    split_idx = max(int(n * train_ratio), 1)

    X_train, X_test = X[:split_idx], X[split_idx:]
    m_train, m_test = month_sincos[:split_idx], month_sincos[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    n_features = X.shape[-1]
    x_scaler = ZScoreScaler().fit(X_train.reshape(-1, n_features))
    X_train_s = x_scaler.transform(X_train.reshape(-1, n_features)).reshape(X_train.shape)

    y_scaler = ZScoreScaler().fit(y_train.reshape(-1, 1))
    y_train_s = y_scaler.transform(y_train.reshape(-1, 1)).ravel()

    model = build_gru_model(lookback, n_features, hidden_size, learning_rate)
    model.fit([X_train_s, m_train], y_train_s, epochs=epochs, verbose=0)

    def _metrik(X_part, m_part, y_part):
        if len(X_part) == 0:
            return None
        X_part_s = x_scaler.transform(X_part.reshape(-1, n_features)).reshape(X_part.shape)
        pred_s = model.predict([X_part_s, m_part], verbose=0).ravel()
        pred = y_scaler.inverse_transform(pred_s.reshape(-1, 1)).ravel()
        mae = mean_absolute_error(y_part, pred)
        rmse = mean_squared_error(y_part, pred) ** 0.5
        r2 = r2_score(y_part, pred) if len(y_part) > 1 else float("nan")
        mape = float(np.mean(np.abs((y_part - pred) / np.where(y_part == 0, 1e-6, y_part))) * 100)
        return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape, "n": len(X_part)}

    metrik_train = _metrik(X_train, m_train, y_train)
    metrik_test = _metrik(X_test, m_test, y_test)

    return model, x_scaler, y_scaler, metrik_train, metrik_test


def predict_next(model, x_scaler, y_scaler, X_last: np.ndarray, month_sincos_next: np.ndarray) -> float:
    """X_last shape (1, lookback, n_features) — window lookback-terakhir yang tersedia."""
    n_features = X_last.shape[-1]
    X_last_s = x_scaler.transform(X_last.reshape(-1, n_features)).reshape(X_last.shape)
    pred_s = model.predict([X_last_s, month_sincos_next], verbose=0).ravel()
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
        "beberapa periode sebelumnya secara berurutan sambil membawa *hidden state* sebagai 'ingatan', lalu "
        "dipakai untuk memprediksi periode berikutnya. GRU memakai dua gerbang — **update gate** dan "
        "**reset gate** — untuk memutuskan informasi lama mana yang dipertahankan atau dilupakan. Pada sistem "
        "ini, GRU memprediksi nilai **S (infiltrasi, mm)** satu periode ke depan dari riwayat hasil "
        "klasifikasi tutupan lahan."
    ))

    st.markdown(t("**1. Persamaan GRU pada tiap langkah waktu t**"))
    st.latex(r"z_t = \sigma\big(W_z x_t + U_z h_{t-1} + b_z\big)\quad\text{(update gate)}")
    st.latex(r"r_t = \sigma\big(W_r x_t + U_r h_{t-1} + b_r\big)\quad\text{(reset gate)}")
    st.latex(r"\tilde{h}_t = \tanh\big(W_h x_t + U_h (r_t \odot h_{t-1}) + b_h\big)\quad\text{(" + t("kandidat state") + ")}")
    st.latex(r"h_t = (1 - z_t)\odot h_{t-1} + z_t \odot \tilde{h}_t")
    st.caption(t(
        "x_t = fitur periode ke-t, h_t = hidden state, σ = sigmoid, ⊙ = perkalian elemen. "
        "Jumlah elemen h_t adalah **hidden size**."
    ))

    st.markdown(t("**2. Arsitektur model di sistem ini**"))
    st.markdown(t(
        "- **Input sekuens**: `lookback` periode terakhir × 4 fitur (%Pervious, %Half-Pervious, %Impervious, CN komposit).\n"
        "- **Lapisan GRU** (`hidden size` unit) → menghasilkan hidden state terakhir.\n"
        "- **Digabung** dengan penanda bulan periode target: sin dan cos bulan.\n"
        "- **Dense (1 unit)** → nilai S yang diprediksi.\n"
        "- Dilatih dengan loss **MSE** dan optimizer **Adam**."
    ))
    st.latex(r"\sin\!\Big(\frac{2\pi\,m}{12}\Big),\ \cos\!\Big(\frac{2\pi\,m}{12}\Big)\qquad m=\text{" + t("bulan periode target") + "}")
    st.latex(r"\hat{S}_{t+1} = W_o\,[\,h_t\ ;\ \sin,\cos\,] + b_o")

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