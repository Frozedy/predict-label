#!/usr/bin/env bash
# Installation unique : paquets Python et navigateur sans interface (environ 5 minutes).
# Python 3.11+ (3.12 recommande) : versions figees de requirements.txt.
# Python 3.10 : versions compatibles de requirements-py310.txt (le modele est reentraine au premier lancement).

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

PY=""
for cmd in python3.12 python3.13 python3.11 python3; do
    if command -v "$cmd" >/dev/null 2>&1; then
        if "$cmd" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
            PY="$cmd"
            break
        fi
    fi
done

if [ -z "$PY" ]; then
    echo "Python 3.10 ou plus recent est requis (3.12 recommande) : https://www.python.org/downloads/"
    exit 1
fi

echo "Python utilise : $PY"

if [ ! -d ".venv" ]; then
    "$PY" -m venv .venv || { echo "Impossible de creer l'environnement virtuel."; exit 1; }
fi

REQ="requirements.txt"
if ! .venv/bin/python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >/dev/null 2>&1; then
    REQ="requirements-py310.txt"
fi

PY_VER=$(.venv/bin/python -c "import sys; print(sys.version.split()[0])")
echo "Environnement virtuel : Python $PY_VER, paquets de $REQ"

.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r "$REQ" || { echo "Echec de l'installation des paquets."; exit 1; }
.venv/bin/pip install -e . || { echo "Echec de l'installation du projet."; exit 1; }
.venv/bin/python -m playwright install chromium || { echo "Echec de l'installation de Chromium."; exit 1; }

if [ ! -f ".env" ]; then
    cp .env.example .env
fi

echo ""
echo "Installation terminee."
echo "  - ./start.sh : lance l'application"
echo "  - ./test.sh  : lance les verifications et les tests automatiques"