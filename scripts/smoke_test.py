"""Vérification de l'installation de Predict-Label (environ 1 minute).

    python scripts/smoke_test.py            vérifie tout, hors Internet
    python scripts/smoke_test.py --online   teste aussi l'analyse d'un vrai site (portail public tunisien)

Chaque étape affiche OK ou ECHEC avec la piste de correction.
"""
import argparse
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
results = []


def step(name, hint=""):
    def deco(fn):
        def run():
            t = time.perf_counter()
            try:
                detail = fn() or ""
                results.append(True)
                print(f"  OK     {name} ({time.perf_counter() - t:.1f} s) {detail}")
            except Exception as e:
                results.append(False)
                print(f"  ECHEC  {name}: {type(e).__name__}: {e}")
                if hint:
                    print(f"         -> {hint}")
                if "-v" in sys.argv:
                    traceback.print_exc()
        return run
    return deco


@step("Version de Python", "Installez Python 3.10 ou plus récent (3.12 recommandé) depuis python.org")
def python_version():
    assert sys.version_info >= (3, 10), sys.version
    v = sys.version.split()[0]
    return v + ("" if sys.version_info >= (3, 11) else " (versions de compatibilité requirements-py310.txt)")


@step("Paquets Python", "Relancez setup.bat (ou pip install -r requirements.txt)")
def packages():
    import fastapi, lightgbm, pandas, playwright, shap, sklearn, xgboost  # noqa: F401
    return f"pandas {pandas.__version__}, scikit-learn {sklearn.__version__}"


@step("Navigateur Chromium (Playwright)", "Lancez : .venv\\Scripts\\python -m playwright install chromium")
def chromium():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        v = b.version
        b.close()
    return f"Chromium {v}"


@step("Modèle entraîné", "Lancez start.bat une première fois (il construit le corpus et entraîne le modèle)")
def model():
    from predictlabel.serving.predictor import Predictor
    pr = Predictor()
    return f"{pr.bundle['model_name']} version {pr.version}"


@step("Analyse complète d'une page de test (navigateur + modèle + plan + PDF)")
def local_analysis():
    from predictlabel.data.ingest import serve_directory
    from predictlabel.serving.jobs import run_analysis
    from predictlabel.serving.predictor import Predictor
    server, base = serve_directory(ROOT / "tests" / "fixtures")
    try:
        out = ROOT / "data" / "smoke_report.pdf"
        out.parent.mkdir(exist_ok=True)
        r = run_analysis(f"{base}/bad.html", Predictor(), "form", "fr", out)
    finally:
        server.shutdown()
    p = r["prediction"]
    assert out.exists() and out.read_bytes()[:4] == b"%PDF"
    assert r["action_plan"]["steps"], "plan d'action vide"
    return f"score {p['score']} [{p['interval'][0]}-{p['interval'][1]}], {r['duration_s']} s, PDF {out.name}"


@step("Assistant RAG (base de connaissances)")
def advisor():
    from predictlabel.advisor import advisor as a
    r = a.answer("Comment corriger le contraste ?")
    assert r["sources"] and r["sources"][0]["criteria"] == ["1.4.3"]
    return f"{len(a.retriever().chunks)} fiches, mode {r['mode']}"


@step("Interface web Angular compilée", "Le dossier predictlabel/serving/web manque : cd frontend && npm install && npm run build")
def web():
    index = ROOT / "predictlabel" / "serving" / "web" / "index.html"
    assert index.exists()
    return "predictlabel/serving/web/index.html"


@step("Analyse d'un vrai site tunisien (Internet)", "Vérifiez la connexion Internet ou le proxy ; certains sites bloquent les robots")
def online():
    from predictlabel.serving.jobs import run_analysis
    from predictlabel.serving.predictor import Predictor
    r = run_analysis("https://www.pm.gov.tn", Predictor(), "info", "fr")
    return f"pm.gov.tn : score {r['prediction']['score']} en {r['duration_s']} s"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    ap.add_argument("-v", action="store_true")
    args = ap.parse_args()
    print("Vérification de Predict-Label\n")
    for f in (python_version, packages, chromium, model, local_analysis, advisor, web):
        f()
    if args.online:
        online()
    print(f"\n{sum(results)}/{len(results)} vérifications réussies.")
    sys.exit(0 if all(results) else 1)
