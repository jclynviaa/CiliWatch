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

pesan_kp = st.session_state.pop("_kp_pesan", None)
if pesan_kp:
    (st.success if pesan_kp[0] else st.error)(pesan_kp[1])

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

c1, _ = st.columns(2, gap="large")
with c1:
    st.write(t("**Hapus akun**"))
    if u["role"] == "admin":
        st.info(t("Akun admin tidak bisa dihapus."))
    else:
        konfirm = st.checkbox(t("Ya, hapus akun {nama}", nama=u["username"]), key="kp_konfirm")
        if st.button(t("Hapus Akun"), disabled=not konfirm, key="kp_hapus"):
            # pesan disimpan dulu supaya tetap tampil setelah halaman dimuat ulang
            st.session_state["_kp_pesan"] = auth.hapus_pengguna(u["user_id"])
            st.rerun()
