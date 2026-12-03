import streamlit as st
import auth
from i18n import t, pilih_bahasa

auth.inject_auth_css(tengah=True)

kiri, kanan = st.columns([1.1, 1], gap="large", vertical_alignment="center")

with kiri:
    auth.sisi_kiri()

with kanan:
    with st.container(key="authcard"):
        st.markdown(f'<h2 class="auth-card-title">{t("Buat akun")}</h2>', unsafe_allow_html=True)

        with st.form("form_register", border=False):
            r_user = st.text_input("Username", placeholder=t("Username kamu"), key="reg_user")
            r_email = st.text_input("Email", placeholder="you@example.com", key="reg_email")
            r_pw = st.text_input("Password", type="password", placeholder=t("Minimal 8 karakter"), key="reg_pw")
            r_pw2 = st.text_input(t("Konfirmasi Password"), type="password", placeholder=t("Ulangi password kamu"), key="reg_pw2")
            st.write("")
            daftar = st.form_submit_button(t("DAFTAR"), width="stretch")

        if daftar:
            ok, pesan = auth.register(r_user, r_email, r_pw, r_pw2)
            if ok:
                st.session_state["_info_login"] = t("Akun berhasil dibuat. Silakan login.")
                st.switch_page("welcome.py")
            else:
                st.error(pesan)

        st.markdown(
            f'<div class="auth-switch">{t("Sudah punya akun?")} '
            f'<a href="/login" target="_self">{t("Masuk di sini!")}</a><br>'
            f'<a href="/" target="_self" class="auth-back">{t("← Kembali ke Beranda")}</a></div>',
            unsafe_allow_html=True,
        )

    with st.container(key="authlang"):
        pilih_bahasa("pilih_bahasa_register")
