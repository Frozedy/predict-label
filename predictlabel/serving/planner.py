"""What-if simulation, prioritised action plan (CU1) and eligibility checklist.

A fix sets the measurements of one family of defects to their "corrected" value and
removes the axe-core failures of the matching WCAG criteria, then the model predicts
again. The gain is the model's estimate, not a guarantee: it inherits the model's error.
"""
import copy

from predictlabel import config

EFFORT_LABEL = {1: "faible", 2: "moyen", 3: "élevé"}


def _set(**values):
    return lambda raw: raw.update(values)


FIXES = [
    {"id": "lang", "label": "Déclarer la langue de la page (lang sur <html>)", "criteria": ["3.1.1"], "effort": 1,
     "apply": _set(has_lang=1.0)},
    {"id": "title", "label": "Donner un titre unique et explicite à chaque page", "criteria": ["2.4.2"], "effort": 1,
     "apply": _set(has_title=1.0)},
    {"id": "focus", "label": "Rendre le focus clavier visible (:focus-visible)", "criteria": ["2.4.7"], "effort": 1,
     "apply": _set(focus_visible_ratio=1.0)},
    {"id": "alt", "label": "Ajouter des textes alternatifs pertinents aux images", "criteria": ["1.1.1"], "effort": 2,
     "apply": _set(img_alt_missing_ratio=0.0, img_alt_generic_ratio=0.0)},
    {"id": "contrast", "label": "Corriger les contrastes de couleur insuffisants", "criteria": ["1.4.3"], "effort": 2,
     "apply": _set(contrast_fail_ratio=0.0)},
    {"id": "labels", "label": "Associer une étiquette à chaque champ de formulaire", "criteria": ["3.3.2"],
     "effort": 2, "apply": _set(input_label_ratio=1.0)},
    {"id": "links", "label": "Rendre les intitulés de liens explicites et non vides", "criteria": ["2.4.4"], "effort": 2,
     "apply": _set(generic_link_ratio=0.0, empty_link_ratio=0.0)},
    {"id": "names", "label": "Nommer les boutons-icônes et titrer les iframes", "criteria": ["4.1.2"], "effort": 1,
     "apply": _set(unnamed_button_ratio=0.0, iframe_untitled_ratio=0.0)},
    {"id": "headings", "label": "Structurer les titres (un h1, pas de saut de niveau)", "criteria": ["2.4.6"], "effort": 1,
     "apply": _set(heading_skips=0.0, single_h1=1.0)},
    {"id": "structure", "label": "Ajouter les régions (header, nav, main, footer) et un lien d'évitement",
     "criteria": ["2.4.1"], "effort": 1, "apply": lambda raw: raw.update(skip_link=1.0, landmarks=max(raw["landmarks"], 4.0))},
    {"id": "tables", "label": "Ajouter des en-têtes (th, scope) aux tableaux de données", "criteria": ["1.3.1"], "effort": 1,
     "apply": _set(table_header_ratio=1.0)},
    {"id": "ids", "label": "Supprimer les identifiants (id) dupliqués", "criteria": ["4.1.1"], "effort": 1,
     "apply": _set(duplicate_ids=0.0)},
    {"id": "tabindex", "label": "Retirer les tabindex positifs", "criteria": ["2.4.3"], "effort": 1,
     "apply": _set(positive_tabindex=0.0)},
    {"id": "keyboard", "label": "Rendre tout utilisable au clavier, sans piège", "criteria": ["2.1.1", "2.1.2"], "effort": 3,
     "apply": _set(keyboard_trap=0.0, tab_coverage=1.0)},
    {"id": "reflow", "label": "Rendre la mise en page adaptative (pas de défilement à 320 px)", "criteria": ["1.4.10"],
     "effort": 3, "apply": _set(reflow_overflow=0.0)},
]
FIX_BY_ID = {f["id"]: f for f in FIXES}

CHECKS = [
    ("has_lang", "Langue de la page déclarée", "3.1.1", lambda v: "pass" if v >= 1 else "fail"),
    ("has_title", "Titre de page présent", "2.4.2", lambda v: "pass" if v >= 1 else "fail"),
    ("single_h1", "Un seul titre principal (h1)", "2.4.6", lambda v: "pass" if v >= 1 else "warn"),
    ("heading_skips", "Hiérarchie des titres sans saut", "2.4.6", lambda v: "pass" if v == 0 else ("warn" if v <= 1 else "fail")),
    ("landmarks", "Régions de page (header, nav, main, footer)", "1.3.1", lambda v: "pass" if v >= 3 else ("warn" if v >= 1 else "fail")),
    ("skip_link", "Lien d'évitement vers le contenu", "2.4.1", lambda v: "pass" if v >= 1 else "warn"),
    ("img_alt_missing_ratio", "Images avec attribut alt", "1.1.1", lambda v: "pass" if v == 0 else ("warn" if v <= 0.1 else "fail")),
    ("img_alt_generic_ratio", "Textes alternatifs non génériques", "1.1.1", lambda v: "pass" if v == 0 else ("warn" if v <= 0.1 else "fail")),
    ("input_label_ratio", "Champs de formulaire étiquetés", "3.3.2", lambda v: "pass" if v >= 1 else ("warn" if v >= 0.8 else "fail")),
    ("contrast_fail_ratio", "Contrastes du texte suffisants", "1.4.3", lambda v: "pass" if v == 0 else ("warn" if v <= 0.05 else "fail")),
    ("focus_visible_ratio", "Focus clavier visible", "2.4.7", lambda v: "pass" if v >= 0.9 else ("warn" if v >= 0.6 else "fail")),
    ("keyboard_trap", "Aucun piège au clavier", "2.1.2", lambda v: "pass" if v == 0 else "fail"),
    ("positive_tabindex", "Ordre de tabulation naturel", "2.4.3", lambda v: "pass" if v == 0 else "warn"),
    ("reflow_overflow", "Lisible à 320 px sans défilement horizontal", "1.4.10", lambda v: "pass" if v == 0 else "fail"),
    ("duplicate_ids", "Identifiants uniques", "4.1.1", lambda v: "pass" if v == 0 else ("warn" if v <= 2 else "fail")),
    ("empty_link_ratio", "Aucun lien vide", "2.4.4", lambda v: "pass" if v == 0 else ("warn" if v <= 0.02 else "fail")),
    ("generic_link_ratio", "Intitulés de liens explicites", "2.4.4", lambda v: "pass" if v <= 0.02 else ("warn" if v <= 0.1 else "fail")),
    ("unnamed_button_ratio", "Boutons nommés", "4.1.2", lambda v: "pass" if v == 0 else "fail"),
    ("iframe_untitled_ratio", "Iframes titrées", "4.1.2", lambda v: "pass" if v == 0 else "warn"),
    ("table_header_ratio", "Tableaux avec en-têtes", "1.3.1", lambda v: "pass" if v >= 1 else ("warn" if v >= 0.5 else "fail")),
    ("axe_critical", "Aucune erreur axe-core critique", "", lambda v: "pass" if v == 0 else ("warn" if v <= 2 else "fail")),
]


def checklist(raw):
    items = []
    for key, label, sc, rule in CHECKS:
        value = float(raw.get(key, 0))
        items.append({"feature": key, "label": label, "criterion": sc, "value": round(value, 3), "status": rule(value)})
    counts = {s: sum(1 for i in items if i["status"] == s) for s in ("pass", "warn", "fail")}
    return {"items": items, "counts": counts, "ready": counts["fail"] == 0}


def apply_fixes(raw, axe_by_criterion, fix_ids):
    raw = copy.deepcopy(raw)
    pages = max(float(raw.get("pages_sampled", 1) or 1), 1.0)
    fixed_criteria = set()
    for fid in fix_ids:
        fix = FIX_BY_ID.get(fid)
        if fix:
            fix["apply"](raw)
            fixed_criteria.update(fix["criteria"])
    removed = {"critical": 0.0, "serious": 0.0, "moderate": 0.0, "minor": 0.0}
    for key, nodes in (axe_by_criterion or {}).items():
        impact, sc = key.split("|")
        if sc in fixed_criteria and impact in removed:
            removed[impact] += nodes
    for impact, n in removed.items():
        # axe features are per-page averages, axe_by_criterion are totals over the pages
        raw[f"axe_{impact}"] = max(0.0, float(raw[f"axe_{impact}"]) - n / pages)
    return raw


def simulate(predictor, raw, axe_by_criterion, service_type, fix_ids):
    return predictor.score_only(apply_fixes(raw, axe_by_criterion, fix_ids), service_type)


def _changes_something(raw, axe_by_criterion, fix):
    after = apply_fixes(raw, axe_by_criterion, [fix["id"]])
    return any(abs(float(after[k]) - float(raw[k])) > 1e-9 for k in after
               if isinstance(raw.get(k), (int, float)) and not isinstance(raw.get(k), bool))


def action_plan(predictor, raw, axe_by_criterion, service_type="unknown", target=config.LABEL_THRESHOLD):
    """Greedy plan: at each step, the fix with the best predicted gain per unit of effort."""
    base = predictor.score_only(raw, service_type)
    candidates = [f for f in FIXES if _changes_something(raw, axe_by_criterion, f)]
    individual = {f["id"]: simulate(predictor, raw, axe_by_criterion, service_type, [f["id"]]) - base for f in candidates}
    chosen, steps, current = [], [], base
    remaining = [f for f in candidates]
    while remaining:
        best, best_value, best_score = None, 0.0, current
        for f in remaining:
            s = simulate(predictor, raw, axe_by_criterion, service_type, chosen + [f["id"]])
            value = (s - current) / f["effort"]
            if value > best_value + 1e-6:
                best, best_value, best_score = f, value, s
        if best is None or best_score - current < 0.2:
            break
        chosen.append(best["id"])
        remaining.remove(best)
        steps.append({
            "id": best["id"], "label": best["label"], "criteria": best["criteria"],
            "effort": EFFORT_LABEL[best["effort"]], "gain": round(best_score - current, 1),
            "score_after": round(best_score, 1),
        })
        current = best_score
    reached = next((i + 1 for i, s in enumerate(steps) if s["score_after"] >= target), None)
    return {
        "base_score": round(base, 1),
        "target": target,
        "steps": steps,
        "final_score": round(current, 1),
        "steps_to_target": reached,
        "target_reachable": base >= target or reached is not None,
        "fixes": [{"id": f["id"], "label": f["label"], "criteria": f["criteria"], "effort": EFFORT_LABEL[f["effort"]],
                   "gain_alone": round(individual[f["id"]], 1)} for f in candidates],
    }
