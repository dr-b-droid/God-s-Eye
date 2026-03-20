"""
threats/alerts.py
Gestion du cycle de vie des alertes menaces :
  • Stockage en mémoire (deque par type, thread-safe)
  • Sauvegarde snapshot JPEG
  • Ecriture clip vidéo MP4 (asynchrone)
  • Déclenchement des notifications Telegram
"""
import uuid
import threading
import cv2
import numpy as np
from collections import deque
from datetime import datetime

from core.config import THREAT_REGISTRY, THREATS_DIR

# ── Stockage mémoire ───────────────────────────────────────────────────────────
_store: dict[str, deque] = {t: deque(maxlen=100) for t in THREAT_REGISTRY}
_lock  = threading.Lock()


# ── API publique ───────────────────────────────────────────────────────────────

def create(threat_type: str, cam_id: str, detections: dict, snapshot: np.ndarray) -> dict:
    """
    Crée une alerte, sauvegarde le snapshot immédiatement
    et l'ajoute au store.  Retourne l'objet alerte.
    """
    alert_id  = uuid.uuid4().hex[:12]
    timestamp = datetime.now().isoformat()

    snap_name = f"{threat_type}_snap_{alert_id}.jpg"
    cv2.imwrite(str(THREATS_DIR / snap_name), snapshot)

    alert = {
        'id':         alert_id,
        'type':       threat_type,
        'label':      THREAT_REGISTRY[threat_type]['label'],
        'cam_id':     cam_id,
        'timestamp':  timestamp,
        'detections': detections,
        'snapshot':   f'/threat_data/{snap_name}',
        'video':      None,           # rempli par write_clip() une fois terminé
    }

    with _lock:
        _store[threat_type].appendleft(alert)

    print(f"[{threat_type.upper()}] Alerte — CAM {cam_id} — {timestamp}")

    # ── Notification Telegram (non bloquant) ──────────────────────────────
    try:
        from notifications.telegram import send_alert
        snap_path = THREATS_DIR / snap_name
        send_alert(alert, snap_path)
    except Exception as exc:
        print(f"[TELEGRAM] Erreur dispatch : {exc}")

    return alert


def write_clip(alert: dict, frames: list) -> None:
    """Ecrit un clip MP4 à partir des frames capturées, met à jour alert['video'],
    puis envoie le clip sur Telegram si configuré."""
    if not frames:
        return
    try:
        h, w   = frames[0].shape[:2]
        t_type = alert['type']
        fname  = f"{t_type}_clip_{alert['id']}.mp4"
        fpath  = THREATS_DIR / fname
        writer = cv2.VideoWriter(
            str(fpath),
            cv2.VideoWriter_fourcc(*'mp4v'),
            15, (w, h),
        )
        for frm in frames:
            writer.write(frm)
        writer.release()
        alert['video'] = f'/threat_data/{fname}'
        print(f"[{t_type.upper()}] Clip → {fpath}")

        # ── Notification Telegram : clip prêt ─────────────────────────────
        try:
            from notifications.telegram import send_clip
            send_clip(alert, fpath)
        except Exception as exc:
            print(f"[TELEGRAM] Erreur dispatch clip : {exc}")

    except Exception as exc:
        print(f"[THREAT] Erreur écriture clip : {exc}")


def get_all(type_filter: str | None = None) -> tuple[list, dict]:
    """
    Retourne (alertes, counts).
    Si type_filter est fourni, ne retourne que les alertes de ce type.
    """
    with _lock:
        if type_filter and type_filter in _store:
            alerts = list(_store[type_filter])
        else:
            all_a = []
            for d in _store.values():
                all_a.extend(d)
            alerts = sorted(all_a, key=lambda a: a['timestamp'], reverse=True)
        counts = {t: len(d) for t, d in _store.items()}
    return alerts, counts


def clear(type_filter: str | None = None) -> None:
    """Vide le store, globalement ou pour un type donné."""
    with _lock:
        if type_filter and type_filter in _store:
            _store[type_filter].clear()
        else:
            for d in _store.values():
                d.clear()
