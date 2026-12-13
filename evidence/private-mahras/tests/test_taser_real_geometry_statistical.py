from __future__ import annotations

import unittest
import numpy as np

from validation.taser.benchmark_real_geometry_statistical import (
    bootstrap_ci, describe, sign_test_pvalue,
)


class StatisticalBenchmarkTests(unittest.TestCase):
    def test_describe_returns_expected_location_and_spread(self):
        result = describe([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertEqual(result["n"], 5)
        self.assertEqual(result["median"], 3.0)
        self.assertEqual(result["minimum"], 1.0)
        self.assertEqual(result["maximum"], 5.0)

    def test_bootstrap_ci_is_reproducible_and_ordered(self):
        values = [1.0, 2.0, 2.0, 3.0, 4.0]
        first = bootstrap_ci(values, "median", iterations=1000, seed=7)
        second = bootstrap_ci(values, "median", iterations=1000, seed=7)
        self.assertEqual(first, second)
        self.assertLessEqual(first[0], first[1])

    def test_bootstrap_rejects_insufficient_sample(self):
        with self.assertRaises(ValueError):
            bootstrap_ci([1.0], "mean")

    def test_sign_test_is_symmetric(self):
        positive = sign_test_pvalue([1, 2, 3, 4, -1])
        negative = sign_test_pvalue([-1, -2, -3, -4, 1])
        self.assertAlmostEqual(positive, negative, places=14)

    def test_sign_test_ignores_ties(self):
        self.assertEqual(sign_test_pvalue([0, 0, 0]), 1.0)
        self.assertEqual(sign_test_pvalue([1, -1, 0]), 1.0)


if __name__ == "__main__":
    unittest.main()
