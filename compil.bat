@echo off
REM ═══════════════════════════════════════════════════════════════════
REM  compil.bat — Compilation SMART EYE en .exe
REM  Prérequis : activer venv_godseye avant de lancer ce script
REM ═══════════════════════════════════════════════════════════════════

echo.
echo  [CHECK] Verification des assets requis...
echo.

IF NOT EXIST "GodsEye.ico"        ( echo  [ERREUR] GodsEye.ico manquant ! & exit /b 1 )
IF NOT EXIST "static\logo.png"    ( echo  [ERREUR] static\logo.png manquant ! & exit /b 1 )
IF NOT EXIST "templates"          ( echo  [ERREUR] dossier templates\ manquant ! & exit /b 1 )
IF NOT EXIST "static"             ( echo  [ERREUR] dossier static\ manquant ! & exit /b 1 )
IF NOT EXIST "yolomodels"         ( echo  [ERREUR] dossier yolomodels\ manquant ! & exit /b 1 )
IF NOT EXIST "desktop.py"         ( echo  [ERREUR] desktop.py manquant ! & exit /b 1 )

echo  [OK] Tous les assets sont presents.
echo.
echo  [BUILD] Lancement PyInstaller...
echo.
REM NOTE: ne pas inserer de lignes REM dans la commande multi-lignes PyInstaller.

set "VENV_PY=%CD%\venv_godseye\Scripts\python.exe"
set "USE_VENV_PYI=0"
set "USE_PY_LAUNCHER=0"

IF EXIST "%VENV_PY%" (
  "%VENV_PY%" -c "import PyInstaller" >nul 2>nul
  IF %ERRORLEVEL% EQU 0 (
    set "USE_VENV_PYI=1"
    echo  [INFO] Utilisation du venv local: venv_godseye.
  ) ELSE (
    echo  [ERREUR] PyInstaller absent dans venv_godseye.
    echo  [AIDE] Lance: .\venv_godseye\Scripts\python.exe -m pip install pyinstaller
    exit /b 1
  )
) ELSE (
  where pyinstaller >nul 2>nul
  IF %ERRORLEVEL% NEQ 0 (
    py -c "import PyInstaller" >nul 2>nul
    IF %ERRORLEVEL% EQU 0 (
      set "USE_PY_LAUNCHER=1"
      echo  [INFO] pyinstaller introuvable dans PATH, utilisation de "py -m PyInstaller".
    ) ELSE (
      echo  [ERREUR] PyInstaller n'est pas installe dans cet environnement.
      echo  [AIDE] Active ton venv puis lance: pip install pyinstaller
      exit /b 1
    )
  )
)

IF "%USE_VENV_PYI%"=="1" (
  "%VENV_PY%" -m PyInstaller --noconfirm --onedir --windowed ^
  --name "GodsEye" ^
  --icon "GodsEye.ico" ^
  --add-data "templates;templates" ^
  --add-data "static;static" ^
  --add-data "yolomodels;yolomodels" ^
  --add-data "GodsEye.ico;." ^
  --collect-all ultralytics ^
  --hidden-import flask_cors ^
  --hidden-import engineio ^
  --hidden-import engineio.async_drivers ^
  --hidden-import cv2 ^
  --hidden-import numpy ^
  --hidden-import PIL ^
  --hidden-import PIL.Image ^
  --hidden-import requests ^
  --hidden-import pkg_resources.py2_compat ^
  --hidden-import webview ^
  --hidden-import webview.platforms.winforms ^
  --hidden-import webview.platforms.cef ^
  --hidden-import clr ^
  --hidden-import PyQt5 ^
  --hidden-import PyQt5.QtCore ^
  --hidden-import PyQt5.QtGui ^
  --hidden-import PyQt5.QtWidgets ^
  --hidden-import PyQt5.QtWebEngineWidgets ^
  --hidden-import PyQt5.QtWebEngineCore ^
  --hidden-import PyQt5.sip ^
  --hidden-import torch ^
  --hidden-import torch.nn ^
  --hidden-import torch.nn.functional ^
  --hidden-import torch.optim ^
  --hidden-import torchvision ^
  --hidden-import torchvision.transforms ^
  --exclude-module "tensorflow" ^
  --exclude-module "sklearn" ^
  --exclude-module "matplotlib" ^
  --exclude-module "scipy" ^
  --exclude-module "pandas" ^
  --exclude-module "notebook" ^
  --exclude-module "IPython" ^
  desktop.py
) ELSE IF "%USE_PY_LAUNCHER%"=="1" (
  py -m PyInstaller --noconfirm --onedir --windowed ^
  --name "GodsEye" ^
  --icon "GodsEye.ico" ^
  --add-data "templates;templates" ^
  --add-data "static;static" ^
  --add-data "yolomodels;yolomodels" ^
  --add-data "GodsEye.ico;." ^
  --collect-all ultralytics ^
  --hidden-import flask_cors ^
  --hidden-import engineio ^
  --hidden-import engineio.async_drivers ^
  --hidden-import cv2 ^
  --hidden-import numpy ^
  --hidden-import PIL ^
  --hidden-import PIL.Image ^
  --hidden-import requests ^
  --hidden-import pkg_resources.py2_compat ^
  --hidden-import webview ^
  --hidden-import webview.platforms.winforms ^
  --hidden-import webview.platforms.cef ^
  --hidden-import clr ^
  --hidden-import PyQt5 ^
  --hidden-import PyQt5.QtCore ^
  --hidden-import PyQt5.QtGui ^
  --hidden-import PyQt5.QtWidgets ^
  --hidden-import PyQt5.QtWebEngineWidgets ^
  --hidden-import PyQt5.QtWebEngineCore ^
  --hidden-import PyQt5.sip ^
  --hidden-import torch ^
  --hidden-import torch.nn ^
  --hidden-import torch.nn.functional ^
  --hidden-import torch.optim ^
  --hidden-import torchvision ^
  --hidden-import torchvision.transforms ^
  --exclude-module "tensorflow" ^
  --exclude-module "sklearn" ^
  --exclude-module "matplotlib" ^
  --exclude-module "scipy" ^
  --exclude-module "pandas" ^
  --exclude-module "notebook" ^
  --exclude-module "IPython" ^
  desktop.py
) ELSE (
  pyinstaller --noconfirm --onedir --windowed ^
  --name "GodsEye" ^
  --icon "GodsEye.ico" ^
  --add-data "templates;templates" ^
  --add-data "static;static" ^
  --add-data "yolomodels;yolomodels" ^
  --add-data "GodsEye.ico;." ^
  --collect-all ultralytics ^
  --hidden-import flask_cors ^
  --hidden-import engineio ^
  --hidden-import engineio.async_drivers ^
  --hidden-import cv2 ^
  --hidden-import numpy ^
  --hidden-import PIL ^
  --hidden-import PIL.Image ^
  --hidden-import requests ^
  --hidden-import pkg_resources.py2_compat ^
  --hidden-import webview ^
  --hidden-import webview.platforms.winforms ^
  --hidden-import webview.platforms.cef ^
  --hidden-import clr ^
  --hidden-import PyQt5 ^
  --hidden-import PyQt5.QtCore ^
  --hidden-import PyQt5.QtGui ^
  --hidden-import PyQt5.QtWidgets ^
  --hidden-import PyQt5.QtWebEngineWidgets ^
  --hidden-import PyQt5.QtWebEngineCore ^
  --hidden-import PyQt5.sip ^
  --hidden-import torch ^
  --hidden-import torch.nn ^
  --hidden-import torch.nn.functional ^
  --hidden-import torch.optim ^
  --hidden-import torchvision ^
  --hidden-import torchvision.transforms ^
  --exclude-module "tensorflow" ^
  --exclude-module "sklearn" ^
  --exclude-module "matplotlib" ^
  --exclude-module "scipy" ^
  --exclude-module "pandas" ^
  --exclude-module "notebook" ^
  --exclude-module "IPython" ^
  desktop.py
)

IF %ERRORLEVEL% NEQ 0 (
  echo.
  echo  [ERREUR] Build echoue. Voir les logs ci-dessus.
  exit /b %ERRORLEVEL%
)

echo.
echo  [OK] Build termine avec succes !
echo  [->] Executable : dist\GodsEye\GodsEye.exe
echo.
pause