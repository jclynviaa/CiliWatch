"""
db.py — Koneksi & skema basis data sistem (PostgreSQL via SQLAlchemy).

Mengimplementasikan 6 tabel sesuai Subbab 3.1.8 & ERD (Gambar 3.5):
    Wilayah_Administrasi, Citra, Model, Pengujian,
    Klasifikasi_Tutupan_Lahan, Prediksi_Infiltrasi

Struktur PK/FK mengikuti ERD apa adanya. Kolom data tambahan (di luar PK/FK
yang digambar di ERD) ditambahkan berdasarkan deskripsi tiap tabel di teks
Subbab 3.1.8 — misalnya "lokasi folder citra" pada tabel Citra, atau
"hyperparameter dan tanggal pelatihannya" pada tabel Model.

Cara pakai dari halaman lain:
    from db import get_session, Wilayah_Administrasi, ...
    with get_session() as session:
        session.add(...)
        session.commit()

Atau pakai fungsi-fungsi helper di bagian bawah file ini (disarankan),
supaya halaman Streamlit tidak perlu menulis query SQLAlchemy sendiri.
"""

from __future__ import annotations

import os
import datetime as dt
from contextlib import contextmanager

from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Date, DateTime,
    ForeignKey, LargeBinary, JSON, UniqueConstraint, text, func,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

try:
    import streamlit as st
except ImportError:
    st = None


# ============================================================
# KONEKSI
# ============================================================

def _get_database_url() -> str:
    """
    Ambil connection string PostgreSQL. Urutan pencarian:
    1. st.secrets["postgres"]["url"]            (.streamlit/secrets.toml)
    2. st.secrets["DATABASE_URL"]
    3. environment variable DATABASE_URL
    4. fallback ke localhost dengan nilai default (ubah sesuai setup kamu)
    """
    if st is not None:
        try:
            if "postgres" in st.secrets and "url" in st.secrets["postgres"]:
                return st.secrets["postgres"]["url"]
        except Exception:
            pass
        try:
            if "DATABASE_URL" in st.secrets:
                return st.secrets["DATABASE_URL"]
        except Exception:
            pass

    env_url = os.environ.get("DATABASE_URL")
    if env_url:
        return env_url

    # Fallback default — sesuaikan dengan instalasi PostgreSQL lokal kamu
    return "postgresql+psycopg2://postgres:postgres@localhost:5432/das_ciliwung"


_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(_get_database_url(), pool_pre_ping=True)
    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _SessionLocal


@contextmanager
def get_session():
    """Context manager: with get_session() as session: ..."""
    SessionLocal = get_session_factory()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db():
    """Buat semua tabel jika belum ada. Panggil sekali di awal (mis. di MyApp.py)."""
    Base.metadata.create_all(get_engine())


def test_connection() -> tuple[bool, str]:
    """Cek koneksi ke database, untuk ditampilkan di halaman (mis. status di sidebar)."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Koneksi database berhasil."
    except Exception as e:
        return False, f"Koneksi database gagal: {e}"


# ============================================================
# MODEL ORM (6 TABEL)
# ============================================================

Base = declarative_base()


class WilayahAdministrasi(Base):
    __tablename__ = "wilayah_administrasi"

    kecamatan_id = Column(Integer, primary_key=True, autoincrement=True)
    nama_kecamatan = Column(String(100), nullable=False, unique=True)
    kode_segmen = Column(String(50), nullable=True)  # segmen DAS Ciliwung terkait

    citra = relationship("Citra", back_populates="kecamatan")
    pengujian = relationship("Pengujian", back_populates="kecamatan")
    klasifikasi = relationship("KlasifikasiTutupanLahan", back_populates="kecamatan")
    prediksi = relationship("PrediksiInfiltrasi", back_populates="kecamatan")


class Citra(Base):
    __tablename__ = "citra"

    citra_id = Column(Integer, primary_key=True, autoincrement=True)
    kecamatan_id = Column(Integer, ForeignKey("wilayah_administrasi.kecamatan_id"), nullable=False)
    tanggal_citra = Column(Date, nullable=False)
    lokasi_folder = Column(String(500), nullable=True)  # path folder citra (6 band)

    kecamatan = relationship("WilayahAdministrasi", back_populates="citra")
    klasifikasi = relationship("KlasifikasiTutupanLahan", back_populates="citra")

    __table_args__ = (UniqueConstraint("kecamatan_id", "tanggal_citra", name="uq_citra_kec_tgl"),)


class Model(Base):
    __tablename__ = "model"

    model_id = Column(Integer, primary_key=True, autoincrement=True)
    jenis_model = Column(String(20), nullable=False)  # 'SVM' atau 'GRU'
    nama_model = Column(String(100), nullable=False)
    tanggal_dilatih = Column(DateTime, nullable=False, default=dt.datetime.utcnow)

    hyperparameter = Column(JSON, nullable=True)   # mis. {"C":1,"gamma":"scale"} / {"lookback":3,"hidden_size":10}
    metrik_training = Column(JSON, nullable=True)  # mis. {"train":{...},"test":{...}}
    sumber_dataset = Column(String(500), nullable=True)
    file_biner = Column(LargeBinary, nullable=False)  # objek biner model (.joblib bytes)

    pengujian = relationship("Pengujian", back_populates="model")
    prediksi = relationship("PrediksiInfiltrasi", back_populates="model")


class Pengujian(Base):
    __tablename__ = "pengujian"

    pengujian_id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(Integer, ForeignKey("model.model_id"), nullable=False)
    kecamatan_id = Column(Integer, ForeignKey("wilayah_administrasi.kecamatan_id"), nullable=True)
    tanggal_citra = Column(Date, nullable=True)

    jumlah_data = Column(Integer, nullable=True)
    accuracy = Column(Float, nullable=True)
    precision = Column(Float, nullable=True)
    recall = Column(Float, nullable=True)
    f1_score = Column(Float, nullable=True)
    durasi_detik = Column(Float, nullable=True)
    waktu_pengujian = Column(DateTime, nullable=False, default=dt.datetime.utcnow)

    model = relationship("Model", back_populates="pengujian")
    kecamatan = relationship("WilayahAdministrasi", back_populates="pengujian")


class KlasifikasiTutupanLahan(Base):
    __tablename__ = "klasifikasi_tutupan_lahan"

    id = Column(Integer, primary_key=True, autoincrement=True)
    kecamatan_id = Column(Integer, ForeignKey("wilayah_administrasi.kecamatan_id"), nullable=False)
    citra_id = Column(Integer, ForeignKey("citra.citra_id"), nullable=False)

    # Luas per kelas (km2)
    luas_pervious_km2 = Column(Float, nullable=False)
    luas_half_pervious_km2 = Column(Float, nullable=False)
    luas_impervious_km2 = Column(Float, nullable=False)

    # Water content per kelas (km2), dari masking LSWI > 0.2
    water_content_pervious_km2 = Column(Float, nullable=True)
    water_content_half_pervious_km2 = Column(Float, nullable=True)
    water_content_impervious_km2 = Column(Float, nullable=True)

    # Persentase per kelas — dipakai langsung sebagai fitur GRU (Lampiran 12)
    persen_pervious = Column(Float, nullable=False)
    persen_half_pervious = Column(Float, nullable=False)
    persen_impervious = Column(Float, nullable=False)

    # CN komposit & S (Potential Maximum Retention) — Subbab 2.3.14, eq 2.21-2.22
    cn_komposit = Column(Float, nullable=False)
    s_mm = Column(Float, nullable=False)

    waktu_dibuat = Column(DateTime, nullable=False, default=dt.datetime.utcnow)

    kecamatan = relationship("WilayahAdministrasi", back_populates="klasifikasi")
    citra = relationship("Citra", back_populates="klasifikasi")

    __table_args__ = (UniqueConstraint("kecamatan_id", "citra_id", name="uq_klasifikasi_kec_citra"),)


class PrediksiInfiltrasi(Base):
    __tablename__ = "prediksi_infiltrasi"

    id = Column(Integer, primary_key=True, autoincrement=True)
    kecamatan_id = Column(Integer, ForeignKey("wilayah_administrasi.kecamatan_id"), nullable=False)
    model_id = Column(Integer, ForeignKey("model.model_id"), nullable=False)

    periode_prediksi = Column(Date, nullable=False)  # tahun yang diprediksi, disimpan sebagai 1 Januari
    lookback_digunakan = Column(Integer, nullable=False)
    nilai_s_mm = Column(Float, nullable=False)  # hasil prediksi GRU (infiltrasi, mm)

    waktu_prediksi = Column(DateTime, nullable=False, default=dt.datetime.utcnow)

    kecamatan = relationship("WilayahAdministrasi", back_populates="prediksi")
    model = relationship("Model", back_populates="prediksi")


# ============================================================
# FUNGSI HELPER — dipakai langsung dari halaman Streamlit
# ============================================================

def get_or_create_kecamatan(nama_kecamatan: str, kode_segmen: str | None = None) -> int:
    """Cari kecamatan berdasarkan nama (tanpa beda huruf besar/kecil); buat baru jika belum ada. Return kecamatan_id."""
    with get_session() as session:
        obj = (session.query(WilayahAdministrasi)
               .filter(func.lower(WilayahAdministrasi.nama_kecamatan) == nama_kecamatan.strip().lower())
               .first())
        if obj:
            if kode_segmen and not obj.kode_segmen:
                obj.kode_segmen = kode_segmen
            return obj.kecamatan_id
        obj = WilayahAdministrasi(nama_kecamatan=nama_kecamatan, kode_segmen=kode_segmen)
        session.add(obj)
        session.flush()
        return obj.kecamatan_id


def list_kecamatan() -> list[dict]:
    with get_session() as session:
        rows = session.query(WilayahAdministrasi).order_by(WilayahAdministrasi.nama_kecamatan).all()
        return [{"kecamatan_id": r.kecamatan_id, "nama_kecamatan": r.nama_kecamatan,
                 "kode_segmen": r.kode_segmen} for r in rows]


def get_or_create_citra(kecamatan_id: int, tanggal_citra, lokasi_folder: str | None = None) -> int:
    """Cari citra berdasarkan kecamatan+tanggal; buat baru jika belum ada. Return citra_id."""
    with get_session() as session:
        obj = session.query(Citra).filter_by(kecamatan_id=kecamatan_id, tanggal_citra=tanggal_citra).first()
        if obj:
            if lokasi_folder and not obj.lokasi_folder:
                obj.lokasi_folder = lokasi_folder
            return obj.citra_id
        obj = Citra(kecamatan_id=kecamatan_id, tanggal_citra=tanggal_citra, lokasi_folder=lokasi_folder)
        session.add(obj)
        session.flush()
        return obj.citra_id


def _strip_nan(obj):
    """PostgreSQL menolak NaN/Infinity sebagai JSON valid (beda dari Python) — ganti jadi None."""
    import math
    if isinstance(obj, dict):
        return {k: _strip_nan(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_strip_nan(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def save_model_to_db(nama_model: str, jenis_model: str, file_bytes: bytes,
                      hyperparameter: dict | None = None, metrik_training: dict | None = None,
                      sumber_dataset: str | None = None) -> int:
    """Simpan model terlatih (SVM/GRU) sebagai objek biner. Return model_id."""
    with get_session() as session:
        obj = Model(
            jenis_model=jenis_model, nama_model=nama_model, file_biner=file_bytes,
            hyperparameter=_strip_nan(hyperparameter), metrik_training=_strip_nan(metrik_training),
            sumber_dataset=sumber_dataset,
        )
        session.add(obj)
        session.flush()
        return obj.model_id


def load_model_from_db(model_id: int) -> bytes | None:
    with get_session() as session:
        obj = session.query(Model).filter_by(model_id=model_id).first()
        return obj.file_biner if obj else None


def list_models_db(jenis_model: str | None = None) -> list[dict]:
    with get_session() as session:
        q = session.query(Model)
        if jenis_model:
            q = q.filter_by(jenis_model=jenis_model)
        rows = q.order_by(Model.tanggal_dilatih.desc()).all()
        return [{
            "model_id": r.model_id, "jenis_model": r.jenis_model, "nama_model": r.nama_model,
            "tanggal_dilatih": r.tanggal_dilatih, "hyperparameter": r.hyperparameter,
            "metrik_training": r.metrik_training, "sumber_dataset": r.sumber_dataset,
        } for r in rows]


def save_pengujian(model_id: int, accuracy: float, precision: float, recall: float, f1_score: float,
                    jumlah_data: int, durasi_detik: float | None = None,
                    kecamatan_id: int | None = None, tanggal_citra=None) -> int:
    with get_session() as session:
        obj = Pengujian(
            model_id=model_id, kecamatan_id=kecamatan_id, tanggal_citra=tanggal_citra,
            jumlah_data=jumlah_data, accuracy=accuracy, precision=precision,
            recall=recall, f1_score=f1_score, durasi_detik=durasi_detik,
        )
        session.add(obj)
        session.flush()
        return obj.pengujian_id


def save_klasifikasi(kecamatan_id: int, citra_id: int,
                      luas_pervious_km2: float, luas_half_pervious_km2: float, luas_impervious_km2: float,
                      persen_pervious: float, persen_half_pervious: float, persen_impervious: float,
                      cn_komposit: float, s_mm: float,
                      water_content_pervious_km2: float | None = None,
                      water_content_half_pervious_km2: float | None = None,
                      water_content_impervious_km2: float | None = None) -> int:
    """
    Simpan hasil satu kali klasifikasi tutupan lahan (satu kecamatan, satu citra).
    Baris ini otomatis jadi satu titik data deret waktu untuk training/prediksi GRU.
    """
    with get_session() as session:
        existing = session.query(KlasifikasiTutupanLahan).filter_by(
            kecamatan_id=kecamatan_id, citra_id=citra_id
        ).first()
        if existing:
            obj = existing
        else:
            obj = KlasifikasiTutupanLahan(kecamatan_id=kecamatan_id, citra_id=citra_id)
            session.add(obj)

        obj.luas_pervious_km2 = luas_pervious_km2
        obj.luas_half_pervious_km2 = luas_half_pervious_km2
        obj.luas_impervious_km2 = luas_impervious_km2
        obj.persen_pervious = persen_pervious
        obj.persen_half_pervious = persen_half_pervious
        obj.persen_impervious = persen_impervious
        obj.cn_komposit = cn_komposit
        obj.s_mm = s_mm
        obj.water_content_pervious_km2 = water_content_pervious_km2
        obj.water_content_half_pervious_km2 = water_content_half_pervious_km2
        obj.water_content_impervious_km2 = water_content_impervious_km2

        session.flush()
        return obj.id


def get_klasifikasi_history(kecamatan_id: int, limit: int | None = None) -> list[dict]:
    """
    Ambil riwayat klasifikasi tutupan lahan satu kecamatan, terurut berdasarkan
    tanggal citra (lama -> baru). Ini yang jadi input deret waktu untuk GRU
    (persen_pervious, persen_half_pervious, persen_impervious, cn_komposit/S)
    per Lampiran 12.
    """
    with get_session() as session:
        q = (
            session.query(KlasifikasiTutupanLahan, Citra.tanggal_citra)
            .join(Citra, KlasifikasiTutupanLahan.citra_id == Citra.citra_id)
            .filter(KlasifikasiTutupanLahan.kecamatan_id == kecamatan_id)
            .order_by(Citra.tanggal_citra.asc())
        )
        rows = q.all()
        if limit:
            rows = rows[-limit:]
        return [{
            "tanggal_citra": tgl,
            "persen_pervious": k.persen_pervious,
            "persen_half_pervious": k.persen_half_pervious,
            "persen_impervious": k.persen_impervious,
            "cn_komposit": k.cn_komposit,
            "s_mm": k.s_mm,
            "luas_pervious_km2": k.luas_pervious_km2,
            "luas_half_pervious_km2": k.luas_half_pervious_km2,
            "luas_impervious_km2": k.luas_impervious_km2,
            "water_content_pervious_km2": k.water_content_pervious_km2,
            "water_content_half_pervious_km2": k.water_content_half_pervious_km2,
            "water_content_impervious_km2": k.water_content_impervious_km2,
        } for k, tgl in rows]


def save_prediksi(kecamatan_id: int, model_id: int, periode_prediksi,
                   lookback_digunakan: int, nilai_s_mm: float) -> int:
    """
    Simpan hasil prediksi. Upsert berdasarkan (kecamatan_id, model_id, periode_prediksi) —
    klik "Jalankan Prediksi Infiltrasi" berkali-kali dengan kombinasi yang sama akan
    MENIMPA baris lama, bukan menambah baris baru (menghindari duplikat).
    """
    with get_session() as session:
        existing = session.query(PrediksiInfiltrasi).filter_by(
            kecamatan_id=kecamatan_id, model_id=model_id, periode_prediksi=periode_prediksi,
        ).first()
        if existing:
            obj = existing
        else:
            obj = PrediksiInfiltrasi(
                kecamatan_id=kecamatan_id, model_id=model_id, periode_prediksi=periode_prediksi,
            )
            session.add(obj)

        obj.lookback_digunakan = lookback_digunakan
        obj.nilai_s_mm = nilai_s_mm
        obj.waktu_prediksi = dt.datetime.utcnow()

        session.flush()
        return obj.id


def delete_prediksi_duplikat(kecamatan_id: int) -> int:
    """
    Bersihkan baris duplikat (kecamatan_id, model_id, periode_prediksi) yang sudah
    terlanjur tersimpan dari sebelum upsert diterapkan — sisakan baris terbaru
    (waktu_prediksi terbesar) per kombinasi. Return jumlah baris yang dihapus.
    """
    with get_session() as session:
        rows = (
            session.query(PrediksiInfiltrasi)
            .filter_by(kecamatan_id=kecamatan_id)
            .order_by(PrediksiInfiltrasi.waktu_prediksi.desc())
            .all()
        )
        seen = set()
        dihapus = 0
        for r in rows:
            kunci = (r.model_id, r.periode_prediksi)
            if kunci in seen:
                session.delete(r)
                dihapus += 1
            else:
                seen.add(kunci)
        session.flush()
        return dihapus


def get_prediksi_history(kecamatan_id: int) -> list[dict]:
    with get_session() as session:
        rows = (
            session.query(PrediksiInfiltrasi)
            .filter_by(kecamatan_id=kecamatan_id)
            .order_by(PrediksiInfiltrasi.periode_prediksi.asc())
            .all()
        )
        return [{
            "periode_prediksi": r.periode_prediksi, "nilai_s_mm": r.nilai_s_mm,
            "model_id": r.model_id, "lookback_digunakan": r.lookback_digunakan,
        } for r in rows]