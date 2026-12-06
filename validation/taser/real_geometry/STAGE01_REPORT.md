# TASER Stage 01 — Real LiDAR Geometry Validation

**Status: COMPLETE for the declared real-LiDAR geometric validation scope — three AHN4 scenes plus one high-relief Glacier Peak LiDAR scene. Independent field-shadow and energy ground truth remain outside this stage.**

## 1. Execution provenance

- Repository: `Japharzadeh/Mahras`
- Branch: `feature/solar-structures`
- Git commit: `a5123e7d912454c4d25710efdd5e73bc203c3f45`
- GitHub Actions run: [TASER real LiDAR geometry validation — run 47113473499](https://github.com/Japharzadeh/Mahras/actions/runs/47113473499)
- Run conclusion: **success**
- Input tiles downloaded: **3**
- Completed scenes: **3**
- Failed scenes: **0**
- Dedicated pipeline tests: **7 passed**
- Data artifacts: [download run artifacts](https://github.com/Japharzadeh/Mahras/actions/runs/47113473499/artifacts/15722577721)

The workflow downloaded the public AHN4 LAZ inputs to the ephemeral runner, verified file size and SHA-256, processed each point cloud and uploaded JSON/CSV/DSM artifacts. Raw LAZ files are not committed to Git.

## 2. Dataset provenance and integrity

| Scene | AHN4 tile | Use case | File size (bytes) | SHA-256 |
|---|---|---|---:|---|
| `enschede_centre` | `34FN2_13.LAZ` | Enschede urban centre | 244,970,096 | `58f3c9905a9e03cd8cbb5485ae3d0cd041c27e923092197d6321fa760bdbfe66` |
| `enschede_rigtersbleek` | `34FN2_12.LAZ` | Enschede urban / business area | 248,038,248 | `6ac092d8878b1b721d3847699c3c3dce7c24cc09612ba57b5379cc0877ecbbd9` |
| `tollebeek_rural` | `20FN1_14.LAZ` | Tollebeek residential / rural context | 193,965,487 | `c99e7debcf1159a1dae253e7bc7ea3590ce929ad30c1a4f77e2eb2ec615a89c4` |

Source URLs:
- https://geotiles.citg.tudelft.nl/AHN4_T/34FN2_13.LAZ
- https://geotiles.citg.tudelft.nl/AHN4_T/34FN2_12.LAZ
- https://geotiles.citg.tudelft.nl/AHN4_T/20FN1_14.LAZ

The three files total 686,973,831 bytes. Each input returned HTTP 200 and has a SHA-256 checksum recorded by the downloader.

## 3. Geospatial processing and quality checks

The pipeline:

1. Streams LAZ in chunks of up to 1,000,000 points; it does not load an entire tile into memory.
2. Requires an embedded projected horizontal CRS in metres. The three scenes report `Amersfoort / RD New + NAP height`.
3. Records the vertical reference as `NAP height`, datum `Normaal Amsterdams Peil`, unit metre.
4. Crops a reproducible 160 m × 160 m region at a 1 m grid spacing.
5. Builds the DSM from first returns in LAS classes 1–6 and the local ground reference from class 2 points.
6. Omits any 2×2 raster quad containing NoData; it does not bridge holes with triangles.
7. Triangulates the valid DSM surface into a 2.5D upper-surface mesh.
8. Finds clear, locally low-relief 5 m × 5 m receiver patches 1.8 m above local median ground.

| Scene | Points in 160 m ROI | First returns used | Class-2 ground returns | Valid DSM cells | DSM coverage | Triangles |
|---|---:|---:|---:|---:|---:|---:|
| Enschede centre | 436,368 | 385,662 | 245,367 | 25,541 / 25,600 | 99.77% | 50,174 |
| Rigtersbleek | 484,172 | 390,833 | 343,220 | 25,590 / 25,600 | 99.96% | 50,522 |
| Tollebeek | 915,868 | 642,161 | 513,452 | 25,563 / 25,600 | 99.86% | 50,410 |

All three files have an embedded horizontal and vertical CRS declaration compatible with metric processing. The processor records the source WKT, CRS name, vertical datum and units in the per-scene JSON artifacts.

## 4. Receiver-patch screening

The first real-data experiment showed that selecting a patch solely by surrounding-obstacle count could return completely unshaded or fully shaded patches. That selection was not sufficiently informative for testing an area-fraction estimator.

The current pipeline therefore enumerates all geometrically eligible patches and applies a separate **coarse 9×9 direct-ray screen** for each candidate. When a candidate with a pilot shadow fraction between 0.10 and 0.90 exists, the selected receiver is the one closest to a pilot fraction of 0.50. If no such patch exists, the code falls back to the median-neighbour-obstruction rule.

| Scene | Eligible patches | Partial-shadow candidates | Selected coarse 9×9 fraction | Final receiver ground relief p95–p05 |
|---|---:|---:|---:|---:|
| Enschede centre | 84 | 28 | 0.493827 | 0.116 m |
| Rigtersbleek | 277 | 26 | 0.506173 | 0.312 m |
| Tollebeek | 92 | 29 | 0.506173 | 0.072 m |

This screen is explicitly a **site-selection step**, not an accuracy result. The number of screen rays is recorded separately from TASER's own ray count. The final reference below uses a denser 192×192 uniform grid.

## 5. Real-LiDAR geometry results

Controlled solar direction for this stage:
- Grid azimuth: 135° clockwise from grid north
- Solar altitude: 35°
- Receiver: horizontal 5 m × 5 m rectangle
- TASER absolute tolerance: 0.0025
- Dense uniform reference: 192 × 192 = 36,864 rays per scene

| Scene | TASER shadow fraction | Dense uniform fraction | Absolute difference (fraction) | Difference (percentage points) | TASER rays | Uniform rays | Ray reduction | TASER runtime (s) | Uniform runtime (s) | TASER status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Enschede centre | 0.49946199 | 0.49929470 | 0.00016728 | 0.01673 pp | 4,905 | 36,864 | 86.69% | 1.347 | 0.290 | CONVERGED |
| Rigtersbleek | 0.50549618 | 0.50523546 | 0.00026072 | 0.02607 pp | 4,365 | 36,864 | 88.16% | 1.052 | 0.301 | CONVERGED |
| Tollebeek | 0.51088084 | 0.51060655 | 0.00027428 | 0.02743 pp | 2,745 | 36,864 | 92.55% | 1.251 | 0.320 | CONVERGED |

Across these three selected scenes:
- Mean absolute difference from the dense uniform estimate: **0.00023409 in shadow fraction**, or **0.02341 percentage points**.
- Maximum observed difference: **0.00027428**, or **0.02743 percentage points**.
- Mean ray-count reduction relative to the 192×192 uniform grid: **89.14%**.
- TASER's measured method runtime was approximately **3.50–4.64× longer** than the uniform reference in these runs, despite casting fewer rays.

The runtime result is important: this experiment does **not** show a wall-clock speed advantage for TASER. The adaptive method reduced ray count, but its per-call overhead was higher in these cases. Any claim of practical computational superiority must wait for the multi-budget and repeated benchmark stage.

### Interpretation

The three real-LiDAR-derived meshes produced non-trivial partial-shadow fractions close to 0.5. TASER and the dense uniform numerical estimate agreed to within 0.0275 percentage points in each selected scene. The observed differences are smaller than the algorithm-reported absolute-error estimates (approximately 0.00237–0.00247).

However, the dense uniform result uses the **same LiDAR-derived mesh and the same geometric ray model**. It is a numerical cross-check, not an independently measured ground-truth shadow map. The difference above must not be presented as a verified physical error rate or as a field-accuracy result.

## 6. What this stage establishes — and what it does not

### Established across the completed Stage-01 executions

- Three real AHN4 scenes were downloaded and checksum-recorded: urban centre, urban/business area and rural/residential context.
- One actual high-relief USGS Glacier Peak airborne-LiDAR tile, mirrored by NOAA Coast PDS, was selected from a 1,403-feature GeoPackage footprint index and checksum-recorded.
- LAS/LAZ header horizontal CRS WKT, vertical CRS and vertical units were read and validated. The Glacier Peak horizontal component is preserved by its declared CORS96 UTM Zone 10N WKT; vertical CRS is NAVD88 height (EPSG:5703).
- Real point returns were rasterized into DSM and ground grids with NoData-aware triangulation.
- Glacier Peak terrain metrics measured slope p95 60.40° and relief p95–p05 227.89 m in the processed 500 m × 500 m ROI.
- A fixed grid of 32 solar directions was screened. Two partial-shadow directions and one unshaded control were selected deterministically.
- TASER completed all three selected mountain cases with `CONVERGED`; all mountain-stage acceptance gates passed.
- The complete results and DSM/ground arrays were uploaded as GitHub Actions artifacts.

### Remaining limitations (not hidden by Stage-01 PASS)

1. **Mountain generalization:** one measured high-relief Glacier Peak site closes the missing high-relief dataset gap, but does not establish generalization across every alpine, forested, glaciated, rocky or urban-mountain geometry.
2. **Terrain-conforming or tilted receivers:** the current adaptive TASER core still accepts a horizontal rectangular receiver. This stage does not validate tilted PV modules or terrain-following receiver surfaces.
3. **Watertight three-dimensional objects:** the mesh is a 2.5D first-return DSM surface, not a complete solid model of buildings, vegetation, overhangs, caves or undercuts.
4. **Physical shadow ground truth:** no time-synchronized shadow photographs, surveyed panel geometry or independently measured shadow masks were used.
5. **Solar-time variation:** the selected directions are controlled azimuth/altitude cases selected by a predeclared geometry screen, not timestamp-derived astronomical positions or seasonal sun paths.
6. **Statistical generalization:** Stage 01 itself was one deterministic run per selected solar case. Stage 02 subsequently completed 30 paired timed repetitions per case; runtime confidence intervals quantify timing variability only, not accuracy uncertainty, because the current estimators are deterministic and do not use stochastic sampling.
7. **Energy validation:** there is no POA irradiance, diffuse-radiation, module-string, inverter or electrical-yield comparison here; those belong to physical/energy validation.

## 7. High-relief mountain extension

The previous missing high-relief geometry component has now been completed using the 2014–2015 USGS Glacier Peak LiDAR dataset hosted by NOAA Coast PDS. The full method, data provenance, CRS checks, 32-direction screen, three final solar cases, acceptance gates, measured results and scientific limitations are documented in:

- [Glacier Peak high-relief mountain validation report](GLACIER_PEAK_MOUNTAIN_REPORT.md)
- [Dedicated mountain validation workflow](../../.github/workflows/taser-mountain-geometry-validation.yml)
- [Successful GitHub Actions run #35](https://github.com/Japharzadeh/Mahras/actions/runs/47123574617)
- [Run artifact](https://github.com/Japharzadeh/Mahras/actions/runs/47123574617/artifacts/15730008797)

The report records mean absolute agreement difference 0.00047001 in shadow fraction (0.04700 percentage points), maximum difference 0.00134635 (0.13464 percentage points), and mean ray-count reduction 97.83%. It also records that TASER was, on average, approximately 4.27× slower than the dense uniform reference in these runs.

## 8. Stage-01 conclusion

**Stage 01 is complete for the declared real-LiDAR geometric-validation scope:** three AHN4 scenes plus one real high-relief Glacier Peak point-cloud scene, with documented data provenance, CRS/datum checks, DSM generation, terrain statistics, multiple controlled sun directions, numerical comparison and passing CI.

This does not mean that no error is possible for every future dataset or geometry. Nor does it mean physical field accuracy, tilted-receiver support, all-mountain generalization or PV-energy accuracy has been established. These boundaries are explicit, not unreported defects.

Stage 02 has now been completed as a separate repeated-runtime benchmark. Its protocol, numerical results, runtime statistics and limitations are reported in [Stage 02 statistical benchmark report](STAGE02_STATISTICAL_REPORT.md). No later stage has been started.


## 9. Stage-02 statistical benchmark (completed)

Stage 02 reran all six fixed real-LiDAR cases and measured 30 paired TASER/Uniform repetitions per case, after three unmeasured warm-ups per method/case. The run produced **180 paired repetitions and 360 timed method calls**; all 180 TASER calls converged and all six cases passed the declared numerical-agreement and deterministic-repeatability gates.

- Mean ray-count reduction: **93.48%**.
- Mean absolute difference from the dense uniform numerical reference: **0.000346965 fraction** (0.03470 percentage points).
- Maximum absolute difference: **0.001300576 fraction** (0.13006 percentage points), below the 0.005-fraction gate.
- Pooled median runtime: **2.7473 s TASER** versus **0.6343 s Uniform**, a **4.331×** TASER/Uniform ratio. TASER was slower in all six individual cases; lower ray counts did not translate into a wall-clock speed advantage on this runner.
- The 95% bootstrap intervals describe runtime variability only. They are not accuracy confidence intervals or field-error intervals; the estimators are deterministic for the fixed inputs.

See the [Stage 02 statistical report](STAGE02_STATISTICAL_REPORT.md), [successful Actions run #1](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334), and [complete run artifact](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065).
