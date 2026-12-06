from __future__ import annotations

import unittest
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd

from validations.solar_shadow_fhc.run_validation import (
    aggregate_timestamp_scores, build_long_features, calculate_binary_metrics,
    calculate_threshold_sensitivity, _make_plots,
)


class FHCSolarValidationTests(unittest.TestCase):
    def _frame(self):
        return pd.DataFrame({
            "timestamp": pd.to_datetime(["2025-06-17 10:00:00", "2025-06-17 10:00:30"]),
            "SolRad": [800.0, 900.0], "T_o": [25.0, 26.0],
            "S1_A": [8.0, 9.0], "S1_V": [40.0, 40.0],
            "S2_A": [8.1, 9.1], "S2_V": [40.0, 40.0],
            "S3_A": [8.2, 9.2], "S3_V": [40.0, 40.0],
            "S4_A": [8.3, 9.3], "S4_V": [40.0, 40.0],
            "anomaly_class": [0, 1],
        })

    def test_four_strings_remain_independent_and_power_is_v_times_i(self):
        long = build_long_features(self._frame(), include_labels=True)
        self.assertEqual(len(long), 8)
        self.assertEqual(set(long["string_id"]), {"S1", "S2", "S3", "S4"})
        self.assertTrue(np.allclose(long["power_w"], long["current_a"] * long["voltage_v"]))

    def test_low_irradiance_rows_are_excluded_only_from_analysis(self):
        frame = self._frame()
        frame.loc[0, "SolRad"] = 10.0
        long = build_long_features(frame, include_labels=True)
        self.assertEqual(long["timestamp"].nunique(), 1)
        self.assertTrue((long["SolRad"] >= 50.0).all())

    def test_timestamp_score_is_maximum_across_strings(self):
        long = build_long_features(self._frame(), include_labels=True)
        aggregate = aggregate_timestamp_scores(long, np.arange(len(long), dtype=float))
        self.assertEqual(len(aggregate), 2)
        self.assertEqual(aggregate.loc[0, "anomaly_score"], 6.0)
        self.assertEqual(aggregate.loc[1, "anomaly_score"], 7.0)

    def test_binary_metrics_return_confusion_counts(self):
        result = calculate_binary_metrics(np.asarray([0, 0, 1, 1]),
                                          np.asarray([0.1, 0.2, 0.8, 0.9]),
                                          np.asarray([0, 0, 1, 1]))
        self.assertEqual(result["confusion_matrix"], {"tn": 2, "fp": 0, "fn": 0, "tp": 2})
        self.assertAlmostEqual(result["f1"], 1.0)
        self.assertAlmostEqual(result["roc_auc"], 1.0)

    def test_threshold_sensitivity_uses_only_train_score_quantiles(self):
        evaluation = pd.DataFrame({
            "anomaly_class": [0, 0, 1, 2, 3],
            "anomaly_score": [0.1, 0.2, 0.3, 0.4, 0.5],
        })
        train_scores = np.asarray([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
        result = calculate_threshold_sensitivity(evaluation, train_scores,
                                                 quantiles=(0.5, 0.9))
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result.iloc[0]["threshold"], np.quantile(train_scores, 0.5))
        self.assertAlmostEqual(result.iloc[1]["threshold"], np.quantile(train_scores, 0.9))
        self.assertIn("shading_recall", result.columns)
        self.assertIn("mismatch_recall", result.columns)

    def test_plot_generation_keeps_timestamp_labels_without_duplicate_join(self):
        timestamps = pd.date_range("2025-06-17 10:00:00", periods=4, freq="30s")
        scored = pd.DataFrame({
            "timestamp": timestamps,
            "anomaly_score": [0.1, 0.4, 0.5, 0.7],
            "median_string_score": [0.08, 0.3, 0.4, 0.6],
            "strings_observed": [4, 4, 4, 4],
            "is_anomaly_at_threshold": [False, True, True, True],
            "anomaly_class": [0, 1, 2, 3],
        })
        test = pd.DataFrame({
            "timestamp": timestamps,
            "anomaly_class": [0, 1, 2, 3],
            "SolRad": [700.0, 750.0, 800.0, 850.0],
        })
        class_metrics = pd.DataFrame({
            "class_name": ["Normal", "Partial shading A4", "Partial shading A5", "Induced mismatch"],
            "recall": [0.0, 1.0, 1.0, 1.0],
        })
        metrics = {
            "physical_faults_1_3": {
                "confusion_matrix": {"tn": 1, "fp": 0, "fn": 0, "tp": 3}
            }
        }
        with tempfile.TemporaryDirectory() as temporary:
            figures = _make_plots(
                Path(temporary), scored, test, class_metrics, metrics,
                threshold=0.2, train_scores=np.asarray([0.05, 0.1, 0.15]),
                sensitivity=pd.DataFrame({
                    "train_quantile": [0.95, 0.99],
                    "shading_recall": [0.8, 0.2],
                    "shading_precision": [0.2, 0.8],
                    "shading_f1": [0.32, 0.32],
                }),
            )
            self.assertEqual(len(figures), 7)
            self.assertTrue(all((Path(temporary) / figure).is_file() for figure in figures))



if __name__ == "__main__":
    unittest.main()
