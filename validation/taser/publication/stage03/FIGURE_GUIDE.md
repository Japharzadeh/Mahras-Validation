# Stage 03 figure guide and manuscript captions

The SVG files in `raw/` are the original figures emitted by the benchmark run. Keep them unchanged as provenance artifacts. For journal submission, regenerate publication-ready figures from the archived CSV/JSON rather than editing the SVGs by hand.

## Figure 1 — Active-indicator ablation: realized error and ray count

Source: `raw/stage03_ablation_error_and_rays.svg`

Suggested caption:

> Comparison of the active TASER indicator configurations across the six fixed LiDAR/solar cases. The plotted realized discrepancy is measured against the Stage 02 dense uniform numerical reference, while ray count represents the number of sampled rays. The reference is numerical and shares the DSM-derived geometry and ray model; it is not field ground truth. U-related ablations are unavailable because the current U component is identically zero. Internal convergence status must not be interpreted as a guarantee that realized error is below an external tolerance.

Reporting notes:
- State whether the plotted values are per-case or aggregated before submission.
- Distinguish dimensionless fraction error from percentage-point difference.
- Include runtime as a separate panel/table; ray reduction alone does not establish wall-clock acceleration.
- Retain all six case-level observations in supplementary data.

## Figure 2 — Monte Carlo error versus sample budget

Source: `raw/stage03_mc_budget_error.svg`

Suggested caption:

> Monte Carlo error behavior at requested ray budgets of 256, 1,024, 4,096 and 16,384, evaluated over 30 random seeds for each of six fixed benchmark cases. The seed replicates characterize sampling variability conditional on each geometry and do not represent independent geographic sites. Error is calculated relative to the Stage 02 dense uniform numerical reference.

Reporting notes:
- Show the number of seeds and the number of fixed cases in the caption.
- State the error metric (MAE/RMSE) and interval construction on the final figure.
- Do not use the 180 seed observations per budget as 180 independent site samples.
- Preserve the raw seed-level CSV alongside every derived figure.

## Reproducible figure generation

A future figure-generation script should:
1. Read only the archived source CSV/JSON files.
2. Assert expected schemas and row counts before plotting.
3. Export vector SVG/PDF and a high-resolution raster version if required.
4. Record the source commit, source file hashes, script version and plotting-library versions.
5. Never silently drop non-converged cases or failed measurements.
