# TASER Stage 04 production-integration CI record

**Snapshot date:** 2026-12-14  
**Private source repository:** [Japharzadeh/Mahras](https://github.com/Japharzadeh/Mahras)  
**Integrated source commit:** `3730b16dc142fe2834b0436ada5e6472e6d5adf6`  
**Follow-up CI dependency fix:** `f13b1aa59905299746175411aa4804b15080d14d`  
**Production integration branch:** `feature/solar-structures`

This record preserves the CI evidence available for the Stage 04 production integration. It deliberately separates completed checks from statistical benchmark workflows that had not completed at the time of this snapshot.

## Completed checks

| Check | GitHub Actions run | Result | Source commit |
|---|---|---|---|
| TASER analytic geometry tests | [Run #90](https://github.com/Japharzadeh/Mahras/actions/runs/49245405102) | **success** | `3730b16dc142fe2834b0436ada5e6472e6d5adf6` |
| TASER real-LiDAR geometry validation | [Run #47](https://github.com/Japharzadeh/Mahras/actions/runs/49245404980) | **success** | `3730b16dc142fe2834b0436ada5e6472e6d5adf6` |
| Shared 3D solar-shadow geometry CI (after dependency correction) | [Run #127](https://github.com/Japharzadeh/Mahras/actions/runs/49245703850) | **success** | `f13b1aa59905299746175411aa4804b15080d14d` |

The shared solar-geometry workflow initially exposed a missing Shapely installation in that workflow. The dependency installation and explicit version assertion were corrected in the follow-up change; the final shared workflow run listed above completed successfully.

## Statistical workflows not yet complete in this snapshot

| Benchmark | GitHub Actions run | Snapshot status |
|---|---|---|
| Stage 02 — 30-repeat real-LiDAR statistical benchmark | [Run #5](https://github.com/Japharzadeh/Mahras/actions/runs/49245404955) | **in progress** |
| Stage 03 — real-LiDAR competitors and active BDI ablation | [Run #10](https://github.com/Japharzadeh/Mahras/actions/runs/49245405225) | **in progress** |

No numerical results, confidence intervals, p-values, comparative rankings, or ablation conclusions are asserted for these two workflows in this record. Their outputs must be archived only after the runs complete successfully and the generated artifacts have been inspected.

## Integration scope verified by the completed checks

Stage 04 adds two opt-in geometry modes to the TASER implementation:

- `geos_union`: projected-footprint union using Shapely/GEOS.
- `boundary_quadtree`: boundary-guided quadtree refinement over the projected union boundary.

The original `ray_adaptive` path remains the default. Shapely is an optional, lazily imported dependency for the GEOS modes.

## Interpretation and limitations

- A passing CI run establishes that the recorded automated checks completed successfully; it is not field validation.
- GEOS union is exact only for the represented projected piecewise-planar geometry model, subject to floating-point and GEOS overlay precision.
- The boundary-quadtree unresolved-area bound applies to that geometric model; it is not an empirical field-error estimate.
- The current implementation scope is a horizontal receiver at z=0, opaque triangle obstacles, and point-Sun direction.
- This record does not establish a runtime speedup, arbitrary tilted-receiver support, diffuse-sky or finite-disc modelling, PV electrical mismatch, or annual-energy accuracy.

## Provenance

All run links above point to the private Mahras GitHub Actions history. This public record stores the verified status and provenance available at the snapshot date; it does not copy private source code or claim that pending workflow outputs already exist.
