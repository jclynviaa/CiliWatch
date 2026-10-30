import streamlit as st
from style import page_header
from i18n import t

page_header(
    t("Tentang"),
    t("Informasi mengenai sistem dan penelitian ini."),
)

st.markdown(f"""
<div class="section-box">
    {t('<b>Judul:</b> Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung Berdasarkan Tutupan Lahan '
       'Menggunakan SVM dan GRU dengan Pre-Processing Minimum Covariance Determinant')}<br><br>
    {t('<b>Disusun oleh:</b> Jocelyn Novia — Program Studi Teknik Informatika, '
       'Fakultas Teknologi Informasi, Universitas Tarumanagara')}<br><br>
    {t('Sistem ini dikembangkan untuk mengklasifikasikan tutupan lahan (Pervious, Half-Pervious, '
       'Impervious) dan memprediksi kondisi infiltrasi air pada DAS Ciliwung menggunakan citra '
       'Sentinel-2, dengan model SVM untuk klasifikasi dan GRU untuk prediksi infiltrasi.')}
</div>
""", unsafe_allow_html=True)
