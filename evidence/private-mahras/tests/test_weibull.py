from __future__ import annotations

import unittest

import numpy as np

from weather.weibull import fit_weibull, weibull_pdf


class WeibullFitTests(unittest.TestCase):
    def test_mle_recovers_parameters_from_synthetic_weibull_sample(self):
        rng = np.random.default_rng(42)
        sample = 8.0 * rng.weibull(2.0, 5000)
        result = fit_weibull(sample, bootstrap_samples=99)
        self.assertAlmostEqual(result["shape"], 2.0, delta=0.12)
        self.assertAlmostEqual(result["scale"], 8.0, delta=0.15)
        self.assertEqual(result["sample_count"], 5000)
        self.assertEqual(result["method"], "maximum_likelihood")
        self.assertGreaterEqual(result["p_value"], 0.01)
        self.assertLessEqual(result["p_value"], 1.0)

    def test_calm_zero_speeds_are_reported_separately(self):
        rng = np.random.default_rng(7)
        sample = np.concatenate(([0.0] * 12, 6.0 * rng.weibull(1.8, 300)))
        result = fit_weibull(sample, bootstrap_samples=99)
        self.assertEqual(result["valid_count"], 312)
        self.assertEqual(result["sample_count"], 300)
        self.assertEqual(result["zero_count"], 12)
        self.assertAlmostEqual(result["zero_fraction"], 12 / 312)

    def test_invalid_and_negative_values_are_excluded(self):
        sample = np.array([np.nan, np.inf, -1.0, 0.0] + [float(x) for x in range(1, 15)])
        result = fit_weibull(sample, bootstrap_samples=99)
        self.assertEqual(result["valid_count"], 15)
        self.assertEqual(result["sample_count"], 14)
        self.assertEqual(result["zero_count"], 1)

    def test_insufficient_positive_samples_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "حداقل ۱۰ نمونه"):
            fit_weibull([0, 1, 2, 3, 4, 5, 6, 7, 8], bootstrap_samples=99)

    def test_weibull_pdf_is_nonnegative_and_normalized(self):
        x = np.linspace(0.0001, 60, 20000)
        density = weibull_pdf(x, 1.7, 9.0)
        self.assertTrue(np.all(density >= 0))
        self.assertAlmostEqual(float(np.trapezoid(density, x)), 1.0, delta=0.002)


if __name__ == "__main__":
    unittest.main()
