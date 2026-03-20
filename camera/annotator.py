"""
camera/annotator.py
Dessine les détections YOLO sur une frame et retourne les infos de menaces.
Séparé de CameraInstance pour être testable indépendamment.
"""
import cv2
import numpy as np

from core.config       import THREAT_REGISTRY
from core.model_loader import get_model


def annotate(
    frame: np.ndarray,
    results_by_type: dict,
    cam_id: str,
    fps: float,
) -> tuple[np.ndarray, dict]:
    """
    Applique les annotations sur `frame` à partir des résultats YOLO.

    Retourne :
        annotated   — frame annotée (np.ndarray)
        threat_info — { threat_type: { 'detected': bool, 'objects': dict } }

    Optimisations appliquées :
      • Pas d'addWeighted par boîte (trop lent en boucle).
      • Un seul blending global si une menace est active.
      • HUD minimal (2 putText).
    """
    out         = frame.copy()
    all_dets    = {}
    threat_info = {t: {'detected': False, 'objects': {}} for t in THREAT_REGISTRY}

    # ── Dessin des détections ──────────────────────────────────────────────────
    for t_type, result in results_by_type.items():
        if result is None or result.boxes is None or not len(result.boxes):
            continue

        cfg       = THREAT_REGISTRY[t_type]
        model     = get_model(cfg['model_file'])
        boxes     = result.boxes.xyxy.cpu().numpy()
        confs     = result.boxes.conf.cpu().numpy()
        class_ids = result.boxes.cls.cpu().numpy().astype(int)
        track_ids = (
            result.boxes.id.cpu().numpy().astype(int)
            if result.boxes.id is not None else None
        )

        for i, (box, conf, cid) in enumerate(zip(boxes, confs, class_ids)):
            x1, y1, x2, y2 = map(int, box)
            name       = model.names[cid]
            name_lower = name.lower()
            tid        = track_ids[i] if track_ids is not None else None

            # Règle de déclenchement
            if cfg['trigger_mode'] == 'any':
                is_threat = name_lower not in cfg['ignore_kw']
            else:
                is_threat = (
                    name_lower in cfg['trigger_kw']
                    and name_lower not in cfg['ignore_kw']
                )
            if not is_threat:
                continue

            color   = cfg['color_bgr']
            det_key = f"[{t_type}] {name}"
            all_dets[det_key]                            = all_dets.get(det_key, 0) + 1
            threat_info[t_type]['objects'][name]         = threat_info[t_type]['objects'].get(name, 0) + 1
            threat_info[t_type]['detected']              = True

            # Boîte + étiquette
            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
            label = f"#{tid} {name} {conf:.2f}" if tid else f"{name} {conf:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(out, (x1, y1 - th - 6), (x1 + tw + 2, y1), color, -1)
            cv2.putText(out, label, (x1 + 1, y1 - 3),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # ── Overlay global si menace détectée ─────────────────────────────────────
    h_f, w_f   = out.shape[:2]
    any_threat = any(v['detected'] for v in threat_info.values())

    if any_threat:
        ovl   = out.copy()
        y_txt = h_f - 20
        for t_type, info in threat_info.items():
            if info['detected']:
                cfg = THREAT_REGISTRY[t_type]
                cv2.rectangle(ovl, (0, 0), (w_f - 1, h_f - 1), cfg['border_bgr'], 8)
                cv2.putText(ovl, cfg['alert_text'], (10, y_txt),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, cfg['border_bgr'], 2)
                y_txt -= 30
        cv2.addWeighted(ovl, 0.85, out, 0.15, 0, out)

    # ── HUD compact ───────────────────────────────────────────────────────────
    fps_color = (0, 255, 0) if fps > 20 else (0, 165, 255) if fps > 10 else (0, 0, 255)
    cv2.rectangle(out, (0, 0), (200, 50), (0, 0, 0), -1)
    cv2.addWeighted(out[:50, :200], 0.4,
                    np.zeros((50, 200, 3), np.uint8), 0, 0, out[:50, :200])
    cv2.putText(out, f"CAM {cam_id}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (56, 189, 248), 1)
    cv2.putText(out, f"FPS {fps:.0f}",  (6, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.50, fps_color, 1)

    return out, threat_info, all_dets, any_threat
