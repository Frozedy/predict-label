# D2.2 Model evaluation report

Model version `20261220-004928` trained on 181 dossiers from 61 organisations (corpus source: **proxy**, hash `06fc32bff044058b`).

> These numbers come from the proxy corpus (simulated scores). They validate the pipeline,
> not the accuracy on real UGE dossiers.

## Cross-validation results

Grouped 5-fold CV by organisation, averaged over seeds [1, 2, 3] (different from the tuning seed). 95% CI from an organisation-level bootstrap.

| Model | MAE | 95% CI | RMSE | Median AE | Within 10 pts | Train MAE |
|---|---|---|---|---|---|---|
| mean_baseline | 20.53 | 18.19 to 22.84 | 23.34 | 20.23 | 20% | 20.28 |
| ridge **(selected)** | 5.51 | 4.76 to 6.32 | 7.30 | 4.22 | 87% | 4.59 |
| random_forest | 6.61 | 5.69 to 7.53 | 8.61 | 5.55 | 81% | 2.33 |
| xgboost | 6.01 | 5.16 to 6.87 | 7.99 | 4.64 | 82% | 3.05 |
| lightgbm | 6.22 | 5.35 to 7.05 | 8.24 | 4.97 | 83% | 3.75 |
| xgboost+augmentation | 5.90 | 5.06 to 6.76 | 7.85 | 4.51 | 84% | 3.28 |

Prediction interval: score ± 11.1 points (90% target coverage, conformal on out-of-fold residuals).

## Tuned hyperparameters

- **random_forest** (tuning CV MAE 6.74): `{"n_estimators": 300, "max_depth": 12, "min_samples_leaf": 1, "max_features": 0.31058907156510435}`
- **xgboost** (tuning CV MAE 5.95): `{"n_estimators": 600, "max_depth": 2, "learning_rate": 0.02097132300901982, "subsample": 0.6773003738360144, "colsample_bytree": 0.5229099341194805, "reg_lambda": 0.009141321024749311, "min_child_weight": 10}`
- **lightgbm** (tuning CV MAE 6.08): `{"n_estimators": 400, "num_leaves": 5, "learning_rate": 0.01698944985417792, "min_child_samples": 18, "subsample": 0.6800384619317188, "colsample_bytree": 0.5864247413294748, "reg_lambda": 0.07323820741721943}`

## Feature importance (mean |SHAP|, top 15)

| Feature | Mean |SHAP| |
|---|---|
| generic_link_ratio | 2.66 |
| has_lang | 2.19 |
| landmarks | 2.08 |
| reflow_overflow | 2.07 |
| has_title | 1.99 |
| focus_visible_ratio | 1.79 |
| axe_serious | 1.68 |
| duplicate_ids | 1.51 |
| positive_tabindex | 1.47 |
| skip_link | 1.38 |
| img_alt_generic_ratio | 1.31 |
| input_label_ratio | 1.26 |
| table_header_ratio | 1.25 |
| axe_critical | 1.21 |
| heading_skips | 1.17 |

## Importance aggregated by WCAG criterion

| Criterion | Name | Mean |SHAP| |
|---|---|---|
| 2.4.4 | Link Purpose (In Context) | 2.66 |
| 3.1.1 | Language of Page | 2.27 |
| 1.3.1 | Info and Relationships | 2.21 |
| 1.4.10 | Reflow | 2.07 |
| 2.4.1 | Bypass Blocks | 2.06 |
| 2.4.2 | Page Titled | 2.04 |
| 1.4.3 | Contrast (Minimum) | 1.86 |
| 1.1.1 | Non-text Content | 1.83 |
| 2.4.7 | Focus Visible | 1.79 |
| 4.1.1 | Parsing | 1.51 |
| 2.4.3 | Focus Order | 1.47 |
| 4.1.2 | Name, Role, Value | 0.86 |
| 2.1.2 | No Keyboard Trap | 0.63 |
| 2.4.6 | Headings and Labels | 0.59 |
| 3.3.2 | Labels or Instructions | 0.42 |
| 2.1.1 | Keyboard | 0.04 |

## Limits

- About 180 training rows: CV estimates move by roughly ±1 point between seeds, see the CI column.
- Hyperparameters were tuned on the same pool (different fold seed), so CV is slightly optimistic.
- Criteria that need human judgement (captions, reading order, error messages) are not measured; their effect stays in the residual error.
- Dossiers without an archived snapshot are crawled in their current state (drift); see the validation report.
