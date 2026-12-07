# Limitations and open validation work

This document is intended to make the boundary of the current evidence easy to see. It should be updated whenever a new validation package is added.

## Solar modelling

- The available reports compare model outputs with PVGIS and Open-Meteo-derived data. These are useful independent software/data cross-checks, but they are not calibrated measurements collected at the project site.
- Annual-energy agreement can conceal hourly and monthly errors. The monthly bias, hourly residuals, time alignment and component-level comparisons must be considered together.
- The source reports record unresolved monthly plane-of-array discrepancies and differences between complete annual-yield workflows. These remain open engineering questions.
- A comparison is only meaningful when weather period, orientation, module assumptions, losses, temperature model, DC/AC boundary and time convention are aligned or explicitly accounted for.
- No site-specific measured irradiance and inverter/power time series are included here. Therefore field validation and guaranteed yield are not established.

## Airfoil-CAD, rotor and structural calculations

- The recorded 51-test result is a software regression snapshot. It verifies selected code paths and analytical invariants, not all physical behaviour.
- The available QBlade comparison utility is a mechanism for comparing supplied result files; the presence of the utility does not mean a complete QBlade benchmark has been performed.
- The external airfoil and rotor reference-data plan identifies candidate datasets. Dataset-specific geometry, Reynolds number, Mach number, turbulence, transition, roughness and operating conditions still need to be matched before comparison.
- The BEM documentation describes model assumptions and omissions. Results should not be interpreted beyond those assumptions.
- Composite reference rows are not yet fully compared. The source record identifies missing material-strength provenance and raw source data.
- No certification, design approval or structural safety assessment is implied.

## Weather data

- The station CSV files are synthetic fixtures created for software tests.
- They can test parsing and validation rules but cannot establish sensor accuracy, station representativeness, forecast quality or climatological suitability.

## 3D solar-shadow geometry and TASER

- TASER real-LiDAR benchmarks compare an adaptive estimator with dense numerical references evaluated on the same LiDAR-derived geometry. They are not independent field observations and do not establish physical accuracy.
- Synthetic analytical benchmarks verify selected idealized geometries only; they do not represent full real-world morphology or sensor uncertainty.
- The current method is limited to opaque triangular obstacles, a point-source sun direction and a horizontal rectangular receiver in the documented configuration. It is not a complete irradiance, PV-power or energy-yield model.
- The independent geometric package includes synthetic cases for obstacles, meshes, terrain and receiver surfaces. These are software/reference tests, not surveyed ground truth.
- ShadowTransfer provides human-annotated image masks, but the audited release lacks per-image timestamp/solar geometry and co-registered 3D geometry required for a matched 3D forward-shadow experiment.
- S-EO provides DSM/RPC/imagery and algorithmically generated shadow masks. Those masks are not independent human-observed truth; any future comparison must prove image/DSM/RPC/sun-angle co-registration.
- The field-validation protocol is a plan and qualification record. No synchronized camera, independent survey/LiDAR and calibrated irradiance field campaign has yet been completed.
- FHC classifier metrics are not a proxy for 3D shadow geometry accuracy.

## Wind and Wake models

- The 7 December 2026 execution report is available at [EXECUTION_RESULTS_2026-12-07.md](validations/wind_wake/EXECUTION_RESULTS_2026-12-07.md). It records nine analytical checks (9/9 passed), a PIV comparison, a TWEET-IE two-turbine screening and a preliminary SMARTEOLE SCADA screening.
- The tested production code is pinned to Mahras commit 6bf9246c8c2801ed7718adc3f028316524d0ed56. The separate validation branch adds workflow files only; the production wake engines were not modified in this validation exercise.
- The nine analytical checks cover selected algebraic inverses, upstream-zero behaviour, lateral symmetry, coordinate rotation, flat-terrain identity, superposition bounds and the velocity-loss/energy-loss naming discrepancy. These are software/model invariants, not physical accuracy tests.
- The 2D farm engine uses a Jensen/Park-type centreline decay with a Gaussian lateral envelope. This hybrid should not be described as the standard momentum-conserving Bastankhah Gaussian model.
- The 2D downstream-turbine inflow calculation skips source wakes outside a top-hat wake radius, even though its Gaussian envelope remains non-zero there. The visualization field does not apply the same cut-off. This can create a discontinuity and an inconsistency between point-field visualization and turbine inflow estimation.
- The 3D engine has a Gaussian momentum-based deficit formulation, but its yaw treatment is a coordinate rotation rather than a fully validated yawed-wake model with the corresponding momentum/loading and cross-flow physics.
- PIV comparison uses the paper-defined coordinates x/D and y/D and the normalized streamwise velocity u-bar/u-h, converted using the documented hub-height reference U-h=4.88 m/s. At yaw=0°, NRMSE/Uh is 5.997% and R²=0.905. At yaw=10°, 20° and 30°, errors increase substantially and R² is negative for all tested yaw-sign variants. This is evidence that the present yaw model is not validated by the PIV cases.
- PIV validation currently compares only the streamwise component u. The engine does not return matched lateral and vertical mean velocity components v and w. The PIV standard-deviation fields are not yet propagated into confidence intervals for reported model errors.
- TWEET-IE Case 1 at 5D was screened using measured upstream CT and the Case-0 downstream Cp(TSR) curve. The power MAE is 3.440 W, RMSE 3.783 W and R² 0.262 over 35 paired points. The tunnel has approximately 20% blockage; the current Mahras 2D model does not model tunnel walls or apply a blockage correction. Therefore this is not a full blind-test pass.
- SMARTEOLE screening compared the 2D engine with raw SCADA power over 2,408 10-minute bins and 16,856 turbine-bin pairs. Aggregate MAE is 0.2135 MW, RMSE 0.3384 MW, NRMSE/rated power 16.51% and R² 0.715. The comparison filters active yaw steering, but does not apply the published transfer/correction factors or nacelle transfer function, and does not fully reconstruct derating/operational-state filters. These time-correlated pairs are not independent experimental replicates.
- The 2D field named energy_loss_percent is calculated from mean velocity deficit, not from electrical energy or turbine power-curve integration. It must not be reported as farm energy loss.
- Wind direction conventions differ across the weather, wake and CFD modules. A documented conversion at the input boundary and end-to-end tests are required before using meteorological wind-direction data in the wake engines.
- The 3D terrain influence currently modifies wake widths using a slope heuristic. It is not a CFD solution for speed-up, separation, recirculation, veer or turbulence over complex terrain.
- The rotor-average routine samples nearest grid nodes. Grid and rotor-sampling convergence have not yet been established.
- The 3D farm field computes individual wakes and combines them, but the upstream-wake-induced operating point and thrust-coefficient feedback through a full multi-row turbine sequence is not established.
- The legacy wind/core/wake.py module contains approximate or incomplete routines, including a placeholder NiayifarGaussian class, non-zero upstream deficit paths in legacy deficit functions, a heuristic labelled energy_conserving that actually sums deficits linearly, and stochastic rotor sampling without a fixed seed. The exact runtime use of these routines must be verified before attributing these findings to the active 2D/3D UI paths.
- No full-scale, fully corrected, independent AEP acceptance campaign or complex-terrain wake validation has been established. The SMARTEOLE screening is preliminary field evidence, not certification or guaranteed production validation.

Priority work before stronger claims: implement and validate a physical yaw-deflection model; include wind-tunnel blockage/walls or use a compatible reference dataset; apply SMARTEOLE correction and uncertainty procedures with an independent temporal holdout; compare u/v/w and rotor-averaged flow; and integrate turbine power curves over aligned SCADA periods. None of the current results implies certification.
 
## Reproducibility

- Some runners import modules from the Mahras application repository. This evidence repository does not include the complete application source or a frozen runtime image.
- Public API-backed runs may change as upstream datasets and API versions change. Preserve raw inputs, request parameters, timestamps, package versions and hashes for every new run.
- Historical CI links may point to the legacy private `WindFarm` repository and may not be accessible to an external reviewer.

## Minimum work before stronger claims

1. Run each benchmark from a pinned Mahras commit and archive the exact input files, environment and complete outputs.
2. Complete paired hourly comparisons with traceable measured site data for solar irradiance and electrical power.
3. Complete at least one matched airfoil/rotor benchmark against an accessible experimental dataset, with geometry and operating conditions documented.
4. Complete the composite comparison only after material properties and the original experimental data are available.
5. Publish uncertainty, acceptance thresholds and failed cases alongside passing results.
6. Have an independent reviewer check the methodology and reproduce a representative run.

Until then, describe the work as software verification and model-to-model/reference-data comparison, not field validation or certification.
