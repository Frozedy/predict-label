import re
import time
from pathlib import Path

from predictlabel import config

AXE_JS = (Path(__file__).parent / "vendor" / "axe.min.js").read_text(encoding="utf-8")
AXE_OPTIONS = {
    "runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]},
    "resultTypes": ["violations"],
}
BOT_MARKERS = ["just a moment", "captcha", "access denied", "attention required"]

TAB_STEP_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  if (!window.__plIds) { window.__plIds = new WeakMap(); window.__plNext = 0; }
  if (!window.__plIds.has(el)) window.__plIds.set(el, window.__plNext++);
  const s = getComputedStyle(el);
  const outline = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
  const visible = outline || s.outlineStyle === 'auto' || s.boxShadow !== 'none';
  return {id: window.__plIds.get(el), visible};
}"""

FOCUSABLE_JS = """() => document.querySelectorAll(
  'a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select, textarea, [tabindex]:not([tabindex="-1"])'
).length"""

TEXT_NODES_JS = """() => {
  let n = 0;
  for (const el of document.body.querySelectorAll('*')) {
    if ([...el.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) n++;
  }
  return n;
}"""

WEIGHT_JS = """() => {
  const entries = performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'));
  return entries.reduce((sum, e) => sum + (e.encodedBodySize || 0), 0);
}"""


class SiteError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _sc_from_tag(tag):
    m = re.fullmatch(r"wcag(\d)(\d)(\d+)", tag)
    return f"{m[1]}.{m[2]}.{m[3]}" if m else None


def run_axe(page):
    page.evaluate(AXE_JS)
    result = page.evaluate("opts => axe.run(document, opts)", AXE_OPTIONS)
    impacts = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0}
    by_criterion = {}
    contrast_nodes = 0
    for v in result["violations"]:
        n = len(v["nodes"])
        impacts[v.get("impact") or "minor"] += n
        if v["id"] == "color-contrast":
            contrast_nodes += n
        for sc in filter(None, map(_sc_from_tag, v["tags"])):
            key = f"{v.get('impact') or 'minor'}|{sc}"
            by_criterion[key] = by_criterion.get(key, 0) + n
    return impacts, by_criterion, contrast_nodes


def keyboard_walk(page):
    page.evaluate("() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); }")
    seen, visible, stuck, trap = set(), 0, 0, False
    last = None
    for _ in range(config.MAX_TAB_STEPS):
        page.keyboard.press("Tab")
        state = page.evaluate(TAB_STEP_JS)
        if state is None:
            if seen:
                break
            continue
        if state["id"] == last:
            stuck += 1
            if stuck >= 2:
                trap = True
                break
        else:
            stuck = 0
        if state["id"] not in seen:
            seen.add(state["id"])
            visible += state["visible"]
        last = state["id"]
    focusable = page.evaluate(FOCUSABLE_JS)
    reachable_target = min(focusable, config.MAX_TAB_STEPS)
    return {
        "focus_visible_ratio": visible / len(seen) if seen else 0.0,
        "tab_coverage": min(len(seen) / reachable_target, 1.0) if reachable_target else 1.0,
        "keyboard_trap": float(trap),
    }


def reflow_overflow(page):
    original = page.viewport_size
    page.set_viewport_size({"width": 320, "height": 800})
    overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2")
    page.set_viewport_size(original)
    return float(overflow)


def analyse_page(page, url):
    start = time.perf_counter()
    response = page.goto(url, wait_until="load", timeout=config.PAGE_TIMEOUT_MS)
    load_ms = (time.perf_counter() - start) * 1000

    status = response.status if response else 0
    if status in (401, 407):
        raise SiteError("login_required", f"The page requires authentication (HTTP {status}).")
    if status in (403, 429, 503):
        raise SiteError("blocked", f"The site refused automated access (HTTP {status}).")
    if status >= 400:
        raise SiteError("http_error", f"The page returned HTTP {status}.")

    title = (page.title() or "").lower()
    if any(m in title for m in BOT_MARKERS):
        raise SiteError("blocked", "The site shows a bot-protection page.")

    impacts, by_criterion, contrast_nodes = run_axe(page)
    text_nodes = page.evaluate(TEXT_NODES_JS)
    dynamic = {
        "load_time_ms": load_ms,
        "page_weight_kb": page.evaluate(WEIGHT_JS) / 1024,
        "axe_critical": impacts["critical"],
        "axe_serious": impacts["serious"],
        "axe_moderate": impacts["moderate"],
        "axe_minor": impacts["minor"],
        "contrast_fail_ratio": min(contrast_nodes / text_nodes, 1.0) if text_nodes else 0.0,
        **keyboard_walk(page),
        "reflow_overflow": reflow_overflow(page),
    }
    links = page.eval_on_selector_all("a[href]", "els => els.map(a => a.href)")
    has_password = page.locator("input[type=password]").count() > 0
    return {
        "html": page.content(),
        "dynamic": dynamic,
        "axe_by_criterion": by_criterion,
        "links": links,
        "login_form": has_password and len(links) < 5,
    }
