# Interface Angular de Predict-Label

L'interface compilée est déjà dans `predictlabel/serving/web/` et servie par FastAPI : **Node.js n'est pas nécessaire
pour utiliser l'application**. Ce dossier ne sert qu'à modifier l'interface.

Prérequis : Node.js 22.22+ (ou 24.15+).

```bash
cd frontend
npm install
npm start            # http://localhost:4200, avec l'API Python lancée à côté (start.bat) : proxy.conf.json relaie les appels
npm run build        # recompile dans ../predictlabel/serving/web
```

Pages (`src/app/pages`) : `analyze` (saisie), `result` (score, check-list, critères bloquants avec conseils, plan d'action et
simulateur), `assistant` (RAG), `benchmark` (comparatif CU2), `history` (historique et régressions CU3), `method` (modèle).
Les appels HTTP sont dans `src/app/core/api.ts`. Le style global est dans `src/styles.scss`.
