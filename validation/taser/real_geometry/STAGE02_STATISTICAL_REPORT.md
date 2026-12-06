# TASER Stage 02 — Statistical Benchmark on Real LiDAR Geometry

**Status: PASS — 30 paired repetitions completed for each of six fixed real-LiDAR cases.**

## 1. Execution provenance

- Repository: \`Japharzadeh/Mahras\`
- Branch: \`feature/solar-structures\`
- Benchmark commit: \`6cc3795143a8ac33c748451d7224455cb697c373\`
- GitHub Actions run #1: [TASER Stage 02 — 30-repeat real LiDAR statistical benchmark](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334)
- Run conclusion: **success**
- Workflow artifact: [download complete Stage 02 artifact](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065)
- Artifact size: 1,523,951 bytes
- Artifact expiry: 2027-01-02
- Python: 3.12.16
- NumPy: 2.5.5

The workflow re-downloaded the three AHN4 LAZ tiles, rebuilt their three real-geometry cases, rediscovered and downloaded the NOAA-hosted USGS Glacier Peak tile, and rebuilt the same three mountain solar cases used in Stage 01. Download sidecars preserve source URLs, sizes and checksums. The raw LAZ assets remain outside Git.

## 2. Statistical design

The benchmark uses six fixed cases: three AHN4 scenes and three Glacier Peak solar directions. The TASER and uniform reference methods receive the same receiver, DSM-derived triangle mesh, solar vector, ray-distance limit and numerical configuration in each case.

- 30 measured paired repetitions per case and method.
- Three warm-up calls per method and case, excluded from measured observations.
- 180 paired repetitions across six cases and 360 timed method calls.
- Method order randomized inside each pair, with a fixed recorded scheduling seed.
- Runtime statistics: mean, sample standard deviation, median, quartiles, IQR, median absolute deviation, minimum, maximum and p95.
- 95% confidence intervals: 10,000-replicate percentile bootstrap for runtime means, medians and paired ratios.
- Paired runtime contrast: two-sided exact sign test.
- Output invariance, ray-count invariance, TASER convergence and Stage-01 reproduction were checked for every repeated case.

### Important statistical boundary

The current TASER adaptive estimator and the uniform midpoint reference are deterministic for fixed inputs. Repeating an unchanged deterministic calculation 30 times does **not** create 30 independent accuracy estimates. Therefore, the confidence intervals in this report quantify **runtime variability only**; they are not confidence intervals for shadow-fraction accuracy or physical model error. The shadow fractions are reported as deterministic numerical cross-checks against the dense uniform method on the same DSM-derived mesh. That reference is not independently observed field truth.

The exact sign test describes the consistency of the paired runtime direction. Its p-value does not account for possible temporal autocorrelation or changes in runner load across successive pairs.

## 3. Per-case runtime results

The ratio column is TASER median runtime divided by Uniform median runtime; values above 1 mean TASER is slower.

| Case | TASER median s (95% CI) | Uniform median s (95% CI) | TASER / Uniform (95% CI) | Sign-test p |
|---|---:|---:|---:|---:|
| Enschede centre | 1.8521 (1.8449–1.8574) | 0.3854 (0.3835–0.3884) | 4.806 (4.773–4.831) | 1.863e-09 |
| Enschede Rigtersbleek | 1.3889 (1.3857–1.3935) | 0.4095 (0.4067–0.4127) | 3.392 (3.356–3.426) | 1.863e-09 |
| Tollebeek rural | 1.7518 (1.7450–1.7552) | 0.4681 (0.4663–0.4754) | 3.742 (3.665–3.761) | 1.863e-09 |
| Glacier Peak — az 45°, alt 20° | 4.3112 (4.2973–4.3178) | 0.8054 (0.7992–0.8132) | 5.353 (5.317–5.371) | 1.863e-09 |
| Glacier Peak — az 90°, alt 10° | 3.6035 (3.5933–3.6242) | 1.0074 (1.0022–1.0110) | 3.577 (3.568–3.588) | 1.863e-09 |
| Glacier Peak — az 225°, alt 10° | 3.6336 (3.6166–3.6385) | 0.9318 (0.9243–0.9349) | 3.899 (3.884–3.933) | 1.863e-09 |

All 30 paired differences in each case had the same sign: TASER runtime exceeded Uniform runtime. The reported two-sided exact sign-test p-value is 1.863×10⁻⁹ in each case.

## 4. Ray-count and numerical agreement

| Case | TASER mean rays | Uniform rays | Ray reduction | TASER fraction | Uniform fraction | Absolute difference | Difference (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Enschede centre | 4,905 | 36,864 | 86.69% | 0.499461986 | 0.499294705 | 0.000167282 | 0.016728 |
| Enschede Rigtersbleek | 4,365 | 36,864 | 88.16% | 0.505496178 | 0.505235460 | 0.000260718 | 0.026072 |
| Tollebeek rural | 2,745 | 36,864 | 92.55% | 0.510880835 | 0.510606554 | 0.000274281 | 0.027428 |
| Glacier Peak — az 45°, alt 20° | 45 | 65,536 | 99.93% | 0.000000000 | 0.000000000 | 0.000000000 | 0.000000 |
| Glacier Peak — az 90°, alt 10° | 765 | 65,536 | 98.83% | 0.485797647 | 0.484497070 | 0.001300576 | 0.130058 |
| Glacier Peak — az 225°, alt 10° | 3,465 | 65,536 | 94.71% | 0.519437060 | 0.519515991 | 0.000078931 | 0.007893 |

Across the six cases:
- Mean absolute difference from the uniform numerical reference: **0.000346965 fraction**, or **0.034696 percentage points**.
- Maximum absolute difference: **0.001300576 fraction**, or **0.130058 percentage points**.
- Mean ray-count reduction: **93.48%**.
- Every case is within the predeclared absolute difference gate of 0.005 fraction (0.5 percentage points).

Both methods' shadow fractions and ray counts were exactly invariant across all 30 repetitions in each fixed case; the observed repeatability range was zero.

## 5. Aggregate runtime

Pooling the 180 observations per method across the six cases:

| Metric | TASER | Uniform midpoint |
|---|---:|---:|
| Mean runtime | 2.7620 s | 0.6777 s |
| Median runtime | 2.7473 s | 0.6343 s |
| Sample standard deviation | 1.1296 s | 0.2861 s |
| p95 runtime | 4.3180 s | 1.0136 s |
| 95% bootstrap CI for mean | 2.5996–2.9271 s | 0.6377–0.7205 s |
| 95% bootstrap CI for median | 1.8556–3.5977 s | 0.4699–0.8036 s |

The ratio of pooled medians is **4.331×** (TASER / Uniform). It is a pooled descriptive comparison across these six deliberately selected cases; the per-case ratios above are the more informative comparisons.

### Interpretation

The benchmark confirms a substantial reduction in ray count (mean 93.48%), but **does not demonstrate a wall-clock speed advantage**. TASER was slower in all six cases, with per-case median runtime ratios from approximately 3.39× to 5.35×. This indicates that the current adaptive method's overhead exceeds the time saved by tracing fewer rays on these tested geometries. Any performance claim must distinguish ray-count reduction from elapsed-time reduction.

## 6. Acceptance outcome

| Gate | Result |
|---|---|
| Six fixed real-LiDAR cases completed | PASS |
| At least 30 measured paired repetitions per case | PASS — 30 each |
| Total paired repetitions | PASS — 180 |
| Total measured method calls | PASS — 360 |
| Three warm-up repetitions excluded per method/case | PASS |
| All TASER calls converged | PASS — 180 / 180 |
| Shadow-fraction and ray-count repeatability | PASS — exact repeatability |
| Agreement with dense uniform reference ≤0.005 fraction | PASS — maximum 0.001300576 |
| Reproduction of Stage-01 TASER values within 0.005 fraction | PASS |
| Workflow and artifact generation | PASS |

**Overall Stage 02 status: PASS for the declared repeated-runtime and deterministic numerical-agreement scope.**

## 7. Limitations

1. Repeated deterministic calls measure implementation repeatability and runtime variation; they do not establish stochastic accuracy uncertainty.
2. The six cases are selected Stage-01 scenes and solar directions, not a random sample of all terrain, solar conditions or receiver geometries.
3. The dense uniform reference uses the same DSM-derived mesh and ray model; it is not an independent field-shadow ground truth.
4. Wall-clock measurements are specific to this GitHub-hosted runner and its software environment.
5. The tested core still supports a horizontal receiver and direct-beam opaque-triangle geometry only.
6. No time-synchronized field shadow photographs, measured irradiance, electrical output or energy yield are included.

## 8. Reproducibility and files

- Benchmark implementation: [benchmark_real_geometry_statistical.py](../benchmark_real_geometry_statistical.py)
- Statistical tests: [test_taser_real_geometry_statistical.py](../../../tests/test_taser_real_geometry_statistical.py)
- Workflow: [taser-stage02-statistical-benchmark.yml](../../../.github/workflows/taser-stage02-statistical-benchmark.yml)
- Successful Actions run: [run 47152227334](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334)
- Full artifact (includes raw 360 timed observations, per-case summary, accuracy CSV, JSON manifest, SVG chart, rebuilt geometries and input provenance): [artifact 15751272065](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065)

The benchmark artifact is retained by GitHub until 2027-01-02. The report is committed separately so the principal results remain available after artifact expiry.
