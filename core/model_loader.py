"""
core/model_loader.py
Cache partagé des modèles YOLO — thread-safe.
Cherche d'abord dans yolomodels/, puis laisse ultralytics télécharger.
"""
import threading
from ultralytics import YOLO

from core.config import MODELS_DIR, THREAT_REGISTRY

_cache: dict[str, YOLO] = {}
_lock  = threading.Lock()


def get_model(model_name: str) -> YOLO:
    """Retourne le modèle YOLO, en le chargeant si nécessaire (thread-safe)."""
    with _lock:
        if model_name not in _cache:
            candidate = MODELS_DIR / model_name
            path = str(candidate) if candidate.exists() else model_name
            print(f"[YOLO] Chargement : {path} …")
            _cache[model_name] = YOLO(path)
            print(f"[YOLO] Prêt       : {model_name}")
        return _cache[model_name]


def preload_all() -> None:
    """Pré-charge tous les modèles de menace en arrière-plan."""
    for t_type, cfg in THREAT_REGISTRY.items():
        try:
            get_model(cfg['model_file'])
        except Exception as exc:
            print(f"[WARN] Modèle {t_type} ({cfg['model_file']}) indisponible : {exc}")


def list_custom_models() -> list[dict]:
    """Scanne yolomodels/ et retourne les modèles personnalisés trouvés."""
    results = []
    if not MODELS_DIR.exists():
        return results
    for f in sorted(MODELS_DIR.iterdir()):
        if f.suffix not in ('.pt', '.onnx', '.torchscript'):
            continue
        name_lower = f.name.lower()
        if 'violence' in name_lower or 'nano_weights' in name_lower:
            desc = 'Threat — Détection de Violence'
        elif 'fire' in name_lower:
            desc = 'Threat — Détection Incendie / Fumée'
        else:
            desc = f'Custom — {f.stem}'
        results.append({'name': f.name, 'description': desc, 'speed': 5, 'custom': True})
    return results
