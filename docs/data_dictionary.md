# Data dictionary (D1.1)

Files: `data/corpus/train.csv` (training pool), `data/locked/locked_test.csv` (locked test set, same columns),
`data/corpus/metadata.json` (source, date, counts, file hashes, target definition). One row per dossier.
Feature values are averages over the sampled pages unless stated otherwise.

## Dossier columns

| Column | Description |
|---|---|
| dossier_id | dossier identifier |
| org_id | pseudonymised organisation (ORG-000…); used for grouped splits |
| dossier_date | date the dossier was filed |
| service_type | info, form or transactional |
| snapshot_available | 1 if features come from an archived snapshot of the site at labelling time, 0 if from today's site |
| split | train or locked_test |
| true_blockers | reference blocking criteria (proxy corpus only; for real data, the commission's findings) |
| score | target: conformity score 0-100 (proxy: simulated, not a commission score) |
| axe_by_criterion | JSON: failing axe nodes per `impact|criterion`; used to explain, not as a model input |

## Features

| Feature | Family | Meaning | WCAG |
|---|---|---|---|
| img_alt_missing_ratio | static | share of images without an alt attribute | 1.1.1 |
| img_alt_generic_ratio | static | share of images whose alt is generic ("image", a file name…) | 1.1.1 |
| input_label_ratio | static | share of form fields with a label, aria-label or aria-labelledby | 1.3.1, 3.3.2, 4.1.2 |
| heading_skips | static | jumps in heading levels (e.g. h2 → h5), or not starting with h1 | 1.3.1, 2.4.6 |
| single_h1 | static | page has exactly one h1 | 1.3.1, 2.4.6 |
| has_lang | static | html element has a lang attribute | 3.1.1 |
| has_title | static | page has a non-empty title | 2.4.2 |
| landmarks | static | number of header/nav/main/footer/aside or landmark roles | 1.3.1, 2.4.1 |
| duplicate_ids | static | number of repeated id values | 4.1.1 |
| positive_tabindex | static | elements with tabindex > 0 | 2.4.3 |
| generic_link_ratio | static | share of links named "cliquez ici", "en savoir plus"… | 2.4.4 |
| empty_link_ratio | static | share of links with no accessible name | 2.4.4, 4.1.2 |
| unnamed_button_ratio | static | share of buttons with no accessible name | 4.1.2 |
| aria_usage_ratio | static | share of interactive elements with aria-* attributes | 4.1.2 |
| table_header_ratio | static | share of tables with th cells | 1.3.1 |
| iframe_untitled_ratio | static | share of iframes without a title | 4.1.2 |
| skip_link | static | first link jumps to an anchor in the page | 2.4.1 |
| axe_critical / serious / moderate / minor | dynamic | failing nodes per axe-core impact level (WCAG 2.0/2.1 A and AA rules) | per axe tags |
| contrast_fail_ratio | dynamic | text elements failing contrast / text elements | 1.4.3 |
| focus_visible_ratio | dynamic | share of Tab stops with a visible focus indicator | 2.4.7 |
| tab_coverage | dynamic | share of focusable elements reached with Tab | 2.1.1 |
| keyboard_trap | dynamic | focus stays stuck on one element (max over pages) | 2.1.2 |
| reflow_overflow | dynamic | horizontal scroll at 320 px width (max over pages) | 1.4.10 |
| load_time_ms | dynamic | time to the load event (reported only, not a model input) | none |
| page_weight_kb | dynamic | transferred bytes (reported only, not a model input) | none |
| third_party_scripts | contextual | scripts loaded from other domains | none |
| pages_sampled | contextual | number of pages analysed | none |
| framework | contextual | detected stack: none, wordpress, drupal, react, angular, vue (one-hot in the model) | none |

## Encodage pour le modèle

Les comptages sans borne (`heading_skips`, `landmarks`, `duplicate_ids`, `positive_tabindex`, `axe_*`,
`third_party_scripts`) sont transformés en `log1p` avant d'entrer dans le modèle (`features/schema.py`), car les vrais
sites ont des comptages bien plus élevés que les sites d'entraînement. Les plages enregistrées dans le modèle
(`feature_ranges`) sont donc dans cette échelle. Les liens et textes alternatifs génériques sont reconnus en français,
anglais et arabe.
