import re
from collections import Counter

from bs4 import BeautifulSoup

GENERIC_ALT = {"image", "img", "photo", "picture", "logo", "icon", "banner", "untitled",
               "صورة", "شعار", "أيقونة"}
GENERIC_LINK = {
    "click here", "here", "more", "read more", "learn more", "link",
    "cliquez ici", "ici", "lire plus", "en savoir plus", "plus", "suite",
    # Arabic (bilingual Tunisian portals)
    "اضغط هنا", "انقر هنا", "هنا", "المزيد", "اقرأ المزيد", "للمزيد", "التفاصيل", "اكتشف المزيد",
}
LANDMARK_TAGS = ["header", "nav", "main", "footer", "aside"]
LANDMARK_ROLES = ["banner", "navigation", "main", "contentinfo", "complementary", "search"]
LABELLABLE_INPUTS = {"text", "email", "password", "search", "tel", "url", "number", "date", "checkbox", "radio", "file"}
FRAMEWORK_MARKERS = {
    "wordpress": ["wp-content", "wp-includes"],
    "drupal": ["drupal-settings-json", "/sites/default/files", "data-drupal"],
    "react": ["data-reactroot", "__next", "react-dom"],
    "angular": ["ng-version", "ng-app", "_ngcontent"],
    "vue": ["data-v-", "__vue__", "vue.runtime"],
}


def _ratio(part, total, empty=1.0):
    return part / total if total else empty


def _text(el):
    return " ".join(el.get_text(" ", strip=True).split()).lower()


def _accessible_name(el, soup):
    if el.get("aria-label", "").strip():
        return el["aria-label"].strip()
    if el.get("aria-labelledby"):
        ids = el["aria-labelledby"].split()
        return " ".join(_text(t) for i in ids if (t := soup.find(id=i)))
    name = _text(el)
    if not name:
        img = el.find("img", alt=True)
        if img:
            name = img["alt"].strip()
    return name or el.get("title", "").strip()


def _has_label(inp, soup):
    if inp.get("aria-label", "").strip() or inp.get("aria-labelledby"):
        return True
    if inp.get("id") and soup.find("label", attrs={"for": inp["id"]}):
        return True
    return inp.find_parent("label") is not None


def detect_framework(html):
    lowered = html.lower()
    for name, markers in FRAMEWORK_MARKERS.items():
        if any(m in lowered for m in markers):
            return name
    return "none"


def extract_static(html, page_url=""):
    soup = BeautifulSoup(html, "lxml")
    root = soup.find("html")

    imgs = soup.find_all("img")
    no_alt = sum(1 for i in imgs if not i.has_attr("alt"))
    generic_alt = sum(
        1 for i in imgs
        if i.has_attr("alt") and (
            i["alt"].strip().lower() in GENERIC_ALT
            or re.search(r"\.(png|jpe?g|gif|svg|webp)$", i["alt"].strip().lower())
        )
    )

    inputs = [
        i for i in soup.find_all(["input", "select", "textarea"])
        if i.name != "input" or i.get("type", "text").lower() in LABELLABLE_INPUTS
    ]
    labelled = sum(1 for i in inputs if _has_label(i, soup))

    levels = [int(h.name[1]) for h in soup.find_all(re.compile(r"^h[1-6]$"))]
    skips = sum(1 for a, b in zip(levels, levels[1:]) if b - a > 1)
    if levels and levels[0] != 1:
        skips += 1

    links = soup.find_all("a", href=True)
    link_names = [_accessible_name(a, soup).lower() for a in links]
    generic_links = sum(1 for n in link_names if n in GENERIC_LINK)
    empty_links = sum(1 for n in link_names if not n)

    buttons = soup.find_all("button") + soup.find_all(attrs={"role": "button"})
    unnamed_buttons = sum(1 for b in buttons if not _accessible_name(b, soup))

    ids = Counter(el["id"] for el in soup.find_all(id=True))
    interactive = links + buttons + inputs
    with_aria = sum(1 for el in interactive if any(k.startswith("aria-") for k in el.attrs))

    tables = soup.find_all("table")
    tables_with_th = sum(1 for t in tables if t.find("th"))
    iframes = soup.find_all("iframe")

    first_link = links[0] if links else None
    skip_link = bool(first_link and first_link["href"].startswith("#") and first_link["href"] != "#")

    scripts = [s.get("src", "") for s in soup.find_all("script", src=True)]
    host = re.sub(r"^https?://", "", page_url).split("/")[0]
    third_party = sum(1 for s in scripts if s.startswith("http") and host not in s)

    return {
        "img_count": len(imgs),
        "img_alt_missing_ratio": _ratio(no_alt, len(imgs), 0.0),
        "img_alt_generic_ratio": _ratio(generic_alt, len(imgs), 0.0),
        "input_label_ratio": _ratio(labelled, len(inputs)),
        "heading_skips": skips,
        "single_h1": float(levels.count(1) == 1),
        "has_lang": float(bool(root and root.get("lang", "").strip())),
        "has_title": float(bool(soup.title and soup.title.get_text(strip=True))),
        "landmarks": len(soup.find_all(LANDMARK_TAGS)) + len(soup.find_all(attrs={"role": LANDMARK_ROLES})),
        "duplicate_ids": sum(c - 1 for c in ids.values() if c > 1),
        "positive_tabindex": sum(1 for el in soup.find_all(tabindex=True) if el["tabindex"].strip().lstrip("-").isdigit() and int(el["tabindex"]) > 0),
        "generic_link_ratio": _ratio(generic_links, len(links), 0.0),
        "empty_link_ratio": _ratio(empty_links, len(links), 0.0),
        "unnamed_button_ratio": _ratio(unnamed_buttons, len(buttons), 0.0),
        "aria_usage_ratio": _ratio(with_aria, len(interactive), 0.0),
        "table_header_ratio": _ratio(tables_with_th, len(tables)),
        "iframe_untitled_ratio": _ratio(sum(1 for f in iframes if not f.get("title", "").strip()), len(iframes), 0.0),
        "skip_link": float(skip_link),
        "third_party_scripts": third_party,
        "framework": detect_framework(html),
    }
