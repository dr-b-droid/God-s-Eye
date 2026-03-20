"""
camera/persistence.py
Chargement et sauvegarde de la liste des caméras configurées (cameras.json).
"""
import json
from core.config import CAMERAS_FILE


def load() -> list:
    """Retourne la liste des caméras sauvegardées, ou [] si absente/corrompue."""
    if CAMERAS_FILE.exists():
        try:
            with open(CAMERAS_FILE, 'r', encoding='utf-8') as fh:
                return json.load(fh)
        except Exception:
            return []
    return []


def save(cameras: list) -> None:
    """Ecrit la liste des caméras dans cameras.json."""
    with open(CAMERAS_FILE, 'w', encoding='utf-8') as fh:
        json.dump(cameras, fh, indent=2, ensure_ascii=False)
