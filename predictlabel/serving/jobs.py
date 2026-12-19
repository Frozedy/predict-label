"""Analysis pipeline and an in-process job queue.

A thread pool is enough for a prototype with a handful of users. If the API ever
needs several machines, run_analysis() can be handed to RQ/Celery as is.
"""
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from predictlabel import config
from predictlabel.extractors.dynamic import SiteError
from predictlabel.features.extract import extract_site, open_browser
from predictlabel.reports.render import render_pdf
from predictlabel.serving import planner


def enrich(result, predictor, history=None):
    """Add the eligibility checklist, the action plan, per-blocker advice and the regression check."""
    from predictlabel.advisor.advisor import criterion_advice

    features, axe = result["features"], result.get("axe_by_criterion", {})
    result["checklist"] = planner.checklist(features)
    if hasattr(predictor, "score_only"):
        try:
            result["action_plan"] = planner.action_plan(predictor, features, axe, result["service_type"])
        except Exception as e:  # the plan is a bonus: never fail the analysis because of it
            result["action_plan"] = {"error": str(e)}
    result["advice"] = {b["criterion"]: criterion_advice(b["criterion"]) for b in result["prediction"]["top_blockers"]}
    previous = history.previous(result["url"]) if history else None
    if previous:
        delta = round(result["prediction"]["score"] - previous["score"], 1)
        result["previous"] = {**previous, "delta": delta}
        result["regression"] = delta <= -config.REGRESSION_DELTA
    else:
        result["previous"], result["regression"] = None, False
    return result


def run_analysis(url, predictor, service_type="unknown", lang="fr", pdf_path=None, on_progress=None, history=None):
    notify = on_progress or (lambda stage: None)
    start = time.perf_counter()
    with open_browser() as browser:
        site = extract_site(url, browser, notify)
        notify("predicting")
        t = time.perf_counter()
        prediction = predictor.predict(site["features"], site["axe_by_criterion"], service_type)
        timings = {**site["timings"], "prediction_s": round(time.perf_counter() - t, 2)}
        result = {
            "url": url,
            "service_type": service_type,
            "prediction": prediction,
            "pages": site["pages"],
            "features": site["features"],
            "axe_by_criterion": site["axe_by_criterion"],
            "timings": timings,
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "disclaimer": config.DISCLAIMER[lang] if lang in config.DISCLAIMER else config.DISCLAIMER["fr"],
            "lang": lang,
        }
        t = time.perf_counter()
        enrich(result, predictor, history)
        timings["advice_s"] = round(time.perf_counter() - t, 2)
        if pdf_path:
            notify("reporting")
            t = time.perf_counter()
            result["duration_s"] = round(time.perf_counter() - start, 1)
            render_pdf(result, pdf_path, browser, lang)
            timings["report_s"] = round(time.perf_counter() - t, 2)
    result["duration_s"] = round(time.perf_counter() - start, 1)
    return result


class JobManager:
    def __init__(self, predictor, workers=2, history=None):
        self.predictor = predictor
        self.history = history
        self.pool = ThreadPoolExecutor(workers)
        self.jobs = {}
        self.lock = threading.Lock()
        config.JOBS_DIR.mkdir(parents=True, exist_ok=True)

    def _update(self, job_id, **fields):
        with self.lock:
            self.jobs[job_id].update(fields)

    def submit(self, url, service_type="unknown", lang="fr"):
        job_id = uuid.uuid4().hex[:12]
        with self.lock:
            self.jobs[job_id] = {"job_id": job_id, "url": url, "status": "queued", "stage": "queued",
                                 "submitted_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.pool.submit(self._run, job_id, url, service_type, lang)
        return job_id

    def _run(self, job_id, url, service_type, lang):
        self._update(job_id, status="running")
        pdf_path = config.JOBS_DIR / f"{job_id}.pdf"
        try:
            result = run_analysis(url, self.predictor, service_type, lang, pdf_path,
                                  on_progress=lambda stage: self._update(job_id, stage=stage), history=self.history)
        except SiteError as e:
            self._update(job_id, status="failed", stage="failed", error={"code": e.code, "message": str(e)})
            return
        except Exception as e:
            self._update(job_id, status="failed", stage="failed", error={"code": "internal_error", "message": str(e)})
            return
        (config.JOBS_DIR / f"{job_id}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        if self.history:
            self.history.add(job_id, result, pdf_path)
        self._update(job_id, status="done", stage="done", result=result, pdf=str(pdf_path))

    def get(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if job:
                return dict(job)
        if self.history:  # finished in an earlier session of the server
            stored = self.history.get(job_id)
            if stored:
                r = stored["result"]
                return {"job_id": job_id, "url": r["url"], "status": "done", "stage": "done",
                        "submitted_at": r["finished_at"], "result": r, "pdf": stored["pdf"]}
        return None
