import datetime as dt
import streamlit as st
from style import page_header, placeholder_content
import db
import gru_common as gru
from model_store import model_picker
from i18n import t

page_header(
    t("Prediksi Infiltrasi"),
)

try:
    daftar_kec = db.list_kecamatan()
    daftar_model = db.list_models_db(jenis_model="GRU")
except Exception as e:
    daftar_kec, daftar_model = [], []
    st.error(t("Tidak dapat terhubung ke database: {e}", e=e))


def penjelasan_output_infiltrasi():
    """Penjelasan output halaman Infiltration Prediction (ditampilkan di tab History)."""
    st.markdown(t("#### 💡 Penjelasan Hasil (Output Explanation)"))
    st.markdown(t(
        "**1. Nilai S Prediksi**  \n"
        "S (Potential Maximum Retention, mm) adalah kemampuan lahan menahan air hujan, dihitung dari CN komposit: "
        "S = 25400/CN − 254. Semakin besar S, semakin besar potensi infiltrasi; semakin kecil S, semakin kedap lahannya."
    ))
    st.markdown(t(
        "**2. Peta Infiltrasi Kondisi Saat Ini (per piksel)**  \n"
        "Dihitung langsung dari kelas tutupan lahan tiap piksel (klasifikasi SVM dari band yang diupload). "
        "CN tetap per kelas (Pervious 74, Half-Pervious 85, Impervious 98), lalu S dihitung dari CN tersebut. "
        "Peta ini menggambarkan kondisi saat ini, bukan prediksi."
    ))
    st.markdown(t(
        "**3. Peta Prediksi Infiltrasi Periode Berikutnya (per kecamatan)**  \n"
        "Seluruh area berwarna sama karena GRU memprediksi nilai S agregat per kecamatan, bukan per piksel. "
        "GRU tidak memprediksi sebaran spasial kelas lahan di masa depan."
    ))
    st.markdown(t(
        "**4. Warna pada Peta**  \n"
        "Kedua peta memakai skala warna tetap S = 5–90 mm (rentang teoretis untuk CN 74–98) agar bisa dibandingkan:"
    ))
    st.markdown(t(
        "- **Biru tua** (S mendekati 5 mm): lahan sangat kedap, infiltrasi kecil; dominan Impervious (aspal, beton, bangunan).\n"
        "- **Biru kehijauan / tosca** (S menengah): infiltrasi sedang; campuran Half-Pervious dan Pervious.\n"
        "- **Kuning pucat** (S mendekati 90 mm): lahan banyak meresapkan air, infiltrasi besar; dominan Pervious (vegetasi, tanah terbuka).\n"
        "- **Transparan**: piksel di luar batas kecamatan (NoData), tidak ikut dihitung."
    ))
    st.markdown(t(
        "**5. Analisis Temporal dan Riwayat**  \n"
        "Garis/baris **Aktual** berasal dari hasil klasifikasi yang tersimpan di database, sedangkan **Prediksi** "
        "berasal dari model GRU. Prediksi dibatasi maksimal 1 tahun setelah data observasi terakhir."
    ))


_is_admin = (st.session_state.get("user") or {}).get("role") == "admin"
if _is_admin:
    tab_prediksi, tab_history, tab_update = st.tabs([t("Prediksi"), t("Riwayat"), t("Perbarui Model (Semi-Otomatis)")])
else:  # user biasa: tidak ada tab History & pelatihan ulang model (khusus admin)
    tab_prediksi, tab_history, tab_update = st.container(), None, None

# ============================================================
# TAB 1 — PREDIKSI
# ============================================================
with tab_prediksi:
    nama_kec = st.selectbox(
        t("Kecamatan / Segmen DAS"),
        options=[k["nama_kecamatan"] for k in daftar_kec] if daftar_kec else [],
        key="pred_kecamatan",
    ) if daftar_kec else None

    # Tahun target prediksi — dibatasi maksimal 1 tahun setelah data observasi terakhir
    tahun_target_pilih = None
    if nama_kec:
        _kec_pre = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec)
        _hist_pre = db.get_klasifikasi_history(_kec_pre["kecamatan_id"])
        if _hist_pre:
            _last_pre = _hist_pre[-1]["tanggal_citra"]
            _tahun_maks = gru.next_year_capped(_last_pre)
            tahun_target_pilih = st.selectbox(
                t("Tahun target prediksi"), options=[_tahun_maks], key="pred_tahun_target",
                help=t("Dibatasi maksimal 1 tahun setelah data observasi terakhir, karena error akan menumpuk "
                       "kalau hasil prediksi dipakai lagi sebagai input prediksi berikutnya."),
            )
            st.caption(t("Data observasi terakhir: {last}. Prediksi maksimal sampai tahun {tahun}.", last=_last_pre, tahun=_tahun_maks))

    pilihan_model = {t("{nama} (ID {id}, dilatih {waktu})", nama=m['nama_model'], id=m['model_id'], waktu=m['tanggal_dilatih']): m for m in daftar_model}
    label_model = st.selectbox(
        t("Model GRU Terlatih"), options=list(pilihan_model.keys()) if pilihan_model else [],
        key="pred_model",
    ) if pilihan_model else None

    peta_svm_handle = model_picker("pred_peta_svm", label=t("Model SVM (untuk peta per-piksel)"))

    st.write(t("**Upload 6 Band Citra Kecamatan Ini (wajib, sama seperti di Klasifikasi Tutupan Lahan)**"))
    st.caption(t(
        "Dipakai untuk menggambar 2 peta: infiltrasi KONDISI SAAT INI per piksel (dari klasifikasi SVM band "
        "ini) dan infiltrasi PREDIKSI periode berikutnya per kecamatan (dari GRU, 1 warna rata karena GRU "
        "memprediksi nilai agregat, bukan per piksel)."
    ))
    PETA_BANDS = ["B02", "B03", "B04", "B08", "B11", "B12"]
    peta_band_files = {}
    pcols = st.columns(3)
    for i, b in enumerate(PETA_BANDS):
        with pcols[i % 3]:
            peta_band_files[b] = st.file_uploader(b, type=["tif", "jp2"], key=f"pred_peta_{b}")

    jalankan = st.button(t("Jalankan Prediksi Infiltrasi"), type="primary")

    if not daftar_kec:
        placeholder_content(t(
            "Belum ada data klasifikasi tutupan lahan tersimpan di database. Jalankan Klasifikasi Tutupan Lahan dan simpan hasilnya terlebih dahulu."
        ))
    elif not daftar_model:
        placeholder_content(t("Belum ada model GRU tersimpan. Latih model di modul Latih Model Infiltrasi terlebih dahulu."))
    elif jalankan:
        band_kosong = [b for b, f in peta_band_files.items() if f is None]
        if not nama_kec or not label_model:
            st.error(t("Pilih kecamatan dan model GRU terlebih dahulu."))
        elif peta_svm_handle is None:
            st.error(t("Pilih model SVM terlebih dahulu (dipakai untuk peta per-piksel)."))
        elif band_kosong:
            st.error(t("Lengkapi band yang belum diupload: {band}.", band=', '.join(band_kosong)))
        else:
            try:
                kec = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec)
                model_row = pilihan_model[label_model]

                hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                lookback = (model_row.get("hyperparameter") or {}).get("lookback", gru.LOOKBACK_DEFAULT)

                if len(hist) < lookback:
                    st.error(t(
                        "Kecamatan ini baru punya {n} periode klasifikasi tersimpan, butuh minimal {lookback} (sesuai lookback model).",
                        n=len(hist), lookback=lookback,
                    ))
                else:
                    import numpy as np

                    bundle_bytes = db.load_model_from_db(model_row["model_id"])
                    loaded = gru.deserialize_bundle(bundle_bytes)

                    window = hist[-lookback:]
                    X_last = np.array([[[h[f] for f in gru.FEATURES] for h in window]])
                    last_date = hist[-1]["tanggal_citra"]
                    m_next = gru.next_month_sincos(last_date)

                    nilai_s = gru.predict_next(loaded["model"], loaded["x_scaler"], loaded["y_scaler"], X_last, m_next)
                    tahun_target = tahun_target_pilih or gru.next_year_capped(last_date)

                    # Menyimpan hasil prediksi ke database khusus admin; user biasa hanya melihat hasilnya
                    if _is_admin:
                        db.save_prediksi(
                            kecamatan_id=kec["kecamatan_id"], model_id=model_row["model_id"],
                            periode_prediksi=dt.date(tahun_target, (last_date.month % 12) + 1, 1),
                            lookback_digunakan=lookback, nilai_s_mm=nilai_s,
                        )

                    st.success(t("Prediksi infiltrasi untuk {kec} — periode setelah {tgl}", kec=nama_kec, tgl=last_date))
                    st.metric("S — Potential Maximum Retention (mm)", f"{nilai_s:.2f}")
                    st.caption(t(
                        "Diprediksi dari {lookback} periode terakhir (hingga {tgl}). "
                        "Horizon prediksi dibatasi sampai tahun {tahun} dari data observasi terakhir — "
                        "prediksi tidak diperpanjang lebih jauh karena kesalahan akan terakumulasi jika memakai "
                        "hasil prediksi sebelumnya sebagai input berikutnya.",
                        lookback=lookback, tgl=last_date, tahun=tahun_target,
                    ))
                    if not _is_admin:
                        st.caption(t("Hasil prediksi ini tidak disimpan ke database. Penyimpanan data hanya bisa "
                                     "dilakukan oleh admin."))

                    try:
                        import rasterio
                        import matplotlib.pyplot as plt
                        import matplotlib.colors as mcolors
                        import io as _io

                        eps = 1e-10
                        arrays = {}
                        nodata_val = None
                        for b, f in peta_band_files.items():
                            with rasterio.open(f) as src:
                                arrays[b] = src.read(1).astype("float32")
                                if src.nodata is not None:
                                    nodata_val = src.nodata

                        B02_dn, B03_dn, B04_dn, B08_dn, B11_dn, B12_dn = (arrays[b] for b in PETA_BANDS)

                        if nodata_val is not None:
                            nodata_mask = (B02_dn == nodata_val)
                            for arr in (B03_dn, B04_dn, B08_dn, B11_dn, B12_dn):
                                nodata_mask |= (arr == nodata_val)
                        else:
                            nodata_mask = (
                                (B02_dn == 0) & (B03_dn == 0) & (B04_dn == 0)
                                & (B08_dn == 0) & (B11_dn == 0) & (B12_dn == 0)
                            )
                        dn_valid = (
                            (B02_dn > 0) & (B02_dn <= 10000) & (B03_dn > 0) & (B03_dn <= 10000)
                            & (B04_dn > 0) & (B04_dn <= 10000) & (B08_dn > 0) & (B08_dn <= 10000)
                            & (B11_dn > 0) & (B11_dn <= 10000) & (B12_dn > 0) & (B12_dn <= 10000)
                        )
                        valid_mask_peta = dn_valid & ~nodata_mask

                        # Skala warna TETAP S = 5-90 mm, rentang teoretis untuk CN 74-98 (HSG kelas C,
                        # Subbab 2.3.14): S = 25400/CN - 254 — dipakai di kedua peta biar konsisten.
                        # YlGnBu_r: nilai rendah = biru tua, nilai tinggi = kuning pucat.
                        S_MIN, S_MAX = 5.0, 90.0
                        cmap = plt.get_cmap("YlGnBu_r")
                        h, w = valid_mask_peta.shape

                        def _colorize(values_2d, mask):
                            norm = np.clip((values_2d - S_MIN) / (S_MAX - S_MIN), 0, 1)
                            cm = np.zeros((h, w, 4), dtype="float32")
                            cm[mask] = cmap(norm[mask])
                            cm[~mask, 3] = 0
                            return cm

                        def _fig_to_png(cm, title):
                            fig, ax = plt.subplots(figsize=(6, 6))
                            ax.imshow(cm)
                            ax.set_title(title)
                            ax.axis("off")
                            sm = plt.cm.ScalarMappable(cmap=cmap, norm=mcolors.Normalize(vmin=S_MIN, vmax=S_MAX))
                            sm.set_array([])
                            cbar = fig.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)
                            cbar.set_label("S (mm)")
                            buf = _io.BytesIO()
                            fig.savefig(buf, format="png", bbox_inches="tight", transparent=True)
                            plt.close(fig)
                            return buf.getvalue()

                        # ---- Peta A: infiltrasi KONDISI SAAT INI, per piksel (dari klasifikasi SVM) ----
                        B02 = B02_dn / 10000.0
                        B03 = B03_dn / 10000.0
                        B04 = B04_dn / 10000.0
                        B08 = B08_dn / 10000.0
                        B11 = B11_dn / 10000.0
                        B12 = B12_dn / 10000.0

                        ndvi = (B08 - B04) / (B08 + B04 + eps)
                        mndwi = (B03 - B11) / (B03 + B11 + eps)
                        evi = np.clip(2.5 * (B08 - B04) / (B08 + 6 * B04 - 7.5 * B02 + 1 + 1e-3), -1, 2.5)
                        swir_ratio = B11 / (B12 + eps)
                        mndwi2 = mndwi ** 2
                        mean_blue = float(B02[valid_mask_peta].mean())
                        mean_swir_ratio = float(swir_ratio[valid_mask_peta].mean())
                        mean_mndwi2 = float(mndwi2[valid_mask_peta].mean())
                        alpha_px = (2 * mean_blue) / (mean_swir_ratio + mean_mndwi2 + eps)
                        blue_swir = B02 - alpha_px * (swir_ratio + mndwi2)
                        endisi = blue_swir / (B02 + alpha_px * (swir_ratio + mndwi2) + eps)

                        feats_px = np.stack([ndvi, mndwi, evi, endisi], axis=-1).reshape(-1, 4)
                        valid_flat = valid_mask_peta.reshape(-1)

                        bundle_svm = peta_svm_handle.load()
                        clf, scaler = bundle_svm["model"], bundle_svm["scaler"]
                        pred_flat = np.full(valid_flat.shape[0], "", dtype=object)
                        if valid_flat.any():
                            from prediksi_svm import prediksi_svm
                            pred_flat[valid_flat] = prediksi_svm(clf, scaler.transform(feats_px[valid_flat]))
                        pred_px = pred_flat.reshape(h, w)

                        s_px = np.zeros((h, w), dtype="float32")
                        for kelas, cn_val in gru.CN_PER_KELAS.items():
                            s_px[pred_px == kelas] = 25400.0 / cn_val - 254.0

                        map_col1, map_col2 = st.columns(2)

                        with map_col1:
                            st.write(t("**Infiltrasi Kondisi Saat Ini (per piksel)**"))
                            png_a = _fig_to_png(
                                _colorize(s_px, valid_mask_peta),
                                t("Infiltrasi Saat Ini (per piksel) — {kec}", kec=nama_kec),
                            )
                            st.image(png_a, width='stretch')

                        # ---- Peta B: PREDIKSI periode berikutnya, per kecamatan (dari GRU) ----
                        with map_col2:
                            st.write(t("**Prediksi Infiltrasi Periode Berikutnya (per kecamatan)**"))
                            png_b = _fig_to_png(
                                _colorize(np.full((h, w), nilai_s, dtype="float32"), valid_mask_peta),
                                t("Prediksi Infiltrasi Periode Berikutnya — {kec}\n(GRU, setelah {tgl})", kec=nama_kec, tgl=last_date),
                            )
                            st.image(png_b, width='stretch')
                    except Exception as e:
                        st.warning(t("Gagal menggambar peta spasial: {e}", e=e))
            except Exception as e:
                st.error(t("Terjadi kesalahan saat memprediksi: {e}", e=e))

    riwayat_tabel, kec_viz = None, None
    st.write("")
    st.write(t("**Analisis Temporal**"))
    if daftar_kec and nama_kec:
        st.caption(t(
            "Menampilkan tren S untuk kecamatan yang sama dengan di atas: {kec}. "
            "Garis 'Aktual' dari data klasifikasi tutupan lahan tersimpan (riwayat sebenarnya), "
            "garis 'Prediksi' dari hasil GRU (periode_prediksi = tahun terakhir data aktual + 1).",
            kec=nama_kec,
        ))
        kec_viz = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec)

        hist_aktual = db.get_klasifikasi_history(kec_viz["kecamatan_id"])
        riwayat_pred = db.get_prediksi_history(kec_viz["kecamatan_id"])

        if hist_aktual or riwayat_pred:
            import pandas as pd

            df_aktual = pd.DataFrame([
                {"Periode": h["tanggal_citra"], "S (mm)": h["s_mm"], "Jenis": t("Aktual")}
                for h in hist_aktual
            ])
            df_pred = pd.DataFrame([
                {"Periode": r["periode_prediksi"], "S (mm)": r["nilai_s_mm"], "Jenis": t("Prediksi")}
                for r in riwayat_pred
            ])
            df_gabung = pd.concat([df_aktual, df_pred], ignore_index=True)
            # Konversi eksplisit ke datetime64 — tanggal dari database berupa objek
            # Python `date` biasa, yang kalau dibiarkan apa adanya kadang tidak terbaca
            # sebagai sumbu waktu oleh chart (sumbu-x jadi kacau / titik numpuk).
            df_gabung["Periode"] = pd.to_datetime(df_gabung["Periode"])
            df_gabung = df_gabung.sort_values("Periode")

            # Pakai Altair langsung (bukan st.line_chart/pivot) — data tiap seri ("Aktual"/
            # "Prediksi") jarang (sparse), dan st.line_chart lewat format pivot+NaN suka
            # salah gambar (garis putus/ga nyambung ke titik yang jauh seperti 2027).
            # Format long + encoding warna per "Jenis" ini menyambungkan tiap seri dari
            # titik-titik miliknya sendiri saja, berapa pun jauh jaraknya.
            import altair as alt

            chart = (
                alt.Chart(df_gabung)
                .mark_line(point=True)
                .encode(
                    x=alt.X("Periode:T", title=t("Periode")),
                    y=alt.Y("S (mm):Q", title="S (mm)"),
                    color=alt.Color("Jenis:N", title=t("Sumber")),
                    tooltip=[alt.Tooltip("Periode:T", title=t("Periode")), "S (mm):Q", alt.Tooltip("Jenis:N", title=t("Sumber"))],
                )
                .interactive()
            )
            st.altair_chart(chart, use_container_width=True)

            riwayat_tabel = df_gabung.rename(columns={"Jenis": "Sumber"})
        else:
            placeholder_content(t("Belum ada data klasifikasi maupun prediksi untuk kecamatan ini."))
    else:
        placeholder_content(t("Pilih kecamatan di atas untuk melihat tren perubahan infiltrasi antar periode."))


# ============================================================
# TAB HISTORY — riwayat S per periode (aktual + prediksi), admin saja
# ============================================================
if tab_history is not None:
    with tab_history:
        penjelasan_output_infiltrasi()
        st.divider()
        if riwayat_tabel is None or kec_viz is None:
            placeholder_content(t("Pilih kecamatan di tab Prediksi untuk melihat riwayat S per periode."))
        else:
            st.write(t("**Riwayat S per Periode — {kec}**", kec=nama_kec))
            tabel = riwayat_tabel.copy()
            tabel["Periode"] = tabel["Periode"].dt.strftime("%Y-%m-%d")
            st.dataframe(
                tabel.sort_values("Periode", ascending=False).reset_index(drop=True).rename(columns=t),
                width="stretch",
            )

            riwayat_pred_h = db.get_prediksi_history(kec_viz["kecamatan_id"])
            if riwayat_pred_h:
                dup_count = len(riwayat_pred_h) - len({(r["model_id"], r["periode_prediksi"]) for r in riwayat_pred_h})
                if dup_count > 0:
                    st.caption(t("Ditemukan {n} baris prediksi duplikat (sisa dari sebelum anti-duplikat diterapkan).", n=dup_count))
                    if st.button(t("Bersihkan Baris Prediksi Duplikat"), key="btn_clean_dup_pred"):
                        try:
                            n = db.delete_prediksi_duplikat(kec_viz["kecamatan_id"])
                            st.success(t("{n} baris duplikat dihapus.", n=n))
                            st.rerun()
                        except Exception as e:
                            st.error(t("Gagal membersihkan duplikat: {e}", e=e))


# ============================================================
# TAB 2 — PERBARUI MODEL (SEMI-OTOMATIS)
# ============================================================
if tab_update is None:
    st.stop()

with tab_update:
    st.caption(t(
        "Pembaruan model GRU bersifat semi-otomatis: sistem menggabungkan seluruh data historis (termasuk "
        "klasifikasi tutupan lahan terbaru yang sudah disimpan ke database) lalu melatih ulang model dari awal "
        "(retraining penuh, bukan pembelajaran bertahap). Pembaruan dilakukan per tahun, setelah data satu "
        "tahun lengkap — bukan setiap kali ada citra baru. Model baru TIDAK langsung dipakai; metriknya "
        "ditampilkan dulu untuk dievaluasi, dan kamu yang memutuskan apakah model ini dipakai menggantikan "
        "model lama atau tidak."
    ))

    if not daftar_kec:
        placeholder_content(t("Belum ada data klasifikasi tutupan lahan di database."))
    else:
        model_acuan_label = st.selectbox(
            t("Model GRU yang akan diperbarui (sebagai acuan hyperparameter)"),
            options=list(pilihan_model.keys()) if daftar_model else [],
            key="update_model_acuan",
        ) if daftar_model else None

        nama_kec_update = st.multiselect(
            t("Kecamatan yang datanya diikutkan"), options=[k["nama_kecamatan"] for k in daftar_kec],
            default=[k["nama_kecamatan"] for k in daftar_kec], key="update_kecamatan",
        )

        nama_model_baru = st.text_input(
            t("Nama model hasil pembaruan"), value=f"GRU-update-{dt.date.today().isoformat()}", key="update_nama_model",
        )

        if st.button(t("Latih Ulang & Evaluasi (belum menggantikan model lama)"), type="primary"):
            if not model_acuan_label or not nama_kec_update:
                st.error(t("Pilih model acuan dan minimal satu kecamatan terlebih dahulu."))
            else:
                try:
                    import numpy as np

                    model_acuan = pilihan_model[model_acuan_label]
                    hp = model_acuan.get("hyperparameter") or {}
                    lookback = hp.get("lookback", gru.LOOKBACK_DEFAULT)
                    hidden_size = hp.get("hidden_size", 10)
                    epochs = hp.get("epochs", 100)
                    learning_rate = hp.get("learning_rate", 0.001)
                    train_ratio = hp.get("train_ratio", 80)

                    with st.spinner(t("Menggabungkan data historis terbaru dari database...")):
                        X_all, m_all, y_all = [], [], []
                        for kec in daftar_kec:
                            if kec["nama_kecamatan"] not in nama_kec_update:
                                continue
                            hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                            X, m, y, _ = gru.build_sequences(hist, lookback=lookback)
                            if len(X) > 0:
                                X_all.append(X); m_all.append(m); y_all.append(y)

                        if not X_all:
                            st.error(t("Tidak cukup data untuk melatih ulang."))
                            st.stop()

                        X = np.concatenate(X_all, axis=0)
                        m = np.concatenate(m_all, axis=0)
                        y = np.concatenate(y_all, axis=0)

                    with st.spinner(t("Melatih ulang model ({epochs} epochs)...", epochs=epochs)):
                        model, x_scaler, y_scaler, metrik_train, metrik_test = gru.train_gru(
                            X, m, y, train_ratio=train_ratio / 100, lookback=lookback,
                            hidden_size=hidden_size, epochs=epochs, learning_rate=learning_rate,
                        )

                    bundle_bytes = gru.serialize_bundle(model, x_scaler, y_scaler, lookback, hidden_size)

                    st.session_state["update_gru_result"] = {
                        "nama_model": nama_model_baru, "bundle_bytes": bundle_bytes,
                        "metrik_train": metrik_train, "metrik_test": metrik_test,
                        "hyperparameter": {"lookback": lookback, "hidden_size": hidden_size, "epochs": epochs,
                                            "learning_rate": learning_rate, "train_ratio": train_ratio},
                        "kecamatan": nama_kec_update,
                        "model_lama_id": model_acuan["model_id"],
                    }
                except Exception as e:
                    st.error(t("Terjadi kesalahan saat melatih ulang: {e}", e=e))

        if "update_gru_result" in st.session_state:
            r = st.session_state["update_gru_result"]
            st.markdown(t("**Hasil evaluasi model baru vs. model lama**"))

            model_lama = next((m for m in daftar_model if m["model_id"] == r["model_lama_id"]), None)
            metrik_lama = (model_lama.get("metrik_training") or {}).get("test") if model_lama else None

            def _fmt(val):
                return f"{val:.3f}" if isinstance(val, (int, float)) else "–"

            colA, colB = st.columns(2)
            with colA:
                st.markdown(t("*Model lama (test)*"))
                if metrik_lama:
                    st.metric("MAE", _fmt(metrik_lama.get("mae")))
                    st.metric("RMSE", _fmt(metrik_lama.get("rmse")))
                    st.metric("R²", _fmt(metrik_lama.get("r2")))
                else:
                    st.caption(t("Tidak ada metrik tersimpan untuk model lama."))
            with colB:
                st.markdown(t("*Model baru (test)*"))
                mt = r["metrik_test"]
                if mt:
                    st.metric("MAE", _fmt(mt.get("mae")))
                    st.metric("RMSE", _fmt(mt.get("rmse")))
                    st.metric("R²", _fmt(mt.get("r2")))

            st.caption(t("Bandingkan metrik di atas sebelum memutuskan. Menyimpan model baru TIDAK menghapus model lama — keduanya tetap tersimpan dan bisa dipilih manual di modul Prediksi maupun Latih/Evaluasi Model Infiltrasi."))

            if st.button(t("Simpan Model Baru ke Database"), type="primary", key="confirm_save_update"):
                try:
                    new_id = db.save_model_to_db(
                        nama_model=r["nama_model"], jenis_model="GRU", file_bytes=r["bundle_bytes"],
                        hyperparameter=gru.sanitize_json(r["hyperparameter"]),
                        metrik_training=gru.sanitize_json({"train": r["metrik_train"], "test": r["metrik_test"]}),
                        sumber_dataset=", ".join(r["kecamatan"]),
                    )
                    st.success(t("Model baru '{nama}' tersimpan dengan model_id={id}. Pilih model ini di tab Prediksi untuk memakainya.", nama=r['nama_model'], id=new_id))
                    del st.session_state["update_gru_result"]
                except Exception as e:
                    st.error(t("Gagal menyimpan model ke database: {e}", e=e))