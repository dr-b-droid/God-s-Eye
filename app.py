"""
GOD'S EYE — Serveur de vidéosurveillance multi-menaces
Détecte simultanément : Violence (Yolo_nano_weights.pt) + Feu/Fumée (fire_best.pt)
"""

from flask import Flask, render_template, Response, jsonify, request, send_from_directory
from flask_cors import CORS
import cv2
import numpy as np
from ultralytics import YOLO
from collections import deque
import time
import threading
import json
import uuid
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

app = Flask(__name__)
CORS(app)

# ─────────────────────────────────────────────
#  Répertoires
# ─────────────────────────────────────────────
MODELS_DIR   = Path('yolomodels')
THREATS_DIR  = Path('threat_data')
CAMERAS_FILE = Path('cameras.json')

MODELS_DIR.mkdir(exist_ok=True)
THREATS_DIR.mkdir(exist_ok=True)

# ─────────────────────────────────────────────
#  Registre des modèles de menace
#  Chaque entrée définit un type de menace,
#  le modèle associé et les règles de déclenchement.
# ─────────────────────────────────────────────
THREAT_REGISTRY = {
    'violence': {
        'model_file':   'Yolo_nano_weights.pt',
        'label':        'Violence',
        'alert_text':   'VIOLENCE DÉTECTÉE',
        # 'keyword' : ne déclenche que sur les classes listées
        'trigger_mode': 'keyword',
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
        'overlay_bgr': (0,   0, 160),
        'cooldown':    10.0,
        'post_frames': 45,   # frames post-événement (~1,5 s à 30 fps)
    },
    'fire': {
        'model_file':   'fire_best.pt',
        'label':        'Incendie / Fumée',
        'alert_text':   'FEU / FUMÉE DÉTECTÉ',
        # 'any' : toute détection est une menace (modèle spécialisé)
        'trigger_mode': 'any',
        'trigger_kw': {
            'fire', 'smoke', 'flame', 'feu', 'fumee', 'fumée',
            'incendie', 'burning', 'fume',
        },
        'ignore_kw':   set(),
        'color_bgr':   (0, 128, 255),   # orange BGR
        'border_bgr':  (0, 100, 255),
        'overlay_bgr': (0,  80, 180),
        'cooldown':    12.0,
        'post_frames': 60,
    },
}

# ─────────────────────────────────────────────
#  Configuration globale
# ─────────────────────────────────────────────
GLOBAL_CONFIG = {
    'conf_threshold':  0.35,
    'enable_tracking': False,   # désactivé par défaut — tracking = +40 ms/frame
    'resolution':      [640, 480],
    'fps_limit':       30,
    'infer_size':      320,     # taille d'entrée YOLO (320 = x2 plus rapide que 640)
    'infer_every':     2,       # inférer 1 frame sur N, afficher toutes les frames
    'jpeg_quality':    75,      # qualité MJPEG stream
}

# ─────────────────────────────────────────────
#  Cache de modèles partagé
# ─────────────────────────────────────────────
_model_cache: dict = {}
_model_lock  = threading.Lock()


def get_model(model_name: str) -> YOLO:
    """Charge un modèle YOLO (cherche d'abord dans yolomodels/)."""
    with _model_lock:
        if model_name not in _model_cache:
            candidate = MODELS_DIR / model_name
            path = str(candidate) if candidate.exists() else model_name
            print(f"[YOLO] Chargement de {path} …")
            _model_cache[model_name] = YOLO(path)
            print(f"[YOLO] {model_name} prêt.")
        return _model_cache[model_name]


# ─────────────────────────────────────────────
#  Alertes menaces
# ─────────────────────────────────────────────
_threat_alerts: dict = {t: deque(maxlen=100) for t in THREAT_REGISTRY}
_threat_lock = threading.Lock()


def create_threat_alert(
    threat_type: str,
    cam_id: str,
    detections: dict,
    snapshot: np.ndarray,
) -> dict:
    """Crée une alerte, sauvegarde le snapshot et l'enregistre."""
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
        'video':      None,
    }

    with _threat_lock:
        _threat_alerts[threat_type].appendleft(alert)

    print(f"[{threat_type.upper()}] Alerte — CAM {cam_id} — {timestamp}")
    return alert


def write_threat_clip(alert: dict, frames: list):
    """Écrit un clip vidéo MP4 pour une alerte menace."""
    if not frames:
        return
    try:
        h, w   = frames[0].shape[:2]
        t_type = alert['type']
        cname  = f"{t_type}_clip_{alert['id']}.mp4"
        cpath  = THREATS_DIR / cname
        writer = cv2.VideoWriter(
            str(cpath),
            cv2.VideoWriter_fourcc(*'mp4v'),
            15, (w, h),
        )
        for f in frames:
            writer.write(f)
        writer.release()
        alert['video'] = f'/threat_data/{cname}'
        print(f"[{t_type.upper()}] Clip sauvegardé : {cpath}")
    except Exception as e:
        print(f"[THREAT] Erreur clip : {e}")


# ─────────────────────────────────────────────
#  Persistence caméras
# ─────────────────────────────────────────────
def load_cameras_config() -> list:
    if CAMERAS_FILE.exists():
        try:
            with open(CAMERAS_FILE, 'r', encoding='utf-8') as fh:
                return json.load(fh)
        except Exception:
            return []
    return []


def save_cameras_config(cameras: list):
    with open(CAMERAS_FILE, 'w', encoding='utf-8') as fh:
        json.dump(cameras, fh, indent=2, ensure_ascii=False)


# ─────────────────────────────────────────────
#  Pool de threads pour l'inférence parallèle
# ─────────────────────────────────────────────
_infer_executor = ThreadPoolExecutor(max_workers=len(THREAT_REGISTRY) + 1)


def _run_inference(threat_type: str, frame: np.ndarray, conf: float, tracking: bool):
    """Inférence d'un modèle de menace dans un thread séparé."""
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
    except Exception as e:
        print(f"[INFER/{threat_type}] Erreur : {e}")
        return threat_type, None


# ─────────────────────────────────────────────
#  CameraInstance — 1 caméra = 1 instance
# ─────────────────────────────────────────────
class CameraInstance:

    def __init__(self, cam_id: str, source, source_type: str):
        self.cam_id      = cam_id
        self.source      = source
        self.source_type = source_type

        self.active         = False
        self._cap           = None
        self._thread        = None
        self._lock          = threading.Lock()
        self._current_frame = None
        self._last_annotated = None   # dernière frame annotée (réutilisée entre inférences)

        self.stats = {
            'fps':           0.0,
            'total_frames':  0,
            'start_time':    None,
            'status':        'stopped',
            'threats':       {t: False for t in THREAT_REGISTRY},
            'detections':    {},
        }
        self._fps_buf  = deque(maxlen=30)
        self._prev_t   = 0.0
        self.detection_history = deque(maxlen=100)

        # Tampon pré-événement partagé
        self._pre_buffer = deque(maxlen=90)

        # État d'enregistrement par type de menace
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

    # ── Démarrage ──────────────────────────────
    def start(self) -> dict:
        with self._lock:
            if self.active:
                return {'success': False, 'message': 'Caméra déjà active'}

            src = self.source if self.source_type == 'url' else int(self.source)
            # Backend V4L2/DSHOW + MJPEG pour latence minimale
            cap = cv2.VideoCapture(src, cv2.CAP_ANY)
            if not cap.isOpened():
                return {'success': False,
                        'message': f"Impossible d'ouvrir la source : {self.source}"}

            w, h = GLOBAL_CONFIG['resolution']
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_FPS,          GLOBAL_CONFIG['fps_limit'])
            cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)   # ← clé : 1 seule frame en buffer OS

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

    # ── Arrêt ──────────────────────────────────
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

    # ── Boucle principale ─────────────────────
    def _loop(self):
        """
        Stratégie découplée :
        • Toutes les frames sont lues et immédiatement proposées au stream (fluidité max).
        • L'inférence YOLO ne tourne que 1 frame sur N (infer_every).
        • Entre deux inférences, on réaffiche la dernière frame annotée avec la
          boîte d'alerte superposée mais sans relancer YOLO.
        """
        frame_idx    = 0
        infer_every  = max(1, GLOBAL_CONFIG.get('infer_every', 2))

        while self.active:
            try:
                ret, frame = self._cap.read()
                if not ret:
                    time.sleep(0.02)
                    continue

                frame_idx += 1
                self._calc_fps()

                # Tampon pré-événement (frame brute, pas de copie lourde)
                self._pre_buffer.append(frame)

                # ── Frame d'inférence ──────────────────────
                if frame_idx % infer_every == 0:
                    conf     = GLOBAL_CONFIG['conf_threshold']
                    tracking = GLOBAL_CONFIG['enable_tracking']

                    # Soumettre les deux modèles en parallèle
                    futures = {
                        _infer_executor.submit(
                            _run_inference, t_type, frame, conf, tracking
                        ): t_type
                        for t_type in THREAT_REGISTRY
                    }
                    infer_results: dict = {}
                    for future in as_completed(futures):
                        t_type, res = future.result()
                        if res is not None:
                            infer_results[t_type] = res

                    annotated, threat_info = self._annotate_multi(frame, infer_results)
                    self._last_annotated = annotated

                    # ── Alertes & enregistrements ──────────
                    for t_type, info in threat_info.items():
                        state = self._threat_state[t_type]
                        cfg   = THREAT_REGISTRY[t_type]

                        if state['recording']:
                            state['post_frames'].append(frame)
                            state['post_remaining'] -= 1
                            if state['post_remaining'] <= 0:
                                if state['current_alert'] is not None:
                                    threading.Thread(
                                        target=write_threat_clip,
                                        args=(state['current_alert'], state['post_frames'].copy()),
                                        daemon=True,
                                    ).start()
                                state.update({'recording': False, 'post_frames': [],
                                              'post_remaining': 0, 'current_alert': None})

                        if info['detected'] and not state['recording']:
                            now = time.time()
                            if now - state['last_t'] >= cfg['cooldown']:
                                state['last_t']      = now
                                alert                = create_threat_alert(
                                    t_type, self.cam_id, info['objects'], annotated)
                                state['current_alert']  = alert
                                state['recording']       = True
                                state['post_frames']     = list(self._pre_buffer)
                                state['post_remaining']  = cfg['post_frames']

                # ── Mise à jour frame courante ──────────────
                # On utilise la dernière annotation disponible pour ne pas afficher
                # une frame brute entre deux inférences.
                display = self._last_annotated if self._last_annotated is not None else frame
                with self._lock:
                    self._current_frame = display
                    self.stats['total_frames'] += 1

            except Exception as e:
                print(f"[CAM {self.cam_id}] Erreur boucle : {e}")
                time.sleep(0.1)

    # ── Annotation multi-modèles ──────────────
    def _annotate_multi(self, frame: np.ndarray, results_by_type: dict):
        """
        Annotation optimisée :
        - Suppression de l'overlay par boîte (addWeighted est lent en boucle)
        - Un seul overlay global si menace détectée
        - HUD minimal pour réduire les appels putText
        """
        out         = frame.copy()
        all_dets    = {}
        threat_info = {t: {'detected': False, 'objects': {}} for t in THREAT_REGISTRY}

        for t_type, result in results_by_type.items():
            if result is None or result.boxes is None or not len(result.boxes):
                continue

            cfg       = THREAT_REGISTRY[t_type]
            model     = get_model(cfg['model_file'])
            boxes     = result.boxes.xyxy.cpu().numpy()
            confs     = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            track_ids = (result.boxes.id.cpu().numpy().astype(int)
                         if result.boxes.id is not None else None)

            for i, (box, conf, cid) in enumerate(zip(boxes, confs, class_ids)):
                x1, y1, x2, y2 = map(int, box)
                name       = model.names[cid]
                name_lower = name.lower()
                tid        = track_ids[i] if track_ids is not None else None

                if cfg['trigger_mode'] == 'any':
                    is_threat = name_lower not in cfg['ignore_kw']
                else:
                    is_threat = (name_lower in cfg['trigger_kw']
                                 and name_lower not in cfg['ignore_kw'])
                if not is_threat:
                    continue

                color = cfg['color_bgr']
                all_dets[f"[{t_type}] {name}"] = all_dets.get(f"[{t_type}] {name}", 0) + 1
                threat_info[t_type]['objects'][name] = threat_info[t_type]['objects'].get(name, 0) + 1
                threat_info[t_type]['detected'] = True

                # Boîte + label (sans overlay par boîte)
                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                label_str = f"#{tid} {name} {conf:.2f}" if tid else f"{name} {conf:.2f}"
                (tw, th), _ = cv2.getTextSize(label_str, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                cv2.rectangle(out, (x1, y1 - th - 6), (x1 + tw + 2, y1), color, -1)
                cv2.putText(out, label_str, (x1 + 1, y1 - 3),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Overlay global menace (1 seul addWeighted par frame si alerte)
        h_f, w_f = out.shape[:2]
        any_threat = any(v['detected'] for v in threat_info.values())
        if any_threat:
            ovl = out.copy()
            y_txt = h_f - 20
            for t_type, info in threat_info.items():
                if info['detected']:
                    cfg = THREAT_REGISTRY[t_type]
                    cv2.rectangle(ovl, (0, 0), (w_f - 1, h_f - 1), cfg['border_bgr'], 8)
                    cv2.putText(ovl, cfg['alert_text'], (10, y_txt),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, cfg['border_bgr'], 2)
                    y_txt -= 30
            cv2.addWeighted(ovl, 0.85, out, 0.15, 0, out)

        # HUD compact (1 seul rectangle + 2 textes)
        fps_val   = self.stats['fps']
        fps_color = (0, 255, 0) if fps_val > 20 else (0, 165, 255) if fps_val > 10 else (0, 0, 255)
        cv2.rectangle(out, (0, 0), (200, 50), (0, 0, 0), -1)
        cv2.addWeighted(out[:50, :200], 0.4, np.zeros((50, 200, 3), np.uint8), 0, 0, out[:50, :200])
        cv2.putText(out, f"CAM {self.cam_id}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (56, 189, 248), 1)
        cv2.putText(out, f"FPS {fps_val:.0f}", (6, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.5,  fps_color, 1)

        # Stats
        self.stats['detections'] = all_dets
        self.stats['fps']        = float(np.mean(self._fps_buf)) if self._fps_buf else 0.0
        self.stats['threats']    = {t: v['detected'] for t, v in threat_info.items()}

        if any_threat:
            self.detection_history.append({
                'timestamp': datetime.now().isoformat(),
                'objects':   all_dets,
                'threats':   self.stats['threats'].copy(),
            })

        return out, threat_info

    # ── Utilitaires ───────────────────────────
    def _calc_fps(self) -> float:
        now = time.time()
        fps = 1.0 / (now - self._prev_t) if self._prev_t > 0 else 0.0
        self._prev_t = now
        self._fps_buf.append(fps)
        return float(np.mean(self._fps_buf))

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


# ─────────────────────────────────────────────
#  Gestionnaire multi-caméras
# ─────────────────────────────────────────────
class CameraManager:
    def __init__(self):
        self._cameras: dict[str, CameraInstance] = {}
        self._lock = threading.Lock()

    def start(self, cam_id: str, source, source_type: str) -> dict:
        with self._lock:
            if cam_id in self._cameras and self._cameras[cam_id].active:
                return {'success': False, 'message': f'Caméra {cam_id} déjà active'}
            cam    = CameraInstance(cam_id, source, source_type)
            result = cam.start()
            if result['success']:
                self._cameras[cam_id] = cam
            return result

    def stop(self, cam_id: str) -> dict:
        with self._lock:
            if cam_id not in self._cameras:
                return {'success': False, 'message': f'Caméra {cam_id} introuvable'}
            result = self._cameras[cam_id].stop()
            if result['success']:
                del self._cameras[cam_id]
            return result

    def get_frame(self, cam_id: str) -> np.ndarray:
        cam = self._cameras.get(cam_id)
        if cam is None:
            blank = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(blank, f"CAM {cam_id} — INCONNUE",
                        (80, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (40, 40, 40), 2)
            return blank
        return cam.get_frame()

    def get_stats(self, cam_id: str) -> dict:
        cam = self._cameras.get(cam_id)
        return cam.get_stats() if cam else {'cam_id': cam_id, 'status': 'stopped'}

    def get_all_stats(self) -> list:
        return [c.get_stats() for c in self._cameras.values()]

    def get_history(self, cam_id: str) -> list:
        cam = self._cameras.get(cam_id)
        return list(cam.detection_history) if cam else []

    def stop_all(self) -> dict:
        ids = list(self._cameras.keys())
        for cam_id in ids:
            self._cameras[cam_id].stop()
        self._cameras.clear()
        return {'success': True, 'stopped': ids}


manager = CameraManager()


# ─────────────────────────────────────────────
#  Flux MJPEG
# ─────────────────────────────────────────────
def generate_stream(cam_id: str):
    quality      = GLOBAL_CONFIG.get('jpeg_quality', 75)
    encode_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    while True:
        frame = manager.get_frame(cam_id)
        ret, buf = cv2.imencode('.jpg', frame, encode_params)
        if not ret:
            continue
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
               + buf.tobytes() + b'\r\n')
        time.sleep(0.020)   # ~50 fps max côté stream


# ─────────────────────────────────────────────
#  Routes Flask
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/video_feed')
def video_feed():
    cam_id = request.args.get('cam_id', '')
    if not cam_id:
        return jsonify({'error': 'cam_id manquant'}), 400
    return Response(generate_stream(cam_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/start', methods=['POST'])
def api_start():
    data        = request.json or {}
    cam_id      = data.get('cam_id', '')
    source      = data.get('source', 0)
    source_type = data.get('source_type', 'index')

    if not cam_id:
        return jsonify({'success': False, 'message': 'cam_id manquant'}), 400

    if source_type == 'index':
        try:
            source = int(source)
        except (ValueError, TypeError):
            source = 0

    return jsonify(manager.start(cam_id, source, source_type))


@app.route('/api/stop', methods=['POST'])
def api_stop():
    data   = request.json or {}
    cam_id = data.get('cam_id', '')
    if not cam_id:
        return jsonify({'success': False, 'message': 'cam_id manquant'}), 400
    return jsonify(manager.stop(cam_id))


@app.route('/api/stop_all', methods=['POST'])
def api_stop_all():
    return jsonify(manager.stop_all())


@app.route('/api/stats')
def api_stats():
    cam_id = request.args.get('cam_id')
    if cam_id:
        return jsonify(manager.get_stats(cam_id))
    return jsonify(manager.get_all_stats())


@app.route('/api/history')
def api_history():
    cam_id = request.args.get('cam_id', '')
    return jsonify(manager.get_history(cam_id))


@app.route('/api/config', methods=['GET', 'POST'])
def api_config():
    if request.method == 'POST':
        data = request.json or {}
        allowed = {'conf_threshold', 'enable_tracking', 'resolution',
                   'fps_limit', 'infer_size', 'infer_every', 'jpeg_quality'}
        for k, v in data.items():
            if k in allowed:
                GLOBAL_CONFIG[k] = v
        return jsonify({'success': True, 'config': GLOBAL_CONFIG})
    return jsonify({'config': GLOBAL_CONFIG})


# ── Alertes menaces ─────────────────────────

@app.route('/api/threats')
def api_threats():
    """Retourne toutes les alertes, optionnellement filtrées par type."""
    t_filter = request.args.get('type')  # 'violence' | 'fire' | None

    with _threat_lock:
        if t_filter and t_filter in _threat_alerts:
            alerts = list(_threat_alerts[t_filter])
        else:
            # Toutes les alertes, triées par timestamp décroissant
            all_a = []
            for t_list in _threat_alerts.values():
                all_a.extend(list(t_list))
            alerts = sorted(all_a, key=lambda a: a['timestamp'], reverse=True)

        counts = {t: len(list(d)) for t, d in _threat_alerts.items()}

    return jsonify({
        'alerts': alerts,
        'counts': counts,
        'total':  sum(counts.values()),
    })


@app.route('/api/threats/clear', methods=['POST'])
def api_clear_threats():
    t_type = (request.json or {}).get('type')
    with _threat_lock:
        if t_type and t_type in _threat_alerts:
            _threat_alerts[t_type].clear()
        else:
            for d in _threat_alerts.values():
                d.clear()
    return jsonify({'success': True})


# Compat rétro — renvoie les alertes violence seulement
@app.route('/api/violence_alerts')
def api_violence_alerts():
    with _threat_lock:
        alerts = list(_threat_alerts.get('violence', []))
    return jsonify({'alerts': alerts, 'count': len(alerts)})


@app.route('/api/violence_alerts/clear', methods=['POST'])
def api_clear_violence():
    with _threat_lock:
        _threat_alerts.get('violence', deque()).clear()
    return jsonify({'success': True})


# ── Modèles disponibles ─────────────────────

@app.route('/api/models')
def api_models():
    """Retourne les modèles standard + personnalisés dans yolomodels/."""
    standard = [
        {'name': 'yolov8n.pt', 'description': 'Nano — Ultra rapide',       'speed': 5, 'custom': False},
        {'name': 'yolov8s.pt', 'description': 'Small — Equilibré',          'speed': 4, 'custom': False},
        {'name': 'yolov8m.pt', 'description': 'Medium — Compromis optimal', 'speed': 3, 'custom': False},
        {'name': 'yolov8l.pt', 'description': 'Large — Haute précision',    'speed': 2, 'custom': False},
        {'name': 'yolov8x.pt', 'description': 'XL — Précision maximale',    'speed': 1, 'custom': False},
    ]
    custom = []
    if MODELS_DIR.exists():
        for f in sorted(MODELS_DIR.iterdir()):
            if f.suffix in ('.pt', '.onnx', '.torchscript'):
                desc = f.stem
                if 'violence' in f.name.lower() or 'nano_weights' in f.name.lower():
                    desc = 'Threat — Détection de Violence'
                elif 'fire' in f.name.lower():
                    desc = 'Threat — Détection Incendie / Fumée'
                custom.append({'name': f.name, 'description': desc, 'speed': 5, 'custom': True})
    return jsonify({'models': standard + custom})


# ── Persistence caméras ─────────────────────

@app.route('/api/cameras', methods=['GET'])
def api_get_cameras():
    return jsonify(load_cameras_config())


@app.route('/api/cameras/save', methods=['POST'])
def api_save_cameras():
    data = request.json
    if not isinstance(data, list):
        return jsonify({'success': False, 'message': 'Format attendu : liste JSON'}), 400
    save_cameras_config(data)
    return jsonify({'success': True, 'saved': len(data)})


# ── Threat data (snapshots / clips) ─────────

@app.route('/threat_data/<path:filename>')
def serve_threat_data(filename):
    return send_from_directory(str(THREATS_DIR.resolve()), filename)

# Compat rétro
@app.route('/violence_data/<path:filename>')
def serve_violence_data(filename):
    return send_from_directory(str(THREATS_DIR.resolve()), filename)


# ── Info registre menaces ────────────────────

@app.route('/api/threat_types')
def api_threat_types():
    """Retourne les types de menaces configurés (pour le frontend dynamique)."""
    return jsonify({
        t: {
            'label':      cfg['label'],
            'alert_text': cfg['alert_text'],
            'model_file': cfg['model_file'],
        }
        for t, cfg in THREAT_REGISTRY.items()
    })


# ─────────────────────────────────────────────
#  Pré-chargement des modèles au démarrage
# ─────────────────────────────────────────────
def _preload_models():
    for t_type, cfg in THREAT_REGISTRY.items():
        try:
            get_model(cfg['model_file'])
        except Exception as e:
            print(f"[WARN] Impossible de charger le modèle {t_type} ({cfg['model_file']}): {e}")


# ─────────────────────────────────────────────
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  GOD'S EYE — DÉTECTION MULTI-MENACES")
    print("=" * 60)
    print(f"  Modèles  : {MODELS_DIR.resolve()}/")
    print(f"  Menaces  : {THREATS_DIR.resolve()}/")
    print(f"  Caméras  : {CAMERAS_FILE.resolve()}")
    for t, cfg in THREAT_REGISTRY.items():
        print(f"  [{t.upper():10s}] {cfg['model_file']}")
    print("  URL      : http://localhost:5000")
    print("=" * 60 + "\n")

    # Pré-charger tous les modèles de menace en arrière-plan
    threading.Thread(target=_preload_models, daemon=True).start()

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)