# TASER Stage 04 — geometric corrections and Genz–Malik

**Evidence status:** completed derived numerical assessment on the six fixed Stage 02 LiDAR geometries. This is a standalone validation harness; it is **not** a production-core merge of A/B into `solar/taser_adaptive.py`.

## Methods

- **A — GEOS footprint union:** project the opaque DSM triangles along the point-sun vector, clip the projected polygons to the horizontal receiver rectangle, and dissolve overlaps with Shapely/GEOS.
- **B — boundary-guided quadtree:** use the boundary of A's union to refine cells intersecting the discontinuity. Non-boundary cells have constant indicator and are classified using an interior point. At maximum depth, the total area of terminal boundary cells is retained as a conservative unresolved-area bound.
- **A+B:** the combined estimator, i.e. the GEOS union geometry followed by B's quadtree integration of the same union indicator. The reported A+B fraction is the quadtree estimate, not the GEOS area itself.
- **Genz–Malik:** SciPy adaptive cubature with `rule="genz-malik"`, on the same binary union indicator and receiver domain, with absolute tolerance 0.0025 as a fraction of receiver area.

The normal-offset test samples both sides of the GEOS boundary and compares membership in the union with membership in individual clipped polygons. It is an internal geometry-consistency test, not independent ray-tracing or field validation.

## Per-case results

| Case | Triangles | Naive footprint sum | A / GEOS | Stage 02 reference | A+B | |A+B−A| | Genz–Malik | |GM−A| |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Enschede centre | 50,174 | 1.43465487 | 0.49932493 | 0.49929470 | 0.49932480 | 0.00000014 | 0.49926967 | 0.00005526 |
| Enschede Rigtersbleek | 50,522 | 1.26895402 | 0.50514307 | 0.50523546 | 0.50514507 | 0.00000200 | 0.50507746 | 0.00006561 |
| Tollebeek rural | 50,410 | 2.37175185 | 0.51056109 | 0.51060655 | 0.51056266 | 0.00000157 | 0.51106299 | 0.00050190 |
| Glacier Peak 45°/20° | 123,974 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 | — | — |
| Glacier Peak 90°/10° | 123,974 | 0.97604600 | 0.48447682 | 0.48449707 | 0.48447752 | 0.00000070 | 0.48412956 | 0.00034726 |
| Glacier Peak 225°/10° | 123,974 | 0.53760713 | 0.51942316 | 0.51951599 | 0.51942301 | 0.00000015 | 0.51899330 | 0.00042985 |

An empty union was detected analytically for Glacier Peak 45°/20°; Genz–Malik was not invoked for that case.

## Aggregate metrics

- A versus the Stage 02 dense-uniform numerical reference, six cases: MAE 0.0000468623; RMSE 0.0000585166; maximum absolute difference 0.0000928326.
- A+B versus A, six cases: MAE 0.0000007609; RMSE 0.0000010817; maximum absolute difference 0.0000020031.
- Maximum A+B unresolved-bound fraction at depth 11: 0.0018947124, below the requested 0.0025.
- Genz–Malik versus A, five non-empty domains: MAE 0.0002799765; RMSE 0.0003360428; maximum absolute difference 0.0005018992. All five non-empty runs reported `converged`; this status is not a universal error guarantee for discontinuous integrands.
- Boundary normal-offset consistency: 129 samples, 129 state transitions, and zero union-versus-individual-polygon membership mismatches.

## Provenance and limitations

The six inputs are the exact processed Stage 02 cases: three AHN4 scenes and three Glacier Peak sun directions. Stage 02 workflow run **47152227334**, artifact **15751272065**, commit **6cc3795143a8ac33c748451d7224455cb697c373**. Stage 03 baseline run **47162466917**, artifact **15761828992**, commit **cebe359f4815c66971d203208841f4cecff35d4c**.

The dense Stage 02 uniform estimate is a numerical comparator, not physical ground truth. GEOS union is exact only with respect to the projected piecewise-planar polygon model, subject to floating-point geometry operations. A/B were run in a standalone Stage 04 harness and have not yet been merged into the production TASER core; no paired Stage 03 benchmark of a production-integrated A/B version is claimed. No field shadow mask, co-registered camera measurement, irradiance sensor, or PV power measurement was used.

Timing repetitions are intentionally unequal because mountain preprocessing is expensive: five repeats for the three AHN4 scenes, two for the empty Glacier case, and one for the two non-empty Glacier geometry-preprocessing runs. These are descriptive local timings, not inferential performance comparisons.

This public evidence directory contains derived measurements and checksums only. Original LAZ data and processed DSM arrays are not published here because redistribution terms for all source tiles have not been independently established. The accompanying user-delivery archive contains the full processed inputs, executable scripts, tests, raw repetition CSV, per-case JSON, profiles, figures, and a complete input hash manifest. Absence of a repository-level license should not be read as a blanket license for code or data reuse.
