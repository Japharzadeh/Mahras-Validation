# PIV wind-wake dataset intake record

**Date:** 2026-12-07  
**Dataset:** Bastankhah & Porté-Agel (2016), yawed single-turbine wake PIV  
**DOI:** https://doi.org/10.5281/zenodo.3607598  
**License:** CC BY 4.0  
**File:** Bastankhah_jfm_2016.h5  
**Size:** 31,432,032 bytes  
**MD5:** 00d23d90751e476569b5ad186513d3a4  
**Integrity:** PASS — downloaded in GitHub Actions and MD5 matched the published Zenodo record.

## Inspected HDF5 structure

The file contains four yaw cases: 0°, 10°, 20° and 30°. Each case has three velocity components (u, v, w); each component contains time-averaged velocity, standard deviation, and horizontal x/y coordinates.

| Yaw | Components | Average/std array shape | x coordinate count | y coordinate count |
|---:|---|---:|---:|---:|
| 0° | u, v, w | 204 × 800 | 800 | 204 |
| 10° | u, v, w | 204 × 800 | 800 | 204 |
| 20° | u, v, w | 204 × 798 | 798 | 204 |
| 30° | u, v, w | 204 × 799 | 799 | 204 |

All inspected arrays are float64. The exact HDF5 key layout is:
- Yaw_0/u, Yaw_0/v, Yaw_0/w
- Yaw_10/u, Yaw_10/v, Yaw_10/w
- Yaw_20/u, Yaw_20/v, Yaw_20/w
- Yaw_30/u, Yaw_30/v, Yaw_30/w

Each component folder contains avg, std, x and y datasets.

## Suitability and comparison design

This is a suitable observational reference for assessing hub-height horizontal-plane velocity profiles, wake centre displacement, wake width, centreline deficit and yaw sensitivity. It does not by itself provide a multi-turbine wind-farm validation or a site-specific AEP test.

Recommended split:
1. Use yaw=0° only for initial alignment and, if strictly necessary, parameter calibration.
2. Keep yaw=10°, 20° and 30° out of calibration and report them as held-out yaw tests.
3. Compare the model's streamwise component against the measured u_avg field after matching axes, origin, rotor diameter, reference speed, yaw sign and flow-direction convention.
4. Separately compare the lateral and vertical mean velocity components (v_avg and w_avg) where the model outputs those components. The current Mahras 3D Wake engine primarily returns a scalar streamwise deficit field; it cannot claim validation of the measured cross-flow components unless its velocity-vector model is extended.
5. Propagate the measurement spread from u_std/v_std/w_std into uncertainty bands; do not treat each grid point as an independent experiment.

The PIV dataset schema alone is not a model validation. A valid comparison still requires the private Mahras source checkout and an adapter that maps this experimental geometry and operating condition onto the production Wake engine.

## Execution evidence

- GitHub Actions run: https://github.com/Japharzadeh/Mahras-Validation/actions/runs/47802213092
- Workflow artifact (sanitized JSON schema and run summary): https://github.com/Japharzadeh/Mahras-Validation/actions/runs/47802213092/artifacts/16052420382
- The dataset download and checksum step passed.
- HDF5 schema inspection passed.
- Production-engine analytic tests were **not run** because the public workflow did not receive the private-source read secret MAHRAS_READ_TOKEN. The result summary therefore correctly reports analytic_status=NOT_RUN and physical_validation_status=NOT_YET_ESTABLISHED.
- The raw HDF5 file was not committed to this repository; only the schema, dimensions, checksum and provenance are recorded.

## Reference

Bastankhah, M. & Porté-Agel, F. (2016). Experimental and theoretical study of wind turbine wakes in yawed conditions. *Journal of Fluid Mechanics*, 806, 506–541. https://doi.org/10.1017/jfm.2016.595.
