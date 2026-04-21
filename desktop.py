"""
desktop.py — Point d'entrée SMART EYE
Splash immédiat (PyQt5 HTML), puis chargements lourds en parallèle.

CORRECTIFS :
  - Utilise os._exit() pour forcer la sortie du process entier en cas d'erreur
    (sys.exit() dans un thread daemon ne tue que ce thread → boucle infinie)
  - _state['error'] permet au thread principal de sortir proprement
"""

import sys
import os
import threading
import time
from pathlib import Path


def _asset_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).parent


# ── 1. Splash IMMÉDIATEMENT ────────────────────────────────────────────────────
from splash import SplashScreen

splash = SplashScreen()
splash.show_async()

# ── 2. Imports lourds APRÈS affichage du splash ────────────────────────────────
_state = {'ready': False, 'error': False}


def _load_and_start():
    try:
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
            try:
                preload_all()
            except Exception as exc:
                print(f"[WARN] Erreur chargement modèles : {exc}")
            finally:
                model_done.set()

        threading.Thread(target=_load_models, daemon=True).start()

        # Démarrage Flask
        splash.set_status('Démarrage du serveur Flask…', 0.60)
        app = create_app()

        def _run_flask():
            try:
                app.run(host='127.0.0.1', port=5000,
                        debug=False, threaded=True, use_reloader=False)
            except Exception as exc:
                print(f"[FLASK] Erreur : {exc}")

        threading.Thread(target=_run_flask, daemon=True).start()

        # Attente Flask prêt
        splash.set_status('Initialisation du serveur…', 0.72)
        import urllib.request
        deadline = time.time() + 30
        flask_ok = False
        while time.time() < deadline:
            try:
                urllib.request.urlopen('http://127.0.0.1:5000/', timeout=1)
                flask_ok = True
                break
            except Exception:
                time.sleep(0.2)

        if not flask_ok:
            splash.set_status('Erreur : serveur Flask inaccessible.', 1.0)
            time.sleep(3)
            splash.close()
            time.sleep(0.5)
            _state['error'] = True
            os._exit(1)          # ← force la sortie du process entier
            return

        # Attente modèles (60 s max — on continue même si timeout)
        splash.set_status('Finalisation des modèles…', 0.88)
        model_done.wait(timeout=60)

        # Prêt !
        splash.set_status("Prêt !  Ouverture de l'interface…", 1.0)
        time.sleep(0.6)
        _state['ready'] = True
        splash.close()

    except Exception as exc:
        print(f"[DESKTOP] Erreur critique au démarrage : {exc}")
        try:
            splash.set_status(f'Erreur : {exc}', 1.0)
            time.sleep(3)
            splash.close()
        except Exception:
            pass
        time.sleep(0.5)
        _state['error'] = True
        os._exit(1)


# ── 3. Lancer le chargement en parallèle ──────────────────────────────────────
threading.Thread(target=_load_and_start, daemon=True).start()

# ── 4. Attendre fin splash (thread principal) ──────────────────────────────────
# On attend l'etat "ready" ou "error" sans dependre uniquement de splash._ready.
# Cela evite une sortie prematuree si le thread Qt met un peu de temps.
startup_deadline = time.time() + 120
while not _state['ready'] and not _state['error']:
    if time.time() > startup_deadline:
        _state['error'] = True
        break
    time.sleep(0.1)

time.sleep(0.3)

if not _state.get('ready'):
    print("[DESKTOP] Echec initialisation: application non prete.")
    sys.exit(1)

# ── 5. Lancer PyWebView (thread principal) ─────────────────────────────────────
import webview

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


def _set_win32_icon():
    if not icon_str:
        return
    try:
        import ctypes

        WM_SETICON      = 0x0080
        ICON_SMALL      = 0
        ICON_BIG        = 1
        IMAGE_ICON      = 1
        LR_LOADFROMFILE = 0x00000010

        LoadImage   = ctypes.windll.user32.LoadImageW
        SendMessage = ctypes.windll.user32.SendMessageW
        FindWindow  = ctypes.windll.user32.FindWindowW

        hicon = LoadImage(None, icon_str, IMAGE_ICON, 0, 0, LR_LOADFROMFILE)
        if not hicon:
            return
        hwnd = FindWindow(None, "SMART EYE — Multi-Threat Surveillance")
        if hwnd:
            SendMessage(hwnd, WM_SETICON, ICON_SMALL, hicon)
            SendMessage(hwnd, WM_SETICON, ICON_BIG,   hicon)
    except Exception:
        pass


webview.start(debug=False, func=_set_win32_icon)
sys.exit(0)