import math

import pytest

from predictlabel import config
from predictlabel.features.extract import extract_site
from predictlabel.reports.render import render_html

pytestmark = pytest.mark.skipif(not (config.MODELS_DIR / "model.joblib").exists(), reason="model not trained")


@pytest.fixture(scope="module")
def predictor():
    from predictlabel.serving.predictor import Predictor
    return Predictor()


def test_good_page_scores_higher_than_bad_page(predictor, site_url, browser):
    results = {}
    for name in ("good", "bad"):
        site = extract_site(f"{site_url}/{name}.html", browser)
        results[name] = predictor.predict(site["features"], site["axe_by_criterion"])
    assert results["good"]["score"] > results["bad"]["score"] + 30
    bad = results["bad"]
    assert bad["interval"][0] <= bad["score"] <= bad["interval"][1]
    assert 1 <= len(bad["top_blockers"]) <= 5
    assert all(b["impact_points"] < 0 for b in bad["top_blockers"])


def test_bundle_records_version_schema_and_data_hash(predictor):
    b = predictor.bundle
    assert b["version"] and b["train_sha256"] and b["features"]
    assert b["target"] == {"column": config.TARGET_COLUMN, "min": config.TARGET_MIN, "max": config.TARGET_MAX}


def test_report_html_is_localised(predictor):
    result = {
        "url": "https://example.tn", "finished_at": "2026-01-01", "pages": ["https://example.tn"], "duration_s": 3,
        "prediction": {"score": 60, "interval": [48, 72], "interval_coverage": 0.9, "top_blockers": [], "model_version": "v"},
    }
    fr, en = render_html(result, "fr"), render_html(result, "en")
    assert 'lang="fr"' in fr and "ne remplace pas" in fr
    assert 'lang="en"' in en and "Predicted score" in en


def test_out_of_range_sites_do_not_explode_the_score(predictor, site_url, browser):
    site = extract_site(f"{site_url}/good.html", browser)
    base = predictor.predict(site["features"], site["axe_by_criterion"])

    heavy = dict(site["features"], page_weight_kb=1e6, load_time_ms=1e5)
    assert predictor.predict(heavy, site["axe_by_criterion"])["score"] == base["score"]

    # ranges are stored in model space (log1p for counts), so convert back to a raw count
    at_max = dict(site["features"], landmarks=math.expm1(predictor.ranges["landmarks"][1]))
    far = dict(site["features"], landmarks=5000)
    result = predictor.predict(far, site["axe_by_criterion"])
    assert result["score"] == predictor.predict(at_max, site["axe_by_criterion"])["score"]
    assert "landmarks" in result["out_of_range"]
    assert 0 <= result["score"] <= 100
