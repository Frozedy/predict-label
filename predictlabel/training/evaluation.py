import numpy as np
from sklearn.model_selection import GroupKFold

from predictlabel import config


def metrics(y, pred):
    err = np.abs(np.asarray(y) - np.asarray(pred))
    return {
        "mae": float(err.mean()),
        "rmse": float(np.sqrt((err ** 2).mean())),
        "median_ae": float(np.median(err)),
        "within_10": float((err <= 10).mean()),
    }


def bootstrap_ci(y, pred, groups, n_boot=2000, seed=config.SEED):
    """95% CI of each metric, resampling whole organisations."""
    y, pred, groups = map(np.asarray, (y, pred, groups))
    rng = np.random.default_rng(seed)
    orgs = np.unique(groups)
    index = {g: np.flatnonzero(groups == g) for g in orgs}
    samples = []
    for _ in range(n_boot):
        picked = np.concatenate([index[g] for g in rng.choice(orgs, size=len(orgs))])
        samples.append(metrics(y[picked], pred[picked]))
    return {k: [float(np.percentile([s[k] for s in samples], 2.5)),
                float(np.percentile([s[k] for s in samples], 97.5))] for k in samples[0]}


def grouped_folds(groups, n_splits=5, seed=config.SEED):
    return list(GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed).split(np.zeros(len(groups)), groups=groups))


def oof_predict(build_model, X, y, groups, seed):
    pred = np.zeros(len(y))
    for train_idx, test_idx in grouped_folds(groups, seed=seed):
        model = build_model()
        model.fit(X.iloc[train_idx], y.iloc[train_idx])
        pred[test_idx] = model.predict(X.iloc[test_idx])
    return np.clip(pred, config.TARGET_MIN, config.TARGET_MAX)


def conformal_halfwidth(residuals, coverage=config.INTERVAL_COVERAGE):
    r = np.sort(np.abs(residuals))
    n = len(r)
    k = min(int(np.ceil((n + 1) * coverage)) - 1, n - 1)
    return float(r[k])
