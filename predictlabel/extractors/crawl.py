from urllib.parse import urldefrag, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from predictlabel import config

SKIP_EXTENSIONS = (".pdf", ".zip", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".png", ".mp4")
SKIP_WORDS = ("logout", "deconnexion", "login", "signin")


def load_robots(url):
    parts = urlparse(url)
    robots = RobotFileParser()
    try:
        r = httpx.get(f"{parts.scheme}://{parts.netloc}/robots.txt", timeout=5,
                      headers={"User-Agent": config.USER_AGENT}, follow_redirects=True)
        robots.parse(r.text.splitlines() if r.status_code == 200 else [])
    except httpx.HTTPError:
        robots.parse([])
    return robots


def pick_pages(entry_url, links, robots, limit=config.MAX_PAGES):
    host = urlparse(entry_url).netloc
    chosen = [urldefrag(entry_url)[0]]
    for link in links:
        link = urldefrag(link)[0]
        parsed = urlparse(link)
        if parsed.scheme not in ("http", "https") or parsed.netloc != host:
            continue
        lowered = link.lower()
        if lowered.endswith(SKIP_EXTENSIONS) or any(w in lowered for w in SKIP_WORDS):
            continue
        if link in chosen or not robots.can_fetch(config.USER_AGENT, link):
            continue
        chosen.append(link)
        if len(chosen) >= limit:
            break
    return chosen
