@echo off

REM ═══════════════════════════════════════════════════════════════════
REM  start.bat - pseudo executable de Smart Eye
REM ═══════════════════════════════════════════════════════════════════

set "VENV_PY=%CD%\venv_godseye\Scripts\python.exe"

echo.
echo  Lancement de l'app ...
echo.
 
"%VENV_PY%" "desktop.py"

echo.
echo  app successfully launch...
echo.
