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


def run_analysis(url, predictor, service_type="unknown", lang="fr", pdf_path=None, on_progress=None):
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
            "timings": timings,
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "disclaimer": config.DISCLAIMER[lang] if lang in config.DISCLAIMER else config.DISCLAIMER["fr"],
        }
        if pdf_path:
            notify("reporting")
            t = time.perf_counter()
            result["duration_s"] = round(time.perf_counter() - start, 1)
            render_pdf(result, pdf_path, browser, lang)
            timings["report_s"] = round(time.perf_counter() - t, 2)
    result["duration_s"] = round(time.perf_counter() - start, 1)
    return result


class JobManager:
    def __init__(self, predictor, workers=2):
        self.predictor = predictor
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
                                  on_progress=lambda stage: self._update(job_id, stage=stage))
        except SiteError as e:
            self._update(job_id, status="failed", stage="failed", error={"code": e.code, "message": str(e)})
            return
        except Exception as e:
            self._update(job_id, status="failed", stage="failed", error={"code": "internal_error", "message": str(e)})
            return
        (config.JOBS_DIR / f"{job_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        self._update(job_id, status="done", stage="done", result=result, pdf=str(pdf_path))

    def get(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            return dict(job) if job else None
