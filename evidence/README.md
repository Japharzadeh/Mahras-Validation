# Mahras validation evidence mirror

This directory preserves selected validation evidence and source snapshots from the private repository `Japharzadeh/Mahras` for public review. It is not a copy of the complete Mahras application.

## Included validation areas
- TASER analytic synthetic benchmark and real LiDAR geometry validation (AHN4 urban/rural and Glacier Peak mountain cases).
- TASER Stage 02 repeated statistical benchmark: six fixed cases, 30 paired repeats per case, 180 pairs / 360 timed calls.
- TASER Stage 03: competitor comparison, active B/D/I ablation, four ray budgets and 30 Monte Carlo seeds per case/budget.
- Solar/PV validation: component/yield comparisons, weather/site validation, reports, tables, scripts and tests.
- Airfoil CAD BEM and composite-failure validation materials.
- Weather validation documentation and fixtures.

## Provenance
- TASER branch: `fix/taser-stage03-ablation-priority-fallback`, commit `516198f69402dfac303bf3ca7ee9703c05bb5119`.
- Other validation material: private repository `main`, commit `fef1d1868cc807414bca5a1826d1261e0305c449`.
- Mirrored tracked files use their original Git blob SHAs; contents are unchanged. See `source_manifest.json`.
- The Stage-03 report snapshot is preserved under `private-mahras/validation/taser/results/stage03/`.
- Original Actions run IDs, artifact IDs, digests and expiry dates are in `ARTIFACTS.md`.

## Scientific boundaries
A successful workflow indicates that its declared software checks completed; it does not establish independent physical ground truth. The dense uniform reference uses the same LiDAR-derived mesh and ray model. Repeated deterministic calls measure runtime variability and repeatability, not independent accuracy uncertainty. The six cases are fixed selected scenes.

The current TASER core is limited to direct-beam point-Sun geometric shadow-area integration on a horizontal rectangular receiver with opaque triangle obstacles. The current evidence does not establish field-shadow accuracy, tilted-receiver performance, penumbra, diffuse irradiance, PV electrical mismatch, or annual energy yield. Stage 03 records that `U_C` is not implemented and does not demonstrate a wall-clock speed advantage.

The private repository remains the canonical application source. This public repository is a reviewable archive of validation evidence.
