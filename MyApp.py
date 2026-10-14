from pathlib import Path

import streamlit as st
from style import inject_css

st.set_page_config(
    page_title="CiliWatch — Klasifikasi & Prediksi Infiltrasi DAS Ciliwung",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

# Logo + nama CiliWatch di paling atas sidebar (di atas menu "Umum").
# st.logo menaruhnya di atas navigasi; icon_image dipakai saat sidebar dilipat.
ASSETS = Path(__file__).parent / "assets"
st.logo(
    str(ASSETS / "ciliwatch_logo.svg"),
    icon_image=str(ASSETS / "ciliwatch_icon.svg"),
    size="large",
)

# Perbesar logo di sidebar (ukuran "large" bawaan st.logo sudah maksimal).
# Ubah angka 4.5rem di bawah untuk mengatur: lebih besar = angka naik.
st.markdown(
    """
    <style>
    img[data-testid="stLogo"] { height: 4.5rem !important; max-width: 100% !important; }
    [data-testid="stSidebarHeader"] { height: auto !important; min-height: 5.5rem; padding-top: 1rem; }

    /* Warna sidebar (ubah kode warna di bawah kalau mau diganti) */
    section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] > div,
    [data-testid="stSidebarContent"],
    [data-testid="stSidebarHeader"],
    [data-testid="stSidebarNav"] {
        background-color: #E6EBF1 !important;
    }
    section[data-testid="stSidebar"] { border-right: 1px solid #D3DBE3 !important; }

    /* Sembunyikan ikon rantai (link anchor) yang muncul di samping judul/heading */
    [data-testid="stHeaderActionElements"] { display: none !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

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