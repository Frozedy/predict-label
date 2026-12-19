@echo off
rem Verification de l'installation puis tests automatiques (environ 2 minutes).
cd /d "%~dp0"
if not exist .venv ( echo Lancez d'abord setup.bat. & pause & exit /b 1 )
if not exist models\model.joblib ( .venv\Scripts\python run.py --setup )
echo.
echo === 1/3 Verification de l'installation ===
.venv\Scripts\python scripts\smoke_test.py --online
echo.
echo === 2/3 Tests automatiques (pytest) ===
.venv\Scripts\python -m pytest -q
echo.
echo === 3/3 Benchmark sur 5 portails publics tunisiens ===
.venv\Scripts\python -m predictlabel benchmark --limit 5
echo Resultats dans le dossier benchmarks\
pause
