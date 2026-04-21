"""
splash.py — Splash screen moderne SMART EYE
PyQt5 + QWebEngineView : HTML/CSS complet, animations fluides 60fps.
Icone GodsEye sur la barre des taches / ALT+TAB.
"""
import sys
import base64
import threading
from pathlib import Path

from PyQt5.QtWidgets  import QApplication
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtCore     import Qt, pyqtSignal, QObject
from PyQt5.QtGui      import QColor, QIcon


# ── Résolution des assets (dev + exe PyInstaller) ────────────────────────────
def _asset_dir() -> Path:
    """Retourne le dossier racine des assets selon le contexte d'exécution."""
    if getattr(sys, 'frozen', False):
        # Exécutable PyInstaller : assets copiés à coté du .exe
        return Path(sys.executable).parent
    # Mode développement : dossier du script
    return Path(__file__).parent


def _find_asset(*relative_paths: str) -> Path | None:
    """Cherche un fichier dans plusieurs emplacements possibles."""
    base = _asset_dir()
    for rel in relative_paths:
        p = base / rel
        if p.exists():
            return p
    return None


# ── Template HTML embarqué ────────────────────────────────────────────────────
_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin:0; padding:0; box-sizing:border-box; }

  body {
    width:860px; height:540px;
    background:radial-gradient(circle at 20% 10%, #0f1b2b 0%, #060d17 42%, #03060d 100%);
    font-family:'Segoe UI', 'Inter', Arial, sans-serif;
    overflow:hidden;
    display:flex; align-items:center; justify-content:center;
  }

  /* ── Conteneur principal (sans bordure) ── */
  .card-wrap {
    position:relative;
    padding:0; border-radius:22px;
    background:transparent;
    width:820px; height:500px;
    box-shadow:0 32px 100px rgba(1, 8, 16, 0.75);
  }

  .card {
    background:linear-gradient(155deg, rgba(4, 10, 18, 0.99), rgba(2, 6, 12, 0.99));
    border-radius:21px;
    width:100%; height:100%;
    display:flex; flex-direction:column;
    align-items:center; justify-content:center;
    position:relative; overflow:hidden;
    gap:0;
  }

  /* Scanlines CRT */
  .card::before {
    content:''; position:absolute; inset:0;
    background:repeating-linear-gradient(
      0deg, transparent, transparent 2px,
      rgba(0,0,0,0.03) 2px, rgba(0,0,0,0.03) 4px
    );
    pointer-events:none; z-index:1;
  }

  .logo-watermark {
    position:absolute;
    inset:0;
    display:flex;
    align-items:center;
    justify-content:center;
    z-index:1;
    pointer-events:none;
  }
  .logo-bg {
    width:760px; height:760px;
    object-fit:contain;
    opacity:0.12;
    filter:grayscale(1) brightness(1.22) contrast(0.9);
    transform:translateY(-2px);
  }

  .version {
    font-size:12px; color:#9db4ce; z-index:2;
  }

  /* ── Barre de progression ── */
  .prog-wrap {
    position:absolute;
    bottom:40px; left:72px; right:72px;
    z-index:4;
  }
  .prog-track {
    width:100%; height:7px;
    background:rgba(20,37,57,0.82);
    border-radius:6px; overflow:hidden;
    border:1px solid rgba(93,181,222,0.20);
  }
  .prog-fill {
    height:100%; width:0%;
    background:linear-gradient(90deg,#0ea5e9,#38bdf8,#7dd3fc);
    background-size:200% 100%;
    border-radius:6px;
    transition:width 0.5s cubic-bezier(0.4,0,0.2,1);
    box-shadow:0 0 14px rgba(93,181,222,0.58);
    animation:barShimmer 1.5s linear infinite;
  }
  @keyframes barShimmer {
    0%   { background-position:200% 0; }
    100% { background-position:-200% 0; }
  }
  .prog-fill.done {
    background:linear-gradient(90deg,#16a34a,#4ade80,#86efac);
    box-shadow:0 0 10px rgba(74,222,128,0.7);
  }

  /* Statut */
  .status {
    position:absolute;
    bottom:16px; left:0; right:0;
    text-align:center;
    font-size:13px; color:#b2c5d8;
    letter-spacing:0.07em; z-index:3;
  }

  /* JetBrains-like: design sobre, sans particules animées */
</style>
</head>
<body>
<div class="card-wrap">
  <div class="card">
    <div class="logo-watermark">
      <img class="logo-bg" src="data:image/png;base64,LOGO_PLACEHOLDER" alt="">
    </div>


    <!-- Barre + statut -->
    <div class="prog-wrap">
      <div class="prog-track">
        <div class="prog-fill" id="bar"></div>
      </div>
      <div class="status" id="status">Initialisation…</div>
    </div>
  </div>
</div>

<script>
// Appelé depuis Python via runJavaScript
function setProgress(pct, text) {
  const bar = document.getElementById('bar');
  bar.style.width = pct + '%';
  if (pct >= 100) bar.classList.add('done');
  if (text) document.getElementById('status').textContent = text;
}
</script>
</body>
</html>"""


class _Bridge(QObject):
    """Signaux thread-safe pour piloter le WebView depuis d'autres threads."""
    sig_js    = pyqtSignal(str)
    sig_close = pyqtSignal()


class SplashScreen:
    W, H = 860, 540

    def __init__(self):
        self._app    = None
        self._view   = None
        self._bridge = None
        self._ready  = threading.Event()

    # ── API publique ───────────────────────────────────────────────────────────

    def show_async(self):
        """Ouvre le splash dans un thread dédié — retourne dès que visible."""
        t = threading.Thread(target=self._run_qt, daemon=True)
        t.start()
        self._ready.wait(timeout=6)

    def set_status(self, text: str, progress: float = 0.0):
        """Met à jour statut + barre depuis n'importe quel thread."""
        pct = int(min(100, max(0, progress * 100)))
        if self._bridge:
            self._bridge.sig_js.emit(f"setProgress({pct}, {repr(text)});")

    def close(self):
        """Ferme proprement le splash."""
        if self._bridge:
            self._bridge.sig_close.emit()

    # ── Qt thread ─────────────────────────────────────────────────────────────

    def _run_qt(self):
        self._app = QApplication.instance() or QApplication(sys.argv)

        # ── Icone GodsEye sur la barre des taches & ALT+TAB ──────────────────
        icon = self._load_app_icon()
        if icon:
            self._app.setWindowIcon(icon)

        self._bridge = _Bridge()
        self._bridge.sig_js.connect(self._exec_js,    Qt.QueuedConnection)
        self._bridge.sig_close.connect(self._app.quit, Qt.QueuedConnection)

        self._view = QWebEngineView()
        self._view.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self._view.setFixedSize(self.W, self.H)
        self._view.page().setBackgroundColor(QColor(7, 11, 16))
        self._view.setWindowTitle("SMART EYE")
        if icon:
            self._view.setWindowIcon(icon)

        # Injecter le logo en base64
        html = _HTML.replace('LOGO_PLACEHOLDER', self._load_logo_b64())
        self._view.setHtml(html)

        # Centrer à l'écran
        screen = self._app.primaryScreen().geometry()
        self._view.move(
            (screen.width()  - self.W) // 2,
            (screen.height() - self.H) // 2,
        )
        self._view.show()
        self._ready.set()
        self._app.exec_()

    def _exec_js(self, js: str):
        if self._view:
            self._view.page().runJavaScript(js)

    # ── Icone application ─────────────────────────────────────────────────────

    @staticmethod
    def _load_app_icon() -> QIcon | None:
        """Charge GodsEye.ico depuis les emplacements possibles."""
        p = _find_asset('GodsEye.ico', 'static/GodsEye.ico')
        if p:
            return QIcon(str(p))
        return None

    # ── Logo splash (PNG base64) ───────────────────────────────────────────────

    @staticmethod
    def _load_logo_b64() -> str:
        """Charge logo.png et le retourne en base64 pour l'HTML."""
        p = _find_asset('static/logo.png', 'logo.png')
        if p:
            return base64.b64encode(p.read_bytes()).decode()
        return ''