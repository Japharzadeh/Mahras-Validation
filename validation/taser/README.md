# TASER validation workspace

This directory contains the isolated research-validation workflow for TASER. It is not part of the production energy-yield pipeline.

## Structure

- `dataset_fetch.py`: dependency-free HTTPS downloader for explicit, user-curated manifests.
- `benchmark_analytic.py`: deterministic analytic synthetic benchmark runner.
- `datasets/raw/`: recommended location for immutable source datasets; large source files should not be committed to Git.
- `datasets/processed/`: recommended location for processed LAS/LAZ/DSM/DTM/mesh data and transformation manifests.
- `results/analytic/`: committed CSV, JSON, SVG and Markdown report for the analytic synthetic benchmark.
- `results/lidar/`: reserved for actual LiDAR geometry validation only after source acquisition and metadata verification.
- `real_geometry/`: actual AHN4 urban/rural and NOAA-hosted USGS Glacier Peak mountain LiDAR validation, including raw-data provenance and DSM/DTM outputs.
- `benchmark_real_geometry_statistical.py`: 30-repeat paired runtime benchmark across the six fixed Stage-01 real-LiDAR cases; writes raw measurements, bootstrap confidence intervals, summary tables and a chart.
- `results/field/`: reserved for time-synchronized field-shadow/irradiance validation.

## Tests

From the repository root:

```bash
python -m unittest discover -s tests -p "test_taser_analytic.py" -v
python -m unittest discover -s tests -p "test_taser_dataset_fetch.py" -v
```

The geometry workflow also runs the shared Mahras ray-tracing and rooftop-obstacle tests.

## Analytic benchmark

```bash
python validation/taser/benchmark_analytic.py \
  --output-dir validation/taser/results/analytic \
  --sample-budget 15876 \
  --seed 20261203
```

All outputs are tagged `SYNTHETIC_ANALYTIC`. They represent analytic toy scenes and are not LiDAR or field measurements. The adaptive-quadtree baseline is intentionally simple and its missed-shadow cases must remain in reports.

## Dataset downloader

The downloader accepts only an explicit JSON array of records with an HTTPS `url` and a relative output `path`. It performs retry, atomic write, optional checksum/size verification, cache validation, and sidecar provenance writing.

```bash
python validation/taser/dataset_fetch.py \
  --manifest validation/taser/datasets/manifest.json \
  --output-dir validation/taser/datasets/raw
```

This tool does not bypass provider registration, licence, or access conditions. The separate real-geometry workflows discover the AHN4/NOAA tile manifests from public provider catalogues, then use this downloader to record file size, HTTP status, SHA-256 and source URL. Three AHN4 LAZ tiles and one NOAA-hosted USGS Glacier Peak LAZ tile have been downloaded and processed; H3D and DALES are not included.

## Real geometry validation

Stage 01 now includes three AHN4 scenes and one NOAA-hosted USGS Glacier Peak high-relief LiDAR tile. The mountain report records the full data provenance, LAS/LAZ CRS and vertical datum, 500 m × 500 m DSM/ground raster, 32-direction solar pre-screen, three selected sun cases, TASER/reference comparison and acceptance result.

- [Stage 01 consolidated report](real_geometry/STAGE01_REPORT.md)
- [Glacier Peak high-relief report](real_geometry/GLACIER_PEAK_MOUNTAIN_REPORT.md)
- [Mountain validation workflow](../../.github/workflows/taser-mountain-geometry-validation.yml)

The mountain test passed its declared geometric/terrain/numerical acceptance criteria. It remains a horizontal-receiver 2.5D geometric validation, not a physical field-shadow or PV-energy validation. Only one high-relief mountain site is included.

## Comparative methods and Stage 04 geometry diagnostics

- [Persian comparative-methods report](real_geometry/COMPARATIVE_METHODS_STAGE02_STAGE04_FA.md) — uniform midpoint, TASER, GEOS polygon union, boundary-aware quadtree and Genz–Malik; includes the fair-benchmark protocol and scientific limitations.
- [Stage 02 per-case comparison CSV](real_geometry/stage02_per_case_comparison.csv)
- [Stage 04 geometry summary CSV](real_geometry/stage04_geometry_summary.csv)
- [Stage 04 overlap and boundary diagnostics CSV](real_geometry/STAGE04_OVERLAP_DIAGNOSTICS.csv)

The Stage 04 harness is independent of the production TASER core. Its summary metrics are not a replacement for raw observations, input manifests or a matched end-to-end timing benchmark.

### Stage 04 — exact case-level and raw records

- [Stage 04 Persian comparative/reproducibility report](real_geometry/STAGE04_COMPARATIVE_REPRODUCIBILITY_FA.md)
- [Stage 04 README](real_geometry/STAGE04_README.md)
- [Stage 04 data dictionary](real_geometry/STAGE04_DATA_DICTIONARY_FA.md)
- [Six-case exact summary CSV](real_geometry/stage04_case_summary.csv)
- [67 raw Stage 04 observations CSV](real_geometry/stage04_raw_measurements.csv)
- [Aggregate metrics JSON](real_geometry/stage04_aggregate_metrics.json)
- [Input SHA-256 manifest](real_geometry/stage04_input_manifest.json)
- [Stage 04 geometry correction implementation](real_geometry/taser_stage04_geometry_corrections.py)
- [Stage 04 aggregation script](real_geometry/aggregate_stage04_results.py)
- [Six unit tests](real_geometry/test_stage04_geometry_corrections.py)
- [Pinned dependencies](real_geometry/stage04_requirements.txt)
- [Reproduction script](real_geometry/run_stage04_reproduction.sh)

The public branch deliberately excludes processed DSM/NPZ arrays pending source redistribution clearance. Their hashes and sizes remain recorded in the input manifest. Stage 04 timing is descriptive only because repetition counts and timing boundaries are unequal; see the report for the strict interpretation.

## Stage 02 — repeated statistical benchmark

Stage 02 completed 30 paired measured repetitions per method for each of the three AHN4 and three Glacier Peak cases (180 pairs / 360 timed calls), after three warm-ups excluded from measurement. It reports per-case runtime distributions, 95% percentile-bootstrap confidence intervals, paired sign tests, ray-count reduction and deterministic numerical agreement.

- [Stage 02 statistical report](real_geometry/STAGE02_STATISTICAL_REPORT.md)
- [Stage 02 benchmark workflow](../../.github/workflows/taser-stage02-statistical-benchmark.yml)
- [Successful GitHub Actions run #1](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334)
- [Complete Stage 02 artifact with raw observations and CSV/JSON/SVG outputs](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065)

Important: TASER and the uniform midpoint reference are deterministic for fixed inputs. Repeated calls quantify runtime variability and exact output repeatability; they do not produce stochastic accuracy confidence intervals. The benchmark found a 93.48% mean reduction in ray count, but TASER's pooled median runtime was 4.331× that of the uniform method. The tested implementation therefore has no demonstrated wall-clock speed advantage in these cases.

## Scientific status

The executable adaptive core currently supports only direct-beam point-Sun geometric shadow-area integration on one horizontal rectangular receiver at z=0 with opaque triangle obstacles. It does not calculate PV energy loss and does not implement stochastic uncertainty, tilted receivers, penumbra, diffuse sky, ground reflection, vegetation transmittance, or PV electrical mismatch.

See:
- `docs/TASER_technical_audit_2026-12-03.md`
- `docs/TASER_dataset_register_2026-12-03.md`
- `docs/TASER_mathematical_model.md`
- `docs/TASER_methodology.md`
- `docs/TASER_research_manuscript_fa_v1.2.md`
- `docs/TASER_research_manuscript_en_v1.2.md`


## Production-core integration — Stage 04 (2026-12-14)

The Stage 04 GEOS geometry modes have also been integrated into the private production TASER core on `Japharzadeh/Mahras`, branch `feature/solar-structures`. The original `ray_adaptive` method remains the default; GEOS modes are opt-in.

- [Production-integration CI evidence snapshot](results/STAGE04_PRODUCTION_INTEGRATION_CI_2026-12-14.md)
- [TASER analytic geometry CI — success](https://github.com/Japharzadeh/Mahras/actions/runs/49245405102)
- [TASER real-LiDAR geometry CI — success](https://github.com/Japharzadeh/Mahras/actions/runs/49245404980)
- [Final shared 3D solar-shadow geometry CI — success](https://github.com/Japharzadeh/Mahras/actions/runs/49245703850)

The new Stage 02 30-repeat benchmark and Stage 03 comparative/BDI-ablation workflow were still running when the evidence snapshot was committed. Their pending state is explicitly recorded; no ungenerated statistical results are claimed.
