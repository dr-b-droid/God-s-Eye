"""
desktop.py — Point d'entrée GOD'S EYE (application de bureau)
Lance Flask dans un thread daemon puis ouvre une fenêtre PyWebView.
"""
import threading
import time
import sys
import webview

from api            import create_app
from core.config    import MODELS_DIR, THREATS_DIR, CAMERAS_FILE, THREAT_REGISTRY
from core.model_loader import preload_all

# ── Configuration de la fenêtre ────────────────────────────────────────────
WINDOW_TITLE  = "GOD'S EYE — Multi-Threat Surveillance"
WINDOW_WIDTH  = 1280
WINDOW_HEIGHT = 800
FLASK_PORT    = 5000
FLASK_HOST    = '127.0.0.1'   # local uniquement, pas exposé sur le réseau


# ── Démarrage Flask ────────────────────────────────────────────────────────
def _start_flask():
    """Lance le serveur Flask dans un thread daemon."""
    app = create_app()
    app.run(
        host=FLASK_HOST,
        port=FLASK_PORT,
        debug=False,
        threaded=True,
        use_reloader=False,   # IMPORTANT : désactive le reloader en mode desktop
    )


def _wait_for_flask(timeout: int = 15) -> bool:
    """
    Attend que Flask soit prêt à répondre.
    Retourne True si prêt, False si timeout dépassé.
    """
    import urllib.request
    url = f'http://{FLASK_HOST}:{FLASK_PORT}/'
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.2)
    return False


# ── Banner console ─────────────────────────────────────────────────────────
def _banner():
    print("\n" + "=" * 60)
    print("  GOD'S EYE — APPLICATION DE BUREAU")
    print("=" * 60)
    print(f"  Modèles  : {MODELS_DIR.resolve()}/")
    print(f"  Menaces  : {THREATS_DIR.resolve()}/")
    print(f"  Caméras  : {CAMERAS_FILE.resolve()}")
    for t_type, cfg in THREAT_REGISTRY.items():
        print(f"  [{t_type.upper():10s}] {cfg['model_file']}")
    print(f"  Serveur  : http://{FLASK_HOST}:{FLASK_PORT}")
    print("=" * 60 + "\n")


# ── Point d'entrée ─────────────────────────────────────────────────────────
if __name__ == '__main__':
    _banner()

    # 1. Pré-chargement des modèles YOLO en arrière-plan
    threading.Thread(target=preload_all, daemon=True).start()

    # 2. Démarrage de Flask en arrière-plan
    flask_thread = threading.Thread(target=_start_flask, daemon=True)
    flask_thread.start()

    # 3. Attente que Flask soit prêt
    print("[DESKTOP] Démarrage du serveur Flask...")
    if not _wait_for_flask():
        print("[ERREUR] Flask n'a pas démarré dans les temps. Abandon.")
        sys.exit(1)
    print("[DESKTOP] Serveur prêt. Ouverture de la fenêtre...")

    # 4. Ouverture de la fenêtre PyWebView
    window = webview.create_window(
        title=WINDOW_TITLE,
        url=f'http://{FLASK_HOST}:{FLASK_PORT}/',
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        min_size=(900, 600),
        resizable=True,
        fullscreen=False,
        background_color='#070b10',   # même couleur que --bg dans style.css
    )

    # 5. Lancement de la boucle PyWebView (bloquant jusqu'à fermeture)
    webview.start(debug=False)

    print("[DESKTOP] Fenêtre fermée. Arrêt de l'application.")
    sys.exit(0)