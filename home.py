import streamlit as st
from style import page_header

page_header(
    "Home",
    "Halaman utama sistem: akses ke seluruh modul serta gambaran umum sistem.",
)

# ============================================================
# HERO SECTION
# ============================================================
st.markdown("""
<div class="hero-box">
    <h2>CiliWatch</h2>
    <p><b>Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung</b></p>
    <p>
        Berdasarkan tutupan lahan, menggunakan Support Vector Machine (SVM) untuk
        klasifikasi tutupan lahan dan Gated Recurrent Unit (GRU) untuk prediksi
        infiltrasi, dengan pre-processing Minimum Covariance Determinant (MCD)
        untuk menangani outlier pada data ground truth.
    </p>
</div>
""", unsafe_allow_html=True)

# ============================================================
# FEATURE CARDS
# ============================================================
col1, col2, col3 = st.columns(3, gap="medium")

with col1:
    st.markdown("""
    <div class="feature-card">
        <div class="icon">🗂️</div>
        <h3>Data Preparation</h3>
        <p>Preprocessing MCD membersihkan outlier dari dataset ground truth
        (NDVI, MNDWI, EVI, ENDISI) sebelum dipakai training.</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-card">
        <div class="icon">🧠</div>
        <h3>Modeling</h3>
        <p>Melatih model SVM (klasifikasi tutupan lahan) & GRU (prediksi infiltrasi)
        dari data yang sudah diproses, lalu mengevaluasi kinerjanya.</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="feature-card">
        <div class="icon">📈</div>
        <h3>Hasil & Analisis</h3>
        <p>Peta klasifikasi tutupan lahan (pervious, half-pervious, impervious) dan
        peta prediksi infiltrasi DAS Ciliwung beserta ringkasan statistiknya.</p>
    </div>
    """, unsafe_allow_html=True)
