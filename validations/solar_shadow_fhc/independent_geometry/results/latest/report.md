# Independent geometric reference

| Case | Reference | Mahras 31x31 | Absolute error |
|---|---:|---:|---:|
| partial_strip | 0.40000000 | 0.41935484 | 0.01935484 |
| behind_receiver | 0.00000000 | 0.00000000 | 0.00000000 |
| full_cover | 1.00000000 | 1.00000000 | 0.00000000 |
| rotated_wall | 0.20000000 | 0.22580645 | 0.02580645 |
| oblique_sun | 0.42182608 | 0.41935484 | 0.00247124 |

Grid resolutions: [5, 7, 9, 11, 13, 17, 21, 31]. See convergence.csv for per-grid metrics and runtimes.

The analytical implementation uses sunward half-space clipping, parallel projection, a convex hull and Sutherland-Hodgman clipping. It imports no Mahras geometry functions. Metrics are computed against this independent reference, not between repeated production runs.

Limitations: synthetic convex-prism reference only; not field-survey validation; arbitrary OBJ, DEM, obstacle unions, diffuse-sky obstruction and rotating turbines are outside this benchmark.
