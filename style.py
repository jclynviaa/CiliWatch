import matplotlib
matplotlib.use("Agg")  # backend non-GUI — mencegah proses nyangkut saat app dihentikan

import streamlit as st


def inject_css():
    """CSS global yang dipakai di semua halaman. Panggil sekali di app.py.
    Palet mengikuti halaman login: navy #0B3C5D, teal #14707A / #3FD0BD, aksen amber #F2B134 -> oranye #E8833A."""
    st.markdown("""
    <style>
        :root {
            --navy-d: #0a2f47; --navy: #0B3C5D; --teal: #14707a; --mint: #3FD0BD;
            --amber: #F2B134; --orange: #E8833A; --bg: #EAF0F4; --line: #D5E0E8;
        }
        .stApp { background-color: var(--bg); }

        /* ---------- Sidebar: navy gelap seperti halaman login ---------- */
        section[data-testid="stSidebar"],
        section[data-testid="stSidebar"] > div {
            background: linear-gradient(180deg, #0a2f47 0%, #0B3C5D 55%, #14707a 130%) !important;
        }
        [data-testid="stSidebarContent"],
        [data-testid="stSidebarHeader"],
        [data-testid="stSidebarNav"] { background: transparent !important; }
        section[data-testid="stSidebar"] { border-right: none !important; }
        section[data-testid="stSidebar"] > div { padding-top: 1rem; }
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] span,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] a { color: #DCEBF1 !important; }
        /* judul grup menu (Umum, Data Preparation, ...) */
        [data-testid="stSidebarNav"] li > span,
        [data-testid="stNavSectionHeader"] { color: #3FD0BD !important; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; font-size: .72rem; }
        [data-testid="stSidebarNavLink"] { border-radius: 10px; }
        [data-testid="stSidebarNavLink"]:hover { background: rgba(255,255,255,0.10) !important; }
        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background: rgba(242,177,52,0.18) !important;
            box-shadow: inset 3px 0 0 var(--amber);
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] span { color: #ffffff !important; font-weight: 700; }
        /* logo CiliWatch berwarna navy -> taruh di kartu putih supaya terbaca */
        img[data-testid="stSidebarLogo"],
        img[data-testid="stHeaderLogo"] {
            background: #ffffff !important; border-radius: 12px !important;
            padding: 3px 7px !important; box-sizing: content-box !important;
            box-shadow: 0 4px 14px rgba(0,0,0,0.30) !important;
        }

        .sidebar-logo {
            background-color: rgba(255,255,255,0.10);
            border: 1px solid rgba(255,255,255,0.18);
            border-radius: 10px;
            padding: 18px 10px;
            text-align: center;
            font-weight: 600;
            color: #DCEBF1;
            margin-bottom: 10px;
            font-size: 0.85rem;
        }

        /* ---------- Header halaman ---------- */
        .top-header {
            background: linear-gradient(135deg, #0a2f47 0%, #0B3C5D 55%, #14707a 100%);
            border-radius: 14px;
            padding: 10px 22px;
            margin-bottom: 6px;
            border: none;
            box-shadow: 0 4px 12px rgba(11,60,93,0.16);
            position: relative;
        }
        .top-header:after {
            content: ""; position: absolute; left: 22px; bottom: 6px;
            width: 40px; height: 3px; border-radius: 4px; background: var(--amber);
        }
        .top-header h1 {
            font-size: 1.25rem;
            margin: 0 0 8px 0;
            color: #ffffff;
        }

        /* jarak antara header halaman dan konten di bawahnya */
        .header-gap { height: 14px; }

        .desc-text {
            color: #475569;
            font-size: 0.95rem;
            margin-bottom: 22px;
            max-width: 760px;
        }
        /* caption di area utama dibatasi lebarnya supaya turun ke bawah, tidak memanjang ke samping */
        [data-testid="stMain"] [data-testid="stCaptionContainer"] { max-width: 760px; }

        /* ---------- Tombol, tab, slider ---------- */
        button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="stFormSubmitButton"] button {
            background: linear-gradient(90deg, #F2B134, #E8833A) !important;
            color: #3a2a00 !important; border: none !important; font-weight: 700 !important;
        }
        button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { filter: brightness(1.07); color: #3a2a00 !important; }
        button[kind="secondary"], [data-testid="stBaseButton-secondary"] { border-color: #b8c9d4 !important; color: var(--navy) !important; }
        button[kind="secondary"]:hover, [data-testid="stBaseButton-secondary"]:hover { border-color: var(--teal) !important; color: var(--teal) !important; }
        [data-baseweb="tab-highlight"] { background-color: var(--teal) !important; }
        [data-baseweb="tab"][aria-selected="true"] { color: var(--navy) !important; font-weight: 700; }
        div[role="slider"] { background-color: var(--teal) !important; }
        [data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:12px; padding:10px 14px; }
        [data-testid="stMetricValue"] { color: var(--navy); }

        /* ---------- Kartu & kotak ---------- */
        .hero-box {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 14px;
            padding: 50px 30px;
            text-align: center;
            margin-bottom: 24px;
        }
        .hero-box h2 { color: var(--navy); font-size: 1.5rem; margin-bottom: 8px; }
        .hero-box p {
            color: #475569;
            font-size: 0.95rem;
            max-width: 640px;
            margin: 0 auto;
        }

        .feature-card {
            background-color: #ffffff;
            border: 1px solid var(--line);
            border-top: 4px solid var(--teal);
            border-radius: 14px;
            padding: 26px 20px;
            text-align: center;
            height: 100%;
            transition: box-shadow 0.15s ease, transform 0.15s ease;
        }
        .feature-card:hover {
            box-shadow: 0 8px 20px rgba(11,60,93,0.14);
            transform: translateY(-2px);
            border-top-color: var(--amber);
        }
        .feature-card .icon { font-size: 1.8rem; margin-bottom: 10px; }
        .feature-card h3 { font-size: 1.05rem; color: var(--navy); margin-bottom: 6px; }
        .feature-card p { font-size: 0.85rem; color: #5b6b78; margin: 0; }

        .placeholder-box {
            background-color: #ffffff;
            border: 1px dashed #b8c9d4;
            border-radius: 14px;
            padding: 70px 30px;
            text-align: center;
            color: #8497a5;
            font-size: 0.95rem;
        }

        .section-box {
            background-color: #ffffff;
            border: 1px solid var(--line);
            border-left: 4px solid var(--teal);
            border-radius: 12px;
            padding: 16px 20px;
            color: #475569;
            font-size: 0.9rem;
            margin-bottom: 18px;
        }

        .legend-row {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 6px 0;
            font-size: 0.9rem;
            color: #334155;
        }
        .legend-swatch {
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border: 1px solid rgba(0,0,0,0.1);
            flex-shrink: 0;
        }
    </style>
    """, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = ""):
    """Header seragam: judul halaman + tombol User/Login di kanan atas."""
    col_l, col_r = st.columns([5, 1])
    with col_l:
        st.markdown(f'<div class="top-header"><h1>{title}</h1></div>', unsafe_allow_html=True)
    with col_r:
        st.write("")
        user = st.session_state.get("user")
        if user:
            with st.popover(f"👤 {user['username']}"):
                st.caption(user.get("email") or "")
                st.caption(f"Role: {user.get('role', 'user')}")
                if st.button("Logout", key=f"logout_{title}", width="stretch"):
                    import auth
                    auth.logout()
                    st.rerun()
        else:
            st.button("👤 User / Login", width='stretch', key=f"login_{title}")

    st.markdown('<div class="header-gap"></div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<p class="desc-text">{subtitle}</p>', unsafe_allow_html=True)


def placeholder_content(text: str = "Konten modul ini masih dalam pengembangan."):
    """Kotak placeholder untuk halaman yang belum diisi kontennya."""
    st.markdown(f'<div class="placeholder-box">{text}</div>', unsafe_allow_html=True)


def confusion_matrix_png(cm, classes, title="Confusion Matrix"):
    """Render confusion matrix jadi heatmap PNG (bytes), berisi jumlah dan persentase per baris (aktual)."""
    import io
    import numpy as np
    import matplotlib.pyplot as plt

    cm = np.asarray(cm)
    row_sum = cm.sum(axis=1, keepdims=True)
    pct = np.divide(cm, row_sum, out=np.zeros(cm.shape, dtype=float), where=row_sum != 0) * 100

    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(classes)))
    ax.set_yticks(range(len(classes)))
    ax.set_xticklabels(classes, rotation=20, ha="right")
    ax.set_yticklabels(classes)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Aktual")
    ax.set_title(title)

    thresh = cm.max() / 2 if cm.max() > 0 else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, f"{cm[i, j]:,}\n({pct[i, j]:.1f}%)",
                ha="center", va="center", fontsize=9,
                color="white" if cm[i, j] > thresh else "black",
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    return buf.getvalue()


def metrik_per_kecamatan(y_true, y_pred, kecamatan):
    """Tabel accuracy/precision/recall/F1 (macro) per kecamatan. Return DataFrame."""
    import numpy as np
    import pandas as pd
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    kec = np.asarray(kecamatan).astype(str)
    baris = []
    for k in sorted(set(kec)):
        m = kec == k
        baris.append({
            "Kecamatan": k,
            "Jumlah Data": int(m.sum()),
            "Accuracy": round(float(accuracy_score(y_true[m], y_pred[m])), 4),
            "Precision": round(float(precision_score(y_true[m], y_pred[m], average="macro", zero_division=0)), 4),
            "Recall": round(float(recall_score(y_true[m], y_pred[m], average="macro", zero_division=0)), 4),
            "F1-score": round(float(f1_score(y_true[m], y_pred[m], average="macro", zero_division=0)), 4),
        })
    return pd.DataFrame(baris)