# D2.2 Model evaluation report

Model version `20261219-174209` trained on 187 dossiers from 60 organisations (corpus source: **proxy**, hash `f5ff8b1b80a821a5`).

> These numbers come from the proxy corpus (simulated scores). They validate the pipeline,
> not the accuracy on real UGE dossiers.

## Cross-validation results

Grouped 5-fold CV by organisation, averaged over seeds [1, 2, 3] (different from the tuning seed). 95% CI from an organisation-level bootstrap.

| Model | MAE | 95% CI | RMSE | Median AE | Within 10 pts | Train MAE |
|---|---|---|---|---|---|---|
| mean_baseline | 15.07 | 13.03 to 17.00 | 18.04 | 14.35 | 37% | 14.95 |
| ridge **(selected)** | 6.49 | 5.74 to 7.29 | 8.05 | 5.16 | 78% | 5.45 |
| random_forest | 8.10 | 7.13 to 9.15 | 10.24 | 6.75 | 67% | 3.00 |
| xgboost | 7.20 | 6.41 to 8.00 | 8.78 | 6.01 | 75% | 3.57 |
| lightgbm | 7.31 | 6.45 to 8.18 | 9.07 | 6.57 | 74% | 1.74 |
| xgboost+augmentation | 7.11 | 6.38 to 7.87 | 8.67 | 5.98 | 74% | 3.78 |

Prediction interval: score ± 13.5 points (90% target coverage, conformal on out-of-fold residuals).

## Tuned hyperparameters

- **random_forest** (tuning CV MAE 8.44): `{"n_estimators": 400, "max_depth": 10, "min_samples_leaf": 1, "max_features": 0.3026413175366945}`
- **xgboost** (tuning CV MAE 7.30): `{"n_estimators": 500, "max_depth": 2, "learning_rate": 0.02342535928214272, "subsample": 0.7232246983196009, "colsample_bytree": 0.42800514133890566, "reg_lambda": 0.40573128139248615, "min_child_weight": 8}`
- **lightgbm** (tuning CV MAE 7.50): `{"n_estimators": 200, "num_leaves": 12, "learning_rate": 0.03315873525565094, "min_child_samples": 5, "subsample": 0.7603373437298973, "colsample_bytree": 0.4262743919438205, "reg_lambda": 0.5597664636946414}`

## Feature importance (mean |SHAP|, top 15)

| Feature | Mean |SHAP| |
|---|---|
| duplicate_ids | 2.58 |
| img_alt_missing_ratio | 2.33 |
| focus_visible_ratio | 1.95 |
| unnamed_button_ratio | 1.68 |
| img_alt_generic_ratio | 1.62 |
| generic_link_ratio | 1.57 |
| table_header_ratio | 1.56 |
| landmarks | 1.54 |
| input_label_ratio | 1.39 |
| has_lang | 1.39 |
| skip_link | 1.28 |
| reflow_overflow | 1.23 |
| positive_tabindex | 1.21 |
| axe_serious | 1.19 |
| contrast_fail_ratio | 1.06 |

## Importance aggregated by WCAG criterion

| Criterion | Name | Mean |SHAP| |
|---|---|---|
| 1.1.1 | Non-text Content | 2.79 |
| 4.1.1 | Parsing | 2.58 |
| 4.1.2 | Name, Role, Value | 2.28 |
| 2.4.7 | Focus Visible | 1.95 |
| 1.3.1 | Info and Relationships | 1.93 |
| 2.4.4 | Link Purpose (In Context) | 1.92 |
| 1.4.3 | Contrast (Minimum) | 1.43 |
| 3.1.1 | Language of Page | 1.34 |
| 2.4.1 | Bypass Blocks | 1.27 |
| 1.4.10 | Reflow | 1.23 |
| 2.4.3 | Focus Order | 1.20 |
| 2.1.2 | No Keyboard Trap | 1.02 |
| 2.4.6 | Headings and Labels | 0.82 |
| 2.4.2 | Page Titled | 0.70 |
| 3.3.2 | Labels or Instructions | 0.46 |
| 2.1.1 | Keyboard | 0.07 |

## Limits

- About 180 training rows: CV estimates move by roughly ±1 point between seeds, see the CI column.
- Hyperparameters were tuned on the same pool (different fold seed), so CV is slightly optimistic.
- Criteria that need human judgement (captions, reading order, error messages) are not measured; their effect stays in the residual error.
- Dossiers without an archived snapshot are crawled in their current state (drift); see the validation report.
