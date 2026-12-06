# TASER mathematical method specification

**Status:** implementation-aligned specification for the current horizontal-receiver prototype.  
**Scope:** deterministic direct-beam shadow-area integration over an opaque triangular obstacle mesh.

## 1. Problem definition

Let the receiver be the horizontal rectangle

\[
R=[x_0,x_1]\times[y_0,y_1],\qquad A_R=(x_1-x_0)(y_1-y_0),
\]

located in the plane \(z=0\). Let \(\mathcal T=\{T_1,\ldots,T_m\}\) be opaque, world-space triangles and let \(\mathbf u\) be a unit vector pointing from the receiver toward the Sun, with \(u_z>0\).

For a receiver point \(\mathbf p=(x,y,0)\), cast the ray

\[
\mathbf r(t)=\mathbf p+\varepsilon\mathbf u+t\mathbf u,\qquad
0<t\le L,
\]

where \(\varepsilon\) is the ray-origin offset and \(L\) is the maximum ray distance. Define the binary blocked indicator

\[
b(x,y)=
\begin{cases}
1,&\text{if the ray intersects at least one triangle in }\mathcal T,\\
0,&\text{otherwise.}
\end{cases}
\]

The target quantity is the direct-beam shadow fraction

\[
F=\frac{1}{A_R}\int_R b(x,y)\,dA.
\]

This is an area fraction, not irradiance, electrical power, annual energy yield, or PV-cell mismatch.

## 2. Cell quadrature and local discrepancy

For each rectangular cell \(C\subseteq R\), evaluate the tensor-product 3-point Gauss-Legendre rule (nine receiver samples) and its normalized weights \(w_i\), where \(\sum_{i=1}^{9}w_i=1\):

\[
Q_C^{(0)}=\sum_{i=1}^{9}w_i b(\mathbf p_i).
\]

Split \(C\) into four equal-area children \(C_1,\ldots,C_4\). Evaluate the same nine-point rule in each child and define

\[
Q_C^{(1)}=\frac14\sum_{j=1}^{4}Q_{C_j}^{(0)}.
\]

The local coarse/fine discrepancy is

\[
\delta_C=\left|Q_C^{(1)}-Q_C^{(0)}\right|,
\qquad
E_C=\frac{A_C}{A_R}\delta_C.
\]

\(E_C\) is an a-posteriori error indicator, **not a guaranteed upper bound** on the true integration error.

### Missed-shadow safeguard

When both parent and child estimates are zero, the implementation computes the sum of projected, cell-clipped triangle-footprint areas, capped by the cell area:

\[
A_C^{\mathrm{proj}}=
\min\left(A_C,\sum_{k=1}^{m}
\operatorname{area}(P_k\cap C)\right),
\]

where \(P_k\) is the triangle footprint projected along \(-\mathbf u\) onto \(z=0\), after clipping to the configured ray-distance range. The error indicator becomes

\[
E_C\leftarrow\max\left(E_C,\frac{A_C^{\mathrm{proj}}}{A_R}\right).
\]

Overlapping projected triangles are not unioned, so their summed area can overestimate the footprint union. This safeguard is a refinement trigger, not a proof of the true shadow area.

## 3. Refinement indicators

The active indicators are dimensionless and lie in \([0,1]\):

**Boundary mixture**

A child is mixed when its nine binary samples contain both blocked and unblocked values. If \(n_{\mathrm{mixed}}\) of four children are mixed,

\[
B_C=\frac{n_{\mathrm{mixed}}}{4}.
\]

**Discrepancy**

For configured absolute tolerance \(\tau>0\),

\[
D_C=\min\left(1,\frac{\delta_C}{\max(\tau,10^{-12})}\right).
\]

**Importance**

\[
I_C=I_0,
\]

where \(I_0\in[0,1]\) is the user-supplied, dimensionless direct-energy-relevance scalar. In this prototype it is global, not cell-local, and is not DNI, energy in physical units, or a computed \(|\partial Q/\partial q_C|\).

**Uncertainty**

\[
U_C=0.
\]

Stochastic terrain/input uncertainty propagation is not implemented. Consequently, no U-only or full U/B/D/I ablation is supported by this implementation.

The weighted cue is

\[
S_C=w_UU_C+w_BB_C+w_DD_C+w_II_C,
\quad
w_k\ge0,\quad \sum_k w_k=1.
\]

The current default is \((w_U,w_B,w_D,w_I)=(0.25,0.25,0.25,0.25)\), but because \(U_C=0\), this is not a four-active-indicator method.

## 4. Refinement priority and cost

One cell estimate uses nine parent rays and 36 child-quadrature rays, hence 45 rays total. Splitting one selected leaf evaluates four child estimates and therefore costs 180 additional rays. The implemented priority is

\[
\Pi_C=\frac{E_C S_C}{180}.
\]

The queue is a max-priority heap (implemented with negative priorities in Python); equal priorities are resolved by insertion identifier. If \(E_C>0\) but all active weighted cues are zero, the degenerate fallback uses \(S_C=1\) for queue ordering only:

\[
\Pi_C=\frac{E_C}{180}.
\]

This fallback does not change or activate any indicator; it prevents a positive-error cell from receiving zero queue priority solely because its selected cue vanishes. If \(E_C=0\), its priority remains zero.

## 5. Global estimate and stopping rule

For the current active leaf set \(\mathcal L\), the reported estimate is

\[
\widehat F=\frac{1}{A_R}\sum_{C\in\mathcal L}A_CQ_C^{(1)},
\]

and the aggregate estimated error is

\[
E_{\mathrm{agg}}=\sum_{C\in\mathcal L}E_C.
\]

The algorithm reports **CONVERGED** only when

\[
E_{\mathrm{agg}}\le\tau.
\]

Otherwise it repeatedly splits the eligible leaf with largest \(\Pi_C\), subject to all resource constraints:

- active leaf count after split: \(|\mathcal L|+3\le N_{\max}\);
- ray count after split: \(N_{\mathrm{rays}}+180\le N_{\mathrm{rays,max}}\);
- selected depth: \(d_C<d_{\max}\);
- floating-point bounds must admit a strict midpoint split.

If a constraint prevents further refinement while \(E_{\mathrm{agg}}>\tau\), the result is a non-converged status such as `BUDGET_EXHAUSTED`, `MAX_CELLS_REACHED`, `MAX_DEPTH_REACHED`, or `MIN_CELL_SIZE_REACHED`. A resource-limited result must never be relabelled as converged.

The root cell starts at depth zero and uses 45 rays. Each split adds four leaves (net increase of three) and 180 rays. `max_cells` limits active leaves, not total cells ever created.

## 6. Implementation assumptions and exclusions

- Receiver is horizontal and rectangular at \(z=0\).
- Obstacles are opaque triangles; visibility is binary.
- A single deterministic Sun direction is used per evaluation.
- Ray tracing uses the repository's triangle/BVH implementation.
- No solar-disc integration, diffuse sky, ground-reflected irradiance, vegetation transmittance, tilted receiver, stochastic terrain uncertainty, or electrical PV model is included.
- The discrepancy estimator and projected-footprint safeguard are heuristic estimators. Their thresholds are operational stopping criteria, not certified mathematical error bounds.
- Runtime depends on hardware, Python/NumPy versions, BVH implementation, and scene geometry.

## 7. Claims permitted by this specification

The implementation can claim deterministic adaptive estimation of direct-beam shadowed area fraction for the stated geometry, with explicit ray/cell/depth budgets and a reported heuristic aggregate error indicator.

It cannot claim a rigorous absolute-error guarantee, physical energy-importance optimization, uncertainty-aware adaptation, general tilted-surface support, or measured PV energy accuracy.

## 8. Required verification

The corresponding CI suite must test: analytic empty/full-shadow scenes; an analytically computable wall shadow; narrow projected shadows missed by quadrature nodes; priority arithmetic and zero-priority fallback; deterministic repeatability; tolerance-based convergence; and honest budget/depth/cell-limit statuses.
