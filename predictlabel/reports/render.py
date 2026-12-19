import html
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from predictlabel import config

HERE = Path(__file__).parent
MESSAGES = json.loads((HERE / "messages.json").read_text(encoding="utf-8"))
ENV = Environment(loader=FileSystemLoader(HERE), autoescape=select_autoescape(["html"]))


def render_html(result, lang="fr"):
    lang = lang if lang in MESSAGES else "fr"
    return ENV.get_template("template.html").render(
        lang=lang,
        t=MESSAGES[lang],
        result=result,
        disclaimer=config.DISCLAIMER[lang],
        coverage=round(result["prediction"]["interval_coverage"] * 100),
        threshold=int(config.LABEL_THRESHOLD),
    )


def render_pdf(result, out_path, browser, lang="fr"):
    """Tagged PDF printed by Chromium, with the disclaimer in the footer of every page."""
    lang = lang if lang in MESSAGES else "fr"
    footer = (
        '<div style="font-size:7pt;width:100%;padding:0 12mm;color:#333;">'
        f"{html.escape(config.DISCLAIMER[lang])} "
        '— <span class="pageNumber"></span>/<span class="totalPages"></span></div>'
    )
    page = browser.new_page()
    try:
        page.set_content(render_html(result, lang), wait_until="load")
        page.pdf(
            path=str(out_path), format="A4", tagged=True, outline=True,
            display_header_footer=True, header_template="<div></div>", footer_template=footer,
            margin={"top": "15mm", "bottom": "20mm", "left": "15mm", "right": "15mm"},
        )
    finally:
        page.close()
    return out_path
