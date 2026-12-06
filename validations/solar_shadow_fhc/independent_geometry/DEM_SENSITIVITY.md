# DEM resolution and vertical-error sensitivity

## Purpose
Quantify changes in terrain-shadow calculations when the same synthetic
continuous terrain is sampled at different DEM grid spacings and when
elevations are perturbed by controlled vertical-error fields.

## Resolution experiment
Sample an analytic terrain at 5, 10, 20 and 40 m spacing over the same 160 m
square domain. Evaluate the independent triangulated-mesh ray reference and
Mahras production method at solar altitude 18° and azimuth 135°.

The previous implementation multiplied the fraction of shaded nodes by the
total number of nodes and nominal cell area. DEM nodes are not raster cells.
The corrected implementation uses tensor-product trapezoidal quadrature:
boundary nodes receive half weight along each boundary axis and corners
receive one-quarter weight. The sum of all nodal weights equals
(rows-1)*(columns-1)*dx*dy, exactly the rectangular DEM domain area.

Reported fractions and agreement are area-weighted nodal estimates. They are
not exact sub-cell clipping of shadow boundaries within each DEM triangle;
that remains a distinct higher-order refinement. For fair comparison, the
independent reference uses the same maximum horizon distance as production:
ten times the minimum grid spacing. The reference intersects continuous
triangles within that range, whereas production samples at discrete grid steps.

## Vertical-error experiment
At 10 m spacing, apply smooth zero-mean spatially correlated elevation
perturbations with RMS amplitudes 0, 0.25, 0.5, 1, 2 and 5 m. Use three
deterministic seeds per amplitude. Changed-mask fractions use the same
trapezoidal area weights.

## Interpretation limits
This is a controlled sensitivity study, not a measurement of actual vertical
error in Copernicus, SRTM or another DEM. It uses synthetic analytic terrain
and does not establish absolute geolocation, vertical accuracy, or field-level
shadow accuracy. The error field is spatially correlated by interpolation from
a coarse random grid; it is not intended to represent every DEM sensor.
Area-weighted nodal estimates are not equivalent to exact area from sub-cell
shadow polygon clipping.

## Reproducibility
The runner writes metrics.json, two CSV files, a Markdown report and two plots
under results/dem_sensitivity/. All tests and the benchmark run on
GitHub-hosted Ubuntu CI.
