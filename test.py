"""
=============================================================
 PROTOTYPE SURVEILLANCE - YOLOv11 Pose + Détection Anomalies
=============================================================
=============================================================
"""

import cv2
import numpy as np
import argparse
import time
from collections import deque
from ultralytics import YOLO

# ──────────────────────────────────────────────
#  CONFIG
# ──────────────────────────────────────────────
CONF_THRESHOLD   = 0.5     # confiance minimum détection
FALL_RATIO       = 1.4     # ratio hauteur/largeur bbox pour chute
LYING_RATIO      = 1.2     # ratio pour "allongé"
AGITATION_THRESH = 60      # pixels de mouvement pour "agitation"
HISTORY_LEN      = 10      # frames mémorisées par personne

# Couleurs BGR
COLOR = {
    "NORMAL"   : (0, 200, 0),
    "AGITATION": (0, 165, 255),
    "ALLONGE"  : (0, 200, 255),
    "CHUTE"    : (0, 0, 255),
    "INFO"     : (255, 255, 255),
    "BG"       : (30, 30, 30),
}

# Keypoints COCO (17 points)
KP = {
    "nez": 0, "oeil_g": 1, "oeil_d": 2, "oreille_g": 3, "oreille_d": 4,
    "epaule_g": 5, "epaule_d": 6, "coude_g": 7, "coude_d": 8,
    "poignet_g": 9, "poignet_d": 10, "hanche_g": 11, "hanche_d": 12,
    "genou_g": 13, "genou_d": 14, "cheville_g": 15, "cheville_d": 16,
}


# ──────────────────────────────────────────────
#  ANALYSE COMPORTEMENT
# ──────────────────────────────────────────────
class PersonTracker:
    def __init__(self, pid):
        self.pid = pid
        self.history = deque(maxlen=HISTORY_LEN)  # centres (x, y)
        self.status = "NORMAL"
        self.alert_since = None

    def update(self, cx, cy, bbox, keypoints):
        self.history.append((cx, cy))
        self.status = self._analyze(bbox, keypoints)
        return self.status

    def _analyze(self, bbox, keypoints):
        x1, y1, x2, y2 = bbox
        w = max(x2 - x1, 1)
        h = max(y2 - y1, 1)
        ratio = h / w

        # --- Détection chute (bbox plus large que haute)
        if ratio < (1 / FALL_RATIO):
            return "CHUTE"

        # --- Personne allongée
        if ratio < (1 / LYING_RATIO):
            return "ALLONGE"

        # --- Agitation (déplacement moyen élevé)
        if len(self.history) >= 5:
            dists = [
                np.hypot(self.history[i][0] - self.history[i-1][0],
                         self.history[i][1] - self.history[i-1][1])
                for i in range(1, len(self.history))
            ]
            if np.mean(dists) > AGITATION_THRESH:
                return "AGITATION"

        # --- Analyse posture via keypoints
        if keypoints is not None and len(keypoints) == 17:
            status = self._analyze_keypoints(keypoints)
            if status != "NORMAL":
                return status

        return "NORMAL"

    def _analyze_keypoints(self, kps):
        """Analyse keypoints pour détecter chute / position anormale."""
        def get_kp(name):
            k = kps[KP[name]]
            return (float(k[0]), float(k[1])) if float(k[2]) > 0.3 else None

        epaule_g = get_kp("epaule_g")
        epaule_d = get_kp("epaule_d")
        hanche_g = get_kp("hanche_g")
        hanche_d = get_kp("hanche_d")

        if epaule_g and epaule_d and hanche_g and hanche_d:
            mid_epaule = ((epaule_g[0]+epaule_d[0])/2, (epaule_g[1]+epaule_d[1])/2)
            mid_hanche = ((hanche_g[0]+hanche_d[0])/2, (hanche_g[1]+hanche_d[1])/2)

            dx = abs(mid_epaule[0] - mid_hanche[0])
            dy = abs(mid_epaule[1] - mid_hanche[1])

            # Torse horizontal → chute
            if dx > dy * 1.5:
                return "CHUTE"

        return "NORMAL"


# ──────────────────────────────────────────────
#  AFFICHAGE
# ──────────────────────────────────────────────
def draw_detection(frame, bbox, status, pid, score):
    x1, y1, x2, y2 = map(int, bbox)
    color = COLOR.get(status, COLOR["NORMAL"])

    # Boîte englobante
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    # Label
    label = f"P{pid} | {status} | {score:.0%}"
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    cv2.rectangle(frame, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
    cv2.putText(frame, label, (x1+2, y1-4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1, cv2.LINE_AA)

    # Icône alerte
    if status == "CHUTE":
        cv2.putText(frame, "CHUTE DETECTEE", (x1, y1 - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)


def draw_hud(frame, nb_persons, alerts, fps):
    h, w = frame.shape[:2]

    # Bande info en bas
    cv2.rectangle(frame, (0, h-50), (w, h), COLOR["BG"], -1)
    info = f"Personnes: {nb_persons}  |  Alertes: {alerts}  |  FPS: {fps:.1f}  |  [Q] Quitter"
    cv2.putText(frame, info, (10, h-15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR["INFO"], 1, cv2.LINE_AA)

    # Légende
    cv2.rectangle(frame, (0, 0), (220, 100), COLOR["BG"], -1)
    for i, (label, color) in enumerate([
        ("NORMAL", COLOR["NORMAL"]),
        ("AGITATION", COLOR["AGITATION"]),
        ("ALLONGE", COLOR["ALLONGE"]),
        ("CHUTE ", COLOR["CHUTE"]),
    ]):
        cv2.circle(frame, (12, 15 + i*22), 6, color, -1)
        cv2.putText(frame, label, (24, 20 + i*22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR["INFO"], 1)


# ──────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────
def run(source):
    print(f"\n Chargement du modèle YOLOv11-Pose...")
    model = YOLO("yolo11n-pose.pt")
    print("Modèle chargé !\n")

    cap = cv2.VideoCapture(0 if source == "webcam" else source)
    if not cap.isOpened():
        print(f" Impossible d'ouvrir la source : {source}")
        return

    trackers = {}
    next_id = 0
    fps_timer = time.time()
    fps = 0.0

    print("  Surveillance démarrée — Appuyez sur [Q] pour quitter\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # ─── Inférence YOLO ───
        results = model(frame, conf=CONF_THRESHOLD, verbose=False)[0]

        nb_persons = 0
        alerts = 0

        if results.keypoints is not None and results.boxes is not None:
            boxes = results.boxes.xyxy.cpu().numpy()
            scores = results.boxes.conf.cpu().numpy()
            keypoints_all = results.keypoints.data.cpu().numpy()

            for i, (bbox, score, kps) in enumerate(zip(boxes, scores, keypoints_all)):
                x1, y1, x2, y2 = bbox
                cx = int((x1 + x2) / 2)
                cy = int((y1 + y2) / 2)

                # Associer un tracker (simple par proximité)
                pid = _match_tracker(trackers, cx, cy, next_id)
                if pid == next_id:
                    trackers[pid] = PersonTracker(pid)
                    next_id += 1

                status = trackers[pid].update(cx, cy, bbox, kps)
                draw_detection(frame, bbox, status, pid, score)

                nb_persons += 1
                if status != "NORMAL":                     
                    alerts += 1

        # ─── FPS ───
        fps = 0.9 * fps + 0.1 * (1.0 / max(time.time() - fps_timer, 1e-6))
        fps_timer = time.time()

        draw_hud(frame, nb_persons, alerts, fps)

        cv2.imshow("🎥 Surveillance - YOLOv11 Pose", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("\n Surveillance terminée.")


def _match_tracker(trackers, cx, cy, next_id, max_dist=80):
    """Associe le centre détecté au tracker le plus proche."""
    best_pid, best_dist = next_id, max_dist
    for pid, tracker in trackers.items():
        if tracker.history:
            lx, ly = tracker.history[-1]
            d = np.hypot(cx - lx, cy - ly)
            if d < best_dist:
                best_dist = d
                best_pid = pid
    return best_pid


# ──────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Surveillance YOLOv11 Pose")
    parser.add_argument("--source", default="webcam",
                        help="'webcam' ou chemin vers une vidéo (ex: video.mp4)")
    args = parser.parse_args()
    run(args.source)
    # run("http://10.99.158.177:8080/video")
