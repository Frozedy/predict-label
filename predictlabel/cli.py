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


def cmd_benchmark(args):
    """CU2: analyse a list of real sites and write a comparison (CSV, JSON, Markdown)."""
    import csv
    from datetime import datetime

    from predictlabel.extractors.dynamic import SiteError
    from predictlabel.serving.history import History
    from predictlabel.serving.jobs import run_analysis
    from predictlabel.serving.predictor import Predictor

    sites_file = Path(args.sites) if args.sites else Path(__file__).parent / "data" / "sites_tn.csv"
    with open(sites_file, newline="", encoding="utf-8") as f:
        sites = list(csv.DictReader(f))[: args.limit or None]
    predictor, history = Predictor(), History()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    rows = []
    for i, site in enumerate(sites, 1):
        print(f"[{i}/{len(sites)}] {site['name']} - {site['url']}", file=sys.stderr)
        row = {"name": site["name"], "url": site["url"], "sector": site.get("sector", ""), "status": "ok"}
        try:
            pdf = out_dir / f"benchmark-{stamp}-{i:02d}.pdf" if args.pdf else None
            r = run_analysis(site["url"], predictor, site.get("service_type", "unknown"), "fr", pdf, history=history)
            history.add(f"bench-{stamp}-{i:02d}", r, pdf)
            p = r["prediction"]
            row.update(score=p["score"], low=p["interval"][0], high=p["interval"][1],
                       blockers=";".join(b["criterion"] for b in p["top_blockers"]),
                       out_of_range=len(p["out_of_range"]), pages=len(r["pages"]), duration_s=r["duration_s"],
                       checklist_fail=r["checklist"]["counts"]["fail"],
                       plan_final=(r.get("action_plan") or {}).get("final_score"),
                       axe_critical=round(r["features"]["axe_critical"], 1), framework=r["features"]["framework"])
            print(f"    score {p['score']} [{p['interval'][0]}-{p['interval'][1]}]  blockers {row['blockers']}  ({r['duration_s']} s)", file=sys.stderr)
        except SiteError as e:
            row.update(status=e.code, error=str(e))
            print(f"    failed: {e.code} - {e}", file=sys.stderr)
        except Exception as e:
            row.update(status="internal_error", error=str(e))
            print(f"    failed: {e}", file=sys.stderr)
        rows.append(row)
    keys = ["name", "url", "sector", "status", "score", "low", "high", "blockers", "checklist_fail", "plan_final",
            "axe_critical", "framework", "out_of_range", "pages", "duration_s", "error"]
    with open(out_dir / f"benchmark-{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    ok = sorted((r for r in rows if r["status"] == "ok"), key=lambda r: -r["score"])
    lines = [f"# Benchmark Predict-Label - {stamp}", "", config.DISCLAIMER["fr"], "",
             f"{len(ok)} site(s) analysé(s) sur {len(rows)}.", "",
             "| Rang | Site | Score | Intervalle | Critères bloquants | Échecs check-list | Score après plan | Durée (s) |",
             "|---|---|---|---|---|---|---|---|"]
    for k, r in enumerate(ok, 1):
        lines.append(f"| {k} | [{r['name']}]({r['url']}) | {r['score']} | {r['low']}-{r['high']} | {r['blockers']} | "
                     f"{r['checklist_fail']} | {r['plan_final']} | {r['duration_s']} |")
    failed = [r for r in rows if r["status"] != "ok"]
    if failed:
        lines += ["", "## Sites non analysés", ""] + [f"- {r['name']} ({r['url']}) : {r['status']} - {r.get('error', '')}" for r in failed]
    (out_dir / f"benchmark-{stamp}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / f"benchmark-{stamp}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out_dir / f'benchmark-{stamp}.md'}", file=sys.stderr)


def cmd_ask(args):
    from predictlabel.advisor import advisor

    r = advisor.answer(" ".join(args.question))
    print(r["answer"])
    print("\nSources (" + r["mode"] + "): " + "; ".join(f"[{s['n']}] {s['title']}" for s in r["sources"]))


def cmd_serve(args):
    import uvicorn

    from predictlabel.serving.api import create_app

    uvicorn.run(create_app(workers=args.workers), host=args.host, port=args.port)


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

    p = sub.add_parser("benchmark", help="analyse a list of real sites (default: Tunisian public portals)")
    p.add_argument("--sites", help="CSV with name,url,service_type columns (default: predictlabel/data/sites_tn.csv)")
    p.add_argument("--out", default="benchmarks")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--pdf", action="store_true", help="also write one PDF report per site")
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("ask", help="ask the WCAG advisor (RAG) a question")
    p.add_argument("question", nargs="+")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("serve", help="start the API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--workers", type=int, default=2)
    p.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    args.func(args)


if __name__ == "__main__":
    main()
