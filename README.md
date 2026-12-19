# Predict-Label (CAD-eAcc-A2)

Predicts the WCAG 2.1 conformity score (0-100) of a public organisation's website from its URL, before the labelling
dossier is filed. It returns a score, a prediction interval and the 5 WCAG criteria that block the site the most,
through a web page, a JSON API and a PDF report.

> Decision-support tool: the score is an estimate and does not replace the labelling commission.


## Start it (Windows)

1. Install Python 3.11 or newer from python.org (tick "Add Python to PATH").
2. Double-click **`setup.bat`** once. It installs the packages and the headless browser (about 5 minutes).
3. Double-click **`start.bat`**. The first launch builds the data and trains the model (about 4 minutes),
   then the app opens at http://127.0.0.1:8000.

Same thing from a terminal:

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python run.py
```

## Commands

| Command | What it does |
|---|---|
| `python run.py` | builds data and model if missing, starts the web app |
| `python -m predictlabel build-corpus` | generates the proxy corpus and extracts its features |
| `python -m predictlabel train` | compares the models, saves the best one, writes `docs/evaluation_report.md` |
| `python -m predictlabel evaluate-final --confirm` | one-shot evaluation on the locked test set, writes `docs/validation_report.md` |
| `python -m predictlabel predict <url> --pdf report.pdf` | analyses one site from the command line |
| `python -m predictlabel serve` | starts the API only |
| `python -m pytest` | runs the 31 tests |

(Use `.venv\Scripts\python` instead of `python` if the virtual environment is not activated.)
