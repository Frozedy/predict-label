"""Proxy corpus: synthetic public-service websites with a simulated labelling score.

Real UGE dossiers are not available yet (convention D1.2 pending). To build and test the
whole pipeline end to end, this module writes small static websites with controlled
accessibility defects, and gives each one a score computed like an audit would:

    score = 100 x (1 - weighted share of failed WCAG 2.1 A/AA success criteria) + noise

Two things make the task realistic rather than trivial:
- criteria that need human judgement (captions, reading order, error messages...) count in
  the score but are invisible to the extractor (irreducible error);
- 25% of dossiers have no archived snapshot: the site served today drifted from the one
  that was scored (as happens with real dossiers filed months ago).

The numbers obtained on this corpus validate the pipeline, never the accuracy on real data.
"""
import csv
import html
from datetime import date, timedelta

import numpy as np

from predictlabel import config

FRAMEWORK_MARKUP = {
    "none": ("", ""),
    "wordpress": ('<link rel="stylesheet" href="/wp-content/themes/portail/style.css">', ""),
    "drupal": ("", ' data-drupal-selector="page"'),
    "react": ("", ' id="__next"'),
    "angular": ("", ' ng-version="17.3.0"'),
    "vue": ("", ' data-v-7ba5bd90'),
}
FRAMEWORK_P = [0.30, 0.30, 0.15, 0.10, 0.10, 0.05]
SERVICE_TYPES = ["info", "form", "transactional"]

# weight of each WCAG criterion in the simulated audit (level A = 1.0, AA = 0.7)
MEASURED = {
    "1.1.1": 1.0, "1.3.1": 1.0, "1.4.3": 0.7, "1.4.10": 0.7, "2.1.1": 1.0, "2.1.2": 1.0,
    "2.4.1": 1.0, "2.4.2": 1.0, "2.4.3": 1.0, "2.4.4": 1.0, "2.4.6": 0.7, "2.4.7": 0.7,
    "3.1.1": 1.0, "3.3.2": 1.0, "4.1.1": 1.0, "4.1.2": 1.0,
}
HIDDEN = {  # need human judgement: in the score, never measured
    "1.2.2": 1.0, "1.3.2": 1.0, "1.4.1": 1.0, "1.4.4": 0.7, "2.2.2": 1.0,
    "2.4.5": 0.7, "3.2.3": 0.7, "3.3.1": 1.0,
}
TOPICS = ["Etat civil", "Fiscalité", "Emploi", "Santé", "Education", "Transport", "Logement", "Entreprises",
          "Agriculture", "Culture", "Sport", "Environnement", "Justice", "Douane", "Commerce", "Tourisme"]
GOOD_LINKS = ["Consulter le guide des démarches", "Télécharger le formulaire de demande",
              "Voir les horaires d'ouverture", "Lire les actualités du ministère", "Accéder au service en ligne",
              "Contacter le service client", "Suivre l'état de votre dossier", "Consulter les textes juridiques"]
GENERIC_LINKS = ["cliquez ici", "en savoir plus", "lire plus", "ici", "suite", "plus"]
INPUTS = [("nom", "Nom", "text"), ("prenom", "Prénom", "text"), ("cin", "Numéro CIN", "text"),
          ("email", "Adresse e-mail", "email"), ("tel", "Téléphone", "tel"), ("ville", "Ville", "text"),
          ("date", "Date de naissance", "date"), ("objet", "Objet de la demande", "text"),
          ("adresse", "Adresse", "text"), ("code", "Code postal", "number")]


def _clip(x, lo=0.0, hi=1.0):
    return float(min(max(x, lo), hi))


def sample_defects(rng, quality, service_type):
    """Draw the defect parameters of one site from its quality (0 = poor, 1 = excellent)."""
    bad = 1 - quality

    def p(scale=1.0):
        return _clip(rng.beta(1 + 4 * bad * scale, 1 + 6 * quality))

    n_inputs = {"info": rng.integers(0, 3), "form": rng.integers(4, 11), "transactional": rng.integers(3, 9)}[service_type]
    return {
        "n_imgs": int(rng.integers(3, 30)),
        "n_links": int(rng.integers(12, 90)),
        "n_inputs": int(n_inputs),
        "n_tables": int(rng.integers(0, 4)),
        "n_iframes": int(rng.choice([0, 0, 1, 2])),
        "n_paragraphs": int(rng.integers(6, 30)),
        "alt_missing": p(1.2) * (rng.random() < 0.85),
        "alt_generic": p(0.6) * (rng.random() < 0.5),
        "input_unlabelled": p(1.2) * (rng.random() < 0.8),
        "heading_mess": bool(rng.random() < 0.15 + 0.7 * bad),
        "no_lang": bool(rng.random() < 0.05 + 0.4 * bad),
        "no_title": bool(rng.random() < 0.02 + 0.25 * bad),
        "no_landmarks": bool(rng.random() < 0.1 + 0.6 * bad),
        "dup_ids": int(rng.poisson(3 * bad)),
        "pos_tabindex": int(rng.poisson(2 * bad) * (rng.random() < 0.5)),
        "generic_links": p(0.8) * 0.6,
        "empty_links": p(0.7) * 0.4 * (rng.random() < 0.7),
        "unnamed_buttons": p(1.0) * (rng.random() < 0.6),
        "table_no_th": p(1.0),
        "iframe_untitled": p(1.0),
        "no_skip": bool(rng.random() < 0.3 + 0.6 * bad),
        "low_contrast": p(1.0) * 0.9 * (rng.random() < 0.8),
        "focus_removed": bool(rng.random() < 0.05 + 0.6 * bad),
        "keyboard_trap": bool(rng.random() < 0.08 * bad),
        "fixed_width": bool(rng.random() < 0.1 + 0.55 * bad),
        "clickable_divs": p(0.8) * (rng.random() < 0.4),
        "aria_links": int(rng.integers(0, 6) * quality),
        "aria_attrs": float(rng.uniform(0, 0.4)),       # share of links carrying aria-* (no effect on the score)
        "extra_landmarks": int(rng.integers(0, 8)),     # asides, secondary navs (real portals have 5-15 landmarks)
        "third_party": int(rng.integers(0, 7)),
        "hidden_fail": {sc: bool(rng.random() < 0.08 + 0.55 * bad) for sc in HIDDEN},
    }


def drift(rng, d):
    """The site served today differs a little from the one the commission scored."""
    d = {**d, "hidden_fail": dict(d["hidden_fail"])}
    for key in ("alt_missing", "alt_generic", "input_unlabelled", "generic_links", "empty_links",
                "unnamed_buttons", "low_contrast", "clickable_divs"):
        d[key] = _clip(d[key] + rng.normal(0, 0.12))
    for key in ("heading_mess", "no_lang", "no_landmarks", "no_skip", "focus_removed", "fixed_width"):
        if rng.random() < 0.15:
            d[key] = not d[key]
    d["n_imgs"] = int(max(2, d["n_imgs"] + rng.integers(-5, 6)))
    d["n_links"] = int(max(10, d["n_links"] + rng.integers(-10, 11)))
    return d


def criterion_severity(d):
    """Share of failure (0..1) of each measured criterion, as an auditor would rate it."""
    has_inputs = d["n_inputs"] > 0
    return {
        "1.1.1": _clip(1.4 * d["alt_missing"] + 0.8 * d["alt_generic"]),
        "1.3.1": _clip(0.35 * d["input_unlabelled"] * has_inputs + 0.3 * d["heading_mess"]
                       + 0.25 * d["no_landmarks"] + 0.3 * d["table_no_th"] * (d["n_tables"] > 0)),
        "1.4.3": _clip(1.5 * d["low_contrast"]),
        "1.4.10": float(d["fixed_width"]),
        "2.1.1": _clip(0.6 * d["keyboard_trap"] + 1.2 * d["clickable_divs"]),
        "2.1.2": float(d["keyboard_trap"]),
        "2.4.1": _clip(0.6 * d["no_skip"] + 0.5 * d["no_landmarks"]),
        "2.4.2": float(d["no_title"]),
        "2.4.3": _clip(0.4 * d["pos_tabindex"]),
        "2.4.4": _clip(1.3 * d["generic_links"] + 1.5 * d["empty_links"]),
        "2.4.6": 0.8 * d["heading_mess"],
        "2.4.7": float(d["focus_removed"]),
        "3.1.1": float(d["no_lang"]),
        "3.3.2": _clip(1.3 * d["input_unlabelled"]) * has_inputs,
        "4.1.1": _clip(0.25 * d["dup_ids"]),
        "4.1.2": _clip(0.8 * d["unnamed_buttons"] + 0.6 * d["empty_links"]
                       + 0.5 * d["iframe_untitled"] * (d["n_iframes"] > 0)),
    }


def simulated_score(d, rng):
    sev = criterion_severity(d)
    lost = sum(MEASURED[sc] * s for sc, s in sev.items())
    lost += sum(w * d["hidden_fail"][sc] for sc, w in HIDDEN.items())
    total = sum(MEASURED.values()) + sum(HIDDEN.values())
    score = 100 * (1 - lost / total) ** 1.3 + rng.normal(0, 2.5)
    blockers = sorted(((MEASURED[sc] * s, sc) for sc, s in sev.items() if s > 0.05), reverse=True)[:5]
    return _clip(score, config.TARGET_MIN, config.TARGET_MAX), [sc for _, sc in blockers]


def _page(d, rng, org_name, page, framework):
    """Render one page (index, services or contact) of a proxy website."""
    head_extra, body_attr = FRAMEWORK_MARKUP[framework]
    lang = "" if d["no_lang"] else ' lang="fr"'
    title = "" if d["no_title"] else f"<title>{html.escape(org_name)} - {page.capitalize()}</title>"
    focus = ("*:focus { outline: none; }" if d["focus_removed"]
             else "a:focus, button:focus, input:focus, select:focus, textarea:focus { outline: 3px solid #0b4f9c; }")
    width = "width: 1200px;" if d["fixed_width"] else "max-width: 1100px; margin: auto;"
    style = (f"body {{ font-family: Arial, sans-serif; color: #1a1a1a; background: #fff; {width} }}"
             f" .low {{ color: #b8b8b8; }} .icon {{ display: inline-block; width: 16px; height: 16px; }} {focus}")
    trap = ' onkeydown="if (event.key === \'Tab\') { event.preventDefault(); }"' if d["keyboard_trap"] and page == "contact" else ""

    wrap = (lambda tag, inner, attrs="": f"<div{attrs}>{inner}</div>") if d["no_landmarks"] else \
        (lambda tag, inner, attrs="": f"<{tag}{attrs}>{inner}</{tag}>")

    links = []
    if not d["no_skip"]:
        links.append('<a href="#contenu">Aller au contenu</a>')
    nav = ['<a href="services.html">Nos services en ligne</a>', '<a href="contact.html">Nous contacter</a>']
    n_generic = int(round(d["generic_links"] * d["n_links"]))
    n_empty = int(round(d["empty_links"] * d["n_links"]))
    n_aria = int(round(d.get("aria_attrs", 0) * d["n_links"]))
    for i in range(max(0, d["n_links"] - 2)):
        frag = f"index.html#rubrique-{i}\" aria-controls=\"rubrique-{i}" if i >= d["n_links"] - 2 - n_aria else f"index.html#rubrique-{i}"
        if i < n_generic:
            nav.append(f'<a href="{frag}">{rng.choice(GENERIC_LINKS)}</a>')
        elif i < n_generic + n_empty:
            nav.append(f'<a href="{frag}"><span class="icon"></span></a>')
        else:
            nav.append(f'<a href="{frag}">{rng.choice(GOOD_LINKS)} - {rng.choice(TOPICS)}</a>')
    tabidx = [' tabindex="2"'] * d["pos_tabindex"]
    nav.extend(f'<a href="index.html#reseau-{i}" aria-label="Page {rng.choice(["Facebook", "YouTube", "LinkedIn"])} du ministère">'
               f'<span class="icon" aria-hidden="true"></span></a>' for i in range(d.get("aria_links", 0)))
    # search box in the header of every page, labelled or not like the other fields
    if rng.random() < max(d["input_unlabelled"], 0.0):
        search = '<form><input type="search" name="q"> <button type="submit">Rechercher</button></form>'
    else:
        search = '<form><label for="q">Rechercher sur le site</label> <input id="q" type="search" name="q"> <button type="submit">Rechercher</button></form>'
    if not d["no_landmarks"]:
        search = f'<div role="search">{search}</div>'
    header = " ".join(links) + "\n" + search + "\n" + wrap("header", wrap("nav", " ".join(nav[:12]), ' aria-label="Menu principal"' if not d["no_landmarks"] else ""))

    body = []
    levels = [1, 2, 2, 3, 2] if not d["heading_mess"] else [3, 5, 2, 4, 6]
    body.append(f"<h{levels[0]}>{html.escape(org_name)} - {page.capitalize()}</h{levels[0]}>")
    n_low = int(round(d["low_contrast"] * d["n_paragraphs"]))
    for i in range(d["n_paragraphs"]):
        cls = ' class="low"' if i < n_low else ""
        body.append(f"<p{cls}>Information sur le service {rng.choice(TOPICS).lower()} n°{i + 1} "
                    f"proposé aux citoyens et aux entreprises.</p>")
        if i % 6 == 3:
            lvl = levels[(i // 6 + 1) % len(levels)]
            body.append(f"<h{lvl}>{rng.choice(TOPICS)}</h{lvl}>")
    n_missing = int(round(d["alt_missing"] * d["n_imgs"]))
    n_generic_alt = int(round(d["alt_generic"] * (d["n_imgs"] - n_missing)))
    for i in range(d["n_imgs"]):
        if i < n_missing:
            body.append(f'<img src="img/photo-{i}.png" width="40" height="30">')
        elif i < n_missing + n_generic_alt:
            body.append(f'<img src="img/photo-{i}.png" alt="{rng.choice(["image", "photo", f"photo-{i}.png"])}" width="40" height="30">')
        else:
            body.append(f'<img src="img/photo-{i}.png" alt="Illustration : {rng.choice(TOPICS).lower()}" width="40" height="30">')
    body.extend(nav[12:])

    n_div = int(round(d["clickable_divs"] * 4))
    body.extend(f'<div class="btn" onclick="void(0)">Valider {i}</div>' for i in range(n_div))
    for t in range(d["n_tables"] if page != "contact" else 0):
        if rng.random() < d["table_no_th"]:
            body.append("<table><tr><td>Document</td><td>Délai</td></tr><tr><td>Extrait</td><td>48 h</td></tr></table>")
        else:
            body.append("<table><caption>Délais</caption><tr><th scope=\"col\">Document</th><th scope=\"col\">Délai</th></tr>"
                        "<tr><td>Extrait</td><td>48 h</td></tr></table>")
    if not d["no_landmarks"]:
        body.extend(f'<aside><h2>{rng.choice(TOPICS)}</h2><p>Encadré.</p></aside>' if k % 2 else
                    f'<nav aria-label="Liens {k}"><a href="index.html#liens-{k}">{rng.choice(GOOD_LINKS)}</a></nav>'
                    for k in range(d.get("extra_landmarks", 0)))
    for f in range(d["n_iframes"]):
        title_attr = "" if rng.random() < d["iframe_untitled"] else ' title="Carte des bureaux"'
        body.append(f'<iframe src="about:blank"{title_attr} width="300" height="150"></iframe>')
    dup = "".join(f'<span id="bloc"></span>' for _ in range(d["dup_ids"] + (1 if d["dup_ids"] else 0)))
    body.append(dup)

    if page == "contact" or (page == "services" and d["n_inputs"] > 0):
        fields = []
        n_unl = int(round(d["input_unlabelled"] * d["n_inputs"]))
        for i in range(d["n_inputs"]):
            fid, label, typ = INPUTS[i % len(INPUTS)]
            fid = f"{fid}-{i}"
            extra = trap if i == 0 else ""
            ti = tabidx[i] if i < len(tabidx) else ""
            if i < n_unl:
                fields.append(f'<div>{label} <input type="{typ}" name="{fid}"{extra}{ti}></div>')
            else:
                fields.append(f'<div><label for="{fid}">{label}</label> <input id="{fid}" type="{typ}" name="{fid}"{extra}{ti}></div>')
        if page == "contact" and d["n_inputs"] == 0:
            fields.append('<div><label for="msg">Message</label> <textarea id="msg"></textarea></div>')
        n_btn = 2
        n_unnamed = int(round(d["unnamed_buttons"] * n_btn))
        btns = ['<button type="button"><span class="icon"></span></button>' if i < n_unnamed
                else '<button type="submit">Envoyer la demande</button>' for i in range(n_btn)]
        body.append(f"<form>{''.join(fields)}{''.join(btns)}</form>")
    else:
        n_unnamed = int(round(d["unnamed_buttons"] * 2))
        body.append("".join('<button type="button"><span class="icon"></span></button>' if i < n_unnamed
                            else '<button type="button">Rechercher</button>' for i in range(2)))

    main = wrap("main", "\n".join(body), ' id="contenu"')
    footer = wrap("footer", f"<p>{html.escape(org_name)} - République Tunisienne</p>")
    # third-party scripts are declared but never fetched (type is not JavaScript)
    scripts = "".join(f'<script type="text/x-template" src="https://cdn.example-{i}.com/lib.js"></script>'
                      for i in range(d.get("third_party", 0)))
    return (f"<!DOCTYPE html>\n<html{lang}>\n<head>\n<meta charset=\"utf-8\">\n{title}\n{head_extra}\n{scripts}\n"
            f"<style>{style}</style>\n</head>\n<body{body_attr}>\n{header}\n{main}\n{footer}\n</body>\n</html>\n")


def write_site(directory, d, rng, org_name, framework):
    directory.mkdir(parents=True, exist_ok=True)
    for page in ("index", "services", "contact"):
        (directory / f"{page}.html").write_text(_page(d, rng, org_name, page, framework), encoding="utf-8")


def _dossier_counts(rng, n_orgs, n_locked):
    counts = rng.integers(1, 6, n_orgs)  # 1 to 5 dossiers per organisation over 3 years
    order = rng.permutation(n_orgs)
    locked, total = [], 0
    for org in order:
        if total >= n_locked:
            break
        counts[org] = min(counts[org], n_locked - total)
        locked.append(org)
        total += counts[org]
    return counts, set(int(o) for o in locked)


def generate(n_orgs=70, n_locked=30, seed=config.SEED):
    """Write the proxy websites and the manifest. Returns (manifest_path, rows)."""
    rng = np.random.default_rng(seed)
    counts, locked = _dossier_counts(rng, n_orgs, n_locked)
    rows, n = [], 0
    start = date(2023, 1, 1)
    for org in range(n_orgs):
        org_id = f"ORG-{org:03d}"
        org_name = f"Ministère {TOPICS[org % len(TOPICS)]} {org:03d}"
        base_quality = rng.beta(2.2, 1.8)
        service_type = str(rng.choice(SERVICE_TYPES, p=[0.45, 0.35, 0.20]))
        framework = str(rng.choice(list(FRAMEWORK_MARKUP), p=FRAMEWORK_P))
        days = np.sort(rng.integers(0, 3 * 365, counts[org]))
        for k, day in enumerate(days):
            n += 1
            dossier_id = f"D{n:04d}"
            quality = _clip(base_quality + 0.06 * k + rng.normal(0, 0.08))  # organisations improve over time
            defects = sample_defects(rng, quality, service_type)
            score, blockers = simulated_score(defects, rng)
            snapshot = bool(rng.random() < 0.75)
            served = defects if snapshot else drift(rng, defects)
            write_site(config.PROXY_DIR / dossier_id, served, rng, org_name, framework)
            rows.append({
                "dossier_id": dossier_id,
                "org_id": org_id,
                "dossier_date": (start + timedelta(days=int(day))).isoformat(),
                "service_type": service_type,
                "snapshot_available": int(snapshot),
                "split": "locked_test" if org in locked else "train",
                "true_blockers": ";".join(blockers),
                "score": round(score, 1),
                "url": f"{dossier_id}/index.html",
            })
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = config.DATA_DIR / "proxy_manifest.csv"
    with open(manifest, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return manifest, rows
