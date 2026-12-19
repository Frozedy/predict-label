@echo off
cd /d "%~dp0"
if not exist .venv (
    echo Lancez d'abord setup.bat.
    pause
    exit /b 1
)
.venv\Scripts\python run.py %*
pause
