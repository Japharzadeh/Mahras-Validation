# Independent OBJ mesh validation

This stage adds a separate scalar Möller–Trumbore implementation that does not import Mahras geometry code. It compares the production OBJ parser/transform and vectorized mesh ray tracer against an independent midpoint-quadrature ray reference.

## Coverage
- OBJ quad fan triangulation and metric transform (axis scaling, vertical offset, XY placement and yaw rotation)
- Positive and negative OBJ face indices
- Two-sided intersection and winding invariance
- Degenerate triangles, coplanar rays, near-parallel rays, edge/vertex boundary hits and minimum positive distance
- Synthetic closed rectangular mesh comparison at multiple sun elevations and transforms

## Run
```bash
python -m unittest validations.solar_shadow_fhc.independent_geometry.test_obj_mesh -v
python -m validations.solar_shadow_fhc.independent_geometry.run_obj_mesh_validation
```

Evidence is written to `results/obj_mesh/metrics.json`, `comparison.csv`, `report.md` and `comparison.png`.

## Scientific scope and limitations
The reference is numerical rather than analytic: it uses a finite 151x151 midpoint grid. The tests use closed convex box meshes and do not establish correctness for arbitrary user-supplied OBJ assets, non-manifold or self-intersecting surfaces, complex concave meshes, or untrusted malformed topology. Coplanar rays are treated as non-intersections; edge and vertex hits are included within a stated barycentric tolerance. Results are not surveyed field ground truth and do not validate DEM elevation uncertainty, diffuse-sky obstruction, refraction, moving objects, or turbine rotor dynamics.


The GitHub Actions workflow compiles this reference, runs its unit tests and benchmark, uploads the complete OBJ evidence directory, and persists the generated report files on this validation branch.
