"""
api/routes_threats.py
Routes Flask liées aux alertes menaces :
  GET  /api/threats               — toutes les alertes (filtre optionnel ?type=)
  POST /api/threats/clear         — vider le store
  GET  /api/threat_types          — registre des types de menaces
  GET  /api/violence_alerts       — compat rétro
  POST /api/violence_alerts/clear — compat rétro
  GET  /threat_data/<file>        — servir snapshots / clips
  GET  /violence_data/<file>      — compat rétro
"""
from flask import Blueprint, jsonify, request, send_from_directory

from core.config   import THREAT_REGISTRY, THREATS_DIR
from threats       import alerts as threat_alerts

bp = Blueprint('threats', __name__)


@bp.route('/api/threats')
def api_threats():
    t_filter        = request.args.get('type')
    alerts, counts  = threat_alerts.get_all(t_filter)
    return jsonify({
        'alerts': alerts,
        'counts': counts,
        'total':  sum(counts.values()),
    })


@bp.route('/api/threats/clear', methods=['POST'])
def api_clear_threats():
    t_type = (request.json or {}).get('type')
    threat_alerts.clear(t_type)
    return jsonify({'success': True})


@bp.route('/api/threat_types')
def api_threat_types():
    return jsonify({
        t: {
            'label':      cfg['label'],
            'alert_text': cfg['alert_text'],
            'model_file': cfg['model_file'],
        }
        for t, cfg in THREAT_REGISTRY.items()
    })


# ── Rétro-compatibilité ───────────────────────────────────────────────────────

@bp.route('/api/violence_alerts')
def api_violence_alerts():
    alerts, _ = threat_alerts.get_all('violence')
    return jsonify({'alerts': alerts, 'count': len(alerts)})


@bp.route('/api/violence_alerts/clear', methods=['POST'])
def api_clear_violence():
    threat_alerts.clear('violence')
    return jsonify({'success': True})


# ── Fichiers médias ───────────────────────────────────────────────────────────

@bp.route('/threat_data/<path:filename>')
def serve_threat_data(filename):
    return send_from_directory(str(THREATS_DIR.resolve()), filename)


@bp.route('/violence_data/<path:filename>')
def serve_violence_data(filename):
    return send_from_directory(str(THREATS_DIR.resolve()), filename)
