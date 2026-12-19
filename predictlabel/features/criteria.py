import csv
from pathlib import Path

CRITERIA_NAMES = {
    "1.1.1": "Non-text Content",
    "1.3.1": "Info and Relationships",
    "1.3.5": "Identify Input Purpose",
    "1.4.3": "Contrast (Minimum)",
    "1.4.4": "Resize Text",
    "1.4.10": "Reflow",
    "1.4.12": "Text Spacing",
    "2.1.1": "Keyboard",
    "2.1.2": "No Keyboard Trap",
    "2.4.1": "Bypass Blocks",
    "2.4.2": "Page Titled",
    "2.4.3": "Focus Order",
    "2.4.4": "Link Purpose (In Context)",
    "2.4.6": "Headings and Labels",
    "2.4.7": "Focus Visible",
    "3.1.1": "Language of Page",
    "3.1.2": "Language of Parts",
    "3.3.2": "Labels or Instructions",
    "4.1.1": "Parsing",
    "4.1.2": "Name, Role, Value",
}


def load_map(path=Path(__file__).parent / "criteria_map.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["feature"]: [c for c in row["criteria"].split(";") if c] for row in csv.DictReader(f)}


def criteria_contributions(shap_row, feature_names, axe_by_criterion, mapping=None):
    """Spread each feature's SHAP value over the WCAG criteria it measures.

    axe impact counts are split over the criteria axe actually reported for this
    site, weighted by the number of failing nodes.
    """
    mapping = mapping or load_map()
    totals = {}
    for value, name in zip(shap_row, feature_names):
        targets = mapping.get(name, [])
        if not targets:
            continue
        if targets[0].startswith("axe:"):
            impact = targets[0].split(":")[1]
            nodes = {k.split("|")[1]: n for k, n in axe_by_criterion.items() if k.startswith(impact + "|")}
            total = sum(nodes.values())
            weights = {sc: n / total for sc, n in nodes.items()} if total else {}
        else:
            weights = {sc: 1 / len(targets) for sc in targets}
        for sc, w in weights.items():
            totals[sc] = totals.get(sc, 0.0) + value * w
    return totals


def top_blockers(contributions, k=5):
    negative = sorted((v, sc) for sc, v in contributions.items() if v < 0)
    return [
        {"criterion": sc, "name": CRITERIA_NAMES.get(sc, ""), "impact_points": round(v, 2)}
        for v, sc in negative[:k]
    ]
