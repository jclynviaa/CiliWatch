import streamlit as st
from style import inject_css

st.set_page_config(
    page_title="CiliWatch — Klasifikasi & Prediksi Infiltrasi DAS Ciliwung",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

with st.sidebar:
    st.markdown('<div class="sidebar-logo">🌊 CiliWatch</div>', unsafe_allow_html=True)

# ============================================================
# DAFTAR HALAMAN — sesuai wireframe Lampiran 13, minus Mask Raster &
# Ground Truth Labeling (dikerjakan di luar sistem, script terpisah).
# CATATAN: masih beda dikit dari wireframe asli — pastikan sudah
# didiskusikan ke dosen pembimbing kalau belum.
# ============================================================
pages = {
    "Umum": [
        st.Page("home.py", title="Home", icon="🏠"),
    ],
    "Data Preparation": [
        st.Page("preprocessing_mcd.py", title="Pre-processing (MCD)", icon="⚙️"),
    ],
    "Classification": [
        st.Page("train_classification_model.py", title="Train Classification Model", icon="🧠"),
        st.Page("evaluate_classification_model.py", title="Evaluate Classification Model", icon="📊"),
        st.Page("land_cover_classification.py", title="Land Cover Classification", icon="🌳"),
    ],
    "Prediction": [
        st.Page("train_infiltration_model.py", title="Train Infiltration Model", icon="💧"),
        st.Page("evaluate_infiltration_model.py", title="Evaluate Infiltration Model", icon="📉"),
        st.Page("infiltration_prediction.py", title="Infiltration Prediction", icon="🌊"),
    ],
    "Informasi": [
        st.Page("about.py", title="About", icon="ℹ️"),
        st.Page("help.py", title="Help", icon="❓"),
    ],
}

pg = st.navigation(pages)
pg.run()
