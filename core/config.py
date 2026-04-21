"""
Constantes globales, registre des menaces et configuration runtime.
Toute valeur modifiable est dans GLOBAL_CONFIG.
"""
import sys
from pathlib import Path


# ── Résolution du répertoire racine (dev + exe PyInstaller) ────────────────────
def _get_base_dir() -> Path:
    """
    En mode PyInstaller (--onedir), sys.executable est le .exe et les assets
    sont copiés à côté. En mode dev, on remonte de deux niveaux depuis ce fichier.
    """
    if getattr(sys, 'frozen', False):
        # Mode compilé : les fichiers sont à côté du .exe
        return Path(sys.executable).parent
    # Mode développement
    return Path(__file__).resolve().parent.parent


BASE_DIR     = _get_base_dir()
MODELS_DIR   = BASE_DIR / 'yolomodels'
THREATS_DIR  = BASE_DIR / 'threat_data'
CAMERAS_FILE = BASE_DIR / 'cameras.json'

MODELS_DIR.mkdir(exist_ok=True)
THREATS_DIR.mkdir(exist_ok=True)

# ── Registre des menaces ───────────────────────────────────────────────────────
THREAT_REGISTRY: dict = {
    'violence': {
        'model_file':   'Yolo_nano_weights.pt',
        'label':        'Violence',
        'alert_text':   'VIOLENCE DETECTEE',
        'trigger_mode': 'keyword',
        'trigger_kw': {
            'violence', 'fight', 'weapon', 'gun', 'knife',
            'pistol', 'rifle', 'assault', 'aggression', 'brawl',
        },
        'ignore_kw': {
            'non_violence', 'non-violence', 'nonviolence',
            'safe', 'normal', 'peaceful', 'no_violence', 'calme',
        },
        'color_bgr':   (0,   0, 220),
        'border_bgr':  (0,   0, 255),
        'cooldown':    10.0,
        'post_frames': 45,
    },
    'fire': {
        'model_file':   'fire_best.pt',
        'label':        'Incendie / Fumée',
        'alert_text':   'FEU / FUMEE DETECTE',
        'trigger_mode': 'any',
        'trigger_kw': {
            'fire', 'smoke', 'flame', 'feu', 'fumee', 'fumée',
            'incendie', 'burning', 'fume',
        },
        'ignore_kw':   set(),
        'color_bgr':   (0, 128, 255),
        'border_bgr':  (0, 100, 255),
        'cooldown':    12.0,
        'post_frames': 60,
    },
}

# ── Configuration runtime ──────────────────────────────────────────────────────
GLOBAL_CONFIG: dict = {
    'conf_threshold':  0.35,
    'enable_tracking': False,
    'resolution':      [640, 480],
    'fps_limit':       30,
    'infer_size':      320,
    'infer_every':     2,
    'jpeg_quality':    75,
}

ALLOWED_CONFIG_KEYS = frozenset(GLOBAL_CONFIG.keys())