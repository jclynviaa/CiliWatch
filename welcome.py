import streamlit as st
import auth

auth.inject_auth_css()

kiri, kanan = st.columns([1.1, 1], gap="large", vertical_alignment="center")

with kiri:
    auth.sisi_kiri()

with kanan:
    with st.container(key="authcard"):
        st.markdown('<h2 class="auth-card-title">Sign in</h2>', unsafe_allow_html=True)

        info = st.session_state.pop("_info_login", None)
        if info:
            st.success(info)

        with st.form("form_login", border=False):
            ident = st.text_input("Email or Username", placeholder="you@example.com", key="login_ident")
            pw = st.text_input("Password", type="password", placeholder="Your password", key="login_pw")
            st.write("")
            kirim = st.form_submit_button("LOG IN", width="stretch")

        if kirim:
            user, pesan = auth.login(ident, pw)
            if user:
                auth.mulai_sesi(user)
                st.rerun()  # MyApp.py memuat menu lengkap & membuka Home
            else:
                st.error(pesan)

        st.markdown(
            '<div class="auth-switch">Don\'t have an account yet? '
            '<a href="/register" target="_self">Register here!</a></div>',
            unsafe_allow_html=True,
        )