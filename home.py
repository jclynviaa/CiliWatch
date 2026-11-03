import base64
from pathlib import Path

import streamlit as st
from style import page_header
from i18n import t

# Logo CiliWatch (SVG) disisipkan ke hero sebagai gambar inline
_logo_path = Path(__file__).parent / "assets" / "ciliwatch_logo.svg"
try:
    _logo_b64 = base64.b64encode(_logo_path.read_bytes()).decode()
    LOGO_HTML = f'<img src="data:image/svg+xml;base64,{_logo_b64}" alt="CiliWatch" style="height:84px; margin-bottom:10px;">'
except Exception:
    LOGO_HTML = "<h2>CiliWatch</h2>"

page_header(
    t("Beranda"),
    t("Halaman utama sistem: akses ke seluruh modul serta gambaran umum sistem."),
)

# ============================================================
# HERO SECTION
# ============================================================
st.markdown(f"""
<div class="hero-box">
    {LOGO_HTML}
    <p><b>{t("Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung")}</b></p>
    <p>
        {t("Berdasarkan tutupan lahan, menggunakan Support Vector Machine (SVM) untuk "
           "klasifikasi tutupan lahan dan Gated Recurrent Unit (GRU) untuk prediksi "
           "infiltrasi, dengan pre-processing Minimum Covariance Determinant (MCD) "
           "untuk menangani outlier pada data ground truth.")}
    </p>
</div>
""", unsafe_allow_html=True)

# ============================================================
# FEATURE CARDS — seluruh kartu adalah link ke halaman terkait
# ============================================================
st.markdown("""
<style>
a.card-link, a.card-link:hover, a.card-link:visited {
    text-decoration: none !important; color: inherit !important; display: block;
}
a.card-link .feature-card {
    cursor: pointer; min-height: 210px;
    display: flex; flex-direction: column; justify-content: center;
}
a.card-link:hover .feature-card {
    box-shadow: 0 6px 18px rgba(0,0,0,0.10);
    transform: translateY(-2px);
    border-color: #b8c4d0;
}
</style>
""", unsafe_allow_html=True)

_admin = (st.session_state.get("user") or {}).get("role") == "admin"
_href_cls = "train_classification_model" if _admin else "land_cover_classification"
_href_prd = "train_infiltration_model" if _admin else "infiltration_prediction"

# Kartu Persiapan Data hanya untuk admin; user biasa cukup Klasifikasi dan Prediksi
if _admin:
    col1, col2, col3 = st.columns(3, gap="medium")
else:
    col2, col3 = st.columns(2, gap="medium")

if _admin:
    with col1:
        st.markdown("""
        <a class="card-link" href="/preprocessing_mcd" target="_self">
            <div class="feature-card">
                <div class="icon">🗂️</div>
                <h3>@@JUDUL@@</h3>
                <p>@@DESC@@</p>
            </div>
        </a>
        """.replace("@@JUDUL@@", t("Persiapan Data")).replace("@@DESC@@", t("Pra-pemrosesan MCD membersihkan outlier dari dataset ground truth "
                                  "(NDVI, MNDWI, EVI, ENDISI) sebelum dipakai untuk training.")),
            unsafe_allow_html=True)

with col2:
    st.markdown("""
    <a class="card-link" href="/@@CLS@@" target="_self">
        <div class="feature-card">
            <div class="icon">🌳</div>
            <h3>@@JUDUL@@</h3>
            <p>@@DESC@@</p>
        </div>
    </a>
    """.replace("@@CLS@@", _href_cls).replace("@@JUDUL@@", t("Klasifikasi")).replace("@@DESC@@", t(
        "Melatih dan mengevaluasi model SVM, lalu mengklasifikasikan tutupan lahan "
        "(pervious, half-pervious, impervious) dari citra Sentinel-2.")),
        unsafe_allow_html=True)

with col3:
    st.markdown("""
    <a class="card-link" href="/@@PRD@@" target="_self">
        <div class="feature-card">
            <div class="icon">💧</div>
            <h3>@@JUDUL@@</h3>
            <p>@@DESC@@</p>
        </div>
    </a>
    """.replace("@@PRD@@", _href_prd).replace("@@JUDUL@@", t("Prediksi")).replace("@@DESC@@", t(
        "Melatih dan mengevaluasi model GRU, lalu memprediksi nilai infiltrasi (S) "
        "DAS Ciliwung per kecamatan untuk tahun berikutnya.")),
        unsafe_allow_html=True)