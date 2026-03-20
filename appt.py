"""
GOD'S EYE — Backend Multi-Caméras
Chaque caméra est une instance isolée avec son propre thread YOLO.
"""

from flask import Flask, render_template, Response, jsonify, request
from flask_cors import CORS
import cv2
import numpy as np
from ultralytics import YOLO
from collections import deque
import time
import threading
from datetime import datetime

app = Flask(__name__)
CORS(app)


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

# Cache de modèles partagé (évite de recharger le même modèle N fois)
_model_cache: dict = {}
_model_lock = threading.Lock()


def get_model(model_name: str) -> YOLO:
    with _model_lock:
        if model_name not in _model_cache:
            print(f"[YOLO] Chargement du modèle {model_name}…")
            _model_cache[model_name] = YOLO(model_name)
            print(f"[YOLO] {model_name} pret.")
        return _model_cache[model_name]


# ─────────────────────────────────────────────
#  Classe CameraInstance — 1 caméra = 1 instance
# ─────────────────────────────────────────────
class CameraInstance:
    def __init__(self, cam_id: str, source, source_type: str):
        self.cam_id      = cam_id          # identifiant unique côté frontend
        self.source      = source          # int (indice) ou str (URL)
        self.source_type = source_type     # "index" | "url"

        self.active       = False
        self._cap         = None
        self._thread      = None
        self._lock        = threading.Lock()
        self._current_frame = None

        # Stats propres à cette caméra
        self.stats = {
            'fps':          0.0,
            'objects_count': 0,
            'detections':   {},
            'total_frames': 0,
            'start_time':   None,
            'status':       'stopped',
        }
        self._fps_buf  = deque(maxlen=30)
        self._prev_t   = 0.0
        self.detection_history = deque(maxlen=100)

    # ── Démarrage ──────────────────────────────
    def start(self) -> dict:
        with self._lock:
            if self.active:
                return {'success': False, 'message': 'Caméra déjà active'}

            src = self.source if self.source_type == 'url' else int(self.source)
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                return {'success': False, 'message': f'Impossible d\'ouvrir la source : {self.source}'}

            w, h = GLOBAL_CONFIG['resolution']
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_FPS, GLOBAL_CONFIG['fps_limit'])

            self._cap    = cap
            self.active  = True
            self._prev_t = time.time()
            self.stats.update({'status': 'running', 'start_time': datetime.now().isoformat(), 'total_frames': 0})

            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

            print(f"[CAM {self.cam_id}] Démarré — source={self.source}")
            return {'success': True, 'message': 'Caméra démarrée'}

    # ── Arrêt ──────────────────────────────────
    def stop(self) -> dict:
        with self._lock:
            if not self.active:
                return {'success': False, 'message': 'Caméra déjà arretée'}
            self.active = False
            if self._cap:
                self._cap.release()
                self._cap = None
            self._current_frame = None
            self.stats['status'] = 'stopped'
            print(f"[CAM {self.cam_id}] Arrêtée")
            return {'success': True, 'message': 'Caméra arretée'}

    # ── Boucle de capture + YOLO ──────────────
    def _loop(self):
        while self.active:
            try:
                ret, frame = self._cap.read()
                if not ret:
                    time.sleep(0.05)
                    continue

                fps = self._calc_fps()
                model = get_model(GLOBAL_CONFIG['model_name'])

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

                annotated = self._annotate(frame, results[0], fps)

                with self._lock:
                    self._current_frame = annotated.copy()
                    self.stats['total_frames'] += 1

            except Exception as e:
                print(f"[CAM {self.cam_id}] Erreur boucle : {e}")
                time.sleep(0.1)

    # ── Annotation ────────────────────────────
    def _annotate(self, frame, result, fps):
        out = frame.copy()
        detections: dict = {}
        count = 0

        model = get_model(GLOBAL_CONFIG['model_name'])

        if result.boxes is not None and len(result.boxes):
            boxes       = result.boxes.xyxy.cpu().numpy()
            confs       = result.boxes.conf.cpu().numpy()
            class_ids   = result.boxes.cls.cpu().numpy().astype(int)
            track_ids   = (result.boxes.id.cpu().numpy().astype(int)
                           if result.boxes.id is not None else None)

            for i, (box, conf, cid) in enumerate(zip(boxes, confs, class_ids)):
                x1, y1, x2, y2 = map(int, box)
                name  = model.names[cid]
                tid   = track_ids[i] if track_ids is not None else None
                color = self._color(cid)

                detections[name] = detections.get(name, 0) + 1
                count += 1

                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                label = f"#{tid} {name} {conf:.2f}" if tid is not None else f"{name} {conf:.2f}"
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                cv2.rectangle(out, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
                cv2.putText(out, label, (x1 + 2, y1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

        self.stats['detections']    = detections
        self.stats['objects_count'] = count
        self.stats['fps']           = float(np.mean(self._fps_buf)) if self._fps_buf else 0.0

        if count > 0:
            self.detection_history.append({
                'timestamp': datetime.now().isoformat(),
                'count':     count,
                'objects':   detections,
            })

        # HUD overlay
        overlay = out.copy()
        cv2.rectangle(overlay, (0, 0), (280, 90), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.65, out, 0.35, 0, out)

        fps_color = (0, 255, 0) if fps > 20 else (0, 165, 255) if fps > 10 else (0, 0, 255)
        cv2.putText(out, f"CAM {self.cam_id}",   (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (56, 189, 248), 2)
        cv2.putText(out, f"FPS: {fps:.1f}",       (8, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.55, fps_color, 1)
        cv2.putText(out, f"OBJ: {count}",         (8, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.5,  (255, 255, 255), 1)

        return out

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
            cam = CameraInstance(cam_id, source, source_type)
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
    """Flux MJPEG — ?cam_id=<id>"""
    cam_id = request.args.get('cam_id', '')
    if not cam_id:
        return jsonify({'error': 'cam_id manquant'}), 400
    return Response(generate_stream(cam_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/start', methods=['POST'])
def api_start():
    """
    Body JSON :
      { "cam_id": "CAM-01", "source": 0,          "source_type": "index" }
      { "cam_id": "CAM-02", "source": "rtsp://…",  "source_type": "url"   }
    """
    data        = request.json or {}
    cam_id      = data.get('cam_id', '')
    source      = data.get('source', 0)
    source_type = data.get('source_type', 'index')

    if not cam_id:
        return jsonify({'success': False, 'message': 'cam_id manquant'}), 400

    # Convertir la source en int si indice
    if source_type == 'index':
        try:
            source = int(source)
        except (ValueError, TypeError):
            source = 0

    result = manager.start(cam_id, source, source_type)
    return jsonify(result)


@app.route('/api/stop', methods=['POST'])
def api_stop():
    """Body JSON : { "cam_id": "CAM-01" }"""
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
    """?cam_id=<id> 6-> stats d'une caméra ; sans paramètre -> toutes les caméras"""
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
        # Précharger le nouveau modèle si nécessaire
        if 'model_name' in data:
            threading.Thread(target=get_model, args=(data['model_name'],), daemon=True).start()
        return jsonify({'success': True, 'config': GLOBAL_CONFIG})
    return jsonify({'config': GLOBAL_CONFIG})


@app.route('/api/models')
def api_models():
    models = [
        {'name': 'yolov8n.pt',            'description': 'Nano — Ultra rapide',        'speed': 5},
        {'name': 'yolov8s.pt',            'description': 'Small — Equilibré',           'speed': 4},
        {'name': 'yolov8m.pt',            'description': 'Medium — Compromis optimal',  'speed': 3},
        {'name': 'yolov8l.pt',            'description': 'Large — Haute précision',     'speed': 2},
        {'name': 'yolov8x.pt',            'description': 'XL — Précision maximale',     'speed': 1},
        {'name': 'Yolo_nano_weights.pt',  'description': 'Custom — Détection Violence', 'speed': 5},
    ]
    return jsonify({'models': models})


if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  GOD'S EYE — Serveur Multi-Caméras YOLO")
    print("=" * 60)
    print("  URL  : http://localhost:5000")
    print("  Feed : http://localhost:5000/video_feed?cam_id=CAM-01")
    print("  API  : http://localhost:5000/api/stats")
    print("=" * 60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)