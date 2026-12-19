"""Model selection and training (A2).

Protocol: baselines first, then RF / XGBoost / LightGBM tuned with Optuna on grouped
5-fold CV. The tuned models are re-evaluated on grouped CV with other seeds so the
reported numbers do not come from the folds used for tuning. The locked test set is
never read here.
"""
import json
import warnings
from datetime import datetime, timezone

import joblib
import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from predictlabel import config
from predictlabel.data.ingest import file_hash
from predictlabel.features import criteria
from predictlabel.features.schema import FEATURES, MODEL_NUMERIC, encode
from predictlabel.training import evaluation
from predictlabel.training.augment import AugmentedRegressor
from predictlabel.training.explain import make_explainer, shap_values

EVAL_SEEDS = [1, 2, 3]
N_TRIALS = 30
# synthetic rows are only worth their risk if they clearly help
MIN_AUGMENTATION_GAIN = 0.25

warnings.filterwarnings("ignore", message="X does not have valid feature names")
optuna.logging.set_verbosity(optuna.logging.WARNING)


def load_corpus(path):
    df = pd.read_csv(path)
    X = pd.DataFrame([encode(row, row["service_type"]) for row in df.to_dict("records")], columns=FEATURES)
    return df, X, df[config.TARGET_COLUMN].astype(float), df["org_id"]


SEARCH_SPACES = {
    "random_forest": lambda t: RandomForestRegressor(
        n_estimators=t.suggest_int("n_estimators", 100, 500, step=100),
        max_depth=t.suggest_int("max_depth", 3, 12),
        min_samples_leaf=t.suggest_int("min_samples_leaf", 1, 10),
        max_features=t.suggest_float("max_features", 0.3, 1.0),
        random_state=config.SEED, n_jobs=-1,
    ),
    "xgboost": lambda t: XGBRegressor(
        n_estimators=t.suggest_int("n_estimators", 100, 600, step=100),
        max_depth=t.suggest_int("max_depth", 2, 6),
        learning_rate=t.suggest_float("learning_rate", 0.01, 0.3, log=True),
        subsample=t.suggest_float("subsample", 0.6, 1.0),
        colsample_bytree=t.suggest_float("colsample_bytree", 0.4, 1.0),
        reg_lambda=t.suggest_float("reg_lambda", 1e-3, 10, log=True),
        min_child_weight=t.suggest_int("min_child_weight", 1, 10),
        random_state=config.SEED, n_jobs=1,
    ),
    "lightgbm": lambda t: lgb.LGBMRegressor(
        n_estimators=t.suggest_int("n_estimators", 100, 600, step=100),
        num_leaves=t.suggest_int("num_leaves", 4, 31),
        learning_rate=t.suggest_float("learning_rate", 0.01, 0.3, log=True),
        min_child_samples=t.suggest_int("min_child_samples", 5, 30),
        subsample=t.suggest_float("subsample", 0.6, 1.0), subsample_freq=1,
        colsample_bytree=t.suggest_float("colsample_bytree", 0.4, 1.0),
        reg_lambda=t.suggest_float("reg_lambda", 1e-3, 10, log=True),
        random_state=config.SEED, verbose=-1, n_jobs=1,
    ),
}


def tune(name, X, y, groups):
    def objective(trial):
        pred = evaluation.oof_predict(lambda: SEARCH_SPACES[name](trial), X, y, groups, seed=config.SEED)
        return evaluation.metrics(y, pred)["mae"]

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=config.SEED))
    study.optimize(objective, n_trials=N_TRIALS)
    return study.best_params, study.best_value


def builder_from_params(name, params):
    return lambda: SEARCH_SPACES[name](optuna.trial.FixedTrial(params))


def assess(build, X, y, groups):
    preds = np.array([evaluation.oof_predict(build, X, y, groups, seed=s) for s in EVAL_SEEDS])
    per_seed = [evaluation.metrics(y, p)["mae"] for p in preds]
    mean_pred = preds.mean(axis=0)
    train_fit = build().fit(X, y)
    train_mae = evaluation.metrics(y, np.clip(train_fit.predict(X), config.TARGET_MIN, config.TARGET_MAX))["mae"]
    return {
        "cv": evaluation.metrics(y, mean_pred),
        "cv_mae_per_seed": per_seed,
        "ci95": evaluation.bootstrap_ci(y, mean_pred, groups),
        "train_mae": train_mae,
        "residuals": (y.to_numpy()[None, :] - preds).ravel(),
    }


def run(log=print):
    train_path = config.CORPUS_DIR / "train.csv"
    df, X, y, groups = load_corpus(train_path)
    log(f"Training pool: {len(df)} dossiers, {groups.nunique()} organisations, {len(FEATURES)} features")
    constant = [c for c in FEATURES if X[c].nunique() <= 1]
    if constant:
        log(f"Warning: constant features (check the extractor or the corpus): {', '.join(constant)}")

    candidates = {
        "mean_baseline": lambda: DummyRegressor(strategy="mean"),
        "ridge": lambda: make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 30))),
    }
    tuning = {}
    for name in SEARCH_SPACES:
        log(f"Tuning {name} ({N_TRIALS} Optuna trials)...")
        params, best = tune(name, X, y, groups)
        tuning[name] = {"params": params, "tuning_cv_mae": best}
        candidates[name] = builder_from_params(name, params)

    results = {}
    for name, build in candidates.items():
        results[name] = assess(build, X, y, groups)
        log(f"  {name:<16} CV MAE {results[name]['cv']['mae']:.2f}  train MAE {results[name]['train_mae']:.2f}")

    best_tree = min(SEARCH_SPACES, key=lambda n: results[n]["cv"]["mae"])
    augmented = f"{best_tree}+augmentation"
    base_build = candidates[best_tree]
    candidates[augmented] = lambda: AugmentedRegressor(base_build(), ratio=0.5, seed=config.SEED)
    results[augmented] = assess(candidates[augmented], X, y, groups)
    log(f"  {augmented:<16} CV MAE {results[augmented]['cv']['mae']:.2f}")

    selected = min((n for n in results if n != augmented), key=lambda n: results[n]["cv"]["mae"])
    gain = results[selected]["cv"]["mae"] - results[augmented]["cv"]["mae"]
    if selected == best_tree and gain >= MIN_AUGMENTATION_GAIN:
        selected = augmented
    log(f"Selected: {selected} (augmentation gain {gain:.2f} MAE)")

    final = candidates[selected]().fit(X, y)
    model = final.estimator_ if isinstance(final, AugmentedRegressor) else final
    halfwidth = evaluation.conformal_halfwidth(results[selected]["residuals"])
    background = X.sample(min(50, len(X)), random_state=config.SEED)
    explainer = make_explainer(model, background)
    sv = shap_values(explainer, X)

    sv = sv.astype(float)
    importance = pd.Series(np.abs(sv).mean(axis=0), index=FEATURES).sort_values(ascending=False)
    mapping = criteria.load_map()
    by_criterion = {}
    for row_sv, axe in zip(sv, df["axe_by_criterion"]):
        for sc, v in criteria.criteria_contributions(row_sv, FEATURES, json.loads(axe), mapping).items():
            by_criterion[sc] = by_criterion.get(sc, 0.0) + float(abs(v)) / len(df)

    config.MODELS_DIR.mkdir(exist_ok=True)
    version = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    bundle = {
        "model": model,
        "model_name": selected,
        "version": version,
        "features": FEATURES,
        "feature_ranges": {f: [float(X[f].min()), float(X[f].max())] for f in MODEL_NUMERIC},
        "interval_halfwidth": halfwidth,
        "interval_coverage": config.INTERVAL_COVERAGE,
        "background": background,
        "target": {"column": config.TARGET_COLUMN, "min": config.TARGET_MIN, "max": config.TARGET_MAX},
        "train_sha256": file_hash(train_path),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    summary = {
        "version": version,
        "selected": selected,
        "n_train": len(df),
        "n_orgs": int(groups.nunique()),
        "interval_halfwidth": halfwidth,
        "constant_features": constant,
        "tuning": {n: {"params": {k: (v.item() if hasattr(v, "item") else v) for k, v in t["params"].items()},
                       "tuning_cv_mae": float(t["tuning_cv_mae"])} for n, t in tuning.items()},
        "results": {n: {k: v for k, v in r.items() if k != "residuals"} for n, r in results.items()},
        "feature_importance": importance.round(3).to_dict(),
        "criteria_importance": dict(sorted(by_criterion.items(), key=lambda kv: -kv[1])),
    }
    (config.MODELS_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_report(summary)
    joblib.dump(bundle, config.MODELS_DIR / "model.joblib")
    return summary


def write_report(s):
    meta = json.loads((config.CORPUS_DIR / "metadata.json").read_text(encoding="utf-8"))
    lines = [
        "# D2.2 Model evaluation report",
        "",
        f"Model version `{s['version']}` trained on {s['n_train']} dossiers from {s['n_orgs']} organisations "
        f"(corpus source: **{meta['source']}**, hash `{meta['train_sha256']}`).",
        "",
    ]
    if meta["is_proxy"]:
        lines += ["> These numbers come from the proxy corpus (simulated scores). They validate the pipeline,",
                  "> not the accuracy on real UGE dossiers.", ""]
    lines += [
        "## Cross-validation results",
        "",
        f"Grouped 5-fold CV by organisation, averaged over seeds {EVAL_SEEDS} (different from the tuning seed). "
        "95% CI from an organisation-level bootstrap.",
        "",
        "| Model | MAE | 95% CI | RMSE | Median AE | Within 10 pts | Train MAE |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, r in s["results"].items():
        cv, ci = r["cv"], r["ci95"]["mae"]
        mark = " **(selected)**" if name == s["selected"] else ""
        lines.append(f"| {name}{mark} | {cv['mae']:.2f} | {ci[0]:.2f} to {ci[1]:.2f} | {cv['rmse']:.2f} | "
                     f"{cv['median_ae']:.2f} | {cv['within_10']:.0%} | {r['train_mae']:.2f} |")
    lines += [
        "",
        f"Prediction interval: score ± {s['interval_halfwidth']:.1f} points "
        f"({config.INTERVAL_COVERAGE:.0%} target coverage, conformal on out-of-fold residuals).",
        "",
        "## Tuned hyperparameters",
        "",
    ]
    for name, t in s["tuning"].items():
        lines.append(f"- **{name}** (tuning CV MAE {t['tuning_cv_mae']:.2f}): `{json.dumps(t['params'])}`")
    lines += ["", "## Feature importance (mean |SHAP|, top 15)", "", "| Feature | Mean |SHAP| |", "|---|---|"]
    for f, v in list(s["feature_importance"].items())[:15]:
        lines.append(f"| {f} | {v:.2f} |")
    lines += ["", "## Importance aggregated by WCAG criterion", "", "| Criterion | Name | Mean |SHAP| |", "|---|---|---|"]
    for sc, v in s["criteria_importance"].items():
        lines.append(f"| {sc} | {criteria.CRITERIA_NAMES.get(sc, '')} | {v:.2f} |")
    lines += [
        "",
        "## Limits",
        "",
        "- About 180 training rows: CV estimates move by roughly ±1 point between seeds, see the CI column.",
        "- Hyperparameters were tuned on the same pool (different fold seed), so CV is slightly optimistic.",
        "- Criteria that need human judgement (captions, reading order, error messages) are not measured; "
        "their effect stays in the residual error.",
        "- Dossiers without an archived snapshot are crawled in their current state (drift); see the validation report.",
        "",
    ]
    config.DOCS_DIR.mkdir(exist_ok=True)
    (config.DOCS_DIR / "evaluation_report.md").write_text("\n".join(lines), encoding="utf-8")
