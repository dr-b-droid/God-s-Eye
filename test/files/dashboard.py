"""
dashboard.py — Dashboard Streamlit temps réel
Lance avec : streamlit run dashboard.py
"""

import streamlit as st
import json
import os
import time
from datetime import datetime
from PIL import Image
import pandas as pd

import config as cfg

# ──────────────────────────────────────────────
#  CONFIG PAGE
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="Surveillance Avancée",
    page_icon="🎥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────
#  CSS PERSONNALISE
# ──────────────────────────────────────────────
st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .alert-card {
        padding: 10px 14px;
        border-radius: 8px;
        margin-bottom: 8px;
        font-size: 14px;
        font-weight: 500;
    }
    .alert-FEU       { background:#3d0a0a; border-left:4px solid #ff2222; color:#ffaaaa; }
    .alert-FUMEE     { background:#1e1e1e; border-left:4px solid #aaaaaa; color:#cccccc; }
    .alert-BAGARRE   { background:#2d0d2d; border-left:4px solid #cc00cc; color:#ffaaff; }
    .alert-INTRUSION { background:#1a1a00; border-left:4px solid #ffaa00; color:#ffdd88; }
    .alert-CHUTE     { background:#0a0a3d; border-left:4px solid #4444ff; color:#aaaaff; }
    .stat-box {
        background:#1e1e2e; border-radius:10px; padding:16px;
        text-align:center; border:1px solid #333;
    }
    .stat-value { font-size:2.4rem; font-weight:700; }
    .stat-label { font-size:0.8rem; color:#888; margin-top:4px; }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────
#  UTILITAIRES
# ──────────────────────────────────────────────
ICONS = {
    "FEU"      : "🔥",
    "FUMEE"    : "💨",
    "BAGARRE"  : "👊",
    "INTRUSION": "🚫",
    "CHUTE"    : "🆘",
}
PRIORITY_LABEL = {1:"CRITIQUE", 2:"ELEVEE", 3:"MOYENNE", 4:"FAIBLE"}
PRIORITY_COLOR = {1:"#ff2222", 2:"#ff8800", 3:"#ffcc00", 4:"#44cc44"}


def load_alerts():
    if not os.path.exists(cfg.ALERTS_FILE):
        return []
    try:
        with open(cfg.ALERTS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def load_live_frame():
    if os.path.exists(cfg.LIVE_FRAME_PATH):
        try:
            return Image.open(cfg.LIVE_FRAME_PATH)
        except Exception:
            pass
    return None


def alert_card(a):
    t = a["type"]
    icon = ICONS.get(t, "️")
    st.markdown(f"""
    <div class="alert-card alert-{t}">
        {icon} <strong>{t}</strong> — {a['timestamp']}<br>
        <span style="font-weight:400;font-size:13px">{a['detail']}</span>
    </div>""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
#  SIDEBAR
# ──────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Contrôle")
    refresh_rate = st.slider("Rafraîchissement (s)", 1, 10, 2)

    st.divider()
    st.markdown("### 🎯 Filtres alertes")
    show_types = st.multiselect(
        "Types à afficher",
        ["FEU", "FUMEE", "BAGARRE", "INTRUSION", "CHUTE"],
        default=["FEU", "FUMEE", "BAGARRE", "INTRUSION", "CHUTE"],
    )

    st.divider()
    st.markdown("### 📡 Statut moteur")
    engine_running = os.path.exists(cfg.LIVE_FRAME_PATH)
    frame_age = (time.time() - os.path.getmtime(cfg.LIVE_FRAME_PATH)
                 if engine_running else 999)
    if frame_age < 5:
        st.success("🟢 Moteur actif")
    else:
        st.error("🔴 Moteur arrêté / en attente")
        st.caption("Lancez : `python engine.py`")

    st.divider()
    if st.button("🗑️ Effacer toutes les alertes"):
        if os.path.exists(cfg.ALERTS_FILE):
            os.remove(cfg.ALERTS_FILE)
        st.rerun()


# ──────────────────────────────────────────────
#  CONTENU PRINCIPAL
# ──────────────────────────────────────────────
st.title("🎥 Dashboard Surveillance Avancée")
st.caption(f"Dernière mise à jour : {datetime.now().strftime('%H:%M:%S')}")

alerts = load_alerts()
filtered = [a for a in alerts if a["type"] in show_types]

# ─ KPIs
col1, col2, col3, col4, col5 = st.columns(5)
type_counts = {}
for a in alerts:
    type_counts[a["type"]] = type_counts.get(a["type"], 0) + 1

for col, (atype, icon) in zip(
        [col1, col2, col3, col4, col5],
        [("FEU","🔥"), ("FUMEE","💨"), ("BAGARRE","👊"),
         ("INTRUSION","🚫"), ("CHUTE","🆘")]):
    with col:
        count = type_counts.get(atype, 0)
        color = "#ff4444" if count > 0 else "#44aa44"
        st.markdown(f"""
        <div class="stat-box">
            <div class="stat-value" style="color:{color}">{count}</div>
            <div class="stat-label">{icon} {atype}</div>
        </div>""", unsafe_allow_html=True)

st.divider()

# ─ Colonnes principales
left, right = st.columns([3, 2])

with left:
    st.subheader("📡 Flux vidéo en direct")
    frame_placeholder = st.empty()
    img = load_live_frame()
    if img:
        frame_placeholder.image(img, use_container_width=True)
    else:
        frame_placeholder.info("En attente du flux vidéo...\nLancez `python engine.py`")

    # Timeline des alertes (graphique)
    if filtered:
        st.subheader("📊 Historique des alertes")
        df = pd.DataFrame(filtered)
        df["heure"] = pd.to_datetime(df["timestamp"]).dt.strftime("%H:%M")
        chart_data = df.groupby(["heure","type"]).size().reset_index(name="count")

        # Pivot pour bar chart
        pivot = chart_data.pivot(index="heure", columns="type", values="count").fillna(0)
        st.bar_chart(pivot, color=["#ff4444","#aaaaaa","#cc44cc","#ff8800","#4444ff"][:len(pivot.columns)])

with right:
    st.subheader(f"🚨 Alertes récentes ({len(filtered)})")

    # Dernières alertes critiques d'abord
    sorted_alerts = sorted(filtered, key=lambda x: (x.get("priority",9),), reverse=False)
    latest = sorted_alerts[-30:][::-1]  # 30 dernières, plus récentes en premier

    if not latest:
        st.info("Aucune alerte pour le moment.")
    else:
        for a in latest:
            alert_card(a)
            # Snapshot si disponible
            if a.get("snapshot") and os.path.exists(a["snapshot"]):
                with st.expander("📷 Voir snapshot"):
                    try:
                        st.image(a["snapshot"], use_container_width=True)
                    except Exception:
                        pass

# ──────────────────────────────────────────────
#  TABLEAU COMPLET
# ──────────────────────────────────────────────
if filtered:
    with st.expander("📋 Tableau complet des alertes"):
        df_display = pd.DataFrame(filtered)[["timestamp","type","detail","priority"]]
        df_display["priorité"] = df_display["priority"].map(
            lambda p: PRIORITY_LABEL.get(p, str(p)))
        df_display = df_display.drop(columns=["priority"])
        df_display = df_display.sort_values("timestamp", ascending=False)
        st.dataframe(df_display, use_container_width=True, hide_index=True)

# ──────────────────────────────────────────────
#  AUTO-REFRESH
# ──────────────────────────────────────────────
time.sleep(refresh_rate)
st.rerun()
