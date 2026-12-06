# Data dictionary — FHC electrical-response validation

This document defines the meaning, unit, source, and interpretation of the fields used by the FHC benchmark. The raw dataset is retained unchanged; all filtering applies only to analytical copies.

## 1. Raw dataset fields

| Field | Type | Unit / encoding | Meaning | Analytical treatment |
|---|---|---|---|---|
| timestamp | datetime | Source timestamp; 30 s cadence | Measurement time | Parsed to datetime; invalid timestamps excluded from analysis |
| SolRad | numeric | W/m² | Solar irradiance recorded by the dataset | Used as irradiance denominator and daylight filter; require >= 50 W/m² |
| T_o | numeric | °C | Ambient temperature | Model feature |
| W_Speed | numeric, when present | m/s | Wind speed | Preserved as contextual field; not used in current five-feature model |
| S1_A ... S4_A | numeric | A | DC current of strings 1–4 | Require non-negative; used for power and normalized current |
| S1_V ... S4_V | numeric | V | DC voltage of strings 1–4 | Require non-negative; used for power and model feature |
| anomaly_class | integer | Class ID | Timestamp-level event label; available on test set | Used only for evaluation; not used for model fitting or threshold selection |

## 2. Label inventory

| Class | Meaning | Physical? | Included in physical metrics? |
|---:|---|---|---|
| 0 | Normal operation | Yes, reference class | Yes |
| 1 | Partial shading induced with DIN A4 sheet | Yes | Yes, partial-shading and physical-fault metrics |
| 2 | Partial shading induced with DIN A5 sheet | Yes | Yes, partial-shading and physical-fault metrics |
| 3 | Induced mismatch from changing module tilt | Yes | Yes, mismatch and broad physical-fault metrics; never call this partial shading |
| 4–9 | Synthetic sensor/data-quality anomalies | No, synthetic data-quality classes | No |

The event label is timestamp-level and does not identify which of the four strings was physically affected.

## 3. Derived per-string fields

| Field | Formula | Unit | Meaning |
|---|---|---|---|
| string_id | S1, S2, S3, S4 | categorical | Source string identity |
| current_a | S*_A | A | String DC current |
| voltage_v | S*_V | V | String DC voltage |
| power_w | current_a × voltage_v | W | Instantaneous string DC power |
| current_per_irradiance | current_a / SolRad | A·m²/W | Irradiance-normalized current |
| power_per_irradiance | power_w / SolRad | m² | Irradiance-normalized power ratio |
| irradiance_w_m2 | SolRad | W/m² | Explicitly named irradiance feature |
| ambient_temperature_c | T_o | °C | Explicitly named ambient-temperature feature |

Rows with non-finite derived values are excluded from analysis. The source CSV remains unchanged.

## 4. Timestamp-level fields

| Field | Unit / type | Definition |
|---|---|---|
| anomaly_score | dimensionless | Maximum of the four per-string anomaly scores at the timestamp |
| median_string_score | dimensionless | Median of the four per-string anomaly scores |
| strings_observed | count | Number of distinct strings represented at that timestamp |
| anomaly_class | integer | Test label joined by timestamp |
| is_anomaly_at_threshold | boolean | Whether timestamp anomaly_score exceeds the fixed training-calibrated threshold |
| hour | datetime | Timestamp floored to the hour for secondary aggregation |

Higher anomaly_score means more unusual relative to the healthy training distribution.

## 5. Model and metric fields

| Field | Definition |
|---|---|
| train_quantile | Quantile of healthy training timestamp scores used to calibrate a threshold |
| threshold | Numeric score threshold from that training quantile |
| samples | Number of evaluated timestamps in the corresponding binary subset |
| normal_samples | Number of reference-normal timestamps |
| anomaly_samples | Number of positive event timestamps |
| accuracy | (TP + TN) / all evaluated timestamps |
| balanced_accuracy | Mean of sensitivity and specificity |
| precision | TP / (TP + FP) |
| recall | TP / (TP + FN) |
| specificity | TN / (TN + FP) |
| f1 | Harmonic mean of precision and recall |
| roc_auc | Area under ROC ranking curve |
| average_precision | Average precision over score thresholds |
| tn, fp, fn, tp | Confusion-matrix counts |

All reported threshold quantiles are calibrated from healthy training scores. Test labels are never used to set these thresholds.

## 6. Unit and interpretation cautions

- `SolRad` is used as the source irradiance field. It should not be silently relabeled as GHI unless source metadata confirms that equivalence.
- `power_w` is a DC string estimate from measured current × voltage; it is not AC inverter output.
- `current_per_irradiance` and `power_per_irradiance` are ratios, not dimensionless efficiencies.
- `anomaly_score` is model-specific and dimensionless; it is not a probability.
- `shade_fraction` and `shaded_area_m2` belong to Mahras geometric simulation outputs, not to FHC labels. FHC does not provide ground-truth values for these fields.
- Hourly summaries are derived outputs and must not replace the 30-second primary dataset.

## 7. Provenance

Dataset: FHC Twin-Plant Photovoltaic Anomaly Detection Dataset, Zenodo record 18979877, DOI https://doi.org/10.5281/zenodo.18979877, CC BY 4.0. See `results/latest/dataset_manifest_snapshot.json` for the exact downloaded-file metadata and hashes.
