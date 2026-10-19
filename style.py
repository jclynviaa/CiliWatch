import matplotlib
matplotlib.use("Agg")  # backend non-GUI — mencegah proses nyangkut saat app dihentikan

import streamlit as st


def inject_css():
    """CSS global yang dipakai di semua halaman. Panggil sekali di app.py."""
    st.markdown("""
    <style>
        .stApp { background-color: #f5f6f8; }
        section[data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #e5e7eb;
        }
        section[data-testid="stSidebar"] > div { padding-top: 1rem; }

        .sidebar-logo {
            background-color: #f0f2f5;
            border: 1px solid #d9dce1;
            border-radius: 10px;
            padding: 18px 10px;
            text-align: center;
            font-weight: 600;
            color: #374151;
            margin-bottom: 10px;
            font-size: 0.85rem;
        }

        .top-header {
            background-color: #ffffff;
            border-radius: 12px;
            padding: 18px 24px;
            margin-bottom: 6px;
            border: 1px solid #e5e7eb;
        }
        .top-header h1 {
            font-size: 1.4rem;
            margin: 0;
            color: #111827;
        }

        .desc-text {
            color: #6b7280;
            font-size: 0.95rem;
            margin-bottom: 22px;
        }

        .hero-box {
            background: linear-gradient(135deg, #eef4ff 0%, #f7faff 100%);
            border: 1px solid #dbeafe;
            border-radius: 14px;
            padding: 50px 30px;
            text-align: center;
            margin-bottom: 24px;
        }
        .hero-box h2 { color: #1e3a8a; font-size: 1.5rem; margin-bottom: 8px; }
        .hero-box p {
            color: #4b5563;
            font-size: 0.95rem;
            max-width: 640px;
            margin: 0 auto;
        }

        .feature-card {
            background-color: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 14px;
            padding: 26px 20px;
            text-align: center;
            height: 100%;
            transition: box-shadow 0.15s ease, transform 0.15s ease;
        }
        .feature-card:hover {
            box-shadow: 0 6px 18px rgba(0,0,0,0.06);
            transform: translateY(-2px);
        }
        .feature-card .icon { font-size: 1.8rem; margin-bottom: 10px; }
        .feature-card h3 { font-size: 1.05rem; color: #111827; margin-bottom: 6px; }
        .feature-card p { font-size: 0.85rem; color: #6b7280; margin: 0; }

        .placeholder-box {
            background-color: #ffffff;
            border: 1px dashed #d1d5db;
            border-radius: 14px;
            padding: 70px 30px;
            text-align: center;
            color: #9ca3af;
            font-size: 0.95rem;
        }

        .section-box {
            background-color: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 12px;
            padding: 16px 20px;
            color: #4b5563;
            font-size: 0.9rem;
            margin-bottom: 18px;
        }

        .legend-row {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 6px 0;
            font-size: 0.9rem;
            color: #374151;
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
                if st.button("Logout", key=f"logout_{title}", width="stretch"):
                    import auth
                    auth.logout()
                    st.rerun()
        else:
            st.button("👤 User / Login", width='stretch', key=f"login_{title}")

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