"""Input file data dengan dua cara: tulis path di disk, atau browse/upload file.

Upload dibatasi server.maxUploadSize Streamlit, jadi file besar (mis. dataset GB) lebih aman lewat path.
File yang diupload disimpan ke folder sementara supaya halaman tetap bisa memprosesnya sebagai path biasa."""
import os
import tempfile

import streamlit as st
from i18n import t

BANDS = ["B02", "B03", "B04", "B08", "B11", "B12"]


def _caption_batas_upload(alternatif):
    st.caption(t(
        "Batas ukuran upload {mb} MB per file. Kalau file lebih besar, pilih {alt}.",
        mb=st.get_option("server.maxUploadSize"), alt=t(alternatif),
    ))


def _simpan_upload(up, key):
    """Simpan file upload ke folder sementara lalu kembalikan path-nya (ditulis ulang hanya bila berubah)."""
    folder = os.path.join(tempfile.gettempdir(), "ciliwatch_upload", key)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, os.path.basename(up.name))
    if not os.path.isfile(path) or os.path.getsize(path) != up.size:
        with open(path, "wb") as f:
            f.write(up.getbuffer())
    return path


def input_file(label, key, types, placeholder="", help=None):
    """Satu file data (parquet/csv). Return path di disk, atau "" bila belum diisi."""
    cara = st.radio(
        t("Cara input data"), ["Path file", "Browse file"], format_func=t,
        horizontal=True, key=f"{key}_cara",
    )
    if cara == "Path file":
        return st.text_input(label, placeholder=placeholder, key=key, help=help).strip().strip('"')
    up = st.file_uploader(label, type=types, key=f"{key}_upload", help=help)
    _caption_batas_upload("Path file")
    return _simpan_upload(up, key) if up is not None else ""


def input_banyak_file(label_folder, label_upload, key, types, placeholder="", help=None):
    """Beberapa file data (mis. satu file per kecamatan): semua file di satu folder, atau browse beberapa file.
    Return list path di disk (kosong bila belum diisi atau folder tidak ditemukan)."""
    cara = st.radio(
        t("Cara input data"), ["Path folder", "Browse file"], format_func=t,
        horizontal=True, key=f"{key}_cara",
    )
    akhiran = tuple(f".{x}" for x in types)
    if cara == "Path folder":
        folder = st.text_input(label_folder, placeholder=placeholder, key=key, help=help).strip().strip('"')
        if not folder:
            return []
        if not os.path.isdir(folder):
            st.error(t("Folder tidak ditemukan."))
            return []
        return [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith(akhiran)]
    ups = st.file_uploader(label_upload, type=types, accept_multiple_files=True, key=f"{key}_upload")
    _caption_batas_upload("Path folder")
    return [_simpan_upload(u, key) for u in ups or []]


def input_band(key):
    """6 band citra satu kecamatan lewat upload. Return {band: file upload, None bila belum diupload}."""
    band = {}
    cols = st.columns(3)
    for i, b in enumerate(BANDS):
        with cols[i % 3]:
            band[b] = st.file_uploader(b, type=["tif", "jp2"], key=f"{key}_{b}")
    return band
