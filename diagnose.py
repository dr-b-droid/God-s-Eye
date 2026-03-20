
import cv2
import sys

def test_camera(index=0):
    """Teste l'accès à la caméra"""
    print(f"\n Test de la caméra (index {index})...\n")
    
    # Ouvrir la caméra
    print(f" Ouverture de la caméra {index}...")
    cap = cv2.VideoCapture(index)
    
    if not cap.isOpened():
        print(f" Impossible d'ouvrir la caméra {index}")
        return False
    
    print("Caméra ouverte")
    
    # Lire un frame
    print("\n Lecture d'un frame test...")
    ret, frame = cap.read()
    
    if not ret or frame is None:
        print(" Impossible de lire un frame")
        cap.release()
        return False
    
    print(f"Frame capturé: {frame.shape}")
    print(f"   - Largeur: {frame.shape[1]}px")
    print(f"   - Hauteur: {frame.shape[0]}px")
    print(f"   - Canaux: {frame.shape[2]}")
    
    # Propriétés de la caméra
    print("\n Propriétés de la caméra:")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    
    print(f"   - Résolution: {width}x{height}")
    print(f"   - FPS: {fps}")
    
    # Test d'encodage JPEG
    print("\n  Test d'encodage JPEG...")
    ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    
    if not ret:
        print(" Erreur d'encodage JPEG")
        cap.release()
        return False
    
    print(f"JPEG encodé: {len(buffer.tobytes())} bytes")
    
    # Tester plusieurs frames
    print("\nTest de capture continue (5 frames)...")
    for i in range(5):
        ret, frame = cap.read()
        if ret:
            print(f"   Frame {i+1}/5 capturé")
        else:
            print(f"    Frame {i+1}/5 échoué")
    
    cap.release()
    
    print("\nTest de caméra réussi!\n")
    return True


def test_yolo():
    """Teste le chargement de YOLO"""
    print("\n Test de YOLO...\n")
    
    try:
        from ultralytics import YOLO
        
        print(" Chargement du modèle YOLOv8n...")
        model = YOLO('yolov8n.pt')
        
        print("Modèle YOLO chargé avec succès")
        print(f"   - Classes: {len(model.names)}")
        print(f"   - Exemples: {list(model.names.values())[:5]}")
        
        return True
        
    except Exception as e:
        print(f" Erreur YOLO: {e}")
        return False


def scan_cameras():
    """Scanne tous les index de caméras disponibles"""
    print("\n Scan des caméras disponibles...\n")
    
    available = []
    for i in range(10):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"Caméra trouvée à l'index {i}")
                available.append(i)
            cap.release()
    
    if not available:
        print(" Aucune caméra trouvée")
    else:
        print(f"\n{len(available)} caméra(s) disponible(s): {available}")
    
    return available


def main():
    """Fonction principale"""
    print("="*60)
    print(" DIAGNOSTIC DE CAMERA ET YOLO")
    print("="*60)
    
    # Scanner les caméras
    cameras = scan_cameras()
    
    if not cameras:
        print("\n  Aucune caméra détectée!")
        print("\n Vérifications:")
        print("   1. La webcam est-elle branchée?")
        print("   2. Les pilotes sont-ils installés?")
        print("   3. Les permissions sont-elles accordées?")
        sys.exit(1)
    
    # Tester la première caméra disponible
    camera_index = cameras[0]
    if not test_camera(camera_index):
        print("\n Test de caméra échoué")
        sys.exit(1)
    
    # Tester YOLO
    if not test_yolo():
        print("\n Test de YOLO échoué")
        print("\n Installez ultralytics:")
        print("   pip install ultralytics")
        sys.exit(1)
    
    print("="*60)
    print("TOUS LES TESTS REUSSIS!")
    print("="*60)
    print("\n Vous pouvez maintenant lancer l'application:")
    print("   python start.py")
    print("\n")


if __name__ == "__main__":
    main()