@echo off
rem Installation unique : paquets Python et navigateur sans interface (environ 5 minutes).
rem Python 3.11+ (3.12 recommande) : versions figees de requirements.txt.
rem Python 3.10 : versions compatibles de requirements-py310.txt (le modele est reentraine au premier lancement).
setlocal
cd /d "%~dp0"

set "PY="
for %%V in (3.12 3.13 3.11) do (
    if not defined PY (
        py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
    )
)
if not defined PY (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo Python 3.10 ou plus recent est requis ^(3.12 recommande^) : https://www.python.org/downloads/
    echo Cochez "Add Python to PATH" pendant l'installation.
    pause
    exit /b 1
)
echo Python utilise : %PY%

if not exist .venv (
    %PY% -m venv .venv || (echo Impossible de creer l'environnement virtuel. & pause & exit /b 1)
)
set "REQ=requirements.txt"
.venv\Scripts\python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" || set "REQ=requirements-py310.txt"
for /f "delims=" %%v in ('.venv\Scripts\python -c "import sys; print(sys.version.split()[0])"') do echo Environnement virtuel : Python %%v, paquets de %REQ%

.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r %REQ% || (echo Echec de l'installation des paquets. & pause & exit /b 1)
.venv\Scripts\pip install -e . || (echo Echec de l'installation du projet. & pause & exit /b 1)
.venv\Scripts\python -m playwright install chromium || (echo Echec de l'installation de Chromium. & pause & exit /b 1)
if not exist .env copy .env.example .env >nul
echo.
echo Installation terminee.
echo   - start.bat  : lance l'application
echo   - test.bat   : lance les verifications et les tests automatiques
pause
