import joblib
import numpy as np
import pandas as pd

from predictlabel import config
from predictlabel.features import criteria
from predictlabel.features.schema import encode
from predictlabel.training.explain import make_explainer, shap_values


class Predictor:
    def __init__(self, path=config.MODELS_DIR / "model.joblib"):
        self.bundle = joblib.load(path)
        self.model = self.bundle["model"]
        self.features = self.bundle["features"]
        self.ranges = self.bundle["feature_ranges"]
        self.explainer = make_explainer(self.model, self.bundle["background"])
        self.mapping = criteria.load_map()

    @property
    def version(self):
        return self.bundle["version"]

    def clip(self, X):
        """Keep every value inside the range seen in training, so the model never extrapolates."""
        outside = []
        for name, (low, high) in self.ranges.items():
            value = X.at[0, name]
            if value < low or value > high:
                outside.append(name)
                X.at[0, name] = min(max(value, low), high)
        return X, outside

    def score_only(self, raw_features, service_type="unknown"):
        """Predicted score without explanation (used by the what-if simulator)."""
        X = pd.DataFrame([encode(raw_features, service_type)], columns=self.features)
        X, _ = self.clip(X)
        lo_bound, hi_bound = self.bundle["target"]["min"], self.bundle["target"]["max"]
        return float(np.clip(self.model.predict(X)[0], lo_bound, hi_bound))

    def predict(self, raw_features, axe_by_criterion, service_type="unknown"):
        X = pd.DataFrame([encode(raw_features, service_type)], columns=self.features)
        X, outside = self.clip(X)
        lo_bound, hi_bound = self.bundle["target"]["min"], self.bundle["target"]["max"]
        score = float(np.clip(self.model.predict(X)[0], lo_bound, hi_bound))
        half = self.bundle["interval_halfwidth"]
        contributions = criteria.criteria_contributions(
            shap_values(self.explainer, X)[0], self.features, axe_by_criterion, self.mapping
        )
        return {
            "score": round(score, 1),
            "interval": [round(max(score - half, lo_bound), 1), round(min(score + half, hi_bound), 1)],
            "interval_coverage": self.bundle["interval_coverage"],
            "top_blockers": criteria.top_blockers(contributions),
            "out_of_range": outside,
            "model_version": self.version,
            "model_name": self.bundle["model_name"],
        }
