# Evidence log

This log records the status of evidence packages included in the repository. Dates refer to the source snapshot or recorded test run, not necessarily the date on which this repository was updated.

## Solar PV model comparison — 2026-10-25

**Package:** `validations/results/component_yield_2026-10-25/`

- Includes an acceptance matrix, model-comparison CSV files, a JSON summary, a written report and SVG figures for monthly component bias, plane-of-array irradiance, transposition and time alignment.
- The report records comparisons against PVGIS and Open-Meteo-derived quantities, with the time convention and model boundary discussed in the package.
- The report also records a material difference between annual production estimates from the complete internal and PVGIS workflows. That difference remains visible in the evidence; it is not converted into a pass by comparing only annual totals.
- The source report identifies unresolved monthly POA discrepancies requiring investigation.
- No calibrated on-site irradiance or power measurements were supplied for this package. It is not field validation.

**Status:** numerical cross-check with open discrepancies; no field-validation claim.

## Solar PV transfer-angle comparison — 2026-10-25

**Package:** `validations/results/component_yield_2026-10-25_tilt32/`

- Preserves the separate 32° / 190° transfer-angle report and monthly PVGIS transposition-bias data.
- This package should be read separately from the roof-orientation case; the two geometries are not interchangeable.

**Status:** retained as a distinct comparison case.

## Earlier solar POA comparison — 2026-10-17

**Package:** `validations/results/run_2026-10-17/`

- Preserves the earlier monthly comparison, summary JSON, acceptance matrix and source CSVs.
- This is a historical run preceding later time-alignment and component-yield work.
- It must not be substituted for the later report when describing the current state of the solar validation work.

**Status:** historical evidence; useful for traceability, not the latest result.

## Airfoil-CAD backend regression snapshot — 2026-10-27

**Package:** `Airfoil CAD/validation/airfoilcad_acceptance/`

- The source status document records 51 passed, 0 failed and 0 skipped automated checks.
- The test summary is a snapshot of software regression coverage.
- The package includes test code, a runner, comparison utilities and a reference-data plan.
- Passing regression checks do not establish agreement with wind-tunnel measurements, QBlade results or a certified engineering design.

**Status:** recorded software regression pass; independent experimental validation remains incomplete.

## Composite reference data

**Package:** `Airfoil CAD/validation/airfoilcad_acceptance/composite_experimental_reference.csv`

- Contains literature-derived specimen metadata and measured peak-force values.
- The source record explicitly marks predicted failure-force comparison as pending because the required material strengths and raw workbook are not yet available.

**Status:** reference data catalogued; comparison not completed.

## Weather-station import fixtures

**Package:** `validation/weather/`

- Contains a 24-row synthetic valid sample and a separate edge-case fixture.
- The fixtures are intended to exercise timestamp parsing, unit handling and quality-control logic.
- They are not observations from a meteorological station and do not validate the accuracy of a weather sensor or forecast model.

**Status:** software input fixtures only.

## 3D solar-shadow estimator — TASER (2026-12-03 to 2026-12-06)

**Packages:** `validation/taser/`, `docs/TASER_*`

- Preserves the analytical synthetic benchmark, three AHN4 LiDAR scenes, Glacier Peak LiDAR cases, 30-repetition statistical study and Stage 03 comparative/ablation datasets.
- Stage 01/02/03 numerical results are retained with their CSV/JSON outputs, reports, figures, manifests and source metadata.
- The real-LiDAR studies compare estimates against dense numerical references generated from the same LiDAR-derived geometry. They quantify numerical convergence/efficiency; they are not observed field-shadow measurements.
- Stage 03 records that TASER is not faster than the dense uniform reference in the tested setup; accuracy and ray-count results must be read with runtime results.
- Synthetic analytical cases are a separate evidence class and are not pooled with real-LiDAR cases.

**Status:** numerical and synthetic analytical evidence archived; independent physical field validation not performed.

## Independent solar-shadow geometry and classifier evidence (2026-12-04 to 2026-12-06)

**Package:** `validations/solar_shadow_fhc/`

- Includes independent polygon/reference calculations, multi-obstacle union tests, OBJ mesh ray-triangle comparisons, DEM terrain and resolution/vertical-error sensitivity, receiver-surface comparisons, and FHC classifier outputs.
- Reports and machine-readable results are preserved with source scripts, tests and figures.
- Most geometric cases are synthetic; their metrics validate implementation behaviour against constructed references, not surveyed real-world ground truth.
- FHC classifier metrics describe the evaluated classification dataset and must not be interpreted as direct validation of the 3D shadow-casting engine.

**Status:** independent numerical/geometric software evidence archived; field accuracy remains unestablished.

## External shadow-dataset intake and qualification (2026-12-06)

**Package:** `validations/solar_shadow_fhc/field_validation/`

- ShadowTransfer: 150 held-out Phoenix high-resolution image/mask pairs were audited; mean annotated shadow-pixel fraction 5.92%, median 4.39%, with 21 empty masks. The run is dataset integrity/composition QC only.
- S-EO: 416 selected archive members across three AOIs were inventoried; raster metadata and candidate acquisition/sun fields were catalogued. This is scene-asset qualification only.
- Source imagery and LiDAR payloads are not redistributed. The public package retains provenance, metadata, hashes, scripts, reports and derived evidence in accordance with the dataset protocol.

**Status:** dataset intake/QC only; no Mahras-vs-observation field accuracy result.

## What is not yet evidenced here

At this snapshot, the repository does not contain a complete independent field-validation package for a deployed solar site, a complete measured wake/CFD benchmark for a wind farm, or a certification assessment. Absence of evidence is not a pass.


## Public evidence mirror refresh — 2026-12-13

**Package:** `evidence/`

- Mirrored 118 tracked files from pinned private Mahras source snapshots: TASER source/workflows/tests/reports, solar/PV validation, Airfoil-CAD validation and weather fixtures.
- TASER source snapshot: `fix/taser-stage03-ablation-priority-fallback`, commit `516198f69402dfac303bf3ca7ee9703c05bb5119`.
- Other validation snapshot: private `main`, commit `fef1d1868cc807414bca5a1826d1261e0305c449`.
- Original Git blob SHA values are recorded in `evidence/source_manifest.json`; copied tracked files retain their exact content.
- Four upstream Actions runs are recorded as successful: TASER analytic synthetic, Stage 01 real LiDAR, Stage 02 statistical and Stage 03 comparative/ablation.
- Stage 03 report was generated from its downloaded Actions artifact and preserved as a report snapshot. Original artifact IDs, SHA-256 digests and expiry dates are recorded in `evidence/ARTIFACTS.md`.

**Status:** public evidence mirror committed. Full raw Actions ZIPs are not embedded; the linked upstream artifacts are temporary. The reports preserve the scientific boundary: numerical comparisons on reconstructed geometry are not independent physical field validation.
