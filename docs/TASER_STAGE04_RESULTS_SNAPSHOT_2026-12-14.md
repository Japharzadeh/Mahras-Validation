# TASER Stage 04 — Results snapshot (2026-12-14)

**Branch:** `research/taser-stage04-geometry-corrections`  
**Evidence class:** descriptive Stage 04 measurements; not a controlled 30-repeat paired runtime benchmark.  
**Source table:** [stage04_case_summary.csv](../../validation/taser/stage04/stage04_case_summary.csv)  
**Runtime audit:** [TASER_RUNTIME_BENCHMARK_AUDIT_2026-12-14.md](../TASER_RUNTIME_BENCHMARK_AUDIT_2026-12-14.md)

## 1. Numerical agreement across six fixed cases

The six-case summary records the GEOS projected/clipped polygon-union estimate (A), the boundary-aware quadtree estimate (A+B), and the Genz–Malik estimate. These are the currently archived Stage 04 results, not newly executed observations.

| Comparison | MAE | RMSE | Maximum absolute difference |
|---|---:|---:|---:|
| A (GEOS) vs Stage 02 reference | 0.00004686 | 0.00005852 | 0.00009283 |
| A+B quadtree vs A | 0.00000076 | 0.00000108 | 0.00000200 |
| Genz–Malik vs A (five non-empty cases) | 0.00027998 | 0.00033604 | 0.00050190 |

The maximum recorded unresolved boundary-area bound for A+B is approximately 0.001895, below the declared 0.0025 tolerance. The boundary side-offset consistency check contains 129 samples across five non-empty cases, with zero recorded membership disagreements. This is an internal consistency check, not independent field or ray-tracing validation.

## 2. Existing component timing observations

The CSV contains unequal timing repetition counts and different timing scopes. GEOS projection/clip/union medians were recorded 1–5 times depending on case; Genz–Malik medians 2–5 times; the A+B runtime is a single reported value per case without a corresponding repeat-count field. Some kernel timings exclude shared geometry preparation.

Consequently, these values are retained as descriptive component timings only. They must not be used to claim a fair end-to-end speed winner or to construct confidence intervals / paired significance tests.

## 3. Required next benchmark

A valid Stage 04 comparison still requires the source harness and the original six case inputs to run, on one controlled runner:

- three warm-up executions per method and case;
- 30 paired measured blocks per case, with randomized method order within each block;
- identical end-to-end timing boundaries for GEOS, A+B quadtree and Genz–Malik;
- raw per-run observations and environment/version metadata;
- paired-block bootstrap 95% confidence intervals and paired statistical tests;
- multiplicity handling for the planned pairwise comparisons.

The current repository snapshot does **not** contain the complete executable harness and raw case inputs needed to claim that this benchmark has been completed. No missing observations, confidence intervals, or p-values have been fabricated.

## 4. Interpretation limits

The six cases are fixed test cases (three AHN4 scenes and three sun directions over one Glacier Peak tile), not six independent geographic sites. The results support numerical comparisons on these cases only. They do not establish physical field accuracy, irradiance accuracy, or production-pipeline integration.

