"""
splash.py — Splash screen moderne SMART EYE
PyQt5 + QWebEngineView : HTML/CSS complet, animations fluides 60fps.
Icône GodsEye sur la barre des tâches / ALT+TAB.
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
        # Exécutable PyInstaller : assets copiés à côté du .exe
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
    width:520px; height:320px;
    background:#070b10;
    font-family:'Courier New', monospace;
    overflow:hidden;
    display:flex; align-items:center; justify-content:center;
  }

  /* ── Bordure gradient animée ── */
  .card-wrap {
    position:relative;
    padding:1px; border-radius:14px;
    background: linear-gradient(135deg,#38bdf8,#0d2a3a,#1e3a5f,#38bdf8);
    background-size:400% 400%;
    animation:gradShift 4s ease infinite;
    width:500px; height:300px;
  }
  @keyframes gradShift {
    0%   { background-position:0% 50%; }
    50%  { background-position:100% 50%; }
    100% { background-position:0% 50%; }
  }

  .card {
    background:#070b10;
    border-radius:13px;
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
      rgba(0,0,0,0.06) 2px, rgba(0,0,0,0.06) 4px
    );
    pointer-events:none; z-index:1;
  }

  /* Glow radial fond */
  .bg-glow {
    position:absolute; top:-20px; left:50%;
    transform:translateX(-50%);
    width:280px; height:140px;
    background:radial-gradient(ellipse, rgba(56,189,248,0.08), transparent 70%);
    pointer-events:none; z-index:0;
  }

  /* Coins tech */
  .corner {
    position:absolute; width:18px; height:18px;
    border-color:#38bdf8; border-style:solid; opacity:0.55;
    z-index:5;
  }
  .tl { top:8px; left:8px; border-width:1px 0 0 1px; }
  .tr { top:8px; right:8px; border-width:1px 1px 0 0; }
  .bl { bottom:8px; left:8px; border-width:0 0 1px 1px; }
  .br { bottom:8px; right:8px; border-width:0 1px 1px 0; }

  /* ── Zone logo + anneaux ── */
  .logo-zone {
    position:relative;
    width:130px; height:130px;
    display:flex; align-items:center; justify-content:center;
    margin-bottom:8px; z-index:2;
  }

  /* Anneaux rotatifs */
  .ring {
    position:absolute; border-radius:50%;
    border:1px solid transparent;
  }
  .r1 {
    width:112px; height:112px;
    border-top-color:#38bdf8; border-right-color:#38bdf8;
    animation:spin 1.8s linear infinite;
    filter:drop-shadow(0 0 3px rgba(56,189,248,0.7));
  }
  .r2 {
    width:126px; height:126px;
    border-bottom-color:rgba(56,189,248,0.45);
    border-left-color:rgba(56,189,248,0.45);
    animation:spin 2.8s linear infinite reverse;
  }
  .r3 {
    width:142px; height:142px;
    border-top-color:rgba(56,189,248,0.18);
    border-right-color:rgba(56,189,248,0.18);
    animation:spin 4.2s linear infinite;
  }
  @keyframes spin { to { transform:rotate(360deg); } }

  /* Points lumineux sur l'anneau r1 */
  .dot {
    position:absolute; width:6px; height:6px;
    background:#38bdf8; border-radius:50%;
    box-shadow:0 0 8px 2px rgba(56,189,248,0.9);
    z-index:3;
  }
  .d1 { top:-3px; left:calc(50% - 3px); }
  .d2 { right:-3px; top:calc(50% - 3px); }
  .d3 { bottom:-3px; left:calc(50% - 3px); }
  .d4 { left:-3px; top:calc(50% - 3px); }

  /* Logo image */
  .logo-img {
    width:88px; height:88px;
    object-fit:contain; border-radius:50%;
    filter:drop-shadow(0 0 14px rgba(56,189,248,0.65));
    animation:glow 3s ease-in-out infinite;
    position:relative; z-index:4;
  }
  @keyframes glow {
    0%,100% { filter:drop-shadow(0 0 10px rgba(56,189,248,0.5)); }
    50%      { filter:drop-shadow(0 0 26px rgba(56,189,248,0.95)); }
  }

  /* ── Textes ── */
  .title {
    font-size:19px; font-weight:bold;
    color:#e4ecf5; letter-spacing:0.16em;
    z-index:2;
    text-shadow:0 0 20px rgba(56,189,248,0.3);
  }
  .subtitle {
    font-size:7.5px; color:#3d5068;
    letter-spacing:0.24em; margin-top:4px; z-index:2;
  }
  .sep {
    width:180px; height:1px; margin:10px 0 5px;
    background:linear-gradient(to right, transparent, #3d5068, transparent);
    z-index:2;
  }
  .version {
    font-size:9px; color:#7e95af; z-index:2;
  }

  /* ── Barre de progression ── */
  .prog-wrap {
    position:absolute;
    bottom:30px; left:36px; right:36px;
    z-index:3;
  }
  .prog-track {
    width:100%; height:3px;
    background:rgba(13,42,58,0.8);
    border-radius:2px; overflow:hidden;
  }
  .prog-fill {
    height:100%; width:0%;
    background:linear-gradient(90deg,#0ea5e9,#38bdf8,#7dd3fc);
    background-size:200% 100%;
    border-radius:2px;
    transition:width 0.5s cubic-bezier(0.4,0,0.2,1);
    box-shadow:0 0 10px rgba(56,189,248,0.7);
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
    bottom:12px; left:0; right:0;
    text-align:center;
    font-size:9px; color:#7e95af;
    letter-spacing:0.09em; z-index:3;
  }

  /* Particules flottantes */
  .particles { position:absolute; inset:0; z-index:1; pointer-events:none; }
  .p {
    position:absolute; width:2px; height:2px;
    background:#38bdf8; border-radius:50%; opacity:0;
    animation:float var(--dur) linear infinite;
    animation-delay:var(--delay);
    left:var(--x); top:var(--y);
  }
  @keyframes float {
    0%   { opacity:0;   transform:translateY(0); }
    10%  { opacity:0.6; }
    90%  { opacity:0.2; }
    100% { opacity:0;   transform:translateY(-60px); }
  }
</style>
</head>
<body>
<div class="card-wrap">
  <div class="card">
    <div class="bg-glow"></div>
    <div class="corner tl"></div>
    <div class="corner tr"></div>
    <div class="corner bl"></div>
    <div class="corner br"></div>

    <!-- Particules -->
    <div class="particles" id="particles"></div>

    <!-- Logo + anneaux -->
    <div class="logo-zone">
      <div class="ring r3"></div>
      <div class="ring r2"></div>
      <div class="ring r1">
        <div class="dot d1"></div>
        <div class="dot d2"></div>
        <div class="dot d3"></div>
        <div class="dot d4"></div>
      </div>
      <img class="logo-img" id="logo" src="data:image/png;base64,LOGO_PLACEHOLDER" alt="">
    </div>

    <div class="title">SMART EYE</div>
    <div class="subtitle">MULTI-THREAT SURVEILLANCE SYSTEM</div>
    <div class="sep"></div>
    <div class="version">v1.1.1</div>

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
// Générer les particules
(function(){
  const c = document.getElementById('particles');
  for(let i=0;i<18;i++){
    const p = document.createElement('div');
    p.className = 'p';
    p.style.setProperty('--x',    (Math.random()*96+2)+'%');
    p.style.setProperty('--y',    (Math.random()*70+20)+'%');
    p.style.setProperty('--dur',  (Math.random()*4+3)+'s');
    p.style.setProperty('--delay',(Math.random()*5)+'s');
    c.appendChild(p);
  }
})();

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
    W, H = 520, 320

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

        # ── Icône GodsEye sur la barre des tâches & ALT+TAB ──────────────────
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

    # ── Icône application ─────────────────────────────────────────────────────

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