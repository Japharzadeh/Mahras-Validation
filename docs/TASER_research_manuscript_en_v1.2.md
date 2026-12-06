# TASER: A Terrain-Adaptive Framework for Shadow Estimation, Uncertainty Quantification, and Refinement in Solar Energy Systems

**Manuscript version:** 1.2  
**Date:** 3 December 2026  
**Research status:** Methodological framework with a limited executable computational prototype and analytic synthetic validation. LiDAR-based and field validation have not yet been performed.  
**Software repository:** Japharzadeh/Mahras, branch feature/solar-structures  
**Implementation scope:** deterministic direct-beam geometric shadow-area integration on one horizontal rectangular receiver with opaque triangle-mesh obstacles.

## 1. Abstract

Shadow estimation for photovoltaic (PV) systems is sensitive to receiver geometry, solar position, obstacle representation, terrain resolution, and numerical sampling. Uniformly increasing the number of rays or refining every receiver cell can be computationally wasteful, while coarse sampling may miss narrow obstacles and discontinuous shadow boundaries. This paper presents TASER, a terrain-adaptive methodological framework intended to allocate geometric refinement according to local discretization discrepancy, boundary activity, input/model uncertainty, and the importance of a physical quantity of interest.

A limited deterministic prototype has been implemented in Mahras. The executable prototype estimates the direct-beam geometric shadowed-area fraction of a horizontal axis-aligned rectangular receiver in the plane z = 0, using opaque world-space triangle obstacles, a point-Sun visibility model, 3×3 Gauss–Legendre quadrature on a parent cell and its four children, and the existing Mahras BVH ray tracer. The implementation was revised to align the priority score with the mathematical definition, remove algebraic cancellation of the energy-relevance parameter, enforce maximum depth and active-cell/ray budgets, reuse a prepared BVH, batch the parent and child ray samples, and add a projected-obstacle-footprint cue for narrow shadows missed by all quadrature samples.

The current code does not implement stochastic uncertainty propagation, tilted or arbitrary receivers, finite solar-disc penumbra, diffuse-sky or ground-reflected irradiance, semi-transparent vegetation, or electrical module/string/bypass-diode response. Its local coarse/fine discrepancy is an a-posteriori estimator, not a mathematically guaranteed error bound. The energy-relevance input is a normalized scalar proxy, not a computed energy sensitivity derivative.

Seventeen TASER geometry tests and six downloader integrity tests passed in GitHub Actions. A single analytic synthetic benchmark compared TASER with uniform midpoint sampling, seeded Monte Carlo, and a simple adaptive-quadtree baseline across four analytic scenes. On the analytic wall, TASER's absolute shadow-fraction error was 0.0003874 (relative error 1.0016%) using 5,265 sample rays, while the uniform midpoint method had an error of 0.0016373 using 15,876 samples. TASER was slower in that single run (0.632 s versus 0.071 s). On a narrow-wall scene, TASER's error was 0.0000961 (4.1420%) using 765 rays; seeded Monte Carlo had a lower error of 0.0000730 and a much shorter measured runtime. The simple quadtree baseline missed both non-trivial shadows and incorrectly stopped after nine samples. These findings are limited to the specified synthetic geometries and one CI execution; they do not establish general superiority, LiDAR validation, or field accuracy.

The present contribution is therefore a tested computational prototype and an explicit, reproducible research protocol, not a field-validated solar-energy prediction method.

## 2. Keywords

Adaptive ray tracing; solar shading; geometric visibility; photovoltaic systems; bounding volume hierarchy; LiDAR; point clouds; uncertainty quantification; numerical integration; shadow boundaries; reproducible computational experiments.

## 3. Introduction

Shading in photovoltaic installations is a geometric and radiative-transfer problem. Buildings, terrain, trees, rooftop equipment, and neighbouring modules may obscure part of a receiver. The resulting effect depends on solar position and time, receiver orientation, obstacle geometry, solar-disc angular extent, sky radiance, ground reflectance, and the electrical interconnection of PV cells and modules.

A uniform grid is conceptually simple and reproducible, but its cost increases with receiver resolution. A coarse grid can miss narrow projected obstacles. A uniformly fine grid spends samples in regions that are completely illuminated or completely shaded. Adaptive spatial sampling offers a means to concentrate computation near regions of high numerical variation or high physical importance.

TASER is proposed as a framework for connecting terrain/obstacle geometry, visibility sampling, local refinement, uncertainty propagation, and quantity-of-interest (QoI) sensitivity. The distinction between the general framework and the current prototype is essential: the paper describes a research architecture, while the executable implementation presently covers a narrow geometric subset.

The implementation and experiments reported here are intentionally isolated from Mahras production-energy calculations. No production database, user configuration, or existing energy-yield pipeline is modified by this research prototype.

## 4. Problem statement

Let P be a receiver surface and let s(t) be the unit vector from a receiver point towards the apparent solar-disc centre. For an opaque obstacle scene G, define binary visibility V(x,s) as one when the ray from x towards the Sun is unobstructed and zero otherwise.

For a point-Sun model, the geometric shadow fraction is:

\[
q_P(t)=
\frac{\int_P [1-V(\mathbf{x},\mathbf{s}(t))]\,dA}
{\int_P dA}.
\]

The numerical problem is to estimate qP with controlled computational cost. A general TASER implementation would also estimate uncertainty and the effect of local shadow error on a physical QoI such as plane-of-array irradiance or energy. Those extensions require a physically complete irradiance and electrical model and are not implemented in the present code.

The current executable domain is restricted to:
- one horizontal axis-aligned rectangular receiver in z = 0;
- opaque triangle-mesh obstacles expressed in a common metric coordinate frame;
- a unit receiver-to-Sun vector with positive vertical component;
- direct-beam point-Sun binary visibility;
- geometric area fraction, not PV power or energy.

## 5. Related work

### 5.1 Adaptive discretization and quadrature

Adaptive mesh refinement is an established numerical strategy for concentrating degrees of freedom in regions with large local indicators. TASER adopts the general principle but applies it to receiver-surface visibility integration. A valid comparison must distinguish a practical local refinement heuristic from a formally controlled adaptive integration scheme. In particular, a difference between two quadrature levels is an estimator unless a convergence theorem and its assumptions are established.

### 5.2 Ray-triangle intersection and acceleration structures

The implementation uses BVH acceleration and Möller–Trumbore ray-triangle intersection through the existing Mahras geometry module. A median-split BVH is useful for repeated queries over a static triangle scene. Its traversal cost remains scene-dependent; a universal logarithmic worst-case guarantee is not claimed.

### 5.3 Solar position and irradiance

The NREL Solar Position Algorithm (SPA) is an appropriate reference for high-accuracy solar position. The current Mahras solar-position module uses simplified NOAA equations and does not claim SPA-level metrological accuracy. Direct, diffuse, and ground-reflected irradiance must be modelled separately. The current TASER prototype only evaluates geometric direct-beam visibility and does not calculate plane-of-array irradiance.

### 5.4 LiDAR and terrain modelling

Airborne and UAV LiDAR can support high-resolution terrain and obstacle reconstruction. Point density alone does not determine geometric quality; horizontal and vertical accuracy, registration, point classification, scan geometry, acquisition date, coordinate reference systems, and vertical datums are important. A reconstructed obstacle model is a source of geometry, not an observed time-dependent shadow mask.

### 5.5 PV mismatch and electrical response

The fraction of receiver area shaded is not generally equal to the fraction of electrical power lost. Module topology, cell strings, bypass diodes, module orientation, inverter operation, and diffuse irradiance determine the electrical response. The present prototype must therefore not be interpreted as a PV power-loss model.

## 6. Physical and geometric foundations

### 6.1 ENU frame and solar direction

The local coordinate frame is right-handed East-North-Up:
- x points East;
- y points North;
- z points Up.

The vector s points from the receiver towards the Sun. The incoming beam direction is −s. During daytime, sz > 0. A visibility query begins at x + εs and proceeds in direction s, where ε is a small geometric offset.

All obstacle and receiver data must be expressed in one metric frame. A production workflow must record the horizontal CRS, vertical datum, units, true-north/grid-north conversion, and the transformation pipeline.

### 6.2 General receiver representation

A general receiver patch may be parameterized by:

\[
\mathbf{r}(u,v):\mathcal{D}\subset\mathbb{R}^2\rightarrow\mathbb{R}^3.
\]

Its area element is:

\[
dA=
\left\lVert
\frac{\partial\mathbf{r}}{\partial u}\times
\frac{\partial\mathbf{r}}{\partial v}
\right\rVert du\,dv,
\]

and its local unit normal is:

\[
\mathbf{n}=
\frac{\mathbf{r}_u\times\mathbf{r}_v}
{\lVert\mathbf{r}_u\times\mathbf{r}_v\rVert}.
\]

This is the theoretical generalization. The current executable adaptive routine does not accept such a parameterization and does not support tilted receivers.

### 6.3 Direct-beam irradiance

For a point-Sun model, the direct component on an unshaded receiver is:

\[
G_b(\mathbf{x},t)=
DNI(t)\max(0,\mathbf{n}(\mathbf{x})\cdot\mathbf{s}(t))
V(\mathbf{x},\mathbf{s}(t)).
\]

The current TASER routine returns only a geometric shadow-area fraction. It does not calculate the above irradiance term because its receiver normal and irradiance time series are not part of the current function API.

### 6.4 Finite solar disc and penumbra

A finite solar disc requires angular integration:

\[
V_\odot(\mathbf{x},t)=
\int_{\Omega_\odot}
V(\mathbf{x},\boldsymbol{\omega},t)
w_\odot(\boldsymbol{\omega})\,d\boldsymbol{\omega},
\]

where w is normalized over the solar disc. The result can lie between zero and one and represent penumbra. This is proposed for future work; the current model uses a point Sun and binary visibility.

### 6.5 Diffuse-sky and ground-reflected components

Diffuse sky irradiance requires integration over the sky hemisphere:

\[
G_d(\mathbf{x},t)=
\int_{\Omega_{\mathrm{sky}}}
L_{\mathrm{sky}}(\boldsymbol{\omega},t)
\max(0,\mathbf{n}\cdot\boldsymbol{\omega})
V(\mathbf{x},\boldsymbol{\omega},t)\,d\boldsymbol{\omega}.
\]

Ground-reflected irradiance must be integrated over the lower hemisphere using a ground radiance model:

\[
G_g(\mathbf{x},t)=
\int_{\Omega_{\mathrm{ground}}}
L_g(\boldsymbol{\omega},t)
\max(0,\mathbf{n}\cdot\boldsymbol{\omega})
V(\mathbf{x},\boldsymbol{\omega},t)\,d\boldsymbol{\omega}.
\]

These terms are not implemented in the present adaptive routine.

## 7. Mathematical problem definition

### 7.1 Binary visibility and geometric shadow fraction

For opaque geometry:

\[
V(\mathbf{x},\mathbf{s})=
\begin{cases}
1,&\text{unobstructed ray},\\
0,&\text{ray intersects an opaque obstacle}.
\end{cases}
\]

The receiver shadow fraction qP is dimensionless and lies in [0,1].

### 7.2 Coarse/fine discrepancy

For a cell C, let qC(0) be the parent quadrature estimate and qC(1) the area-consistent mean of the four child estimates:

\[
\delta_C=|q_C^{(1)}-q_C^{(0)}|.
\]

The normalized discrepancy indicator is:

\[
D_C=\min\left(1,\frac{\delta_C}{\max(\tau_q,\epsilon_0)}\right).
\]

A local area-weighted estimator is:

\[
\widehat E_C^{shadow}=\frac{A_C}{A_P}\delta_C.
\]

This value is an a-posteriori discrepancy estimator, not a guaranteed upper bound on the true error. If all parent and child quadrature nodes miss a narrow obstacle projection, the discrepancy can be zero while the true shadow is non-zero.

### 7.3 Projected-footprint guard for the horizontal receiver

For the specific receiver plane z = 0, a point p on an obstacle can be projected backwards along s to:

\[
\mathbf{q}_{xy}=
\mathbf{p}_{xy}-\frac{p_z}{s_z}\mathbf{s}_{xy}.
\]

The current implementation clips and projects obstacle triangles onto z = 0. If every quadrature sample is clear, the projected obstacle-footprint area in the cell may be used as an additional missed-shadow risk:

\[
\widehat E_C^{shadow}\leftarrow
\max\left(\widehat E_C^{shadow},
\frac{A_{C,projected}^{possible}}{A_P}\right).
\]

Projected triangle areas are summed rather than combined into a geometric polygon union. Overlap can therefore overestimate possible shadow area. This is a geometry-specific guard for opaque obstacles and a horizontal receiver, not a general error proof.

### 7.4 Boundary activity

The general proposed indicator is:

\[
B_C^{geom}=
\min\left(1,\frac{\ell_{\partial C}}
{4\sqrt{A_C}+\epsilon_0}\right),
\]

where the boundary length is measured from an independently specified contour representation.

The current code instead uses:

\[
B_C^{code}=\frac{n_{mixed,C}}{4},
\]

where n mixed is the number of four child cells containing both illuminated and blocked samples among nine quadrature points. This is a dimensionless mixed-sample proxy, not a contour-length estimate.

### 7.5 Uncertainty

Input uncertainty, model uncertainty, numerical estimator, and error must not be conflated. Input uncertainty can include LiDAR coordinate error, registration error, timestamps, solar position, and irradiance. Model uncertainty can include obstacle representation, vegetation transmission, and radiative-transfer assumptions. Numerical discrepancy is not an uncertainty distribution.

A possible general indicator is:

\[
U_C=\min\left(1,\frac{\sigma_{Q,C}}{u_0+\epsilon_0}\right).
\]

Spatially correlated elevation errors require a covariance-aware perturbation model. Independent noise applied independently to every point is not generally a defensible terrain-error model.

**Current code:** U is identically zero because stochastic geometry/input propagation and Monte Carlo are not implemented. This means the component is disabled, not that physical uncertainty is zero.

### 7.6 Energy or QoI importance

For an actual physical quantity of interest Q, a first-order local contribution can be defined as:

\[
E_C^{QOI}=
\left|\frac{\partial Q}{\partial q_C}\right|\delta_C
\]

with a normalized indicator:

\[
I_C=\min\left(1,\frac{E_C^{QOI}}{E_{ref}+\epsilon_0}\right).
\]

This requires a defined irradiance and electrical model and a fixed reference scale.

**Current code:** direct_energy_weight is a user-supplied dimensionless importance scalar in [0,1]. It is not DNI, energy, or a computed derivative of Q. The scalar is now retained in the priority expression and is no longer algebraically cancelled.

### 7.7 Combined score and priority

Let non-negative weights sum to one:

\[
S_C=w_UU_C+w_BB_C+w_DD_C+w_II_C,\qquad
\sum_k w_k=1.
\]

The general priority is:

\[
\Pi_C=\frac{\widehat E_C^{QOI}S_C}{\widehat C_C}.
\]

An expanded measured cost model could be:

\[
\widehat C_C=
c_r\Delta N_{ray}
+c_t\Delta N_{tri}
+c_b\Delta N_{BVH}
+c_0.
\]

**Current executable priority:**

\[
\Pi_C=\frac{\widehat E_C^{shadow}S_C}{180}.
\]

The constant 180 is the number of receiver sample rays used to evaluate the four child estimators (four child estimators × 45 sample points each). It does not represent triangle-intersection count, BVH node visits, or CPU time. The default indicator weights are 0.25 each. U is zero and I is a scalar proxy; the current priority is therefore not a fully uncertainty- or energy-aware optimizer.

### 7.8 Error versus uncertainty versus sensitivity

- Error is a difference from an independent reference.
- Uncertainty describes a distribution or interval induced by imperfect knowledge.
- Sensitivity is the response of an output to a perturbation or parameter.

The estimated absolute error field in the current code sums local discrepancy/footprint-risk estimators and is not a mathematically certified bound.

## 8. TASER architecture

The intended general architecture separates:
1. Geometry and coordinate preprocessing;
2. Solar position and time-series irradiance;
3. Visibility/ray tracing and acceleration structure;
4. Adaptive surface integration;
5. Input/model uncertainty propagation;
6. QoI sensitivity and energy integration;
7. Validation, statistics, and provenance.

The present executable prototype implements only part of stages 3 and 4, with minimal inputs and analytic synthetic tests. The other stages are methodological modules, proposed for future development.

## 9. Executable algorithm

### 9.1 Cell evaluation

For each cell:
1. Generate 3×3 Gauss–Legendre points for the parent.
2. Generate 3×3 points for each of the four child rectangles.
3. Concatenate the 45 points and evaluate visibility in one ray-tracing batch.
4. Calculate parent and child shadow fractions.
5. Calculate the coarse/fine discrepancy, normalized D, and mixed-child B proxy.
6. If all parent and child samples are unblocked, calculate projected obstacle footprint risk.
7. Set U = 0 and I = direct_energy_weight.
8. Calculate the weighted score and cell priority.

### 9.2 Priority queue and budgets

The initial root estimate uses 45 sample rays. One split evaluates four child estimators and adds 180 sample rays. Before splitting, the routine checks:
- whether the selected cell itself is below max_depth;
- whether the selected bounds can be bisected numerically;
- whether max_cells would be exceeded (one split adds three active leaves);
- whether max_rays would be exceeded by the next 180 samples.

Stale heap entries are ignored. If no eligible leaf remains, a non-converged status is returned. Invalid input raises ValueError.

### 9.3 Pseudocode

\`\`\`text
validate receiver bounds, triangle array, solar vector and budgets
prepare obstacle triangle BVH once
build projected obstacle-footprint index for horizontal receiver
evaluate root parent plus four child quadratures

while aggregate local estimator exceeds absolute tolerance:
    pop highest-priority live leaf
    skip stale, max-depth or unsplittable leaves
    check active-leaf and sample-ray budgets
    replace selected leaf by four child cells
    evaluate each new cell with one batched 45-ray query
    update priority queue and aggregate estimator

return area-weighted shadow fraction, estimator, ray count,
       refinement counts, maximum depth and stopping status
\`\`\`

## 10. Computational complexity

For NT triangles, a balanced median-split BVH construction is typically O(NT log NT) with O(NT) storage. Traversal cost is scene-dependent and no universal logarithmic worst-case bound is asserted for arbitrary overlapping bounds.

Prepared BVH reuse removes repeated construction of the same obstacle hierarchy during one TASER call. Batching parent and child point sets reduces the number of small ray-tracing calls per cell estimate from five to one while preserving the sample locations. Neither change alone proves a general speedup. Runtime must be measured under equal geometry, ray sets, hardware, and implementation conditions.

## 11. Software implementation

The implementation is in:
- solar/taser_adaptive.py;
- view/solar_shadow_geometry.py.

The adaptive routine validates bounds, finite values, triangle-array shape, sun direction, ray epsilon, maximum distance, priorities and budgets. It uses NumPy and the existing Mahras ray-tracing module. It does not alter production energy-yield code or databases.

The prepared-BVH interface is backward-compatible: the ray-tracing function accepts an optional prebuilt hierarchy. Without that argument, its existing behaviour of building a hierarchy from the supplied triangles remains available.

The downloader at validation/taser/dataset_fetch.py accepts a curated HTTPS manifest. It uses retries, temporary files and atomic replacement, optional expected SHA-256 and size checks, provenance metadata, cache validation, and path-traversal rejection. It does not discover or bypass gated dataset URLs. Its unit tests use mocked responses and do not mean a real dataset has been downloaded.

## 12. Data and experimental scenes

### 12.1 Analytic synthetic scenes

The benchmark uses a 1 m × 1 m horizontal receiver with:
- empty obstacle scene, exact q = 0;
- fully occluding horizontal roof, exact q = 1;
- vertical analytic wall with exact projected polygon area;
- narrow wall positioned between coarse quadrature nodes.

The receiver bounds, triangle geometry, solar vectors, sample budget, and seed are recorded in the JSON manifest.

### 12.2 Public LiDAR candidates

Candidate datasets include:
- Hessigheim 3D (H3D), for dense UAV LiDAR and textured meshes;
- AHN4, a 0.5 m national DSM/DTM raster product for the Netherlands;
- USGS 3DEP, including project-specific LAS/LAZ and published quality levels;
- DALES, an annotated airborne LiDAR dataset for semantic classes.

The access requirements, licences, spatial reference information, density/quality details, and intended uses are recorded in docs/TASER_dataset_register_2026-12-03.md. As of this revision, none of these datasets has been downloaded, processed, or used to validate TASER. H3D and DALES access terms require review before use; the DALES labelled dataset has non-commercial restrictions stated by its provider. AHN4 access and licensing details should be confirmed for the selected distribution channel. 3DEP metadata and CRS must be examined per tile/project.

### 12.3 Physical ground truth

No synchronized shadow image, camera mask, POA sensor, pyranometer, or PV DC/AC power measurement was used in the experiments reported here. LiDAR geometry alone cannot establish time-dependent observed shadow.

## 13. Validation methodology

Validation is separated into three levels:
1. Analytic geometric validation against independently derived geometric references;
2. LiDAR geometry validation against independent checkpoints or higher-quality reference geometry;
3. Time-synchronized physical validation against independent shadow imagery and irradiance/power sensors.

The second and third levels are not completed. A future field validation should record survey date, receiver geometry, panel pose, obstacle geometry, timestamp/time zone, solar position, sensor calibration, irradiance components, image labels, and data provenance.

## 14. Results

### 14.1 Unit and integration tests

The current GitHub Actions evidence:
- TASER workflow run #17: 17 TASER geometry tests and 6 dataset-downloader tests passed.
- Mahras geometry workflow run #120: 10 ray-geometry tests, 27 rooftop/obstacle tests, and 17 TASER tests passed.

The run durations are test-runner durations and are not algorithm performance benchmarks. These tests cover the implemented horizontal receiver geometry and selected input/budget cases; they do not validate tilted TASER receivers, finite solar-disc penumbra, diffuse radiation, or field shadow.

### 14.2 Analytic synthetic benchmark

The synthetic benchmark was executed in GitHub Actions with Python 3.12.16 and NumPy 2.5.5. Four methods were compared: TASER, uniform midpoint grid, seeded Monte Carlo, and a simple mixed-sample adaptive quadtree baseline. The configured fixed-method sample budget was 15,876.

#### Analytic wall

Exact shadow fraction: 0.03867513459481292.

| Method | Estimate | Absolute error | Relative error | Samples/rays | Runtime (s) |
|---|---:|---:|---:|---:|---:|
| TASER | 0.0390625000 | 0.0003873654 | 1.0016% | 5,265 | 0.631582 |
| Uniform midpoint | 0.0403124213 | 0.0016372867 | 4.2334% | 15,876 | 0.070822 |
| Monte Carlo | 0.0378558831 | 0.0008192515 | 2.1183% | 15,876 | 0.006762 |
| Simple adaptive quadtree | 0.0000000000 | 0.0386751346 | 100.0000% | 9 | 0.000808 |

In this one run, TASER produced a smaller error than uniform midpoint using about 66.8% fewer sample rays, but took about 8.92 times as long as uniform midpoint and about 93.4 times as long as Monte Carlo. The simple quadtree missed the wall at its root samples, stopped after nine points, and returned zero shadow. This is a failure of that particular baseline, not evidence that all quadtree methods fail.

#### Narrow wall

Exact shadow fraction: 0.0023205080756887753.

| Method | Estimate | Absolute error | Relative error | Samples/rays | Runtime (s) |
|---|---:|---:|---:|---:|---:|
| TASER | 0.0022243924 | 0.0000961157 | 4.1420% | 765 | 0.066150 |
| Uniform midpoint | 0.0025195263 | 0.0001990183 | 8.5765% | 15,876 | 0.074739 |
| Monte Carlo | 0.0023935500 | 0.0000730419 | 3.1477% | 15,876 | 0.004896 |
| Simple adaptive quadtree | 0.0000000000 | 0.0023205081 | 100.0000% | 9 | 0.000799 |

TASER used about 95.2% fewer sample rays than fixed methods and had a lower error than uniform midpoint in this run. It was about 11.5% faster than uniform midpoint but about 13.5 times slower than Monte Carlo. Monte Carlo had the lowest error for the selected seed. Thus, the results do not show unconditional accuracy or runtime superiority.

In the empty and full-occlusion scenes, all four methods returned exact fractions of zero and one. Relative error is undefined when the exact reference is zero.

### 14.3 Single-run batching observation

Batching the parent and four child quadrature point sets into one visibility call changed the measured time in single GitHub-hosted-runner executions:
- analytic wall: 0.895699 s before batching, 0.631582 s after;
- narrow wall: 0.087281 s before batching, 0.066150 s after.

These are single observations, not statistically controlled speedup estimates. The optimized TASER remains slower than uniform midpoint in the analytic-wall scene.

### 14.4 Memory and timing interpretation

Memory in the CSV is the Python-traced peak from tracemalloc. It does not include every native NumPy allocation and is not total process RSS. Wall-clock time from a single GitHub-hosted runner depends on runner scheduling and environment. These results should not be used for production capacity planning.

## 15. Comparison with reference methods

The benchmark currently compares TASER with:
- uniform midpoint sampling;
- seeded Monte Carlo sampling;
- a simple adaptive-quadtree baseline based on mixed samples.

A fixed-resolution ray-tracing comparison, a production-quality adaptive-quadtree method, and an independent physical/shadow solver have not yet been integrated. The current single-run synthetic comparison is not a publication-grade multi-method performance study.

Future comparisons must use:
- identical geometry and receiver;
- identical solar vectors and timestamps;
- equal sample budgets and separate equal-target-error experiments;
- equivalent geometry preparation and BVH accounting;
- repeated runs on a specified/pinned machine;
- independent exact or observed references;
- runtime, memory, ray count, triangle tests, and error curves.

## 16. Ablation study

The intended ablation matrix includes no adaptive indicator, U only, B only, D only, I only, U+B, U+D, B+D, and the full U+B+D+I combination, with supplementary leave-one-out runs.

A meaningful U/B/D/I ablation is not yet possible because:
- U is not implemented and is identically zero;
- B is a sampled mixed-child proxy;
- D is a parent/child discrepancy estimator;
- I is a normalized input scalar rather than a physical QoI derivative.

A unit test confirms that changing I changes cell priority ordering. This validates the parameter's influence on the implemented score; it does not demonstrate improved shadow accuracy or energy prediction.

## 17. Uncertainty analysis

No Monte Carlo propagation of LiDAR height, registration, solar-position, or irradiance uncertainty is implemented in the adaptive core. No confidence interval or empirical coverage rate is therefore reported.

A future uncertainty module should define:
- the joint probability model for input errors;
- spatial covariance of elevation/registration errors;
- distributions for time, solar position and irradiance;
- model-form uncertainty for vegetation and surface representation;
- propagation through geometric visibility;
- calibrated interval coverage against independent reference data.

A deterministic output from the current prototype must not be described as a zero-uncertainty estimate.

## 18. Discussion

The current analytic benchmark demonstrates two useful points. First, the projected-footprint cue can preserve sensitivity to a narrow obstacle that would otherwise be missed by all coarse quadrature samples in the tested horizontal setup. Second, sample count alone is an inadequate proxy for runtime. The adaptive implementation performs multiple queue updates and geometry queries, and the measured wall-clock cost can exceed a vectorized uniform or Monte Carlo batch even when fewer sample points are used.

The simple quadtree baseline reveals how a mixed-sample indicator can falsely converge if the root samples miss a thin obstacle. It should be improved with geometric candidate detection or other robust criteria before it can serve as a fair competitor. The failure is retained because it is relevant to the limitations of purely sample-based boundary detection.

The current priority score is internally consistent with its executable indicators, but it does not yet realize the intended full multi-physics QoI sensitivity or uncertainty-aware allocation. Further work must determine whether the complete architecture yields meaningful gains across representative sites and conditions.

## 19. Limitations

The current adaptive implementation does not support:
- tilted or arbitrary receiver surfaces;
- non-rectangular or curved receiver patches;
- DEM/DSM/LAZ ingestion, CRS transformation, or vertical-datum quality control;
- stochastic geometry/input uncertainty or Monte Carlo uncertainty propagation;
- finite solar-disc penumbra;
- diffuse-sky visibility or ground-reflected irradiance;
- semi-transparent vegetation;
- PV module/string/bypass-diode electrical response;
- full annual POA and energy integration;
- LiDAR validation;
- time-synchronized field-shadow validation.

The projected-footprint cue is specific to opaque triangle obstacles projected onto the horizontal z = 0 receiver. It sums projected triangle areas without geometric union and can overestimate overlapping footprints. The coarse/fine discrepancy remains an estimator, not a guaranteed error bound.

## 20. Threats to validity

- **Construct validity:** geometric shadow-area fraction is not electrical energy loss.
- **Reference validity:** analytic scenes cover only a small set of exact configurations.
- **Sampling bias:** one Monte Carlo seed cannot characterize sampling variance.
- **Baseline validity:** the simple quadtree baseline is intentionally limited and fails on missed root samples.
- **Performance validity:** only one CI execution per case is reported; runner hardware and scheduling are not controlled experimental factors.
- **Memory validity:** tracemalloc omits some native allocations and total RSS.
- **External validity:** four synthetic scenes do not represent diverse terrain, buildings, trees, climates, and panel poses.
- **Data validity:** no LiDAR or field datasets have been used.
- **Statistical validity:** no independent repeated trials, confidence intervals, or hypothesis tests have been computed.

## 21. Conclusions

TASER is proposed as a terrain-adaptive framework for geometric shadow estimation and local computational refinement. A limited horizontal-receiver prototype is implemented in Mahras. Its priority formula, energy-relevance influence, max-depth behavior, sample/cell budgets, BVH reuse, narrow-obstacle cue, and batched parent/child ray queries have been revised and covered by deterministic tests.

A synthetic analytic benchmark has been run and its CSV, JSON manifest, SVG plot, and report have been stored in the repository. The results show lower error than a uniform midpoint grid on two specified wall scenes but higher runtime in one of them; seeded Monte Carlo is both faster and more accurate in the narrow-wall scene for the selected seed. A simple adaptive-quadtree baseline misses the non-trivial shadows. These findings are limited to the benchmark and do not support general algorithmic superiority.

TASER is not yet LiDAR-validated or field-validated and cannot yet predict PV energy losses. Its current scientific classification is a methodological framework with an initial computational/analytic validation.

## 22. Future work

1. Generalize receiver integration to tilted planar and triangulated receiver surfaces.
2. Add robust CRS/vertical datum-aware LiDAR ingestion and surface reconstruction.
3. Quantify geometry and registration uncertainty with spatial covariance.
4. Implement finite solar-disc integration and penumbra.
5. Add diffuse-sky and ground-reflected irradiance.
6. Add vegetation transmittance or a physically justified canopy model.
7. Couple shadow output to cell/module/string and bypass-diode electrical models.
8. Acquire H3D, AHN4, USGS 3DEP, or DALES assets under verified terms and metadata.
9. Conduct time-synchronized camera/POA/pyranometer field validation.
10. Implement a stronger adaptive-quadtree baseline, fixed-resolution ray tracing, and full ablation.
11. Repeat performance tests with warm-up and at least 20 paired runs on pinned hardware.
12. Report RSS, BVH traversal/triangle-test counts, convergence curves, and block-bootstrap confidence intervals.

## 23. References

1. Reda, I., & Andreas, A. (2004). Solar position algorithm for solar radiation applications. *Solar Energy*, 76(5), 577–589. https://doi.org/10.1016/j.solener.2003.12.003
2. Reda, I., & Andreas, A. (2008). *Solar Position Algorithm for Solar Radiation Applications (Revised)*. NREL/TP-560-34302. https://doi.org/10.2172/15003974
3. Möller, T., & Trumbore, B. (1997). Fast, minimum storage ray-triangle intersection. *Journal of Graphics Tools*, 2(1), 21–28. https://doi.org/10.1080/10867651.1997.10487468
4. Berger, M. J., & Oliger, J. (1984). Adaptive mesh refinement for hyperbolic partial differential equations. *Journal of Computational Physics*, 53(3), 484–512. https://doi.org/10.1016/0021-9991(84)90073-1
5. Perez, R., Seals, R., & Michalsky, J. (1990). Modeling daylight availability and irradiance components from direct and global irradiance. *Solar Energy*, 44(5), 271–289. https://doi.org/10.1016/0038-092X(90)90055-H
6. Hay, J. E., & Davies, J. A. (1980). Calculation of the solar radiation incident on an inclined surface. *Proceedings of the First Canadian Solar Radiation Data Workshop*.
7. Reindl, D. T., Beckman, W. A., & Duffie, J. A. (1990). Evaluation of hourly tilted surface radiation models. *Solar Energy*, 45(1), 9–17. https://doi.org/10.1016/0038-092X(90)90061-G
8. Klucher, T. M. (1979). Evaluation of models to predict insolation on tilted surfaces. *Solar Energy*, 23(2), 111–114. https://doi.org/10.1016/0038-092X(79)90110-5
9. Quaschning, V., & Hanitsch, R. (1996). Numerical simulation of current-voltage characteristics of photovoltaic systems with shaded solar cells. *Solar Energy*, 56(6), 513–520. https://doi.org/10.1016/0038-092X(96)00006-0
10. Bishop, J. W. (1988). Computer simulation of the effects of electrical mismatches in photovoltaic cell interconnection circuits. *Solar Cells*, 25(1), 73–89. https://doi.org/10.1016/0379-6787(88)90059-2
11. McKay, M. D., Beckman, R. J., & Conover, W. J. (1979). A comparison of three methods for selecting values of input variables in the analysis of output from a computer code. *Technometrics*, 21(2), 239–245. https://doi.org/10.1080/00401706.1979.10489755
12. Sobol, I. M. (2001). Global sensitivity indices for nonlinear mathematical models and their Monte Carlo estimates. *Mathematics and Computers in Simulation*, 55(1–3), 271–280. https://doi.org/10.1016/S0378-4754(00)00270-6
13. Holmgren, W. F., Hansen, C. W., & Mikofski, M. A. (2018). pvlib python: a Python package for modeling solar energy systems. *Journal of Open Source Software*, 3(29), 884. https://doi.org/10.21105/joss.00884
14. Varney, N., Asari, V. K., & Graehling, Q. (2020). DALES: A Large-scale Aerial LiDAR Data Set for Semantic Segmentation. *CVPR Workshops*. https://openaccess.thecvf.com/content_CVPRW_2020/papers/w11/Varney_DALES_A_Large-Scale_Aerial_LiDAR_Data_Set_for_Semantic_Segmentation_CVPRW_2020_paper.pdf
15. Hessigheim 3D (H3D) benchmark paper. (2021). *ISPRS Open Journal of Photogrammetry and Remote Sensing*. https://doi.org/10.1016/j.ophoto.2021.100001
16. U.S. Geological Survey. *3D Elevation Program (3DEP) Lidar Base Specification and Quality Levels*. https://www.usgs.gov/3d-elevation-program/topographic-data-quality-levels-qls
17. Actueel Hoogtebestand Nederland. *AHN4 Digital Elevation Model*. https://doi.org/10.5069/G9CN725M
