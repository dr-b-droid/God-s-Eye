"""
config.py — Configuration centrale du système de surveillance
Modifiez ce fichier pour adapter le système à votre environnement.
"""

# ──────────────────────────────────────────────
#  MODELES
# ──────────────────────────────────────────────
POSE_MODEL   = "yolo11n-pose.pt"   # détection personnes + squelette
DETECT_MODEL = "yolo11n.pt"        # détection objets généraux

# ──────────────────────────────────────────────
#  SOURCE VIDEO
# ──────────────────────────────────────────────
# 0 = webcam, ou chemin vers une vidéo ex: "videos/test.mp4"
VIDEO_SOURCE = 0
FRAME_WIDTH  = 1280
FRAME_HEIGHT = 720

# ──────────────────────────────────────────────
#  ZONES INTERDITES (ROI)
# Définissez des polygones en % de la résolution (0.0 → 1.0)
# Pratique : lancez 'python draw_zones.py' pour dessiner vos zones
# ──────────────────────────────────────────────
ROI_ZONES = [
    {
        "name"   : "Zone Serveur",
        "color"  : (0, 0, 220),          # BGR rouge
        "points" : [                      # % de largeur/hauteur
            (0.60, 0.00),
            (1.00, 0.00),
            (1.00, 0.50),
            (0.60, 0.50),
        ],
    },
    {
        "name"   : "Entrée Principale",
        "color"  : (0, 140, 255),         # BGR orange
        "points" : [
            (0.00, 0.70),
            (0.25, 0.70),
            (0.25, 1.00),
            (0.00, 1.00),
        ],
    },
]

# ──────────────────────────────────────────────
#  DETECTION CHUTE
# ──────────────────────────────────────────────
FALL_BBOX_RATIO      = 1.4   # largeur/hauteur pour déclencher alerte
FALL_KEYPOINT_ANGLE  = 45    # angle torse (degrés) pour chute
FALL_CONFIRM_FRAMES  = 3     # frames consécutives avant alerte

# ──────────────────────────────────────────────
#  DETECTION BAGARRE / AGRESSION
# ──────────────────────────────────────────────
FIGHT_PROXIMITY_PX   = 120   # distance max entre personnes (pixels)
FIGHT_VELOCITY_PX    = 45    # vitesse min des mouvements
FIGHT_CONFIRM_FRAMES = 8     # frames consécutives pour confirmer
FIGHT_MIN_PERSONS    = 2     # nb min de personnes impliquées

# ──────────────────────────────────────────────
#  DETECTION FEU / FUMEE
# ──────────────────────────────────────────────
# Plages HSV pour la détection couleur (feu orange/rouge, fumée grise)
FIRE_HSV_LOW1  = (0,   120, 100)
FIRE_HSV_HIGH1 = (20,  255, 255)
FIRE_HSV_LOW2  = (160, 120, 100)
FIRE_HSV_HIGH2 = (180, 255, 255)
SMOKE_HSV_LOW  = (0,   0,   80)
SMOKE_HSV_HIGH = (180, 40,  220)

FIRE_MIN_AREA       = 1200   # pixels² min pour valider feu
SMOKE_MIN_AREA      = 3000   # pixels² min pour valider fumée
FIRE_CONFIRM_FRAMES = 5      # frames consécutives

# ──────────────────────────────────────────────
#  TRACKING
# ──────────────────────────────────────────────
CONF_THRESHOLD = 0.45
TRACK_MAX_DIST = 100         # pixels pour associer un tracker
HISTORY_LEN    = 20          # frames mémorisées par personne

# ──────────────────────────────────────────────
#  ALERTES & ENREGISTREMENT
# ──────────────────────────────────────────────
ALERTS_FILE       = "data/alerts.json"
SNAPSHOTS_DIR     = "data/snapshots"
LIVE_FRAME_PATH   = "data/live_frame.jpg"
MAX_ALERTS_STORED = 200      # alertes max conservées en mémoire

# Priorités des alertes
ALERT_PRIORITY = {
    "FEU"       : 1,
    "FUMEE"     : 2,
    "BAGARRE"   : 2,
    "INTRUSION" : 3,
    "CHUTE"     : 3,
    "ALLONGE"   : 4,
}
