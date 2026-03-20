"""
detectors.py — Modules de détection comportementale
"""

import cv2
import numpy as np
from collections import deque
import config as cfg


# ==============================================
#  UTILITAIRES
# ==============================================

KP_IDX = {
    "nez": 0, "oeil_g": 1, "oeil_d": 2,
    "epaule_g": 5, "epaule_d": 6,
    "coude_g": 7, "coude_d": 8,
    "poignet_g": 9, "poignet_d": 10,
    "hanche_g": 11, "hanche_d": 12,
    "genou_g": 13, "genou_d": 14,
    "cheville_g": 15, "cheville_d": 16,
}

def get_kp(kps, name, min_conf=0.3):
    k = kps[KP_IDX[name]]
    return (float(k[0]), float(k[1])) if float(k[2]) > min_conf else None

def dist(p1, p2):
    return np.hypot(p1[0]-p2[0], p1[1]-p2[1])

def angle_from_vertical(p1, p2):
    """Angle en degrés entre le vecteur p1→p2 et l'axe vertical."""
    dx, dy = p2[0]-p1[0], p2[1]-p1[1]
    if dy == 0 and dx == 0:
        return 0
    angle = np.degrees(np.arctan2(abs(dx), abs(dy)+1e-6))
    return angle


# ==============================================
#  TRACKER INDIVIDUEL
# ==============================================

class PersonTracker:
    def __init__(self, pid):
        self.pid = pid
        self.history    = deque(maxlen=cfg.HISTORY_LEN)   # (cx, cy)
        self.bbox_hist  = deque(maxlen=cfg.HISTORY_LEN)
        self.statuses   = deque(maxlen=15)
        self.fall_count = 0
        self.last_bbox  = None
        self.last_kps   = None

    def update(self, cx, cy, bbox, keypoints):
        self.history.append((cx, cy))
        self.bbox_hist.append(bbox)
        self.last_bbox = bbox
        self.last_kps  = keypoints

    @property
    def velocity(self):
        if len(self.history) < 2:
            return 0.0
        dists = [dist(self.history[i], self.history[i-1])
                 for i in range(1, len(self.history))]
        return float(np.mean(dists))

    @property
    def center(self):
        return self.history[-1] if self.history else (0, 0)


# ==============================================
#  1. DETECTEUR DE CHUTE
# ==============================================

class FallDetector:
    def __init__(self):
        self._counters = {}

    def analyze(self, tracker: PersonTracker) -> bool:
        pid  = tracker.pid
        bbox = tracker.last_bbox
        kps  = tracker.last_kps

        if bbox is None:
            return False

        x1, y1, x2, y2 = bbox
        w = max(x2-x1, 1)
        h = max(y2-y1, 1)
        ratio = w / h   # > 1 si personne horizontale

        fall = False

        # ─ Critère 1 : boîte englobante horizontale
        if ratio > cfg.FALL_BBOX_RATIO:
            fall = True

        # ─ Critère 2 : angle du torse via keypoints
        if kps is not None and not fall:
            eg = get_kp(kps, "epaule_g")
            ed = get_kp(kps, "epaule_d")
            hg = get_kp(kps, "hanche_g")
            hd = get_kp(kps, "hanche_d")
            if eg and ed and hg and hd:
                mid_e = ((eg[0]+ed[0])/2, (eg[1]+ed[1])/2)
                mid_h = ((hg[0]+hd[0])/2, (hg[1]+hd[1])/2)
                angle = angle_from_vertical(mid_h, mid_e)
                if angle > cfg.FALL_KEYPOINT_ANGLE:
                    fall = True

        # ─ Confirmation sur N frames
        self._counters[pid] = self._counters.get(pid, 0)
        if fall:
            self._counters[pid] += 1
        else:
            self._counters[pid] = max(0, self._counters[pid] - 1)

        return self._counters[pid] >= cfg.FALL_CONFIRM_FRAMES


# ==============================================
#  2. DETECTEUR DE BAGARRE / AGRESSION
# ==============================================

class FightDetector:
    def __init__(self):
        self._counter = 0
        self._involved = set()

    def analyze(self, trackers: dict) -> tuple[bool, set]:
        """
        Retourne (bagarre_détectée, set de PIDs impliqués).
        Critères :
          - ≥2 personnes proches (FIGHT_PROXIMITY_PX)
          - chacune avec une vitesse élevée (FIGHT_VELOCITY_PX)
          - mouvement de bras vers l'autre (keypoints optionnel)
        """
        active = [t for t in trackers.values() if t.last_bbox is not None]
        if len(active) < cfg.FIGHT_MIN_PERSONS:
            self._counter = max(0, self._counter - 1)
            return False, set()

        suspicious_pairs = []
        for i in range(len(active)):
            for j in range(i+1, len(active)):
                t1, t2 = active[i], active[j]
                d = dist(t1.center, t2.center)
                if (d < cfg.FIGHT_PROXIMITY_PX and
                    t1.velocity > cfg.FIGHT_VELOCITY_PX and
                    t2.velocity > cfg.FIGHT_VELOCITY_PX):
                    suspicious_pairs.append((t1.pid, t2.pid))

        if suspicious_pairs:
            self._counter += 2
            self._involved = {pid for pair in suspicious_pairs for pid in pair}
        else:
            self._counter = max(0, self._counter - 1)
            if self._counter == 0:
                self._involved = set()

        confirmed = self._counter >= cfg.FIGHT_CONFIRM_FRAMES
        return confirmed, self._involved if confirmed else set()


# ==============================================
#  3. DETECTEUR FEU / FUMEE
# ==============================================

class FireSmokeDetector:
    def __init__(self):
        self._fire_count  = 0
        self._smoke_count = 0
        self._fire_region  = None
        self._smoke_region = None

    def analyze(self, frame: np.ndarray) -> dict:
        """
        Retourne {"fire": bool, "smoke": bool,
                  "fire_region": (x,y,w,h), "smoke_region": (x,y,w,h)}
        """
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # ─ Détection Feu (rouge/orange chaud)
        mask1 = cv2.inRange(hsv,
                            np.array(cfg.FIRE_HSV_LOW1),
                            np.array(cfg.FIRE_HSV_HIGH1))
        mask2 = cv2.inRange(hsv,
                            np.array(cfg.FIRE_HSV_LOW2),
                            np.array(cfg.FIRE_HSV_HIGH2))
        fire_mask = cv2.bitwise_or(mask1, mask2)
        fire_mask = cv2.morphologyEx(fire_mask,
                                     cv2.MORPH_OPEN,
                                     np.ones((5,5), np.uint8))

        fire_contours, _ = cv2.findContours(fire_mask,
                                            cv2.RETR_EXTERNAL,
                                            cv2.CHAIN_APPROX_SIMPLE)
        fire_area = sum(cv2.contourArea(c) for c in fire_contours)

        if fire_area > cfg.FIRE_MIN_AREA:
            self._fire_count += 1
            if fire_contours:
                x,y,w,h = cv2.boundingRect(
                    max(fire_contours, key=cv2.contourArea))
                self._fire_region = (x, y, w, h)
        else:
            self._fire_count = max(0, self._fire_count - 1)
            if self._fire_count == 0:
                self._fire_region = None

        # ─ Détection Fumée (gris neutre + faible saturation)
        smoke_mask = cv2.inRange(hsv,
                                 np.array(cfg.SMOKE_HSV_LOW),
                                 np.array(cfg.SMOKE_HSV_HIGH))
        # Exclure les zones de feu déjà détectées
        smoke_mask = cv2.bitwise_and(smoke_mask,
                                     cv2.bitwise_not(fire_mask))
        smoke_mask = cv2.morphologyEx(smoke_mask,
                                      cv2.MORPH_OPEN,
                                      np.ones((7,7), np.uint8))
        smoke_contours, _ = cv2.findContours(smoke_mask,
                                             cv2.RETR_EXTERNAL,
                                             cv2.CHAIN_APPROX_SIMPLE)
        smoke_area = sum(cv2.contourArea(c) for c in smoke_contours)

        if smoke_area > cfg.SMOKE_MIN_AREA:
            self._smoke_count += 1
            if smoke_contours:
                x,y,w,h = cv2.boundingRect(
                    max(smoke_contours, key=cv2.contourArea))
                self._smoke_region = (x, y, w, h)
        else:
            self._smoke_count = max(0, self._smoke_count - 1)
            if self._smoke_count == 0:
                self._smoke_region = None

        return {
            "fire"         : self._fire_count  >= cfg.FIRE_CONFIRM_FRAMES,
            "smoke"        : self._smoke_count >= cfg.FIRE_CONFIRM_FRAMES,
            "fire_region"  : self._fire_region,
            "smoke_region" : self._smoke_region,
        }


# ==============================================
#  4. ZONES INTERDITES (ROI)
# ==============================================

class ZoneDetector:
    def __init__(self, frame_w: int, frame_h: int):
        self.frame_w = frame_w
        self.frame_h = frame_h
        self.zones = self._build_zones()

    def _build_zones(self):
        zones = []
        for z in cfg.ROI_ZONES:
            pts = np.array([
                [int(x * self.frame_w), int(y * self.frame_h)]
                for x, y in z["points"]
            ], dtype=np.int32)
            zones.append({**z, "pts_px": pts})
        return zones

    def check_person(self, cx: int, cy: int) -> list[str]:
        """Retourne la liste des noms de zones où se trouve le centre."""
        violated = []
        for z in self.zones:
            if cv2.pointPolygonTest(z["pts_px"], (cx, cy), False) >= 0:
                violated.append(z["name"])
        return violated

    def draw_zones(self, frame: np.ndarray, active_zones: set = None):
        overlay = frame.copy()
        for z in self.zones:
            is_active = active_zones and z["name"] in active_zones
            color = (0, 0, 255) if is_active else z["color"]
            alpha = 0.35 if is_active else 0.15
            cv2.fillPoly(overlay, [z["pts_px"]], color)
            cv2.addWeighted(overlay, alpha, frame, 1-alpha, 0, frame)
            cv2.polylines(frame, [z["pts_px"]], True, color, 2)
            cx_z = int(np.mean(z["pts_px"][:, 0]))
            cy_z = int(np.mean(z["pts_px"][:, 1]))
            cv2.putText(frame, z["name"], (cx_z-40, cy_z),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1)
        return frame
