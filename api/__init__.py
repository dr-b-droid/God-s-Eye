"""
api/__init__.py
Factory Flask — enregistre tous les blueprints et configure CORS.
Chemins absolus pour que Flask fonctionne aussi en exe PyInstaller.
"""
import sys
from pathlib import Path

from flask import Flask, render_template
from flask_cors import CORS

from api.routes_camera        import bp as camera_bp
from api.routes_threats       import bp as threats_bp
from api.routes_config        import bp as config_bp
from api.routes_notifications import bp as notif_bp


def _get_root() -> Path:
    """Retourne la racine du projet, correcte en dev ET en exe PyInstaller."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def create_app() -> Flask:
    root = _get_root()

    app = Flask(
        __name__,
        template_folder=str(root / 'templates'),
        static_folder=str(root / 'static'),
        static_url_path='/static',
    )
    CORS(app)

    @app.route('/')
    def index():
        return render_template('index.html')

    app.register_blueprint(camera_bp)
    app.register_blueprint(threats_bp)
    app.register_blueprint(config_bp)
    app.register_blueprint(notif_bp)

    return app