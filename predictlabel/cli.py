import argparse
import json
import sys
from pathlib import Path

from predictlabel import config


def cmd_build_corpus(args):
    from predictlabel.data import ingest, proxy

    if args.manifest:
        meta = ingest.ingest(Path(args.manifest), workers=args.workers, source="uge")
    else:
        manifest, rows = proxy.generate(n_orgs=args.orgs)
        print(f"Generated {len(rows)} proxy dossiers")
        server, base = ingest.serve_directory(config.PROXY_DIR)
        meta = ingest.ingest(manifest, base_url=base, workers=args.workers)
        server.shutdown()
    print(json.dumps({k: meta[k] for k in ("dossiers_extracted", "train_rows", "locked_test_rows", "organisations")}, indent=2))


def cmd_train(args):
    from predictlabel.training import train

    summary = train.run()
    print(f"Saved models/model.joblib ({summary['selected']}); report in docs/evaluation_report.md")


def cmd_evaluate_final(args):
    from predictlabel.training import final_eval

    if not args.confirm:
        sys.exit("This uses the locked test set and is logged. Re-run with --confirm.")
    try:
        r = final_eval.run(force=args.force)
    except final_eval.LockedSetError as e:
        sys.exit(str(e))
    print(json.dumps({k: r[k] for k in ("n", "metrics", "interval_coverage", "top5_overlap")}, indent=2))


def cmd_predict(args):
    from predictlabel.extractors.dynamic import SiteError
    from predictlabel.serving.jobs import run_analysis
    from predictlabel.serving.predictor import Predictor

    try:
        result = run_analysis(args.url, Predictor(), args.service_type, args.lang, args.pdf,
                              on_progress=lambda s: print(f"... {s}", file=sys.stderr))
    except SiteError as e:
        sys.exit(f"Error ({e.code}): {e}")
    result.pop("features")
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_serve(args):
    import uvicorn

    from predictlabel.serving.api import create_app

    uvicorn.run(create_app(), host=args.host, port=args.port)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="predict-label")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build-corpus", help="extract features for every dossier (proxy corpus by default)")
    p.add_argument("--manifest", help="CSV of real dossiers with a url column")
    p.add_argument("--orgs", type=int, default=70)
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(func=cmd_build_corpus)

    p = sub.add_parser("train", help="compare models, save the best one and the evaluation report")
    p.set_defaults(func=cmd_train)

    p = sub.add_parser("evaluate-final", help="one-shot evaluation on the locked test set")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_evaluate_final)

    p = sub.add_parser("predict", help="analyse one URL")
    p.add_argument("url")
    p.add_argument("--service-type", default="unknown", choices=["info", "form", "transactional", "unknown"])
    p.add_argument("--lang", default="fr", choices=["fr", "en"])
    p.add_argument("--pdf", help="write the PDF report to this path")
    p.set_defaults(func=cmd_predict)

    p = sub.add_parser("serve", help="start the API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    args.func(args)


if __name__ == "__main__":
    main()
