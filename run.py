"""Start Predict-Label.

    python run.py            build the data and model if missing, then open the web app
    python run.py --setup    only build the data and model
    python run.py --port 8080

On the first launch it builds the proxy corpus and trains the model (about 4 minutes).
"""
import argparse
import os
import threading
import webbrowser
from pathlib import Path


def load_env(path=Path(__file__).parent / ".env"):
    """Read KEY=VALUE lines from .env (LLM settings...) without overriding the real environment."""
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

from predictlabel import config
from predictlabel.cli import main as cli


def prepare():
    if not (config.CORPUS_DIR / "train.csv").exists():
        print("First launch: building the proxy corpus (about 2 minutes)...")
        cli(["build-corpus"])
    model = config.MODELS_DIR / "model.joblib"
    if model.exists():
        try:  # a model trained with other library versions may not load: retrain instead of crashing
            from predictlabel.serving.predictor import Predictor
            Predictor(model)
        except Exception as e:
            print(f"The saved model cannot be loaded here ({type(e).__name__}: {e}); retraining it.")
            model.unlink()
    if not model.exists():
        print("Training the model (about 3 minutes)...")
        cli(["train"])


def main():
    parser = argparse.ArgumentParser(description="Start the Predict-Label web app")
    parser.add_argument("--setup", action="store_true", help="only build the corpus and the model")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to open the app to the local network / Docker")
    args = parser.parse_args()

    prepare()
    if args.setup:
        return
    url = f"http://127.0.0.1:{args.port}"
    print(f"\nPredict-Label is running at {url}  (API docs: {url}/docs)\nPress Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(2, webbrowser.open, [url]).start()
    cli(["serve", "--host", args.host, "--port", str(args.port)])


if __name__ == "__main__":
    main()
