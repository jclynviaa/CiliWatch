from pathlib import Path

import streamlit as st
from style import inject_css, footer

import auth
from i18n import t, pilih_bahasa, terapkan_cookie_bahasa, terjemahkan_uploader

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
    initial_sidebar_state="expanded",
)

inject_css()
auth.terapkan_cookie_tertunda()  # pasang/hapus cookie login bila ada yang tertunda
terapkan_cookie_bahasa()         # simpan pilihan bahasa ke cookie bila baru diganti
terjemahkan_uploader()           # teks bawaan upload file (mis. batas ukuran) ikut bahasa aktif

st.markdown(
    '<style>div[data-testid="stElementContainer"]:has(iframe[height="0"]) { display: none; }</style>',
    unsafe_allow_html=True,
)

ASSETS = Path(__file__).parent / "assets"
st.logo(
    str(ASSETS / "ciliwatch_logo.svg"),
    icon_image=str(ASSETS / "ciliwatch_icon.svg"),
    size="large",
)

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

# ALUR AKSES
#   Login TIDAK wajib. Siapa pun langsung masuk ke Beranda dan bisa memakai Klasifikasi & Prediksi.
#   - Tamu (belum login): menu umum; hasilnya tidak disimpan ke riwayat. Tombol "Masuk" di kanan atas.
#   - User (sudah login): menu umum + riwayat pribadi.
#   - Admin: menu lengkap (persiapan data, latih & evaluasi model, kelola pengguna).
#   Halaman Masuk & Daftar tetap terdaftar di navigasi (supaya bisa dibuka), tapi disembunyikan dari menu.
is_admin = bool(user) and user.get("role") == "admin"


def _admin_only(*halaman):
    # Halaman training & evaluasi hanya untuk admin; user biasa & tamu hanya memakai model yang sudah ada.
    return list(halaman) if is_admin else []


halaman_akun = [] if user else [
    st.Page("welcome.py", title=t("Masuk"), icon="🔑", url_path="login"),
    st.Page("register.py", title=t("Daftar"), icon="📝", url_path="register"),
]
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
    ] + halaman_akun,
}
pages = {k: v for k, v in pages.items() if v}  # buang grup menu yang kosong (mis. untuk user biasa)
pg = st.navigation(pages)

# Halaman Masuk / Daftar: tampil penuh tanpa sidebar & footer.
halaman_auth = pg.url_path in ("login", "register")
if halaman_akun:
    # tautan Masuk & Daftar tidak ditampilkan di menu samping (dibuka lewat tombol di kanan atas)
    st.markdown(
        """
        <style>
        [data-testid="stSidebarNav"] li:has(a[href$="/login"]),
        [data-testid="stSidebarNav"] li:has(a[href$="/register"]) { display: none !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )
if halaman_auth:
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] { display: none !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )
else:
    with st.sidebar:
        pilih_bahasa("pilih_bahasa_sidebar")
    # Footer dirender SEBELUM halaman dijalankan, lalu dipindah ke bawah lewat CSS `order` (style.py).
    with st.container(key="app_footer"):
        footer()

pg.run()
