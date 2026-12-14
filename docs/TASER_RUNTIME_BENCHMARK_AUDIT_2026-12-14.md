# TASER — Stage 04 Runtime Benchmark Audit and Reproducible Protocol

**Audit date:** 2026-12-14  
**Branch:** research/taser-stage04-geometry-corrections  
**Scope:** runtime evidence for Stage 02, Stage 03 and Stage 04 geometric methods  
**Status:** Stage 02/03 runtime evidence retained; Stage 04 runtime comparison is **not statistically comparable and is not accepted as a performance result**.

## 1. Executive finding

The manuscript previously described runtime analysis as generally incomplete. That description is too broad: Stage 02 already contains a controlled, paired 30-repeat benchmark on six fixed real-LiDAR cases. Stage 03 also reports repeated timings for its own comparison set. The actual unresolved issue is narrower and more important: Stage 04's GEOS, boundary-quadtree and Genz–Malik timings were collected with unequal repetition counts and different timing boundaries. In particular, some timings exclude the costly projection, clipping and polygon-union preparation. Those measurements cannot support a fair end-to-end speed ranking.

This audit therefore separates:
1. **Accepted comparative runtime evidence:** Stage 02 TASER vs uniform midpoint, under its declared paired protocol.
2. **Descriptive implementation timings:** Stage 03/Stage 04 values, with their own scopes and limitations.
3. **Not yet established:** a fair, repeated, end-to-end Stage 04 comparison among GEOS, boundary quadtree and Genz–Malik.

No missing Stage 04 observations have been reconstructed or fabricated.

## 2. Existing benchmark evidence that remains valid

Stage 02 used the same six fixed cases (three AHN4 scenes and three solar directions over one Glacier Peak tile), identical scene/receiver/sun inputs per pair, three warm-ups per method and case, 30 measured pairs per case, and randomized within-pair method order. This produced 180 paired repetitions and 360 timed method calls. Runtime confidence intervals used 10,000 percentile-bootstrap resamples. The raw artifact and the complete report are linked below.

| Case | TASER median (s) | Uniform median (s) | Median ratio |
|---|---:|---:|---:|
| Enschede centre | 1.8521 | 0.3854 | 4.806× |
| Enschede Rigtersbleek | 1.3889 | 0.4095 | 3.392× |
| Tollebeek rural | 1.7518 | 0.4681 | 3.742× |
| Glacier Peak, azimuth 45°, altitude 20° | 4.3112 | 0.8054 | 5.353× |
| Glacier Peak, azimuth 90°, altitude 10° | 3.6035 | 1.0074 | 3.577× |
| Glacier Peak, azimuth 225°, altitude 10° | 3.6336 | 0.9318 | 3.899× |

Pooled descriptive results: TASER median 2.7473 s; uniform median 0.6343 s; ratio of pooled medians 4.331×. All 30 paired runtime differences in every case had the same direction (TASER slower); the exact two-sided sign-test p-value was 1.863×10⁻⁹ per case. This is evidence for the tested runner and these six fixed cases only, not a population-wide claim.

The mean ray-count reduction of 93.48% must not be described as a wall-clock speedup. The benchmark directly shows that TASER reduced sample-ray count but was slower in elapsed time.

**Primary record:** [Stage 02 statistical report](../validation/taser/real_geometry/STAGE02_STATISTICAL_REPORT.md)  
**Raw observations and derived outputs:** [GitHub Actions artifact 15751272065](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334/artifacts/15751272065)  
**Workflow run:** [GitHub Actions run 47152227334](https://github.com/Japharzadeh/Mahras/actions/runs/47152227334)

### Statistical interpretation

TASER and uniform midpoint are deterministic for a fixed input. Repeated calls estimate runtime variability and verify output repeatability; they do not create independent accuracy samples. Bootstrap intervals in this benchmark apply to runtime statistics only. The six cases are fixed selected scenarios, and three Glacier Peak cases share one source tile; they are not six independent geographic sites.

## 3. Stage 04 results: what can and cannot be concluded

Stage 04 is a separate geometric correction harness and is not the production TASER implementation. Its reported numerical comparisons are:

| Stage 04 component | Numerical result | Permitted interpretation |
|---|---:|---|
| A: projected opaque-triangle footprints + GEOS polygon union | MAE 0.00004686; RMSE 0.00005852; max difference 0.00009283 vs Stage 02 reference | Agreement with the existing numerical reference on the same reconstructed geometry; not physical ground truth |
| B: boundary-aware quadtree, depth 11 | MAE 0.00000076; RMSE 0.00000108; max discrepancy 0.00000200 vs GEOS | Close numerical agreement with GEOS for the tested cases |
| B unresolved-boundary-area bound | maximum 0.001895, below the declared 0.0025 tolerance | A conservative stopping diagnostic under the implementation's stated construction |
| Genz–Malik cubature | MAE 0.00027998; RMSE 0.00033604; max error 0.00050190 vs GEOS | Numerical cross-check for five non-empty cases; the empty-union case was set analytically to zero |

These are numerical agreement results, not runtime rankings. The GEOS operation computes a set-theoretic union area for the restricted projected-footprint model; B and Genz–Malik approximate or independently integrate the same binary union indicator. Any performance comparison must include all method-specific setup and use equivalent input/output contracts.

### Why Stage 04 timing is currently rejected

- GEOS timing repeat counts were unequal: five repetitions for AHN4 cases but only one or two for Glacier Peak cases.
- Genz–Malik timing repetitions varied from three to five.
- The available timing notes do not establish an equal, complete paired observation set for every method and case.
- The reported B and Genz–Malik kernel timings omit the costly GEOS projection/clipping/union preparation needed to construct their shared geometry/boundary representation.
- Therefore, comparing those kernel-only values against a GEOS value that includes different preparation work would compare different computational boundaries.
- The six cases are fixed test cases, not independent samples from a broad terrain population.
- The Stage 04 harness is not merged into the production TASER core; no production performance improvement may be claimed from it.

### 3.1. Descriptive component-cost reconstruction from the six-case CSV

The preserved Stage 04 case-summary CSV contains the per-case median GEOS preparation time, the B kernel time, the Genz–Malik kernel median and the repetition counts for GEOS and Genz–Malik. It does **not** contain the individual raw timing observations, and it does not record a repetition count for the B timing field. The values below therefore permit descriptive cost accounting, not paired inference.

| Case | GEOS projection/clip/union median (s), n | B kernel (s) | A+B sum of component medians (s) | Genz–Malik kernel median (s), n | A+GM sum of component medians (s) |
|---|---:|---:|---:|---:|---:|
| Enschede centre | 1.9635, 5 | 0.7402 | 2.7037 | 0.0546, 5 | 2.0181 |
| Enschede Rigtersbleek | 1.2215, 5 | 0.6190 | 1.8404 | 0.0253, 5 | 1.2468 |
| Glacier Peak 45°/20° (empty) | 5.6459, 2 | 0.0000 | 5.6459 | 0.0000; no cubature | 5.6459 |
| Glacier Peak 90°/10° | 4.1185, 1 | 0.6770 | 4.7955 | 0.0280, 3 | 4.1466 |
| Glacier Peak 225°/10° | 3.8012, 1 | 0.7308 | 4.5319 | 0.0537, 3 | 3.8548 |
| Tollebeek rural | 1.8667, 5 | 0.6616 | 2.5283 | 0.0206, 5 | 1.8873 |

The median of the six GEOS case-level medians is 2.8823 s. The median of the five non-empty B kernel values is 0.6693 s; the median of the five non-empty Genz–Malik kernel medians is 0.0280 s. The median across cases of the arithmetic sums of component medians is 3.6178 s for A+B and 2.9365 s for A+Genz–Malik.

**These arithmetic sums are not observed end-to-end medians.** A median of a sum is not generally equal to the sum of component medians, particularly when observations are not paired and repetition counts differ. They are shown only to expose the omitted preparation cost. The empty Glacier Peak case is especially important: zero B/GM kernel time means the empty-domain precheck returned an analytical zero without running the corresponding numerical integration; it is not evidence that the full geometry pipeline took zero time.

Across the five non-empty cases, B kernel medians are approximately 0.62–0.74 s, while GEOS preparation medians are approximately 1.22–4.12 s. Genz–Malik kernel medians are approximately 0.021–0.055 s, but these still sit on top of the same A geometry preparation. Thus, the very small Genz–Malik kernel value must not be presented as the runtime of the complete Genz–Malik workflow.

The published case summary is preserved at [stage04_case_summary.csv](../validation/taser/stage04/stage04_case_summary.csv). The raw per-repetition Stage 04 observations and the complete Stage 04 source harness were not found in the accessible repository/library artifacts during this audit. Therefore, a new 30-repeat benchmark could not be truthfully rerun from this material alone.

**Decision:** retain Stage 04 timing observations as exploratory diagnostics only. Do not calculate pooled method rankings, confidence intervals, p-values, speedup factors or journal-level performance claims from the unequal/incompletely scoped observations.

## 4. Required fair Stage 04 benchmark

A new run must be generated from the Stage 04 source and the six frozen case inputs. The following contract is the minimum acceptable design.

### 4.1 Methods and equivalent output contract

Benchmark these methods on exactly the same six input cases and return the same quantity (shadowed receiver area or fraction) with the same coordinate system and tolerance contract:

- **GEOS union:** triangle projection, receiver clipping, validity repair if used, polygon union, and final area extraction.
- **Boundary quadtree:** all geometry preparation required to produce the union boundary or equivalent boundary representation, tree construction, adaptive integration and final estimate.
- **Genz–Malik:** all geometry preparation required to construct its indicator/domain, cubature setup, adaptive subdivisions and final estimate.

If a method consumes an already prepared geometry, report that as a separate **kernel-only** benchmark. Do not compare kernel-only timing for one method with end-to-end timing for another.

### 4.2 Timing layers

Record the following clocks independently using a monotonic high-resolution timer (perf_counter_ns):

| Field | Definition |
|---|---|
| t_input_load_s | Read and validate case inputs |
| t_projection_s | Project obstacle geometry to the receiver plane |
| t_clip_s | Clip projected geometry to the receiver |
| t_union_s | Build/repair the union geometry, where applicable |
| t_method_setup_s | Method-specific tree/cubature/index setup |
| t_kernel_s | Numerical integration or geometry-area kernel |
| t_total_s | Complete elapsed time from the common input boundary to the final result |
| peak_memory_bytes | Peak resident memory, measured consistently for every method |
| result_value | Final shadow area or fraction |
| result_status | Converged, empty-domain, budget-exhausted, invalid, or error |

For methods that do not use a stage, record zero and an explicit not-applicable note; do not silently omit the field. The primary performance endpoint is t_total_s. t_kernel_s is secondary and must be labelled kernel-only.

### 4.3 Repetition and pairing

- Six cases, unchanged input hashes and fixed method parameters.
- At least 3 warm-up calls per method and case, excluded from analysis.
- At least 30 measured paired blocks per case.
- In every block, run every method exactly once; randomize method order using a recorded fixed seed.
- Run all methods on the same runner image, CPU allocation, Python and dependency versions.
- Avoid parallel benchmark jobs on the same runner. Record CPU model, logical cores, OS, Python, NumPy, SciPy, Shapely and GEOS versions.
- Record raw nanosecond observations; do not store only averages.
- Repeat the full workflow on at least two fresh CI runners if reproducibility across runner instances is claimed. Otherwise state that inference is conditional on one runner environment.

### 4.4 Statistical analysis

For each case and method, report n, mean, sample SD, median, Q1, Q3, IQR, MAD, minimum, maximum and p95. For each pair of methods, report:

- paired per-block differences in t_total_s;
- paired runtime ratios (analyse log ratios where appropriate);
- median paired ratio and 95% paired bootstrap CI;
- a paired sign test as a direction-consistency supplement, not as the only inferential statistic;
- all failed, timed-out and non-converged observations, without silently dropping them.

Bootstrap resampling must preserve the paired block: resample block indices and carry all method observations in each selected block together. Report case-specific results first. If an aggregate is shown, use equal case weighting or a predeclared workload weighting; do not let the longest case dominate merely because its runtime is larger. Do not treat repeated runs as independent geographic sites.

### 4.5 Correctness gate before performance

A timing observation is eligible only if the method returns a valid finite result and passes its declared numerical acceptance criterion. Report correctness and runtime jointly. Do not discard slow but valid runs. Report budget exhaustion and non-convergence as outcomes, not as missing data.

### 4.6 Raw CSV schema

One row per method execution:

    run_id,commit_sha,runner_id,case_id,input_sha256,method,block,order_position,warmup,seed,python_version,platform,cpu_model,numpy_version,scipy_version,shapely_version,geos_version,t_input_load_s,t_projection_s,t_clip_s,t_union_s,t_method_setup_s,t_kernel_s,t_total_s,peak_memory_bytes,result_value,result_status,error_message

The raw file must be immutable for a completed run. Derived summaries, plots and report must be generated from that raw file by a versioned analysis script and must include its SHA-256 hash.

## 5. Acceptance gates for the rerun

A Stage 04 runtime report may be promoted from exploratory to comparative only when all gates pass:

1. All six cases are present for all methods.
2. At least 30 measured paired blocks per case are present after warm-up.
3. Every method has the same end-to-end timing boundary.
4. Input hashes, source commit, dependency versions and runner details are recorded.
5. Every result has a status and correctness check; failures are visible.
6. Raw observations and derived outputs are committed or archived with permanent provenance.
7. The analysis script reproduces the summary from the raw CSV.
8. The paper clearly distinguishes end-to-end time from kernel-only time.

Until then, Stage 04 runtime remains **not comparable**.

## 6. Manuscript wording approved for the current evidence

> The Stage 02 runtime comparison used 30 paired repetitions per case and three excluded warm-up calls, and therefore provides the principal controlled runtime evidence for the current TASER implementation. In contrast, Stage 04 timings were exploratory: repetition counts differed among cases and methods, and some reported kernel measurements excluded geometry projection, clipping and polygon-union preparation. Consequently, Stage 04 timings are not used to rank GEOS, boundary-quadtree and Genz–Malik methods or to claim a speedup. A fair comparison requires a new paired end-to-end benchmark with identical input boundaries and at least 30 measured blocks per case.

## 7. Repository and manuscript links

- [Stage 02 statistical report](../validation/taser/real_geometry/STAGE02_STATISTICAL_REPORT.md)
- [Stage 02 benchmark implementation](../validation/taser/benchmark_real_geometry_statistical.py)
- [TASER validation workspace](../validation/taser/README.md)

**Final audit status:** Stage 02 runtime analysis is complete within its stated scope. Stage 04 numerical agreement is documented, but Stage 04 runtime comparison remains open and must not be presented as complete until the paired end-to-end rerun is executed from the Stage 04 source and raw inputs.
