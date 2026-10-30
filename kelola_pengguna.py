import streamlit as st
from style import page_header
import auth
from i18n import t

page_header(t("Kelola Pengguna"))

# Penjaga tambahan: halaman ini juga ditolak di sisi server bila bukan admin
if not auth.is_admin():
    st.error(t("Halaman ini hanya untuk admin."))
    st.stop()

try:
    pengguna = auth.list_pengguna()
except Exception as e:
    st.error(t("Tidak dapat membaca daftar pengguna: {e}", e=e))
    st.stop()

st.write(t("**{n} akun terdaftar**", n=len(pengguna)))
st.dataframe(
    [{"ID": u["user_id"], "Username": u["username"], "Email": u["email"], t("Peran"): u["role"],
      t("Dibuat"): u["waktu_dibuat"].strftime("%d %b %Y %H:%M") if u["waktu_dibuat"] else ""} for u in pengguna],
    width="stretch", hide_index=True,
)

st.caption(t("Peran ditentukan dari username: hanya akun bernama `admin` yang menjadi admin, akun lain berperan user."))

pilihan = {f"{u['username']} ({u['email']})": u for u in pengguna}
nama = st.selectbox(t("Pilih akun"), list(pilihan.keys()), key="kp_pilih")
u = pilihan[nama]

c1, c2 = st.columns(2, gap="large")
with c1:
    st.write(t("**Reset password**"))
    pw = st.text_input(t("Password baru (min. 8 karakter)"), type="password", key="kp_pw")
    if st.button(t("Reset Password"), type="primary", key="kp_reset"):
        ok, msg = auth.reset_password(u["user_id"], pw)
        (st.success if ok else st.error)(msg)

with c2:
    st.write(t("**Hapus akun**"))
    if u["role"] == "admin":
        st.info(t("Akun admin tidak bisa dihapus."))
    else:
        konfirm = st.checkbox(t("Ya, hapus akun {nama}", nama=u["username"]), key="kp_konfirm")
        if st.button(t("Hapus Akun"), disabled=not konfirm, key="kp_hapus"):
            ok, msg = auth.hapus_pengguna(u["user_id"])
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
