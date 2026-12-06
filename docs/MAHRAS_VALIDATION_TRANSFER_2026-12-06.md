# Mahras validation evidence transfer — 2026-12-06

## Destination
- Repository: [Japharzadeh/Mahras-Validation](https://github.com/Japharzadeh/Mahras-Validation)
- Destination branch: `main`
- Destination base commit: `ca653dfe63a60ba82fb766a4dbef2640333f94ba`

## Pinned source snapshots
| Package | Source repository | Branch | Commit |
|---|---|---|---|
| TASER validation | Japharzadeh/Mahras | `research/taser-mathematical-formalization` | `626081cbf5f965f170ffb982618bc6191507c7b3` |
| Independent geometry / FHC / field dataset qualification | Japharzadeh/Mahras | `validation/independent-geometric-reference` | `178c74e2cd03c6e5d9dfd1d8d5829e2a90cf046d` |

## Transferred material
- `validation/taser/`: 41 files — methodology/specification, analytic benchmark, AHN4 and Glacier Peak LiDAR reports, Stage 02 repeated-run statistics, Stage 03 ablation/comparison datasets, raw CSV/JSON outputs, manifests and figures.
- `docs/TASER_*`: 11 files — mathematical model, methodology, technical audit, final review, dataset register and Persian/English manuscripts.
- `validations/solar_shadow_fhc/`: 87 files — geometry test inventory, FHC classifier outputs, independent geometric references, DEM sensitivity/terrain, multi-obstacle, OBJ mesh and receiver-surface tests, field-dataset intake metadata/reports/scripts and derived figures.
- Total copied from source snapshots: 139 files, approximately 6.51 MB before Git object compression.
- Existing destination material was retained; no existing validation path was overwritten.

## External datasets and exclusions
- ShadowTransfer source images and masks are not copied. The public package retains the pinned revision, DOI, per-sample hashes, aggregate metrics and intake report.
- S-EO extracted source assets are excluded, including selected raster/image/RPC payloads under `field_validation/results/seo_scene_qualification/extracted/`. The source protocol explicitly prohibits committing full source imagery or LiDAR archives. The transfer retains the inventory, extracted-file hashes, raster metadata, candidate solar/acquisition metadata, qualification report and scripts.
- Full AHN4 and Glacier Peak LiDAR source tiles are not copied. Their identifiers, provenance, hashes, processing scripts and numerical reports are retained.
- The private application implementation (for example `solar/taser_adaptive.py`) is not copied. Validation scripts may require a matching private Mahras checkout to execute.

## Evidence classification — do not overstate
1. **Synthetic analytical tests:** idealized geometry checks; not field truth.
2. **Real-LiDAR numerical cross-validation:** compares TASER with dense numerical references on the same LiDAR-derived geometry; not independent observed shadow measurements.
3. **Independent geometric tests:** synthetic/reference-based geometry and receiver tests; not surveyed ground truth.
4. **ShadowTransfer:** 150 held-out Phoenix image/mask pairs passed dataset intake/QC; the release lacks matched per-image time/solar geometry and co-registered DSM needed for 3D engine validation.
5. **S-EO:** 416 selected archive members across three AOIs passed scene-asset qualification; masks are algorithmically generated from DSM and sun geometry, not independent human-observed truth.
6. **Physical field validation:** NOT PERFORMED. No claim is made that the 3D engine has passed a calibrated, synchronized field campaign.

## Integrity and traceability
- Original source paths are retained under the destination.
- Source branch and commit pins are recorded above.
- Source Git blob IDs are preserved unchanged as content-integrity references.
- The source repository and its branches remain unchanged by this transfer.
- Historical reports and metrics are preserved as snapshots; they are not silently recalculated or updated by this transfer.
