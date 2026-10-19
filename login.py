import streamlit as st
import auth

st.markdown("""
<style>
[data-testid="stHeader"] { display: none !important; }
.stApp { background: linear-gradient(165deg, #d9eef7 0%, #a9d6ec 45%, #6fb3dc 100%); }
.st-key-authcard {
    background:#ffffff; border-radius:24px; padding: 34px 40px 30px 40px;
    box-shadow: 0 18px 50px rgba(11,60,93,0.22);
}
.st-key-authcard label p { font-weight:700; font-size:0.78rem; letter-spacing:0.5px; color:#0B3C5D; text-transform:uppercase; }
.st-key-authcard hr { margin: 14px 0 18px 0; }
.st-key-authcard button[kind="primaryFormSubmit"], .st-key-authcard button[kind="primary"] {
    background:#2F9BD8; border:none; border-radius:8px; font-weight:700; letter-spacing:0.5px;
}
.auth-switch { text-align:center; font-size:0.82rem; color:#374151; margin-top:14px; }
.auth-switch a { color:#1d6fa5; }
</style>
""", unsafe_allow_html=True)

st.markdown("<div style='height:6vh'></div>", unsafe_allow_html=True)
_, tengah, _ = st.columns([1, 1.15, 1])

with tengah:
    with st.container(key="authcard"):
        st.markdown(
            f'<div style="text-align:center;">{auth.logo_html(62)}</div><hr>',
            unsafe_allow_html=True,
        )

        info = st.session_state.pop("_info_login", None)
        if info:
            st.success(info)

        with st.form("form_login", border=False):
            ident = st.text_input("Email atau Username", key="login_ident")
            pw = st.text_input("Password", type="password", key="login_pw")
            st.write("")
            kirim = st.form_submit_button("LOG IN", type="primary", width="stretch")

        if kirim:
            user, pesan = auth.login(ident, pw)
            if user:
                auth.mulai_sesi(user)
                st.rerun()  # MyApp.py memuat menu lengkap & membuka Home
            else:
                st.error(pesan)

        st.markdown(
            '<div class="auth-switch">Don\'t have an account yet? '
            '<a href="/register" target="_self">Register here!</a><br>'
            '<a href="/" target="_self">← Back to home</a></div>',
            unsafe_allow_html=True,
        )