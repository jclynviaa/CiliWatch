"""auth.py — registrasi & login pengguna CiliWatch.

Akun disimpan di tabel `pengguna` pada database yang sama (das_ciliwung).
Password TIDAK disimpan apa adanya: disimpan sebagai hash PBKDF2-SHA256 + salt acak.
Tabel dibuat otomatis saat pertama dipakai.
"""
import base64
import datetime as dt
import hashlib
import hmac
import os
import re
import secrets

import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, LargeBinary, String, func

import db
from i18n import t

ITERASI = 200_000
COOKIE = "ciliwatch_session"
MASA_SESI_HARI = 7


class Pengguna(db.Base):
    __tablename__ = "pengguna"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True)
    email = Column(String(120), nullable=False, unique=True)
    password_hash = Column(String(256), nullable=False)
    salt = Column(String(64), nullable=False)
    waktu_dibuat = Column(DateTime, nullable=False, default=dt.datetime.utcnow)
    role = Column(String(10), nullable=False, default="user", server_default="user")  # 'admin' | 'user'


class SesiLogin(db.Base):
    """Token sesi login (disimpan sebagai hash) supaya login bertahan setelah halaman di-refresh."""
    __tablename__ = "sesi_login"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("pengguna.user_id"), nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True)
    kedaluwarsa = Column(DateTime, nullable=False)


class RiwayatPengguna(db.Base):
    """Riwayat pribadi user biasa. Terpisah dari data bersama, jadi tidak ikut dipakai melatih GRU."""
    __tablename__ = "riwayat_pengguna"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("pengguna.user_id"), nullable=False, index=True)
    jenis = Column(String(20), nullable=False)  # 'klasifikasi' | 'prediksi'
    kecamatan = Column(String(100), nullable=False)
    periode = Column(String(20), nullable=False)  # tanggal citra atau tahun prediksi
    model = Column(String(200), nullable=True)
    hasil = Column(JSON, nullable=False)
    gambar = Column(LargeBinary, nullable=True)  # PNG hasil klasifikasi
    waktu_dibuat = Column(DateTime, nullable=False, default=dt.datetime.utcnow)


_tabel_siap = False


def _pastikan_tabel():
    global _tabel_siap
    if not _tabel_siap:
        Pengguna.__table__.create(db.get_engine(), checkfirst=True)
        SesiLogin.__table__.create(db.get_engine(), checkfirst=True)
        RiwayatPengguna.__table__.create(db.get_engine(), checkfirst=True)
        _migrasi_role()
        _buat_admin_bawaan()
        _tabel_siap = True


ADMIN_USERNAME = "admin"  # hanya akun dengan username ini yang berperan admin


def _migrasi_role():
    """Tambah kolom `role` bila tabel pengguna dibuat sebelum fitur admin ada,
    lalu samakan peran: username 'admin' = admin, selain itu = user."""
    from sqlalchemy import text
    with db.get_engine().begin() as conn:
        conn.execute(text("ALTER TABLE pengguna ADD COLUMN IF NOT EXISTS role VARCHAR(10) NOT NULL DEFAULT 'user'"))
        conn.execute(text("UPDATE pengguna SET role = CASE WHEN lower(username) = :adm THEN 'admin' ELSE 'user' END"),
                     {"adm": ADMIN_USERNAME})


def _buat_admin_bawaan():
    """Pastikan akun admin ada. Password bawaan 'admin123'; ubah lewat env var CILIWATCH_ADMIN_PASSWORD
    (jangan commit password asli ke GitHub). Dibuat sekali saja — kalau sudah ada, tidak diubah."""
    with db.get_session() as s:
        if s.query(Pengguna).filter(func.lower(Pengguna.username) == ADMIN_USERNAME).first():
            return
        pw = os.environ.get("CILIWATCH_ADMIN_PASSWORD", "admin123")
        salt = os.urandom(16)
        s.add(Pengguna(
            username=ADMIN_USERNAME, email="admin@ciliwatch.local",
            salt=base64.b64encode(salt).decode(), password_hash=_hash(pw, salt), role="admin",
        ))


def is_admin() -> bool:
    u = st.session_state.get("user")
    return bool(u) and u.get("role") == "admin"


def _hash(password: str, salt: bytes) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERASI)
    return base64.b64encode(dk).decode()


def register(username: str, email: str, password: str, konfirmasi: str) -> tuple[bool, str]:
    username, email = username.strip(), email.strip().lower()
    if len(username) < 3:
        return False, t("Username minimal 3 karakter.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", username):
        return False, t("Username hanya boleh huruf, angka, titik, strip, dan underscore.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return False, t("Format email tidak valid.")
    if len(password) < 8:
        return False, t("Password minimal 8 karakter.")
    if password != konfirmasi:
        return False, t("Konfirmasi password tidak sama.")

    try:
        _pastikan_tabel()
        with db.get_session() as s:
            ada = s.query(Pengguna).filter(
                (func.lower(Pengguna.username) == username.lower()) | (Pengguna.email == email)
            ).first()
            if ada:
                return False, t("Username atau email sudah terdaftar.")
            salt = os.urandom(16)
            s.add(Pengguna(
                username=username, email=email,
                salt=base64.b64encode(salt).decode(), password_hash=_hash(password, salt),
                role="admin" if username.lower() == ADMIN_USERNAME else "user",
            ))
        terkirim, _ = kirim_email_selamat(username, email)
        if terkirim:
            return True, t("Akun berhasil dibuat. Email konfirmasi sudah dikirim, silakan login.")
        return True, t("Akun berhasil dibuat. Silakan login.")
    except Exception as e:
        return False, t("Gagal menyimpan akun ke database: {e}", e=e)


def _kirim_email(tujuan: str, subjek: str, isi: str) -> tuple[bool, str]:
    """Kirim email lewat SMTP (setting di .streamlit/secrets.toml, bagian [email])."""
    try:
        cfg = st.secrets["email"]
        host = cfg.get("smtp_host", "smtp.gmail.com")
        port = int(cfg.get("smtp_port", 587))
        pengirim, sandi = cfg["sender"], cfg["app_password"]
    except Exception:
        return False, "Pengiriman email belum dikonfigurasi."

    import smtplib
    from email.message import EmailMessage

    pesan = EmailMessage()
    pesan["Subject"] = subjek
    pesan["From"] = f"CiliWatch <{pengirim}>"
    pesan["To"] = tujuan
    pesan.set_content(isi)
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls()
            smtp.login(pengirim, sandi)
            smtp.send_message(pesan)
        return True, ""
    except Exception as e:
        return False, f"Email tidak terkirim: {e}"


def kirim_email_selamat(username: str, email: str) -> tuple[bool, str]:
    """Email konfirmasi registrasi (tanpa password). Gagal kirim TIDAK membatalkan registrasi."""
    return _kirim_email(email, "Selamat datang di CiliWatch - Registrasi Berhasil", (
        f"Halo {username},\n\n"
        "Akun CiliWatch kamu berhasil dibuat.\n\n"
        f"Username : {username}\n"
        f"Email    : {email}\n\n"
        "Silakan login untuk mulai menggunakan CiliWatch: klasifikasi tutupan lahan dan "
        "prediksi infiltrasi air DAS Ciliwung.\n\n"
        "Jaga kerahasiaan password kamu dan jangan bagikan kepada siapa pun. "
        "Jika kamu tidak merasa mendaftar, abaikan email ini.\n\n"
        "Salam,\nTim CiliWatch"
    ))


def login(identifier: str, password: str) -> tuple[dict | None, str]:
    """identifier = username atau email. Return (data_user, pesan)."""
    identifier = identifier.strip()
    if not identifier or not password:
        return None, t("Isi username/email dan password.")
    try:
        _pastikan_tabel()
        with db.get_session() as s:
            u = s.query(Pengguna).filter(
                (func.lower(Pengguna.username) == identifier.lower()) | (Pengguna.email == identifier.lower())
            ).first()
            if u is None:
                return None, t("Username/email atau password salah.")
            cek = _hash(password, base64.b64decode(u.salt))
            if not hmac.compare_digest(cek, u.password_hash):
                return None, t("Username/email atau password salah.")
            return {"user_id": u.user_id, "username": u.username, "email": u.email, "role": u.role or "user"}, "OK"
    except Exception as e:
        return None, t("Tidak dapat terhubung ke database: {e}", e=e)


def logo_html(tinggi=64, ikon=False, crop=False, cls=""):
    """<img> logo CiliWatch (SVG di folder assets) sebagai data-URI, aman dipakai di st.markdown.

    crop=True memotong ruang kosong di sekeliling logo lengkap, supaya logo mengisi penuh
    kotaknya (dipakai di halaman Welcome/Register).
    """
    from pathlib import Path
    nama = "ciliwatch_icon.svg" if ikon else "ciliwatch_logo.svg"
    try:
        data = (Path(__file__).parent / "assets" / nama).read_bytes()
        if crop and not ikon:
            teks = data.decode("utf-8")
            teks = teks.replace('viewBox="0 0 290 64" width="290" height="64"', 'viewBox="2 4 242 56" width="242" height="56"', 1)
            data = teks.encode("utf-8")
        b64 = base64.b64encode(data).decode()
        return f'<img class="{cls}" src="data:image/svg+xml;base64,{b64}" alt="CiliWatch" style="height:{tinggi}px; width:auto; display:block;">'
    except Exception:
        return '<b style="color:#0B3C5D;font-size:1.4rem;">CiliWatch</b>'


def inject_auth_css(tengah: bool = False):
    """Tema halaman Welcome/Login & Register: latar gradasi + kartu kaca + kolom input ber-border.
    Isi halaman Masuk dan Daftar diletakkan tepat di tengah layar secara vertikal.
    (Parameter `tengah` dipertahankan agar pemanggilan lama tetap jalan; keduanya kini sama-sama di tengah.)"""
    posisi = """.block-container {
        min-height: 100vh; display: flex; flex-direction: column; justify-content: center;
        padding-top: 2rem !important; padding-bottom: 2rem !important; max-width: 1100px !important;
    }
    /* blok isi jangan ikut melar setinggi layar, supaya benar-benar bisa ditengahkan */
    .block-container > [data-testid="stVerticalBlock"] { flex-grow: 0 !important; }
    /* elemen pembantu tak terlihat (CSS & skrip) jangan ikut memakan jarak di atas kartu */
    .block-container > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(style),
    .block-container > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(iframe) {
        display: none !important;
    }"""
    st.markdown("""
    <style>
    [data-testid="stHeader"] { display: none !important; }
    .stApp {
        background:
            radial-gradient(circle at 88% 92%, rgba(27,153,139,0.55) 0%, transparent 42%),
            radial-gradient(circle at 8% 8%, rgba(242,177,52,0.14) 0%, transparent 36%),
            linear-gradient(135deg, #0a2f47 0%, #0B3C5D 45%, #14707a 100%);
    }
    @@POSISI@@

    /* ---- teks sisi kiri ---- */
    .auth-brand { display:flex; align-items:center; gap:22px; margin:0 0 4px 0; }
    .auth-mark { background:#ffffff; border-radius:24px; padding:12px; line-height:0; box-shadow:0 10px 28px rgba(0,0,0,0.28); flex-shrink:0; }
    .auth-mark img { height:80px !important; width:auto !important; max-width:none !important; display:block; }
    .auth-name { font-size:4.4rem !important; font-weight:800 !important; line-height:1 !important; letter-spacing:1px; color:#ffffff; }
    .auth-name .c2 { color:#3FD0BD; }
    .auth-welcome { color:#ffffff !important; font-size:2.2rem !important; font-weight:800 !important; letter-spacing:1px; margin:0 0 18px 0; line-height:1.05 !important; }
    .auth-bar { width:70px; height:4px; background:#F2B134; border-radius:4px; margin:20px 0; }
    .auth-desc { color:rgba(255,255,255,0.85); font-size:0.98rem; line-height:1.7; max-width:480px; }

    /* ---- kartu form (kaca) ---- */
    .st-key-authcard {
        background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.28);
        border-radius: 22px; padding: 30px 34px 26px 34px;
        box-shadow: 0 20px 50px rgba(0,0,0,0.30); backdrop-filter: blur(10px);
    }
    .st-key-authcard h2.auth-card-title { color:#fff; text-align:center; font-size:1.7rem; margin:0 0 14px 0; padding:0; }
    .st-key-authcard label p { color:#ffffff !important; font-weight:700; font-size:0.85rem; }

    /* kolom input: ber-border & berlatar jelas */
    .st-key-authcard [data-baseweb="input"],
    .st-key-authcard [data-baseweb="base-input"] {
        background: #ffffff !important;
        border: 1.5px solid rgba(255,255,255,0.75) !important;
        border-radius: 10px !important;
    }
    .st-key-authcard [data-baseweb="input"]:focus-within {
        border-color: #F2B134 !important; box-shadow: 0 0 0 2px rgba(242,177,52,0.35) !important;
    }
    .st-key-authcard input { color:#1f2937 !important; -webkit-text-fill-color:#1f2937 !important; caret-color:#0B3C5D; background:#ffffff !important; }
    .st-key-authcard input::placeholder { color:#9ca3af !important; -webkit-text-fill-color:#9ca3af !important; }
    .st-key-authcard [data-baseweb="input"] svg { fill:#374151 !important; color:#374151 !important; }
    .st-key-authcard [data-baseweb="input"] button { background: transparent !important; }

    /* sembunyikan petunjuk "Press Enter to submit form" & ikon mata bawaan browser (Edge/Chrome) */
    .st-key-authcard [data-testid="InputInstructions"] { display: none !important; }
    .st-key-authcard input::-ms-reveal, .st-key-authcard input::-ms-clear { display: none !important; }
    .st-key-authcard input::-webkit-credentials-auto-fill-button { display: none !important; visibility: hidden; }

    /* kotak pesan (sukses/error): latar putih supaya tulisannya terbaca */
    .st-key-authcard [data-testid="stAlert"],
    .st-key-authcard [data-testid="stAlert"] > div,
    .st-key-authcard [data-baseweb="notification"] {
        background: #ffffff !important; border-radius: 10px !important;
    }

    /* tombol submit */
    .st-key-authcard [data-testid="stFormSubmitButton"] button {
        background: linear-gradient(90deg, #F2B134, #E8833A); color:#3a2a00; border:none;
        border-radius: 999px; font-weight:800; letter-spacing:0.5px; padding:0.55rem 1rem;
    }
    .st-key-authcard [data-testid="stFormSubmitButton"] button:hover { filter: brightness(1.08); color:#3a2a00; }

    .auth-switch { text-align:center; font-size:0.85rem; color:rgba(255,255,255,0.9); margin-top:16px; }
    .auth-switch a { color:#F2B134 !important; font-weight:700; }
    .auth-switch a.auth-back { color:#b8c4cf !important; font-weight:400; display:inline-block; margin-top:8px; }
    .auth-switch a.auth-back:hover { color:#F2B134 !important; }

    .st-key-authcard [data-testid="stCaptionContainer"] p {
        color:rgba(255,255,255,0.85) !important; text-align:center; font-size:0.85rem;
    }

    /* tombol bahasa ID / EN di bawah kartu (gayanya dari style.py) */
    .st-key-authlang { margin-top: 14px; }
    </style>
    """.replace("@@POSISI@@", posisi), unsafe_allow_html=True)


def sisi_kiri():
    """Blok teks sisi kiri (badge logo + Welcome to CiliWatch + deskripsi)."""
    st.markdown(
        f"""
        <div class="auth-welcome">{t("Selamat datang di")}</div>
        <div class="auth-brand">
            <div class="auth-mark">{logo_html(92, ikon=True)}</div>
            <div class="auth-name"><span>Cili</span><span class="c2">Watch</span></div>
        </div>
        <div class="auth-bar"></div>
        <p class="auth-desc">{t(
            "Klasifikasi dan Prediksi Infiltrasi Air DAS Ciliwung berdasarkan tutupan lahan, "
            "menggunakan SVM untuk klasifikasi dan GRU untuk prediksi, dengan pre-processing "
            "Minimum Covariance Determinant (MCD).")}</p>
        """,
        unsafe_allow_html=True,
    )


def current_user():
    return st.session_state.get("user")


# ------------------------------------------------------------
# Sesi persisten (cookie) — login tetap ada setelah refresh
# ------------------------------------------------------------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def mulai_sesi(user: dict):
    """Dipanggil setelah login sukses: simpan user di session_state + buat token cookie."""
    st.session_state["user"] = user
    try:
        _pastikan_tabel()
        token = secrets.token_urlsafe(32)
        with db.get_session() as s:
            s.query(SesiLogin).filter(SesiLogin.kedaluwarsa < dt.datetime.utcnow()).delete()
            s.add(SesiLogin(
                user_id=user["user_id"], token_hash=_hash_token(token),
                kedaluwarsa=dt.datetime.utcnow() + dt.timedelta(days=MASA_SESI_HARI),
            ))
        st.session_state["_cookie_set"] = token  # cookie dipasang di run berikutnya (MyApp.py)
    except Exception:
        pass  # kalau gagal, login tetap jalan untuk sesi ini saja


def pulihkan_sesi():
    """Coba login otomatis dari cookie. Return data user atau None."""
    try:
        token = st.context.cookies.get(COOKIE)
        if not token:
            return None
        _pastikan_tabel()
        with db.get_session() as s:
            sesi = s.query(SesiLogin).filter_by(token_hash=_hash_token(token)).first()
            if sesi is None or sesi.kedaluwarsa < dt.datetime.utcnow():
                return None
            u = s.query(Pengguna).filter_by(user_id=sesi.user_id).first()
            if u is None:
                return None
            return {"user_id": u.user_id, "username": u.username, "email": u.email, "role": u.role or "user"}
    except Exception:
        return None


# ------------------------------------------------------------
# Kelola pengguna (khusus admin)
# ------------------------------------------------------------

def list_pengguna() -> list[dict]:
    _pastikan_tabel()
    with db.get_session() as s:
        rows = s.query(Pengguna).order_by(Pengguna.user_id).all()
        return [{"user_id": u.user_id, "username": u.username, "email": u.email,
                 "role": u.role or "user", "waktu_dibuat": u.waktu_dibuat} for u in rows]


def hapus_pengguna(user_id: int) -> tuple[bool, str]:
    _pastikan_tabel()
    with db.get_session() as s:
        u = s.query(Pengguna).filter_by(user_id=user_id).first()
        if u is None:
            return False, t("Pengguna tidak ditemukan.")
        if (u.role or "user") == "admin":
            return False, t("Akun admin tidak bisa dihapus.")
        nama = u.username
        s.query(SesiLogin).filter_by(user_id=user_id).delete()
        s.query(RiwayatPengguna).filter_by(user_id=user_id).delete()
        s.delete(u)
    return True, t("Akun {nama} dihapus.", nama=nama)


# ------------------------------------------------------------
# Riwayat pribadi user biasa
# ------------------------------------------------------------

def simpan_riwayat(user_id: int, jenis: str, kecamatan: str, periode: str, model: str, hasil: dict, gambar: bytes | None = None):
    _pastikan_tabel()
    with db.get_session() as s:
        s.add(RiwayatPengguna(user_id=user_id, jenis=jenis, kecamatan=kecamatan, periode=str(periode),
                              model=model, hasil=hasil, gambar=gambar))


def riwayat_saya(user_id: int, jenis: str) -> list[dict]:
    """Riwayat milik user_id saja, terbaru dulu. Waktu dikembalikan dalam WIB."""
    _pastikan_tabel()
    with db.get_session() as s:
        rows = (s.query(RiwayatPengguna.id, RiwayatPengguna.kecamatan, RiwayatPengguna.periode, RiwayatPengguna.model,
                        RiwayatPengguna.hasil, RiwayatPengguna.waktu_dibuat)
                .filter_by(user_id=user_id, jenis=jenis)
                .order_by(RiwayatPengguna.waktu_dibuat.desc()).all())
        return [{"id": r.id, "kecamatan": r.kecamatan, "periode": r.periode, "model": r.model, "hasil": r.hasil,
                 "waktu": r.waktu_dibuat + dt.timedelta(hours=7)} for r in rows]


def gambar_riwayat(user_id: int, riwayat_id: int) -> bytes | None:
    _pastikan_tabel()
    with db.get_session() as s:
        r = s.query(RiwayatPengguna.gambar).filter_by(id=riwayat_id, user_id=user_id).first()
        return r.gambar if r else None


def logout():
    """Hapus sesi dari session_state, database, dan (lewat MyApp.py) cookie browser."""
    try:
        token = st.context.cookies.get(COOKIE)
        if token:
            with db.get_session() as s:
                s.query(SesiLogin).filter_by(token_hash=_hash_token(token)).delete()
    except Exception:
        pass
    st.session_state.pop("user", None)
    st.session_state["_cookie_hapus"] = True


def terapkan_cookie_tertunda():
    """Panggil di MyApp.py setiap run: memasang/menghapus cookie lewat JavaScript kecil."""
    token = st.session_state.pop("_cookie_set", None)
    if token:
        detik = MASA_SESI_HARI * 86400
        components.html(
            f'<script>window.parent.document.cookie = "{COOKIE}={token}; path=/; max-age={detik}; SameSite=Lax";</script>',
            height=0,
        )
    elif st.session_state.pop("_cookie_hapus", None):
        components.html(
            f'<script>window.parent.document.cookie = "{COOKIE}=; path=/; max-age=0; SameSite=Lax";</script>',
            height=0,
        )