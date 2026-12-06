# Receiver-surface shadow validation

## Scope
synthetic direct-beam validation on idealized planar receiver surfaces; not field validation

The receiver geometries are idealized finite planes. Solar azimuth is 180°; solar altitudes are 55° (high sun) and 8° (low sun).
The independent reference uses a scalar ray/triangle implementation and midpoint quadrature; production uses Mahras panel sampling and vectorized mesh tracing.

| Receiver | Solar altitude | Reference shade | Mahras shade | Absolute error |
|---|---:|---:|---:|---:|
| ground | 55.0° | 4.706% | 5.235% | 0.529 pp |
| ground | 8.0° | 24.503% | 26.829% | 2.326 pp |
| roof_plane | 55.0° | 2.434% | 2.617% | 0.183 pp |
| roof_plane | 8.0° | 24.503% | 26.829% | 2.326 pp |
| wall | 55.0° | 0.000% | 0.000% | 0.000 pp |
| wall | 8.0° | 17.201% | 18.977% | 1.776 pp |
| pv_module | 55.0° | 0.000% | 0.000% | 0.000 pp |
| pv_module | 8.0° | 45.695% | 46.341% | 0.646 pp |

MAE: 0.973 pp; RMSE: 1.356 pp; maximum absolute error: 2.326 pp.

## Limitations
- Ground, roof and wall are represented as finite idealized planar rectangles; real terrain and building surface roughness are not modeled.
- The PV receiver is an ideal planar module; cell layout, bypass diodes, electrical mismatch and row-to-row shading are not modeled.
- The sun is a point source and the outputs are binary direct-beam shadow fractions; penumbra, solar-disk radiance and diffuse-sky irradiance are not modeled.
- Only one synthetic closed convex OBJ box is used as the occluder.
- The independent reference uses finite midpoint quadrature; it is not an analytic exact-area solution.
- No surveyed field masks, measured irradiance, atmospheric refraction or moving-object measurements are included.
