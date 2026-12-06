# Receiver-surface shadow validation

## Objective
Cross-check Mahras direct-beam shadow fractions on four receiving geometries:
ground, an idealized inclined roof plane, a vertical wall plane and a tilted PV
module. Each is tested at a high solar altitude (55°) and a low altitude (8°).

## Independent and production methods
The independent reference is the scalar, two-sided Möller–Trumbore
ray/triangle implementation in `obj_mesh_reference.py`, evaluated on a
151×151 midpoint grid. The production result uses Mahras'
`panel_sample_points` and `panel_shadow_fraction` with a 41×41 sample grid.
Both methods use the same explicitly generated synthetic closed OBJ box as an
occluder, but independent ray intersection and quadrature code.

## Interpretation
This experiment validates finite planar receiving surfaces under two fixed
solar elevations and one azimuth. It is not a field campaign and does not
validate irregular natural ground, complete building geometry, PV electrical
mismatch or annual energy yield.

## Important physical limitation
The current shadow model is a point-source, binary direct-beam model. It does
not calculate penumbra from the finite solar disk, diffuse-sky irradiance or
spatial irradiance/intensity maps. Those require a separate radiometric model
and independent validation data; they must not be inferred from binary masks.

## Reproducibility
Run:
```bash
python -m unittest validations.solar_shadow_fhc.independent_geometry.test_receiver_surface_validation -v
python -m validations.solar_shadow_fhc.independent_geometry.run_receiver_surface_validation
```
Evidence is written to `results/receiver_surfaces/` as JSON, CSV, Markdown
and PNG files. GitHub Actions executes the tests and benchmark on Ubuntu.
