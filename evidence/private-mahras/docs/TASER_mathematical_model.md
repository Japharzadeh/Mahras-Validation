# TASER mathematical model and implementation contract

**Revision:** 1.2  
**Date:** 2026-12-03  
**Status:** proposed general model plus a separately identified executable horizontal-receiver subset

## 1. Coordinate convention

Use a local right-handed ENU frame:
- \(x\): East,
- \(y\): North,
- \(z\): Up.

Let \(\mathbf{s}\) be the unit vector from a receiver point towards the apparent solar-disc centre. The incoming beam direction is \(-\mathbf{s}\), and \(s_z>0\) during daytime. For a point \(\mathbf{x}\), a visibility ray is cast from \(\mathbf{x}+\epsilon\mathbf{s}\) in direction \(\mathbf{s}\). A ray intersecting an opaque obstacle before the configured distance is blocked.

Solar azimuth convention, true-north/grid-north conversion, vertical datum and units must be recorded with each run. All geometry must be transformed into one metric frame before intersection tests.

## 2. General receiver geometry

A receiver patch is represented by a surface parameterization:

\[
\mathbf{r}(u,v):\mathcal{D}\subset\mathbb{R}^2\rightarrow\mathbb{R}^3
\]

with area element:

\[
dA = \left\lVert
\frac{\partial\mathbf{r}}{\partial u}\times
\frac{\partial\mathbf{r}}{\partial v}
\right\rVert du\,dv
\]

and local unit normal:

\[
\mathbf{n}(u,v)=
\frac{\mathbf{r}_u\times\mathbf{r}_v}
{\lVert\mathbf{r}_u\times\mathbf{r}_v\rVert}.
\]

The general formulation supports arbitrary planar/non-planar receiver meshes in theory. **The current executable adaptive TASER function does not:** it accepts only a horizontal axis-aligned rectangular receiver in \(z=0\).

## 3. Binary visibility and direct-beam shadow

For an opaque obstacle scene \(\mathcal{G}\):

\[
V(\mathbf{x},\mathbf{s})=
\begin{cases}
1,& \text{if the ray from }\mathbf{x}\text{ towards }\mathbf{s}\text{ is unoccluded}\\
0,& \text{otherwise.}
\end{cases}
\]

For a point-Sun geometric model, direct irradiance on a receiver is:

\[
G_b(\mathbf{x},t)=
DNI(t)\,
\max(0,\mathbf{n}(\mathbf{x})\cdot\mathbf{s}(t))\,
V(\mathbf{x},\mathbf{s}(t)).
\]

The geometric shadow fraction over receiver patch \(P\) is:

\[
q_P(t)=
\frac{
\int_P [1-V(\mathbf{x},\mathbf{s}(t))]\,dA
}{
\int_P dA
}.
\]

This is an area fraction. It is not a linear estimate of PV power loss and is not annual energy.

## 4. Finite solar disc and penumbra — proposed, not implemented

A physically extended solar source integrates visibility over its apparent angular disc \(\Omega_\odot\). With normalized angular radiance \(w_\odot(\boldsymbol\omega)\):

\[
V_\odot(\mathbf{x},t)=
\int_{\Omega_\odot}
V(\mathbf{x},\boldsymbol\omega,t)\,
w_\odot(\boldsymbol\omega)\,d\boldsymbol\omega.
\]

For a uniform radiance disc, the weights sum to one. The resulting visibility lies in \([0,1]\) and represents partial shading/penumbra. A point-Sun binary ray produces only full light/full shade. The current adaptive implementation is point-Sun and binary.

## 5. Diffuse sky and ground-reflected terms — proposed, not implemented

A direction-dependent sky radiance model \(L_{\mathrm{sky}}(\boldsymbol\omega,t)\) yields:

\[
G_d(\mathbf{x},t)=
\int_{\Omega_{\mathrm{sky}}}
L_{\mathrm{sky}}(\boldsymbol\omega,t)
\max(0,\mathbf{n}\cdot\boldsymbol\omega)
V(\mathbf{x},\boldsymbol\omega,t)\,
d\boldsymbol\omega.
\]

The ground-reflected component should be modelled separately:

\[
G_g(\mathbf{x},t)=
\int_{\Omega_{\mathrm{ground}}}
L_g(\boldsymbol\omega,t)
\max(0,\mathbf{n}\cdot\boldsymbol\omega)
V(\mathbf{x},\boldsymbol\omega,t)\,
d\boldsymbol\omega.
\]

A Lambertian approximation may use albedo \(\rho_g\) and incident irradiance to estimate \(L_g\). The sky and ground integrals must use different hemispheres and visibility masks. Neither integral is present in the current adaptive TASER module.

## 6. Coarse/fine quadrature discrepancy

For cell \(C\), let \(q_C^{(0)}\) be the parent estimate and \(q_C^{(1)}\) the area-consistent mean of its four child estimates:

\[
\delta_C=|q_C^{(1)}-q_C^{(0)}|.
\]

A normalized discrepancy indicator is:

\[
D_C=\min\left(1,\frac{\delta_C}{\max(\tau_q,\epsilon_0)}\right).
\]

A local area-weighted shadow-fraction discrepancy is:

\[
\widehat E_C^{\mathrm{shadow}}=
\frac{A_C}{A_P}\delta_C.
\]

This is an *a-posteriori estimator*. It is not a guaranteed upper bound on the true integration error. In particular, if all parent and child sample points miss a narrow obstacle projection, \(\delta_C\) can be zero while the true shadow is non-zero.

### 6.1 Planar projected-footprint guard

For the specific horizontal plane \(z=0\), an obstacle point \(\mathbf{p}\) can be projected backwards along the solar direction to:

\[
\mathbf{q}_{xy}=
\mathbf{p}_{xy}-
\frac{p_z}{s_z}\mathbf{s}_{xy}.
\]

Each obstacle triangle is clipped to the positive ray-distance slab and projected to the receiver plane. If all quadrature samples in a cell are clear, the implementation uses the clipped projected triangle-area sum as a missed-shadow risk:

\[
\widehat E_C^{\mathrm{shadow}}\leftarrow
\max\left(
\widehat E_C^{\mathrm{shadow}},
\frac{A_{C,\mathrm{projected}}^{\mathrm{possible}}}{A_P}
\right).
\]

The projected triangle areas are summed; overlap between different projected triangles is not geometrically unioned and can therefore overestimate possible shadow area. This is a conservative cue for the specified opaque, planar, horizontal-receiver case. It is not a general error proof and is not implemented for tilted receivers.

## 7. Refinement indicators

### 7.1 Boundary activity

The general proposed indicator is a normalized contour measure:

\[
B_C^{\mathrm{geom}}=
\min\left(1,\frac{\ell_{\partial C}}
{4\sqrt{A_C}+\epsilon_0}\right).
\]

The executable prototype uses a cheaper proxy:

\[
B_C^{\mathrm{code}}=
\frac{n_{\mathrm{mixed},C}}{4},
\]

where \(n_{\mathrm{mixed},C}\) is the number of four child cells containing both illuminated and blocked quadrature samples among their nine points. It is dimensionless, but it is not contour length.

### 7.2 Uncertainty

Uncertainty and error are distinct:
- **measurement/input uncertainty:** uncertainty in LiDAR positions, registration, timestamps, solar angles, DNI/DHI, and other inputs;
- **model uncertainty:** uncertainty from surface representation, occluder semantics, vegetation model and radiative-transfer assumptions;
- **numerical estimator:** coarse/fine discrepancy and finite sampling;
- **error:** a difference from an independently specified reference value.

A possible local standard-deviation indicator is:

\[
U_C=
\min\left(1,\frac{\sigma_{Q,C}}{u_0+\epsilon_0}\right).
\]

For correlated elevation errors, point/vertex perturbations must preserve spatial covariance; independent per-point noise is not a valid general terrain model. Monte Carlo can estimate empirical quantiles and coverage only after a defensible input distribution is specified.

**Executable status:** \(U_C=0\) in the current deterministic prototype. This is a disabled component, not evidence that uncertainty is zero.

### 7.3 Energy/QoI importance

For an actual energy-related quantity of interest \(Q\), a first-order cell contribution can be defined as:

\[
E_C^{QOI}=
\left|\frac{\partial Q}{\partial q_C}\right|\delta_C
\]

and a dimensionless importance indicator as:

\[
I_C=
\min\left(1,\frac{E_C^{QOI}}{E_{\mathrm{ref}}+\epsilon_0}\right).
\]

The reference scale \(E_{\mathrm{ref}}\) must be defined before evaluation, for example on a development set. The derivative requires a physically specified direct/diffuse/ground irradiance and electrical model. A shadow area fraction alone does not provide it.

**Executable status:** the current code takes direct_energy_weight as a normalized user-supplied relevance score \(I_C\in[0,1]\). It does not calculate the derivative above and the score is not DNI or physical energy.

## 8. Combined score and priority

Let the non-negative weights sum to one:

\[
S_C=w_UU_C+w_BB_C+w_DD_C+w_II_C,
\qquad \sum_kw_k=1.
\]

The general priority is:

\[
\Pi_C=
\frac{\widehat E_C^{QOI}S_C}
{\widehat C_C}.
\]

The cost must be positive. If cost is measured, a possible model is:

\[
\widehat C_C=
c_r\Delta N_{\mathrm{ray}}+
c_t\Delta N_{\mathrm{tri}}+
c_b\Delta N_{\mathrm{BVH}}+
c_0.
\]

Weights and cost coefficients must be calibrated on a development set, not selected against the final test set.

**Executable contract:**

\[
\Pi_C=
\frac{\widehat E_C^{\mathrm{shadow}}S_C}{180}.
\]

The constant 180 is the predicted incremental number of receiver sample rays used to evaluate the four child estimators (four children × 45 sample points per estimator). It does not count triangle intersections or CPU time. The default indicator weights are \(0.25\) each. Since \(U_C=0\) and \(I_C\) is only a scalar proxy, the current score is not a complete uncertainty- and energy-aware optimizer.

The earlier code expression that divided an energy term by the same direct_energy_weight canceled that parameter algebraically. The current code avoids that cancellation and includes a regression test where changing \(I_C\) changes the priority ordering.

## 9. Budgets and stopping

- The initial parent estimator uses 45 sample points.
- One split evaluates four child estimators and adds 180 sample points.
- max_rays prevents a split if the next 180 samples would exceed the budget.
- max_cells limits active leaf cells; one split replaces one leaf with four and increases the leaf count by three.
- The selected cell's own depth is checked when popped from the priority queue.
- Unsplittable floating-point bounds are not subdivided.

The stopping error is the sum of local coarse/fine and, where applicable, projected-footprint risk estimators. It is not a formal bound. Returned status values are CONVERGED, BUDGET_EXHAUSTED, MAX_DEPTH_REACHED, MAX_CELLS_REACHED, MIN_CELL_SIZE_REACHED, and NO_ELIGIBLE_REFINEMENT. Invalid inputs raise ValueError.

## 10. Complexity notes

For \(N_T\) triangles, a median-split BVH construction is typically \(O(N_T\log N_T)\) for balanced partitions and uses \(O(N_T)\) storage. Traversal cost is scene-dependent; no universal \(O(\log N_T)\) worst-case guarantee is claimed for arbitrary overlapping bounds. The prepared BVH is built once and reused for all visibility batches in one TASER call. A speedup claim requires timing the old and new paths under identical geometry, ray batches and hardware; no such speedup percentage is reported here.

## 11. Error, sensitivity and uncertainty reporting

Never use the terms interchangeably:
- *error* requires an independent reference;
- *sensitivity* is a response of an output to a perturbation or parameter;
- *uncertainty* describes a distribution or interval induced by imperfect knowledge.

For mask evaluation, report IoU, precision, recall and F1. For area estimates, report absolute/relative area error. For boundary evaluation, report symmetric Hausdorff/HD95 or a surface-distance measure only when boundary correspondence and spatial units are defined. For irradiance, use MAE/RMSE in W/m². MAPE must be omitted where the reference is zero or near zero.

## 12. Explicit implementation boundary

The current solar/taser_adaptive.py implementation supports:
- one horizontal axis-aligned rectangular receiver at \(z=0\);
- opaque triangle obstacles in the same metric ENU-like frame;
- point-Sun binary visibility;
- 3×3 Gauss-Legendre samples on parent and four child cells;
- discrepancy, sampled boundary activity, a normalized input energy-relevance scalar;
- projected obstacle-footprint cue when all samples are clear;
- prepared BVH reuse and ray/depth/active-cell budgets;
- uniform midpoint baseline.

It does **not** implement:
- tilted/arbitrary receivers or receiver meshes;
- DEM/DSM/LAZ ingestion, CRS transformation or vertical-datum QA;
- stochastic geometry/input UQ or Monte Carlo;
- finite solar disc/penumbra;
- diffuse sky or ground-reflected view factors;
- semitransparent vegetation;
- electrical string/module/bypass-diode response;
- complete adaptive-quadtree or Monte Carlo benchmark integration;
- LiDAR validation or time-synchronised field validation.
