import time

import pytest
from fastapi.testclient import TestClient

from predictlabel import config
from predictlabel.serving.api import create_app


class StubPredictor:
    version = "stub"

    def predict(self, raw_features, axe_by_criterion, service_type="unknown"):
        return {
            "score": 42.0, "interval": [30.0, 54.0], "interval_coverage": 0.9,
            "top_blockers": [{"criterion": "1.1.1", "name": "Non-text Content", "impact_points": -5.0}],
            "model_version": "stub", "model_name": "stub",
        }


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(StubPredictor())) as c:
        yield c


def wait(client, job_id, timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        body = client.get(f"/analyses/{job_id}").json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.5)
    raise TimeoutError(job_id)


def test_full_job_returns_score_interval_blockers_and_pdf(client, site_url):
    r = client.post("/analyses", json={"url": f"{site_url}/bad.html", "lang": "en"})
    assert r.status_code == 202
    assert r.json()["disclaimer"]
    body = wait(client, r.json()["job_id"])
    assert body["status"] == "done"
    assert body["prediction"]["score"] == 42.0
    assert body["prediction"]["interval"] == [30.0, 54.0]
    assert body["prediction"]["top_blockers"][0]["criterion"] == "1.1.1"
    assert body["disclaimer"] == config.DISCLAIMER["en"]
    assert body["duration_s"] < 180

    pdf = client.get(body["report_url"])
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert b"/StructTreeRoot" in pdf.content  # tagged PDF
    assert "X-Disclaimer" in pdf.headers


def test_unreachable_site_fails_with_a_clear_code(client):
    r = client.post("/analyses", json={"url": "http://127.0.0.1:9/"})
    body = wait(client, r.json()["job_id"])
    assert body["status"] == "failed"
    assert body["error"]["code"] == "unreachable"
    assert body["disclaimer"]


def test_every_response_carries_the_disclaimer(client):
    assert client.get("/health").json()["disclaimer"]
    missing = client.get("/analyses/doesnotexist")
    assert missing.status_code == 404 and missing.json()["detail"]["disclaimer"]


def test_invalid_input_is_rejected(client):
    assert client.post("/analyses", json={"url": "not a url"}).status_code == 422
    assert client.post("/analyses", json={"url": "https://a.tn", "service_type": "x"}).status_code == 422


def test_web_page_is_served(client):
    page = client.get("/")
    assert page.status_code == 200 and 'lang="en"' in page.text and 'for="url"' in page.text
    assert client.get("/static/app.js").status_code == 200
