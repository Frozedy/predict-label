@echo off
rem Analyse les 20 portails publics tunisiens de predictlabel\data\sites_tn.csv (environ 10 minutes).
cd /d "%~dp0"
.venv\Scripts\python -m predictlabel benchmark --pdf %*
echo Resultats dans le dossier benchmarks\
pause
