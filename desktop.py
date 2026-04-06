"""
desktop.py — Point d'entrée GOD'S EYE
Splash immédiat (PyQt5 HTML), puis chargements lourds en parallèle.
"""

# ── UNIQUEMENT des imports ultra-légers ici ───────────────────────────────────
import sys
import threading
import time

# ── 1. Splash IMMÉDIATEMENT ────────────────────────────────────────────────────
from splash import SplashScreen

splash = SplashScreen()
splash.show_async()          # fenêtre visible en < 300 ms

# ── 2. Imports lourds APRÈS que le splash est affiché ─────────────────────────
def _load_and_start():
    # Flask
    splash.set_status('Chargement des modules Flask…', 0.10)
    from api import create_app

    # OpenCV + YOLO
    splash.set_status('Chargement OpenCV & YOLO…', 0.25)
    from core.config       import MODELS_DIR, THREATS_DIR, CAMERAS_FILE, THREAT_REGISTRY
    from core.model_loader import preload_all

    # Pré-chargement des modèles en parallèle
    splash.set_status('Chargement des modèles de détection…', 0.40)
    model_done = threading.Event()
    def _load_models():
        preload_all()
        model_done.set()
    threading.Thread(target=_load_models, daemon=True).start()

    # Démarrage Flask
    splash.set_status('Démarrage du serveur Flask…', 0.60)
    app = create_app()
    def _run_flask():
        app.run(host='127.0.0.1', port=5000,
                debug=False, threaded=True, use_reloader=False)
    threading.Thread(target=_run_flask, daemon=True).start()

    # Attente Flask prêt
    splash.set_status('Initialisation du serveur…', 0.72)
    import urllib.request
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            urllib.request.urlopen('http://127.0.0.1:5000/', timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    else:
        splash.set_status('Erreur : serveur inaccessible.', 1.0)
        time.sleep(3)
        splash.close()
        sys.exit(1)

    # Attente modèles
    splash.set_status('Finalisation des modèles…', 0.88)
    model_done.wait(timeout=60)

    # Prêt !
    splash.set_status("Prêt !  Ouverture de l'interface…", 1.0)
    time.sleep(0.6)

    _state['ready'] = True
    splash.close()


_state = {'ready': False}

# ── 3. Lancer le chargement en parallèle ──────────────────────────────────────
threading.Thread(target=_load_and_start, daemon=True).start()

# ── 4. Attendre fin splash (thread principal libre) ───────────────────────────
while splash._ready.is_set() and (not _state['ready']):
    # Attend que le thread de chargement ait fini et fermé le splash
    time.sleep(0.1)

# Petite sécurité : attendre que QApplication soit bien terminée
time.sleep(0.3)

if not _state.get('ready'):
    sys.exit(0)

# ── 5. Lancer PyWebView (thread principal) ─────────────────────────────────────
import webview

window = webview.create_window(
    title="GOD'S EYE — Multi-Threat Surveillance",
    url='http://127.0.0.1:5000/',
    width=1280, height=800,
    min_size=(900, 600),
    resizable=True,
    background_color='#070b10',
)
webview.start(debug=False)
sys.exit(0)
