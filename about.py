import streamlit as st
from style import page_header

page_header(
    "About",
    "Informasi mengenai sistem dan penelitian ini.",
)

st.markdown("""
<div class="section-box">
    <b>Judul:</b> Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung Berdasarkan Tutupan Lahan
    Menggunakan SVM dan GRU dengan Pre-Processing Minimum Covariance Determinant<br><br>
    <b>Disusun oleh:</b> Jocelyn Novia — Program Studi Teknik Informatika,
    Fakultas Teknologi Informasi, Universitas Tarumanagara<br><br>
    Sistem ini dikembangkan untuk mengklasifikasikan tutupan lahan (Pervious, Half-Pervious,
    Impervious) dan memprediksi kondisi infiltrasi air pada DAS Ciliwung menggunakan citra
    Sentinel-2, dengan model SVM untuk klasifikasi dan GRU untuk prediksi infiltrasi.
</div>
""", unsafe_allow_html=True)