# Independent DEM terrain-shadow validation

## Scope
synthetic triangulated DEM terrain; not field validation

This is a numerical cross-check on synthetic terrain, not empirical validation.

| Scenario | Reference shade | Mahras shade | Agreement | Disagreement |
|---|---:|---:|---:|---:|
| linear_ridge | 14.400% | 14.400% | 100.000% | 0.000% |
| gaussian_hill | 2.560% | 2.560% | 100.000% | 0.000% |
| diagonal_ridge | 6.560% | 3.840% | 96.960% | 3.040% |

Mean disagreement: 1.013%

## Limitations
- Synthetic DEMs only; no surveyed terrain or independently measured shadow masks.
- Reference triangulates each raster cell with a fixed diagonal and uses scalar ray-triangle tests.
- Finite DEM boundaries truncate terrain horizons; no curvature/refraction or atmospheric effects.
- The production method samples along grid directions at cell-scale intervals and is not expected to match continuous mesh intersections exactly.
- No assessment of Copernicus vertical accuracy, geolocation error, vegetation/buildings, or native-resolution resampling bias.
