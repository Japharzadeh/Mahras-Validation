# TASER Stage 03 — Comparative Benchmark and Active-Indicator Ablation

**Execution status: PASS**

## Protocol
- Six fixed real-LiDAR cases: three AHN4 scenes and three Glacier Peak solar directions.
- 20 measured deterministic timings per method and case, after three unmeasured warm-ups.
- 30 independent Monte Carlo seeds per case and budget.
- Fixed-grid / Monte Carlo budgets: 256, 1,024, 4,096 and 16,384 rays.
- Same Stage-02 DSM mesh, receiver rectangle, sun vector and maximum ray distance within each case.
- Runtime intervals: 95% percentile bootstrap. Monte Carlo intervals are conditional on random seeds for each fixed geometry.

## Reference boundary
The UniformMidpointGrid reference was recomputed from the exact serialized Stage-02 DSM arrays to control the Stage-01 float64 versus Stage-02 float32 serialization discrepancy. It is not field ground truth. Monte Carlo replicates characterize random-sampling variability conditional on each fixed geometry, not independent sites. No inferential p-values are reported across the six cases.

## Active B/D/I ablation

| Configuration | Weights (U,B,D,I) | Mean abs. difference | Mean rays | Mean median runtime (s) | Converged |
|---|---|---:|---:|---:|---:|
| TASER_BDI_current_default | [0.25,0.25,0.25,0.25] | 0.00034696 | 2715 | 2.7915 | 6/6 |
| TASER_B_only | [0,1,0,0] | 0.00043927 | 3195 | 2.8267 | 6/6 |
| TASER_D_only | [0,0,1,0] | 0.00036492 | 2685 | 2.7796 | 6/6 |
| TASER_I_only | [0,0,0,1] | 0.00036492 | 2685 | 2.7776 | 6/6 |
| TASER_B_plus_D | [0,0.5,0.5,0] | 0.00037152 | 2805 | 2.7899 | 6/6 |
| TASER_B_plus_I | [0,0.5,0,0.5] | 0.00034759 | 2745 | 2.7953 | 6/6 |
| TASER_D_plus_I | [0,0,0.5,0.5] | 0.00036492 | 2685 | 2.7999 | 6/6 |

U-only and U-pair ablations were not executable because U_C is identically zero and stochastic/input uncertainty propagation is not implemented. A full U/B/D/I ablation is not claimed. I_C is a supplied normalized relevance scalar, not a physical QoI sensitivity derivative; B_C is a mixed-child sample proxy; D_C is a parent/child discrepancy estimator, not a guaranteed error bound.

## Competitor comparison across six cases

| Method | Mean absolute difference | RMSE | Mean rays | Mean median runtime (s) | Converged |
|---|---:|---:|---:|---:|---:|
| GeometryAwareAdaptiveQuadtree | 0.00901286 | 0.01334118 | 781 | 2.8097 | 6/6 |
| TASER_BDI_current_default | 0.00034696 | 0.00055811 | 2715 | 2.7915 | 6/6 |
| TASER_B_only | 0.00043927 | 0.00061877 | 3195 | 2.8267 | 6/6 |
| TASER_B_plus_D | 0.00037152 | 0.00056472 | 2805 | 2.7899 | 6/6 |
| TASER_B_plus_I | 0.00034759 | 0.00055830 | 2745 | 2.7953 | 6/6 |
| TASER_D_only | 0.00036492 | 0.00056261 | 2685 | 2.7796 | 6/6 |
| TASER_D_plus_I | 0.00036492 | 0.00056261 | 2685 | 2.7999 | 6/6 |
| TASER_I_only | 0.00036492 | 0.00056261 | 2685 | 2.7776 | 6/6 |
| UniformDenseReference | 0.00000000 | 0.00000000 | 51200 | 0.6723 | — |
| UniformMidpoint_1024_rays | 0.00068297 | 0.00080525 | 1024 | 0.4878 | — |
| UniformMidpoint_16384_rays | 0.00004888 | 0.00006861 | 16384 | 0.5621 | — |
| UniformMidpoint_256_rays | 0.00082765 | 0.00129654 | 256 | 0.5143 | — |
| UniformMidpoint_4096_rays | 0.00030263 | 0.00044506 | 4096 | 0.5086 | — |

## Fixed-budget Monte Carlo

| Budget (rays) | Seed observations | Mean absolute error | Mean RMSE within case |
|---:|---:|---:|---:|
| 256 | 180 | 0.02055566 | 0.02577173 |
| 1024 | 180 | 0.01086092 | 0.01341657 |
| 4096 | 180 | 0.00576006 | 0.00707170 |
| 16384 | 180 | 0.00240252 | 0.00303381 |

## Six fixed cases

| Case | Azimuth | Altitude | Triangles | Dense rays | Dense fraction | Stage-02 reproduction Δ |
|---|---:|---:|---:|---:|---:|---:|
| enschede_centre | 135° | 35° | 50174 | 36864 | 0.499294705 | 1.11e-16 |
| enschede_rigtersbleek | 135° | 35° | 50522 | 36864 | 0.505235460 | 0 |
| tollebeek_rural | 135° | 35° | 50410 | 36864 | 0.510606554 | 0 |
| glacier_peak_az045_el20 | 45° | 20° | 123974 | 65536 | 0.000000000 | 0 |
| glacier_peak_az090_el10 | 90° | 10° | 123974 | 65536 | 0.484497070 | 0 |
| glacier_peak_az225_el10 | 225° | 10° | 123974 | 65536 | 0.519515991 | 0 |

## Acceptance
- Six real cases completed: **PASS**
- At least 20 deterministic timing repeats: **PASS**
- At least 30 Monte Carlo seeds: **PASS**
- Stage-02 dense reference reproduced: **PASS**
- Deterministic methods repeat identically: **PASS**
- All method budgets and seeds completed: **PASS**

**Overall execution status: PASS.** PASS indicates complete and reproducible execution, not algorithmic superiority.

## Limitations
- Dense uniform reference uses the same DSM-derived mesh and ray model; it is not independent physical ground truth.
- Six cases are fixed selected scenes, not a random sample of all environments.
- GeometryAwareAdaptiveQuadtree is an in-house comparator, not an externally validated state-of-the-art implementation.
- U_C is not implemented; U-related ablations remain unavailable.
- Runtime measurements describe the GitHub-hosted runner, not pinned dedicated hardware.
- No time-synchronized field-shadow, irradiance, electrical-power or energy-yield measurements are included.

## Reproducibility
- Source repository: `Japharzadeh/Mahras`
- Source branch: `fix/taser-stage03-ablation-priority-fallback`
- Source commit: `516198f69402dfac303bf3ca7ee9703c05bb5119`
- GitHub Actions run: [47229645414](https://github.com/Japharzadeh/Mahras/actions/runs/47229645414)
- Original artifact: [taser-stage03-comparative-ablation-47229645414](https://github.com/Japharzadeh/Mahras/actions/runs/47229645414/artifacts/15789788822)
- Stage-03 job payload commit: `c8881b37da5a4a90ab62ba8aa0747256b68c6990`
- Python 3.12.16; NumPy 2.5.5.
- Raw deterministic timings: `stage03_deterministic_method_measurements.csv`.
- Raw Monte Carlo seed observations: `stage03_monte_carlo_seed_measurements.csv`.
- Per-method, ablation and fixed-budget tables are in the original Actions artifact.
