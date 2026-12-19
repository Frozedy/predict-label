from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl

from predictlabel import config
from predictlabel.serving.jobs import JobManager

STATIC_DIR = Path(__file__).parent / "static"
DISCLAIMER_HEADER = {"X-Disclaimer": config.DISCLAIMER["en"]}


class AnalysisRequest(BaseModel):
    url: HttpUrl
    service_type: Literal["info", "form", "transactional", "unknown"] = "unknown"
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
    prediction: Prediction | None = None
    pages: list[str] | None = None
    timings: dict[str, float] | None = None
    duration_s: float | None = None
    error: dict | None = None
    report_url: str | None = None
    disclaimer: str


def create_app(predictor=None, workers=2):
    app = FastAPI(
        title="Predict-Label API",
        version="0.1.0",
        description="Predicts the WCAG 2.1 conformity score of a website. " + config.DISCLAIMER["en"],
    )
    if predictor is None:
        from predictlabel.serving.predictor import Predictor
        predictor = Predictor()
    jobs = JobManager(predictor, workers)
    app.state.jobs = jobs

    def view(job):
        result = job.get("result") or {}
        lang_disclaimer = result.get("disclaimer", config.DISCLAIMER["fr"])
        return JobStatus(
            **{k: job[k] for k in ("job_id", "url", "status", "stage", "submitted_at")},
            prediction=result.get("prediction"),
            pages=result.get("pages"),
            timings=result.get("timings"),
            duration_s=result.get("duration_s"),
            error=job.get("error"),
            report_url=f"/analyses/{job['job_id']}/report.pdf" if job["status"] == "done" else None,
            disclaimer=lang_disclaimer,
        )

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health():
        return {"status": "ok", "model_version": predictor.version, "disclaimer": config.DISCLAIMER["en"]}

    @app.post("/analyses", status_code=202, response_model=JobStatus)
    def submit(request: AnalysisRequest):
        job_id = jobs.submit(str(request.url), request.service_type, request.lang)
        return view(jobs.get(job_id))

    @app.get("/analyses/{job_id}", response_model=JobStatus)
    def status(job_id: str):
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, detail={"message": "Unknown job", "disclaimer": config.DISCLAIMER["en"]})
        return view(job)

    @app.get("/analyses/{job_id}/report.pdf")
    def report(job_id: str):
        job = jobs.get(job_id)
        if not job or job["status"] != "done":
            raise HTTPException(404, detail={"message": "Report not available", "disclaimer": config.DISCLAIMER["en"]})
        return FileResponse(job["pdf"], media_type="application/pdf", filename=f"predict-label-{job_id}.pdf",
                            headers=DISCLAIMER_HEADER)

    return app
