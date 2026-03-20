"""
run.py — Point d'entrée de GOD'S EYE
"""
import threading
from api            import create_app
from core.config    import MODELS_DIR, THREATS_DIR, CAMERAS_FILE, THREAT_REGISTRY
from core.model_loader import preload_all


def _banner():
    print("\n" + "=" * 60)
    print("  GOD'S EYE — DETECTION MULTI-MENACES")
    print("=" * 60)
    print(f"  Modèles  : {MODELS_DIR.resolve()}/")
    print(f"  Menaces  : {THREATS_DIR.resolve()}/")
    print(f"  Caméras  : {CAMERAS_FILE.resolve()}")
    for t_type, cfg in THREAT_REGISTRY.items():
        print(f"  [{t_type.upper():10s}] {cfg['model_file']}")
    print("  URL      : http://localhost:5000")
    print("=" * 60 + "\n")


if __name__ == '__main__':
    _banner()

    # Pré-chargement des modèles en arrière-plan
    threading.Thread(target=preload_all, daemon=True).start()

    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
