import math

NUMERIC_FEATURES = [
    # static (rendered DOM)
    "img_alt_missing_ratio", "img_alt_generic_ratio", "input_label_ratio", "heading_skips",
    "single_h1", "has_lang", "has_title", "landmarks", "duplicate_ids", "positive_tabindex",
    "generic_link_ratio", "empty_link_ratio", "unnamed_button_ratio", "aria_usage_ratio",
    "table_header_ratio", "iframe_untitled_ratio", "skip_link",
    # dynamic (headless browser)
    "axe_critical", "axe_serious", "axe_moderate", "axe_minor", "contrast_fail_ratio",
    "focus_visible_ratio", "tab_coverage", "keyboard_trap", "reflow_overflow",
    "load_time_ms", "page_weight_kb",
    # contextual
    "third_party_scripts", "pages_sampled",
]

FRAMEWORKS = ["none", "wordpress", "drupal", "react", "angular", "vue"]
SERVICE_TYPES = ["info", "form", "transactional", "unknown"]

# Measured and reported, but not given to the model: on the proxy corpus they only describe the
# local test server, and on real sites they are far outside anything seen in training.
REPORT_ONLY = {"load_time_ms", "page_weight_kb"}
MODEL_NUMERIC = [f for f in NUMERIC_FEATURES if f not in REPORT_ONLY]

CATEGORICAL_FEATURES = [f"framework_{f}" for f in FRAMEWORKS] + [f"service_{s}" for s in SERVICE_TYPES]
FEATURES = MODEL_NUMERIC + CATEGORICAL_FEATURES


# Unbounded counts are log-scaled: real sites can have 10x the counts of the training sites, and
# a linear effect of "19 duplicate ids" would dominate the score (seen on pm.gov.tn, December 2026).
LOG_FEATURES = {"heading_skips", "landmarks", "duplicate_ids", "positive_tabindex", "axe_critical", "axe_serious",
                "axe_moderate", "axe_minor", "third_party_scripts"}


def encode(raw, service_type="unknown"):
    """Turn the raw site measurements into the fixed model vector."""
    row = {name: math.log1p(max(float(raw[name]), 0.0)) if name in LOG_FEATURES else float(raw[name])
           for name in MODEL_NUMERIC}
    for f in FRAMEWORKS:
        row[f"framework_{f}"] = float(raw.get("framework", "none") == f)
    service_type = service_type if service_type in SERVICE_TYPES else "unknown"
    for s in SERVICE_TYPES:
        row[f"service_{s}"] = float(service_type == s)
    return row
