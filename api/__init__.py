"""
api/__init__.py
Factory Flask — enregistre tous les blueprints et configure CORS.
"""
from flask import Flask, render_template
from flask_cors import CORS

from api.routes_camera        import bp as camera_bp
from api.routes_threats       import bp as threats_bp
from api.routes_config        import bp as config_bp
from api.routes_notifications import bp as notif_bp


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder='../templates',
        static_folder='../static',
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
