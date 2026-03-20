"""
api/routes_camera.py
Routes Flask liées aux caméras :
  GET  /video_feed          — flux MJPEG
  POST /api/start           — démarrer une caméra
  POST /api/stop            — arrêter une caméra
  POST /api/stop_all        — arrêter toutes les caméras
  GET  /api/stats           — statistiques (une ou toutes)
  GET  /api/history         — historique de détection
  GET  /api/cameras         — config sauvegardée
  POST /api/cameras/save    — sauvegarder la config
"""
import time
import cv2
from flask import Blueprint, Response, jsonify, request

from core.config         import GLOBAL_CONFIG
from camera.manager      import manager
from camera.persistence  import load as load_cameras, save as save_cameras

bp = Blueprint('camera', __name__)


# ── Flux MJPEG ────────────────────────────────────────────────────────────────

def _generate_stream(cam_id: str):
    quality       = GLOBAL_CONFIG.get('jpeg_quality', 75)
    encode_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    while True:
        frame = manager.get_frame(cam_id)
        ret, buf = cv2.imencode('.jpg', frame, encode_params)
        if ret:
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
                   + buf.tobytes() + b'\r\n')
        time.sleep(0.020)


@bp.route('/video_feed')
def video_feed():
    cam_id = request.args.get('cam_id', '')
    if not cam_id:
        return jsonify({'error': 'cam_id manquant'}), 400
    return Response(_generate_stream(cam_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


# ── Cycle de vie caméra ───────────────────────────────────────────────────────

@bp.route('/api/start', methods=['POST'])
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


@bp.route('/api/stop', methods=['POST'])
def api_stop():
    data   = request.json or {}
    cam_id = data.get('cam_id', '')
    if not cam_id:
        return jsonify({'success': False, 'message': 'cam_id manquant'}), 400
    return jsonify(manager.stop(cam_id))


@bp.route('/api/stop_all', methods=['POST'])
def api_stop_all():
    return jsonify(manager.stop_all())


# ── Données ───────────────────────────────────────────────────────────────────

@bp.route('/api/stats')
def api_stats():
    cam_id = request.args.get('cam_id')
    if cam_id:
        return jsonify(manager.get_stats(cam_id))
    return jsonify(manager.get_all_stats())


@bp.route('/api/history')
def api_history():
    cam_id = request.args.get('cam_id', '')
    return jsonify(manager.get_history(cam_id))


# ── Persistance ───────────────────────────────────────────────────────────────

@bp.route('/api/cameras', methods=['GET'])
def api_get_cameras():
    return jsonify(load_cameras())


@bp.route('/api/cameras/save', methods=['POST'])
def api_save_cameras():
    data = request.json
    if not isinstance(data, list):
        return jsonify({'success': False, 'message': 'Format attendu : liste JSON'}), 400
    save_cameras(data)
    return jsonify({'success': True, 'saved': len(data)})
