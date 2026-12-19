"""Synthetic augmentation that can only ever touch training folds.

The wrapper augments inside fit(), so cross-validation and the final evaluation
predict on untouched real rows by construction.
"""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, clone
from sklearn.neighbors import NearestNeighbors


def interpolate(X, y, ratio=0.5, k=5, seed=0):
    """SMOTE-style regression augmentation: new rows between a row and one of its neighbours."""
    rng = np.random.default_rng(seed)
    n_new = int(len(X) * ratio)
    if n_new == 0 or len(X) <= k:
        return X.iloc[:0], y.iloc[:0]
    values = X.to_numpy(dtype=float)
    scale = values.std(axis=0) + 1e-9
    _, neighbours = NearestNeighbors(n_neighbors=k + 1).fit(values / scale).kneighbors(values / scale)
    base = rng.integers(0, len(X), n_new)
    partner = neighbours[base, rng.integers(1, k + 1, n_new)]
    lam = rng.random((n_new, 1))
    new_X = values[base] + lam * (values[partner] - values[base])
    new_y = y.to_numpy()[base] + lam[:, 0] * (y.to_numpy()[partner] - y.to_numpy()[base])
    return pd.DataFrame(new_X, columns=X.columns), pd.Series(new_y, name=y.name)


class AugmentedRegressor(BaseEstimator, RegressorMixin):
    def __init__(self, estimator, ratio=0.5, seed=0):
        self.estimator = estimator
        self.ratio = ratio
        self.seed = seed

    def fit(self, X, y):
        extra_X, extra_y = interpolate(X, y, self.ratio, seed=self.seed)
        self.n_real_ = len(X)
        self.n_synthetic_ = len(extra_X)
        self.estimator_ = clone(self.estimator).fit(
            pd.concat([X, extra_X], ignore_index=True), pd.concat([y, extra_y], ignore_index=True)
        )
        return self

    def predict(self, X):
        return self.estimator_.predict(X)
