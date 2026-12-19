"""Single feature extraction entry point, shared by corpus ingestion and the API."""
import os
import time
from contextlib import contextmanager

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from predictlabel import config
from predictlabel.extractors.crawl import load_robots, pick_pages
from predictlabel.extractors.dynamic import SiteError, analyse_page
from predictlabel.extractors.static import extract_static
from predictlabel.features.schema import NUMERIC_FEATURES

MAX_AGGREGATED = {"keyboard_trap", "reflow_overflow"}


@contextmanager
def open_browser():
    # PL_CHROMIUM_ARGS: extra Chromium flags, e.g. "--host-resolver-rules=MAP *.demo.tn 127.0.0.1:8765"
    # to serve local demo sites under readable host names (tests and demonstrations only).
    extra = os.environ.get("PL_CHROMIUM_ARGS", "").split("||") if os.environ.get("PL_CHROMIUM_ARGS") else []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=extra)
        try:
            yield browser
        finally:
            browser.close()


def _aggregate(pages):
    raw = {}
    for name in NUMERIC_FEATURES:
        if name == "pages_sampled":
            continue
        values = [p[name] for p in pages]
        raw[name] = max(values) if name in MAX_AGGREGATED else sum(values) / len(values)
    raw["pages_sampled"] = len(pages)
    return raw


def extract_site(url, browser=None, on_progress=None):
    if browser is None:
        with open_browser() as b:
            return extract_site(url, b, on_progress)

    notify = on_progress or (lambda stage: None)
    timings = {}
    robots = load_robots(url)
    if not robots.can_fetch(config.USER_AGENT, url):
        raise SiteError("robots_disallowed", "robots.txt does not allow this page to be analysed.")

    context = browser.new_context(
        user_agent=config.USER_AGENT, bypass_csp=True, viewport={"width": 1280, "height": 800}
    )
    page = context.new_page()
    pages, axe_by_criterion = [], {}
    try:
        notify("crawling")
        t = time.perf_counter()
        try:
            entry = analyse_page(page, url)
        except PlaywrightError as e:
            raise SiteError("unreachable", f"Could not load the page: {e.message.splitlines()[0]}")
        if entry["login_form"]:
            raise SiteError("login_required", "The page looks like a login screen; authenticated areas are not supported.")
        framework = extract_static(entry["html"], url)["framework"]
        targets = pick_pages(url, entry["links"], robots)
        results = [(url, entry)]
        for target in targets[1:]:
            time.sleep(config.CRAWL_DELAY_S)
            try:
                results.append((target, analyse_page(page, target)))
            except (SiteError, PlaywrightError):
                continue
        timings["crawl_and_render_s"] = round(time.perf_counter() - t, 2)

        notify("extracting")
        t = time.perf_counter()
        for page_url, result in results:
            static = extract_static(result["html"], page_url)
            pages.append({**static, **result["dynamic"]})
            for key, n in result["axe_by_criterion"].items():
                axe_by_criterion[key] = axe_by_criterion.get(key, 0) + n
        timings["static_analysis_s"] = round(time.perf_counter() - t, 2)
    finally:
        context.close()

    raw = _aggregate(pages)
    raw["framework"] = framework
    return {
        "features": raw,
        "axe_by_criterion": axe_by_criterion,
        "pages": [u for u, _ in results],
        "timings": timings,
    }
