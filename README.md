# wcag-predict-label

**Predictive estimator of WCAG 2.1 conformity for Tunisian public digital services.**

> Project code: CAD-eAcc-A2 · Axis A, WCAG audit and labelling (National Digital Accessibility Strategy) · Partner: UGE (Electronic Governance Unit, Presidency of the Government)

Predict-Label analyses a website or web application under development, predicts its probable WCAG 2.1 conformity score (0 to 100), and lists the 5 WCAG criteria most likely to block a labelling application. It helps digital teams in public bodies fix major defects **before** they submit a labelling dossier, which reduces review rounds for both applicants and the UGE.

> **Decision aid, not a verdict.** Predict-Label does not replace the national labelling commission. Scores are estimates with an uncertainty range.

## Why

Labelling dossiers are often submitted while sites still have major conformity defects. The result is long reviews and costly back-and-forth. No tool currently lets a team estimate its likely score ahead of time.

## Objectives

| # | Objective | Target |
|---|-----------|--------|
| O1 | Predict the final conformity score | MAE ≤ 10 points on the test set |
| O2 | Rank the 5 most likely blocking WCAG criteria per site | SHAP-based, mapped to success criteria |
| O3 | URL-in, report-out web interface | Report in under 3 minutes |
| O4 | Validate on 30 real UGE dossiers and document limits | Held-out test set |

## How it works

```mermaid
flowchart LR
  U[Project manager] -->|URL| W[Web UI]
  W --> API[API + job queue]
  API --> X1[Static analysis<br/>HTML / CSS / JS]
  API --> X2[Dynamic analysis<br/>headless browser]
  X2 -.contrast.-> A1[IA-Audit-Auto<br/>CAD-eAcc-A1]
  X1 --> F[Feature vector]
  X2 --> F
  A1 --> F
  F --> M[Score model]
  M --> S[SHAP explainer]
  S --> R[Report builder<br/>web + PDF]
  R --> W
  H[(UGE dossiers<br/>anonymised)] --> T[Training pipeline]
  T --> M
```

1. **Feature extraction.** Static analysis of the source (ARIA ratio, heading structure, alt text, form labels) plus dynamic analysis in a headless browser (contrast, keyboard behaviour, response time), and contextual features (service type, site age, framework).
2. **Supervised model.** Random Forest, XGBoost and LightGBM, compared against simple baselines, tuned with 5-fold cross-validation.
3. **Explainability.** SHAP values identify and rank blocking points per site; features are mapped to WCAG success criteria.
4. **Delivery.** FastAPI backend with a job queue, a light accessible frontend, and a generated PDF report.

The same feature extractor is used for training and for serving, so the model sees identical inputs in both paths.

## Planned tech stack

| Layer | Choice |
|-------|--------|
| Crawling / rendering | Playwright (Chromium), BeautifulSoup + lxml, axe-core |
| ML | scikit-learn, XGBoost, LightGBM, Optuna, SHAP |
| Experiment tracking / data | MLflow, DVC |
| Backend | FastAPI, Redis + RQ (or Celery) |
| Frontend | HTMX or a small React app (must itself meet WCAG AA) |
| Reports | WeasyPrint (tagged PDF) |
| Ops | Docker, docker-compose, pytest, CI |

## Repository layout (proposed)

```
predict-label/
├── data/                 # corpus metadata only; raw UGE dossiers are never committed
├── docs/                 # spec, data agreement notes, evaluation reports
├── notebooks/            # exploration
├── src/predict_label/
│   ├── extraction/       # static + dynamic feature extractors
│   ├── training/         # pipelines, tuning, evaluation
│   ├── explain/          # SHAP, criteria mapping
│   ├── api/              # FastAPI app and jobs
│   └── reporting/        # web and PDF report templates
├── web/                  # frontend
├── tests/
├── docker/
└── README.md
```

## Project phases

| Phase | Focus | Main deliverables |
|-------|-------|-------------------|
| A1 | Corpus collection and preparation | D1.1 structured ML corpus, D1.2 signed UGE data agreement |
| A2 | Predictive model development | D2.1 serialised model (joblib / ONNX), D2.2 ML evaluation report |
| A3 | User interface development | D3.1 web prototype, D3.2 PDF report template |
| A4 | Validation and dissemination | D4.1 validation report, D4.2 scientific article, D4.3 UGE presentation |

## KPIs

| Indicator | Target | Deadline |
|-----------|--------|----------|
| Model MAE on test set | ≤ 10 WCAG points | M24 |
| Annotated training dossiers | ≥ 150 | M18 |
| Time to generate a full report | < 3 minutes | M30 |
| Pilot user satisfaction | ≥ 3.5 / 5 | M32 |


## Getting started

_Not yet implemented.
```

