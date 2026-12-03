import streamlit as st
import auth
from i18n import t, pilih_bahasa

auth.inject_auth_css()

kiri, kanan = st.columns([1.1, 1], gap="large", vertical_alignment="center")

with kiri:
    auth.sisi_kiri()

with kanan:
    with st.container(key="authcard"):
        st.markdown(f'<h2 class="auth-card-title">{t("Masuk")}</h2>', unsafe_allow_html=True)

        info = st.session_state.pop("_info_login", None)
        if info:
            st.success(info)

        with st.form("form_login", border=False):
            ident = st.text_input(t("Email atau Username"), placeholder="you@example.com", key="login_ident")
            pw = st.text_input("Password", type="password", placeholder=t("Password kamu"), key="login_pw")
            st.write("")
            kirim = st.form_submit_button(t("MASUK"), width="stretch")

        if kirim:
            user, pesan = auth.login(ident, pw)
            if user:
                auth.mulai_sesi(user)
                st.switch_page("home.py")  # MyApp.py memuat menu sesuai peran & membuka Beranda
            else:
                st.error(pesan)

        st.markdown(
            f'<div class="auth-switch">{t("Belum punya akun?")} '
            f'<a href="/register" target="_self">{t("Daftar di sini!")}</a><br>'
            f'<a href="/" target="_self" class="auth-back">{t("← Kembali ke Beranda")}</a></div>',
            unsafe_allow_html=True,
        )

    with st.container(key="authlang"):
        pilih_bahasa("pilih_bahasa_welcome")
