# D4.1 Final validation report

One-shot evaluation of model `20261219-174209` (ridge) on the 30 locked test dossiers (10 organisations never seen in training).

> Run on the proxy corpus. The protocol is final; the numbers must be re-run on the 30 real UGE dossiers.

| Indicator | Value | 95% CI |
|---|---|---|
| MAE (target ≤ 10, met) | 7.71 | 5.80 to 10.07 |
| RMSE | 9.67 | 7.17 to 12.57 |
| Median absolute error | 6.45 | 3.80 to 10.80 |
| Within 10 points | 63% | 44% to 79% |
| Interval coverage (target 90%) | 87% | |
| Top-5 blocker overlap with reference findings | 62% | |
| Agreement on the 80/100 threshold | 87% | |

## Drift sensitivity

MAE with an archived snapshot: 7.44 (22 dossiers); without snapshot (site crawled today): 8.45 (8 dossiers).

## Second review round

The tool flags 80% of the dossiers as below 80/100 (true share: 73%). These are the dossiers a team would rework before filing; the real effect on review rounds can only be measured with UGE after deployment.
