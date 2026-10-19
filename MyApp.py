from pathlib import Path

import streamlit as st
from style import inject_css

import auth

# Pulihkan login dari cookie bila sesi baru (mis. setelah refresh halaman)
if not st.session_state.get("user"):
    _pulih = auth.pulihkan_sesi()
    if _pulih:
        st.session_state["user"] = _pulih

user = st.session_state.get("user")  # None = belum login

st.set_page_config(
    page_title="CiliWatch — Klasifikasi & Prediksi Infiltrasi DAS Ciliwung",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded" if user else "collapsed",
)

inject_css()
auth.terapkan_cookie_tertunda()  # pasang/hapus cookie login bila ada yang tertunda

# Logo + nama CiliWatch di paling atas sidebar (di atas menu "Umum").
# st.logo menaruhnya di atas navigasi; icon_image dipakai saat sidebar dilipat.
ASSETS = Path(__file__).parent / "assets"
if user:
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
# ALUR AKSES
#   1) Belum login  -> halaman Welcome (welcome.py) + halaman Login/Register (login.py),
#                      sidebar disembunyikan.
#   2) Sudah login  -> menu lengkap, dibuka di Home (home.py).
# ============================================================
if not user:
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] { display: none !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    pages = [
        st.Page("welcome.py", title="Login", icon="🌊", default=True),
        st.Page("register.py", title="Register", icon="📝"),
    ]
    pg = st.navigation(pages, position="hidden")
else:
    pages = {
        "Umum": [
            st.Page("home.py", title="Home", icon="🏠", default=True),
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