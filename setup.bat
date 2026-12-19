@echo off
rem One-time installation: Python packages and the headless browser.
cd /d "%~dp0"
if not exist .venv (
    python -m venv .venv || (echo Python 3.11+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .
.venv\Scripts\python -m playwright install chromium
echo.
echo Installation finished. Double-click start.bat to launch Predict-Label.
pause
