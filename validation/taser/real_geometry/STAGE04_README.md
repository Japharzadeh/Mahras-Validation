# TASER Stage 04 — public evidence package

This directory contains the reproducibility artifacts for the independent Stage 04 geometric-correction experiment. The experiment is **not merged into the production TASER implementation**.

## Start here

## Manuscript

- [Final Persian TASER Stage 04 manuscript](../../../docs/TASER_manuscript_final_stage04_fa.html)
- [Stage 03 comparative benchmark report](../publication/stage03/STAGE03_COMPARATIVE_ABLATION_REPORT.md)


1. [Persian comparative and reproducibility report](STAGE04_COMPARATIVE_REPRODUCIBILITY_FA.md)
2. [Six-case result table](stage04_case_summary.csv)
3. [All 67 raw observations](stage04_raw_measurements.csv)
4. [Aggregate numerical metrics](stage04_aggregate_metrics.json)
5. [Input SHA-256 manifest](stage04_input_manifest.json)
6. [Stage 04 implementation](taser_stage04_geometry_corrections.py)
7. [Aggregator](aggregate_stage04_results.py)
8. [Unit tests](test_stage04_geometry_corrections.py)
9. [Pinned dependencies](stage04_requirements.txt)
10. [Reproduction commands](run_stage04_reproduction.sh)

## Methods

- **A / GEOS:** projected opaque-triangle footprints are clipped to the receiver and dissolved with GEOS polygon union.
- **B / boundary quadtree:** the union boundary guides local quadtree refinement; unresolved terminal boundary cells contribute to a conservative area bound.
- **A+B:** the GEOS union is the geometric basis and the boundary quadtree approximates its area.
- **Genz–Malik:** SciPy cubature integrates the binary union indicator over the same receiver domain.
- **Stage 02 Uniform:** numerical reference from the same DSM-derived geometry, not independent physical truth.

## Main numerical results

- GEOS vs Stage 02 reference, six cases: MAE 0.0000468623; RMSE 0.0000585166; maximum absolute difference 0.0000928326.
- A+B vs GEOS, six cases: MAE 0.0000007609; RMSE 0.0000010817; maximum absolute difference 0.0000020031.
- Genz–Malik vs GEOS, five non-empty cases: MAE 0.0002799765; RMSE 0.0003360428; maximum absolute difference 0.0005018992.
- Boundary offset diagnostic: 129 samples, 129 state transitions, zero union-vs-individual-polygon membership mismatches.
- Raw Stage 04 CSV: 67 measured records.

## Timing limitations

Stage 04 repetition counts vary by case and method. GEOS timing includes projection, clipping and union, while B and Genz–Malik timings use prepared geometry and therefore do not include the same setup boundary. These timings are descriptive only and must not be used for a speed ranking or speedup claim. Stage 02 remains the controlled runtime comparison for TASER vs Uniform: 30 paired measured repetitions per case.

## Data redistribution

The public branch contains derived outputs, scripts, checksums and case summaries. The processed DSM/NPZ arrays are intentionally not committed because redistribution terms for all underlying source tiles have not been independently cleared. The input manifest preserves hashes and byte sizes so an authorized local copy can be checked. Original LAZ data are not included.

## Reproduction

The scripts expect the six case JSON/NPZ inputs and Stage 02 accuracy CSV in the input layout recorded by the manifest. Install the pinned requirements, run the six case commands in `run_stage04_reproduction.sh`, then run `aggregate_stage04_results.py`. The current public branch does not contain the NPZ arrays, so the complete end-to-end rerun requires an authorized local input copy.

Run the unit tests from this directory:

```bash
python -m unittest -v test_stage04_geometry_corrections.py
```

The six tests passed in the delivered local bundle under Python 3.13.5. This verifies the listed geometric behaviors, not physical field accuracy.
