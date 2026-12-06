# Multi-obstacle independent geometric reference

Each obstacle is independently projected onto the receiver plane; projected polygons are clipped to the receiver and unioned so overlap is counted once.

| Case | Obstacles | Reference | Mahras 31x31 | Absolute error |
|---|---:|---:|---:|---:|
| overlap_pair | 2 | 0.60000000 | 0.58064516 | 0.01935484 |
| three_way_overlap | 3 | 0.69600152 | 0.67637877 | 0.01962275 |
| disjoint_pair | 2 | 0.35000000 | 0.32258065 | 0.02741935 |
| contained_pair | 2 | 0.60000000 | 0.61290323 | 0.01290323 |
| rotated_height_mix | 2 | 0.20810653 | 0.21748179 | 0.00937526 |
| behind_and_front | 2 | 0.40000000 | 0.41935484 | 0.01935484 |

Grid resolutions: [5, 7, 9, 11, 13, 17, 21, 31]. Full metrics and runtimes are in convergence.csv.

## Limitations
- Synthetic planar receiver and convex vertical rectangular-prism obstacles only.
- Direct-beam shadow union only; no diffuse sky, terrain DEM, arbitrary OBJ, field-survey truth, refraction or penumbra.
- GEOS performs robust planar overlay; this is a computational-geometry reference, not a symbolic closed-form union.
- Sampling error remains resolution-dependent; no claim of field accuracy.
