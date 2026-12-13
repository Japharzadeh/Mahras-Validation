import unittest

from solar.pv_hourly_validation import summarize_hourly_poa


class HourlyPOAComparisonTests(unittest.TestCase):
    def test_identical_hourly_series_has_zero_error(self):
        report = summarize_hourly_poa([0.0, 100.0, 500.0], [0.0, 100.0, 500.0])
        self.assertEqual(report["hours"], 3)
        self.assertAlmostEqual(report["annual_bias_percent"], 0.0)
        self.assertAlmostEqual(report["hourly_bias_w_m2"], 0.0)
        self.assertAlmostEqual(report["hourly_mae_w_m2"], 0.0)
        self.assertAlmostEqual(report["hourly_rmse_w_m2"], 0.0)
        self.assertAlmostEqual(report["hourly_correlation"], 1.0)

    def test_constant_positive_bias_is_reported(self):
        report = summarize_hourly_poa([110.0, 220.0], [100.0, 200.0])
        self.assertAlmostEqual(report["internal_poa_kwh_m2"], 0.330)
        self.assertAlmostEqual(report["pvgis_poa_kwh_m2"], 0.300)
        self.assertAlmostEqual(report["annual_bias_percent"], 10.0)
        self.assertAlmostEqual(report["hourly_bias_w_m2"], 15.0)
        self.assertAlmostEqual(report["hourly_mae_w_m2"], 15.0)
        self.assertAlmostEqual(report["hourly_rmse_w_m2"], (250.0 ** 0.5))

    def test_mismatched_or_nonfinite_series_are_rejected(self):
        with self.assertRaises(ValueError):
            summarize_hourly_poa([100.0], [100.0, 200.0])
        with self.assertRaises(ValueError):
            summarize_hourly_poa([float("nan")], [100.0])


if __name__ == "__main__":
    unittest.main()
