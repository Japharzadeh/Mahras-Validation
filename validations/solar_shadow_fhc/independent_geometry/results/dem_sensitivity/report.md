# DEM resolution and vertical-error sensitivity

## Scope
synthetic DEM sensitivity analysis; not empirical DEM accuracy validation

Solar altitude: 18°; azimuth: 135°. The same analytic terrain is sampled at multiple grid spacings.

Area integration uses tensor-product trapezoidal quadrature. Weights sum to the 160 m × 160 m domain area.
These are area-weighted nodal estimates, not exact sub-cell shadow-boundary clipping.

## Resolution sensitivity

| Grid spacing | Grid | Domain area | Reference shade | Mahras shade | Agreement | Ref. Δ vs finest |
|---:|---:|---:|---:|---:|---:|---:|
| 5.0 m | 33×33 | 25600 m² | 17.285% | 19.922% | 95.215% | +0.000 pp |
| 10.0 m | 17×17 | 25600 m² | 13.867% | 15.039% | 94.141% | -3.418 pp |
| 20.0 m | 9×9 | 25600 m² | 10.156% | 7.812% | 88.281% | -7.129 pp |
| 40.0 m | 5×5 | 25600 m² | 0.000% | 0.000% | 100.000% | -17.285 pp |

## Vertical-error sensitivity

Each amplitude is the RMS magnitude of a smooth, zero-mean spatially correlated perturbation. Three deterministic seeds are used per amplitude.

| Error RMS | Mean ref. changed area | Mean Mahras changed area | Mean area agreement |
|---:|---:|---:|---:|
| 0.00 m | 0.000% | 0.000% | 94.141% |
| 0.25 m | 0.391% | 0.391% | 94.661% |
| 0.50 m | 0.911% | 0.781% | 95.312% |
| 1.00 m | 1.432% | 2.018% | 95.117% |
| 2.00 m | 2.604% | 2.669% | 95.378% |
| 5.00 m | 8.203% | 11.328% | 94.401% |

## Limitations
- Analytic synthetic terrain only; no surveyed ground truth.
- Vertical error field is controlled sensitivity, not a measured Copernicus/SRTM error distribution.
- Resolution cases resample the same analytic surface; interpolation and georeferencing errors are not modeled.
- Area fractions are trapezoidal area-weighted nodal estimates; shadow boundaries are not clipped within each DEM triangle.
- Results depend on finite domain boundaries and specified solar geometry.
- No absolute positional or vertical accuracy claim is made for any DEM product.
