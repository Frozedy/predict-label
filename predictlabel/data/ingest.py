"""Ingestion pipeline (A1, D1.1): manifest of dossiers -> features -> train / locked test CSVs.

The same extract_site() function is used here and by the API, so training and serving
always see identical features.

Manifest columns (CSV):
    url            required  address of the site (or a path relative to base_url)
    score          required  conformity score given by the commission (0-100)
    org_id         required  pseudonymised organisation, used for grouped splits
    dossier_id     optional  generated when missing
    dossier_date   optional
    service_type   optional  info | form | transactional | unknown
    snapshot_available optional  1 if url points to an archived snapshot of the site at labelling time
    split          optional  train | locked_test; when missing, whole organisations are locked (~30 dossiers)
    true_blockers  optional  ';'-separated reference blocking criteria (commission findings)
"""
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd

from predictlabel import config
from predictlabel.extractors.dynamic import SiteError
from predictlabel.features.extract import extract_site, open_browser
from predictlabel.features.schema import FEATURES, NUMERIC_FEATURES

DOSSIER_COLUMNS = ["dossier_id", "org_id", "dossier_date", "service_type", "snapshot_available",
                   "split", "true_blockers", "url", config.TARGET_COLUMN]
LOCKED_TARGET = 30


def file_hash(path):
    """Short SHA-256 of a file, recorded in the model bundle and the reports."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve_directory(directory):
    """Serve a folder over HTTP on a free local port. Returns (server, base_url)."""
    handler = partial(_QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _extract_batch(rows, on_row=None):
    """Extract the features of a list of dossiers with one browser (one browser per thread)."""
    out = []
    with open_browser() as browser:
        for row in rows:
            record = dict(row)
            try:
                site = extract_site(row["url"], browser)
                record.update(site["features"])
                record["axe_by_criterion"] = json.dumps(site["axe_by_criterion"], sort_keys=True)
                record["pages"] = ";".join(site["pages"])
                record["extraction_error"] = ""
            except SiteError as e:
                record["extraction_error"] = e.code
            except Exception as e:  # keep the batch alive, report the dossier as failed
                record["extraction_error"] = f"internal:{type(e).__name__}"
            out.append(record)
            if on_row:
                on_row(record)
    return out


def _assign_locked(df, n_locked=LOCKED_TARGET, seed=config.SEED):
    """Lock whole organisations until about n_locked dossiers are set aside."""
    rng = np.random.default_rng(seed)
    orgs = df["org_id"].unique().tolist()
    rng.shuffle(orgs)
    sizes = df.groupby("org_id").size()
    locked, total = set(), 0
    for org in orgs:
        if total >= n_locked or len(locked) >= len(orgs) - 2:
            break
        locked.add(org)
        total += sizes[org]
    return np.where(df["org_id"].isin(locked), "locked_test", "train")


def _normalise_manifest(df, base_url):
    df = df.copy()
    missing = {"url", "org_id", config.TARGET_COLUMN} - set(df.columns)
    if missing:
        raise ValueError(f"Manifest is missing required columns: {', '.join(sorted(missing))}")
    if base_url:
        df["url"] = [u if str(u).startswith("http") else f"{base_url.rstrip('/')}/{str(u).lstrip('/')}" for u in df["url"]]
    if "dossier_id" not in df:
        df["dossier_id"] = [f"D{i:04d}" for i in range(1, len(df) + 1)]
    defaults = {"dossier_date": "", "service_type": "unknown", "snapshot_available": 0, "true_blockers": ""}
    for col, value in defaults.items():
        if col not in df:
            df[col] = value
    df["true_blockers"] = df["true_blockers"].fillna("")
    df["service_type"] = df["service_type"].fillna("unknown")
    if "split" not in df or df["split"].isna().any():
        df["split"] = _assign_locked(df)
    return df


def ingest(manifest, base_url=None, workers=4, source="proxy", log=print):
    manifest = Path(manifest)
    df = _normalise_manifest(pd.read_csv(manifest), base_url)
    rows = df.to_dict("records")
    log(f"Extracting features for {len(rows)} dossiers with {workers} browser(s)...")

    done = {"n": 0}
    lock = threading.Lock()

    def progress(_):
        with lock:
            done["n"] += 1
            if done["n"] % 20 == 0 or done["n"] == len(rows):
                log(f"  {done['n']}/{len(rows)} dossiers")

    workers = max(1, min(workers, len(rows)))
    batches = [rows[i::workers] for i in range(workers)]
    with ThreadPoolExecutor(workers) as pool:
        results = [r for batch in pool.map(lambda b: _extract_batch(b, progress), batches) for r in batch]

    out = pd.DataFrame(results)
    failed = out[out["extraction_error"] != ""]
    if len(failed):
        log(f"  {len(failed)} dossier(s) could not be extracted: {failed['extraction_error'].value_counts().to_dict()}")
    ok = out[out["extraction_error"] == ""].drop(columns=["extraction_error"])
    ok = ok.sort_values("dossier_id").reset_index(drop=True)

    columns = [c for c in DOSSIER_COLUMNS if c in ok] + NUMERIC_FEATURES + ["framework", "axe_by_criterion", "pages"]
    ok = ok[columns]
    config.CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    config.LOCKED_DIR.mkdir(parents=True, exist_ok=True)
    train_path = config.CORPUS_DIR / "train.csv"
    locked_path = config.LOCKED_DIR / "locked_test.csv"
    ok[ok["split"] == "train"].to_csv(train_path, index=False)
    ok[ok["split"] == "locked_test"].to_csv(locked_path, index=False)

    meta = {
        "source": source,
        "is_proxy": source == "proxy",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest": manifest.name,
        "dossiers_in_manifest": len(rows),
        "dossiers_extracted": len(ok),
        "dossiers_failed": len(failed),
        "train_rows": int((ok["split"] == "train").sum()),
        "locked_test_rows": int((ok["split"] == "locked_test").sum()),
        "organisations": int(ok["org_id"].nunique()),
        "train_sha256": file_hash(train_path),
        "locked_sha256": file_hash(locked_path),
        "target": {
            "column": config.TARGET_COLUMN, "min": config.TARGET_MIN, "max": config.TARGET_MAX,
            "definition": "proxy: simulated conformity rate over WCAG 2.1 A/AA criteria"
            if source == "proxy" else "conformity score validated by the national labelling commission",
        },
        "features": FEATURES,
    }
    (config.CORPUS_DIR / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
