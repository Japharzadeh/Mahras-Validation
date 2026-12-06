# Independent DEM terrain-shadow reference

This stage adds an independent triangulated-surface reference for raster terrain.
Each DEM cell is split into two triangles. A scalar, two-sided Moller-Trumbore
ray/triangle implementation tests the sunward ray from each grid vertex against
the terrain mesh. The production comparison calls Mahras' existing
`SolarTopographyAnalyzer.calculate_shadow_factor`.

The synthetic benchmark includes a linear ridge, a Gaussian hill, and a diagonal
ridge with non-square grid spacing. It stores per-case confusion counts,
shadow fractions, agreement/disagreement, plots, CSV, JSON, and a Markdown report.

## Interpretation and limitations

This is a software/numerical cross-check, not field validation. The terrain is
synthetic, the mesh diagonal is fixed, and the finite DEM extent truncates
horizon geometry. The production method samples terrain at cell-scale intervals,
whereas the independent reference intersects continuous triangles; disagreement
is therefore an expected diagnostic, not automatically a production defect.

This stage does not validate Copernicus DEM absolute vertical accuracy,
geolocation accuracy, vegetation/building removal, native-resolution resampling,
or measured real-world shade masks. Those require surveyed control points,
independent elevation data, and field observations.


## Area integration and horizon-range matching

The benchmark reports area-weighted nodal fractions using tensor-product
trapezoidal quadrature. Boundary nodes receive half weight along each boundary
axis and corners receive one-quarter weight; the weights sum to the rectangular
DEM domain area. Raw node-count fractions are retained separately in the JSON
and CSV outputs for transparency.

The production terrain-shadow routine searches no farther than ten times the
minimum grid spacing. The independent ray-triangle reference is constrained to
the same maximum ray distance in these comparisons. It still performs continuous
triangle intersections within that range, whereas production uses discrete
grid-step sampling. The comparison therefore isolates geometric/ray-sampling
differences within a shared horizon limit, not an unrestricted terrain horizon.

Area-weighted nodal estimates are not exact sub-cell shadow-boundary clipping.
