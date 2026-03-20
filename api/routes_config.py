"""
api/routes_config.py
Routes Flask liées à la configuration et aux modèles :
  GET  /api/config   — lire la config courante
  POST /api/config   — mettre à jour la config
  GET  /api/models   — lister les modèles disponibles
"""
from flask import Blueprint, jsonify, request

from core.config       import GLOBAL_CONFIG, ALLOWED_CONFIG_KEYS
from core.model_loader import list_custom_models

bp = Blueprint('config', __name__)

_STANDARD_MODELS = [
    {'name': 'yolov8n.pt', 'description': 'Nano — Ultra rapide',        'speed': 5, 'custom': False},
    {'name': 'yolov8s.pt', 'description': 'Small — Equilibré',           'speed': 4, 'custom': False},
    {'name': 'yolov8m.pt', 'description': 'Medium — Compromis optimal',  'speed': 3, 'custom': False},
    {'name': 'yolov8l.pt', 'description': 'Large — Haute précision',     'speed': 2, 'custom': False},
    {'name': 'yolov8x.pt', 'description': 'XL — Précision maximale',     'speed': 1, 'custom': False},
]


@bp.route('/api/config', methods=['GET', 'POST'])
def api_config():
    if request.method == 'POST':
        data = request.json or {}
        for k, v in data.items():
            if k in ALLOWED_CONFIG_KEYS:
                GLOBAL_CONFIG[k] = v
        return jsonify({'success': True, 'config': GLOBAL_CONFIG})
    return jsonify({'config': GLOBAL_CONFIG})


@bp.route('/api/models')
def api_models():
    return jsonify({'models': _STANDARD_MODELS + list_custom_models()})
