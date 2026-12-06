# FHC validation package index

This folder contains the reproducible FHC electrical-response benchmark and publication-support documentation for the Mahras solar-shadow work.

## Start here

1. `PAPER_READINESS_AUDIT.md` — complete scientific review, quantitative findings, limitations, CI evidence, and paper-safe wording.
2. `DATA_DICTIONARY.md` — raw/derived field definitions, units, labels, and metric semantics.
3. `GEOMETRY_TEST_INVENTORY.csv` — test-by-test inventory of the 27 geometric regression cases.
4. `results/latest/report.md` — generated run report.
5. `results/latest/metrics.json` — machine-readable numeric source of truth.
6. `results/latest/timestamp_scores_30s.csv` — primary timestamp-level benchmark evidence.
7. `results/latest/threshold_sensitivity.csv` — training-calibrated threshold analysis.
8. `results/latest/figures/` — generated figures.

## Evidence boundary

The FHC benchmark validates electrical anomaly response to timestamp-level physical events. It does not provide geometric shadow masks or shaded-area ground truth. Geometric software regression tests are separate and do not yet establish field-level absolute accuracy. See the audit for precise claims and remaining experiments.

## Reproduction

See `README.md` for installation, download, run, and test commands. CI workflow: `.github/workflows/fhc-solar-shadow-validation.yml`.
