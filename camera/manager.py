"""
camera/manager.py
Gestionnaire multi-caméras (singleton `manager`).
Crée, démarre, arrête et interroge les CameraInstance.
"""
import threading
import cv2
import numpy as np

from camera.instance import CameraInstance


class CameraManager:
    """Registre thread-safe de toutes les caméras actives."""

    def __init__(self):
        self._cameras: dict[str, CameraInstance] = {}
        self._lock = threading.Lock()

    # ── Cycle de vie ──────────────────────────────────────────────────────────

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

    def stop_all(self) -> dict:
        ids = list(self._cameras.keys())
        for cam_id in ids:
            self._cameras[cam_id].stop()
        self._cameras.clear()
        return {'success': True, 'stopped': ids}

    # ── Données ───────────────────────────────────────────────────────────────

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


# Singleton partagé par toute l'application
manager = CameraManager()
