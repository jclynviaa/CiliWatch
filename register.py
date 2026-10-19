import streamlit as st
import auth

auth.inject_auth_css()

kiri, kanan = st.columns([1.1, 1], gap="large", vertical_alignment="center")

with kiri:
    auth.sisi_kiri()

with kanan:
    with st.container(key="authcard"):
        st.markdown('<h2 class="auth-card-title">Create account</h2>', unsafe_allow_html=True)

        with st.form("form_register", border=False):
            r_user = st.text_input("Username", placeholder="Your username", key="reg_user")
            r_email = st.text_input("Email", placeholder="you@example.com", key="reg_email")
            r_pw = st.text_input("Password", type="password", placeholder="Minimum 8 characters", key="reg_pw")
            r_pw2 = st.text_input("Confirm Password", type="password", placeholder="Repeat your password", key="reg_pw2")
            st.write("")
            daftar = st.form_submit_button("REGISTER", width="stretch")

        if daftar:
            ok, pesan = auth.register(r_user, r_email, r_pw, r_pw2)
            if ok:
                st.session_state["_info_login"] = "Account created. Please log in."
                st.switch_page("welcome.py")
            else:
                st.error(pesan)

        st.markdown(
            '<div class="auth-switch">Already have an account? '
            '<a href="/" target="_self">Log in here!</a></div>',
            unsafe_allow_html=True,
        )