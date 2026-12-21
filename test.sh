#!/usr/bin/env bash
# Verification de l'installation puis tests automatiques (environ 2 minutes).

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if [ ! -d ".venv" ]; then
    echo "Lancez d'abord ./setup.sh."
    exit 1
fi

if [ ! -f "models/model.joblib" ]; then
    .venv/bin/python run.py --setup
fi

echo ""
echo "=== 1/3 Verification de l'installation ==="
.venv/bin/python scripts/smoke_test.py --online

echo ""
echo "=== 2/3 Tests automatiques (pytest) ==="
.venv/bin/python -m pytest -q

echo ""
echo "=== 3/3 Benchmark sur 5 portails publics tunisiens ==="
.venv/bin/python -m predictlabel benchmark --limit 5
echo "Resultats dans le dossier benchmarks/"