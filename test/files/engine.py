"""
engine.py — Moteur principal de surveillance
Lance la boucle de détection, gère les alertes et écrit les données
pour le dashboard Streamlit.

Usage :
    python engine.py
    python engine.py --source video.mp4
"""

import cv2
import json
import os
import time
import argparse
import numpy as np
from datetime import datetime
from ultralytics import YOLO

import config as cfg
from detectors import (PersonTracker, FallDetector,
                       FightDetector, FireSmokeDetector, ZoneDetector)

# ──────────────────────────────────────────────
#  INITIALISATION DOSSIERS
# ──────────────────────────────────────────────
os.makedirs("data/snapshots", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Couleurs par statut
STATUS_COLOR = {
    "NORMAL"    : (0,   200,   0),
    "CHUTE"     : (0,     0, 255),
    "ALLONGE"   : (0,   200, 255),
    "BAGARRE"   : (0,     0, 220),
    "INTRUSION" : (0,   140, 255),
    "FEU"       : (0,    60, 255),
    "FUMEE"     : (130, 130, 130),
}

ALERT_COOLDOWN = 8   # secondes entre 2 alertes du même type

# ──────────────────────────────────────────────
#  GESTION DES ALERTES
# ──────────────────────────────────────────────
class AlertManager:
    def __init__(self):
        self.alerts    = []
        self._last_ts  = {}       # type_alerte → timestamp dernière alerte

    def fire(self, alert_type: str, detail: str,
             frame: np.ndarray = None) -> dict | None:
        now = time.time()
        key = alert_type

        # Anti-flood : cooldown par type
        if now - self._last_ts.get(key, 0) < ALERT_COOLDOWN:
            return None

        self._last_ts[key] = now
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        snap_path = ""

        # Sauvegarde snapshot
        if frame is not None:
            fname = f"data/snapshots/{alert_type}_{int(now)}.jpg"
            cv2.imwrite(fname, frame)
            snap_path = fname

        alert = {
            "id"       : len(self.alerts),
            "type"     : alert_type,
            "detail"   : detail,
            "timestamp": ts,
            "snapshot" : snap_path,
            "priority" : cfg.ALERT_PRIORITY.get(alert_type, 9),
        }
        self.alerts.append(alert)

        # Garder seulement N alertes
        if len(self.alerts) > cfg.MAX_ALERTS_STORED:
            self.alerts = self.alerts[-cfg.MAX_ALERTS_STORED:]

        self._save()
        print(f"   [{ts}] {alert_type} — {detail}")
        return alert

    def _save(self):
        with open(cfg.ALERTS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.alerts, f, ensure_ascii=False, indent=2)


# ──────────────────────────────────────────────
#  RENDU FRAME
# ──────────────────────────────────────────────
def draw_person(frame, tracker, status):
    if tracker.last_bbox is None:
        return
    x1, y1, x2, y2 = map(int, tracker.last_bbox)
    color = STATUS_COLOR.get(status, STATUS_COLOR["NORMAL"])

    cv2.rectangle(frame, (x1,y1), (x2,y2), color, 2)

    label = f"P{tracker.pid} | {status}"
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(frame, (x1, y1-th-6), (x1+tw+4, y1), color, -1)
    cv2.putText(frame, label, (x1+2, y1-3),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1, cv2.LINE_AA)

    # Keypoints skeleton (simple)
    if tracker.last_kps is not None:
        PAIRS = [(5,6),(5,7),(7,9),(6,8),(8,10),
                 (5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]
        kps = tracker.last_kps
        for a, b in PAIRS:
            if kps[a][2] > 0.3 and kps[b][2] > 0.3:
                pa = (int(kps[a][0]), int(kps[a][1]))
                pb = (int(kps[b][0]), int(kps[b][1]))
                cv2.line(frame, pa, pb, (0,200,200), 1)


def draw_fire_smoke(frame, fire_info):
    if fire_info["fire"] and fire_info["fire_region"]:
        x,y,w,h = fire_info["fire_region"]
        cv2.rectangle(frame, (x,y), (x+w,y+h), (0,30,255), 3)
        cv2.putText(frame, "🔥 FEU DETECTE", (x, y-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,30,255), 2)
    if fire_info["smoke"] and fire_info["smoke_region"]:
        x,y,w,h = fire_info["smoke_region"]
        cv2.rectangle(frame, (x,y), (x+w,y+h), (180,180,180), 2)
        cv2.putText(frame, "💨 FUMEE", (x, y-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (180,180,180), 2)


def draw_hud(frame, persons, alerts_today, fps, active_alerts):
    h, w = frame.shape[:2]

    # Barre basse
    cv2.rectangle(frame, (0, h-55), (w, h), (20,20,20), -1)
    info = (f"Personnes: {persons}  |  Alertes: {alerts_today}"
            f"  |  FPS: {fps:.1f}  |  [Q] Quitter")
    cv2.putText(frame, info, (10, h-18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255,255,255), 1)

    # Alertes actives en haut à droite
    for i, a in enumerate(active_alerts[:4]):
        color = STATUS_COLOR.get(a, (255,255,255))
        cv2.putText(frame, f"{a}", (w-200, 30+i*28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)


# ──────────────────────────────────────────────
#  BOUCLE PRINCIPALE
# ──────────────────────────────────────────────
def run(source):
    print("\n🔧  Chargement des modèles YOLO...")
    pose_model = YOLO(cfg.POSE_MODEL)
    print(f"     {cfg.POSE_MODEL} chargé")

    cap = cv2.VideoCapture(0 if source == "webcam" else source)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  cfg.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.FRAME_HEIGHT)

    if not cap.isOpened():
        print(f"❌  Impossible d'ouvrir : {source}")
        return

    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Instanciation des détecteurs
    fall_det  = FallDetector()
    fight_det = FightDetector()
    fire_det  = FireSmokeDetector()
    zone_det  = ZoneDetector(fw, fh)
    alert_mgr = AlertManager()

    trackers  = {}
    next_id   = 0
    fps_timer = time.time()
    fps       = 0.0
    frame_n   = 0

    print(f"▶   Surveillance démarrée ({fw}×{fh}) — [Q] pour quitter\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_n += 1
        active_alerts = []

        # ─── 1. FEU / FUMEE (chaque frame)
        fire_info = fire_det.analyze(frame)
        if fire_info["fire"]:
            active_alerts.append("FEU")
            alert_mgr.fire("FEU", "Flammes détectées dans le champ de vision", frame)
        if fire_info["smoke"]:
            active_alerts.append("FUMEE")
            alert_mgr.fire("FUMEE", "Fumée détectée", frame)
        draw_fire_smoke(frame, fire_info)

        # ─── 2. YOLO POSE (personnes + squelette)
        results = pose_model(frame, conf=cfg.CONF_THRESHOLD, verbose=False)[0]

        person_statuses = {}  # pid → status
        zone_violations = set()

        if results.keypoints is not None and results.boxes is not None:
            boxes  = results.boxes.xyxy.cpu().numpy()
            scores = results.boxes.conf.cpu().numpy()
            kps_all = results.keypoints.data.cpu().numpy()

            for bbox, score, kps in zip(boxes, scores, kps_all):
                x1, y1, x2, y2 = bbox
                cx, cy = int((x1+x2)/2), int((y1+y2)/2)

                # Associer tracker
                pid = _match_tracker(trackers, cx, cy, next_id)
                if pid == next_id:
                    trackers[pid] = PersonTracker(pid)
                    next_id += 1
                trackers[pid].update(cx, cy, bbox, kps)

                status = "NORMAL"

                # ─ Chute
                if fall_det.analyze(trackers[pid]):
                    status = "CHUTE"
                    active_alerts.append("CHUTE")
                    alert_mgr.fire("CHUTE",
                        f"Personne P{pid} en chute détectée", frame)

                # ─ Zone interdite
                violated = zone_det.check_person(cx, cy)
                if violated:
                    status = "INTRUSION"
                    zone_violations.update(violated)
                    for z in violated:
                        active_alerts.append("INTRUSION")
                        alert_mgr.fire("INTRUSION",
                            f"Personne P{pid} dans '{z}'", frame)

                person_statuses[pid] = status

            # ─ Bagarre (après avoir mis à jour tous les trackers)
            fight, involved_pids = fight_det.analyze(trackers)
            if fight:
                active_alerts.append("BAGARRE")
                alert_mgr.fire("BAGARRE",
                    f"Bagarre détectée entre {len(involved_pids)} personnes", frame)
                for pid in involved_pids:
                    person_statuses[pid] = "BAGARRE"

        # ─── 3. Dessin zones + personnes
        zone_det.draw_zones(frame, active_zones=zone_violations)
        for pid, tracker in trackers.items():
            status = person_statuses.get(pid, "NORMAL")
            draw_person(frame, tracker, status)

        # ─── 4. HUD
        fps = 0.9*fps + 0.1*(1.0/max(time.time()-fps_timer, 1e-6))
        fps_timer = time.time()
        draw_hud(frame, len(trackers), len(alert_mgr.alerts),
                 fps, list(set(active_alerts)))

        # ─── 5. Ecriture frame live pour dashboard
        if frame_n % 3 == 0:
            cv2.imwrite(cfg.LIVE_FRAME_PATH, frame)

        cv2.imshow("🎥 Surveillance Avancée", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("\n  Surveillance arrêtée.")


def _match_tracker(trackers, cx, cy, next_id, max_dist=None):
    if max_dist is None:
        max_dist = cfg.TRACK_MAX_DIST
    best_pid, best_dist = next_id, max_dist
    for pid, t in trackers.items():
        if t.history:
            lx, ly = t.history[-1]
            d = np.hypot(cx-lx, cy-ly)
            if d < best_dist:
                best_dist, best_pid = d, pid
    return best_pid


# ──────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="webcam",
                        help="'webcam' ou chemin vidéo")
    args = parser.parse_args()
    run(args.source)
