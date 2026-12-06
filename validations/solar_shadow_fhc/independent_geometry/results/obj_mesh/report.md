# Independent OBJ mesh shadow validation

| Scenario | Triangles | Independent fraction | Mahras fraction | Absolute error |
|---|---:|---:|---:|---:|
| axis_aligned_box | 12 | 0.403974 | 0.419355 | 0.015381 |
| rotated_thin_box | 12 | 0.218543 | 0.225806 | 0.007263 |
| short_near_grazing | 12 | 0.483444 | 0.483871 | 0.000427 |
| high_oblique_sun | 12 | 0.104338 | 0.108221 | 0.003883 |

MAE: 0.006739; RMSE: 0.008726; maximum absolute error: 0.015381.

This is a synthetic numerical cross-check, not measured field accuracy.

Limitations: convex closed test boxes only; finite-grid reference; no arbitrary topology repair, manifold certification, diffuse sky, DEM uncertainty, moving geometry, or field ground truth.
