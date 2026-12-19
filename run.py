"""Start Predict-Label.

    python run.py            build the data and model if missing, then open the web app
    python run.py --setup    only build the data and model
    python run.py --port 8080

On the first launch it builds the proxy corpus and trains the model (about 4 minutes).
"""
import argparse
import threading
import webbrowser

from predictlabel import config
from predictlabel.cli import main as cli


def prepare():
    if not (config.CORPUS_DIR / "train.csv").exists():
        print("First launch: building the proxy corpus (about 2 minutes)...")
        cli(["build-corpus"])
    if not (config.MODELS_DIR / "model.joblib").exists():
        print("Training the model (about 2 minutes)...")
        cli(["train"])


def main():
    parser = argparse.ArgumentParser(description="Start the Predict-Label web app")
    parser.add_argument("--setup", action="store_true", help="only build the corpus and the model")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    prepare()
    if args.setup:
        return
    url = f"http://127.0.0.1:{args.port}"
    print(f"\nPredict-Label is running at {url}  (API docs: {url}/docs)\nPress Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(2, webbrowser.open, [url]).start()
    cli(["serve", "--port", str(args.port)])


if __name__ == "__main__":
    main()
