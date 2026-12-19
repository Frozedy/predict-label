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
            "out_of_range": [], "model_version": "stub", "model_name": "stub",
        }

    def score_only(self, raw_features, service_type="unknown"):
        # simple monotone stand-in: fewer missing alts -> higher score
        return 42.0 + 20 * (1 - raw_features["img_alt_missing_ratio"])


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from predictlabel.serving.history import History
    history = History(tmp_path_factory.mktemp("hist") / "history.sqlite")
    with TestClient(create_app(StubPredictor(), history=history)) as c:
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


def test_web_pages_are_served(client):
    page = client.get("/")
    assert page.status_code == 200 and 'lang="fr"' in page.text and "<app-root>" in page.text
    # deep links of the Angular app fall back to index.html
    deep = client.get("/analyse/abc123")
    assert deep.status_code == 200 and "<app-root>" in deep.text
    classic = client.get("/classic")
    assert classic.status_code == 200 and 'for="url"' in classic.text
    assert client.get("/static/app.js").status_code == 200


def test_result_has_plan_checklist_advice_and_history(client, site_url):
    first = wait(client, client.post("/analyses", json={"url": f"{site_url}/bad.html"}).json()["job_id"])
    assert first["status"] == "done"
    assert first["checklist"]["counts"]["fail"] > 0
    assert first["advice"]["1.1.1"]["available"]
    plan = first["action_plan"]
    assert plan["steps"] and plan["steps"][0]["id"] == "alt"
    sim = client.post(f"/analyses/{first['job_id']}/simulate", json={"fixes": ["alt"]}).json()
    assert sim["score"] > sim["base_score"] - 1e-6 and sim["gain"] > 0
    assert client.post(f"/analyses/{first['job_id']}/simulate", json={"fixes": ["nope"]}).status_code == 422

    second = wait(client, client.post("/analyses", json={"url": f"{site_url}/bad.html"}).json()["job_id"])
    assert second["previous"]["job_id"] in (first["job_id"], second["job_id"]) or second["previous"]
    sites = client.get("/history/sites").json()
    assert any(s["analyses"] >= 2 for s in sites)


def test_advisor_endpoints(client):
    status = client.get("/advisor/status").json()
    assert status["chunks"] >= 20 and status["suggestions"]
    r = client.post("/advisor/ask", json={"question": "Comment corriger le contraste du texte ?"}).json()
    assert r["sources"][0]["criteria"] == ["1.4.3"]
    assert r["answer"]
    assert client.get("/advisor/criteria/2.4.7").json()["fix"]


def test_benchmark_endpoints(client, site_url):
    assert len(client.get("/benchmarks/presets").json()) >= 10
    b = client.post("/benchmarks", json={"name": "t", "urls": [f"{site_url}/good.html", f"{site_url}/bad.html"]}).json()
    end = time.time() + 120
    while not b["finished"] and time.time() < end:
        time.sleep(1)
        b = client.get(f"/benchmarks/{b['id']}").json()
    assert b["finished"] and len(b["ranking"]) == 2


def test_private_addresses_can_be_blocked(client, monkeypatch):
    monkeypatch.setattr(config, "BLOCK_PRIVATE_URLS", True)
    r = client.post("/analyses", json={"url": "http://127.0.0.1:8000/admin"})
    assert r.status_code == 422
    r = client.post("/benchmarks", json={"urls": ["http://192.168.1.1/"]})
    assert r.status_code == 422
