import datetime as dt
import streamlit as st
from style import page_header, placeholder_content
import db
import gru_common as gru
from model_store import model_picker
from auth import riwayat_saya, simpan_riwayat
from input_data import input_band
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
        "**3. Peta Prediksi Infiltrasi Tahun Berikutnya (per kecamatan)**  \n"
        "Peta ini hanya visualisasi, bukan keluaran model. GRU memprediksi satu nilai S per kecamatan, jadi pola "
        "citra acuan diskalakan agar rata-ratanya sama dengan S prediksi. GRU tidak memprediksi sebaran spasial "
        "kelas lahan di masa depan."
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
        "Garis/baris **Aktual** adalah rata-rata tahunan hasil klasifikasi yang tersimpan di database, sedangkan "
        "**Prediksi** berasal dari model GRU. Prediksi dibatasi 1 tahun setelah tahun data terakhir."
    ))


_user = st.session_state.get("user") or {}
_is_admin = _user.get("role") == "admin"
_tamu = not _user.get("user_id")  # belum login: boleh memakai, hasil tidak disimpan
if _is_admin:
    tab_prediksi, tab_history, tab_update = st.tabs([t("Prediksi"), t("Riwayat"), t("Perbarui Model (Semi-Otomatis)")])
else:  # user biasa: tab Riwayat hanya berisi hasilnya sendiri, pelatihan ulang model khusus admin
    tab_prediksi, tab_history = st.tabs([t("Prediksi"), t("Riwayat")])
    tab_update = None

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

    st.write(t("**6 Band Citra Kecamatan Ini (wajib, sama seperti di Klasifikasi Tutupan Lahan)**"))
    st.caption(t(
        "Dipakai untuk menggambar 2 peta: infiltrasi KONDISI SAAT INI per piksel (dari klasifikasi SVM band "
        "ini) dan visualisasi PREDIKSI tahun berikutnya (pola citra ini diskalakan agar rata-ratanya sama "
        "dengan S prediksi GRU, karena GRU hanya memprediksi satu nilai per kecamatan)."
    ))
    peta_band_files = input_band("pred_peta")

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
            st.error(t("Lengkapi band yang belum diisi: {band}.", band=', '.join(band_kosong)))
        else:
            try:
                kec = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec)
                model_row = pilihan_model[label_model]

                hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                lookback = (model_row.get("hyperparameter") or {}).get("lookback", gru.LOOKBACK_DEFAULT)

                X_last = gru.window_terakhir(hist, lookback)
                loaded = gru.deserialize_bundle(db.load_model_from_db(model_row["model_id"]))

                if not gru.model_tahunan(loaded):
                    st.error(t("Model ini dilatih dengan format lama (per citra). Latih ulang model dengan data tahunan terlebih dahulu."))
                elif X_last is None:
                    st.error(t(
                        "Kecamatan ini tidak punya data {lookback} tahun berturut-turut sampai {tahun} (sesuai lookback model).",
                        lookback=lookback, tahun=gru.TAHUN_FORECAST - 1,
                    ))
                else:
                    import numpy as np

                    last_date = hist[-1]["tanggal_citra"]

                    nilai_s = gru.predict_next(loaded["model"], loaded["x_scaler"], loaded["y_scaler"], X_last)
                    tahun_target = tahun_target_pilih or gru.next_year_capped(last_date)

                    # Menyimpan ke data bersama khusus admin; hasil user biasa masuk ke riwayat pribadinya
                    if _is_admin:
                        db.save_prediksi(
                            kecamatan_id=kec["kecamatan_id"], model_id=model_row["model_id"],
                            periode_prediksi=dt.date(tahun_target, 1, 1),
                            lookback_digunakan=lookback, nilai_s_mm=nilai_s,
                        )
                    elif not _tamu:
                        try:
                            simpan_riwayat(_user["user_id"], "prediksi", nama_kec, tahun_target,
                                           model_row["nama_model"], {"s_mm": nilai_s, "lookback": lookback})
                        except Exception as e:
                            st.warning(t("Hasil tampil, tapi gagal disimpan ke riwayatmu: {e}", e=e))

                    st.success(t("Prediksi infiltrasi untuk {kec} — tahun {tahun}", kec=nama_kec, tahun=tahun_target))
                    st.metric("S — Potential Maximum Retention (mm)", f"{nilai_s:.2f}")
                    st.caption(t(
                        "Diprediksi dari rata-rata {lookback} tahun terakhir (data terakhir {tgl}). "
                        "Horizon prediksi dibatasi sampai tahun {tahun} — prediksi tidak diperpanjang lebih jauh "
                        "karena kesalahan akan terakumulasi jika memakai hasil prediksi sebelumnya sebagai input "
                        "berikutnya.",
                        lookback=lookback, tgl=last_date, tahun=tahun_target,
                    ))
                    if _tamu:
                        st.caption(t("Hasil prediksi ini tidak disimpan. Masuk untuk menyimpannya ke riwayatmu."))
                    elif not _is_admin:
                        st.caption(t("Hasil prediksi ini tersimpan di tab Riwayat milikmu dan tidak ikut masuk ke data bersama."))

                    try:
                        import matplotlib.pyplot as plt
                        import matplotlib.colors as mcolors
                        import io as _io
                        from prediksi_svm import prediksi_svm, siapkan_citra

                        citra = siapkan_citra(peta_band_files)
                        valid_mask_peta = citra["valid"]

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
                        feats_px = citra["fitur"].reshape(-1, 4)
                        valid_flat = valid_mask_peta.reshape(-1)

                        bundle_svm = peta_svm_handle.load()
                        clf, scaler = bundle_svm["model"], bundle_svm["scaler"]
                        pred_flat = np.full(valid_flat.shape[0], "", dtype=object)
                        if valid_flat.any():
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

                        # ---- Peta B: visualisasi saja, pola citra ini diskalakan agar rata-ratanya = S prediksi GRU ----
                        with map_col2:
                            st.write(t("**Prediksi Infiltrasi Tahun Berikutnya (per kecamatan)**"))
                            png_b = _fig_to_png(
                                _colorize(s_px * nilai_s / float(s_px[valid_mask_peta].mean()), valid_mask_peta),
                                t("Prediksi Infiltrasi Tahun {tahun} — {kec}\n(GRU)", kec=nama_kec, tahun=tahun_target),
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
            "Menampilkan tren S tahunan untuk kecamatan yang sama dengan di atas: {kec}. "
            "Garis 'Aktual' adalah rata-rata tahunan data klasifikasi tutupan lahan tersimpan, "
            "garis putus-putus 'Prediksi' dari hasil GRU untuk tahun setelah data aktual terakhir.",
            kec=nama_kec,
        ))
        kec_viz = next(k for k in daftar_kec if k["nama_kecamatan"] == nama_kec)

        hist_aktual = db.get_klasifikasi_history(kec_viz["kecamatan_id"])
        # Prediksi format lama (per citra) tidak disimpan di tanggal 1 Januari, jadi tidak ikut ditampilkan
        riwayat_pred = [r for r in db.get_prediksi_history(kec_viz["kecamatan_id"])
                        if (r["periode_prediksi"].month, r["periode_prediksi"].day) == (1, 1)]

        if hist_aktual or riwayat_pred:
            import pandas as pd

            df_aktual = pd.DataFrame([
                {"Periode": dt.date(h["tahun"], 1, 1), "S (mm)": h["s_mm"], "Jenis": t("Aktual")}
                for h in gru.rata_tahunan(hist_aktual)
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
            # Garis prediksi disambung dari titik aktual terakhir supaya tidak berdiri sendiri.
            import altair as alt

            data_garis = df_gabung
            if len(df_aktual) and len(df_pred):
                sambungan = df_gabung[df_gabung["Jenis"] == t("Aktual")].tail(1).assign(Jenis=t("Prediksi"))
                data_garis = pd.concat([df_gabung, sambungan], ignore_index=True).sort_values("Periode")

            chart = (
                alt.Chart(data_garis)
                .mark_line(point=True)
                .encode(
                    x=alt.X("Periode:T", title=t("Tahun"), axis=alt.Axis(format="%Y", tickCount="year")),
                    y=alt.Y("S (mm):Q", title="S (mm)", scale=alt.Scale(zero=False)),
                    color=alt.Color("Jenis:N", title=t("Sumber")),
                    strokeDash=alt.StrokeDash(
                        "Jenis:N", legend=None,
                        scale=alt.Scale(domain=[t("Aktual"), t("Prediksi")], range=[[1, 0], [6, 4]]),
                    ),
                    tooltip=[alt.Tooltip("year(Periode):T", title=t("Tahun")), "S (mm):Q", alt.Tooltip("Jenis:N", title=t("Sumber"))],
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
# TAB RIWAYAT — admin: S per periode (aktual + prediksi); user biasa: riwayat miliknya sendiri
# ============================================================
if not _is_admin:
    with tab_history:
        import pandas as pd

        penjelasan_output_infiltrasi()
        st.divider()
        try:
            _punya_saya = [] if _tamu else riwayat_saya(_user["user_id"], "prediksi")
        except Exception as e:
            _punya_saya = []
            st.error(t("Tidak dapat terhubung ke database: {e}", e=e))

        if _tamu:
            st.info(t("Masuk untuk menyimpan hasil prediksi dan melihat riwayatmu."))
        elif not _punya_saya:
            st.info(t("Belum ada riwayat prediksi milikmu."))
        else:
            st.dataframe(
                pd.DataFrame([{
                    "Waktu": x["waktu"].strftime("%Y-%m-%d %H:%M"),
                    "Kecamatan": x["kecamatan"],
                    "Tahun": x["periode"],
                    "Model": x["model"],
                    "S (mm)": round(x["hasil"]["s_mm"], 2),
                } for x in _punya_saya]).rename(columns=t),
                hide_index=True, width="stretch",
            )

if _is_admin:
    with tab_history:
        penjelasan_output_infiltrasi()
        st.divider()
        if riwayat_tabel is None or kec_viz is None:
            placeholder_content(t("Pilih kecamatan di tab Prediksi untuk melihat riwayat S per periode."))
        else:
            st.write(t("**Riwayat S per Periode — {kec}**", kec=nama_kec))
            tabel = riwayat_tabel.copy()
            tabel["Periode"] = tabel["Periode"].dt.strftime("%Y")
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
                        X_all, y_all = [], []
                        for kec in daftar_kec:
                            if kec["nama_kecamatan"] not in nama_kec_update:
                                continue
                            hist = db.get_klasifikasi_history(kec["kecamatan_id"])
                            X, y, _ = gru.build_sequences(hist, lookback=lookback)
                            if len(X) > 0:
                                X_all.append(X); y_all.append(y)

                        if not X_all:
                            st.error(t("Tidak cukup data untuk melatih ulang."))
                            st.stop()

                        X = np.concatenate(X_all, axis=0)
                        y = np.concatenate(y_all, axis=0)

                    with st.spinner(t("Melatih ulang model ({epochs} epochs)...", epochs=epochs)):
                        model, x_scaler, y_scaler, metrik_train, _, metrik_test = gru.train_gru(
                            X, y, train_ratio=train_ratio / 100, lookback=lookback,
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