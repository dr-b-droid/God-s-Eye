"""
api/routes_notifications.py
Routes Flask pour la gestion des notifications :
  GET  /api/notifications/config          — lire la config
  POST /api/notifications/config          — mettre à jour la config
  POST /api/notifications/test/telegram   — envoyer un message de test
"""
from flask import Blueprint, jsonify, request

from notifications.config  import load as load_notif, update_telegram
from notifications.telegram import test as telegram_test

bp = Blueprint('notifications', __name__)


@bp.route('/api/notifications/config', methods=['GET'])
def api_get_notif_config():
    return jsonify(load_notif())


@bp.route('/api/notifications/config', methods=['POST'])
def api_save_notif_config():
    data = request.json or {}

    if 'telegram' in data:
        update_telegram(data['telegram'])
        return jsonify({'success': True, 'config': load_notif()})

    return jsonify({'success': False, 'message': 'Section inconnue'}), 400


@bp.route('/api/notifications/test/telegram', methods=['POST'])
def api_test_telegram():
    data    = request.json or {}
    token   = data.get('token', '').strip()
    chat_id = data.get('chat_id', '').strip()

    # Si token/chat_id fournis en body → tester ces valeurs (avant sauvegarde)
    # Sinon → utiliser la config sauvegardée
    if not token or not chat_id:
        from notifications.config import get_telegram
        cfg     = get_telegram()
        token   = cfg.get('token', '')
        chat_id = cfg.get('chat_id', '')

    result = telegram_test(token, chat_id)
    return jsonify(result)
