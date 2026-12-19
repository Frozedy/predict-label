from concurrent.futures import ThreadPoolExecutor

import pytest

from predictlabel.data.ingest import _extract_batch
from predictlabel.extractors.dynamic import SiteError
from predictlabel.features.extract import extract_site
from predictlabel.features.schema import NUMERIC_FEATURES

TIMING_FEATURES = {"load_time_ms", "page_weight_kb"}


def test_good_page_dynamic_features(site_url, browser):
    f = extract_site(f"{site_url}/good.html", browser)["features"]
    assert set(NUMERIC_FEATURES) <= set(f)
    assert f["axe_critical"] == 0 and f["axe_serious"] == 0
    assert f["contrast_fail_ratio"] == 0
    assert f["focus_visible_ratio"] == 1
    assert f["keyboard_trap"] == 0
    assert f["reflow_overflow"] == 0


def test_bad_page_dynamic_features(site_url, browser):
    site = extract_site(f"{site_url}/bad.html", browser)
    f = site["features"]
    assert f["axe_critical"] > 0
    assert f["contrast_fail_ratio"] > 0.5
    assert f["focus_visible_ratio"] == 0
    assert f["reflow_overflow"] == 1
    assert any(k.endswith("|1.1.1") for k in site["axe_by_criterion"])


def test_keyboard_trap_is_detected(site_url, browser):
    assert extract_site(f"{site_url}/trap.html", browser)["features"]["keyboard_trap"] == 1


def test_login_page_is_rejected(site_url, browser):
    with pytest.raises(SiteError) as e:
        extract_site(f"{site_url}/login.html", browser)
    assert e.value.code == "login_required"


def test_unreachable_site(browser):
    with pytest.raises(SiteError) as e:
        extract_site("http://127.0.0.1:9/nothing.html", browser)
    assert e.value.code == "unreachable"


def test_training_and_serving_see_the_same_features(site_url, browser):
    url = f"{site_url}/bad.html"
    served = extract_site(url, browser)["features"]
    # ingestion runs its own browser, which Playwright only allows on another thread
    with ThreadPoolExecutor(1) as pool:
        ingested = pool.submit(_extract_batch, [{"dossier_id": "X", "url": url}]).result()[0]
    for name in NUMERIC_FEATURES:
        if name not in TIMING_FEATURES:
            assert ingested[name] == served[name], name
