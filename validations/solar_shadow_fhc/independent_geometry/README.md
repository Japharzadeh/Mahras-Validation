# Independent geometric reference

This package implements an analytical reference independent of Mahras geometry code. The analytical method clips a convex vertical rectangular prism by the receiver plane's sunward half-space, projects the clipped vertices along parallel solar rays, constructs a convex hull, and clips it to the planar rectangular receiver using Sutherland-Hodgman.

A separate two-sided Moller-Trumbore ray/triangle implementation is provided as a secondary numerical reference. The benchmark compares Mahras output against the analytical reference at 5, 7, 9, 11, 13, 17, 21 and 31 samples per panel axis.

Run:
    python -m pip install -r validations/solar_shadow_fhc/requirements.txt
    python -m unittest validations.solar_shadow_fhc.independent_geometry.test_reference -v
    python -m validations.solar_shadow_fhc.independent_geometry.run_validation

Results: results/latest/metrics.json, convergence.csv, report.md and convergence.png.

Metrics include MAE, RMSE, signed bias, maximum absolute error, relative error (null when reference is zero), and runtime.

Scope: exact reference currently covers one planar rectangular receiver and one convex vertical rectangular prism per case. It is not surveyed field ground truth and does not yet validate arbitrary OBJ meshes, multiple overlapping occluders, DEM terrain, diffuse-sky visibility, ground-reflected occlusion, or rotating turbine geometry.

GitHub Actions uses ubuntu-latest (GitHub-hosted runner), uploads evidence, and persists generated results in this branch. No self-hosted runner is used.
