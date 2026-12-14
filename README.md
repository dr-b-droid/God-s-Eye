<div align="center">

<img src="static/logo.png" alt="Logo God's Eye" width="160">

# God's Eye

**Vidéosurveillance multi-menaces en temps réel : détection de la violence, du feu et de la fumée**

![Python](https://img.shields.io/badge/Python-3.11%20%C3%A0%203.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![YOLO](https://img.shields.io/badge/Ultralytics-YOLO-111F68)
![PyTorch](https://img.shields.io/badge/PyTorch-2.10-EE4C2C?logo=pytorch&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.13-5C3EE8?logo=opencv&logoColor=white)
![Plateforme](https://img.shields.io/badge/Plateforme-Windows-0078D6?logo=windows&logoColor=white)

</div>

---

## Table des matières

- [Aperçu](#aperçu)
- [Fonctionnalités](#fonctionnalités)
- [Captures d'écran](#captures-décran)
- [Fonctionnement](#fonctionnement)
- [Technologies utilisées](#technologies-utilisées)
- [Installation et lancement](#installation-et-lancement)
- [Utilisation](#utilisation)
- [Configuration](#configuration)
- [Notifications Telegram](#notifications-telegram)
- [API REST](#api-rest)
- [Structure du projet](#structure-du-projet)
- [Compilation de l'exécutable Windows](#compilation-de-lexécutable-windows)
- [Dépannage](#dépannage)
- [Sécurité et usage responsable](#sécurité-et-usage-responsable)
- [Limites connues et feuille de route](#limites-connues-et-feuille-de-route)

---

## Aperçu

**God's Eye** (affiché sous le nom **SMART EYE** dans l'application) transforme des webcams et des caméras réseau en un poste de surveillance capable de repérer les événements dangereux. Deux modèles YOLO spécialisés analysent les images en parallèle : l'un pour la violence et les armes, l'autre pour le feu et la fumée.

Lorsqu'une menace est détectée, le système :

1. dessine les détections sur la vidéo en direct,
2. déclenche une alerte visuelle et sonore dans le tableau de bord,
3. enregistre une capture et un clip vidéo de l'événement,
4. les envoie, en option, sur Telegram.

Il fonctionne comme **application de bureau** (fenêtre native avec écran de démarrage) ou comme **application web** dans un navigateur. La vidéo est analysée sur votre propre machine.

## Fonctionnalités

| Domaine | Ce que vous obtenez |
|---|---|
| **Détection** | Violence et armes, feu et fumée, avec des modèles exécutés en parallèle |
| **Caméras** | Plusieurs caméras : webcams locales (par indice) ou flux réseau (RTSP, HTTP, MJPEG, HLS) |
| **Vue en direct** | Grilles (1, 2 côte à côte, 2 empilées, 4, 6), grille en plein écran et vue d'une seule caméra |
| **Alertes** | Bannière à l'écran, signal sonore, notifications, bordures colorées des caméras |
| **Preuves** | Capture JPEG et clip MP4 pour chaque alerte, avec les images précédant l'événement |
| **Analytiques** | FPS moyen, compteurs d'alertes, graphiques, historique filtrable |
| **Alertes à distance** | Bot Telegram avec préférences par type de menace et de média |
| **Réglages** | Seuil de confiance, taille d'entrée, fréquence d'inférence, suivi, résolution, limite de FPS |
| **Persistance** | Liste des caméras restaurée au démarrage |

## Captures d'écran

| Tableau de bord | Détection d'une menace |
|:---:|:---:|
| ![Tableau de bord](docs/screenshots/dashboard.png) | ![Détection](docs/screenshots/detection.png) |
| **Analytiques et historique** | **Configuration** |
| ![Analytiques](docs/screenshots/analytics.png) | ![Configuration](docs/screenshots/configuration.png) |
| **Écran de démarrage** | **Alerte Telegram** |
| ![Écran de démarrage](docs/screenshots/splash.png) | ![Alerte Telegram](docs/screenshots/telegram.png) |

## Fonctionnement

```mermaid
flowchart LR
    A[Webcam / RTSP / URL] --> B[Thread caméra]
    B --> C{Une image sur N}
    C --> D[Modèle violence]
    C --> E[Modèle feu et fumée]
    D --> F[Annotation]
    E --> F
    F --> G[Flux MJPEG]
    F --> H[Gestionnaire d'alertes]
    H --> I[Capture et clip]
    H --> J[Telegram]
    G --> K[Tableau de bord web]
    I --> K
```

- Chaque caméra dispose de son propre thread et conserve un tampon des 90 dernières images.
- Seule une image sur *N* est analysée (par défaut : 2). La dernière image annotée est affichée entre deux analyses.
- Le tableau de bord interroge les statistiques toutes les 1,2 seconde et les alertes toutes les 2 secondes.

### Règles de détection

| Menace | Fichier du modèle | Déclenchement | Délai entre deux alertes, par caméra |
|---|---|---|---|
| Violence | `Yolo_nano_weights.pt` | Uniquement les classes listées : violence, fight, weapon, gun, knife, pistol, rifle, assault, aggression, brawl | 10 s |
| Feu / fumée | `fire_best.pt` | Tout objet détecté par le modèle | 12 s |

Les modèles et les règles sont déclarés dans `THREAT_REGISTRY`, dans `core/config.py`.

## Technologies utilisées

| Couche | Technologies |
|---|---|
| **IA / vision** | Ultralytics YOLO 8.4, PyTorch 2.10, torchvision, OpenCV 4.13, NumPy |
| **Backend** | Python, Flask 3.1, Flask-CORS, `threading` et `ThreadPoolExecutor` |
| **Frontend** | HTML5, CSS3, JavaScript natif (modules ES), Chart.js 4.4, Web Audio API |
| **Bureau** | pywebview 6.1, PyQt5 et QtWebEngine (écran de démarrage) |
| **Notifications** | API Telegram Bot via `requests` |
| **Empaquetage** | PyInstaller 6.19 |
| **Stockage** | Fichiers JSON pour les réglages, JPEG et MP4 pour les preuves |

## Installation et lancement

### Prérequis

- **Windows 10 ou 11** (plateforme visée par l'application de bureau)
- **Python 3.11, 3.12 ou 3.13**
- **Microsoft Edge WebView2 Runtime**, utilisé par la fenêtre de bureau
- Une webcam ou un flux de caméra réseau
- Les deux fichiers de poids des modèles (voir l'étape 4)
- En option : un GPU NVIDIA avec une version CUDA de PyTorch pour accélérer l'inférence

### 1. Récupérer le code

```bash
git clone <url-du-depot>
cd <dossier-du-projet>
```

### 2. Créer un environnement virtuel

```powershell
python -m venv venv_godseye
.\venv_godseye\Scripts\activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
pip install PyQt5 PyQtWebEngine
```

La seconde commande est nécessaire au mode bureau : l'écran de démarrage utilise PyQt5, qui ne figure pas dans `requirements.txt`.

### 4. Ajouter les modèles

Les poids ne sont pas stockés dans le dépôt. Placez-les ici :

```
yolomodels/
├── Yolo_nano_weights.pt   # détection de la violence
└── fire_best.pt           # détection du feu et de la fumée
```

### 5. Lancer le projet

**Mode bureau**

```bash
python desktop.py
```

Un écran de démarrage charge le serveur et les modèles, puis la fenêtre de l'application s'ouvre.

**Mode web**

```bash
python run.py
```

Ouvrez ensuite <http://localhost:5000>. Le mode web écoute sur toutes les interfaces réseau : lisez d'abord [Sécurité et usage responsable](#sécurité-et-usage-responsable).

## Utilisation

1. Cliquez sur **Ajouter une Caméra**.
2. Choisissez **Caméra Locale** et un indice (`0` correspond en général à la webcam intégrée), ou **Flux Réseau** et une URL telle que `rtsp://192.168.1.10:554/stream`.
3. Cliquez sur **Démarrer** sur la tuile de la caméra.
4. Suivez les alertes dans la bannière et dans l'onglet **Analytiques**.

### Raccourcis clavier

| Touche | Action |
|:---:|---|
| `N` | Ajouter une caméra |
| `F` | Activer ou quitter la grille en plein écran |
| `S` | Enregistrer une capture (vue d'une seule caméra) |
| `Échap` | Fermer la vue ou quitter le plein écran |

## Configuration

Modifiez ces réglages dans l'onglet **Configuration**, puis cliquez sur **Enregistrer**.

| Réglage | Clé | Défaut | Plage / choix |
|---|---|---|---|
| Seuil de confiance | `conf_threshold` | 0,35 | 0,10 à 0,90 |
| Taille d'entrée YOLO | `infer_size` | 320 | 192, 256, 320, 416, 640 |
| Inférence toutes les N images | `infer_every` | 2 | 1 à 6 |
| Suivi d'objets | `enable_tracking` | désactivé | activé / désactivé |
| Résolution | `resolution` | 640 x 480 | 320 x 240 à 1920 x 1080 |
| Limite de FPS | `fps_limit` | 30 | 15, 30, 60 |
| Qualité JPEG du flux | `jpeg_quality` | 75 | API uniquement |

Les réglages sont conservés jusqu'à la fermeture de l'application. Redémarrez la caméra pour appliquer un changement de résolution, de limite de FPS ou de fréquence d'inférence.

### Fichiers de données

| Chemin | Contenu |
|---|---|
| `cameras.json` | Liste des caméras enregistrées |
| `notifications.json` | Réglages Telegram, dont le token du bot |
| `threat_data/` | Captures et clips des alertes |

## Notifications Telegram

1. Ouvrez [@BotFather](https://t.me/BotFather), envoyez `/newbot` et copiez le token.
2. Envoyez un message à votre nouveau bot pour l'autoriser à vous écrire.
3. Obtenez votre Chat ID auprès de [@userinfobot](https://t.me/userinfobot).
4. Dans **Configuration**, activez Telegram et saisissez le token et le Chat ID.
5. Cliquez sur **Tester la connexion**, puis sur **Sauvegarder**.

Le fichier `notifications.json` a la forme suivante. Ne publiez jamais vos vraies valeurs :

```json
{
  "telegram": {
    "enabled": true,
    "token": "VOTRE_TOKEN",
    "chat_id": "VOTRE_CHAT_ID",
    "send_snapshot": true,
    "send_video": true,
    "notify_violence": true,
    "notify_fire": true
  }
}
```

## API REST

URL de base : `http://localhost:5000`

| Méthode | Route | Description |
|---|---|---|
| GET | `/video_feed?cam_id=CAM-01` | Flux MJPEG en direct |
| POST | `/api/start` | Démarrer une caméra |
| POST | `/api/stop` | Arrêter une caméra |
| POST | `/api/stop_all` | Arrêter toutes les caméras |
| GET | `/api/stats` | Statistiques d'une caméra (`?cam_id=`) ou de toutes |
| GET | `/api/history?cam_id=` | Historique des détections d'une caméra |
| GET | `/api/cameras` | Caméras enregistrées |
| POST | `/api/cameras/save` | Enregistrer la liste des caméras |
| GET | `/api/threats` | Alertes, avec en option `?type=violence` ou `?type=fire` |
| POST | `/api/threats/clear` | Effacer l'historique des alertes |
| GET | `/api/threat_types` | Types de menaces déclarés |
| GET, POST | `/api/config` | Lire ou modifier les réglages |
| GET | `/api/models` | Lister les modèles disponibles |
| GET, POST | `/api/notifications/config` | Lire ou modifier les notifications |
| POST | `/api/notifications/test/telegram` | Envoyer un message de test |
| GET | `/threat_data/<fichier>` | Télécharger une capture ou un clip |

Les anciennes routes `/api/violence_alerts`, `/api/violence_alerts/clear` et `/violence_data/<fichier>` restent disponibles pour la compatibilité.

Exemple (terminal de type Bash) :

```bash
curl -X POST http://localhost:5000/api/start \
  -H "Content-Type: application/json" \
  -d '{"cam_id": "CAM-01", "source": 0, "source_type": "index"}'
```

## Structure du projet

```
.
├── desktop.py              # Point d'entrée bureau
├── run.py                  # Point d'entrée web
├── splash.py               # Écran de démarrage
├── api/                    # Application Flask et routes
├── camera/
│   ├── manager.py          # Registre des caméras
│   ├── instance.py         # Boucle de capture et de traitement
│   ├── annotator.py        # Dessin et règles de menace
│   ├── persistence.py      # cameras.json
│   └── pose_analyzer.py    # Analyse des chutes (pas encore reliée)
├── core/                   # Réglages, chargement des modèles, inférence parallèle
├── threats/                # Alertes, captures, clips
├── notifications/          # Client Telegram et réglages
├── templates/index.html    # Page du tableau de bord
├── static/                 # CSS, JavaScript, logo
├── yolomodels/             # Poids des modèles (non versionnés)
├── compil.bat              # Script de compilation
├── GodsEye.spec            # Spécification PyInstaller
└── requirements.txt
```

## Compilation de l'exécutable Windows

Avec l'environnement virtuel activé et les modèles en place :

```bat
compil.bat
```

Le script a besoin de `GodsEye.ico`, `static\logo.png`, `templates\`, `static\`, `yolomodels\` et `desktop.py`. Le résultat est `dist\GodsEye\GodsEye.exe`. Distribuez le dossier `dist\GodsEye` en entier.

## Dépannage

| Problème | À vérifier |
|---|---|
| `ModuleNotFoundError: PyQt5` | Exécutez `pip install PyQt5 PyQtWebEngine` |
| Modèle signalé comme indisponible | Vérifiez les noms des fichiers dans `yolomodels/` |
| Impossible d'ouvrir la caméra | Essayez un autre indice, fermez les applications qui utilisent la caméra ou testez l'URL dans VLC |
| FPS faibles | Réduisez la taille d'entrée ou la résolution, augmentez N, désactivez le suivi ou utilisez un GPU |
| Erreurs après activation du suivi | Exécutez `pip install lap` |
| Graphiques vides sans Internet | Chart.js est chargé depuis un CDN |
| Logo ou icône absents dans le `.exe` | PyInstaller 6 place les données dans `_internal` ; `_asset_dir()` dans `splash.py` et `desktop.py` doit les chercher à cet endroit |

## Sécurité et usage responsable

- **L'API n'a aucune authentification.** En mode web, toute personne sur votre réseau peut voir les flux, piloter les caméras et lire le token Telegram. Utilisez-le uniquement sur un réseau de confiance, ou remplacez l'hôte par `127.0.0.1` dans `run.py`.
- **Gardez les secrets hors de Git.** Excluez `notifications.json` et `cameras.json` (les URL des caméras peuvent contenir des mots de passe).
- **Respectez la vie privée.** Informez les personnes filmées et suivez les règles locales sur la vidéosurveillance et la conservation des données.
- **Ne vous fiez pas uniquement au système.** Il peut manquer des événements ou produire de fausses alertes. Il ne remplace ni les détecteurs d'incendie certifiés ni la surveillance humaine.

## Limites connues et feuille de route

- [ ] L'historique des alertes est en mémoire (100 par type de menace) et disparaît au redémarrage
- [ ] Les réglages ne sont pas conservés d'une session à l'autre
- [ ] La vitesse de lecture des clips ne correspond pas exactement au temps réel
- [ ] L'analyse de posture (chutes, personne immobile) est écrite mais pas reliée à la chaîne de traitement
- [ ] Aucune authentification ni comptes utilisateurs

---

<div align="center">

**God's Eye** · SMART EYE, surveillance multi-menaces

</div>
