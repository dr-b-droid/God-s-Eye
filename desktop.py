"""
desktop.py — Point d'entrée SMART EYE
Splash immédiat (PyQt5 HTML), puis chargements lourds en parallèle.
"""

# ── UNIQUEMENT des imports ultra-légers ici ───────────────────────────────────
import sys
import threading
import time
from pathlib import Path


def _asset_dir() -> Path:
    """Retourne le dossier racine des assets (dev ou exe PyInstaller)."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).parent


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
    time.sleep(0.1)

time.sleep(0.3)

if not _state.get('ready'):
    sys.exit(0)

# ── 5. Lancer PyWebView (thread principal) ─────────────────────────────────────
import webview

# Résolution de l'icône pour la fenêtre native Windows
icon_path = _asset_dir() / 'GodsEye.ico'
icon_str  = str(icon_path) if icon_path.exists() else None

window = webview.create_window(
    title="SMART EYE — Multi-Threat Surveillance",
    url='http://127.0.0.1:5000/',
    width=1280, height=800,
    min_size=(900, 600),
    resizable=True,
    background_color='#070b10',
)

# Injection de l'icône via WinAPI après création de la fenêtre (Windows uniquement)
def _set_win32_icon():
    """Applique GodsEye.ico à la fenêtre WebView via ctypes (Windows)."""
    if not icon_str:
        return
    try:
        import ctypes
        import ctypes.wintypes as wt

        WM_SETICON   = 0x0080
        ICON_SMALL   = 0
        ICON_BIG     = 1
        IMAGE_ICON   = 1
        LR_LOADFROMFILE = 0x00000010

        LoadImage  = ctypes.windll.user32.LoadImageW
        SendMessage = ctypes.windll.user32.SendMessageW
        FindWindow = ctypes.windll.user32.FindWindowW

        hicon = LoadImage(None, icon_str, IMAGE_ICON, 0, 0, LR_LOADFROMFILE)
        if not hicon:
            return

        # Cherche la fenêtre WebView par son titre
        hwnd = FindWindow(None, "SMART EYE — Multi-Threat Surveillance")
        if hwnd:
            SendMessage(hwnd, WM_SETICON, ICON_SMALL, hicon)
            SendMessage(hwnd, WM_SETICON, ICON_BIG,   hicon)
    except Exception:
        pass  # Non-bloquant sur plateformes non-Windows

webview.start(debug=False, func=_set_win32_icon)
sys.exit(0)