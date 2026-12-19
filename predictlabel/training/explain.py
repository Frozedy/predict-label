import numpy as np
import shap

TREE_TYPES = ("RandomForestRegressor", "XGBRegressor", "LGBMRegressor")


def make_explainer(model, background):
    if type(model).__name__ in TREE_TYPES:
        return shap.TreeExplainer(model)
    return shap.Explainer(model.predict, background)


def shap_values(explainer, X):
    values = explainer(X).values if not isinstance(explainer, shap.TreeExplainer) else explainer.shap_values(X)
    return np.asarray(values)
