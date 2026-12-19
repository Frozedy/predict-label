# Predict-Label (CAD-eAcc-A2)

Estimateur prédictif de conformité WCAG 2.1 par apprentissage automatique. À partir de l'adresse d'un site public,
Predict-Label prédit le score de conformité (0-100) que donnerait probablement la commission de labellisation, avec un
intervalle de prédiction, les 5 critères WCAG les plus bloquants, un plan d'action simulé pour atteindre 80/100, une
check-list d'éligibilité et un rapport PDF accessible. Un assistant (RAG) répond aux questions sur l'accessibilité et la
labellisation.

> Outil d'aide à la décision : le score est une estimation et ne remplace pas l'avis de la commission de labellisation.
> Tant que les dossiers historiques de l'UGE ne sont pas disponibles, le modèle est entraîné sur un **corpus proxy**
> (sites et scores simulés) : voir `docs/REVUE.md`.

## Démarrage rapide (Windows)

1. Installer **Python 3.12** (recommandé ; 3.10 et 3.11 fonctionnent aussi) depuis python.org (cocher « Add Python to PATH »).
   `setup.bat` choisit tout seul la version de Python et la liste de paquets adaptée : `requirements.txt` (versions
   figées, Python 3.11+) ou `requirements-py310.txt` (Python 3.10 ; le modèle est alors réentraîné au premier lancement,
   environ 1 minute).
2. Double-cliquer sur **`setup.bat`** (une seule fois, environ 5 minutes) : paquets Python et navigateur Chromium.
3. Double-cliquer sur **`start.bat`**. Le premier lancement construit le corpus et entraîne le modèle (environ
   6 minutes), puis l'application s'ouvre sur http://127.0.0.1:8000.
4. Pour tout vérifier : **`test.bat`** (installation, 64 tests automatiques, analyse de 5 vrais portails tunisiens).

Node.js n'est **pas** nécessaire : l'interface Angular est déjà compilée dans `predictlabel/serving/web/`.

Le guide pas à pas des tests à faire est dans **`docs/GUIDE_TEST.md`**.

### En ligne de commande

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python run.py
```

### Avec Docker

```bash
docker compose up --build                 # http://localhost:8000
docker compose --profile llm up --build   # + Ollama pour l'assistant
docker compose exec ollama ollama pull qwen2.5:3b
```

## Ce que fait l'application

| Page | Rôle | Cas d'usage |
|---|---|---|
| Analyser un site | saisie de l'URL, du type de service et de la langue du rapport | CU1 |
| Résultat | score, intervalle, verdict par rapport à 80/100, check-list d'éligibilité, critères bloquants avec fiche de correction, **plan d'action et simulateur** (cocher des corrections, voir le score prédit), rapport PDF, alerte de régression | CU1, CU3 |
| Critères WCAG | les 50 critères WCAG 2.1 A et AA expliqués simplement : ce que c'est, à quoi ça sert, comment l'assurer ; recherche et filtres | — |
| Assistant | conversation avec mémoire, réponses en direct (Ollama) et sourcées ; peut utiliser le contexte d'une analyse (« que corriger sur mon site ? ») | — |
| Comparatif | jusqu'à 30 sites analysés en parallèle, classement, critères bloquants communs ; liste prête des portails publics tunisiens | CU2 |
| Historique | sites suivis, évolution du score, régression signalée si le score baisse de 5 points ou plus | CU3 |
| Méthode et modèle | comparaison des modèles, erreur, poids des critères WCAG | — |

L'ancienne interface HTML reste disponible sur `/classic` et la documentation de l'API sur `/docs`.

## L'assistant (RAG)

- Base de connaissances : `predictlabel/advisor/knowledge/*.md` (31 fiches en français et le guide des 50 critères : critères WCAG mesurés, profil
  d'un site labellisable, préparation du dossier, problèmes courants des portails tunisiens, outils de test). Chaque
  section `## ` est une fiche ; la ligne `Critères:` la relie aux critères WCAG. Pour enrichir l'assistant, il suffit
  d'ajouter des sections.
- Recherche : BM25 en français (sans accents, racinisation légère) + renforcement par critère WCAG et par synonymes
  (« contraste » → 1.4.3). Aucun service externe.
- **Ollama** (local, gratuit) : s'il tourne sur le PC, il est **détecté automatiquement** et le meilleur modèle de
  discussion installé est choisi (les modèles d'embedding sont ignorés). Les réponses s'affichent au fil de l'eau et
  l'assistant se souvient de la conversation. Pour imposer un modèle : `PL_LLM_MODEL=llama3.2` dans `.env`.
  Si aucun modèle n'est installé : `ollama pull qwen2.5:3b` (bon en français, 2 Go).
- Sans Ollama : **mode extractif** (la fiche la plus pertinente, avec ses sources).
- API compatible OpenAI : voir `.env.example`.
  Le modèle de langage ne reçoit que les fiches retrouvées et doit les citer ([1], [2]...).

## Commandes

| Commande | Rôle |
|---|---|
| `python run.py` | construit données et modèle si besoin, lance l'application |
| `python -m predictlabel build-corpus` | génère le corpus proxy et extrait ses caractéristiques |
| `python -m predictlabel build-corpus --manifest dossiers_uge.csv` | ingère les **vrais dossiers** (voir `predictlabel/data/ingest.py`) |
| `python -m predictlabel train` | compare les modèles, sauvegarde le meilleur, écrit `docs/evaluation_report.md` |
| `python -m predictlabel evaluate-final --confirm` | évaluation unique sur le jeu de test verrouillé, écrit `docs/validation_report.md` |
| `python -m predictlabel predict <url> --pdf rapport.pdf` | analyse un site en ligne de commande |
| `python -m predictlabel benchmark [--limit 5] [--pdf]` | analyse les portails de `predictlabel/data/sites_tn.csv`, écrit `benchmarks/*.md/.csv/.json` |
| `python -m predictlabel ask "comment corriger le contraste ?"` | interroge l'assistant |
| `python scripts/smoke_test.py [--online]` | vérifie l'installation |
| `python -m pytest` | lance les 64 tests |

(Utiliser `.venv\Scripts\python` à la place de `python` si l'environnement virtuel n'est pas activé.)

## API principale

`POST /analyses` (url, service_type, lang) → `GET /analyses/{id}` (score, intervalle, bloquants, check-list, plan,
conseils, régression) → `GET /analyses/{id}/report.pdf`. Simulation : `POST /analyses/{id}/simulate {"fixes": ["alt", "focus"]}`.
Assistant : `POST /advisor/ask`. Comparatif : `POST /benchmarks`, `GET /benchmarks/{id}`. Historique : `GET /history/sites`.

## Organisation du code

```
predictlabel/
  data/        proxy.py (corpus simulé), ingest.py (manifeste -> caractéristiques -> CSV), sites_tn.csv
  extractors/  crawl.py, static.py (HTML), dynamic.py (axe-core, clavier, contraste, reflow)
  features/    schema.py, extract.py, criteria.py (SHAP -> critères WCAG)
  training/    train.py (Ridge, RF, XGBoost, LightGBM + Optuna), evaluation.py, final_eval.py, augment.py
  advisor/     retriever.py (BM25), llm.py (Ollama/OpenAI), advisor.py, knowledge/*.md
  serving/     api.py, jobs.py, predictor.py, planner.py (simulateur et check-list), history.py (SQLite), web/ (Angular compilé)
  reports/     modèle du rapport PDF
frontend/      sources Angular 22
docs/          REVUE.md, GUIDE_TEST.md, rapports d'évaluation et de validation, dictionnaire de données
```

## Configuration utile

| Variable | Défaut | Rôle |
|---|---|---|
| `PL_LLM_PROVIDER` | `auto` | moteur de l'assistant : auto, ollama, openai, none |
| `PL_BLOCK_PRIVATE_URLS` | `0` | `1` refuse les adresses internes (à activer sur un serveur partagé ; activé dans Docker) |

Les seuils (80/100, 3 pages, délais) sont dans `predictlabel/config.py`.
