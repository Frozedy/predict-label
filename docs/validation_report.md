# D4.1 Final validation report

One-shot evaluation of model `20261030-131503` (ridge) on the 30 locked test dossiers (9 organisations never seen in training).

> Run on the proxy corpus. The protocol is final; the numbers must be re-run on the 30 real UGE dossiers.

| Indicator | Value | 95% CI |
|---|---|---|
| MAE (target ≤ 10, met) | 4.04 | 3.01 to 5.11 |
| RMSE | 4.98 | 3.87 to 5.93 |
| Median absolute error | 3.70 | 1.90 to 5.20 |
| Within 10 points | 97% | 90% to 100% |
| Interval coverage (target 90%) | 100% | |
| Top-5 blocker overlap with reference findings | 52% | |
| Agreement on the 80/100 threshold | 83% | |

## Drift sensitivity

MAE with an archived snapshot: 3.74 (22 dossiers); without snapshot (site crawled today): 4.89 (8 dossiers).

## Second review round

The tool flags 77% of the dossiers as below 80/100 (true share: 67%). These are the dossiers a team would rework before filing; the real effect on review rounds can only be measured with UGE after deployment.
