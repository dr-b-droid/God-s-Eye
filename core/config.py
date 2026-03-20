"""
core/config.py
Constantes globales, registre des menaces et configuration runtime.
Toute valeur modifiable à chaud vit dans GLOBAL_CONFIG.
"""
from pathlib import Path

# ── Répertoires ────────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).resolve().parent.parent
MODELS_DIR   = BASE_DIR / 'yolomodels'
THREATS_DIR  = BASE_DIR / 'threat_data'
CAMERAS_FILE = BASE_DIR / 'cameras.json'

MODELS_DIR.mkdir(exist_ok=True)
THREATS_DIR.mkdir(exist_ok=True)

# ── Registre des menaces ───────────────────────────────────────────────────────
# Chaque entrée décrit un type de menace : modèle YOLO associé, règles de
# déclenchement, couleurs d'annotation et paramètres d'enregistrement.
THREAT_REGISTRY: dict = {
    'violence': {
        'model_file':   'Yolo_nano_weights.pt',
        'label':        'Violence',
        'alert_text':   'VIOLENCE DETECTEE',
        'trigger_mode': 'keyword',          # déclenche uniquement sur les classes listées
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
        'cooldown':    10.0,                # secondes entre deux alertes
        'post_frames': 45,                  # frames post-événement (~1,5 s @ 30 fps)
    },
    'fire': {
        'model_file':   'fire_best.pt',
        'label':        'Incendie / Fumée',
        'alert_text':   'FEU / FUMEE DETECTE',
        'trigger_mode': 'any',              # tout objet détecté = menace (modèle spécialisé)
        'trigger_kw': {
            'fire', 'smoke', 'flame', 'feu', 'fumee', 'fumée',
            'incendie', 'burning', 'fume',
        },
        'ignore_kw':   set(),
        'color_bgr':   (0, 128, 255),       # orange BGR
        'border_bgr':  (0, 100, 255),
        'cooldown':    12.0,
        'post_frames': 60,
    },
}

# ── Configuration runtime (modifiable via /api/config) ─────────────────────────
GLOBAL_CONFIG: dict = {
    'conf_threshold':  0.35,
    'enable_tracking': False,   # désactivé par défaut — tracking ajoute ~40 ms/frame
    'resolution':      [640, 480],
    'fps_limit':       30,
    'infer_size':      320,     # résolution d'entrée YOLO (320 = ×2 plus rapide que 640)
    'infer_every':     2,       # inférer 1 frame sur N, afficher toutes les frames
    'jpeg_quality':    75,      # qualité du stream MJPEG
}

ALLOWED_CONFIG_KEYS = frozenset(GLOBAL_CONFIG.keys())
