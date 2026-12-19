# D2.2 Model evaluation report

Model version `20261030-131503` trained on 181 dossiers from 61 organisations (corpus source: **proxy**, hash `06fc32bff044058b`).

> These numbers come from the proxy corpus (simulated scores). They validate the pipeline,
> not the accuracy on real UGE dossiers.

## Cross-validation results

Grouped 5-fold CV by organisation, averaged over seeds [1, 2, 3] (different from the tuning seed). 95% CI from an organisation-level bootstrap.

| Model | MAE | 95% CI | RMSE | Median AE | Within 10 pts | Train MAE |
|---|---|---|---|---|---|---|
| mean_baseline | 20.53 | 18.19 to 22.84 | 23.34 | 20.23 | 20% | 20.28 |
| ridge **(selected)** | 5.74 | 4.96 to 6.60 | 7.59 | 4.58 | 85% | 4.76 |
| random_forest | 6.64 | 5.71 to 7.56 | 8.68 | 5.58 | 80% | 2.29 |
| xgboost | 5.95 | 5.11 to 6.80 | 8.05 | 4.42 | 80% | 3.18 |
| lightgbm | 6.21 | 5.34 to 7.05 | 8.24 | 4.97 | 83% | 3.75 |
| xgboost+augmentation | 5.80 | 4.97 to 6.64 | 7.79 | 4.61 | 83% | 3.41 |

Prediction interval: score ± 12.0 points (90% target coverage, conformal on out-of-fold residuals).

## Tuned hyperparameters

- **random_forest** (tuning CV MAE 6.71): `{"n_estimators": 300, "max_depth": 12, "min_samples_leaf": 1, "max_features": 0.34181076484193307}`
- **xgboost** (tuning CV MAE 5.92): `{"n_estimators": 400, "max_depth": 2, "learning_rate": 0.027274263124009643, "subsample": 0.638615727339789, "colsample_bytree": 0.5154231324522217, "reg_lambda": 1.160575542009002, "min_child_weight": 7}`
- **lightgbm** (tuning CV MAE 6.08): `{"n_estimators": 400, "num_leaves": 5, "learning_rate": 0.016989449854177906, "min_child_samples": 18, "subsample": 0.6800384619317188, "colsample_bytree": 0.5864247413294748, "reg_lambda": 0.0732382074172194}`

## Feature importance (mean |SHAP|, top 15)

| Feature | Mean |SHAP| |
|---|---|
| generic_link_ratio | 2.84 |
| has_lang | 2.01 |
| has_title | 1.96 |
| landmarks | 1.91 |
| reflow_overflow | 1.89 |
| focus_visible_ratio | 1.85 |
| positive_tabindex | 1.61 |
| img_alt_generic_ratio | 1.56 |
| heading_skips | 1.51 |
| input_label_ratio | 1.33 |
| duplicate_ids | 1.33 |
| table_header_ratio | 1.31 |
| skip_link | 1.26 |
| axe_serious | 1.25 |
| img_alt_missing_ratio | 1.05 |

## Importance aggregated by WCAG criterion

| Criterion | Name | Mean |SHAP| |
|---|---|---|
| 2.4.4 | Link Purpose (In Context) | 2.84 |
| 1.3.1 | Info and Relationships | 2.29 |
| 1.1.1 | Non-text Content | 2.08 |
| 3.1.1 | Language of Page | 2.06 |
| 2.4.2 | Page Titled | 1.99 |
| 1.4.3 | Contrast (Minimum) | 1.93 |
| 1.4.10 | Reflow | 1.89 |
| 2.4.1 | Bypass Blocks | 1.89 |
| 2.4.7 | Focus Visible | 1.85 |
| 2.4.3 | Focus Order | 1.61 |
| 4.1.1 | Parsing | 1.33 |
| 4.1.2 | Name, Role, Value | 0.94 |
| 2.4.6 | Headings and Labels | 0.76 |
| 2.1.2 | No Keyboard Trap | 0.73 |
| 3.3.2 | Labels or Instructions | 0.44 |
| 2.1.1 | Keyboard | 0.03 |

## Limits

- About 180 training rows: CV estimates move by roughly ±1 point between seeds, see the CI column.
- Hyperparameters were tuned on the same pool (different fold seed), so CV is slightly optimistic.
- Criteria that need human judgement (captions, reading order, error messages) are not measured; their effect stays in the residual error.
- Dossiers without an archived snapshot are crawled in their current state (drift); see the validation report.
