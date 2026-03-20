"""
camera/instance.py
Cycle de vie d'une caméra individuelle :
  capture → inférence (via core.inference) → annotation → alerte → stream.
"""
import time
import threading
import cv2
import numpy as np
from collections import deque
from datetime import datetime

from core.config    import THREAT_REGISTRY, GLOBAL_CONFIG
from core.inference import run_parallel
from camera.annotator import annotate
from threats import alerts as threat_alerts


class CameraInstance:
    """Représente une caméra active avec sa boucle de traitement dédiée."""

    def __init__(self, cam_id: str, source, source_type: str):
        self.cam_id      = cam_id
        self.source      = source
        self.source_type = source_type

        self.active          = False
        self._cap            = None
        self._thread         = None
        self._lock           = threading.Lock()
        self._current_frame  = None
        self._last_annotated = None     # dernière frame annotée (réutilisée entre inférences)

        self.stats = {
            'fps':          0.0,
            'total_frames': 0,
            'start_time':   None,
            'status':       'stopped',
            'threats':      {t: False for t in THREAT_REGISTRY},
            'detections':   {},
        }

        self._fps_buf  = deque(maxlen=30)
        self._prev_t   = 0.0
        self.detection_history = deque(maxlen=100)

        # Tampon pré-événement (frames brutes pour le clip)
        self._pre_buffer = deque(maxlen=90)

        # Etat d'enregistrement indépendant par type de menace
        self._threat_state = {
            t: {
                'recording':      False,
                'post_frames':    [],
                'post_remaining': 0,
                'current_alert':  None,
                'last_t':         0.0,
            }
            for t in THREAT_REGISTRY
        }

    # ── Démarrage ──────────────────────────────────────────────────────────────
    def start(self) -> dict:
        with self._lock:
            if self.active:
                return {'success': False, 'message': 'Caméra déjà active'}

            src = self.source if self.source_type == 'url' else int(self.source)
            cap = cv2.VideoCapture(src, cv2.CAP_ANY)
            if not cap.isOpened():
                return {'success': False, 'message': f"Impossible d'ouvrir : {self.source}"}

            w, h = GLOBAL_CONFIG['resolution']
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_FPS,          GLOBAL_CONFIG['fps_limit'])
            cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)   # latence minimale

            self._cap    = cap
            self.active  = True
            self._prev_t = time.time()
            self.stats.update({
                'status':       'running',
                'start_time':   datetime.now().isoformat(),
                'total_frames': 0,
            })

            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            print(f"[CAM {self.cam_id}] Démarré — source={self.source}")
            return {'success': True, 'message': 'Caméra démarrée'}

    # ── Arrêt ──────────────────────────────────────────────────────────────────
    def stop(self) -> dict:
        with self._lock:
            if not self.active:
                return {'success': False, 'message': 'Caméra déjà arrêtée'}
            self.active = False
            if self._cap:
                self._cap.release()
                self._cap = None
            self._current_frame = None
            self.stats['status'] = 'stopped'
            print(f"[CAM {self.cam_id}] Arrêtée")
            return {'success': True, 'message': 'Caméra arrêtée'}

    # ── Boucle principale ──────────────────────────────────────────────────────
    def _loop(self):
        """
        Stratégie découplée capture / inférence :
          • Toutes les frames sont lues et publiées dans _current_frame.
          • L'inférence YOLO ne tourne que 1 frame sur `infer_every`.
          • Entre deux inférences, la dernière frame annotée est réutilisée
            (pas de frame brute visible → stream toujours fluide).
        """
        frame_idx   = 0
        infer_every = max(1, GLOBAL_CONFIG.get('infer_every', 2))

        while self.active:
            try:
                ret, frame = self._cap.read()
                if not ret:
                    time.sleep(0.02)
                    continue

                frame_idx += 1
                self._tick_fps()
                self._pre_buffer.append(frame)

                # ── Inférence parallèle ────────────────────────────────────────
                if frame_idx % infer_every == 0:
                    results = run_parallel(frame)
                    annotated, threat_info, all_dets, any_threat = annotate(
                        frame, results, self.cam_id, self.stats['fps']
                    )
                    self._last_annotated = annotated

                    # Mise à jour des stats
                    self.stats['detections'] = all_dets
                    self.stats['threats']    = {t: v['detected'] for t, v in threat_info.items()}

                    if any_threat:
                        self.detection_history.append({
                            'timestamp': datetime.now().isoformat(),
                            'objects':   all_dets,
                            'threats':   self.stats['threats'].copy(),
                        })

                    # ── Gestion alertes & enregistrements ─────────────────────
                    self._handle_threat_states(frame, threat_info, annotated)

                # ── Publication frame ──────────────────────────────────────────
                display = self._last_annotated if self._last_annotated is not None else frame
                with self._lock:
                    self._current_frame = display
                    self.stats['total_frames'] += 1

            except Exception as exc:
                print(f"[CAM {self.cam_id}] Erreur boucle : {exc}")
                time.sleep(0.1)

    # ── Gestion des états menaces ──────────────────────────────────────────────
    def _handle_threat_states(self, frame: np.ndarray, threat_info: dict, annotated: np.ndarray):
        for t_type, info in threat_info.items():
            state = self._threat_state[t_type]
            cfg   = THREAT_REGISTRY[t_type]

            # Enregistrement post-événement en cours
            if state['recording']:
                state['post_frames'].append(frame)
                state['post_remaining'] -= 1
                if state['post_remaining'] <= 0:
                    if state['current_alert'] is not None:
                        threading.Thread(
                            target=threat_alerts.write_clip,
                            args=(state['current_alert'], state['post_frames'].copy()),
                            daemon=True,
                        ).start()
                    state.update({
                        'recording': False, 'post_frames': [],
                        'post_remaining': 0, 'current_alert': None,
                    })

            # Déclenchement d'une nouvelle alerte
            if info['detected'] and not state['recording']:
                now = time.time()
                if now - state['last_t'] >= cfg['cooldown']:
                    state['last_t']      = now
                    alert                = threat_alerts.create(
                        t_type, self.cam_id, info['objects'], annotated)
                    state['current_alert']  = alert
                    state['recording']       = True
                    state['post_frames']     = list(self._pre_buffer)
                    state['post_remaining']  = cfg['post_frames']

    # ── Utilitaires ───────────────────────────────────────────────────────────
    def _tick_fps(self) -> None:
        now  = time.time()
        fps  = 1.0 / (now - self._prev_t) if self._prev_t > 0 else 0.0
        self._prev_t = now
        self._fps_buf.append(fps)
        if self._fps_buf:
            import numpy as np
            self.stats['fps'] = float(np.mean(self._fps_buf))

    def get_frame(self) -> np.ndarray:
        with self._lock:
            if self._current_frame is None:
                blank = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(blank, f"CAM {self.cam_id} — EN ATTENTE",
                            (60, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (60, 60, 60), 2)
                return blank
            return self._current_frame.copy()

    def get_stats(self) -> dict:
        s = self.stats.copy()
        s['cam_id'] = self.cam_id
        return s
