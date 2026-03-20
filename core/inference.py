"""
core/inference.py
Moteur d'inférence parallèle — soumet les N modèles de menace simultanément
via un ThreadPoolExecutor dédié.
"""
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed

from core.config  import THREAT_REGISTRY, GLOBAL_CONFIG
from core.model_loader import get_model

# Pool partagé : 1 thread par modèle de menace + 1 de marge
_executor = ThreadPoolExecutor(max_workers=len(THREAT_REGISTRY) + 1)


def _infer_one(threat_type: str, frame: np.ndarray, conf: float, tracking: bool):
    """Inférence d'un seul modèle dans son thread dédié."""
    cfg    = THREAT_REGISTRY[threat_type]
    model  = get_model(cfg['model_file'])
    imgsz  = GLOBAL_CONFIG.get('infer_size', 320)
    kwargs = dict(
        conf=conf,
        imgsz=imgsz,
        iou=0.45,
        agnostic_nms=True,
        verbose=False,
    )
    try:
        if tracking:
            res = model.track(frame, persist=True, **kwargs)
        else:
            res = model(frame, **kwargs)
        return threat_type, res[0]
    except Exception as exc:
        print(f"[INFER/{threat_type}] Erreur : {exc}")
        return threat_type, None


def run_parallel(frame: np.ndarray) -> dict:
    """
    Lance l'inférence de tous les modèles en parallèle sur `frame`.
    Retourne un dict  { threat_type: result | None }.
    """
    conf     = GLOBAL_CONFIG['conf_threshold']
    tracking = GLOBAL_CONFIG['enable_tracking']

    futures = {
        _executor.submit(_infer_one, t_type, frame, conf, tracking): t_type
        for t_type in THREAT_REGISTRY
    }

    results: dict = {}
    for future in as_completed(futures):
        t_type, res = future.result()
        if res is not None:
            results[t_type] = res
    return results
