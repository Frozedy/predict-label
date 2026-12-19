import pytest

from predictlabel import config
from predictlabel.serving import planner
from predictlabel.serving.history import History, host_of

pytestmark_model = pytest.mark.skipif(not (config.MODELS_DIR / "model.joblib").exists(), reason="model not trained")


def raw(**over):
    base = {k: 0.0 for k in ("img_alt_missing_ratio", "img_alt_generic_ratio", "heading_skips", "duplicate_ids",
                             "positive_tabindex", "generic_link_ratio", "empty_link_ratio", "unnamed_button_ratio",
                             "aria_usage_ratio", "iframe_untitled_ratio", "axe_critical", "axe_serious", "axe_moderate",
                             "axe_minor", "contrast_fail_ratio", "keyboard_trap", "reflow_overflow", "load_time_ms",
                             "page_weight_kb", "third_party_scripts")}
    base.update(input_label_ratio=1.0, single_h1=1.0, has_lang=1.0, has_title=1.0, landmarks=4.0, table_header_ratio=1.0,
                skip_link=1.0, focus_visible_ratio=1.0, tab_coverage=1.0, pages_sampled=3.0, framework="none")
    base.update(over)
    return base


def test_checklist_flags_defects():
    ok = planner.checklist(raw())
    assert ok["ready"] and ok["counts"]["fail"] == 0
    bad = planner.checklist(raw(has_lang=0.0, img_alt_missing_ratio=0.5, keyboard_trap=1.0))
    assert not bad["ready"]
    failed = {i["feature"] for i in bad["items"] if i["status"] == "fail"}
    assert {"has_lang", "img_alt_missing_ratio", "keyboard_trap"} <= failed


def test_fixes_remove_matching_axe_nodes_per_page():
    r = raw(img_alt_missing_ratio=0.4, axe_critical=4.0)
    after = planner.apply_fixes(r, {"critical|1.1.1": 6, "critical|4.1.2": 6}, ["alt"])
    assert after["img_alt_missing_ratio"] == 0
    assert after["axe_critical"] == pytest.approx(2.0)  # 6 nodes over 3 pages removed
    assert r["img_alt_missing_ratio"] == 0.4  # the input is not modified


class LinearStub:
    def score_only(self, raw, service_type="unknown"):
        return 100 - 40 * raw["img_alt_missing_ratio"] - 20 * (1 - raw["has_lang"]) - 15 * raw["keyboard_trap"]


def test_action_plan_orders_by_gain_per_effort_and_reaches_target():
    r = raw(img_alt_missing_ratio=0.5, has_lang=0.0, keyboard_trap=1.0)
    plan = planner.action_plan(LinearStub(), r, {}, "info", target=80)
    ids = [s["id"] for s in plan["steps"]]
    assert ids[0] == "lang"  # +20 for effort 1 beats +20 for effort 2 and +15 for effort 3
    assert set(ids) == {"lang", "alt", "keyboard"}
    assert plan["final_score"] == pytest.approx(100)
    assert plan["steps_to_target"] == 2 and plan["target_reachable"]


def test_history_detects_regressions(tmp_path):
    h = History(tmp_path / "h.sqlite")
    def result(score, when):
        return {"url": "https://www.site.tn/a", "finished_at": when, "prediction": {
            "score": score, "interval": [score - 10, score + 10], "model_version": "v", "top_blockers": []}}
    h.add("a", result(80, "2026-01-01T00:00:00"))
    h.add("b", result(70, "2026-02-01T00:00:00"))
    assert host_of("https://www.SITE.tn/x") == "site.tn"
    site = h.sites()[0]
    assert site["delta"] == -10 and site["regression"]
    assert h.previous("https://site.tn")["job_id"] == "b"
    assert h.get("a")["result"]["prediction"]["score"] == 80


def test_plan_ignores_non_numeric_fields():
    r = raw(has_lang=0.0, url="https://x.tn", rules=["a:1"])
    plan = planner.action_plan(LinearStub(), r, {}, "info")
    assert [s["id"] for s in plan["steps"]] == ["lang"]
