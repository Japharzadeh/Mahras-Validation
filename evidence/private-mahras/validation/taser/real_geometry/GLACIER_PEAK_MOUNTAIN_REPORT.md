# TASER Stage 01 — High-relief mountain extension: Glacier Peak, Washington

**Result: PASS for the declared real-LiDAR geometric acceptance protocol.**  
This report supplements `STAGE01_REPORT.md` and closes the previously missing high-relief terrain dataset in Stage 01. It does not claim independent field-shadow validation, tilted-receiver validation, or PV-energy validation.

## 1. Execution provenance

- Repository: `Japharzadeh/Mahras`
- Branch: `feature/solar-structures`
- Tested commit: `99038b8bbba8fa4ac240add9cca485a3404f145b`
- Workflow: [TASER high-relief Glacier Peak LiDAR validation — run #35](https://github.com/Japharzadeh/Mahras/actions/runs/47123574617)
- Conclusion: **success**
- Workflow unit-test suites: **48 tests passed**
- Real mountain scenes executed: **3 selected sun-direction cases**
- Pipeline failures: **0**
- Artifact: [Download complete run output](https://github.com/Japharzadeh/Mahras/actions/runs/47123574617/artifacts/15730008797)

The run used the actual public NOAA-hosted USGS Glacier Peak airborne LiDAR point cloud. Raw LAZ was downloaded on the ephemeral runner, verified against its byte count and SHA-256 provenance, and was not committed to Git. The artifact includes the GeoPackage tile index, tile-selection manifest, LAZ sidecar provenance, pre-screen results, per-case JSON, and compressed DSM/ground arrays.

## 2. Dataset and tile selection

Source records:
- NOAA Coast PDS / InPort dataset record: https://www.fisheries.noaa.gov/inport/item/58960
- USGS data landing page: https://www.usgs.gov/data/high-resolution-digital-elevation-dataset-glacier-peak-and-vicinity-washington-based-lidar
- NOAA tile index GeoPackage: https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/tileindex_wa2014_glacier_peak_m9042.gpkg
- USGS technical report: https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/supplemental/USGS_Glacier_Peak_LiDAR_Technical_Report.pdf

The NOAA tile index contains **1,403** point-cloud footprints. The selected tile was chosen by a spatial geometry intersection test against the Glacier Peak summit coordinate, not by guessing a tile name.

| Property | Verified value |
|---|---|
| Project | 2014–2015 USGS Glacier Peak LiDAR |
| NOAA work unit | `WA_GlacierPeak_2014` |
| Selected tile | `20140906_WA_GlacierPeak_10UFU4030.copc.laz` |
| Tile contains summit test coordinate | Yes |
| Distance from target point to tile footprint | 0 m |
| Tile representative point / processing centre | `(-121.11237338074807, 48.11225228596562)` |
| Tile-index bounding box (WGS84) | `[-121.1192513072, 48.1078662680, -121.1054942842, 48.1166378733]` |
| LAZ file size | 674,192,676 bytes |
| HTTP status | 200 |
| SHA-256 | `4d6448d3fcf472f77da7696d679fd140a30fcd7f82da8b7ae19712a8480f09e5` |
| Tile-index GeoPackage size | 630,784 bytes |
| Tile-index SHA-256 | `584923a70d7f9ebc6bfa6c35710b471700fe8e447af39cb9853c22377292115c` |

Raw file URL:  
https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/20140906_WA_GlacierPeak_10UFU4030.copc.laz

The tile-index target coordinate is a site-selection anchor. The actual processing window is centred on the selected tile's representative point so the ROI is reproducibly located inside the selected tile footprint.

## 3. Coordinate reference and vertical-datum checks

The LAS/LAZ header declares the compound coordinate system:

`NAD83(CORS96) / UTM Zone 10N + NAVD88 height`

The workflow verifies and records:
- Horizontal coordinate name and full WKT from the LAZ header.
- Horizontal axis units: metre, metre.
- Vertical CRS: NAVD88 height, EPSG:5703.
- Vertical datum: North American Vertical Datum of 1988.
- Vertical units: metre.
- NOAA work-unit metadata: GEOID18.

**CRS caution:** the exact projected horizontal component is represented by the source WKT as `NAD83(CORS96) / UTM Zone 10N` and is not resolved by the processing library to a single projected EPSG identifier. The workflow therefore compares the declared horizontal CRS name/WKT and does not incorrectly relabel it as EPSG:26910. The vertical CRS is separately checked as EPSG:5703.

The original base geographic reference identifier visible in the tile attributes must not be confused with the full projected horizontal CRS of the point cloud.

## 4. Point-cloud ingestion and DSM/DTM geometry

Processing settings:
- ROI: 500 m × 500 m, centred on the selected tile representative point.
- Raster spacing: 2 m.
- Raster dimensions: 250 × 250 cells.
- Point-cloud reader: chunked LAS/LAZ streaming, up to 1,000,000 points per chunk.
- DSM: first returns in configured surface classes 1–6 and 17.
- Ground surface: LAS classification 2 only.
- Noise class 7 is excluded from DSM/DTM surface generation.
- Incomplete 2×2 raster quads containing NoData are not triangulated.
- Output geometry: 2.5D first-return upper surface, converted into triangles.

| Input/geometry statistic | Result |
|---|---:|
| Total points in LAZ header | 115,545,397 |
| Points inside 500 m × 500 m ROI | 29,841,899 |
| First returns used in DSM | 8,961,256 |
| Class-2 ground returns | 3,461,297 |
| Class histogram in ROI — class 1 | 12,126,044 |
| Class histogram in ROI — class 2 | 3,461,297 |
| Class histogram in ROI — class 7 | 14,254,558 |
| Valid DSM cells | 62,496 / 62,500 (99.994%) |
| Valid ground cells | 62,466 / 62,500 (99.946%) |
| DSM-derived obstacle triangles | 123,976 |

Class 1 is retained as an unclassified/other first-return surface class in the DSM, not asserted to be a pure building class. Class 7 noise returns are excluded. This distinction matters because the source contains a large number of class-1 points; the resulting geometry is a first-return surface approximation rather than a semantically complete building/vegetation model.

## 5. Measured terrain relief and slope

Terrain metrics are computed from the class-2 ground grid. A 3×3 valid-neighbour mean is applied before central finite differences. Cells without sufficient valid neighbourhood support are excluded from slope statistics; no NoData gap is bridged.

| Terrain metric | Measured value |
|---|---:|
| Ground elevation minimum in ROI | 2,932.53 m |
| Ground elevation p05 | 2,971.34 m |
| Ground elevation median | 3,092.20 m |
| Ground elevation p95 | 3,199.23 m |
| Ground elevation maximum in ROI | 3,213.47 m |
| Relief p95–p05 | **227.89 m** |
| Slope median | 35.87° |
| Slope p90 | 52.76° |
| Slope p95 | **60.40°** |
| Maximum measured slope | 82.51° |
| Fraction of valid slope cells ≥10° | 94.68% |
| Fraction of valid slope cells ≥20° | 86.70% |
| Fraction of valid slope cells ≥30° | 66.05% |

The predeclared mountain-data gates were slope p95 ≥12° and relief p95–p05 ≥30 m. Both passed by a substantial margin. This is measured terrain variation in the chosen Glacier Peak ROI, not an assumption inferred from the mountain's name or nominal summit height.

## 6. Predeclared solar-direction screening

The first set of three hand-selected directions was not adequate: two of the directions generated an unshaded patch after the processing centre was corrected to the selected tile representative point. Rather than relaxing the acceptance criteria, the workflow was upgraded to screen a fixed grid of:

- 8 grid azimuths: 0°, 45°, 90°, 135°, 180°, 225°, 270°, 315°.
- 4 solar altitudes: 10°, 20°, 30°, 40°.
- Total: **32** controlled sun directions.
- For each direction: 70 eligible receiver patches were screened using a 9×9 ray grid per patch.
- The same prepared triangle BVH is reused across screening directions.
- This is site/direction preselection only; it is not included in the TASER-versus-reference accuracy score.

The deterministic selection rule:
1. Select the two partial-shadow directions (pilot fraction 0.10–0.90) closest to 0.50, preferring different azimuths and more partial-shadow candidate patches.
2. Select one unshaded/fully shaded saturation control from the remaining screened directions when available.
3. Run full TASER and a 256×256 uniform ray reference for those three selected directions.
4. Require at least two final partial-shadow cases and allow at most one saturated control.

Selected cases:

| Selected case | Pilot fraction | Partial-shadow candidates among 70 | Selection |
|---|---:|---:|---|
| Azimuth 225°, altitude 10° | 0.518519 | 6 | Partial-shadow case |
| Azimuth 90°, altitude 10° | 0.481481 | 3 | Partial-shadow case |
| Azimuth 45°, altitude 20° | 0.000000 | 0 | Unshaded control / fallback |

The full 32-direction table is in `results/sun_direction_prescreen.json` inside the workflow artifact.

## 7. Full-resolution TASER results on the real mountain LiDAR mesh

Common comparison settings:
- Horizontal receiver: 5 m × 5 m.
- Receiver height: 1.8 m above local median ground.
- Receiver-patch local ground relief limit: 2 m (all selected patches passed).
- Dense uniform reference: 256 × 256 = 65,536 rays per direction.
- TASER maximum absolute-error tolerance: 0.0025.
- Independent numerical acceptance threshold: absolute difference from dense uniform ≤0.005 in shadow fraction.
- Required TASER status: `CONVERGED`.

| Solar case | TASER fraction | Uniform fraction | Absolute difference | Difference (percentage points) | TASER rays | Uniform rays | Ray reduction | TASER time (s) | Uniform time (s) | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 225° / 10° | 0.51943706 | 0.51950073 | 0.00006367 | 0.00637 pp | 3,465 | 65,536 | 94.71% | 3.552 | 0.912 | CONVERGED |
| 90° / 10° | 0.48579765 | 0.48445129 | 0.00134635 | 0.13464 pp | 765 | 65,536 | 98.83% | 3.574 | 0.997 | CONVERGED |
| 45° / 20° | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000 pp | 45 | 65,536 | 99.93% | 4.235 | 0.797 | CONVERGED |

Across the three selected directions:
- Mean absolute difference from dense uniform: **0.00047001** in shadow fraction (0.04700 percentage points).
- Maximum absolute difference: **0.00134635** (0.13464 percentage points).
- Mean reduction in ray count relative to the 65,536-ray reference: **97.83%**.
- Mean measured TASER/uniform runtime ratio: **4.27× slower for TASER**.

The runtime penalty is explicit and important: the lower ray count did not translate into lower wall-clock runtime in this implementation. The results demonstrate fewer rays and close numerical agreement on this mesh, not a practical speedup.

The 45°/20° run is an unshaded control: both methods returned zero for the selected receiver and mesh. It is not counted as a partial-shadow case. It does not prove that no infinitesimally narrow shadow exists anywhere in the continuous scene; both methods have finite spatial sampling.

## 8. Acceptance result

All declared mountain-stage gates passed:

| Gate | Requirement | Result |
|---|---:|---:|
| Real LAZ input | Public real point cloud, tile footprint selected | PASS |
| CRS | Embedded horizontal CRS recorded; vertical datum checked | PASS |
| Data integrity | Downloaded size and SHA-256 recorded | PASS |
| Ground coverage | Sufficient class-2 return coverage | PASS |
| Mountain slope | slope p95 ≥12° | 60.40° — PASS |
| Mountain relief | relief p95–p05 ≥30 m | 227.89 m — PASS |
| Receiver patch | local ground relief ≤2 m | 1.23–1.94 m — PASS |
| Solar coverage | 3 complete directions, ≥2 partial-shadow cases | 2 partial + 1 unshaded control — PASS |
| TASER convergence | all three statuses `CONVERGED` | 3/3 — PASS |
| Numerical agreement | absolute difference ≤0.005 | max 0.00134635 — PASS |
| Execution failures | zero | 0 — PASS |

The GitHub Actions job completed successfully and uploaded the final artifacts. The current mountain-stage code has a pre-screen direction grid, a deterministic selector, a shared BVH for the pre-screen, explicit CRS validation and tests for the direction-selection/acceptance rules.

## 9. What this closes — and what remains outside Stage 01

### Closed in Stage 01

- Three real AHN4 scenes with urban, business-area and rural/residential geometry.
- One actual high-relief Glacier Peak airborne LiDAR tile.
- DSM/ground rasterization from actual classified LAS/LAZ point returns.
- Horizontal and vertical CRS/datum provenance checks.
- Measured high-relief terrain slope and relief.
- Multiple solar-direction screens and three full-resolution solar cases.
- Numerical cross-check against a dense uniform grid.
- CI execution, reproducibility metadata, checksums and retained artifacts.

### Explicit limitations (not hidden by the PASS label)

1. Only one high-relief mountain project/tile has been tested. It is not evidence that every alpine, forested, glaciated, rocky or urban-mountain geometry behaves identically.
2. The current adaptive TASER core still uses a **horizontal rectangular receiver**. This run does not validate tilted PV modules or terrain-following receiver surfaces.
3. Obstacles are represented by a 2.5D first-return DSM surface. It is not a watertight building/terrain solid and does not fully represent overhangs, vertical facades, caves, undercuts or sub-canopy structure.
4. The dense uniform grid uses the same derived mesh and ray model. It is a numerical reference, not independent observed shadow truth.
5. The sun vectors are controlled azimuth/altitude cases selected by a predeclared geometry screen. They are not timestamp-derived astronomical positions, and no seasonal time series is claimed.
6. No synchronized field shadow photographs, surveyed panel geometry, pyranometer/POA measurements, PV DC power, inverter data or energy-yield measurements were used.
7. The measured runtime remains slower than the uniform reference; Stage 02 must quantify this under repeated runs and matched budgets.

## 10. Stage-01 conclusion

**The real LiDAR geometry-validation scope is now completed across the three AHN4 scenes and one measured high-relief Glacier Peak scene.** The mountain dataset passes the declared terrain, CRS, data-integrity, convergence, multi-direction coverage and numerical-agreement gates.

This is not a claim that every possible input is error-free or that physical/energy validation has been completed. The remaining receiver-orientation and field/energy limits are explicit scope boundaries for later implementation and Stage 05, not hidden failures in this real-geometry dataset run.

The next numbered task remains **Stage 02 — statistical benchmarking**. It has not been started by this report.
