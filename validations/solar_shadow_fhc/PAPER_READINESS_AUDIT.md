# Scientific validation audit and publication-readiness dossier

**Project:** Mahras — solar obstacle-shadow geometry and electrical-response benchmark  
**Validation track:** FHC Twin-Plant photovoltaic dataset  
**Snapshot:** 2026-12-01 successful CI run #11  
**Repository branch:** `validation/fhc-twin-plant-shadow`  
**Validation commit:** `94afd48a05c035c34a8888180ed5593be34b0971`  
**Source commit tested by CI:** `7c66be6fe2dd23d333cc2558306663cd11c494bb`  
**Workflow run:** [46744968894](https://github.com/Japharzadeh/Mahras/actions/runs/46744968894)  
**Status:** CI successful; this dossier distinguishes measured evidence from limitations and unvalidated claims.

---

## 1. Executive scientific assessment

The repository contains two related but scientifically distinct validation layers:

1. **Geometric shadow engine:** computes direct-sun obstruction on PV module surfaces using sampled panel points and ray/triangle or obstacle-volume intersections.
2. **Electrical-response benchmark:** trains an unsupervised Isolation Forest on healthy FHC twin-plant data and evaluates its anomaly scores against timestamp-level physical shading and mismatch labels.

These layers must not be conflated. The FHC dataset contains electrical measurements and event labels, but no 3D module coordinates, obstacle geometry, shadow masks, or ground-truth shaded-area fractions. Therefore FHC can provide evidence about whether electrical measurements become statistically unusual during induced physical events. It cannot provide a direct error percentage for Mahras geometric `shade_fraction`, `shade_percent`, or `shaded_area_m2`.

### Main result

- Partial-shading ranking performance: ROC-AUC **0.8247**; average precision **0.1006**.
- Physical-fault ranking performance (partial shading plus induced mismatch): ROC-AUC **0.8015**; average precision **0.1282**.
- Induced-mismatch ranking performance: ROC-AUC **0.7524**; average precision **0.0373**.
- At the prespecified 99th-percentile healthy-training threshold, partial-shading recall is only **0.1436%** and precision is **0.5277%**. The corresponding miss rate is **99.8564%**.
- The 95th-percentile threshold increases partial-shading recall to **1.1486%**, but precision remains only **1.2195%**. This still misses **98.8514%** of partial-shading timestamps.

**Interpretation:** the model's score ranking contains information above chance, but the tested Isolation Forest operating points are not suitable as a reliable event detector. High accuracy is not evidence of good fault detection in this imbalanced dataset. This result should be reported transparently, not presented as a successful high-recall detector.

---

## 2. Source project and code review scope

The current development branch at the time of this audit is `feature/solar-structures`, whose observed head was:

- `3ebe958b5ac99f32a547e25a85037ed6bd4b7c12` — `ci(taser): register Windows method validation workflow` (2026-12-04).

The following relevant source files were compared between `feature/solar-structures` and `validation/fhc-twin-plant-shadow`; their contents were identical at the time of review:

- `solar/obstacle_shadow_geometry.py`
- `solar/solar_shadow_analysis.py`
- `tests/test_solar_obstacle_shadow_geometry.py`

The dedicated FHC validation scripts and their output history are maintained on `validation/fhc-twin-plant-shadow`. The CI workflow is configured to run for relevant changes on both the feature and validation branches.

### 2.1 Geometric engine reviewed

The geometric implementation includes:

- Panel surface normals and panel-plane sample coordinates, including roof-anchored modules.
- A sampling grid selected from panel dimensions and the smallest configured obstacle feature; the implemented grid is bounded to 5–13 samples per axis.
- Two-triangle module surface meshes.
- Oriented obstacle prisms and exact OBJ triangle meshes.
- OBJ parsing, dimension scaling, rotation, placement, and optional DEM draping.
- DEM triangulation into bounded tiles (default tile size: 24 cells).
- Static turbine obstacle geometry containing tower, nacelle, and three fixed blades.
- Ray/AABB broad-phase rejection and scalar/vectorized ray/triangle intersection routines.
- Batched shadow calculations for multiple modules.
- Conversion from true-north solar azimuth to UTM grid-north azimuth using local meridian convergence.
- Separate handling for roof-attached panels so their local azimuth is not corrected twice.
- Area-weighted POA irradiance normalization.

### 2.2 Annual/hourly shadow and irradiance analysis reviewed

The analysis routine:

1. Parses timestamped GHI, DNI, and DHI records.
2. Computes solar position at the timestamp plus 30 minutes, treating the weather record as an hourly interval represented by its midpoint.
3. Excludes night intervals before ray tracing.
4. Computes per-panel shadow fractions for daylight intervals.
5. Computes direct plane-of-array irradiance from DNI and angle of incidence.
6. Adds an isotropic diffuse-sky term and a ground-reflected term using a fixed albedo of 0.20.
7. Applies the geometric shadow fraction to the direct component.
8. Aggregates panel-area-weighted irradiance and energy terms into monthly and hourly summaries.
9. Records panel/time-level values including `shade_fraction`, `shade_percent`, `shaded_area_m2`, direct irradiance loss, POA terms, and estimated energy terms.

The current implementation uses CPU worker processes for the ray-tracing workload and keeps the Qt application responsive through a separate analysis thread.

### 2.3 Important physical and numerical assumptions

These assumptions must be disclosed in a paper and should be tested in dedicated follow-up experiments:

- **Finite panel sampling:** shaded area is approximated from a finite grid of sample points. The adaptive 5–13 grid is a practical resolution policy, not proof of convergence or exact polygon clipping.
- **Diffuse shading:** the current effective-irradiance expression attenuates the direct component by the shadow fraction while leaving diffuse-sky and ground-reflected components unattenuated. It does not model obstacle sky-view factors or obstruction of ground-reflected irradiance.
- **Ground albedo:** the ground-reflection term uses a fixed value of 0.20 rather than measured, spatially varying albedo.
- **Turbine motion:** the turbine obstacle is a static geometry at a fixed yaw; blade rotation and time-varying rotor azimuth are not simulated.
- **Hourly representation:** solar position is evaluated at the timestamp plus 30 minutes. Sub-hourly shadow transients are not resolved by hourly weather input.
- **DEM and mesh fidelity:** geometric output depends on DEM resolution, mesh quality, obstacle dimensions, and the correctness of coordinate transformations.
- **Azimuth convention:** true-north and UTM grid-north conventions must be consistent across panel, obstacle, DEM, and solar-position inputs.
- **Electrical conversion:** POA irradiance and geometric shading are not themselves a validated DC/AC power-yield model. Module temperature, electrical mismatch, bypass-diode behavior, string topology, inverter behavior, and losses require separate models and validation.

---

## 3. FHC dataset provenance and raw-data accounting

| Field | Recorded value |
|---|---|
| Dataset | FHC Twin-Plant Photovoltaic Anomaly Detection Dataset |
| Zenodo record | 18979877 |
| Record DOI | 10.5281/zenodo.18979877 |
| License | CC BY 4.0 |
| Raw training rows | 72,000 |
| Raw test rows | 72,000 |
| Sampling interval | 30 seconds |
| Strings | S1, S2, S3, S4 |
| Raw test timestamps | 72,000 |
| Valid daylight string observations, train | 142,320 |
| Valid daylight string observations, test | 142,320 |

The downloader preserves the original `train.csv` and `test.csv` files byte-for-byte in the CI workspace. Raw data is not committed to Git history. It is included in the complete GitHub Actions artifact for run #11, which was recorded as **2,440,709 bytes**, unexpired at the time of audit, with an expiry date of **2027-03-01 21:05:26 UTC**.

- Artifact: `mahras-fhc-solar-shadow-validation-11`
- Artifact ID: `15538709324`
- [CI run and artifact metadata](https://github.com/Japharzadeh/Mahras/actions/runs/46744968894)

The raw test label counts are:

| Label | Meaning | Raw test rows |
|---:|---|---:|
| 0 | Normal | 68,159 |
| 1 | Partial shading with DIN A4 sheet | 565 |
| 2 | Partial shading with DIN A5 sheet | 1,033 |
| 3 | Induced mismatch from module-tilt change | 659 |
| 4–9 | Synthetic sensor/data-quality anomalies | 1,584 combined |

Synthetic classes 4–9 are preserved in raw data and the label inventory, but excluded from physical-fault scoring. Class 3 is mismatch, not partial shading.

### 3.1 Filtering and sample accounting

The analysis excludes observations with invalid timestamps/features, irradiance below 50 W/m², negative current, negative voltage, or invalid derived values. Raw source files are not modified.

- The maximum possible string-observation count per split is 72,000 × 4 = 288,000.
- The retained count is 142,320 per split, or **49.4167%** of that maximum.
- The timestamp-level physical evaluation contains 34,532 timestamps: 32,480 normal and 2,052 physical-fault timestamps.
- The partial-shading subset contains 33,873 timestamps: 32,480 normal and 1,393 shading timestamps.
- The mismatch subset contains 33,139 timestamps: 32,480 normal and 659 mismatch timestamps.

The difference between raw row counts and evaluated timestamps is material. Results apply to the filtered daylight/quality-controlled subset, not to all 72,000 timestamps. The raw counts and evaluated counts must never be reported interchangeably.

---

## 4. Reproducible electrical-response methodology

### 4.1 Feature construction

Each source timestamp is expanded to one observation per string. For each string:

[
P_{DC}=V I
]

[
I_{norm}=rac{I}{G}, qquad
P_{norm}=rac{P_{DC}}{G}
]

where (G) is the recorded solar irradiance (SolRad), and the ratio features are calculated only after the irradiance filter (G ge 50;W/m^2).

The five model features are:

1. Current per irradiance.
2. Power per irradiance.
3. String voltage.
4. Irradiance.
5. Ambient temperature.

### 4.2 Training and scoring

- Scaler: RobustScaler with quantile range (10, 90).
- Model: Isolation Forest.
- Number of estimators: 400.
- Maximum samples: scikit-learn `auto`.
- Contamination: `auto`.
- Random seed: 20261201.
- Parallel jobs: -1.
- Training source: healthy training twin plant only.
- Test source: held-out twin-plant data.
- Per-string anomaly score: negative Isolation Forest `score_samples`; larger values indicate more unusual observations.
- Timestamp score: maximum of the four string-level scores at that timestamp.
- Primary threshold: 99th percentile of healthy training timestamp-level maximum scores.
- Test labels are used for evaluation, not for fitting the scaler/model or selecting the primary threshold.

The five threshold-sensitivity points are calibrated from healthy training timestamp scores at the 95th, 97.5th, 99th, 99.5th, and 99.9th percentiles.

### 4.3 Evaluation definitions

For binary event scoring:

- Precision = TP / (TP + FP)
- Recall/sensitivity = TP / (TP + FN)
- Specificity = TN / (TN + FP)
- F1 = harmonic mean of precision and recall
- ROC-AUC = ranking discrimination over all possible thresholds
- Average precision = threshold-integrated precision-recall summary as implemented by scikit-learn

Three distinct evaluation targets are retained:

- Physical faults: labels 1, 2, and 3 versus label 0.
- Partial shading: labels 1 and 2 versus label 0.
- Induced mismatch: label 3 versus label 0.

---

## 5. Main benchmark results

### 5.1 Fixed primary threshold: 99th percentile

Threshold = **0.6540273089367327**.

| Metric | Physical faults 1–3 | Partial shading 1–2 | Mismatch 3 |
|---|---:|---:|---:|
| Evaluated timestamps | 34,532 | 33,873 | 33,139 |
| Normal timestamps | 32,480 | 32,480 | 32,480 |
| Event timestamps | 2,052 | 1,393 | 659 |
| Accuracy | 0.9297 | 0.9478 | 0.9687 |
| Balanced accuracy | 0.4947 | 0.4949 | 0.4942 |
| Precision | 0.005277 | 0.005277 | 0.000000 |
| Recall | 0.000975 | 0.001436 | 0.000000 |
| Specificity | 0.988393 | 0.988393 | 0.988393 |
| F1 | 0.001645 | 0.002257 | 0.000000 |
| ROC-AUC | 0.801470 | 0.824668 | 0.752435 |
| Average precision | 0.128167 | 0.100636 | 0.037258 |

Physical-fault confusion matrix at the primary threshold:

| | Predicted normal | Predicted fault |
|---|---:|---:|
| Actual normal | TN = 32,103 | FP = 377 |
| Actual physical fault | FN = 2,050 | TP = 2 |

Partial-shading confusion matrix at the same threshold:

| | Predicted normal | Predicted shading |
|---|---:|---:|
| Actual normal | TN = 32,103 | FP = 377 |
| Actual partial shading | FN = 1,391 | TP = 2 |

Mismatch confusion matrix at the same threshold:

| | Predicted normal | Predicted mismatch |
|---|---:|---:|
| Actual normal | TN = 32,103 | FP = 377 |
| Actual mismatch | FN = 659 | TP = 0 |

### 5.2 Per-class detection at the primary threshold

| Class | Evaluated timestamps | Detected | Recall | Mean anomaly score | Median anomaly score |
|---|---:|---:|---:|---:|---:|
| Normal | 32,480 | 377 false positives | 0.011607 | 0.439697 | 0.420064 |
| A4 partial shading | 565 | 0 | 0.000000 | 0.492557 | 0.493738 |
| A5 partial shading | 828 | 2 | 0.002415 | 0.471478 | 0.470368 |
| Induced mismatch | 659 | 0 | 0.000000 | 0.463608 | 0.463174 |

The A5 evaluated count is 828, while the raw test label inventory contains 1,033 A5 rows. The difference is caused by analysis filtering and must be retained in any paper table.

### 5.3 Threshold sensitivity

All thresholds below are calibrated from healthy training scores and evaluated against the same fixed test subset.

| Healthy-train quantile | Threshold | Shading precision | Shading recall | Shading F1 | Shading specificity |
|---:|---:|---:|---:|---:|---:|
| 95.0% | 0.589879 | 0.012195 | 0.011486 | 0.011830 | 0.960099 |
| 97.5% | 0.624033 | 0.009943 | 0.005025 | 0.006676 | 0.978541 |
| 99.0% | 0.654027 | 0.005277 | 0.001436 | 0.002257 | 0.988393 |
| 99.5% | 0.682548 | 0.005263 | 0.000718 | 0.001263 | 0.994181 |
| 99.9% | 0.732191 | 0.000000 | 0.000000 | 0.000000 | 0.999292 |

A lower threshold increases sensitivity modestly but also increases false positives. Even the 95th-percentile operating point detects only about 1.15% of partial-shading timestamps. It is therefore not defensible to describe this detector as operationally effective on the current benchmark.

### 5.4 Class imbalance and interpretation

Within the partial-shading evaluation subset, event prevalence is 4.1124%. The observed average precision of 0.1006 is approximately 2.45 times this prevalence baseline. This suggests non-random ranking information, but does not imply useful event detection at the selected threshold.

Within the physical-fault subset, event prevalence is 5.9423%; physical-fault average precision is about 2.16 times prevalence. For mismatch, event prevalence is 1.9886%; average precision is about 1.87 times prevalence.

The high raw accuracy values mainly reflect the predominance of normal timestamps. Balanced accuracy near 0.5, extremely low recall, and extremely low precision show that the fixed-threshold classifier is close to an uninformative operating point. The paper should emphasize ROC-AUC and average precision alongside confusion matrices and class prevalence; accuracy must not be used alone.

---

## 6. Geometric regression validation evidence

The successful CI run executed:

- 6 FHC feature/metric/plot unit tests.
- 27 Mahras geometric ray-tracing regression tests.
- Python compilation checks for the FHC downloader and validation runner.
- Full dataset download, full benchmark generation, artifact upload, and report persistence.

All steps completed successfully in workflow run #46744968894.

The 27 geometric tests cover the following scenario families:

1. Partial shading from a rooftop chimney.
2. No shadow from an obstacle behind the receiving panel relative to the sun.
3. Host-building self-shadow exclusion and independent rooftop obstacle inclusion.
4. Rotated obstacle footprint.
5. Tilted panel sample geometry.
6. Roof-anchor translation along the roof normal.
7. Rooftop panel surface normal.
8. Roof normal in a rotated building-local frame.
9. Rooftop panel basis rotation with its parent building.
10. True-north to UTM grid-north azimuth correction.
11. OBJ triangle-mesh partial shading.
12. Host-building roof surface not self-shadowing the module.
13. Integrated rooftop chimney mesh casting a shadow on its host building's panels.
14. OBJ parsing, scaling, rotation, and DEM draping.
15. Invalid OBJ fallback behavior.
16. POA normalization independent of module count.
17. Physical module-area-weighted POA normalization.
18. Batched OBJ ray tracing matching individual ray results.
19. Batched 100-panel shadow fractions matching individual calculations.
20. DEM mesh behavior with missing elevations.
21. DEM tile preservation of a rising terrain surface.
22. DEM terrain blocking direct sunlight.
23. Fixed turbine mesh casting a shadow without rotational input.
24. Static turbine geometry containing tower and rotor blades.
25. Nighttime direct-shadow fraction behavior.
26. Panel surface mesh matching panel corners and two-triangle topology.
27. Panel-to-panel shading between distinct modules.

**What the test pass establishes:** the tested functions satisfy these deterministic regression expectations on the CI runner.

**What it does not establish:** an absolute percentage error for shaded area, accuracy against a surveyed real site, convergence of the sample grid, or superiority over an independent reference ray tracer. The current regression suite is not a substitute for an external ground-truth validation campaign.

---

## 7. Existing machine-readable outputs

The canonical run outputs are under `results/latest/`:

| File | Contents | Intended use |
|---|---|---|
| `metrics.json` | Dataset metadata, model configuration, primary metrics, confusion counts, limitations, threshold sensitivity | Source of truth for reported numerical results |
| `dataset_manifest_snapshot.json` | Dataset source/provenance, file hashes and download metadata | Reproducibility and provenance |
| `timestamp_scores_30s.csv` | Timestamp-level score, string coverage, event label and threshold decision | Main row-level benchmark data |
| `hourly_summary.csv` | Hourly mean/max anomaly score, timestamp count, mean irradiance | Secondary temporal summary |
| `class_metrics.csv` | Per-class counts, detections, recall and score distribution | Class-level results |
| `string_summary.csv` | Per-string current, voltage, power and irradiance-normalized means | Descriptive electrical statistics |
| `threshold_sensitivity.csv` | Operating-point metrics for five train-calibrated thresholds | Threshold robustness analysis |
| `figures/01_anomaly_timeline.png` | Timestamp-level score timeline and event classes | Temporal result figure |
| `figures/02_confusion_matrix.png` | Physical-fault confusion matrix | Detection error figure |
| `figures/03_class_distribution.png` | Raw test label distribution | Dataset balance figure |
| `figures/04_train_score_distribution.png` | Healthy training score distribution and threshold | Threshold calibration figure |
| `figures/05_score_by_physical_class.png` | Score distributions by physical class | Separation analysis |
| `figures/06_class_recall.png` | Recall by physical class | Class-wise detection |
| `figures/07_threshold_sensitivity.png` | Shading precision, recall and F1 across thresholds | Operating-point trade-off |

The 30-second timestamp file is the primary temporal evidence. Hourly aggregation is secondary and must not replace the original temporal resolution in analysis or publication.

---

## 8. Publication-readiness gaps and required next experiments

The current evidence is suitable for a transparent preliminary benchmark report, but it is not sufficient to claim validated geometric accuracy or production-grade fault detection.

### Priority A — required for geometric accuracy claims

1. Build an analytical synthetic benchmark with known panel/obstacle geometry and closed-form shadow intersections.
2. Compare sampled-grid `shade_fraction` against exact polygon clipping or a high-resolution reference.
3. Run a grid-convergence experiment at multiple resolutions (for example 5, 7, 9, 11, 13, 17, 21, and 31 samples per axis), reporting absolute error, relative error, and runtime.
4. Validate ray/triangle outputs against an independent implementation or analytically generated reference meshes.
5. Include edge cases: grazing sun angles, very small obstacles, coplanar/near-coplanar rays, overlapping obstacles, sloped terrain, mesh holes, and coordinate offsets.
6. Compare simulated shadow masks with time-matched field photographs or surveyed shadow polygons at a real PV site.
7. Report MAE, RMSE, bias, maximum absolute error, and confidence intervals for shaded-area fraction. Do not report such values until reference data exist.

### Priority B — required for electrical detector claims

1. Add baselines: simple irradiance-normalized residual thresholds, Isolation Forest variants, robust statistical detectors, and supervised models only where labels and split design justify them.
2. Report full precision-recall curves and ROC curves, not only scalar AUC/AP values.
3. Use day- or event-blocked uncertainty estimation rather than IID row bootstrap because 30-second observations are temporally dependent.
4. Evaluate repeated seeds and sensitivity to feature sets, scaler choice, score aggregation (max/mean/upper quantile), and training period.
5. Report performance by event type and event duration where the source labels permit it.
6. Test calibration and false-alarm rates per operating hour/day, not only per timestamp.
7. Keep the held-out twin-plant test untouched during model selection. Use a separate validation split or nested design for threshold/model selection.
8. Compare results with the benchmark paper's documented baselines and reproduce their split and metrics before making comparative claims.

### Priority C — required for energy-yield claims

1. Validate POA irradiance against a reference transposition implementation and measured pyranometer data.
2. Validate DC power against module/string measurements while accounting for temperature, bypass diodes, mismatch, and electrical topology.
3. Validate AC yield against inverter or meter data with explicit inverter efficiency and system losses.
4. Test diffuse obstruction and spatial/seasonal albedo assumptions.
5. Quantify hourly midpoint approximation error against sub-hourly calculations.

---

## 9. Recommended language for a research paper

**Defensible statement:**

"An unsupervised Isolation Forest trained on healthy FHC twin-plant string measurements showed ranking discrimination for partial-shading events (ROC-AUC 0.8247; average precision 0.1006). However, at a threshold calibrated to the 99th percentile of healthy training timestamp scores, event recall was 0.1436%, demonstrating that the tested operating point was not suitable for reliable event detection. The FHC dataset provides electrical event labels but no geometric shadow ground truth; consequently, it was used to assess electrical anomaly response rather than geometric shaded-area accuracy."

**Defensible statement about software tests:**

"The geometric shadow engine passed 27 deterministic regression tests covering panel orientation, rooftop obstacles, OBJ meshes, DEM terrain, turbine obstacles, azimuth conversion, and batched ray-tracing consistency. These tests establish regression consistency for the covered cases but do not quantify field accuracy or absolute shaded-area error."

**Claims that are not supported by this evidence:**

- "Mahras calculates shaded area with X% error."
- "The FHC benchmark proves the geometric ray-tracing accuracy."
- "The detector identifies nearly all shading events."
- "The model has 93–97% fault-detection accuracy" based on raw accuracy.
- "The geometric model predicts validated annual energy yield" without electrical/field validation.

---

## 10. References and provenance

1. Bradl, H., Hofer-Schmitz, K., Grippa, P., & Hofer, G. (2026). *Benchmarking Time-Series Anomaly Detection Algorithms for Photovoltaic Plants*. Proceedings of the European Conference of the Prognostics and Health Management Society 2026. https://doi.org/10.36001/phme.2026.v9i1.4977
2. FHC Twin-Plant Photovoltaic Anomaly Detection Dataset. Zenodo record 18979877. https://doi.org/10.5281/zenodo.18979877
3. Mahras geometric implementation: `solar/obstacle_shadow_geometry.py`.
4. Mahras irradiance/shadow analysis: `solar/solar_shadow_analysis.py`.
5. Regression tests: `tests/test_solar_obstacle_shadow_geometry.py`.
6. Reproducible FHC benchmark: `validations/solar_shadow_fhc/run_validation.py`.

---

## 11. Reproducibility commands

From the repository root:

```bash
python -m pip install -r validations/solar_shadow_fhc/requirements.txt
python -m validations.solar_shadow_fhc.download_dataset
python -m validations.solar_shadow_fhc.run_validation
python -m unittest validations.solar_shadow_fhc.tests.test_fhc_validation -v
python -m unittest discover -s tests -p "test_solar_obstacle_shadow_geometry.py" -v
```

The CI workflow performs these steps, uploads the raw-data-plus-results bundle as an artifact, and commits generated report/metrics/figures under `results/latest/` after a successful non-PR run.
