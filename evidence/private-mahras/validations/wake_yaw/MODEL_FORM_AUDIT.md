# Implementation audit and model-form comparison for yawed Wake

## Scope inspected

Source revision inspected: branch `feature/physical-yawed-wake`.
Files:
- `wind/core/yawed_wake_model.py`
- `wind/core/wake_3d_field.py`
- `validations/wake_yaw/run_piv_validation.py`

This is a source audit, not a numerical benchmark result.

## Current Mahras formulation

### Streamwise deficit
The HAWT path computes a Gaussian deficit:
```
DeltaU/Uinf = C(x) exp[-0.5 ((y-delta)/sigma_y)^2
                         -0.5 ((z-h)/sigma_z)^2]
C(x) = 1 - sqrt(1 - Ct*cos(gamma)^p / (8 sigma_y/D sigma_z/D))
```
with `p=1` by default. The wake widths retain the Mahras/Niayifar TI-dependent growth closure. This is a hybrid: B-P yaw deflection plus the existing Mahras width model, not an exact reproduction of every B-P fitted parameter.

### Wake centreline
The model uses a near-wake linear skew and a logarithmic far-wake deflection relation. `alpha=0.58` and `beta=0.077` are represented in code as `4*alpha*TI` and `2*beta*(1-sqrt(1-Ct))`, equivalent to the common B-P denominator parameterization.

### Transverse velocity: important model-form distinction
The current Mahras function `calculate_yawed_crosswind_velocity` uses:
```
v_Mahras = U_local * (d delta / dx) * Gaussian(y-delta,z-h)
```
This is a geometric reduced-order closure inferred from centreline slope. It is not the Wei–Wang–Wan (2021) transverse-velocity model and it is not a full vortex-pair model.

Wei et al. (2021), Section 5, derive a different far-wake expression:
```
v = 2.47 * theta_equ
    * exp[-(y - delta + sigma_u)^2 / (2 sigma_u^2)] * u_bar
```
where `theta_equ` is obtained from their spanwise momentum balance (their Eq. 31), then redistributed as a Gaussian (Eqs. 40–43). The maximum transverse velocity is offset from the wake centre by approximately one sigma. This asymmetric lateral structure is absent from the current Mahras slope-times-envelope closure.

Therefore, the current v-component comparison must be reported as a screening diagnostic. It cannot be used to claim that Mahras implements the published Wei transverse-velocity model.

## Required fair comparison implementations

The validation harness should evaluate the same measured points, masks, inputs and yaw sign for:
1. Mahras current B-P-centreline + Mahras width + slope-derived v.
2. B-P 2016 baseline (streamwise deficit and deflection).
3. Jiménez et al. 2010 top-hat deflection baseline.
4. Wei et al. 2021 extension, including the offset Gaussian transverse-velocity profile.
5. Qian–Ishihara model as an independent alternative where all required input closures are specified.

Do not tune each baseline independently against the held-out case. Publish parameter provenance and whether a parameter is literature-fixed, measured, or calibrated.

## Data handling cautions

- PIV velocity standard deviations are present; use them to assess whether residuals are large relative to measurement variability, but do not mistake spatial standard deviation for standard error of the mean.
- PIV mean u/v/w are normalized by the experiment reference speed. Convert to dimensional velocities using the paper's stated reference velocity and retain normalized scores as well.
- Use measured yaw-specific Ct. The published yaw experiment table gives 0.78, 0.73 and 0.66 for 10°, 20° and 30°; the zero-yaw reference is 0.82.
- For 3-D/tomographic data, compare all available components in the measurement coordinate frame after documented coordinate registration.
- For lidar data, apply line-of-sight projection if comparing to raw radial velocity. Only compare reconstructed Cartesian velocity after using the authors' reconstruction/quality masks.
- For dynamic yaw, compare phase-resolved means and response lag; a steady analytical model is not a valid dynamic model unless the yaw transient is explicitly filtered/averaged into quasi-steady bins.

## Scientific references

1. Bastankhah, M. & Porté-Agel, F. (2016). Experimental and theoretical study of wind turbine wakes in yawed conditions. *Journal of Fluid Mechanics*, 806, 506–541. https://doi.org/10.1017/jfm.2016.595
2. Wei, D.-Z., Wang, N.-N. & Wan, D.-C. (2021). Modelling Yawed Wind Turbine Wakes: Extension of a Gaussian-Based Wake Model. *Energies*, 14(15), 4494. https://doi.org/10.3390/en14154494
3. Brugger, P. et al. (2020). Lidar measurements of yawed-wind-turbine wakes: characterization and validation of analytical models. *Wind Energy Science*, 5, 1253–1272. https://doi.org/10.5194/wes-5-1253-2020
4. Jiménez, Á., Crespo, A. & Migoya, E. (2010). Application of a LES technique to characterize the wake deflection of a wind turbine in yaw. *Wind Energy*, 13, 559–572. https://doi.org/10.1002/we.380
5. Qian, G. & Ishihara, T. (2018). A New Analytical Wake Model for Yawed Wind Turbines. *Energies*, 11(3), 665. https://doi.org/10.3390/en11030665

## Audit conclusion

The current implementation is a defensible reduced-order streamwise yaw-wake candidate for physical comparison. Its transverse-velocity component is less strongly grounded than the centreline model and should be benchmarked against Wei et al. (2021) as a separate comparator. The model remains unvalidated physically until the published datasets are actually processed and scored on a frozen hold-out set.
