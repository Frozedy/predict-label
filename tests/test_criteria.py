import pytest

from predictlabel.features import criteria
from predictlabel.features.schema import CATEGORICAL_FEATURES, NUMERIC_FEATURES


def test_every_numeric_feature_is_in_the_mapping_table():
    mapping = criteria.load_map()
    assert set(mapping) == set(NUMERIC_FEATURES)
    for targets in mapping.values():
        for sc in targets:
            assert sc.startswith("axe:") or sc in criteria.CRITERIA_NAMES


def test_contributions_keep_the_shap_total():
    features = ["img_alt_missing_ratio", "input_label_ratio", "load_time_ms"]
    contributions = criteria.criteria_contributions([-6.0, -3.0, 2.0], features, {})
    assert contributions["1.1.1"] == pytest.approx(-6.0)
    assert sum(contributions.values()) == pytest.approx(-9.0)  # load time maps to no criterion


def test_axe_features_follow_the_reported_criteria():
    axe = {"critical|1.1.1": 3, "critical|4.1.2": 1, "serious|1.4.3": 5}
    contributions = criteria.criteria_contributions([-8.0], ["axe_critical"], axe)
    assert contributions == pytest.approx({"1.1.1": -6.0, "4.1.2": -2.0})


def test_top_blockers_only_lists_negative_contributions():
    blockers = criteria.top_blockers({"1.1.1": -4, "1.4.3": -9, "2.4.2": 3, "3.1.1": -1}, k=5)
    assert [b["criterion"] for b in blockers] == ["1.4.3", "1.1.1", "3.1.1"]
    assert blockers[0]["name"] == "Contrast (Minimum)"


def test_categorical_features_are_not_criteria():
    mapping = criteria.load_map()
    assert not set(CATEGORICAL_FEATURES) & set(mapping)
