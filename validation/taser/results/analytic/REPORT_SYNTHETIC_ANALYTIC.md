# TASER analytic benchmark report — SYNTHETIC_ANALYTIC

**Execution date:** 2026-12-03  
**Branch:** feature/solar-structures  
**Benchmark runner source commit:** 826327a7bb94ffeb81ffd2fdf7c3394fe3106ca7  
**Workflow commit containing benchmark step:** ec484bcd80fb174600e679cd5db9077e5c3d2b64  
**Optimized implementation commit tested:** 7e5bb17d5b33850da2053d9e1206d96e5c9909b0  
**GitHub Actions run:** [47090463188](https://github.com/Japharzadeh/Mahras/actions/runs/47090463188)  
**Classification:** SYNTHETIC_ANALYTIC — not LiDAR, not field data.

## 1. Experimental setup

- Receiver: horizontal 1 m × 1 m square at z=0.
- Methods: TASER, UniformMidpointGrid, seeded MonteCarlo and a simple AdaptiveQuadtree baseline.
- Configured fixed-method sample budget: 15,876 samples.
- Random seed base: 20261203; Monte Carlo seeds are incremented by scene.
- Runtime environment: Python 3.12.16, NumPy 2.5.5, Linux x86_64 GitHub-hosted runner.
- TASER settings: absolute tolerance 0.001, max_rays 15,876, max_depth 12, max_cells 4,000.
- Scenes: empty, full opaque roof, analytic vertical wall, and narrow wall placed between coarse quadrature nodes.
- Exact references are derived from analytic geometry; only the two non-trivial wall scenes have non-zero area and meaningful relative-area error.

The benchmark runner produced CSV, JSON manifest and an SVG chart. The raw output is stored alongside this report.

## 2. Error and cost results

### 2.1 Analytic vertical wall

Exact shadow fraction: 0.03867513459481292.

| Method | Estimated fraction | Absolute error | Relative error | Samples/rays | Runtime (s) | Python traced peak (bytes) | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| TASER | 0.0390625000 | 0.0003873654 | 1.0016% | 5,265 | 0.631582 | 157,106 | CONVERGED |
| Uniform midpoint | 0.0403124213 | 0.0016372867 | 4.2334% | 15,876 | 0.070822 | 2,641,896 | FIXED_BUDGET |
| Monte Carlo | 0.0378558831 | 0.0008192515 | 2.1183% | 15,876 | 0.006762 | 2,892,286 | FIXED_BUDGET_SEEDED |
| Adaptive quadtree baseline | 0.0000000000 | 0.0386751346 | 100.0000% | 9 | 0.000808 | 7,512 | CONVERGED |

TASER used approximately 66.8% fewer sample rays than the fixed 15,876-sample methods and produced the smallest error among these four results. However, its measured runtime was about 8.92× the uniform midpoint runtime and about 93.4× the seeded Monte Carlo runtime in this single CI execution. This illustrates that reducing sample count does not automatically reduce wall time.

The simple quadtree baseline falsely stopped after nine samples because its root samples missed the wall. It reported zero shadow even though the analytic shadow fraction is non-zero. This is a negative baseline result and is intentionally retained.

### 2.2 Narrow wall

Exact shadow fraction: 0.0023205080756887753.

| Method | Estimated fraction | Absolute error | Relative error | Samples/rays | Runtime (s) | Python traced peak (bytes) | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| TASER | 0.0022243924 | 0.0000961157 | 4.1420% | 765 | 0.066150 | 28,994 | CONVERGED |
| Uniform midpoint | 0.0025195263 | 0.0001990183 | 8.5765% | 15,876 | 0.074739 | 2,706,552 | FIXED_BUDGET |
| Monte Carlo | 0.0023935500 | 0.0000730419 | 3.1477% | 15,876 | 0.004896 | 2,249,332 | FIXED_BUDGET_SEEDED |
| Adaptive quadtree baseline | 0.0000000000 | 0.0023205081 | 100.0000% | 9 | 0.000799 | 7,944 | CONVERGED |

TASER used 95.2% fewer sample rays than fixed methods and had lower absolute error than the uniform grid. In this one run, it was approximately 11.5% faster than the uniform grid but about 13.5× slower than Monte Carlo. Monte Carlo had the lowest error in this narrow-wall scene for the selected seed. Therefore, the result does not establish that TASER is uniformly more accurate or faster.

### 2.3 Trivial references

For the empty scene (exact fraction 0) and full-roof scene (exact fraction 1), all four methods returned the exact fraction in this run. Relative percentage error is not reported for the zero-reference scene.

## 3. Interpretation and limitations

1. The errors above are absolute/relative errors against analytically computed geometric shadow fractions. They are not percentages of field shadow error, irradiance error, PV power loss or annual yield error.
2. There were four analytic scenes and a single deterministic execution per scene/method in this CI workflow. The benchmark is not a statistical study; no confidence interval, hypothesis test or p-value is appropriate.
3. Monte Carlo uses one fixed seed per scene. Repeated independent seeds are required to estimate its distribution.
4. The quadtree baseline is intentionally simple and can fail by sampling aliasing. It must not be interpreted as a representative result for all adaptive quadtree methods.
5. Python tracemalloc peak omits some native NumPy allocations and does not equal process RSS.
6. Runtime is one GitHub-hosted runner observation. CPU scheduling, cold starts, environment and cache effects can change measured time.
7. This run validates the current horizontal-receiver analytic prototype only. No LiDAR assets, timestamped shadow images, POA sensors, pyranometers or PV output ground truth were used.

## 4. Effect of batching parent/child ray queries

A follow-up code change batches the parent and four child quadrature point sets into one ray-tracing call per cell estimate while preserving their coordinates and weights. Comparing the earlier single CI run with the optimized single CI run:

| Scene | Before batching (s) | After batching (s) | Observed single-run change |
|---|---:|---:|---:|
| Analytic wall | 0.895699 | 0.631582 | 29.5% lower |
| Narrow wall | 0.087281 | 0.066150 | 24.2% lower |

These are single-run observations on GitHub-hosted workers, not statistically controlled speedup estimates. The optimized TASER remains slower than the uniform method in the analytic-wall scene.

## 5. Artifacts and reproduction

- CSV: taser_analytic_benchmark_SYNTHETIC.csv
- Manifest: taser_analytic_benchmark_SYNTHETIC.json
- Figure: taser_analytic_error_SYNTHETIC.svg
- Script: validation/taser/benchmark_analytic.py
- Workflow: .github/workflows/taser-analytic-tests.yml

Re-run from the repository root:

```bash
python validation/taser/benchmark_analytic.py \
  --output-dir validation/taser/results/analytic \
  --sample-budget 15876 \
  --seed 20261203
```

All generated files are intentionally tagged SYNTHETIC_ANALYTIC. They must not be presented as LiDAR or field validation.
