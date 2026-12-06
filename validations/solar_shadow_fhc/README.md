# FHC Solar Shadow / Electrical-Response Validation

This folder contains a reproducible benchmark for the public FHC Twin-Plant Photovoltaic Anomaly Detection Dataset and separates electrical validation from geometric-shadow validation.

## What this validation can prove

The FHC release contains 30-second DC current/voltage for four single-module strings, irradiance, ambient temperature, wind data and timestamp-level anomaly labels. The physically induced labels are:

- 0: normal
- 1: partial shading using a DIN A4 sheet
- 2: partial shading using a DIN A5 sheet
- 3: induced mismatch from changing module tilt

Labels 4–9 are synthetic sensor/data-quality anomalies. They remain in the raw dataset and label inventory but are excluded from physical-shadow scoring.

The analysis trains an Isolation Forest only on the healthy train.csv twin plant. It creates one observation per string and timestamp, calculates P = V × I, irradiance-normalized current and power, then aggregates four string scores to one timestamp score. The primary operating threshold is the 99th percentile of healthy training timestamp scores. In addition, a threshold-sensitivity analysis evaluates thresholds calibrated at the 95th, 97.5th, 99th, 99.5th and 99.9th percentiles of healthy training scores. All five thresholds are fixed before evaluation on test.csv; test labels are never used to choose a threshold. Precision, recall, F1 and specificity are reported separately for physical faults (1–3), partial shading only (1–2), and mismatch (3).

## What this validation cannot prove

The public FHC dataset does not contain 3D panel coordinates, obstacle geometry, obstruction dimensions, per-module shadow masks, or ground-truth shaded-area percentages. Electrical anomaly labels cannot be converted into a reliable shade_fraction or shaded_area_m2. Therefore no direct numeric claim about Mahras geometric shadow percentage is made from FHC.

Mahras ray/triangle geometry is independently covered by repository geometry regression tests, including batched-vs-independent comparisons for 100 panels. These tests run in the same CI job.

## Directory layout

    validations/solar_shadow_fhc/
    ├── README.md
    ├── __init__.py
    ├── download_dataset.py
    ├── run_validation.py
    ├── requirements.txt
    ├── tests/
    │   └── test_fhc_validation.py
    ├── data/raw/       # original train.csv/test.csv + manifest (CI artifact)
    └── results/latest/ # report, metrics, CSVs and figures (CI output)

The original dataset is downloaded on the CI runner and preserved byte-for-byte as an Actions artifact. It is not committed into Git history to avoid adding large third-party raw files to the application repository. The generated report, summary tables (including threshold_sensitivity.csv) and figures are committed under results/latest after a successful run. The complete raw-data-plus-results bundle is also uploaded as a workflow artifact.

## Run locally

    python -m pip install -r validations/solar_shadow_fhc/requirements.txt
    python -m validations.solar_shadow_fhc.download_dataset
    python -m validations.solar_shadow_fhc.run_validation
    python -m unittest validations.solar_shadow_fhc.tests.test_fhc_validation -v
    python -m unittest discover -s tests -p "test_solar_obstacle_shadow_geometry.py" -v

## Reproducibility and provenance

- Source catalogue: https://data.niaid.nih.gov/resources?id=zenodo_18979876
- Dataset concept DOI reported by the catalogue: 10.5281/zenodo.18979876
- The NIAID catalogue file archive link and accompanying paper cite Zenodo record 18979877. The downloader checks both IDs and accepts a record only if its title matches.
- License: CC BY 4.0. Preserve attribution when redistributing.
- Paper: Bradl et al. (2026), https://doi.org/10.36001/phme.2026.v9i1.4977

## Interpretation rules

1. Preserve raw 30-second records; hourly data is a secondary aggregation only.
2. Do not mix synthetic classes 4–9 into physical shading metrics.
3. Do not classify mismatch class 3 as partial shading.
4. The label is timestamp-level and does not specify which string was covered.
5. Threshold sensitivity is descriptive operating-point analysis: quantiles come from healthy training scores only. Do not select the best threshold by maximizing metrics on the held-out test set.
6. The Isolation Forest output is an electrical anomaly benchmark, not an inverter AC-yield model and not a substitute for geometric ray tracing.

## Publication and scientific documentation

- `PAPER_READINESS_AUDIT.md`: full scientific review, measured results, interpretation, limitations, CI evidence, and paper-safe claims.
- `DATA_DICTIONARY.md`: raw and derived fields, units, labels, and metric definitions.
- `GEOMETRY_TEST_INVENTORY.csv`: inventory of the geometric regression test suite.
- `VALIDATION_INDEX.md`: index of the validation evidence package.

Read the audit before using any benchmark number in a manuscript. In particular, FHC has no geometric shadow ground truth, and the current Isolation Forest operating point has very low event recall despite ROC-AUC above 0.8.
