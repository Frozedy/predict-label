"""Analysis history in SQLite: follow a site over time and flag regressions (CU3)."""
import json
import sqlite3
import threading
from urllib.parse import urlparse

from predictlabel import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    job_id TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    host TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    score REAL NOT NULL,
    low REAL, high REAL,
    model_version TEXT,
    blockers TEXT,
    pdf TEXT,
    result TEXT
);
CREATE INDEX IF NOT EXISTS idx_host ON analyses(host, finished_at);
"""


def host_of(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


class History:
    def __init__(self, path=None):
        self.path = path or config.HISTORY_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def previous(self, url):
        with self._conn() as c:
            row = c.execute("SELECT job_id, score, finished_at FROM analyses WHERE host = ? ORDER BY finished_at DESC LIMIT 1",
                            (host_of(url),)).fetchone()
        return dict(row) if row else None

    def add(self, job_id, result, pdf=None):
        p = result["prediction"]
        with self.lock, self._conn() as c:
            c.execute("INSERT OR REPLACE INTO analyses VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                job_id, result["url"], host_of(result["url"]), result["finished_at"], p["score"],
                p["interval"][0], p["interval"][1], p["model_version"], json.dumps(p["top_blockers"]),
                str(pdf) if pdf else None, json.dumps(result, ensure_ascii=False)))

    def get(self, job_id):
        with self._conn() as c:
            row = c.execute("SELECT * FROM analyses WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return {"job_id": row["job_id"], "result": json.loads(row["result"]), "pdf": row["pdf"]}

    def list(self, host=None, limit=100):
        q = "SELECT job_id, url, host, finished_at, score, low, high, model_version, blockers FROM analyses"
        args = ()
        if host:
            q += " WHERE host = ?"
            args = (host_of(host) if "://" in host else host.lower().removeprefix("www."),)
        q += " ORDER BY finished_at DESC LIMIT ?"
        with self._conn() as c:
            rows = c.execute(q, args + (limit,)).fetchall()
        return [{**dict(r), "blockers": json.loads(r["blockers"] or "[]")} for r in rows]

    def sites(self):
        """One line per site: last score, change since the previous analysis, number of analyses."""
        with self._conn() as c:
            rows = c.execute("SELECT host, url, score, finished_at, job_id FROM analyses ORDER BY host, finished_at").fetchall()
        sites = {}
        for r in rows:
            s = sites.setdefault(r["host"], {"host": r["host"], "analyses": 0, "scores": []})
            s["analyses"] += 1
            s["scores"].append({"score": r["score"], "finished_at": r["finished_at"], "job_id": r["job_id"]})
            s.update(url=r["url"], last_score=r["score"], last_at=r["finished_at"], last_job=r["job_id"])
        for s in sites.values():
            sc = s["scores"]
            s["delta"] = round(sc[-1]["score"] - sc[-2]["score"], 1) if len(sc) > 1 else None
            s["regression"] = s["delta"] is not None and s["delta"] <= -config.REGRESSION_DELTA
        return sorted(sites.values(), key=lambda s: s["last_at"], reverse=True)
