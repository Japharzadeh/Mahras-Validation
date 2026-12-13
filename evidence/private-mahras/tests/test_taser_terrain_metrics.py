from __future__ import annotations

import math
import unittest

import numpy as np

from validation.taser.real_geometry.pipeline import terrain_quality_metrics


class TerrainQualityMetricTests(unittest.TestCase):
    def test_flat_surface_has_zero_slope_and_zero_relief(self):
        ground = np.full((40, 40), 2500.0, dtype=np.float64)
        metrics = terrain_quality_metrics(ground, 1.0)
        self.assertAlmostEqual(metrics["slope_p95_deg"], 0.0, places=10)
        self.assertAlmostEqual(metrics["ground_relief_p95_p05_m"], 0.0, places=10)

    def test_planar_ramp_recovers_analytic_slope(self):
        yy, xx = np.mgrid[0:40, 0:40]
        ground = 1000.0 + 0.2 * xx + 0.1 * yy
        expected = math.degrees(math.atan(math.hypot(0.2, 0.1)))
        metrics = terrain_quality_metrics(ground, 1.0)
        self.assertAlmostEqual(metrics["slope_p95_deg"], expected, places=8)

    def test_nodata_is_not_bridged_into_slope_estimate(self):
        yy, xx = np.mgrid[0:40, 0:40]
        ground = 100.0 + 0.3 * xx
        ground[12:20, 12:20] = np.nan
        metrics = terrain_quality_metrics(ground, 1.0)
        self.assertGreater(metrics["slope_valid_cells"], 0)
        self.assertLess(metrics["slope_valid_cells"], (40 - 2) * (40 - 2))


if __name__ == "__main__":
    unittest.main()
