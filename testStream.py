#!/usr/bin/env python3
"""
Version simplifiée pour tester le streaming vidéo sans YOLO
Utilisez ce fichier pour débugger les problèmes de caméra
"""

from flask import Flask, Response, render_template_string
import cv2
import time

app = Flask(__name__)

# Configuration
CAMERA_INDEX = 0
camera = None
active = False

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Streaming Webcam</title>
    <style>
        body {
            margin: 0;
            padding: 20px;
            background: #1a1a1a;
            color: white;
            font-family: Arial, sans-serif;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        h1 {
            color: #00ff88;
        }
        .video-container {
            background: #2a2a2a;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
        }
        img {
            width: 100%;
            max-width: 800px;
            border-radius: 5px;
        }
        .controls {
            margin: 20px 0;
        }
        button {
            background: #00ff88;
            color: black;
            border: none;
            padding: 15px 30px;
            font-size: 16px;
            border-radius: 5px;
            cursor: pointer;
            margin-right: 10px;
        }
        button:hover {
            background: #00cc6a;
        }
        .status {
            padding: 10px 20px;
            background: #333;
            border-radius: 5px;
            display: inline-block;
            margin: 10px 0;
        }
        .log {
            background: #2a2a2a;
            padding: 15px;
            border-radius: 5px;
            font-family: monospace;
            font-size: 12px;
            margin-top: 20px;
            max-height: 300px;
            overflow-y: auto;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1> Test de Streaming Webcam</h1>
        
        <div class="status">
            <strong>Status:</strong> <span id="status">Arreté</span>
        </div>
        
        <div class="controls">
            <button onclick="startCamera()">▶️ Démarrer</button>
            <button onclick="stopCamera()"> Arreter</button>
            <button onclick="location.reload()">🔄 Recharger</button>
        </div>
        
        <div class="video-container">
            <h3>Flux Vidéo:</h3>
            <img id="video" src="{{ url_for('video_feed') }}" alt="Webcam">
        </div>
        
        <div class="log" id="log">
            <strong>Log:</strong><br>
            Application prete. Cliquez sur "Démarrer".
        </div>
    </div>
    
    <script>
        function addLog(message) {
            const log = document.getElementById('log');
            const time = new Date().toLocaleTimeString();
            log.innerHTML += `<br>[${time}] ${message}`;
            log.scrollTop = log.scrollHeight;
        }
        
        async function startCamera() {
            addLog('Demande de démarrage...');
            try {
                const response = await fetch('/start', { method: 'POST' });
                const data = await response.json();
                addLog(data.message);
                if (data.success) {
                    document.getElementById('status').textContent = 'Actif';
                    document.getElementById('status').style.color = '#00ff88';
                }
            } catch (error) {
                addLog(' Erreur: ' + error);
            }
        }
        
        async function stopCamera() {
            addLog('Demande d\'arret...');
            try {
                const response = await fetch('/stop', { method: 'POST' });
                const data = await response.json();
                addLog(data.message);
                if (data.success) {
                    document.getElementById('status').textContent = ' Arreté';
                    document.getElementById('status').style.color = '#ff4444';
                }
            } catch (error) {
                addLog(' Erreur: ' + error);
            }
        }
        
        // Vérifier périodiquement le statut
        setInterval(async () => {
            try {
                const response = await fetch('/status');
                const data = await response.json();
                if (data.active) {
                    document.getElementById('status').textContent = `Actif (${data.frames} frames)`;
                }
            } catch (error) {
                // Ignorer les erreurs
            }
        }, 1000);
    </script>
</body>
</html>
"""

frame_count = 0

def generate_frames():
    """Génère les frames pour le streaming"""
    global frame_count
    print(" Générateur de frames démarré")
    
    while True:
        if camera is None or not active:
            # Image noire avec texte
            frame = cv2.imread('placeholder.jpg') if False else None
            if frame is None:
                frame = cv2.UMat(480, 640, cv2.CV_8UC3)
                frame = cv2.rectangle(frame, (0, 0), (640, 480), (30, 30, 30), -1)
                frame = cv2.putText(frame, "Camera OFF", (200, 240), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
                frame = frame.get()
        else:
            ret, frame = camera.read()
            if not ret or frame is None:
                print(f" Erreur lecture frame {frame_count}")
                time.sleep(0.1)
                continue
            
            frame_count += 1
            
            # Ajouter compteur sur le frame
            cv2.putText(frame, f"Frame: {frame_count}", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            if frame_count % 30 == 0:
                print(f"{frame_count} frames streamés")
        
        # Encoder en JPEG
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ret:
            print(" Erreur encodage")
            time.sleep(0.1)
            continue
        
        frame_bytes = buffer.tobytes()
        
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        
        time.sleep(0.033)  # ~30 FPS


@app.route('/')
def index():
    """Page principale"""
    return render_template_string(HTML_TEMPLATE)


@app.route('/video_feed')
def video_feed():
    """Route de streaming vidéo"""
    return Response(generate_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/start', methods=['POST'])
def start():
    """Démarre la caméra"""
    global camera, active, frame_count
    
    print(f"\nTentative de démarrage caméra {CAMERA_INDEX}...")
    
    if active:
        return {'success': False, 'message': 'Caméra déjà active'}
    
    try:
        camera = cv2.VideoCapture(CAMERA_INDEX)
        time.sleep(0.5)  # Attendre initialisation
        
        if not camera.isOpened():
            print(" Caméra non ouverte")
            return {'success': False, 'message': f'Impossible d\'ouvrir la caméra {CAMERA_INDEX}'}
        
        # Test de lecture
        ret, test_frame = camera.read()
        if not ret or test_frame is None:
            print(" Impossible de lire un frame")
            camera.release()
            camera = None
            return {'success': False, 'message': 'Caméra ne produit pas d\'image'}
        
        print(f"Frame test OK: {test_frame.shape}")
        
        active = True
        frame_count = 0
        
        width = int(camera.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"Caméra démarrée: {width}x{height}")
        
        return {
            'success': True, 
            'message': f'Caméra démarrée ({width}x{height})'
        }
        
    except Exception as e:
        print(f" Erreur: {e}")
        import traceback
        traceback.print_exc()
        return {'success': False, 'message': str(e)}


@app.route('/stop', methods=['POST'])
def stop():
    """Arrete la caméra"""
    global camera, active
    
    print("\n Arret de la caméra...")
    
    if not active:
        return {'success': False, 'message': 'Caméra déjà arretée'}
    
    active = False
    
    if camera is not None:
        camera.release()
        camera = None
    
    print("Caméra arretée")
    
    return {'success': True, 'message': 'Caméra arretée'}


@app.route('/status')
def status():
    """Retourne le statut"""
    return {
        'active': active,
        'frames': frame_count
    }


if __name__ == '__main__':
    print("\n" + "="*60)
    print(" TEST DE STREAMING WEBCAM")
    print("="*60)
    print("\n Ouvrez votre navigateur à: http://localhost:5000")
    print("\n Cette version simplifiée teste uniquement le streaming")
    print("   sans YOLO pour identifier les problèmes de caméra.")
    print("\n" + "="*60 + "\n")
    
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)