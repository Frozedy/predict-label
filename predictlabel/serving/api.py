import csv
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl

from predictlabel import config
from predictlabel.serving.jobs import JobManager

STATIC_DIR = Path(__file__).parent / "static"
PRESETS_FILE = Path(__file__).resolve().parent.parent / "data" / "sites_tn.csv"
DISCLAIMER_HEADER = {"X-Disclaimer": config.DISCLAIMER["en"]}
ServiceType = Literal["info", "form", "transactional", "unknown"]


class AnalysisRequest(BaseModel):
    url: HttpUrl
    service_type: ServiceType = "unknown"
    lang: Literal["fr", "en"] = "fr"


class Blocker(BaseModel):
    criterion: str
    name: str
    impact_points: float


class Prediction(BaseModel):
    score: float = Field(description="Predicted conformity score")
    interval: list[float] = Field(description="Prediction interval [low, high]")
    interval_coverage: float
    top_blockers: list[Blocker]
    out_of_range: list[str] = Field(default=[], description="Measurements outside the range seen in training")
    model_version: str
    model_name: str


class JobStatus(BaseModel):
    job_id: str
    url: str
    status: Literal["queued", "running", "done", "failed"]
    stage: str
    submitted_at: str
    service_type: str | None = None
    prediction: Prediction | None = None
    pages: list[str] | None = None
    timings: dict[str, float] | None = None
    duration_s: float | None = None
    features: dict | None = None
    checklist: dict | None = None
    action_plan: dict | None = None
    advice: dict | None = None
    previous: dict | None = None
    regression: bool | None = None
    error: dict | None = None
    report_url: str | None = None
    disclaimer: str


class SimulationRequest(BaseModel):
    fixes: list[str] = []


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    job_id: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    job_id: str | None = None
    history: list[ChatMessage] = Field(default=[], max_length=20)


class BenchmarkRequest(BaseModel):
    name: str = Field(default="Comparatif", max_length=120)
    urls: list[HttpUrl] = Field(min_length=1, max_length=30)
    service_type: ServiceType = "unknown"


def is_private_target(url):
    """True when the URL's host resolves to a loopback, private, link-local or reserved address."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    host = urlparse(url).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False  # unresolvable: the analysis will fail with "unreachable"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return True
    return False


def check_target(url):
    if config.BLOCK_PRIVATE_URLS and is_private_target(url):
        raise HTTPException(422, detail={"message": "Internal or private addresses cannot be analysed.",
                                         "disclaimer": config.DISCLAIMER["en"]})


def load_presets():
    if not PRESETS_FILE.exists():
        return []
    with open(PRESETS_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def create_app(predictor=None, workers=2, history=None):
    app = FastAPI(
        title="Predict-Label API",
        version="0.2.0",
        description="Predicts the WCAG 2.1 conformity score of a website. " + config.DISCLAIMER["en"],
    )
    if predictor is None:
        from predictlabel.serving.predictor import Predictor
        predictor = Predictor()
    if history is None:
        from predictlabel.serving.history import History
        history = History()
    jobs = JobManager(predictor, workers, history)
    app.state.jobs = jobs
    benchmarks, bench_lock = {}, threading.Lock()

    def view(job):
        result = job.get("result") or {}
        return JobStatus(
            **{k: job[k] for k in ("job_id", "url", "status", "stage", "submitted_at")},
            **{k: result.get(k) for k in ("service_type", "prediction", "pages", "timings", "duration_s", "features",
                                          "checklist", "action_plan", "advice", "previous", "regression")},
            error=job.get("error"),
            report_url=f"/analyses/{job['job_id']}/report.pdf" if job["status"] == "done" else None,
            disclaimer=result.get("disclaimer", config.DISCLAIMER["fr"]),
        )

    def not_found(message):
        raise HTTPException(404, detail={"message": message, "disclaimer": config.DISCLAIMER["en"]})

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/health")
    def health():
        from predictlabel.advisor import llm
        return {"status": "ok", "model_version": predictor.version, "advisor_backend": llm.active_backend(),
                "disclaimer": config.DISCLAIMER["en"]}

    @app.get("/model")
    def model_info():
        info = {"version": predictor.version, "disclaimer": config.DISCLAIMER["fr"], "threshold": config.LABEL_THRESHOLD}
        bundle = getattr(predictor, "bundle", {})
        info.update({k: bundle.get(k) for k in ("model_name", "interval_halfwidth", "interval_coverage", "trained_at")})
        for name, key in (("training_summary.json", "training"), ("final_evaluation.json", "validation")):
            path = config.MODELS_DIR / name
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                if key == "training":
                    data = {k: data[k] for k in ("selected", "n_train", "n_orgs", "results", "criteria_importance", "feature_importance") if k in data}
                info[key] = data
        meta = config.CORPUS_DIR / "metadata.json"
        if meta.exists():
            m = json.loads(meta.read_text(encoding="utf-8"))
            info["corpus"] = {k: m.get(k) for k in ("source", "is_proxy", "created_at", "train_rows", "locked_test_rows", "organisations")}
        return info

    @app.post("/analyses", status_code=202, response_model=JobStatus)
    def submit(request: AnalysisRequest):
        check_target(str(request.url))
        job_id = jobs.submit(str(request.url), request.service_type, request.lang)
        return view(jobs.get(job_id))

    @app.get("/analyses/{job_id}", response_model=JobStatus)
    def status(job_id: str):
        job = jobs.get(job_id)
        if not job:
            not_found("Unknown job")
        return view(job)

    @app.get("/analyses/{job_id}/report.pdf")
    def report(job_id: str):
        job = jobs.get(job_id)
        if not job or job["status"] != "done" or not job.get("pdf") or not Path(job["pdf"]).exists():
            not_found("Report not available")
        return FileResponse(job["pdf"], media_type="application/pdf", filename=f"predict-label-{job_id}.pdf",
                            headers=DISCLAIMER_HEADER)

    @app.post("/analyses/{job_id}/simulate")
    def simulate(job_id: str, request: SimulationRequest):
        """What-if: predicted score if the given fixes were applied (see GET /fixes)."""
        from predictlabel.serving import planner
        job = jobs.get(job_id)
        if not job or job["status"] != "done":
            not_found("Analysis not available")
        r = job["result"]
        unknown = [f for f in request.fixes if f not in planner.FIX_BY_ID]
        if unknown:
            raise HTTPException(422, detail={"message": f"Unknown fixes: {unknown}"})
        score = planner.simulate(predictor, r["features"], r.get("axe_by_criterion", {}), r["service_type"], request.fixes)
        base = r["prediction"]["score"]
        half = (r["prediction"]["interval"][1] - r["prediction"]["interval"][0]) / 2
        return {"fixes": request.fixes, "base_score": base, "score": round(score, 1),
                "gain": round(score - predictor.score_only(r["features"], r["service_type"]), 1),
                "interval": [round(max(score - half, 0), 1), round(min(score + half, 100), 1)],
                "disclaimer": config.DISCLAIMER["fr"]}

    @app.get("/fixes")
    def fixes():
        from predictlabel.serving import planner
        return [{k: v for k, v in f.items() if k != "apply"} | {"effort": planner.EFFORT_LABEL[f["effort"]]} for f in planner.FIXES]

    # --- advisor (RAG) -------------------------------------------------------------------
    @app.get("/advisor/status")
    def advisor_status():
        from predictlabel.advisor import advisor
        return advisor.status()

    @app.post("/advisor/ask")
    def advisor_ask(q: Question):
        from predictlabel.advisor import advisor
        analysis = None
        if q.job_id:
            job = jobs.get(q.job_id)
            analysis = job.get("result") if job else None
        return advisor.answer(q.question, analysis)

    @app.post("/advisor/chat")
    def advisor_chat(req: ChatRequest):
        """Streamed answer (one JSON object per line): meta (sources, model), tokens, done."""
        from fastapi.responses import StreamingResponse
        from predictlabel.advisor import advisor
        analysis = None
        if req.job_id:
            job = jobs.get(req.job_id)
            analysis = job.get("result") if job else None
        events = advisor.chat_stream(req.question, [m.model_dump() for m in req.history], analysis)
        lines = (json.dumps(e, ensure_ascii=False) + "\n" for e in events)
        return StreamingResponse(lines, media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})

    @app.get("/guide/criteria")
    def guide_criteria():
        from predictlabel.advisor import advisor
        return advisor.criteria_guide()

    @app.get("/advisor/criteria/{criterion}")
    def advisor_criterion(criterion: str):
        from predictlabel.advisor import advisor
        return advisor.criterion_advice(criterion)

    # --- history (CU3) -------------------------------------------------------------------
    @app.get("/history")
    def history_list(host: str | None = None, limit: int = 100):
        return history.list(host, min(limit, 500))

    @app.get("/history/sites")
    def history_sites():
        return history.sites()

    # --- benchmarks (CU2) ----------------------------------------------------------------
    @app.get("/benchmarks/presets")
    def presets():
        return load_presets()

    @app.post("/benchmarks", status_code=202)
    def create_benchmark(request: BenchmarkRequest):
        for u in request.urls:
            check_target(str(u))
        bench_id = uuid.uuid4().hex[:10]
        items = [{"url": str(u), "job_id": jobs.submit(str(u), request.service_type, "fr")} for u in request.urls]
        with bench_lock:
            benchmarks[bench_id] = {"id": bench_id, "name": request.name, "items": items,
                                    "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        return get_benchmark(bench_id)

    @app.get("/benchmarks/{bench_id}")
    def get_benchmark(bench_id: str):
        with bench_lock:
            bench = benchmarks.get(bench_id)
        if not bench:
            not_found("Unknown benchmark")
        rows = []
        for item in bench["items"]:
            job = jobs.get(item["job_id"]) or {"status": "failed", "stage": "failed"}
            r = job.get("result") or {}
            p = r.get("prediction") or {}
            rows.append({"url": item["url"], "job_id": item["job_id"], "status": job["status"], "stage": job.get("stage"),
                         "score": p.get("score"), "interval": p.get("interval"),
                         "top_blockers": p.get("top_blockers"), "error": job.get("error"),
                         "checklist": (r.get("checklist") or {}).get("counts")})
        done = [r for r in rows if r["score"] is not None]
        ranked = sorted(done, key=lambda r: -r["score"])
        crit = {}
        for r in done:
            for b in r["top_blockers"] or []:
                crit[b["criterion"]] = crit.get(b["criterion"], 0) + 1
        return {**{k: bench[k] for k in ("id", "name", "created_at")}, "items": rows,
                "finished": all(r["status"] in ("done", "failed") for r in rows),
                "ranking": [r["url"] for r in ranked],
                "average_score": round(sum(r["score"] for r in done) / len(done), 1) if done else None,
                "common_blockers": sorted(crit.items(), key=lambda kv: -kv[1])[:8],
                "disclaimer": config.DISCLAIMER["fr"]}

    # --- web interface -------------------------------------------------------------------
    @app.get("/classic", include_in_schema=False)
    def classic():
        return FileResponse(STATIC_DIR / "index.html")

    web = config.WEB_DIR

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        """Angular build (single-page app): real files are served, every other path gets index.html."""
        if not (web / "index.html").exists():
            return FileResponse(STATIC_DIR / "index.html")
        target = (web / path).resolve()
        if path and target.is_file() and web.resolve() in target.parents:
            return FileResponse(target)
        if path.startswith(("analyses/", "advisor/", "benchmarks/", "history/", "guide/")):
            not_found("Not found")
        return FileResponse(web / "index.html")

    return app
