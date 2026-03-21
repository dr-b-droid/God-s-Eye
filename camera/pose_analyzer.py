"""
camera/pose_analyzer.py
Analyse posturale via les 17 keypoints YOLO Pose (format COCO).
Thread-safe. Détecte trois états par personne trackée :
  • normal      — debout ou assis, aucun risque
  • falling     — chute en cours (axe corp incliné + vélocité verticale)
  • lying_still — personne horizontale et immobile (inconscience potentielle)

Keypoints COCO :
  0  nose   1  l_eye   2  r_eye   3  l_ear   4  r_ear
  5  l_sh   6  r_sh    7  l_elb   8  r_elb   9  l_wr  10  r_wr
  11 l_hip  12 r_hip   13 l_kn   14  r_kn   15  l_ank 16  r_ank
"""
from __future__ import annotations

import math
import threading
import numpy as np
from collections import deque
from dataclasses import dataclass, field
from typing import Literal

# ── Seuils configurables ───────────────────────────────────────────────────
# Tous les angles sont en degrés ; 90° = parfaitement vertical.
CFG: dict = {
    # Angle axe (épaules→hanches) / horizontale
    'angle_standing_min':    55.0,   # au-dessus → "debout"
    'angle_falling_max':     38.0,   # en dessous → "horizontal"

    # Ratio bounding-box largeur/hauteur
    'bbox_ratio_standing':   0.65,   # > valeur → potentiellement couché
    'bbox_ratio_lying':      0.82,   # > valeur → clairement couché

    # Vélocité verticale des hanches (px/frame, percentile 75 sur fenêtre)
    'velocity_fall_thresh':  14.0,   # seuil bas  → chute lente
    'velocity_fall_strong':  30.0,   # seuil haut → chute rapide

    # Durées (frames)
    'horizontal_frames_min':  6,     # frames horiz. min avant "falling"
    'still_frames_thresh':   30,     # frames horiz+immobile → "lying_still"
    'miss_frames_max':       40,     # frames absentes → suppression état

    # Immobilité : variance max du centroïde keypoints sur fenêtre glissante
    'still_variance_max':    7.0,

    # Confiance min d'un keypoint pour être utilisé dans les calculs
    'conf_kp_min':           0.35,

    # Cooldowns entre alertes (frames)
    'cooldown_falling':      50,
    'cooldown_lying':       100,
}

# Connexions squelette COCO utilisées pour le dessin
SKELETON: list[tuple[int, int]] = [
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12),
    (11, 13), (13, 15), (12, 14), (14, 16),
    (0, 5), (0, 6),
]

PoseState = Literal['normal', 'falling', 'lying_still']


# ── État par personne ──────────────────────────────────────────────────────
@dataclass
class _PersonState:
    track_id:           int
    state:              PoseState = 'normal'
    prev_state:         PoseState = 'normal'
    horizontal_frames:  int       = 0        # frames consécutives horizontales
    still_frames:       int       = 0        # frames consécutives immobiles+horiz
    missed_frames:      int       = 0        # frames sans détection
    cooldown_falling:   int       = 0
    cooldown_lying:     int       = 0
    hip_y_buf:    deque = field(default_factory=lambda: deque(maxlen=12))
    centroid_buf: deque = field(default_factory=lambda: deque(maxlen=14))


# ── Analyseur principal ────────────────────────────────────────────────────
class PoseAnalyzer:
    """
    Maintient un état postural par track_id.
    Thread-safe via RLock.
    Méthode publique principale : update(pose_result) → list[Incident].
    """

    def __init__(self):
        self._states: dict[int, _PersonState] = {}
        self._lock = threading.RLock()

    # ── API publique ───────────────────────────────────────────────────────

    def update(self, pose_result) -> list[dict]:
        """
        Met à jour les états à partir d'un résultat YOLO Pose.

        Retourne la liste des incidents à émettre en alerte :
        [{ 'track_id', 'state', 'confidence', 'bbox':(x1,y1,x2,y2),
           'keypoints': np.ndarray (17,3) }]
        """
        if pose_result is None:
            return []

        boxes     = getattr(pose_result, 'boxes',     None)
        keypoints = getattr(pose_result, 'keypoints', None)

        if boxes is None or keypoints is None or len(boxes) == 0:
            with self._lock:
                self._age_missing(set())
            return []

        kps_data   = keypoints.data.cpu().numpy()        # (N, 17, 3)
        boxes_xyxy = boxes.xyxy.cpu().numpy()             # (N, 4)
        if boxes.id is not None:
            track_ids = boxes.id.cpu().numpy().astype(int)
        else:
            track_ids = np.arange(len(boxes), dtype=int)

        incidents  = []
        active_ids = set(int(tid) for tid in track_ids)

        with self._lock:
            for i in range(len(boxes)):
                tid  = int(track_ids[i])
                kps  = kps_data[i]       # (17, 3)
                bbox = boxes_xyxy[i]     # (4,)

                ps = self._get_or_create(tid)
                ps.missed_frames = 0

                new_state, conf = self._classify(kps, bbox, ps)
                inc = self._apply_transition(ps, new_state, conf, kps, bbox)
                if inc:
                    incidents.append(inc)

            self._age_missing(active_ids)

        return incidents

    def get_all_states(self) -> dict[int, PoseState]:
        """Retourne un snapshot {track_id: state} sans lock prolongé."""
        with self._lock:
            return {tid: ps.state for tid, ps in self._states.items()}

    def reset(self) -> None:
        with self._lock:
            self._states.clear()

    # ── Classification ─────────────────────────────────────────────────────

    def _classify(self,
                  kps: np.ndarray,
                  bbox: np.ndarray,
                  ps: _PersonState) -> tuple[PoseState, float]:
        """Détermine l'état postural et un score de confiance [0, 1]."""

        # 1. Angle axial
        angle    = _body_angle(kps)
        bb_ratio = _bbox_ratio(bbox)

        # 2. Vélocité verticale des hanches
        hip_y = _weighted_midpoint_y(kps, 11, 12)
        ps.hip_y_buf.append(hip_y)
        velocity = _vertical_velocity(ps.hip_y_buf)

        # 3. Immobilité du centroïde
        centroid = _visible_centroid(kps)
        ps.centroid_buf.append(centroid)
        is_still = _is_still(ps.centroid_buf)

        # 4. Décision horizontalité
        is_horizontal = _is_horizontal(angle, bb_ratio)

        # 5. Compteurs temporels
        if is_horizontal:
            ps.horizontal_frames = min(ps.horizontal_frames + 1, 200)
        else:
            # Décroissance lente : permet de courts passages verticaux
            ps.horizontal_frames = max(0, ps.horizontal_frames - 3)

        if is_horizontal and is_still:
            ps.still_frames = min(ps.still_frames + 1, 200)
        else:
            ps.still_frames = max(0, ps.still_frames - 2)

        # ── Règles de décision (ordre : plus grave en premier) ──────────────
        sf  = CFG['still_frames_thresh']
        hf  = CFG['horizontal_frames_min']
        vft = CFG['velocity_fall_thresh']
        vfs = CFG['velocity_fall_strong']

        # Cas 1 : LYING_STILL — horizontal + immobile suffisamment longtemps
        if ps.still_frames >= sf and ps.horizontal_frames >= sf:
            conf = min(1.0, 0.55 + 0.45 * min(ps.still_frames - sf, sf) / sf)
            return 'lying_still', conf

        # Cas 2 : FALLING rapide — forte vélocité verticale + horizontal
        if is_horizontal and velocity >= vfs:
            conf = min(1.0, velocity / (vfs * 1.5))
            return 'falling', conf

        # Cas 3 : FALLING lente — incliné + vélocité modérée
        if is_horizontal and velocity >= vft and ps.horizontal_frames >= hf:
            conf = 0.4 + 0.4 * (velocity - vft) / max(vfs - vft, 1)
            return 'falling', min(0.85, conf)

        # Cas 4 : FALLING douce — horizontal persistant sans vélocité notable
        if ps.horizontal_frames >= hf * 2:
            conf = min(0.7, 0.35 + 0.025 * ps.horizontal_frames)
            return 'falling', conf

        return 'normal', 1.0

    # ── Transitions et cooldowns ───────────────────────────────────────────

    def _apply_transition(self,
                          ps: _PersonState,
                          new_state: PoseState,
                          conf: float,
                          kps: np.ndarray,
                          bbox: np.ndarray) -> dict | None:
        """Gère les cooldowns et retourne l'incident à émettre (ou None)."""
        ps.prev_state = ps.state
        ps.state      = new_state

        if ps.cooldown_falling  > 0: ps.cooldown_falling  -= 1
        if ps.cooldown_lying    > 0: ps.cooldown_lying    -= 1

        emit = None

        if new_state == 'lying_still' and ps.cooldown_lying == 0:
            emit = _make_incident(ps.track_id, new_state, conf, kps, bbox)
            ps.cooldown_lying = CFG['cooldown_lying']

        elif new_state == 'falling' \
                and ps.prev_state != 'falling' \
                and ps.cooldown_falling == 0:
            emit = _make_incident(ps.track_id, new_state, conf, kps, bbox)
            ps.cooldown_falling = CFG['cooldown_falling']

        return emit

    # ── Helpers internes ───────────────────────────────────────────────────

    def _get_or_create(self, tid: int) -> _PersonState:
        if tid not in self._states:
            self._states[tid] = _PersonState(track_id=tid)
        return self._states[tid]

    def _age_missing(self, active_ids: set) -> None:
        to_delete = []
        for tid, ps in self._states.items():
            if tid not in active_ids:
                ps.missed_frames += 1
                if ps.missed_frames > CFG['miss_frames_max']:
                    to_delete.append(tid)
        for tid in to_delete:
            del self._states[tid]


# ── Helpers géométriques (fonctions pures, sans état) ─────────────────────

def _body_angle(kps: np.ndarray) -> float | None:
    """
    Angle de l'axe (milieu épaules → milieu hanches) par rapport à l'horizontal.
    Retourne None si les keypoints manquent de confiance.
    """
    c = CFG['conf_kp_min']
    l_sh, r_sh = kps[5], kps[6]
    l_hp, r_hp = kps[11], kps[12]

    sh_ok = l_sh[2] >= c or r_sh[2] >= c
    hp_ok = l_hp[2] >= c or r_hp[2] >= c
    if not sh_ok or not hp_ok:
        return None

    def wm(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
        w = a[2] + b[2] + 1e-9
        return (a[0] * a[2] + b[0] * b[2]) / w, (a[1] * a[2] + b[1] * b[2]) / w

    sx, sy = wm(l_sh, r_sh)
    hx, hy = wm(l_hp, r_hp)
    dx, dy = hx - sx, hy - sy

    if abs(dx) < 1.0 and abs(dy) < 1.0:
        return None

    # atan2 donne l'angle par rapport à l'axe X (horizontal)
    # Pour une personne debout, dy >> dx → angle proche de 90°
    return abs(math.degrees(math.atan2(abs(dy), max(abs(dx), 1e-6))))


def _bbox_ratio(bbox: np.ndarray) -> float:
    """Ratio largeur/hauteur de la bounding box."""
    x1, y1, x2, y2 = bbox
    w = max(float(x2 - x1), 1.0)
    h = max(float(y2 - y1), 1.0)
    return w / h


def _is_horizontal(angle: float | None, bb_ratio: float) -> bool:
    """Vrai si la posture paraît horizontale."""
    if angle is not None and angle < CFG['angle_falling_max']:
        return True
    if bb_ratio > CFG['bbox_ratio_lying']:
        return True
    # Heuristique mixte : angle un peu bas ET bbox un peu large
    if angle is not None \
            and angle < CFG['angle_standing_min'] \
            and bb_ratio > CFG['bbox_ratio_standing']:
        return True
    return False


def _weighted_midpoint_y(kps: np.ndarray, idx_a: int, idx_b: int) -> float:
    """Milieu Y pondéré par la confiance de deux keypoints."""
    c  = CFG['conf_kp_min']
    ka, kb = kps[idx_a], kps[idx_b]
    if ka[2] >= c and kb[2] >= c:
        return float((ka[1] + kb[1]) / 2.0)
    elif ka[2] >= c:
        return float(ka[1])
    elif kb[2] >= c:
        return float(kb[1])
    return 0.0


def _vertical_velocity(buf: deque) -> float:
    """
    Vélocité verticale robuste (percentile 75 des déplacements absolus).
    Insensible aux outliers de détection.
    """
    if len(buf) < 4:
        return 0.0
    arr    = np.asarray(list(buf), dtype=np.float32)
    deltas = np.abs(np.diff(arr))
    return float(np.percentile(deltas, 75))


def _visible_centroid(kps: np.ndarray) -> np.ndarray:
    """Centroïde des keypoints visibles (conf ≥ seuil)."""
    c   = CFG['conf_kp_min']
    vis = kps[kps[:, 2] >= c][:, :2]
    return vis.mean(axis=0) if len(vis) > 0 else np.zeros(2, dtype=np.float32)


def _is_still(buf: deque) -> bool:
    """Vrai si le centroïde n'a quasi pas bougé sur la fenêtre."""
    if len(buf) < 6:
        return False
    arr = np.asarray(list(buf), dtype=np.float32)
    return float(np.var(arr)) < CFG['still_variance_max']


def _make_incident(track_id: int,
                   state: PoseState,
                   conf: float,
                   kps: np.ndarray,
                   bbox: np.ndarray) -> dict:
    return {
        'track_id':   track_id,
        'state':      state,
        'confidence': round(float(conf), 3),
        'bbox':       tuple(int(v) for v in bbox),
        'keypoints':  kps.copy(),
    }
