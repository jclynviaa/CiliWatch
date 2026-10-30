"""Penyimpanan & pemilihan model terlatih.

Model SVM disimpan otomatis di folder `models/classification/` (sejajar dengan MyApp.py):
  - <nama>.joblib : bundle berisi model, scaler, dan metadata pelatihan
  - <nama>.json   : salinan metadata (dibaca cepat untuk daftar model & Model Information)
"""
import datetime
import json
import re
from pathlib import Path

import joblib
import streamlit as st
from i18n import t

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models" / "classification"
EVAL_HISTORY_PATH = BASE_DIR / "evaluation_history.csv"

EVAL_HISTORY_COLUMNS = [
    "Waktu", "Model", "Data Uji", "Jumlah Data",
    "Accuracy", "Precision", "Recall", "F1-score", "Durasi (detik)",
]


# ============================================================
# Simpan & baca model
# ============================================================

def _safe_name(name):
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name).strip()).strip("._")
    return name or "model"


def save_model(name, bundle, meta):
    """Simpan model + metadata. Kalau nama sudah dipakai, otomatis diberi akhiran _2, _3, ...

    Return: (nama_final, bundle_dengan_meta)
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    base = _safe_name(name)
    final, i = base, 2
    while (MODELS_DIR / f"{final}.joblib").exists():
        final = f"{base}_{i}"
        i += 1

    meta = dict(meta, nama=final)
    bundle = dict(bundle, meta=meta)
    joblib.dump(bundle, MODELS_DIR / f"{final}.joblib")
    (MODELS_DIR / f"{final}.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return final, bundle


def list_models():
    """Daftar model tersimpan, yang terbaru di atas."""
    if not MODELS_DIR.exists():
        return []
    items = []
    for p in MODELS_DIR.glob("*.joblib"):
        meta = None
        meta_path = p.with_suffix(".json")
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = None
        # Folder ini khusus model SVM. Model GRU (prediksi infiltrasi) disimpan di database,
        # jadi file GRU yang nyasar ke sini (sisa versi lama) dilewati — dicek lewat nama
        # file dan lewat metadata.
        if p.stem.upper().startswith("GRU") or "GRU" in str((meta or {}).get("metode", "")).upper():
            continue
        items.append({"name": p.stem, "path": p, "meta": meta, "mtime": p.stat().st_mtime})
    items.sort(key=lambda m: m["mtime"], reverse=True)
    return items


def basic_meta(bundle):
    """Metadata minimal yang bisa dibaca langsung dari model (untuk model lama tanpa metadata)."""
    clf = bundle["model"]
    gamma_nilai = getattr(clf, "_gamma", None)
    return {
        "metode": "SVM (kernel RBF)",
        "C": float(clf.C),
        "gamma_nilai": float(gamma_nilai) if isinstance(gamma_nilai, (int, float)) else None,
        "kelas": [str(c) for c in clf.classes_],
        "n_support": {str(c): int(n) for c, n in zip(clf.classes_, clf.n_support_)},
    }


class ModelHandle:
    """Pegangan ke model terpilih (dari daftar tersimpan atau file upload)."""

    def __init__(self, name, meta, path=None, bundle=None):
        self.name = name
        self.meta = meta
        self._path = path
        self._bundle = bundle

    def load(self):
        if self._bundle is None:
            self._bundle = joblib.load(self._path)
        return self._bundle

    def info(self):
        """Metadata lengkap bila ada; kalau tidak, metadata minimal dari model."""
        return self.meta or basic_meta(self.load())


def model_picker(key, label=None):
    """Widget pemilih model. Return ModelHandle, atau None kalau belum ada yang dipilih."""
    label = label or t("Model SVM terlatih")
    stored = list_models()

    if stored:
        source = st.radio(
            t("Sumber model"), ["Model tersimpan", "Upload file (.joblib)"], format_func=t,
            horizontal=True, key=f"{key}_source",
        )
    else:
        source = "Upload file (.joblib)"
        st.info(t("Belum ada model tersimpan. Latih model di halaman Latih Model Klasifikasi, atau upload file model."))

    if source == "Model tersimpan":
        def _label(m):
            waktu = (m["meta"] or {}).get("waktu") or datetime.datetime.fromtimestamp(m["mtime"]).strftime("%Y-%m-%d %H:%M")
            return f"{m['name']}  ({waktu})"

        by_name = {m["name"]: m for m in stored}
        name = st.selectbox(label, list(by_name), format_func=lambda n: _label(by_name[n]), key=f"{key}_stored")
        m = by_name[name]
        return ModelHandle(m["name"], m["meta"], path=m["path"])

    up = st.file_uploader(label, type=["joblib", "pkl"], key=f"{key}_upload")
    if up is None:
        return None
    try:
        bundle = joblib.load(up)
        if not isinstance(bundle, dict) or "model" not in bundle or "scaler" not in bundle:
            raise ValueError(t("isi file bukan bundle model + scaler dari halaman Latih Model Klasifikasi"))
    except Exception as e:
        st.error(t("File model tidak bisa dibaca: {e}", e=e))
        return None
    return ModelHandle(up.name, bundle.get("meta"), bundle=bundle)


# ============================================================
# Tampilan Model Information
# ============================================================

def render_svm_explanation(meta=None):
    """Penjelasan konsep SVM + rumus yang dipakai (tanpa expander, supaya aman dipakai di dalam expander)."""
    meta = meta or {}
    st.markdown(t("#### Tentang Metode: Support Vector Machine (SVM)"))
    st.markdown(t(
        "**SVM** adalah metode *supervised learning* untuk klasifikasi. Ia mencari **hyperplane** (garis/bidang "
        "pemisah) yang memisahkan kelas-kelas data dengan **margin** selebar mungkin. Data yang tepat berada di "
        "tepi margin disebut **support vector** — hanya titik-titik inilah yang menentukan posisi hyperplane. "
        "Pada sistem ini, SVM mengklasifikasikan tiap piksel citra menjadi **Pervious**, **Half-Pervious**, atau "
        "**Impervious** berdasarkan empat fitur: NDVI, MNDWI, EVI, dan ENDISI."
    ))

    st.markdown(t("**1. Hyperplane dan margin**"))
    st.latex(r"f(\mathbf{x}) = \mathbf{w}\cdot\mathbf{x} + b, \qquad \hat{y} = \operatorname{sign}\big(f(\mathbf{x})\big)")
    st.caption(t("w = vektor bobot, b = bias. Lebar margin = 2/‖w‖, sehingga memaksimalkan margin sama dengan meminimalkan ‖w‖."))

    st.markdown(t("**2. Soft margin (parameter C)**"))
    st.latex(r"\min_{\mathbf{w},b,\xi}\ \tfrac{1}{2}\lVert\mathbf{w}\rVert^{2} + C\sum_{i=1}^{n}\xi_i \quad\text{" + t("dengan") + r"}\quad y_i(\mathbf{w}\cdot\mathbf{x}_i + b)\ge 1-\xi_i,\ \xi_i\ge 0")
    st.caption(t(
        "ξ (slack) membolehkan sebagian data melanggar margin. **C** mengatur kompromi: C besar → hukuman "
        "kesalahan besar, margin sempit, risiko overfitting; C kecil → margin lebar, model lebih longgar."
    ))

    st.markdown(t("**3. Kernel RBF (parameter gamma)**"))
    st.latex(r"K(\mathbf{x}_i,\mathbf{x}_j) = \exp\!\big(-\gamma\,\lVert\mathbf{x}_i-\mathbf{x}_j\rVert^{2}\big)")
    st.latex(r"f(\mathbf{x}) = \sum_{i\in SV}\alpha_i\,y_i\,K(\mathbf{x}_i,\mathbf{x}) + b")
    st.caption(t(
        "Kernel memetakan data ke ruang berdimensi lebih tinggi sehingga kelas yang tidak bisa dipisah garis lurus "
        "menjadi terpisah. **gamma** mengatur jangkauan pengaruh tiap titik: gamma besar → batas keputusan "
        "sangat lekuk (rawan overfitting); gamma kecil → batas lebih halus. "
        "Pada pengaturan 'scale', gamma = 1 / (jumlah fitur × varians data)."
    ))

    st.markdown(t("**4. Klasifikasi lebih dari dua kelas**"))
    st.markdown(t(
        "SVM pada dasarnya biner. Untuk 3 kelas dipakai strategi **one-vs-one**: dibuat K(K−1)/2 = 3 pengklasifikasi "
        "(Pervious–Half, Pervious–Impervious, Half–Impervious), lalu kelas akhir ditentukan lewat voting terbanyak."
    ))

    st.markdown(t("**5. Fitur masukan (dihitung dari band Sentinel-2)**"))
    st.latex(r"NDVI = \frac{B08 - B04}{B08 + B04}\qquad MNDWI = \frac{B03 - B11}{B03 + B11}")
    st.latex(r"EVI = 2.5\,\frac{B08 - B04}{B08 + 6\,B04 - 7.5\,B02 + 1}")
    st.latex(r"ENDISI = \frac{B02 - \alpha\,\big(\tfrac{B11}{B12} + MNDWI^{2}\big)}{B02 + \alpha\,\big(\tfrac{B11}{B12} + MNDWI^{2}\big)},\quad \alpha = \frac{2\,\overline{B02}}{\overline{B11/B12} + \overline{MNDWI^{2}}}")
    st.caption(t("Fitur distandarisasi (scaler) sebelum masuk ke SVM, karena SVM sensitif terhadap skala fitur."))

    st.markdown(t("**6. Metrik evaluasi**"))
    st.latex(r"Accuracy = \frac{TP+TN}{TP+TN+FP+FN}\qquad Precision = \frac{TP}{TP+FP}")
    st.latex(r"Recall = \frac{TP}{TP+FN}\qquad F1 = 2\cdot\frac{Precision\cdot Recall}{Precision+Recall}")
    st.caption(t("Untuk 3 kelas, Precision/Recall/F1 dihitung per kelas lalu dirata-rata (macro). Confusion matrix menunjukkan jumlah prediksi benar dan salah tiap kelas."))

    c_val, g_val = meta.get("C"), meta.get("gamma_setting") or meta.get("gamma_nilai")
    if c_val is not None or g_val is not None:
        st.info(t("Model ini memakai C = {c} dan gamma = {g}.", c=c_val if c_val is not None else '-', g=g_val if g_val is not None else '-'))

    st.divider()


def render_model_info(meta):
    import pandas as pd

    render_svm_explanation(meta)

    if not meta:
        st.info(t("Informasi pelatihan tidak tersedia untuk model ini."))
        return

    # --- Metode & parameter ---
    st.write(t("**Metode & Parameter**"))
    rows = []

    def add(item, value):
        if value not in (None, "", []):
            rows.append({"Item": t(item), t("Nilai"): str(value)})

    add("Metode", meta.get("metode"))
    add("C", meta.get("C"))

    gamma_set, gamma_val = meta.get("gamma_setting"), meta.get("gamma_nilai")
    if gamma_set is not None:
        teks = str(gamma_set)
        if isinstance(gamma_val, (int, float)):
            teks += t(" (nilai efektif {v})", v=f"{gamma_val:.6g}")
        add("Gamma", teks)
    elif isinstance(gamma_val, (int, float)):
        add("Gamma", f"{gamma_val:.6g}")

    add("Fitur", ", ".join(meta.get("fitur", [])))
    add("Dilatih pada", meta.get("waktu"))
    if meta.get("durasi_training_detik") is not None:
        add("Durasi training", t("{v} detik", v=f"{meta['durasi_training_detik']:.1f}"))
    add("Sumber dataset", meta.get("sumber_dataset"))
    _kec = meta.get("kecamatan")
    if _kec is not None:
        add("Kecamatan", _kec if isinstance(_kec, str) else ", ".join(_kec))
    add("Maks. sampel per kelas", meta.get("sampel_per_kelas_maks"))
    add("Metode sampling", meta.get("metode_sampling"))
    if meta.get("train_ratio") is not None:
        add("Rasio train : test", f"{meta['train_ratio']} : {100 - meta['train_ratio']}")

    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    # --- Data per kelas & support vector ---
    n_train, n_test, n_sv = meta.get("n_train"), meta.get("n_test"), meta.get("n_support")
    if n_train or n_test or n_sv:
        st.write(t("**Data Latih & Support Vector per Kelas**"))
        kelas = meta.get("kelas") or list((n_train or n_test or n_sv).keys())
        tabel = []
        for c in kelas:
            baris = {t("Kelas"): c}
            if n_train:
                baris[t("Data Train")] = n_train.get(c)
            if n_test:
                baris[t("Data Test")] = n_test.get(c)
            if n_sv:
                baris["Support Vector"] = n_sv.get(c)
            tabel.append(baris)
        st.dataframe(pd.DataFrame(tabel), hide_index=True, width="stretch")

    # --- Benchmark performa ---
    m_train, m_test = meta.get("metrik_train"), meta.get("metrik_test")
    if m_train or m_test:
        st.write(t("**Performa Saat Pelatihan (Benchmark)**"))
        nama = {"accuracy": "Accuracy", "precision": "Precision (macro)", "recall": "Recall (macro)", "f1": "F1-score (macro)"}
        tabel = []
        for k, label in nama.items():
            baris = {t("Metrik"): label}
            if m_train:
                baris["Train"] = round(m_train.get(k, float("nan")), 4)
            if m_test:
                baris["Test"] = round(m_test.get(k, float("nan")), 4)
            tabel.append(baris)
        st.dataframe(pd.DataFrame(tabel), hide_index=True, width="stretch")
        st.caption(t("Gunakan sebagai tolok ukur: hasil evaluasi pada data baru yang jauh lebih rendah dari nilai Test di atas menandakan model perlu dilatih ulang."))


# ============================================================
# Riwayat evaluasi
# ============================================================

def append_eval_history(row):
    import pandas as pd

    df = pd.DataFrame([row], columns=EVAL_HISTORY_COLUMNS)
    if EVAL_HISTORY_PATH.exists():
        df.to_csv(EVAL_HISTORY_PATH, mode="a", header=False, index=False)
    else:
        df.to_csv(EVAL_HISTORY_PATH, index=False)


def read_eval_history():
    import pandas as pd

    if not EVAL_HISTORY_PATH.exists():
        return None
    df = pd.read_csv(EVAL_HISTORY_PATH)
    return df.sort_values("Waktu", ascending=False).reset_index(drop=True)