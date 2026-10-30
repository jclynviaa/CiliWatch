import re
from pathlib import Path

import streamlit as st
from style import page_header, placeholder_content
from model_store import model_picker
from daftar_kecamatan import DAFTAR_KECAMATAN
from i18n import t
from prediksi_svm import prediksi_svm

page_header(
    t("Klasifikasi Tutupan Lahan"),
)

# Folder penyimpanan gambar peta hasil klasifikasi (ikut tersimpan saat "Simpan ke Database")
PETA_DIR = Path(__file__).parent / "peta_klasifikasi"


def peta_path(kecamatan, tanggal):
    aman = re.sub(r"[^A-Za-z0-9._-]+", "_", str(kecamatan).strip()).strip("._") or "kecamatan"
    return PETA_DIR / f"{aman}_{tanggal}.png"


# Keterangan warna peta klasifikasi (dipakai di tab Classification dan History)
KETERANGAN_KELAS = [
    ("Hijau", "Pervious", (0, 100, 0),
     "Permukaan yang meresapkan air, seperti tanah terbuka, rumput, dan vegetasi."),
    ("Kuning", "Half-Pervious", (255, 255, 100),
     "Peresapan air sebagian, seperti permukaan campuran atau area semi-kedap."),
    ("Merah", "Impervious", (195, 20, 0),
     "Permukaan yang tidak meresapkan air, seperti aspal, beton, dan atap bangunan."),
]


def lapisan_path(kecamatan, tanggal, lapisan):
    """Path PNG lapisan peta tersimpan: lapisan = 'input' (citra asli) atau 'klasifikasi' (warna kelas)."""
    p = peta_path(kecamatan, tanggal)
    return p.with_name(f"{p.stem}_{lapisan}.png")


def simpan_lapisan(kecamatan, tanggal, input_u8, color_map):
    from PIL import Image
    PETA_DIR.mkdir(parents=True, exist_ok=True)
    Image.fromarray(input_u8, "RGBA").save(lapisan_path(kecamatan, tanggal, "input"))
    Image.fromarray(color_map, "RGBA").save(lapisan_path(kecamatan, tanggal, "klasifikasi"))


def muat_lapisan(kecamatan, tanggal):
    """(input_u8, color_map) dari PNG tersimpan, atau None bila belum ada."""
    p_in, p_kl = lapisan_path(kecamatan, tanggal, "input"), lapisan_path(kecamatan, tanggal, "klasifikasi")
    if not (p_in.exists() and p_kl.exists()):
        return None
    import numpy as np
    from PIL import Image
    return np.array(Image.open(p_in).convert("RGBA")), np.array(Image.open(p_kl).convert("RGBA"))


def overlay_klasifikasi(input_u8, color_map, opacity):
    """Timpa peta klasifikasi (RGBA) di atas citra input (RGBA) dengan opacity 0–1. Return array RGBA uint8."""
    import numpy as np
    a = color_map[..., 3:].astype("float32") / 255 * opacity
    rgb = input_u8[..., :3] * (1 - a) + color_map[..., :3] * a
    alpha = np.maximum(input_u8[..., 3:], color_map[..., 3:] * opacity)
    return np.dstack([rgb, alpha]).astype("uint8")


PETA_W = 360            # lebar peta (px) — ubah angka ini untuk memperbesar/memperkecil peta
BOX_W = PETA_W + 34     # lebar box = peta + padding & border container


def tampilkan_peta(input_u8, color_map, judul, key):
    """Citra Input & Hasil Klasifikasi berdampingan, masing-masing dalam box;
    slider opacity overlay di luar box hasil, selebar box-nya."""
    st.markdown(
        f'<h4 style="text-align:center;">{judul}</h4>'
        # border box peta dipertebal (box ditandai lewat key "petabox_...")
        # (class key bisa ada di box itu sendiri atau di pembungkusnya — dua-duanya dicakup)
        '<style>[class*="st-key-petabox_"][data-testid="stVerticalBlock"],'
        '[class*="st-key-petabox_"] > [data-testid="stVerticalBlock"]'
        '{ border-width: 2.5px !important; border-color: #9DB4C3 !important; }</style>',
        unsafe_allow_html=True,
    )
    col_in, col_kl = st.columns(2)
    with col_in, st.container(horizontal_alignment="center"):
        with st.container(border=True, width=BOX_W, key=f"petabox_{key}_input"):
            st.write(t("**Citra Input**"))
            st.image(input_u8, width=PETA_W)
    with col_kl, st.container(horizontal_alignment="center"):
        # Slider di bawah box (nilainya dibaca dari session_state) supaya kedua peta sejajar
        st.session_state.setdefault(key, 100)
        with st.container(border=True, width=BOX_W, key=f"petabox_{key}_hasil"):
            st.write(t("**Hasil Klasifikasi**"))
            st.image(overlay_klasifikasi(input_u8, color_map, st.session_state[key] / 100), width=PETA_W)
        st.slider(
            t("Opacity klasifikasi (%)"), 0, 100, step=5, key=key, width=BOX_W,
            help=t("0% = hanya citra asli, 100% = hanya warna klasifikasi. "
                   "Di antaranya, peta klasifikasi ditimpa di atas citra asli."),
        )


def reset_opacity(key):
    st.session_state[key] = 100


def penjelasan_warna():
    """Penjelasan warna pada peta hasil klasifikasi."""
    st.markdown(t("#### 💡 Penjelasan Warna Peta"))
    for warna, kelas, (r, g, b), isi in KETERANGAN_KELAS:
        st.markdown(
            f'<div class="legend-row"><div class="legend-swatch" style="background: rgb({r},{g},{b});"></div>'
            f"<div><b>{t(warna)} ({kelas})</b> — RGB ({r}, {g}, {b}): {t(isi)}</div></div>",
            unsafe_allow_html=True,
        )
    st.caption(t("Area transparan (kosong) pada peta adalah piksel di luar batas kecamatan (NoData), tidak ikut dihitung."))


def penjelasan_hasil():
    """Penjelasan isi output klasifikasi (dipakai di tab History)."""
    st.markdown(t("#### 💡 Penjelasan Hasil (Output Explanation)"))
    st.markdown(t(
        "**1. Peta Klasifikasi Tutupan Lahan**  \n"
        "Dihasilkan oleh model SVM terlatih, dengan 3 kelas tutupan lahan yang ditampilkan dalam warna berbeda:"
    ))
    for warna, kelas, _rgb, isi in KETERANGAN_KELAS:
        st.markdown(f"- **{t(warna)} ({kelas})**: {t(isi)}")
    st.markdown(t(
        "**2. Luas dan Water Content per Kelas**  \n"
        "Luas tiap kelas dihitung dari jumlah piksel valid (1 piksel = 100 m²). **Water Content** adalah luas "
        "piksel dengan nilai LSWI (Land Surface Water Index) di atas 0,2 pada masing-masing kelas, yang "
        "menandakan adanya kandungan air di permukaan."
    ))
    st.markdown(t(
        "**3. Persentase, CN Komposit, dan S**  \n"
        "Persentase tiap kelas dipakai untuk menghitung **CN komposit** (Pervious = 74, Half-Pervious = 85, "
        "Impervious = 98), lalu **S** (Potential Maximum Retention, mm). Semakin kecil nilai S, semakin kedap "
        "lahan tersebut, sehingga potensi infiltrasinya semakin rendah. Nilai S per periode inilah yang menjadi "
        "data deret waktu untuk prediksi GRU."
    ))


_is_admin = (st.session_state.get("user") or {}).get("role") == "admin"
if _is_admin:
    tab_klas, tab_hist, tab_import = st.tabs([t("Klasifikasi"), t("Riwayat"), t("Import Massal (Admin)")])
else:  # user biasa: tab History & Import Massal hanya untuk admin
    tab_klas, tab_hist, tab_import = st.container(), None, None

# ============================================================
# TAB HISTORY — riwayat hasil klasifikasi tersimpan di database (admin saja)
# ============================================================
if tab_hist is not None:
    with tab_hist:
        import pandas as pd

        penjelasan_hasil()
        st.divider()
        import db as _db

        try:
            _daftar_kec = _db.list_kecamatan()
        except Exception as e:
            _daftar_kec = []
            st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

        if not _daftar_kec:
            st.info(t("Belum ada hasil klasifikasi tersimpan di database."))
        else:
            _kec_h = st.selectbox(
                t("Kecamatan / Segmen DAS"), [k["nama_kecamatan"] for k in _daftar_kec], key="lcc_hist_kec",
                on_change=reset_opacity, args=("lcc_hist_opacity",),
            )
            _kid = next(k["kecamatan_id"] for k in _daftar_kec if k["nama_kecamatan"] == _kec_h)
            _riwayat = _db.get_klasifikasi_history(_kid)
            if not _riwayat:
                st.info(t("Belum ada klasifikasi tersimpan untuk {kec}.", kec=_kec_h))
            else:
                _tgl_h = st.selectbox(
                    t("Lihat peta periode"), [str(x["tanggal_citra"]) for x in reversed(_riwayat)],
                    key="lcc_hist_tgl", on_change=reset_opacity, args=("lcc_hist_opacity",),
                )
                _lapisan = muat_lapisan(_kec_h, _tgl_h)
                if _lapisan:
                    tampilkan_peta(*_lapisan, t("Klasifikasi Tutupan Lahan") + f" — {_kec_h} ({_tgl_h})", "lcc_hist_opacity")
                elif peta_path(_kec_h, _tgl_h).exists():
                    st.image(peta_path(_kec_h, _tgl_h).read_bytes(), width="stretch")
                    st.caption(t("Peta periode ini disimpan sebelum fitur overlay ada, jadi opacity tidak bisa diatur. "
                                 "Jalankan ulang klasifikasinya lalu simpan lagi agar overlay tersedia."))
                else:
                    st.info(t("Peta untuk periode ini belum tersimpan."))

                st.write(t("**Riwayat Klasifikasi per Periode**"))
                st.dataframe(
                    pd.DataFrame([{
                        "Periode": x["tanggal_citra"],
                        "Pervious (%)": round(x["persen_pervious"], 2),
                        "Half-Pervious (%)": round(x["persen_half_pervious"], 2),
                        "Impervious (%)": round(x["persen_impervious"], 2),
                        "Luas Pervious (km2)": round(x["luas_pervious_km2"], 4),
                        "Luas Half-Pervious (km2)": round(x["luas_half_pervious_km2"], 4),
                        "Luas Impervious (km2)": round(x["luas_impervious_km2"], 4),
                        "CN Komposit": round(x["cn_komposit"], 2),
                        "S (mm)": round(x["s_mm"], 2),
                    } for x in reversed(_riwayat)]).rename(columns=t),
                    hide_index=True, width="stretch",
                )

# ============================================================
# TAB IMPORT MASSAL (khusus admin) — klasifikasi banyak tanggal sekaligus dari folder, simpan ke database
# ============================================================
BANDS_IMPORT = ["B02", "B03", "B04", "B08", "B11", "B12"]
CLASSES_IMPORT = ["Pervious", "Half-Pervious", "Impervious"]


def _kunci_nama(teks):
    return "".join(ch for ch in str(teks).upper().replace(" ", "_") if ch.isalnum() or ch in "_-")


def _band_dari_nama(nama_file):
    stem = nama_file.rsplit(".", 1)[0].upper()
    for b in BANDS_IMPORT:
        if re.search(rf"{b}(?![0-9])", stem):
            return b
    return None


def _tanggal_dari_teks(teks):
    import datetime as _d
    m = re.search(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})", str(teks))
    if not m:
        return None
    try:
        return _d.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _temukan_scene(folder_kec):
    """Kelompokkan file band di folder kecamatan -> {tanggal: {band: path}}."""
    import os
    hasil = {}
    for akar, _dirs, files in os.walk(folder_kec):
        grup = {}
        for f in files:
            if not f.lower().endswith((".tif", ".tiff", ".jp2")):
                continue
            b = _band_dari_nama(f)
            if b is None:
                continue
            tgl = _tanggal_dari_teks(os.path.basename(akar)) or _tanggal_dari_teks(f)
            if tgl is None:
                continue
            grup.setdefault(tgl, {})[b] = os.path.join(akar, f)
        for tgl, bands in grup.items():
            hasil.setdefault(tgl, {}).update(bands)
    return hasil


def _klasifikasi_scene(paths, bundle):
    """Hitung luas/persen/CN/S satu scene (rumus sama dengan tab Classification). paths = {band: path}."""
    import numpy as np
    import rasterio
    arr, nodata_val = {}, None
    for b in BANDS_IMPORT:
        with rasterio.open(paths[b]) as src:
            arr[b] = src.read(1).astype("float32")
            if src.nodata is not None:
                nodata_val = src.nodata
    eps = 1e-10
    dn = [arr[b] for b in BANDS_IMPORT]
    if nodata_val is not None:
        nodata_mask = np.zeros(dn[0].shape, bool)
        for a in dn:
            nodata_mask |= (a == nodata_val)
    else:
        nodata_mask = np.ones(dn[0].shape, bool)
        for a in dn:
            nodata_mask &= (a == 0)
    dn_valid = np.ones(dn[0].shape, bool)
    for a in dn:
        dn_valid &= (a > 0) & (a <= 10000)
    valid = dn_valid & ~nodata_mask
    if not valid.any():
        raise ValueError("tidak ada piksel valid")
    B02, B03, B04, B08, B11, B12 = (a / 10000.0 for a in dn)
    ndvi = (B08 - B04) / (B08 + B04 + eps)
    mndwi = (B03 - B11) / (B03 + B11 + eps)
    evi = np.clip(2.5 * (B08 - B04) / (B08 + 6 * B04 - 7.5 * B02 + 1 + 1e-3), -1, 2.5)
    swir = B11 / (B12 + eps)
    m2 = mndwi ** 2
    alpha = (2 * float(B02[valid].mean())) / (float(swir[valid].mean()) + float(m2[valid].mean()) + eps)
    endisi = (B02 - alpha * (swir + m2)) / (B02 + alpha * (swir + m2) + eps)
    lswi = (B08 - B11) / (B08 + B11 + eps)

    feats = np.stack([ndvi, mndwi, evi, endisi], axis=-1).reshape(-1, 4)
    vflat = valid.reshape(-1)
    clf, scaler = bundle["model"], bundle["scaler"]
    pred = np.full(vflat.shape[0], "", dtype=object)
    pred[vflat] = prediksi_svm(clf, scaler.transform(feats[vflat]))
    water = ((lswi > 0.2) & valid).reshape(-1)

    km2 = 100 / 1_000_000
    total = int(vflat.sum())
    out = {}
    for c in CLASSES_IMPORT:
        mk = pred == c
        n = int(mk.sum())
        out[c] = {"n": n, "luas": n * km2, "water": int((mk & water).sum()) * km2,
                  "persen": (n / total * 100) if total else 0.0}
    import gru_common as _gru
    cn, s_mm = _gru.compute_cn_s(out["Pervious"]["persen"], out["Half-Pervious"]["persen"], out["Impervious"]["persen"])
    return out, cn, s_mm


if tab_import is not None:
    with tab_import:
        import os
        import pandas as pd
        import db as _dbi

        st.caption(t(
            "Klasifikasi banyak tanggal sekaligus dari folder, lalu simpan ke database sebagai riwayat untuk GRU. "
            "Struktur folder: folder induk → folder kabupaten/kota (mis. `Kabupaten_Bogor`) → folder kecamatan "
            "(mis. `BABAKAN_MADANG` atau `Babakan Madang`) → folder tanggal (mis. `2023-01-05`) berisi 6 band "
            "(B02, B03, B04, B08, B11, B12). Peta per tanggal tidak disimpan."
        ))
        folder_induk = st.text_input(
            t("Path folder induk"), placeholder=r"C:\SKRIPSI\DATASET\CITRA", key="imp_folder",
        )
        handle_imp = model_picker("lcc_import")
        pilih_kec = st.multiselect(t("Kecamatan yang diimport"), DAFTAR_KECAMATAN, key="imp_kec")
        lewati = st.checkbox(
            t("Lewati tanggal yang sudah ada di database"), value=True, key="imp_lewati",
            help=t("Hasil klasifikasi dari band dan model yang sama akan identik, jadi melewati lebih hemat waktu. "
                   "Matikan kalau mau menimpa (mis. setelah mengganti model SVM)."),
        )

        # folder induk -> folder kabupaten/kota -> folder kecamatan; dicocokkan per nama kecamatan
        peta_folder = {}
        if folder_induk and os.path.isdir(folder_induk):
            for kota in sorted(os.listdir(folder_induk)):
                p_kota = os.path.join(folder_induk, kota)
                if not os.path.isdir(p_kota):
                    continue
                for nm in sorted(os.listdir(p_kota)):
                    if os.path.isdir(os.path.join(p_kota, nm)):
                        peta_folder.setdefault(_kunci_nama(nm), os.path.join(p_kota, nm))
        elif folder_induk:
            st.error(t("Folder tidak ditemukan."))

        scenes_per_kec = {}
        for k in pilih_kec:
            fk = peta_folder.get(_kunci_nama(k))
            if fk:
                scenes_per_kec[k] = (fk, _temukan_scene(fk))
        if folder_induk and pilih_kec:
            ringkas = [{t("Kecamatan"): k,
                        "Folder": os.path.relpath(scenes_per_kec[k][0], folder_induk) if k in scenes_per_kec else t("TIDAK ADA"),
                        t("Tanggal ditemukan"): len(scenes_per_kec[k][1]) if k in scenes_per_kec else 0,
                        t("Lengkap (6 band)"): sum(1 for b in scenes_per_kec[k][1].values() if len(b) == 6) if k in scenes_per_kec else 0}
                       for k in pilih_kec]
            st.dataframe(pd.DataFrame(ringkas), hide_index=True, width="stretch")

        if st.button(t("Jalankan Import Massal"), type="primary", key="imp_run"):
            if not scenes_per_kec:
                st.error(t("Isi path folder induk dan pilih kecamatan yang folder-nya ada."))
            elif handle_imp is None:
                st.error(t("Pilih model SVM terlebih dahulu."))
            else:
                try:
                    bundle = handle_imp.load()
                    antrean = []
                    for k, (fk, sc) in scenes_per_kec.items():
                        for tgl, bands in sorted(sc.items()):
                            antrean.append((k, tgl, bands, fk))
                    progress = st.progress(0.0, text=t("Memulai..."))
                    laporan = []
                    for i, (k, tgl, bands, fk) in enumerate(antrean):
                        progress.progress(i / max(len(antrean), 1), text=f"{k} — {tgl}  ({i+1}/{len(antrean)})")
                        if len(bands) < 6:
                            laporan.append({"Kecamatan": k, "Tanggal": str(tgl), "Status": "dilewati: band tidak lengkap",
                                            "S (mm)": None})
                            continue
                        try:
                            kec_id = _dbi.get_or_create_kecamatan(k)
                            if lewati:
                                ada = {str(x["tanggal_citra"]) for x in _dbi.get_klasifikasi_history(kec_id)}
                                if str(tgl) in ada:
                                    laporan.append({"Kecamatan": k, "Tanggal": str(tgl), "Status": "dilewati: sudah ada",
                                                    "S (mm)": None})
                                    continue
                            hasil, cn, s_mm = _klasifikasi_scene(bands, bundle)
                            folder_scene = os.path.dirname(next(iter(bands.values())))
                            citra_id = _dbi.get_or_create_citra(kec_id, tgl, lokasi_folder=folder_scene)
                            _dbi.save_klasifikasi(
                                kecamatan_id=kec_id, citra_id=citra_id,
                                luas_pervious_km2=hasil["Pervious"]["luas"],
                                luas_half_pervious_km2=hasil["Half-Pervious"]["luas"],
                                luas_impervious_km2=hasil["Impervious"]["luas"],
                                persen_pervious=hasil["Pervious"]["persen"],
                                persen_half_pervious=hasil["Half-Pervious"]["persen"],
                                persen_impervious=hasil["Impervious"]["persen"],
                                cn_komposit=cn, s_mm=s_mm,
                                water_content_pervious_km2=hasil["Pervious"]["water"],
                                water_content_half_pervious_km2=hasil["Half-Pervious"]["water"],
                                water_content_impervious_km2=hasil["Impervious"]["water"],
                            )
                            laporan.append({"Kecamatan": k, "Tanggal": str(tgl), "Status": "tersimpan",
                                            "S (mm)": round(s_mm, 2)})
                        except Exception as e:
                            laporan.append({"Kecamatan": k, "Tanggal": str(tgl), "Status": f"GAGAL: {e}", "S (mm)": None})
                    progress.empty()
                    st.session_state["imp_laporan"] = laporan
                except ImportError as e:
                    st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install rasterio joblib pandas numpy"))
                except Exception as e:
                    st.error(t("Terjadi kesalahan: {e}", e=e))

        if st.session_state.get("imp_laporan"):
            lap = pd.DataFrame(st.session_state["imp_laporan"])
            n_ok = int((lap["Status"] == "tersimpan").sum())
            n_skip = int(lap["Status"].str.startswith("dilewati").sum())
            n_gagal = int(lap["Status"].str.startswith("GAGAL").sum())
            st.success(t("Selesai: {ok} tersimpan, {skip} dilewati, {gagal} gagal.", ok=n_ok, skip=n_skip, gagal=n_gagal))
            # Status disimpan dalam bahasa Indonesia (dipakai untuk menghitung di atas); terjemahkan saat tampil saja
            lap_tampil = lap.copy()
            lap_tampil["Status"] = lap_tampil["Status"].map(
                lambda s: t("GAGAL: {e}", e=s[len("GAGAL: "):]) if s.startswith("GAGAL: ") else t(s))
            st.dataframe(lap_tampil.rename(columns=t), hide_index=True, width="stretch")

with tab_klas:
    sumber = st.radio(
        t("Sumber data"),
        ["Upload citra baru", "Gunakan data tersimpan (database)"], format_func=t,
        horizontal=True, key="lcc_sumber",
    )

    if sumber == "Gunakan data tersimpan (database)":
        # Tidak perlu upload ulang band — tampilkan hasil klasifikasi yang sudah pernah disimpan.
        import pandas as pd
        import db

        try:
            daftar_kec = db.list_kecamatan()
        except Exception as e:
            daftar_kec = []
            st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

        if not daftar_kec:
            st.info(t("Belum ada hasil klasifikasi tersimpan. Pilih 'Upload citra baru', jalankan klasifikasi, lalu simpan ke database."))
            st.stop()

        kec_nama = st.selectbox(
            t("Kecamatan / Segmen DAS"), [k["nama_kecamatan"] for k in daftar_kec], key="lcc_db_kec",
            on_change=reset_opacity, args=("lcc_db_opacity",),
        )
        kec_id = next(k["kecamatan_id"] for k in daftar_kec if k["nama_kecamatan"] == kec_nama)
        riwayat = db.get_klasifikasi_history(kec_id)

        if not riwayat:
            st.info(t("Belum ada klasifikasi tersimpan untuk {kec}.", kec=kec_nama))
            st.stop()

        pilihan = {str(h["tanggal_citra"]): h for h in reversed(riwayat)}  # terbaru di atas
        tgl_pilih = st.selectbox(
            t("Periode (tanggal citra)"), list(pilihan.keys()), key="lcc_db_tgl",
            on_change=reset_opacity, args=("lcc_db_opacity",),
        )
        h = pilihan[tgl_pilih]

        st.success(t("Menampilkan hasil klasifikasi tersimpan — {kec}, periode {tgl}.", kec=kec_nama, tgl=tgl_pilih))
        cA, cB, cC, cD = st.columns(4)
        cA.metric("Pervious", f"{h['persen_pervious']:.2f}%")
        cB.metric("Half-Pervious", f"{h['persen_half_pervious']:.2f}%")
        cC.metric("Impervious", f"{h['persen_impervious']:.2f}%")
        cD.metric("S (mm)", f"{h['s_mm']:.2f}")
        st.caption(t("CN komposit: {cn}", cn=f"{h['cn_komposit']:.2f}"))

        _png = peta_path(kec_nama, tgl_pilih)
        _lapisan = muat_lapisan(kec_nama, tgl_pilih)
        if _lapisan:
            tampilkan_peta(*_lapisan, t("Klasifikasi Tutupan Lahan") + f" — {kec_nama} ({tgl_pilih})", "lcc_db_opacity")
        elif _png.exists():
            st.write(t("**Peta Hasil Klasifikasi**"))
            st.image(_png.read_bytes(), width="stretch")
            st.caption(t("Peta periode ini disimpan sebelum fitur overlay ada, jadi opacity tidak bisa diatur. "
                         "Jalankan ulang klasifikasinya lalu simpan lagi agar overlay tersedia."))
        else:
            st.info(t(
                "Peta untuk periode ini belum tersimpan. Peta hanya tersimpan untuk klasifikasi yang disimpan "
                "setelah fitur ini ada — jalankan ulang klasifikasi citra periode ini (mode 'Upload citra baru') "
                "lalu klik 'Simpan ke Database' agar petanya ikut tersimpan."
            ))

        def _r(v):
            return round(v, 4) if isinstance(v, (int, float)) else None

        st.write(t("**Luas & Water Content per Kelas**"))
        st.dataframe(
            pd.DataFrame([
                {"Kelas": "Pervious", "Luas (km2)": _r(h["luas_pervious_km2"]), "Water Content (km2)": _r(h["water_content_pervious_km2"])},
                {"Kelas": "Half-Pervious", "Luas (km2)": _r(h["luas_half_pervious_km2"]), "Water Content (km2)": _r(h["water_content_half_pervious_km2"])},
                {"Kelas": "Impervious", "Luas (km2)": _r(h["luas_impervious_km2"]), "Water Content (km2)": _r(h["water_content_impervious_km2"])},
            ]).rename(columns=t),
            hide_index=True, width="stretch",
        )

        st.stop()  # bagian upload citra di bawah tidak ditampilkan pada mode ini

    BANDS = ["B02", "B03", "B04", "B08", "B11", "B12"]
    CLASSES = ["Pervious", "Half-Pervious", "Impervious"]
    COLORS = {"Pervious": (0, 100, 0), "Half-Pervious": (255, 255, 100), "Impervious": (195, 20, 0)}

    import datetime as _dt

    c_kec, c_tgl = st.columns([2, 1])
    with c_kec:
        kecamatan = st.selectbox(
            t("Nama Kecamatan / Segmen DAS"), DAFTAR_KECAMATAN, index=None,
            placeholder=t("Pilih kecamatan"), key="lcc_kecamatan",
        )
    with c_tgl:
        tanggal_citra = st.date_input(t("Tanggal Citra"), value=_dt.date.today(), key="lcc_tanggal_citra")
    lokasi_folder = st.text_input(
        t("Lokasi folder citra (opsional, untuk dicatat di database)"),
        placeholder=r"C:\SKRIPSI\DATA\citra\Johar Baru\2024-01-15", key="lcc_lokasi_folder",
    )
    handle = model_picker("lcc")

    st.write(t("**Upload 6 Band Citra (sudah di-mask ke area kecamatan)**"))
    band_files = {}
    cols = st.columns(3)
    for i, b in enumerate(BANDS):
        with cols[i % 3]:
            band_files[b] = st.file_uploader(b, type=["tif", "jp2"], key=f"lcc_{b}")

    st.write("")
    st.write("")
    jalankan = st.button(t("Jalankan Klasifikasi"), type="primary")
    st.write("")

    if jalankan:
        missing = [b for b, f in band_files.items() if f is None]
        if not kecamatan:
            st.error(t("Pilih kecamatan terlebih dahulu."))
        elif handle is None or missing:
            st.error(t("Lengkapi model dan band yang belum diupload: {kurang}.", kurang=', '.join(missing) if missing else 'model'))
        else:
            try:
                import io
                import datetime
                import numpy as np
                import rasterio
                import joblib
                import pandas as pd
                import matplotlib.pyplot as plt

                with st.spinner(t("Membaca band & menghitung indeks spektral...")):
                    arrays = {}
                    nodata_val = None
                    for b, f in band_files.items():
                        with rasterio.open(f) as src:
                            arrays[b] = src.read(1).astype("float32")
                            if src.nodata is not None:
                                nodata_val = src.nodata

                    eps = 1e-10
                    B02_dn, B03_dn, B04_dn, B08_dn, B11_dn, B12_dn = (arrays[b] for b in BANDS)

                    # Piksel di luar area kecamatan (NoData) — dikeluarkan total
                    if nodata_val is not None:
                        nodata_mask = (B02_dn == nodata_val)
                        for arr in (B03_dn, B04_dn, B08_dn, B11_dn, B12_dn):
                            nodata_mask |= (arr == nodata_val)
                    else:
                        nodata_mask = (
                            (B02_dn == 0) & (B03_dn == 0) & (B04_dn == 0)
                            & (B08_dn == 0) & (B11_dn == 0) & (B12_dn == 0)
                        )

                    # Filter DN valid: 0 < DN <= 10000 di SEMUA band (sesuai script ground truth)
                    dn_valid = (
                        (B02_dn > 0) & (B02_dn <= 10000)
                        & (B03_dn > 0) & (B03_dn <= 10000)
                        & (B04_dn > 0) & (B04_dn <= 10000)
                        & (B08_dn > 0) & (B08_dn <= 10000)
                        & (B11_dn > 0) & (B11_dn <= 10000)
                        & (B12_dn > 0) & (B12_dn <= 10000)
                    )
                    valid_mask = dn_valid & ~nodata_mask

                    # Konversi DN -> reflektansi (DN / 10000), sesuai script ground truth
                    B02 = B02_dn / 10000.0
                    B03 = B03_dn / 10000.0
                    B04 = B04_dn / 10000.0
                    B08 = B08_dn / 10000.0
                    B11 = B11_dn / 10000.0
                    B12 = B12_dn / 10000.0

                    ndvi = (B08 - B04) / (B08 + B04 + eps)
                    mndwi = (B03 - B11) / (B03 + B11 + eps)

                    evi_denom = B08 + 6 * B04 - 7.5 * B02 + 1
                    evi = 2.5 * (B08 - B04) / (evi_denom + 1e-3)
                    evi = np.clip(evi, -1, 2.5)

                    # Parameter alpha (Lampiran 7): dihitung dari rata-rata piksel VALID di citra ini.
                    # alpha = 2*mean(Blue) / (mean(SWIR1/SWIR2) + mean(MNDWI^2))
                    swir_ratio = B11 / (B12 + eps)
                    mndwi2 = mndwi ** 2
                    mean_blue = float(B02[valid_mask].mean())
                    mean_swir_ratio = float(swir_ratio[valid_mask].mean())
                    mean_mndwi2 = float(mndwi2[valid_mask].mean())
                    alpha = (2 * mean_blue) / (mean_swir_ratio + mean_mndwi2 + eps)

                    blue_swir = B02 - alpha * (swir_ratio + mndwi2)
                    blue_swir_denom = B02 + alpha * (swir_ratio + mndwi2)
                    endisi = blue_swir / (blue_swir_denom + eps)
                    lswi = (B08 - B11) / (B08 + B11 + eps)  # Subbab 2.3.6.5 — indikator kandungan air permukaan

                    feats = np.stack([ndvi, mndwi, evi, endisi], axis=-1)
                    h, w, _ = feats.shape
                    flat = feats.reshape(-1, 4)
                    valid_flat = valid_mask.reshape(-1)

                with st.spinner(t("Menjalankan klasifikasi SVM (piksel valid saja)...")):
                    bundle = handle.load()
                    clf, scaler = bundle["model"], bundle["scaler"]
                    pred_flat = np.full(flat.shape[0], "", dtype=object)
                    if valid_flat.any():
                        scaled_valid = scaler.transform(flat[valid_flat])
                        pred_flat[valid_flat] = prediksi_svm(clf, scaled_valid)
                    pred = pred_flat.reshape(h, w)

                # Peta hasil klasifikasi (RGBA — NoData transparan, bukan hitam)
                color_map = np.zeros((h, w, 4), dtype="uint8")
                for c in CLASSES:
                    m = pred == c
                    color_map[m, 0], color_map[m, 1], color_map[m, 2] = COLORS[c]
                    color_map[m, 3] = 255
                color_map[nodata_mask, 3] = 0  # transparan di luar area kecamatan

                # Citra input (true color: B04=Red, B03=Green, B02=Blue), NoData dibuat transparan
                def normalize(a, mask):
                    a = np.nan_to_num(a)
                    valid_vals = a[mask] if mask.any() else a
                    lo, hi = np.percentile(valid_vals, (2, 98))
                    return np.clip((a - lo) / (hi - lo + 1e-6), 0, 1)

                input_rgba = np.dstack([
                    normalize(B04, valid_mask),
                    normalize(B03, valid_mask),
                    normalize(B02, valid_mask),
                    valid_mask.astype("float32"),
                ])

                fig, axes = plt.subplots(1, 2, figsize=(10, 5))
                axes[0].imshow(input_rgba)
                axes[0].set_title(t("Citra Input"))
                axes[0].axis("off")
                axes[1].imshow(color_map)
                axes[1].set_title(t("Hasil Klasifikasi"))
                axes[1].axis("off")
                fig.suptitle(t("Klasifikasi Tutupan Lahan") + f" — {kecamatan}")

                img_buf = io.BytesIO()
                fig.savefig(img_buf, format="png", bbox_inches="tight", transparent=True)

                # Tabel: Luas (km2) per kelas + Water Content (km2) per kelas (LSWI > 0.2) — piksel valid saja
                piksel_ke_km2 = 100 / 1_000_000  # 1 piksel = 100 m2 (resolusi 10m)
                water_mask = (lswi > 0.2) & valid_mask

                rows = []
                idx_rows = []
                for c in CLASSES:
                    class_mask = pred == c
                    n = int(class_mask.sum())
                    n_water = int((class_mask & water_mask).sum())
                    rows.append({
                        "Kelas": c,
                        "Luas (km2)": round(n * piksel_ke_km2, 4),
                        "Water Content (km2)": round(n_water * piksel_ke_km2, 4),
                    })
                    if n > 0:
                        idx_rows.append({
                            "Kelas": c,
                            "N Piksel": n,
                            "NDVI (rata-rata)": round(float(ndvi[class_mask].mean()), 4),
                            "MNDWI (rata-rata)": round(float(mndwi[class_mask].mean()), 4),
                            "EVI (rata-rata)": round(float(evi[class_mask].mean()), 4),
                            "ENDISI (rata-rata)": round(float(endisi[class_mask].mean()), 4),
                        })
                luas_df = pd.DataFrame(rows)
                idx_df = pd.DataFrame(idx_rows)

                # Persentase per kelas (dari total piksel valid) — dipakai sebagai fitur GRU & hitungan CN/S
                total_valid = int(valid_mask.sum())
                persen = {}
                water_km2 = {}
                for row in rows:
                    c = row["Kelas"]
                    n = int((pred == c).sum())
                    persen[c] = (n / total_valid * 100) if total_valid > 0 else 0.0
                    water_km2[c] = row["Water Content (km2)"]

                import gru_common as _gru
                cn_komposit, s_mm = _gru.compute_cn_s(
                    persen.get("Pervious", 0.0), persen.get("Half-Pervious", 0.0), persen.get("Impervious", 0.0),
                )

                st.session_state["lcc_result"] = {
                    "kecamatan": kecamatan,
                    "tanggal_citra": tanggal_citra,
                    "lokasi_folder": lokasi_folder,
                    "model": handle.name,
                    "image_bytes": img_buf.getvalue(),
                    # array mentah untuk tampilan overlay (opacity diatur slider)
                    "input_u8": (input_rgba * 255).astype("uint8"),
                    "color_map": color_map,
                    "luas_df": luas_df,
                    "idx_df": idx_df,
                    "alpha": alpha,
                    "persen_pervious": persen.get("Pervious", 0.0),
                    "persen_half_pervious": persen.get("Half-Pervious", 0.0),
                    "persen_impervious": persen.get("Impervious", 0.0),
                    "water_pervious_km2": water_km2.get("Pervious", 0.0),
                    "water_half_pervious_km2": water_km2.get("Half-Pervious", 0.0),
                    "water_impervious_km2": water_km2.get("Impervious", 0.0),
                    "luas_pervious_km2": next((r["Luas (km2)"] for r in rows if r["Kelas"] == "Pervious"), 0.0),
                    "luas_half_pervious_km2": next((r["Luas (km2)"] for r in rows if r["Kelas"] == "Half-Pervious"), 0.0),
                    "luas_impervious_km2": next((r["Luas (km2)"] for r in rows if r["Kelas"] == "Impervious"), 0.0),
                    "cn_komposit": cn_komposit,
                    "s_mm": s_mm,
                    "waktu": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                st.session_state["lcc_opacity"] = 100  # tiap klasifikasi baru mulai dari 100%

            except ImportError as e:
                st.error(t("Library belum lengkap ({e}). Jalankan: `{cmd}`.", e=e, cmd="pip install rasterio joblib pandas matplotlib numpy"))
            except Exception as e:
                st.error(t("Terjadi kesalahan: {e}", e=e))

    # Tampilkan hasil terakhir — tetap ada walau pindah halaman & balik lagi
    if "lcc_result" in st.session_state:
        r = st.session_state["lcc_result"]
        st.success(t(
            "Klasifikasi terakhir untuk {kec} dijalankan pada {waktu} dengan model '{model}' (alpha ENDISI = {alpha}).",
            kec=r['kecamatan'], waktu=r['waktu'], model=r.get('model', '-'), alpha=f"{r['alpha']:.4f}",
        ))
        if "color_map" in r:
            tampilkan_peta(r["input_u8"], r["color_map"], t("Klasifikasi Tutupan Lahan") + f" — {r['kecamatan']}", "lcc_opacity")
        else:
            st.image(r["image_bytes"], width='stretch')

        st.write(t("**Luas & Water Content per Kelas**"))
        st.dataframe(r["luas_df"].rename(columns=t), width='stretch')

        st.write(t("**CN Komposit & S (Potential Maximum Retention)**"))
        cA, cB, cC = st.columns(3)
        cA.metric(t("Persentase Pervious"), f"{r['persen_pervious']:.2f}%")
        cB.metric(t("CN Komposit"), f"{r['cn_komposit']:.2f}")
        cC.metric("S (mm)", f"{r['s_mm']:.2f}")
        st.caption(t(
            "CN per kelas (HSG kelas C): Pervious=74, Half-pervious=85, Impervious=98. "
            "CN komposit = Σ(%luas × CN) / 100 (eq 2.21). S = 25400/CN − 254, mm (eq 2.22) — "
            "nilai inilah yang jadi target training GRU."
        ))

        st.write("")
        # Menyimpan ke database khusus admin: user biasa hanya bisa melihat hasil klasifikasi
        if not _is_admin:
            st.caption(t("Hasil ini tidak disimpan ke database. Penyimpanan data hanya bisa dilakukan oleh admin."))
        elif st.button(t("Simpan ke Database"), type="primary", key="lcc_save_db"):
            try:
                import db
                kec_id = db.get_or_create_kecamatan(r["kecamatan"])
                citra_id = db.get_or_create_citra(
                    kec_id, r["tanggal_citra"], lokasi_folder=r.get("lokasi_folder") or None,
                )
                db.save_klasifikasi(
                    kecamatan_id=kec_id, citra_id=citra_id,
                    luas_pervious_km2=r["luas_pervious_km2"],
                    luas_half_pervious_km2=r["luas_half_pervious_km2"],
                    luas_impervious_km2=r["luas_impervious_km2"],
                    persen_pervious=r["persen_pervious"],
                    persen_half_pervious=r["persen_half_pervious"],
                    persen_impervious=r["persen_impervious"],
                    cn_komposit=r["cn_komposit"], s_mm=r["s_mm"],
                    water_content_pervious_km2=r["water_pervious_km2"],
                    water_content_half_pervious_km2=r["water_half_pervious_km2"],
                    water_content_impervious_km2=r["water_impervious_km2"],
                )
                try:
                    PETA_DIR.mkdir(parents=True, exist_ok=True)
                    peta_path(r["kecamatan"], r["tanggal_citra"]).write_bytes(r["image_bytes"])
                    if "color_map" in r:  # lapisan terpisah untuk tampilan overlay di History
                        simpan_lapisan(r["kecamatan"], r["tanggal_citra"], r["input_u8"], r["color_map"])
                except Exception as e:
                    st.warning(t("Data tersimpan, tapi gambar peta gagal disimpan: {e}", e=e))
                st.success(t(
                    "Tersimpan ke database — {kec}, periode {tgl}. "
                    "Data ini sekarang bisa dipakai sebagai riwayat untuk training/prediksi GRU.",
                    kec=r['kecamatan'], tgl=r['tanggal_citra'],
                ))
            except Exception as e:
                st.error(t("Gagal menyimpan ke database: {e}", e=e))

        with st.expander(t("Diagnostik: rata-rata nilai indeks per kelas hasil prediksi")):
            st.caption(t(
                "Acuan label ground truth: NDVI ≥ 0,6 → Pervious; 0,2 ≤ NDVI < 0,6 → Pervious/Half-pervious "
                "tergantung ENDISI; 0,1 ≤ NDVI < 0,2 → Half-pervious; NDVI < 0,1 → Impervious. "
                "Kalau kelas Pervious di tabel bawah rata-rata NDVI-nya ternyata jauh di bawah 0,6 padahal "
                "piksel itu area hutan lebat, kemungkinan besar ada band yang tertukar slot upload-nya "
                "(cek urutan B02/B03/B04/B08/B11/B12), bukan masalah di model."
            ))
            st.dataframe(r["idx_df"].rename(columns=t), width='stretch')
    else:
        st.markdown(
            '<div class="placeholder-box">' + t("Perbandingan citra input & hasil klasifikasi, beserta tabel luas per kelas, akan tampil di sini.") + '</div>',
            unsafe_allow_html=True,
        )
