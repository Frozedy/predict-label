#!/usr/bin/env bash
# Analyse les 20 portails publics tunisiens de predictlabel/data/sites_tn.csv (environ 10 minutes).

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

.venv/bin/python -m predictlabel benchmark --pdf "$@"
echo "Resultats dans le dossier benchmarks/"