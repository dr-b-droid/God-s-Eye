@echo off
REM ═══════════════════════════════════════════════════════════════════
REM  build_godseye.bat — Compilation SMART EYE en .exe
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

pyinstaller --noconfirm --onedir --windowed ^
  --name "GodsEye" ^
  --icon "GodsEye.ico" ^
  --add-data "templates;templates" ^
  --add-data "static;static" ^
  --add-data "yolomodels;yolomodels" ^
  --add-data "GodsEye.ico;." ^
  --exclude-module "tensorflow" ^
  --exclude-module "sklearn" ^
  --exclude-module "matplotlib" ^
  --exclude-module "scipy" ^
  --exclude-module "pandas" ^
  desktop.py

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