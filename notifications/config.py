"""
notifications/config.py
Chargement et persistance de la configuration des notifications (notifications.json).
Stocke le token, le chat_id et les préférences d'envoi du bot Telegram.
"""
import json
import threading
from pathlib import Path

from core.config import BASE_DIR

_NOTIF_FILE = BASE_DIR / 'notifications.json'
_lock = threading.Lock()

# Schéma par défaut — toutes les clés possibles avec leurs valeurs initiales
_DEFAULTS: dict = {
    'telegram': {
        'enabled':        False,
        'token':          '',       
        'chat_id':        '',        
        'send_snapshot':  True,     
        'send_video':     True,      
        'notify_violence': True,
        'notify_fire':     True,
    }
}


def load() -> dict:
    """Retourne la config complète des notifications (fichier + defaults manquants)."""
    with _lock:
        if not _NOTIF_FILE.exists():
            return _deep_copy(_DEFAULTS)
        try:
            with open(_NOTIF_FILE, 'r', encoding='utf-8') as fh:
                saved = json.load(fh)
            # Fusionner avec les défaults pour ne jamais manquer une clé
            return _merge(_DEFAULTS, saved)
        except Exception:
            return _deep_copy(_DEFAULTS)


def save(cfg: dict) -> None:
    """Ecrit la config dans notifications.json."""
    with _lock:
        with open(_NOTIF_FILE, 'w', encoding='utf-8') as fh:
            json.dump(cfg, fh, indent=2, ensure_ascii=False)


def get_telegram() -> dict:
    """Raccourci — retourne uniquement la section Telegram."""
    return load().get('telegram', _deep_copy(_DEFAULTS['telegram']))


def update_telegram(patch: dict) -> dict:
    """Met à jour les champs Telegram fournis et persiste. Retourne la config complète."""
    cfg = load()
    cfg['telegram'].update(patch)
    save(cfg)
    return cfg


# ── Helpers ────────────────────────────────────────────────────────────────
def _deep_copy(d: dict) -> dict:
    return json.loads(json.dumps(d))


def _merge(defaults: dict, overrides: dict) -> dict:
    """Merge récursif — les clés manquantes dans overrides prennent la valeur du défaut."""
    result = _deep_copy(defaults)
    for k, v in overrides.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _merge(result[k], v)
        else:
            result[k] = v
    return result
