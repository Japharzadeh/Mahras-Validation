# TASER stage 01 — real LiDAR geometry validation

This folder is isolated from the production PV-energy pipeline. It ingests real
AHN4 LAZ point clouds, builds a local gridded first-return DSM, constructs a
2.5D triangle surface, and executes the current TASER core on a selected
horizontal receiver patch.

## Registered pilot sources

The exact URLs and repository-relative names are in dataset_manifest.json.

| Scene ID | AHN4 tile | Area described by GeoTiles | Catalogue file size |
|---|---|---|---:|
| enschede_centre | 34FN2_13 | Enschede centre / Boddenkamp / Noord / Walhof | 233.6 MiB |
| enschede_rigtersbleek | 34FN2_12 | Enschede urban / Rigtersbleek business area | 236.5 MiB |
| tollebeek_rural | 20FN1_14 | Tollebeek residential area | 185.0 MiB |

GeoTiles identifies the AHN4 point cloud as public domain. The data are not
stored in Git; the workflow downloads them to its temporary runner and records
a SHA-256 hash in each result. Catalogue sizes are not measured download sizes.

## Processing contract

1. Read LAS/LAZ in 1,000,000-point chunks; do not load a full tile cloud.
2. Require an embedded, projected horizontal CRS with metre units. The code
   refuses to guess an EPSG code or reinterpret degrees as metres.
3. Crop a reproducible 160 m × 160 m window centred on the file header extent.
4. Build a 1 m grid from first returns in ASPRS classes 1–6. Build a ground
   surface from class 2 points. Water and noise classes are not silently
   treated as buildings.
5. Omit incomplete 2×2 DSM quads. NoData gaps are not bridged by mesh faces.
6. Enumerate clear, locally low-relief candidate patches.
7. Screen each candidate with a separate coarse 9×9 direct-ray grid. Prefer a
   candidate in the predeclared 0.10–0.90 partial-shadow interval closest to
   0.50; if none exists, fall back to the median-neighbour-obstruction rule.
8. Record candidate count, screening strategy and coarse screening fraction.
   This screen selects an informative test patch; it is not an accuracy metric.
9. Translate the mesh into receiver-local coordinates and run TASER with a
   controlled solar direction.
10. Compare against a dense uniform ray grid on the exact same mesh.

The dense uniform result is a numerical cross-check, not independent ground
truth. It measures discretisation agreement on the same LiDAR-derived surface;
it cannot establish that the DSM is a perfect model of the real scene or that a
predicted shadow matches an observed one.

## Run locally

Install requirements-real-geometry.txt and fetch the curated assets:

    python -m pip install -r validation/taser/real_geometry/requirements-real-geometry.txt
    python validation/taser/dataset_fetch.py --manifest validation/taser/real_geometry/dataset_manifest.json --output-dir /tmp/taser-real-geometry/raw
    python validation/taser/real_geometry/pipeline.py --raw-dir /tmp/taser-real-geometry/raw/ahn4 --output-dir /tmp/taser-real-geometry/results

The GitHub Actions workflow runs the same commands and uploads JSON, CSV and
compressed local DSM arrays as artifacts. Large raw LAZ assets are not
committed to the repository.

## Scientific boundaries

- The existing adaptive TASER implementation only accepts a horizontal
  rectangular receiver in z=0. This is **not** a validation of tilted or
  terrain-conforming receivers.
- The mesh is a raster-derived 2.5D upper surface, not a watertight solid
  building model. Vertical facades and overhangs are approximated or absent.
- The sun vector is a controlled input in projected-grid axes (azimuth
  clockwise from grid north). It is not calculated from a timestamp.
- The experiment tests geometric ray obstruction and shadow-area integration
  only. It does not validate penumbra, diffuse irradiance, albedo, panel
  electrical mismatch, inverter response or annual energy.
- AHN4 sites in the Netherlands offer urban/rural land-cover variety but do
  not constitute a steep-mountain terrain test. A CRS-verified high-relief
  USGS 3DEP site is still required before claiming terrain diversity.
- Receiver-site screening uses a coarse 9×9 ray grid to avoid trivial all-lit or
  all-shaded patches when partial-shadow candidates exist. The screen is a
  preselection step and must not be reported as a validation score.
- Stage 01 was one deterministic execution per fixed case. Stage 02 has since completed 30 paired timed repetitions per fixed real-LiDAR case. Since both estimators are deterministic, these repetitions quantify runtime variability and exact output repeatability, not stochastic accuracy uncertainty or seed-to-seed variation.

## Acceptance criteria

A scene counts as executed only if all of these are true:

- raw LAZ download is complete and SHA-256 is recorded;
- embedded horizontal CRS is identified and verified as projected metres;
- the crop has usable first-return DSM and class-2 ground cells;
- triangulation creates a non-empty mesh without bridging NoData;
- the receiver patch is clear and locally low-relief;
- TASER and dense uniform numerical reference both finish;
- JSON records the input hash, CRS, ROI, point counts, mesh size, receiver
  placement, solar vector, ray counts, runtimes and estimates.

A green downloader test or successful data download alone does not satisfy this
stage. Review stage01_summary.json and every per-scene result before saying the
stage passed.


## Stage 02 statistical benchmark

The repeated benchmark covers the three AHN4 cases and three selected Glacier Peak solar directions. It completed 30 paired TASER/Uniform repetitions per case (180 pairs total), after three unmeasured warm-ups per method/case.

- [Stage 02 report](STAGE02_STATISTICAL_REPORT.md)
- [Workflow source](../../../.github/workflows/taser-stage02-statistical-benchmark.yml)
- [Successful Actions run](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334)
- [Raw measurements, case summaries, accuracy table, JSON manifest and chart](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065)

The benchmark passed the declared convergence, repeatability and numerical-agreement gates. TASER reduced the mean ray count by 93.48%, but was 3.39×–5.35× slower by per-case median runtime. The 95% bootstrap intervals apply to runtime only, not accuracy or field error.
