import streamlit as st
from style import page_header
from i18n import t

page_header(
    t("Tentang"),
    t("Informasi mengenai sistem dan penelitian ini."),
)

copernicus = '<a href="https://www.copernicus.eu/en" target="_blank">Copernicus</a>'

st.markdown(f"""
<div class="section-box">
    {t('<b>Judul:</b> Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung Berdasarkan Tutupan Lahan '
       'Menggunakan SVM dan GRU dengan Pre-Processing Minimum Covariance Determinant')}<br><br>
    {t('<b>Disusun oleh:</b> Jocelyn Novia — Program Studi Teknik Informatika, '
       'Fakultas Teknologi Informasi, Universitas Tarumanagara')}<br><br>
    {t('<b>Dosen Pembimbing:</b>')}<br>
    1. Prof. Dr. Ir. Dyah Erny Herwindiati, M.Si.<br>
    2. Tony, Ph.D.<br><br>
    {t('Sistem ini dikembangkan untuk mengklasifikasikan tutupan lahan (Pervious, Half-Pervious, '
       'Impervious) dan memprediksi kondisi infiltrasi air pada DAS Ciliwung menggunakan citra '
       'Sentinel-2, dengan model SVM untuk klasifikasi dan GRU untuk prediksi infiltrasi.')}<br><br>
    {t('<b>Sumber Data:</b>')}<br>
    1. {t('Citra multispektral Sentinel-2 Level-2A dari program {link}', link=copernicus)}<br>
    2. {t('Shapefile batas administrasi kecamatan di wilayah DAS Ciliwung')}
</div>
""", unsafe_allow_html=True)
