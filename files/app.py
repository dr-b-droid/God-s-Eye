"""
GOD'S EYE — Backend Multi-Caméras
· Modèles YOLO chargés depuis le dossier yolomodels/
· Persistance des caméras dans cameras.json
· Détection de violence avec alertes, snapshots et clips vidéo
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

app = Flask(__name__)
CORS(app)

# ─────────────────────────────────────────────
#  Répertoires & fichiers
# ─────────────────────────────────────────────
MODELS_DIR        = Path('yolomodels')
VIOLENCE_DATA_DIR = Path('violence_data')
CAMERAS_FILE      = Path('cameras.json')

MODELS_DIR.mkdir(exist_ok=True)
VIOLENCE_DATA_DIR.mkdir(exist_ok=True)

# ─────────────────────────────────────────────
#  Configuration globale partagée
# ─────────────────────────────────────────────
GLOBAL_CONFIG = {
    'model_name':      'yolov8n.pt',
    'conf_threshold':  0.3,
    'enable_tracking': True,
    'resolution':      [640, 480],
    'fps_limit':       30,
}

# Délai minimal entre deux alertes violence par caméra (secondes)
VIOLENCE_COOLDOWN = 10.0

# Classes considérées violentes pour les modèles YOLO standard
VIOLENCE_KEYWORDS = {
    'violence', 'fight', 'weapon', 'gun', 'knife', 'pistol',
    'rifle', 'assault', 'aggression', 'brawl',
}

# Cache de modèles partagé
_model_cache: dict = {}
_model_lock = threading.Lock()

# Alertes violence globales
_violence_alerts: deque = deque(maxlen=100)
_violence_lock = threading.Lock()


# ─────────────────────────────────────────────
#  Chargement modèles (yolomodels/ en priorité)
# ─────────────────────────────────────────────
def get_model(model_name: str) -> YOLO:
    """Charge un modèle YOLO, en cherchant d'abord dans yolomodels/."""
    with _model_lock:
        if model_name not in _model_cache:
            candidate = MODELS_DIR / model_name
            path = str(candidate) if candidate.exists() else model_name
            print(f"[YOLO] Chargement de {path} …")
            _model_cache[model_name] = YOLO(path)
            print(f"[YOLO] {model_name} prêt.")
        return _model_cache[model_name]


def is_violence_model(model_name: str) -> bool:
    """Retourne True si le modèle est dédié à la détection de violence."""
    lower = model_name.lower()
    return 'yolo_nano_weights' in lower or 'violence' in lower or 'fight' in lower


# ─────────────────────────────────────────────
#  Gestion des alertes violence
# ─────────────────────────────────────────────
def create_violence_alert(cam_id: str, detections: dict, snapshot: np.ndarray) -> dict:
    """Crée et enregistre une alerte violence (snapshot immédiat, vidéo async)."""
    alert_id  = uuid.uuid4().hex[:12]
    timestamp = datetime.now().isoformat()

    snap_name = f"snap_{alert_id}.jpg"
    cv2.imwrite(str(VIOLENCE_DATA_DIR / snap_name), snapshot)

    alert = {
        'id':         alert_id,
        'cam_id':     cam_id,
        'timestamp':  timestamp,
        'detections': detections,
        'snapshot':   f'/violence_data/{snap_name}',
        'video':      None,   # sera mis à jour quand le clip est prêt
    }
    with _violence_lock:
        _violence_alerts.appendleft(alert)

    print(f"[VIOLENCE] Alerte créée — CAM {cam_id} — {timestamp}")
    return alert


def write_violence_clip(alert: dict, frames: list):
    """Ecrit les frames dans un fichier MP4 et met à jour le champ 'video' de l'alerte."""
    if not frames:
        return
    try:
        h, w   = frames[0].shape[:2]
        cname  = f"clip_{alert['id']}.mp4"
        cpath  = VIOLENCE_DATA_DIR / cname
        writer = cv2.VideoWriter(
            str(cpath),
            cv2.VideoWriter_fourcc(*'mp4v'),
            15,
            (w, h),
        )
        for f in frames:
            writer.write(f)
        writer.release()
        alert['video'] = f'/violence_data/{cname}'
        print(f"[VIOLENCE] Clip sauvegardé : {cpath}")
    except Exception as e:
        print(f"[VIOLENCE] Erreur clip vidéo : {e}")


# ─────────────────────────────────────────────
#  Persistence des caméras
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
#  CameraInstance — 1 caméra = 1 instance
# ─────────────────────────────────────────────
class CameraInstance:
    # Classes dangereuves pour modèles standard (non spécialisés)
    VIOLENCE_CLASSES = {
        'violence', 'fight', 'weapon', 'gun', 'knife',
        'pistol', 'rifle', 'assault', 'aggression', 'brawl',
    }
    # Classes à ignorer sur le modèle violence (classes "non-violence")
    SAFE_CLASSES = {'safe', 'nonviolence', 'normal', 'no violence'}

    def __init__(self, cam_id: str, source, source_type: str):
        self.cam_id      = cam_id
        self.source      = source
        self.source_type = source_type

        self.active          = False
        self._cap            = None
        self._thread         = None
        self._lock           = threading.Lock()
        self._current_frame  = None

        self.stats = {
            'fps':           0.0,
            'objects_count': 0,
            'detections':    {},
            'total_frames':  0,
            'start_time':    None,
            'status':        'stopped',
        }
        self._fps_buf  = deque(maxlen=30)
        self._prev_t   = 0.0
        self.detection_history = deque(maxlen=100)

        # ── Violence ─────────────────────────────
        self._pre_buffer      = deque(maxlen=60)    # ~2 s de frames brutes avant l'évènement
        self._recording       = False               # en cours d'enregistrement post-évènement
        self._post_frames     = []                  # frames post-évènement
        self._post_remaining  = 0
        self._current_alert   = None
        self._last_violence_t = 0.0                 # timestamp de la dernière alerte

    # ── Démarrage ──────────────────────────────
    def start(self) -> dict:
        with self._lock:
            if self.active:
                return {'success': False, 'message': 'Caméra déjà active'}

            src = self.source if self.source_type == 'url' else int(self.source)
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                return {'success': False,
                        'message': f"Impossible d'ouvrir la source : {self.source}"}

            w, h = GLOBAL_CONFIG['resolution']
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_FPS, GLOBAL_CONFIG['fps_limit'])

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
        while self.active:
            try:
                ret, frame = self._cap.read()
                if not ret:
                    time.sleep(0.05)
                    continue

                fps   = self._calc_fps()
                model = get_model(GLOBAL_CONFIG['model_name'])

                # Alimentation du tampon pré-évènement
                self._pre_buffer.append(frame.copy())

                # Inférence YOLO
                if GLOBAL_CONFIG['enable_tracking']:
                    results = model.track(
                        frame,
                        conf=GLOBAL_CONFIG['conf_threshold'],
                        persist=True,
                        verbose=False,
                    )
                else:
                    results = model(
                        frame,
                        conf=GLOBAL_CONFIG['conf_threshold'],
                        verbose=False,
                    )

                annotated, violence_detected, violence_dets = self._annotate(
                    frame, results[0], fps
                )

                # ── Enregistrement post-évènement ──────
                if self._recording:
                    self._post_frames.append(frame.copy())
                    self._post_remaining -= 1
                    if self._post_remaining <= 0:
                        # Ecriture du clip vidéo en arrière-plan
                        if self._current_alert is not None:
                            all_frames = self._post_frames.copy()
                            alert = self._current_alert
                            threading.Thread(
                                target=write_violence_clip,
                                args=(alert, all_frames),
                                daemon=True,
                            ).start()
                        self._recording      = False
                        self._post_frames    = []
                        self._current_alert  = None

                # ── Déclenchement d'une nouvelle alerte ──
                if violence_detected and not self._recording:
                    now = time.time()
                    if now - self._last_violence_t >= VIOLENCE_COOLDOWN:
                        self._last_violence_t = now
                        alert = create_violence_alert(
                            self.cam_id,
                            violence_dets,
                            annotated.copy(),
                        )
                        self._current_alert  = alert
                        self._recording      = True
                        # Démarrer avec les frames pré-évènement
                        self._post_frames    = list(self._pre_buffer)
                        self._post_remaining = 45  # ~1,5 s de post-évènement à 30 fps

                with self._lock:
                    self._current_frame = annotated.copy()
                    self.stats['total_frames'] += 1

            except Exception as e:
                print(f"[CAM {self.cam_id}] Erreur boucle : {e}")
                time.sleep(0.1)

    # ── Annotation ────────────────────────────
    def _annotate(self, frame, result, fps):
        """Retourne (frame_annoté, violence_détectée, dict_détections_violence)."""
        out = frame.copy()
        detections: dict = {}
        count             = 0
        violence_detected = False
        violence_dets: dict = {}

        model_name      = GLOBAL_CONFIG['model_name']
        use_viol_model  = is_violence_model(model_name)
        model           = get_model(model_name)

        if result.boxes is not None and len(result.boxes):
            boxes     = result.boxes.xyxy.cpu().numpy()
            confs     = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            track_ids = (result.boxes.id.cpu().numpy().astype(int)
                         if result.boxes.id is not None else None)

            for i, (box, conf, cid) in enumerate(zip(boxes, confs, class_ids)):
                x1, y1, x2, y2 = map(int, box)
                name = model.names[cid]
                tid  = track_ids[i] if track_ids is not None else None

                # Déterminer si la détection est violente
                if use_viol_model:
                    is_violent = name.lower() not in self.SAFE_CLASSES
                else:
                    is_violent = name.lower() in self.VIOLENCE_CLASSES

                color = (0, 0, 220) if is_violent else self._color(cid)

                detections[name] = detections.get(name, 0) + 1
                count += 1

                if is_violent:
                    violence_detected = True
                    violence_dets[name] = violence_dets.get(name, 0) + 1

                # Rectangle de détection
                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                label = f"#{tid} {name} {conf:.2f}" if tid is not None else f"{name} {conf:.2f}"
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                cv2.rectangle(out, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
                cv2.putText(out, label, (x1 + 2, y1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

                # Fond rouge semi-transparent sur la zone violente
                if is_violent:
                    ovl = out.copy()
                    cv2.rectangle(ovl, (x1, y1), (x2, y2), (0, 0, 180), -1)
                    cv2.addWeighted(ovl, 0.18, out, 0.82, 0, out)

        self.stats['detections']    = detections
        self.stats['objects_count'] = count
        self.stats['fps']           = float(np.mean(self._fps_buf)) if self._fps_buf else 0.0

        if count > 0:
            self.detection_history.append({
                'timestamp': datetime.now().isoformat(),
                'count':     count,
                'objects':   detections,
            })

        # Bordure rouge + texte d'alerte si violence
        if violence_detected:
            h_f, w_f = out.shape[:2]
            cv2.rectangle(out, (0, 0), (w_f - 1, h_f - 1), (0, 0, 255), 6)
            cv2.putText(out, 'VIOLENCE DETECTEE', (10, h_f - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 255), 2)

        # HUD semi-transparent
        ovl = out.copy()
        cv2.rectangle(ovl, (0, 0), (280, 90), (0, 0, 0), -1)
        cv2.addWeighted(ovl, 0.65, out, 0.35, 0, out)

        fps_color = (0, 255, 0) if fps > 20 else (0, 165, 255) if fps > 10 else (0, 0, 255)
        cv2.putText(out, f"CAM {self.cam_id}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6,  (56, 189, 248), 2)
        cv2.putText(out, f"FPS: {fps:.1f}",    (8, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.55, fps_color, 1)
        cv2.putText(out, f"OBJ: {count}",      (8, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.5,  (255, 255, 255), 1)

        return out, violence_detected, violence_dets

    # ── Utilitaires ───────────────────────────
    def _calc_fps(self) -> float:
        now = time.time()
        fps = 1.0 / (now - self._prev_t) if self._prev_t > 0 else 0.0
        self._prev_t = now
        self._fps_buf.append(fps)
        return float(np.mean(self._fps_buf))

    @staticmethod
    def _color(class_id: int):
        np.random.seed(class_id)
        return tuple(map(int, np.random.randint(80, 255, 3)))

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
#  Générateur de flux MJPEG
# ─────────────────────────────────────────────
def generate_stream(cam_id: str):
    while True:
        frame = manager.get_frame(cam_id)
        ret, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
        if not ret:
            continue
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
               + buf.tobytes() + b'\r\n')
        time.sleep(0.033)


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
        for k, v in data.items():
            if k in GLOBAL_CONFIG:
                GLOBAL_CONFIG[k] = v
        if 'model_name' in data:
            threading.Thread(target=get_model, args=(data['model_name'],), daemon=True).start()
        return jsonify({'success': True, 'config': GLOBAL_CONFIG})
    return jsonify({'config': GLOBAL_CONFIG})


@app.route('/api/models')
def api_models():
    """Liste des modèles : standards + personnalisés dans yolomodels/."""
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
                if is_violence_model(f.name):
                    desc = 'Custom — Détection de Violence'
                else:
                    desc = f'Custom — {f.stem}'
                custom.append({
                    'name':        f.name,
                    'description': desc,
                    'speed':       5,
                    'custom':      True,
                    'violence':    is_violence_model(f.name),
                })
    return jsonify({'models': standard + custom})


# ── Persistence des caméras ─────────────────

@app.route('/api/cameras', methods=['GET'])
def api_get_cameras():
    """Retourne la configuration sauvegardée des caméras."""
    return jsonify(load_cameras_config())


@app.route('/api/cameras/save', methods=['POST'])
def api_save_cameras():
    """Sauvegarde la configuration des caméras."""
    data = request.json
    if not isinstance(data, list):
        return jsonify({'success': False, 'message': 'Format attendu : liste JSON'}), 400
    save_cameras_config(data)
    return jsonify({'success': True, 'saved': len(data)})


# ── Alertes violence ────────────────────────

@app.route('/api/violence_alerts')
def api_violence_alerts():
    with _violence_lock:
        alerts = list(_violence_alerts)
    return jsonify({'alerts': alerts, 'count': len(alerts)})


@app.route('/api/violence_alerts/clear', methods=['POST'])
def api_clear_violence():
    with _violence_lock:
        _violence_alerts.clear()
    return jsonify({'success': True})


@app.route('/violence_data/<path:filename>')
def serve_violence_data(filename):
    """Sert les snapshots et clips vidéo violence."""
    return send_from_directory(str(VIOLENCE_DATA_DIR.resolve()), filename)


# ─────────────────────────────────────────────
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  GOD'S EYE — Serveur Multi-Caméras YOLO")
    print("=" * 60)
    print(f"  Modèles  : {MODELS_DIR.resolve()}/")
    print(f"  Violence : {VIOLENCE_DATA_DIR.resolve()}/")
    print(f"  Caméras  : {CAMERAS_FILE.resolve()}")
    print("  URL      : http://localhost:5000")
    print("  Feed     : http://localhost:5000/video_feed?cam_id=CAM-01")
    print("  API      : http://localhost:5000/api/stats")
    print("=" * 60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
