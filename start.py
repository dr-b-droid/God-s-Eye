#!/usr/bin/env python3
"""
Script de démarrage rapide pour l'application de vidéosurveillance YOLO
"""

import os
import sys
import subprocess

def print_banner():
    """Affiche le banner de l'application"""
    banner = """
    *===============================================================*
    |                                                               |
    |         YOLO SURVEILLANCE - Application Web                |
    |                                                               |
    |        Vidéosurveillance Intelligente en Temps Réel          |
    |                                                               |
    *===============================================================*
    """
    print(banner)

def check_requirements():
    """Vérifie si les dépendances sont installées"""
    print(" Vérification des dépendances...\n")
    
    required_packages = {
        'flask': 'Flask',
        'cv2': 'opencv-python',
        'ultralytics': 'ultralytics',
        'numpy': 'numpy',
        'flask_cors': 'flask-cors'
    }
    
    missing_packages = []
    
    for package, pip_name in required_packages.items():
        try:
            __import__(package)
            print(f"   {pip_name}")
        except ImportError:
            print(f"    {pip_name} - MANQUANT")
            missing_packages.append(pip_name)
    
    if missing_packages:
        print(f"\n  Packages manquants: {', '.join(missing_packages)}")
        print("\n Installation automatique...\n")
        
        try:
            subprocess.check_call([
                sys.executable, '-m', 'pip', 'install', 
                *missing_packages, '--quiet'
            ])
            print("\nInstallation réussie!")
        except Exception as e:
            print(f"\n Erreur d'installation: {e}")
            print("\n Essayez manuellement:")
            print(f"   pip install {' '.join(missing_packages)}")
            sys.exit(1)
    else:
        print("\nToutes les dépendances sont installées!")

def check_camera():
    """Vérifie la disponibilité de la caméra"""
    print("\n Vérification de la caméra...")
    
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            print("   Caméra détectée (index 0)")
            cap.release()
        else:
            print("     Aucune caméra détectée sur index 0")
            print("    Vous pourrez changer l'index dans la configuration")
    except Exception as e:
        print(f"    Erreur: {e}")

def start_server():
    """Démarre le serveur Flask"""
    print("\n" + "="*60)
    print(" DEMARRAGE DU SERVEUR")
    print("="*60)
    print("\n URL locale: http://localhost:5000")
    print(" URL réseau: http://[VOTRE_IP]:5000")
    print("\n Appuyez sur Ctrl+C pour arreter le serveur")
    print("="*60 + "\n")
    
    try:
        # Importer et lancer l'application
        import appbest
    except KeyboardInterrupt:
        print("\n\n  Serveur arreté par l'utilisateur")
    except Exception as e:
        print(f"\n Erreur: {e}")
        sys.exit(1)

def main():
    """Fonction principale"""
    print_banner()
    
    # Vérifier les requirements
    check_requirements()
    
    # Vérifier la caméra
    check_camera()
    
    # Démarrer le serveur
    start_server()

if __name__ == "__main__":
    main()
