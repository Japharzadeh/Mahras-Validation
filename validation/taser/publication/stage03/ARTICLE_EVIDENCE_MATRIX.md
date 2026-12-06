# Stage 03 article evidence matrix

Use this matrix when drafting the TASER manuscript. Claims must remain within the experiment's design and numerical reference boundary.

| Candidate manuscript statement | Evidence | Status | Required wording/qualification |
|---|---|---|---|
| The Stage 03 benchmark completed six fixed real-LiDAR cases | Source report, case metadata, raw CSV/JSON | Supported | Say six selected/fixed cases; do not imply broad population sampling |
| Deterministic methods were timed over 20 measured repetitions after 3 warm-ups | Raw deterministic CSV and report | Supported | Distinguish warm-ups from measured repetitions |
| Monte Carlo used 30 seeds per case and budget at 256, 1,024, 4,096 and 16,384 rays | Raw seed CSV and report | Supported | Seeds are conditional on each fixed geometry |
| Stage 02 dense-reference values were reproduced from serialized inputs | Report and structured results | Supported numerically | This is reproducibility against a numerical reference, not physical truth |
| Default TASER reduced ray count relative to dense uniform reference | Per-case summary and raw measurements | Supported for tested cases | Report exact definition and per-case range; do not infer runtime speedup |
| TASER is faster than uniform sampling | Timing summaries | Not supported | The report shows a higher mean median runtime for default TASER than dense uniform reference |
| TASER is physically more accurate than field observations | No field measurements | Not tested | Requires independent field-shadow/irradiance ground truth |
| The method predicts PV energy loss or energy yield | Not part of current model | Not supported | Requires electrical/irradiance model and validation |
| Quadtree convergence guarantees a specified realized error | Quadtree status and realized errors | Not supported | Internal convergence flag and realized error are distinct quantities |
| B, D and I have been fully characterized as physical error indicators | Ablation tables and implementation semantics | Partially supported | B is a mixed-child sample proxy; D is a parent/child discrepancy estimator; I is a supplied normalized scalar |
| Full U/B/D/I ablation was performed | U is identically zero/unimplemented | Not supported | State explicitly that U-related ablations were unavailable |
| Quadtree is a state-of-the-art external baseline | In-house implementation | Not supported | Describe as an in-house geometry-aware quadtree comparator |
| Runtime results generalize to dedicated hardware | GitHub-hosted runner only | Not supported | Identify runner and software environment; repeat on pinned hardware |
| The method is validated for tilted receivers, diffuse sky, penumbra, vegetation or multiple physical effects | Outside executable scope | Not tested | Keep these outside the claims |

## Essential discussion points

1. **Accuracy–cost trade-off:** ray-count reduction is not synonymous with wall-clock acceleration. The benchmark's timing results must be reported alongside ray counts.
2. **Reference dependence:** the dense reference shares geometry and ray-model assumptions with the tested methods. This supports numerical consistency, not independent physical accuracy.
3. **Convergence semantics:** report internal convergence and realized error separately. A converged status can coexist with a realized error above a chosen tolerance.
4. **Sampling scope:** the six cases are fixed, selected geometries/directions. Monte Carlo seeds do not increase the number of independent sites.
5. **Ablation scope:** U is inactive; I is not a physical sensitivity derivative; D is not a guaranteed error bound.
6. **Baseline independence:** the Quadtree comparator is in-house and shares some geometry utilities; avoid claims of independent external benchmarking.

## Recommended manuscript tables and figures

- Table: case metadata, source dataset, geometry size, solar azimuth/altitude and reference fraction.
- Table: per-case method accuracy, ray count and median runtime with intervals.
- Figure: per-case accuracy versus ray budget (uniform and Monte Carlo).
- Figure: Monte Carlo error distribution by budget, with seed-level uncertainty.
- Figure: ablation comparison of realized error, ray count and runtime (separate panels or normalized axes).
- Supplementary data: raw deterministic timings, all Monte Carlo seeds, complete method/ablation/budget CSVs, full JSON and provenance manifest.

All manuscript figures should be regenerated from the archived CSV/JSON, not manually digitized from the SVG previews.
