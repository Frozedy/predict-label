#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if [ ! -d ".venv" ]; then
    echo "Lancez d'abord ./setup.sh."
    exit 1
fi

.venv/bin/python run.py "$@"