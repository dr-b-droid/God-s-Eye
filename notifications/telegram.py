"""
notifications/telegram.py
Client Telegram Bot pour GOD'S EYE.

Fonctions publiques :
  send_alert(alert, snap_path)  — envoie une alerte (texte + snapshot) dans un thread
  send_clip(alert, clip_path)   — envoie le clip vidéo une fois prêt
  test(token, chat_id)          — vérifie que les credentials sont valides
"""
import threading
import requests
from pathlib import Path
from datetime import datetime

from notifications.config import get_telegram

# ── URLs Telegram Bot API ──────────────────────────────────────────────────
_BASE = 'https://api.telegram.org/bot{token}'
_TIMEOUT = 15  # secondes

# Emojis et préfixes par type de menace
_THREAT_META = {
    'violence': {'emoji': '', 'label': 'VIOLENCE DETECTEE'},
    'fire':     {'emoji': '', 'label': 'FEU / FUMEE DETECTE'},
}


# ── API publique ───────────────────────────────────────────────────────────

def send_alert(alert: dict, snap_path: Path | None = None) -> None:
    """
    Envoie une notification d'alerte dans un thread daemon (non bloquant).
    - Toujours : message texte formaté
    - Si send_snapshot=True ET snap_path existe : photo jointe
    """
    threading.Thread(target=_send_alert_sync, args=(alert, snap_path), daemon=True).start()


def send_clip(alert: dict, clip_path: Path) -> None:
    """
    Envoie le clip vidéo MP4 dans un thread daemon une fois l'enregistrement terminé.
    """
    threading.Thread(target=_send_clip_sync, args=(alert, clip_path), daemon=True).start()


def test(token: str, chat_id: str) -> dict:
    """
    Envoie un message de test synchrone.
    Retourne {'success': bool, 'message': str}.
    """
    if not token or not chat_id:
        return {'success': False, 'message': 'Token ou Chat ID manquant.'}

    text = (
        ' *GOD\'S EYE — Test de connexion*\n'
        'Les notifications Telegram sont correctement configurées.'
    )
    result = _send_message(token, chat_id, text)
    if result.get('ok'):
        return {'success': True, 'message': 'Message de test envoyé avec succès !'}
    err = result.get('description', 'Erreur inconnue')
    return {'success': False, 'message': f'Telegram API : {err}'}


# ── Implémentation synchrone (appelée depuis threads) ─────────────────────

def _send_alert_sync(alert: dict, snap_path: Path | None) -> None:
    cfg = get_telegram()
    if not cfg.get('enabled'):
        return
    if not cfg.get('token') or not cfg.get('chat_id'):
        print('[TELEGRAM] Token ou Chat ID non configuré.')
        return

    t_type = alert.get('type', 'unknown')
    if t_type == 'violence' and not cfg.get('notify_violence'):
        return
    if t_type == 'fire' and not cfg.get('notify_fire'):
        return

    token   = cfg['token']
    chat_id = cfg['chat_id']
    meta    = _THREAT_META.get(t_type, {'emoji': '', 'label': t_type.upper()})

    # Formatage du message
    ts      = datetime.fromisoformat(alert['timestamp']).strftime('%d/%m/%Y %H:%M:%S')
    dets    = ', '.join(f"{k} ×{v}" for k, v in (alert.get('detections') or {}).items()) or '—'
    text    = (
        f"{meta['emoji']} *{meta['label']}*\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f" Caméra : `{alert.get('cam_id', '?')}`\n"
        f" Heure  : `{ts}`\n"
        f" Détections : {dets}\n"
        f" ID alerte : `{alert.get('id', '?')}`"
    )

    # Envoi photo + légende si snapshot disponible
    if cfg.get('send_snapshot') and snap_path and Path(snap_path).exists():
        _send_photo(token, chat_id, snap_path, caption=text)
    else:
        _send_message(token, chat_id, text)


def _send_clip_sync(alert: dict, clip_path: Path) -> None:
    cfg = get_telegram()
    if not cfg.get('enabled') or not cfg.get('send_video'):
        return
    if not cfg.get('token') or not cfg.get('chat_id'):
        return

    t_type = alert.get('type', 'unknown')
    if t_type == 'violence' and not cfg.get('notify_violence'):
        return
    if t_type == 'fire' and not cfg.get('notify_fire'):
        return

    meta    = _THREAT_META.get(t_type, {'emoji': '', 'label': t_type.upper()})
    caption = f"{meta['emoji']} Clip — `{alert.get('cam_id', '?')}` · `{alert.get('id', '?')}`"
    _send_video(cfg['token'], cfg['chat_id'], clip_path, caption=caption)


# ── Méthodes HTTP Telegram ─────────────────────────────────────────────────

def _url(token: str, method: str) -> str:
    return f'https://api.telegram.org/bot{token}/{method}'


def _send_message(token: str, chat_id: str, text: str) -> dict:
    try:
        r = requests.post(
            _url(token, 'sendMessage'),
            json={'chat_id': chat_id, 'text': text, 'parse_mode': 'Markdown'},
            timeout=_TIMEOUT,
        )
        data = r.json()
        if not data.get('ok'):
            print(f'[TELEGRAM] sendMessage error : {data.get("description")}')
        return data
    except Exception as exc:
        print(f'[TELEGRAM] sendMessage exception : {exc}')
        return {'ok': False, 'description': str(exc)}


def _send_photo(token: str, chat_id: str, path: Path, caption: str = '') -> dict:
    try:
        with open(path, 'rb') as f:
            r = requests.post(
                _url(token, 'sendPhoto'),
                data={'chat_id': chat_id, 'caption': caption, 'parse_mode': 'Markdown'},
                files={'photo': f},
                timeout=_TIMEOUT,
            )
        data = r.json()
        if not data.get('ok'):
            print(f'[TELEGRAM] sendPhoto error : {data.get("description")}')
            # Fallback : envoyer le texte seul
            _send_message(token, chat_id, caption)
        return data
    except Exception as exc:
        print(f'[TELEGRAM] sendPhoto exception : {exc}')
        _send_message(token, chat_id, caption)
        return {'ok': False, 'description': str(exc)}


def _send_video(token: str, chat_id: str, path: Path, caption: str = '') -> dict:
    try:
        with open(path, 'rb') as f:
            r = requests.post(
                _url(token, 'sendVideo'),
                data={'chat_id': chat_id, 'caption': caption, 'parse_mode': 'Markdown',
                      'supports_streaming': True},
                files={'video': f},
                timeout=60,   # clips peuvent être lourds
            )
        data = r.json()
        if not data.get('ok'):
            print(f'[TELEGRAM] sendVideo error : {data.get("description")}')
        return data
    except Exception as exc:
        print(f'[TELEGRAM] sendVideo exception : {exc}')
        return {'ok': False, 'description': str(exc)}
