# TASER Stage 03 — Comparative Benchmark and Active-Indicator Ablation

**Execution status: PASS**

## Protocol

- Fixed real-LiDAR cases: 6 (three AHN4 and three Glacier Peak solar directions).
- Deterministic methods: 20 measured timings per method/case after 3 unmeasured warm-ups.
- Monte Carlo: 30 independent seeds per case and per budget.
- MC/fixed-grid budgets: 256, 1024, 4096, 16384 rays (the fixed grid uses the largest square not exceeding the requested budget).
- Same Stage-02 DSM mesh, receiver rectangle, sun vector and maximum ray distance are used by all compared methods within a case.
- Runtime intervals: 95% percentile bootstrap; Monte Carlo error intervals are conditional on random seeds for each fixed geometry.

### Reference and inference boundary

The numerical reference is the UniformMidpointGrid fraction in the Stage-02 statistical CSV, recomputed from the exact serialized DSM arrays. This controls the Stage-01 float64 versus Stage-02 float32-serialization discrepancy. It is not field ground truth. Monte Carlo seed replicates characterize random-sampling variability conditional on each fixed geometry; they are not independent sites. No inferential p-values are reported across the six selected cases.

## Active B/D/I ablation

The following configurations are executable. Weight order is (U,B,D,I).

| Configuration | Weights | Cases | Mean absolute difference from dense reference | Mean rays | Mean median runtime (s) | Converged cases |
|---|---|---:|---:|---:|---:|---:|
| TASER_BDI_current_default | weights=[0.25, 0.25, 0.25, 0.25] | 6 | 0.00034696 | 2715 | 2.7736 | 6/6 |
| TASER_B_only | weights=[0.0, 1.0, 0.0, 0.0] | 6 | 0.00034145 | 44235 | 6.9836 | 5/6 |
| TASER_D_only | weights=[0.0, 0.0, 1.0, 0.0] | 6 | 0.00038678 | 43875 | 6.9827 | 5/6 |
| TASER_I_only | weights=[0.0, 0.0, 0.0, 1.0] | 6 | 0.00036492 | 2685 | 2.7668 | 6/6 |
| TASER_B_plus_D | weights=[0.0, 0.5, 0.5, 0.0] | 6 | 0.00036958 | 43935 | 6.9975 | 5/6 |
| TASER_B_plus_I | weights=[0.0, 0.5, 0.0, 0.5] | 6 | 0.00034759 | 2745 | 2.7891 | 6/6 |
| TASER_D_plus_I | weights=[0.0, 0.0, 0.5, 0.5] | 6 | 0.00036492 | 2685 | 2.7708 | 6/6 |

### Ablations not executable

| Configuration | Reason |
|---|---|
| U_only | U_C is identically zero and stochastic/input uncertainty propagation is not implemented. |
| U_plus_B | U_C is identically zero; this would not be a meaningful U ablation. |
| U_plus_D | U_C is identically zero; this would not be a meaningful U ablation. |
| full_U_B_D_I | A full four-indicator ablation cannot be claimed while U_C is disabled. |

A full U/B/D/I ablation is not claimed. U is identically zero in the current implementation; B, D and I are active but have different semantics and limitations. B is a mixed-child sample proxy, D is a parent/child discrepancy estimator, and I is a supplied normalized scalar rather than a physical QoI derivative.

## Competitor comparison across six cases

| Method | Mean absolute difference | RMSE across cases | Mean rays | Mean median runtime (s) | Adaptive converged cases |
|---|---:|---:|---:|---:|---:|
| GeometryAwareAdaptiveQuadtree | 0.00901286 | 0.01334118 | 781 | 2.7409 | 6/6 |
| TASER_BDI_current_default | 0.00034696 | 0.00055811 | 2715 | 2.7736 | 6/6 |
| TASER_B_only | 0.00034145 | 0.00056651 | 44235 | 6.9836 | 5/6 |
| TASER_B_plus_D | 0.00036958 | 0.00057154 | 43935 | 6.9975 | 5/6 |
| TASER_B_plus_I | 0.00034759 | 0.00055830 | 2745 | 2.7891 | 6/6 |
| TASER_D_only | 0.00038678 | 0.00057566 | 43875 | 6.9827 | 5/6 |
| TASER_D_plus_I | 0.00036492 | 0.00056261 | 2685 | 2.7708 | 6/6 |
| TASER_I_only | 0.00036492 | 0.00056261 | 2685 | 2.7668 | 6/6 |
| UniformDenseReference | 0.00000000 | 0.00000000 | 51200 | 0.6770 | — |
| UniformMidpoint_1024_rays | 0.00068297 | 0.00080525 | 1024 | 0.5068 | — |
| UniformMidpoint_16384_rays | 0.00004888 | 0.00006861 | 16384 | 0.5555 | — |
| UniformMidpoint_256_rays | 0.00082765 | 0.00129654 | 256 | 0.4854 | — |
| UniformMidpoint_4096_rays | 0.00030263 | 0.00044506 | 4096 | 0.4951 | — |

## Fixed-budget and Monte Carlo results

The detailed budget-by-case results and all individual MC seeds are stored in CSV files. The MC table below pools the conditional absolute errors across the six fixed cases by budget; this is a descriptive summary and not a spatially independent site-level inferential estimate.

| Budget (rays) | MC seed observations | Mean absolute error | Mean RMSE within case |
|---:|---:|---:|---:|
| 256 | 180 | 0.02055566 | 0.02577173 |
| 1024 | 180 | 0.01086092 | 0.01341657 |
| 4096 | 180 | 0.00576006 | 0.00707170 |
| 16384 | 180 | 0.00240252 | 0.00303381 |

## Per-case metadata and exact reference

| Case | Azimuth | Altitude | Triangles | Dense rays | Dense fraction | Stage-02 reproduction Δ |
|---|---:|---:|---:|---:|---:|---:|
| enschede_centre | 135° | 35° | 50174 | 36864 | 0.499294705 | 1.11e-16 |
| enschede_rigtersbleek | 135° | 35° | 50522 | 36864 | 0.505235460 | 0 |
| tollebeek_rural | 135° | 35° | 50410 | 36864 | 0.510606554 | 0 |
| glacier_peak_az045_el20 | 45° | 20° | 123974 | 65536 | 0.000000000 | 0 |
| glacier_peak_az090_el10 | 90° | 10° | 123974 | 65536 | 0.484497070 | 0 |
| glacier_peak_az225_el10 | 225° | 10° | 123974 | 65536 | 0.519515991 | 0 |

## Acceptance outcome

- six_real_cases_completed: **PASS**
- at_least_20_deterministic_timing_repeats: **PASS**
- at_least_30_monte_carlo_seeds: **PASS**
- stage02_dense_reference_reproduced_exactly: **PASS**
- deterministic_methods_repeat_identically: **PASS**
- all_method_budgets_and_seeds_completed: **PASS**

**Overall execution status: PASS.** PASS indicates complete and reproducible execution, not algorithmic superiority.

## Limitations

- The dense uniform reference uses the same DSM-derived mesh and ray model; it is not independent physical ground truth.
- The six cases are the fixed Stage-01 sites and solar directions; they are not a random sample of all environments.
- The geometry-aware quadtree is an in-house comparator, not an externally validated or state-of-the-art implementation.
- U_C is not implemented; U-related ablation cells remain unavailable.
- I_C is a supplied normalized relevance scalar, not a physical QoI sensitivity derivative.
- B_C is a mixed-child sample proxy; D_C is a parent/child discrepancy estimator, not a guaranteed error bound.
- Runtime measurements describe this GitHub-hosted runner and software environment, not pinned dedicated hardware.
- Triangle-test counts, BVH node visits and process peak RSS are not instrumented by the current ray-tracing core.
- No time-synchronized field-shadow, irradiance, electrical power or energy-yield measurements are included.

## Reproducibility

- Commit: cebe359f4815c66971d203208841f4cecff35d4c
- Branch: feature/solar-structures
- Python: 3.12.16
- NumPy: 2.5.5
- Raw deterministic timed runs: stage03_deterministic_method_measurements.csv.
- Raw Monte Carlo seeds: stage03_monte_carlo_seed_measurements.csv.
- Per-method summary: stage03_method_summary.csv.
- Active-indicator ablation: stage03_ablation_summary.csv.
- Fixed-grid/Monte Carlo budget comparison: stage03_budget_comparison.csv.
