from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PROXY_DIR = DATA_DIR / "proxy_sites"
CORPUS_DIR = DATA_DIR / "corpus"
LOCKED_DIR = DATA_DIR / "locked"
JOBS_DIR = DATA_DIR / "jobs"
MODELS_DIR = ROOT / "models"
DOCS_DIR = ROOT / "docs"

SEED = 42

# The commission's score definition is still TBD, so the target is kept configurable.
TARGET_COLUMN = "score"
TARGET_MIN = 0.0
TARGET_MAX = 100.0
LABEL_THRESHOLD = 80.0

# Crawling limits (time budget for the 3 minute KPI)
MAX_PAGES = 3
PAGE_TIMEOUT_MS = 30_000
MAX_TAB_STEPS = 40
CRAWL_DELAY_S = 0.5
USER_AGENT = "PredictLabel/0.1 (accessibility research prototype)"

INTERVAL_COVERAGE = 0.90

DISCLAIMER = {
    "fr": "Outil d'aide à la décision : ce score est une estimation et ne remplace pas "
          "l'avis de la commission de labellisation.",
    "en": "Decision-support tool: this score is an estimate and does not replace "
          "the labelling commission's decision.",
}
