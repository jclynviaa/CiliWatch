from pathlib import Path

import streamlit as st
from style import inject_css, footer

import auth
from i18n import t, pilih_bahasa, terapkan_cookie_bahasa

# Pulihkan login dari cookie bila sesi baru (mis. setelah refresh halaman)
if not st.session_state.get("user"):
    _pulih = auth.pulihkan_sesi()
    if _pulih:
        st.session_state["user"] = _pulih

user = st.session_state.get("user")  # None = belum login

st.set_page_config(
    page_title="CiliWatch — " + t("Klasifikasi & Prediksi Infiltrasi DAS Ciliwung"),
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded" if user else "collapsed",
)

inject_css()
auth.terapkan_cookie_tertunda()  # pasang/hapus cookie login bila ada yang tertunda
terapkan_cookie_bahasa()         # simpan pilihan bahasa ke cookie bila baru diganti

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
    img[data-testid="stSidebarLogo"] { height: 4.5rem !important; max-width: calc(100% - 14px) !important; }
    [data-testid="stSidebarHeader"] { height: auto !important; min-height: 5.5rem; padding-top: 1rem; }

    /* Warna sidebar kini diatur di style.py (inject_css) */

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
        st.Page("welcome.py", title=t("Masuk"), icon="🌊", default=True),
        st.Page("register.py", title=t("Daftar"), icon="📝"),
    ]
    pg = st.navigation(pages, position="hidden")
else:
    is_admin = user.get("role") == "admin"
    # Halaman training & evaluasi hanya untuk admin; user biasa hanya memakai model yang sudah ada.
    def _admin_only(*halaman):
        return list(halaman) if is_admin else []

    pages = {
        t("Umum"): [
            st.Page("home.py", title=t("Beranda"), icon="🏠", default=True),
        ],
        t("Persiapan Data"): _admin_only(
            st.Page("preprocessing_mcd.py", title=t("Pra-pemrosesan (MCD)"), icon="⚙️"),
        ),
        t("Klasifikasi"): _admin_only(
            st.Page("train_classification_model.py", title=t("Latih Model Klasifikasi"), icon="🧠"),
            st.Page("evaluate_classification_model.py", title=t("Evaluasi Model Klasifikasi"), icon="📊"),
        ) + [
            st.Page("land_cover_classification.py", title=t("Klasifikasi Tutupan Lahan"), icon="🌳"),
        ],
        t("Prediksi"): _admin_only(
            st.Page("train_infiltration_model.py", title=t("Latih Model Infiltrasi"), icon="💧"),
            st.Page("evaluate_infiltration_model.py", title=t("Evaluasi Model Infiltrasi"), icon="📉"),
        ) + [
            st.Page("infiltration_prediction.py", title=t("Prediksi Infiltrasi"), icon="🌊"),
        ],
        "Admin": _admin_only(
            st.Page("kelola_pengguna.py", title=t("Kelola Pengguna"), icon="👥"),
        ),
        t("Informasi"): [
            st.Page("about.py", title=t("Tentang"), icon="ℹ️"),
            st.Page("help.py", title=t("Bantuan"), icon="❓"),
        ],
    }
    pages = {k: v for k, v in pages.items() if v}  # buang grup menu yang kosong (mis. untuk user biasa)
    pg = st.navigation(pages)

    # Pilihan bahasa (tombol ID / EN). Isi sidebar buatan sendiri dirender Streamlit di bawah menu,
    # jadi dipindah ke atas menu (setelah logo) lewat CSS `order` di style.py.
    with st.sidebar:
        pilih_bahasa("pilih_bahasa_sidebar")

# Footer dirender SEBELUM halaman dijalankan (st.stop() di halaman membuang semua elemen sesudahnya),
# lalu dipindah ke paling bawah lewat CSS `order` (lihat .st-key-app_footer di style.py).
with st.container(key="app_footer"):
    footer()

pg.run()