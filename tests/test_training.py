import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression

from predictlabel import config
from predictlabel.data import proxy
from predictlabel.training import evaluation
from predictlabel.training.augment import AugmentedRegressor


@pytest.fixture
def toy():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(120, 4)), columns=list("abcd"))
    y = pd.Series(50 + 10 * X["a"] - 5 * X["b"] + rng.normal(0, 2, 120))
    groups = pd.Series([f"ORG-{i // 4}" for i in range(120)])
    return X, y, groups


def test_grouped_folds_never_share_an_organisation(toy):
    _, _, groups = toy
    for train_idx, test_idx in evaluation.grouped_folds(groups):
        assert not set(groups.iloc[train_idx]) & set(groups.iloc[test_idx])


def test_synthetic_rows_only_reach_training_folds(toy):
    X, y, groups = toy
    fitted = []

    class Spy(AugmentedRegressor):
        def fit(self, X, y):
            super().fit(X, y)
            fitted.append((self.n_real_, self.n_synthetic_))
            return self

    pred = evaluation.oof_predict(lambda: Spy(LinearRegression(), ratio=0.5), X, y, groups, seed=1)
    assert len(pred) == len(X)  # one prediction per real row, nothing else evaluated
    for n_real, n_synth in fitted:
        assert n_real < len(X) and n_synth == int(n_real * 0.5)


def test_metrics_and_bootstrap(toy):
    _, y, groups = toy
    pred = y + 5
    m = evaluation.metrics(y, pred)
    assert m["mae"] == pytest.approx(5) and m["within_10"] == 1
    ci = evaluation.bootstrap_ci(y, y + np.linspace(-8, 8, len(y)), groups, n_boot=300)
    assert ci["mae"][0] <= 4 <= ci["mae"][1]


def test_conformal_interval_reaches_its_coverage():
    rng = np.random.default_rng(1)
    calib, fresh = rng.normal(0, 5, 2000), rng.normal(0, 5, 2000)
    half = evaluation.conformal_halfwidth(calib, 0.9)
    assert np.mean(np.abs(fresh) <= half) == pytest.approx(0.9, abs=0.03)


def test_proxy_corpus_locks_whole_organisations(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "PROXY_DIR", tmp_path / "sites")
    _, rows = proxy.generate(n_orgs=20, n_locked=10, seed=3)
    df = pd.DataFrame(rows)
    locked = df[df["split"] == "locked_test"]
    assert len(locked) == 10
    assert not set(locked["org_id"]) & set(df[df["split"] == "train"]["org_id"])
    assert df["score"].between(config.TARGET_MIN, config.TARGET_MAX).all()
    assert (tmp_path / "sites" / rows[0]["dossier_id"] / "contact.html").exists()


def test_training_corpus_has_no_locked_dossier():
    train_path = config.CORPUS_DIR / "train.csv"
    locked_path = config.LOCKED_DIR / "locked_test.csv"
    if not train_path.exists():
        pytest.skip("corpus not built")
    train, locked = pd.read_csv(train_path), pd.read_csv(locked_path)
    assert not set(train["org_id"]) & set(locked["org_id"])
    assert (train["split"] == "train").all()


def test_locked_set_cannot_be_reused_silently(tmp_path, monkeypatch):
    from predictlabel.training import final_eval

    log = tmp_path / "access_log.csv"
    log.write_text("timestamp,user,model_version,forced\n2026-01-01,someone,v1,False\n")
    monkeypatch.setattr(final_eval, "ACCESS_LOG", log)
    with pytest.raises(final_eval.LockedSetError):
        final_eval.run(force=False)
