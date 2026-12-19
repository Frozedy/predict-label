"""One-shot evaluation on the locked test dossiers (A4, D4.1).

Every access is logged. Running it a second time needs force=True and is recorded
as such, so a second look at the test set is always visible.
"""
import csv
import getpass
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from predictlabel import config
from predictlabel.serving.predictor import Predictor
from predictlabel.training import evaluation

ACCESS_LOG = config.LOCKED_DIR / "access_log.csv"


class LockedSetError(Exception):
    pass


def _log_access(model_version, forced):
    first = not ACCESS_LOG.exists()
    with open(ACCESS_LOG, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if first:
            writer.writerow(["timestamp", "user", "model_version", "forced"])
        writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), getpass.getuser(), model_version, forced])


def run(force=False):
    if ACCESS_LOG.exists() and not force:
        raise LockedSetError(f"The locked test set was already used (see {ACCESS_LOG}). Use --force to run again; it will be logged.")
    predictor = Predictor()
    _log_access(predictor.version, force)
    df = pd.read_csv(config.LOCKED_DIR / "locked_test.csv")

    preds = [predictor.predict(row, json.loads(row["axe_by_criterion"]), row["service_type"]) for row in df.to_dict("records")]
    y = df[config.TARGET_COLUMN].to_numpy()
    score = np.array([p["score"] for p in preds])
    inside = np.array([p["interval"][0] <= t <= p["interval"][1] for p, t in zip(preds, y)])

    overlaps = []
    for p, truth in zip(preds, df["true_blockers"].fillna("")):
        true_set = set(filter(None, truth.split(";")))
        if true_set:
            predicted = {b["criterion"] for b in p["top_blockers"]}
            overlaps.append(len(predicted & true_set) / min(5, len(true_set)))

    below_true = y < config.LABEL_THRESHOLD
    below_pred = score < config.LABEL_THRESHOLD
    snapshot = df["snapshot_available"].astype(bool).to_numpy()
    err = np.abs(y - score)
    result = {
        "model_version": predictor.version,
        "model_name": predictor.bundle["model_name"],
        "n": len(df),
        "n_orgs": int(df["org_id"].nunique()),
        "metrics": evaluation.metrics(y, score),
        "ci95": evaluation.bootstrap_ci(y, score, df["org_id"]),
        "interval_coverage": float(inside.mean()),
        "top5_overlap": float(np.mean(overlaps)) if overlaps else None,
        "threshold_agreement": float((below_true == below_pred).mean()),
        "flagged_for_rework": float(below_pred.mean()),
        "truly_below_threshold": float(below_true.mean()),
        "mae_with_snapshot": float(err[snapshot].mean()) if snapshot.any() else None,
        "mae_without_snapshot": float(err[~snapshot].mean()) if (~snapshot).any() else None,
        "n_with_snapshot": int(snapshot.sum()),
        "forced": force,
    }
    (config.MODELS_DIR / "final_evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    write_report(result)
    return result


def write_report(r):
    meta = json.loads((config.CORPUS_DIR / "metadata.json").read_text(encoding="utf-8"))
    m, ci = r["metrics"], r["ci95"]
    target_met = "met" if m["mae"] <= 10 else "not met"
    lines = [
        "# D4.1 Final validation report",
        "",
        f"One-shot evaluation of model `{r['model_version']}` ({r['model_name']}) on the {r['n']} locked test dossiers "
        f"({r['n_orgs']} organisations never seen in training).",
        "",
    ]
    if meta["is_proxy"]:
        lines += ["> Run on the proxy corpus. The protocol is final; the numbers must be re-run on the 30 real UGE dossiers.", ""]
    lines += [
        "| Indicator | Value | 95% CI |",
        "|---|---|---|",
        f"| MAE (target ≤ 10, {target_met}) | {m['mae']:.2f} | {ci['mae'][0]:.2f} to {ci['mae'][1]:.2f} |",
        f"| RMSE | {m['rmse']:.2f} | {ci['rmse'][0]:.2f} to {ci['rmse'][1]:.2f} |",
        f"| Median absolute error | {m['median_ae']:.2f} | {ci['median_ae'][0]:.2f} to {ci['median_ae'][1]:.2f} |",
        f"| Within 10 points | {m['within_10']:.0%} | {ci['within_10'][0]:.0%} to {ci['within_10'][1]:.0%} |",
        f"| Interval coverage (target {config.INTERVAL_COVERAGE:.0%}) | {r['interval_coverage']:.0%} | |",
        f"| Top-5 blocker overlap with reference findings | {r['top5_overlap']:.0%} | |",
        f"| Agreement on the {config.LABEL_THRESHOLD:.0f}/100 threshold | {r['threshold_agreement']:.0%} | |",
        "",
        "## Drift sensitivity",
        "",
        f"MAE with an archived snapshot: {r['mae_with_snapshot']:.2f} ({r['n_with_snapshot']} dossiers); "
        f"without snapshot (site crawled today): {r['mae_without_snapshot']:.2f} ({r['n'] - r['n_with_snapshot']} dossiers).",
        "",
        "## Second review round",
        "",
        f"The tool flags {r['flagged_for_rework']:.0%} of the dossiers as below {config.LABEL_THRESHOLD:.0f}/100 "
        f"(true share: {r['truly_below_threshold']:.0%}). These are the dossiers a team would rework before filing; "
        "the real effect on review rounds can only be measured with UGE after deployment.",
        "",
    ]
    (config.DOCS_DIR / "validation_report.md").write_text("\n".join(lines), encoding="utf-8")
