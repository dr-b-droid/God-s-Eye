"""
GOD'S EYE — Backend Multi-Caméras
· Modèles YOLO chargés depuis le dossier yolomodels/
· Persistance des caméras dans cameras.json
· Alertes unifiées : violence, feu, fumée (multi-modèles simultanés)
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
MODELS_DIR     = Path('yolomodels')
ALERTS_DIR     = Path('alerts_data')   # snapshots + clips (violence, feu, fumée)
CAMERAS_FILE   = Path('cameras.json')

MODELS_DIR.mkdir(exist_ok=True)
ALERTS_DIR.mkdir(exist_ok=True)

# ─────────────────────────────────────────────
#  Configuration globale partagée
# ─────────────────────────────────────────────
GLOBAL_CONFIG = {
    'model_name':       'yolov8n.pt',
    'conf_threshold':   0.3,
    'enable_tracking':  True,
    'resolution':       [640, 480],
    'fps_limit':        30,
    'fire_model_name':  'fire_best.pt',   # modèle feu/fumée secondaire
    'fire_enabled':     True,             # activer/désactiver le modèle feu
    'fire_conf':        0.35,
}

# Délais minimaux entre deux alertes par type (secondes)
ALERT_COOLDOWN = {
    'violence': 10.0,
    'fire':      8.0,
    'smoke':     8.0,
}

# Classes violence (modèles YOLO standard)
VIOLENCE_CLASSES = {
    'violence', 'fight', 'weapon', 'gun', 'knife',
    'pistol', 'rifle', 'assault', 'aggression', 'brawl',
}
# Classes non-violentes — NE PAS alerter (bug corrigé)
SAFE_VIOLENCE_CLASSES = {
    'non_violence', 'non-violence', 'nonviolence',
    'safe', 'normal', 'no violence', 'no_violence', 'peaceful',
}

# Classes feu/fumée
FIRE_CLASSES   = {'fire', 'feu', 'flame', 'flames', 'wildfire'}
SMOKE_CLASSES  = {'smoke', 'fumee', 'fumée', 'haze', 'smog'}

# Cache de modèles partagé (thread-safe)
_model_cache: dict = {}
_model_lock = threading.Lock()

# Alertes unifiées (violence + feu + fumée)
_alerts: deque      = deque(maxlen=200)
_alerts_lock        = threading.Lock()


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


def is_fire_model(model_name: str) -> bool:
    """Retourne True si le modèle est dédié à la détection feu/fumée."""
    lower = model_name.lower()
    return 'fire' in lower or 'smoke' in lower or 'feu' in lower


# ─────────────────────────────────────────────
#  Gestion des alertes unifiées (violence + feu + fumée)
# ─────────────────────────────────────────────
ALERT_LABELS = {
    'violence': 'VIOLENCE DETECTEE',
    'fire':     'FEU DETECTE',
    'smoke':    'FUMEE DETECTEE',
}

def create_alert(cam_id: str, alert_type: str, detections: dict,
                 snapshot: np.ndarray) -> dict:
    """Crée une alerte unifiée avec type (violence/fire/smoke), snapshot et vidéo async."""
    alert_id  = uuid.uuid4().hex[:12]
    timestamp = datetime.now().isoformat()

    snap_name = f"snap_{alert_type}_{alert_id}.jpg"
    cv2.imwrite(str(ALERTS_DIR / snap_name), snapshot)

    alert = {
        'id':         alert_id,
        'type':       alert_type,                   # 'violence' | 'fire' | 'smoke'
        'label':      ALERT_LABELS.get(alert_type, alert_type.upper()),
        'cam_id':     cam_id,
        'timestamp':  timestamp,
        'detections': detections,
        'snapshot':   f'/alerts_data/{snap_name}',
        'video':      None,
    }
    with _alerts_lock:
        _alerts.appendleft(alert)

    print(f"[ALERTE/{alert_type.upper()}] CAM {cam_id} — {timestamp} — {detections}")
    return alert


# Alias de compatibilité
def create_violence_alert(cam_id, detections, snapshot):
    return create_alert(cam_id, 'violence', detections, snapshot)


def write_alert_clip(alert: dict, frames: list):
    """Ecrit les frames dans un fichier MP4 et met à jour le champ 'video' de l'alerte."""
    if not frames:
        return
    try:
        h, w   = frames[0].shape[:2]
        cname  = f"clip_{alert['type']}_{alert['id']}.mp4"
        cpath  = ALERTS_DIR / cname
        writer = cv2.VideoWriter(
            str(cpath), cv2.VideoWriter_fourcc(*'mp4v'), 15, (w, h),
        )
        for f in frames:
            writer.write(f)
        writer.release()
        alert['video'] = f'/alerts_data/{cname}'
        print(f"[CLIP] Sauvegardé : {cpath}")
    except Exception as e:
        print(f"[CLIP] Erreur : {e}")

# Alias de compatibilité
write_violence_clip = write_alert_clip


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

        # ── Alertes (violence + feu + fumée) ─────
        self._pre_buffer       = deque(maxlen=60)
        self._recording        = False
        self._post_frames      = []
        self._post_remaining   = 0
        self._current_alert    = None
        self._last_alert_t     = {}   # {alert_type: timestamp} cooldown par type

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

                # Alimentation du tampon pré-évènement
                self._pre_buffer.append(frame.copy())

                # ── Inférence modèle principal ──────────
                main_model = get_model(GLOBAL_CONFIG['model_name'])
                if GLOBAL_CONFIG['enable_tracking']:
                    main_results = main_model.track(
                        frame,
                        conf=GLOBAL_CONFIG['conf_threshold'],
                        persist=True, verbose=False,
                    )
                else:
                    main_results = main_model(
                        frame,
                        conf=GLOBAL_CONFIG['conf_threshold'],
                        verbose=False,
                    )

                # ── Inférence modèle feu/fumée (secondaire) ──
                fire_result = None
                if GLOBAL_CONFIG.get('fire_enabled') and GLOBAL_CONFIG.get('fire_model_name'):
                    try:
                        fire_model = get_model(GLOBAL_CONFIG['fire_model_name'])
                        fire_res   = fire_model(
                            frame,
                            conf=GLOBAL_CONFIG.get('fire_conf', 0.35),
                            verbose=False,
                        )
                        fire_result = fire_res[0]
                    except Exception as fe:
                        print(f"[CAM {self.cam_id}] Modèle feu : {fe}")

                annotated, alert_events = self._annotate(
                    frame, main_results[0], fps, fire_result=fire_result
                )

                # ── Enregistrement post-évènement ──────
                if self._recording:
                    self._post_frames.append(frame.copy())
                    self._post_remaining -= 1
                    if self._post_remaining <= 0:
                        if self._current_alert is not None:
                            all_frames = self._post_frames.copy()
                            alert      = self._current_alert
                            threading.Thread(
                                target=write_alert_clip,
                                args=(alert, all_frames),
                                daemon=True,
                            ).start()
                        self._recording     = False
                        self._post_frames   = []
                        self._current_alert = None

                # ── Déclenchement des alertes ───────────
                for alert_type, dets in alert_events.items():
                    cooldown = ALERT_COOLDOWN.get(alert_type, 10.0)
                    last_t   = self._last_alert_t.get(alert_type, 0.0)
                    now      = time.time()
                    if now - last_t >= cooldown and not self._recording:
                        self._last_alert_t[alert_type] = now
                        alert = create_alert(
                            self.cam_id, alert_type, dets, annotated.copy()
                        )
                        self._current_alert  = alert
                        self._recording      = True
                        self._post_frames    = list(self._pre_buffer)
                        self._post_remaining = 45

                with self._lock:
                    self._current_frame = annotated.copy()
                    self.stats['total_frames'] += 1

            except Exception as e:
                print(f"[CAM {self.cam_id}] Erreur boucle : {e}")
                time.sleep(0.1)

    # ── Annotation ────────────────────────────
    def _annotate(self, frame, result, fps, fire_result=None):
        """
        Annote le frame avec les résultats des deux modèles.
        Retourne (frame_annoté, alert_events).
        alert_events = dict {alert_type: {class: count}} pour les types déclenchés.
        """
        out        = frame.copy()
        detections: dict = {}
        count      = 0
        h_f, w_f   = out.shape[:2]
        # Dictionnaire des alertes à déclencher ce frame
        alert_events: dict = {}   # {'violence': {...}, 'fire': {...}, ...}

        # ── 1. MODELE PRINCIPAL (violence / général) ─────────
        model_name     = GLOBAL_CONFIG['model_name']
        use_viol_model = is_violence_model(model_name)
        main_model     = get_model(model_name)

        violence_dets: dict = {}

        if result.boxes is not None and len(result.boxes):
            boxes     = result.boxes.xyxy.cpu().numpy()
            confs     = result.boxes.conf.cpu().numpy()
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            track_ids = (result.boxes.id.cpu().numpy().astype(int)
                         if result.boxes.id is not None else None)

            for i, (box, conf, cid) in enumerate(zip(boxes, confs, class_ids)):
                x1, y1, x2, y2 = map(int, box)
                name      = main_model.names[cid]
                name_low  = name.lower()
                tid       = track_ids[i] if track_ids is not None else None

                # ── Logique correcte : == exact, jamais substring ──
                if use_viol_model:
                    is_violent = (name_low in VIOLENCE_CLASSES and
                                  name_low not in SAFE_VIOLENCE_CLASSES)
                else:
                    is_violent = name_low in VIOLENCE_CLASSES

                color = (0, 0, 220) if is_violent else self._color(cid)
                detections[name] = detections.get(name, 0) + 1
                count += 1

                if is_violent:
                    violence_dets[name] = violence_dets.get(name, 0) + 1
                    ovl = out.copy()
                    cv2.rectangle(ovl, (x1, y1), (x2, y2), (0, 0, 180), -1)
                    cv2.addWeighted(ovl, 0.18, out, 0.82, 0, out)

                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                label = (f"#{tid} {name} {conf:.2f}" if tid is not None
                         else f"{name} {conf:.2f}")
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                cv2.rectangle(out, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
                cv2.putText(out, label, (x1 + 2, y1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

        if violence_dets:
            alert_events['violence'] = violence_dets

        # ── 2. MODELE FEU/FUMEE (secondaire) ─────────────────
        fire_dets:  dict = {}
        smoke_dets: dict = {}

        if fire_result is not None:
            fire_model = get_model(GLOBAL_CONFIG['fire_model_name'])
            if fire_result.boxes is not None and len(fire_result.boxes):
                f_boxes     = fire_result.boxes.xyxy.cpu().numpy()
                f_confs     = fire_result.boxes.conf.cpu().numpy()
                f_class_ids = fire_result.boxes.cls.cpu().numpy().astype(int)

                for box, conf, cid in zip(f_boxes, f_confs, f_class_ids):
                    x1, y1, x2, y2 = map(int, box)
                    name     = fire_model.names[cid]
                    name_low = name.lower()
                    is_fire  = name_low in FIRE_CLASSES
                    is_smoke = name_low in SMOKE_CLASSES

                    if is_fire:
                        color = (0, 100, 255)   # orange vif (BGR)
                        fire_dets[name] = fire_dets.get(name, 0) + 1
                        ovl = out.copy()
                        cv2.rectangle(ovl, (x1, y1), (x2, y2), (0, 80, 200), -1)
                        cv2.addWeighted(ovl, 0.2, out, 0.8, 0, out)
                    elif is_smoke:
                        color = (160, 160, 100) # gris-bleu fumée (BGR)
                        smoke_dets[name] = smoke_dets.get(name, 0) + 1
                    else:
                        color = (0, 165, 255)   # orange générique pour modèle feu
                        fire_dets[name] = fire_dets.get(name, 0) + 1

                    cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                    label = f"{name} {conf:.2f}"
                    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                    cv2.rectangle(out, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
                    cv2.putText(out, label, (x1 + 2, y1 - 4),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
                    count += 1
                    detections[name] = detections.get(name, 0) + 1

        if fire_dets:
            alert_events['fire']  = fire_dets
        if smoke_dets:
            alert_events['smoke'] = smoke_dets

        # ── Stats ──────────────────────────────────────────────
        self.stats['detections']    = detections
        self.stats['objects_count'] = count
        self.stats['fps']           = float(np.mean(self._fps_buf)) if self._fps_buf else 0.0
        self.stats['alert_types']   = list(alert_events.keys())

        if count > 0:
            self.detection_history.append({
                'timestamp':   datetime.now().isoformat(),
                'count':       count,
                'objects':     detections,
                'alert_types': list(alert_events.keys()),
            })

        # ── Overlays d'alerte sur le frame ─────────────────────
        if 'violence' in alert_events:
            cv2.rectangle(out, (0, 0), (w_f - 1, h_f - 1), (0, 0, 255), 5)
            cv2.putText(out, 'VIOLENCE', (10, h_f - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 255), 2)
        if 'fire' in alert_events:
            cv2.rectangle(out, (0, 0), (w_f - 1, h_f - 1), (0, 100, 255), 5)
            cv2.putText(out, 'FEU DETECTE', (10, h_f - 44 if 'violence' in alert_events else h_f - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 100, 255), 2)
        if 'smoke' in alert_events:
            cv2.rectangle(out, (0, 0), (w_f - 1, h_f - 1), (160, 160, 100), 4)
            cv2.putText(out, 'FUMEE', (10, h_f - 68 if 'fire' in alert_events else h_f - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (160, 160, 100), 2)

        # ── HUD ────────────────────────────────────────────────
        ovl = out.copy()
        cv2.rectangle(ovl, (0, 0), (280, 90), (0, 0, 0), -1)
        cv2.addWeighted(ovl, 0.65, out, 0.35, 0, out)
        fps_color = (0, 255, 0) if fps > 20 else (0, 165, 255) if fps > 10 else (0, 0, 255)
        cv2.putText(out, f"CAM {self.cam_id}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6,  (56, 189, 248), 2)
        cv2.putText(out, f"FPS: {fps:.1f}",    (8, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.55, fps_color, 1)
        cv2.putText(out, f"OBJ: {count}",      (8, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.5,  (255, 255, 255), 1)

        return out, alert_events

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
                    desc = 'Custom — Détection Violence'
                elif is_fire_model(f.name):
                    desc = 'Custom — Détection Feu/Fumée'
                else:
                    desc = f'Custom — {f.stem}'
                custom.append({
                    'name':        f.name,
                    'description': desc,
                    'speed':       5,
                    'custom':      True,
                    'violence':    is_violence_model(f.name),
                    'fire':        is_fire_model(f.name),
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


# ── Alertes unifiées (violence + feu + fumée) ──

@app.route('/api/alerts')
def api_alerts():
    """Retourne toutes les alertes, filtrables par type."""
    alert_type = request.args.get('type')   # ?type=violence | fire | smoke
    with _alerts_lock:
        all_a = list(_alerts)
    if alert_type:
        all_a = [a for a in all_a if a.get('type') == alert_type]
    return jsonify({'alerts': all_a, 'count': len(all_a)})


@app.route('/api/alerts/clear', methods=['POST'])
def api_clear_alerts():
    alert_type = request.json.get('type') if request.json else None
    with _alerts_lock:
        if alert_type:
            to_keep = [a for a in _alerts if a.get('type') != alert_type]
            _alerts.clear()
            for a in reversed(to_keep):
                _alerts.appendleft(a)
        else:
            _alerts.clear()
    return jsonify({'success': True})


# Alias de rétro-compatibilité
@app.route('/api/violence_alerts')
def api_violence_alerts():
    with _alerts_lock:
        alerts = [a for a in _alerts if a.get('type') == 'violence']
    return jsonify({'alerts': alerts, 'count': len(alerts)})

@app.route('/api/violence_alerts/clear', methods=['POST'])
def api_clear_violence():
    with _alerts_lock:
        to_keep = [a for a in _alerts if a.get('type') != 'violence']
        _alerts.clear()
        for a in reversed(to_keep):
            _alerts.appendleft(a)
    return jsonify({'success': True})


@app.route('/alerts_data/<path:filename>')
def serve_alerts_data(filename):
    """Sert les snapshots et clips vidéo des alertes."""
    return send_from_directory(str(ALERTS_DIR.resolve()), filename)


# Alias legacy
@app.route('/violence_data/<path:filename>')
def serve_violence_data(filename):
    return send_from_directory(str(ALERTS_DIR.resolve()), filename)


# ─────────────────────────────────────────────
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  GOD'S EYE — Serveur Multi-Caméras YOLO")
    print("=" * 60)
    print(f"  Modèles  : {MODELS_DIR.resolve()}/")
    print(f"  Alertes  : {ALERTS_DIR.resolve()}/")
    print(f"  Caméras  : {CAMERAS_FILE.resolve()}")
    print("  URL      : http://localhost:5000")
    print("  Feed     : http://localhost:5000/video_feed?cam_id=CAM-01")
    print("  API      : http://localhost:5000/api/stats")
    print("=" * 60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)