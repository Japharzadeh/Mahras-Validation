# TASER experimental methodology and validation protocol

**Revision:** 1.2  
**Date:** 2026-12-03  
**Status:** protocol and analytic synthetic benchmark runner implemented; LiDAR and field datasets have not yet been acquired.

## 1. Validation levels

The project must maintain three distinct validation levels.

### A. Analytic geometric validation

Use scenes with exact geometric references:
- empty obstacle scene: \(q=0\);
- full opaque occlusion: \(q=1\);
- vertical walls with polygonally derived shadow area;
- narrow obstacles placed between coarse quadrature nodes;
- obstacles behind the receiver;
- multi-obstacle overlaps and input-order permutations.

The exact reference must be computed independently from the implementation under test. Report absolute error in dimensionless shadow fraction and relative percentage only when the exact reference is non-zero. These are synthetic mathematical tests, not LiDAR validation.

### B. LiDAR geometry validation

LiDAR is used to reconstruct obstacle/terrain geometry, not to label time-dependent shadow. Before use:
- record the provider, collection, tile, epoch, licence and access terms;
- record SHA-256, file size, format, sensor, survey time and classification fields;
- record horizontal CRS, vertical CRS/datum, units and transformation pipeline;
- validate registration against independent checkpoints where available;
- preserve NoData and unclassified points explicitly;
- define ground/vegetation/building filters and report their parameters;
- create DSM/DTM/mesh at declared resolutions;
- quantify resolution, point density and vertical uncertainty;
- keep a spatially independent test region or tile.

The current TASER adaptive receiver is horizontal, axis-aligned and located at z=0. Therefore LiDAR geometry cannot yet be passed through a general tilted receiver or full terrain pipeline without further implementation. No LiDAR dataset is downloaded in this revision.

### C. Time-synchronized physical shadow / irradiance validation

A credible field experiment requires independent references with synchronized timestamps:
- surveyed receiver/panel geometry and panel pose;
- independently surveyed obstacle geometry;
- solar time, timezone and position calculation;
- calibrated DNI/DHI/GHI and/or POA pyranometer;
- timestamped camera images or sky images with independently labelled shadow masks;
- panel DC/AC power only when module/string topology, inverter clipping and other losses are documented.

A LiDAR point cloud, a DSM derived from the same LiDAR, or a simulated mask produced from the same mesh is not independent temporal shadow ground truth.

## 2. Dataset acquisition and provenance

The dataset register is stored in docs/TASER_dataset_register_2026-12-03.md. Candidate datasets:
- H3D for dense urban point clouds and textured meshes, subject to registration/access terms;
- AHN4 for 0.5 m national DSM/DTM raster analysis, not raw point-cloud interchange;
- USGS 3DEP for project-specific LAS/LAZ and quality-level comparisons;
- DALES for aerial LiDAR object-class/vegetation/building analysis, subject to the non-commercial terms on the labelled dataset.

No candidate in this register has been downloaded or processed for TASER in this revision.

The downloader at validation/taser/dataset_fetch.py accepts a curated JSON manifest containing explicit HTTPS asset URLs. It provides retry, atomic writing, optional SHA-256/size validation, cache, source URL/version/date metadata and path-traversal rejection. It does not discover download URLs or bypass registration/payment/access barriers. The downloader unit tests use mocked responses and do not imply any remote dataset was downloaded.

Recommended storage separation:
- validation/taser/datasets/raw/ — immutable source assets, not committed to Git for large datasets;
- validation/taser/datasets/processed/ — derived surfaces, with manifests;
- validation/taser/results/ — per-run machine-readable outputs;
- validation/taser/figures/ — derived figures;
- validation/taser/reports/ — human-readable reports.

## 3. Analytic synthetic benchmark implemented

Script: validation/taser/benchmark_analytic.py  
Workflow: .github/workflows/taser-analytic-tests.yml  
Seed base: 20261203  
Nominal budget for fixed-budget methods: 15,876 samples  
Receiver: 1 m × 1 m horizontal square  
Scenes: empty, full roof, analytic wall, narrow wall.

Methods:
1. TASER adaptive estimator;
2. Uniform midpoint grid;
3. seeded Monte Carlo;
4. simple adaptive quadtree baseline based on mixed 3×3 samples.

The quadtree is an intentionally simple reference implementation, not a production-quality competitor. In the analytic wall and narrow-wall scenes, it can miss the shadow in its root samples and stop with zero estimated shadow. This is a relevant negative result and must remain visible.

The benchmark writes CSV, JSON manifest and SVG chart. Filenames include SYNTHETIC. The CI artifact is retained for 30 days. Runtime and memory are measured per method, but a single CI run is not a robust performance study. Python tracemalloc peak omits some native NumPy allocations and does not equal process RSS.

### Required future benchmark controls

For publication-grade performance comparisons:
- run a warm-up pass;
- run at least 20 independent repeats per case/method on a pinned machine;
- randomize method order or use paired blocks;
- report median, IQR, mean, SD and bootstrap confidence intervals;
- report CPU model, RAM, OS, Python/NumPy versions and thread settings;
- measure process RSS or peak resident memory in addition to Python tracing;
- record BVH build time, ray traversal time, triangle intersection counts and total wall time;
- match geometry, sun vectors, tolerance and the number of unique receiver sample locations;
- report both equal sample budget and equal target error comparisons;
- avoid treating neighboring pixels, cells or timestamps as independent replicates.

## 4. Metrics

For \(N\) independent reference comparisons with estimate \(\hat y_i\) and reference \(y_i\):

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|\hat y_i-y_i|
\]

\[
RMSE=\sqrt{\frac{1}{N}\sum_{i=1}^{N}(\hat y_i-y_i)^2}
\]

For binary masks, with TP, FP and FN:

\[
Precision=\frac{TP}{TP+FP},\quad
Recall=\frac{TP}{TP+FN}
\]

\[
F1=\frac{2\,Precision\,Recall}{Precision+Recall}
\]

\[
IoU=\frac{TP}{TP+FP+FN}
\]

For reference shadow area \(A_r\) and estimated shadow area \(A_e\):

\[
ShadowAreaError=|A_e-A_r|
\]

\[
RelativeAreaError(\%)=
100\frac{|A_e-A_r|}{A_r}
\]

Relative area error is undefined when \(A_r=0\); report absolute error only in that case.

Boundary metrics such as symmetric Hausdorff distance and HD95 must be computed between independently labelled, spatially registered boundaries and reported in metres or pixels with a documented scale. For irradiance, MAE/RMSE are in W/m². For energy, report the measurement interval and Wh/kWh units. MAPE must be omitted where the reference is zero or close to zero.

Runtime is wall-clock seconds on a specified machine. Ray count must distinguish sample locations from ray-triangle tests. Memory must identify whether it means Python allocations, process RSS, or GPU memory.

## 5. Statistical analysis protocol

- Treat site/day/tile as the independent sampling unit where observations are spatially/temporally clustered.
- Use paired comparisons when each method processes the same scene/time/reference.
- Use block bootstrap resampling by site/day or independent acquisition, not naive per-pixel bootstrap.
- For paired, non-normal error differences, use Wilcoxon signed-rank only when the paired differences and sample design justify it; otherwise use a paired permutation test.
- For multiple methods, scenarios or ablations, use Holm adjustment or a predeclared hierarchical analysis.
- Report effect size, confidence interval, sample size and raw distribution summaries, not only p-values.
- If only one synthetic scene or one seed is available, do not report inferential p-values.

No confirmatory statistical comparison has been executed in this revision because only one deterministic analytic benchmark run has been completed.

## 6. Ablation design

Minimum configurations:
1. no adaptive indicators / uniform baseline;
2. U only;
3. B only;
4. D only;
5. I only;
6. U+B;
7. U+D;
8. B+D;
9. full U+B+D+I.

Further leave-one-out runs should remove one component from the full model. Weights must be preregistered or tuned on a development split and frozen before the test split.

Current status:
- U is not implemented and is identically zero;
- B is a sampled mixed-child proxy;
- D is a parent/child discrepancy estimator;
- I is a supplied normalized relevance scalar, not an energy derivative.

Therefore a scientifically meaningful full U/B/D/I ablation is not yet possible. Only a priority-weight unit test is present; it proves that the I scalar affects the ranking, not that I improves field accuracy.

## 7. Physical model sequence

The following capabilities require separate implementations and tests before they may be claimed:
1. general receiver parameterization or triangulated receiver surface;
2. receiver normal and surface-area integration;
3. LiDAR/DSM/DTM preprocessing with CRS and vertical datum audit;
4. finite solar disc integration for penumbra;
5. diffuse-sky directional radiance and visibility;
6. ground-reflected irradiance;
7. vegetation transmittance or leaf-area radiative model;
8. module/string/bypass-diode and inverter coupling;
9. synchronized POA and power validation.

The current implementation only returns geometric direct-beam area fraction for one horizontal rectangular receiver with opaque triangles and a point Sun.

## 8. Reproducibility checklist

For every run, store:
- run ID, commit SHA, code version and command;
- dataset IDs, licenses, checksums and source versions;
- CRS, vertical datum, units and transformation pipeline;
- geometry preprocessing and classifications;
- receiver dimensions/orientation and sun vector/timestamps;
- method, budgets, tolerances, weights, seed and random generator;
- Python, OS, NumPy, CPU/RAM and thread configuration;
- raw CSV/JSON, plots, metrics and stopping status;
- runtime and memory measurement definitions.

## 9. Current evidence boundary

- 17 deterministic TASER geometry tests pass in GitHub Actions.
- 6 dataset-downloader tests pass with mocked HTTPS responses.
- Analytic benchmark runner completed on GitHub Actions and produced a SYNTHETIC CSV, JSON manifest and SVG chart.
- No LiDAR assets were downloaded.
- No synchronized camera, POA, pyranometer or PV power ground truth was used.
- No publication-grade repeated-run or inferential statistical analysis has been conducted.
- No general claim of superiority, error reduction in field conditions, or energy-yield accuracy is supported at this stage.
