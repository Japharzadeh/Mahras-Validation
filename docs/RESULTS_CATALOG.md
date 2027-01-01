# Results catalogue

- [نقشه راه اجرایی مهراس و برنامه اعتبارسنجی](ROADMAP.fa.md)

This page is a practical route into the evidence. Read the linked report before quoting any number.

## Wind and Wake

- [Technical audit and model limitations](../validations/wind_wake/TECHNICAL_AUDIT.md)
- [Verified PIV dataset intake and schema](../validations/wind_wake/PIV_DATASET_INTAKE.md)
- [Reproducible analytic validation runner](../scripts/wind_wake/run_validation.py)
- [Wind and Wake GitHub Actions workflow](../.github/workflows/wind-wake-validation.yml)
- [Latest workflow run](https://github.com/Japharzadeh/Mahras-Validation/actions/runs/47802213092)
- [Sanitized PIV schema artifact](https://github.com/Japharzadeh/Mahras-Validation/actions/runs/47802213092/artifacts/16052420382)

The PIV dataset download and checksum verification passed, and the HDF5 schema was inspected. The production-engine checks did not run because the private source checkout was blocked by the missing MAHRAS_READ_TOKEN secret. No model-accuracy claim is made from this intake run.

## Wind and Wake

- [Executed validation results — 7 December 2026](../validations/wind_wake/EXECUTION_RESULTS_2026-12-07.md)
- [Detailed technical audit](../validations/wind_wake/TECHNICAL_AUDIT.md)
- [PIV dataset intake and verified schema](../validations/wind_wake/PIV_DATASET_INTAKE.md)
- [Private GitHub Actions run with full results](https://github.com/Japharzadeh/Mahras/actions/runs/47807984976)
- [Sanitized result artifact](https://github.com/Japharzadeh/Mahras/actions/runs/47807984976/artifacts/16053139335)
- [Focused final PIV and TWEET-IE run](https://github.com/Japharzadeh/Mahras/actions/runs/47808837080)
- [Focused PIV/TWEET-IE result artifact](https://github.com/Japharzadeh/Mahras/actions/runs/47808837080/artifacts/16054482334)

The run executed nine analytical invariants, a PIV comparison at zero and non-zero yaw, a 5D TWEET-IE two-turbine screening, and a preliminary SMARTEOLE SCADA comparison. The report states the model limitations and separates code-level tests from physical validation.

## Solar energy

### Component-yield and POA comparison — 25 October 2026

- Report: [component-yield validation report](../validations/results/component_yield_2026-10-25/report.md)
- Machine-readable summary: [JSON summary](../validations/results/component_yield_2026-10-25/component_yield_summary.json)
- Acceptance matrix: [CSV](../validations/results/component_yield_2026-10-25/acceptance_matrix.csv)
- POA model comparison: [CSV](../validations/results/component_yield_2026-10-25/poa_model_comparison.csv)
- Annual-yield model comparison: [CSV](../validations/results/component_yield_2026-10-25/annual_yield_model_comparison.csv)
- Component-source comparison: [CSV](../validations/results/component_yield_2026-10-25/component_source_comparison.csv)
- Time alignment: [CSV](../validations/results/component_yield_2026-10-25/time_alignment.csv)

**Figures**

![Monthly component bias](../validations/results/component_yield_2026-10-25/monthly_component_bias.svg)

![Monthly POA bias](../validations/results/component_yield_2026-10-25/monthly_poa_bias.svg)

![Time-alignment MAE](../validations/results/component_yield_2026-10-25/time_alignment_mae.svg)

![PVGIS transposition bias at 32 degrees](../validations/results/component_yield_2026-10-25/monthly_pvgis_transposition_bias_32deg.svg)

The report records both close numerical comparisons and remaining discrepancies. In particular, the annual-yield model comparison must be read with the differences in weather input and DC/AC boundaries; it is not a single pass/fail statement.

### Separate 32° / 190° case

- [Report](../validations/results/component_yield_2026-10-25_tilt32/report.md)
- [Monthly transposition comparison](../validations/results/component_yield_2026-10-25_tilt32/monthly_pvgis_transposition_bias_32deg.csv)

### Earlier POA run — 17 October 2026

- [Historical report](../validations/results/run_2026-10-17/report.md)
- [Summary JSON](../validations/results/run_2026-10-17/summary.json)
- [Monthly POA comparison figure](../validations/results/run_2026-10-17/monthly_poa_comparison.svg)
- [Monthly POA bias figure](../validations/results/run_2026-10-17/monthly_poa_bias.svg)

This is a historical snapshot and predates later work. It is retained for traceability.

## Airfoil-CAD and rotor engineering

- [Backend validation status](../Airfoil%20CAD/validation/airfoilcad_acceptance/VALIDATION_STATUS.md)
- [Acceptance test suite](../Airfoil%20CAD/validation/airfoilcad_acceptance/test_backend_acceptance.py)
- [Reference datasets and benchmark plan](../Airfoil%20CAD/validation/airfoilcad_acceptance/REFERENCE_DATASETS.md)
- [BEM model scope](../Airfoil%20CAD/BEM_VALIDATION.md)
- [Composite failure model review](../Airfoil%20CAD/COMPOSITE_FAILURE_VALIDATION.md)
- [Composite experimental reference rows](../Airfoil%20CAD/validation/airfoilcad_acceptance/composite_experimental_reference.csv)

![Airfoil-CAD backend regression snapshot](../Airfoil%20CAD/validation/airfoilcad_acceptance/validation_summary.svg)

The source status records 51 passing software checks on its dated snapshot. This is regression evidence, not a completed experimental benchmark.

## Weather data

- [Fixture documentation](../validation/weather/README.md)
- [Valid synthetic station sample](../validation/weather/station_sample_valid.csv)
- [Edge-case synthetic station sample](../validation/weather/station_sample_edge_cases.csv)

These files test data ingestion and quality-control behaviour. They are not measured weather observations.

## Site and financial evidence

- [Khalkhal site report](../validations/گزارش_اولیه_سایت_خلخال_2026-10-17.md)
- [Rooftop financial reconciliation](../validations/results/rooftop_financial_reconciliation_2026-10-25.csv)
- [Persian methodology and sources](../validations/روش‌شناسی_و_منابع.md)

## 3D solar-shadow geometry and TASER

### TASER adaptive shadow estimator

- [Validation workspace and run instructions](../validation/taser/README.md)
- [Mathematical/method specification](../validation/taser/TASER_METHOD_SPECIFICATION.md)
- [Stage 01 real-LiDAR report](../validation/taser/real_geometry/STAGE01_REPORT.md)
- [Stage 02 repeated-run statistical report](../validation/taser/real_geometry/STAGE02_STATISTICAL_REPORT.md)
- [Glacier Peak real-LiDAR report](../validation/taser/real_geometry/GLACIER_PEAK_MOUNTAIN_REPORT.md)
- [Stage 03 comparative/ablation report](../validation/taser/publication/stage03/STAGE03_COMPARATIVE_ABLATION_REPORT.md)
- [Stage 03 evidence matrix](../validation/taser/publication/stage03/ARTICLE_EVIDENCE_MATRIX.md)
- [Raw Stage 03 summary](../validation/taser/publication/stage03/raw/stage03_summary.json)
- [Ablation figure](../validation/taser/publication/stage03/raw/stage03_ablation_error_and_rays.svg)
- [Monte Carlo budget figure](../validation/taser/publication/stage03/raw/stage03_mc_budget_error.svg)
- [Synthetic analytic benchmark report](../validation/taser/results/analytic/REPORT_SYNTHETIC_ANALYTIC.md)
- [Pinned private-source evidence mirror (English)](../evidence/README.md) and [Persian index](../evidence/README.fa.md)
- [File-level source manifest](../evidence/source_manifest.json)
- [Original Stage 01/02/03 and analytic Actions artifact provenance](../evidence/ARTIFACTS.md)
- [Stage 03 comparative/ablation report snapshot](../evidence/private-mahras/validation/taser/results/stage03/STAGE03_COMPARATIVE_ABLATION_REPORT.md)

The real-LiDAR experiments are numerical cross-validation on LiDAR-derived geometry, not independent physical field validation. The synthetic analytical benchmark is reported separately and must not be mixed with real-scene results.

### Independent geometric reference tests

- [Package overview](../validations/solar_shadow_fhc/README.md)
- [Validation index](../validations/solar_shadow_fhc/VALIDATION_INDEX.md)
- [Paper-readiness audit](../validations/solar_shadow_fhc/PAPER_READINESS_AUDIT.md)
- [Geometry test inventory](../validations/solar_shadow_fhc/GEOMETRY_TEST_INVENTORY.csv)
- [Independent geometry results](../validations/solar_shadow_fhc/independent_geometry/README.md)
- [DEM sensitivity report](../validations/solar_shadow_fhc/independent_geometry/DEM_SENSITIVITY.md)
- [DEM terrain report](../validations/solar_shadow_fhc/independent_geometry/DEM_TERRAIN.md)
- [Multi-obstacle report](../validations/solar_shadow_fhc/independent_geometry/MULTI_OBSTACLE.md)
- [OBJ mesh report](../validations/solar_shadow_fhc/independent_geometry/OBJ_MESH.md)
- [Receiver-surface report](../validations/solar_shadow_fhc/independent_geometry/RECEIVER_SURFACES.md)

These packages include synthetic geometric cases and software/reference comparisons. They do not constitute surveyed field truth.

### External shadow-dataset qualification

- [Field-validation protocol and evidence boundary](../validations/solar_shadow_fhc/field_validation/FIELD_VALIDATION_PROTOCOL.md)
- [ShadowTransfer intake report](../validations/solar_shadow_fhc/field_validation/results/shadowtransfer_intake/report.md)
- [ShadowTransfer metrics and sample hashes](../validations/solar_shadow_fhc/field_validation/results/shadowtransfer_intake/metrics.json)
- [S-EO scene qualification report](../validations/solar_shadow_fhc/field_validation/results/seo_scene_qualification/report.md)
- [S-EO scene metadata, inventory and hashes](../validations/solar_shadow_fhc/field_validation/results/seo_scene_qualification/metrics.json)

ShadowTransfer is human-annotated image-space data but lacks the per-image time/solar geometry and co-registered DSM needed to validate the 3D forward engine. S-EO is a DSM/sun-geometry-derived algorithmic reference, not independent human-observed truth. Both are currently intake/qualification evidence only.

## How to cite a result

Cite the specific report directory and its source commit, not only this catalogue. When quoting a metric, include its comparison period, reference, unit and whether it is a software check, numerical comparison or measured field result.
