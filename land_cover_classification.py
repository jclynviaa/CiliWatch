import re
from pathlib import Path

import streamlit as st
from style import page_header, placeholder_content
from model_store import model_picker
from daftar_kecamatan import DAFTAR_KECAMATAN

page_header(
    "Land Cover Classification",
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
            st.write("**Citra Input**")
            st.image(input_u8, width=PETA_W)
    with col_kl, st.container(horizontal_alignment="center"):
        # Slider di bawah box (nilainya dibaca dari session_state) supaya kedua peta sejajar
        st.session_state.setdefault(key, 100)
        with st.container(border=True, width=BOX_W, key=f"petabox_{key}_hasil"):
            st.write("**Hasil Klasifikasi**")
            st.image(overlay_klasifikasi(input_u8, color_map, st.session_state[key] / 100), width=PETA_W)
        st.slider(
            "Opacity klasifikasi (%)", 0, 100, step=5, key=key, width=BOX_W,
            help="0% = hanya citra asli, 100% = hanya warna klasifikasi. "
                 "Di antaranya, peta klasifikasi ditimpa di atas citra asli.",
        )


def reset_opacity(key):
    st.session_state[key] = 100


def penjelasan_warna():
    """Penjelasan warna pada peta hasil klasifikasi."""
    st.markdown("#### 💡 Penjelasan Warna Peta")
    for warna, kelas, (r, g, b), isi in KETERANGAN_KELAS:
        st.markdown(
            f'<div class="legend-row"><div class="legend-swatch" style="background: rgb({r},{g},{b});"></div>'
            f"<div><b>{warna} ({kelas})</b> — RGB ({r}, {g}, {b}): {isi}</div></div>",
            unsafe_allow_html=True,
        )
    st.caption("Area transparan (kosong) pada peta adalah piksel di luar batas kecamatan (NoData), tidak ikut dihitung.")


def penjelasan_hasil():
    """Penjelasan isi output klasifikasi (dipakai di tab History)."""
    st.markdown("#### 💡 Penjelasan Hasil (Output Explanation)")
    st.markdown(
        "**1. Peta Klasifikasi Tutupan Lahan**  \n"
        "Dihasilkan oleh model SVM terlatih, dengan 3 kelas tutupan lahan yang ditampilkan dalam warna berbeda:"
    )
    for warna, kelas, _rgb, isi in KETERANGAN_KELAS:
        st.markdown(f"- **{warna} ({kelas})**: {isi}")
    st.markdown(
        "**2. Luas dan Water Content per Kelas**  \n"
        "Luas tiap kelas dihitung dari jumlah piksel valid (1 piksel = 100 m²). **Water Content** adalah luas "
        "piksel dengan nilai LSWI (Land Surface Water Index) di atas 0,2 pada masing-masing kelas, yang "
        "menandakan adanya kandungan air di permukaan."
    )
    st.markdown(
        "**3. Persentase, CN Komposit, dan S**  \n"
        "Persentase tiap kelas dipakai untuk menghitung **CN komposit** (Pervious = 74, Half-Pervious = 85, "
        "Impervious = 98), lalu **S** (Potential Maximum Retention, mm). Semakin kecil nilai S, semakin kedap "
        "lahan tersebut, sehingga potensi infiltrasinya semakin rendah. Nilai S per periode inilah yang menjadi "
        "data deret waktu untuk prediksi GRU."
    )


_is_admin = (st.session_state.get("user") or {}).get("role") == "admin"
if _is_admin:
    tab_klas, tab_hist = st.tabs(["Classification", "History"])
else:  # user biasa: tab History hanya untuk admin
    tab_klas, tab_hist = st.container(), None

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
            st.error(f"Tidak dapat terhubung ke database: {e}")

        if not _daftar_kec:
            st.info("Belum ada hasil klasifikasi tersimpan di database.")
        else:
            _kec_h = st.selectbox(
                "Kecamatan / Segmen DAS", [k["nama_kecamatan"] for k in _daftar_kec], key="lcc_hist_kec",
                on_change=reset_opacity, args=("lcc_hist_opacity",),
            )
            _kid = next(k["kecamatan_id"] for k in _daftar_kec if k["nama_kecamatan"] == _kec_h)
            _riwayat = _db.get_klasifikasi_history(_kid)
            if not _riwayat:
                st.info(f"Belum ada klasifikasi tersimpan untuk {_kec_h}.")
            else:
                _tgl_h = st.selectbox(
                    "Lihat peta periode", [str(x["tanggal_citra"]) for x in reversed(_riwayat)],
                    key="lcc_hist_tgl", on_change=reset_opacity, args=("lcc_hist_opacity",),
                )
                _lapisan = muat_lapisan(_kec_h, _tgl_h)
                if _lapisan:
                    tampilkan_peta(*_lapisan, f"Land Cover Classification — {_kec_h} ({_tgl_h})", "lcc_hist_opacity")
                elif peta_path(_kec_h, _tgl_h).exists():
                    st.image(peta_path(_kec_h, _tgl_h).read_bytes(), width="stretch")
                    st.caption("Peta periode ini disimpan sebelum fitur overlay ada, jadi opacity tidak bisa diatur. "
                               "Jalankan ulang klasifikasinya lalu simpan lagi agar overlay tersedia.")
                else:
                    st.info("Peta untuk periode ini belum tersimpan.")

                st.write("**Riwayat Klasifikasi per Periode**")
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
                    } for x in reversed(_riwayat)]),
                    hide_index=True, width="stretch",
                )

with tab_klas:
    sumber = st.radio(
        "Sumber data",
        ["Upload citra baru", "Gunakan data tersimpan (database)"],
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
            st.error(f"Tidak dapat terhubung ke database: {e}")

        if not daftar_kec:
            st.info("Belum ada hasil klasifikasi tersimpan. Pilih 'Upload citra baru', jalankan klasifikasi, lalu simpan ke database.")
            st.stop()

        kec_nama = st.selectbox(
            "Kecamatan / Segmen DAS", [k["nama_kecamatan"] for k in daftar_kec], key="lcc_db_kec",
            on_change=reset_opacity, args=("lcc_db_opacity",),
        )
        kec_id = next(k["kecamatan_id"] for k in daftar_kec if k["nama_kecamatan"] == kec_nama)
        riwayat = db.get_klasifikasi_history(kec_id)

        if not riwayat:
            st.info(f"Belum ada klasifikasi tersimpan untuk {kec_nama}.")
            st.stop()

        pilihan = {str(h["tanggal_citra"]): h for h in reversed(riwayat)}  # terbaru di atas
        tgl_pilih = st.selectbox(
            "Periode (tanggal citra)", list(pilihan.keys()), key="lcc_db_tgl",
            on_change=reset_opacity, args=("lcc_db_opacity",),
        )
        h = pilihan[tgl_pilih]

        st.success(f"Menampilkan hasil klasifikasi tersimpan — {kec_nama}, periode {tgl_pilih}.")
        cA, cB, cC, cD = st.columns(4)
        cA.metric("Pervious", f"{h['persen_pervious']:.2f}%")
        cB.metric("Half-Pervious", f"{h['persen_half_pervious']:.2f}%")
        cC.metric("Impervious", f"{h['persen_impervious']:.2f}%")
        cD.metric("S (mm)", f"{h['s_mm']:.2f}")
        st.caption(f"CN komposit: {h['cn_komposit']:.2f}")

        _png = peta_path(kec_nama, tgl_pilih)
        _lapisan = muat_lapisan(kec_nama, tgl_pilih)
        if _lapisan:
            tampilkan_peta(*_lapisan, f"Land Cover Classification — {kec_nama} ({tgl_pilih})", "lcc_db_opacity")
        elif _png.exists():
            st.write("**Peta Hasil Klasifikasi**")
            st.image(_png.read_bytes(), width="stretch")
            st.caption("Peta periode ini disimpan sebelum fitur overlay ada, jadi opacity tidak bisa diatur. "
                       "Jalankan ulang klasifikasinya lalu simpan lagi agar overlay tersedia.")
        else:
            st.info(
                "Peta untuk periode ini belum tersimpan. Peta hanya tersimpan untuk klasifikasi yang disimpan "
                "setelah fitur ini ada — jalankan ulang klasifikasi citra periode ini (mode 'Upload citra baru') "
                "lalu klik 'Simpan ke Database' agar petanya ikut tersimpan."
            )

        def _r(v):
            return round(v, 4) if isinstance(v, (int, float)) else None

        st.write("**Luas & Water Content per Kelas**")
        st.dataframe(
            pd.DataFrame([
                {"Kelas": "Pervious", "Luas (km2)": _r(h["luas_pervious_km2"]), "Water Content (km2)": _r(h["water_content_pervious_km2"])},
                {"Kelas": "Half-Pervious", "Luas (km2)": _r(h["luas_half_pervious_km2"]), "Water Content (km2)": _r(h["water_content_half_pervious_km2"])},
                {"Kelas": "Impervious", "Luas (km2)": _r(h["luas_impervious_km2"]), "Water Content (km2)": _r(h["water_content_impervious_km2"])},
            ]),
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
            "Nama Kecamatan / Segmen DAS", DAFTAR_KECAMATAN, index=None,
            placeholder="Pilih kecamatan", key="lcc_kecamatan",
        )
    with c_tgl:
        tanggal_citra = st.date_input("Tanggal Citra", value=_dt.date.today(), key="lcc_tanggal_citra")
    lokasi_folder = st.text_input(
        "Lokasi folder citra (opsional, untuk dicatat di database)",
        placeholder=r"C:\SKRIPSI\DATA\citra\Johar Baru\2024-01-15", key="lcc_lokasi_folder",
    )
    handle = model_picker("lcc")

    st.write("**Upload 6 Band Citra (sudah di-mask ke area kecamatan)**")
    band_files = {}
    cols = st.columns(3)
    for i, b in enumerate(BANDS):
        with cols[i % 3]:
            band_files[b] = st.file_uploader(b, type=["tif", "jp2"], key=f"lcc_{b}")

    st.write("")
    st.write("")
    jalankan = st.button("Jalankan Klasifikasi", type="primary")
    st.write("")

    if jalankan:
        missing = [b for b, f in band_files.items() if f is None]
        if not kecamatan:
            st.error("Pilih kecamatan terlebih dahulu.")
        elif handle is None or missing:
            st.error(f"Lengkapi model dan band yang belum diupload: {', '.join(missing) if missing else 'model'}.")
        else:
            try:
                import io
                import datetime
                import numpy as np
                import rasterio
                import joblib
                import pandas as pd
                import matplotlib.pyplot as plt

                with st.spinner("Membaca band & menghitung indeks spektral..."):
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

                with st.spinner("Menjalankan klasifikasi SVM (piksel valid saja)..."):
                    bundle = handle.load()
                    clf, scaler = bundle["model"], bundle["scaler"]
                    pred_flat = np.full(flat.shape[0], "", dtype=object)
                    if valid_flat.any():
                        scaled_valid = scaler.transform(flat[valid_flat])
                        pred_flat[valid_flat] = clf.predict(scaled_valid)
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
                axes[0].set_title("Citra Input")
                axes[0].axis("off")
                axes[1].imshow(color_map)
                axes[1].set_title("Hasil Klasifikasi")
                axes[1].axis("off")
                fig.suptitle(f"Land Cover Classification — {kecamatan}")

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
                st.error(f"Library belum lengkap ({e}). Jalankan: `pip install rasterio joblib pandas matplotlib numpy`.")
            except Exception as e:
                st.error(f"Terjadi kesalahan: {e}")

    # Tampilkan hasil terakhir — tetap ada walau pindah halaman & balik lagi
    if "lcc_result" in st.session_state:
        r = st.session_state["lcc_result"]
        st.success(
            f"Klasifikasi terakhir untuk {r['kecamatan']} dijalankan pada {r['waktu']} "
            f"dengan model '{r.get('model', '-')}' (alpha ENDISI = {r['alpha']:.4f})."
        )
        if "color_map" in r:
            tampilkan_peta(r["input_u8"], r["color_map"], f"Land Cover Classification — {r['kecamatan']}", "lcc_opacity")
        else:
            st.image(r["image_bytes"], width='stretch')

        st.write("**Luas & Water Content per Kelas**")
        st.dataframe(r["luas_df"], width='stretch')

        st.write("**CN Komposit & S (Potential Maximum Retention)**")
        cA, cB, cC = st.columns(3)
        cA.metric("Persentase Pervious", f"{r['persen_pervious']:.2f}%")
        cB.metric("CN Komposit", f"{r['cn_komposit']:.2f}")
        cC.metric("S (mm)", f"{r['s_mm']:.2f}")
        st.caption(
            "CN per kelas (HSG kelas C): Pervious=74, Half-pervious=85, Impervious=98. "
            "CN komposit = Σ(%luas × CN) / 100 (eq 2.21). S = 25400/CN − 254, mm (eq 2.22) — "
            "nilai inilah yang jadi target training GRU."
        )

        st.write("")
        if st.button("Simpan ke Database", type="primary", key="lcc_save_db"):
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
                    st.warning(f"Data tersimpan, tapi gambar peta gagal disimpan: {e}")
                st.success(
                    f"Tersimpan ke database — {r['kecamatan']}, periode {r['tanggal_citra']}. "
                    "Data ini sekarang bisa dipakai sebagai riwayat untuk training/prediksi GRU."
                )
            except Exception as e:
                st.error(f"Gagal menyimpan ke database: {e}")

        with st.expander("Diagnostik: rata-rata nilai indeks per kelas hasil prediksi"):
            st.caption(
                "Acuan label ground truth: NDVI ≥ 0,6 → Pervious; 0,2 ≤ NDVI < 0,6 → Pervious/Half-pervious "
                "tergantung ENDISI; 0,1 ≤ NDVI < 0,2 → Half-pervious; NDVI < 0,1 → Impervious. "
                "Kalau kelas Pervious di tabel bawah rata-rata NDVI-nya ternyata jauh di bawah 0,6 padahal "
                "piksel itu area hutan lebat, kemungkinan besar ada band yang tertukar slot upload-nya "
                "(cek urutan B02/B03/B04/B08/B11/B12), bukan masalah di model."
            )
            st.dataframe(r["idx_df"], width='stretch')
    else:
        st.markdown(
            '<div class="placeholder-box">Perbandingan citra input & hasil klasifikasi, beserta tabel luas per kelas, akan tampil di sini.</div>',
            unsafe_allow_html=True,
        )
