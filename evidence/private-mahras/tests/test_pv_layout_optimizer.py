import unittest

import numpy as np

from solar.pv_layout_optimizer import PVLayoutOptimizer


class PVLayoutOptimizerTests(unittest.TestCase):
    def test_rejects_invalid_polygon(self):
        with self.assertRaises(ValueError):
            PVLayoutOptimizer([], np.ones((3, 3)), (0, 0, 10, 10), [], 35, 51, 1, 1, 2)

    def test_rejects_insufficient_weather(self):
        polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        with self.assertRaises(ValueError):
            PVLayoutOptimizer(polygon, np.arange(9).reshape(3, 3), (0, 0, 100, 100), [], 35, 51, 1, 1, 2)

    def test_rejects_invalid_panel_count(self):
        polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        rows = []
        from datetime import datetime, timezone, timedelta
        for i in range(48):
            stamp = (datetime(2024, 6, 1, tzinfo=timezone.utc) + timedelta(hours=i)).isoformat()
            rows.append({"timestamp": stamp, "shortwave_radiation": 500, "direct_normal_irradiance": 500, "diffuse_radiation": 100, "temperature_2m": 20})
        with self.assertRaises(ValueError):
            PVLayoutOptimizer(polygon, np.arange(9).reshape(3, 3), (0, 0, 100, 100), rows, 35, 51, 0, 1, 2)

    def test_panel_count_has_no_arbitrary_2000_panel_ceiling(self):
        from unittest.mock import patch
        polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        with patch.object(PVLayoutOptimizer, "_prepare_weather", return_value=()):
            optimizer = PVLayoutOptimizer(
                polygon, np.ones((3, 3)), (0, 0, 100, 100),
                [], 35.0, 51.0, 2501, 1.1, 2.0,
            )
        self.assertEqual(optimizer.panel_count, 2501)

    def test_small_site_returns_feasible_layout_and_physical_energy(self):
        from datetime import datetime, timezone, timedelta
        polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        weather = []
        start = datetime(2024, 6, 1, tzinfo=timezone.utc)
        for index in range(330 * 24 + 1):
            stamp = (start + timedelta(hours=index)).isoformat()
            weather.append({
                "timestamp": stamp,
                "shortwave_radiation": 500.0,
                "direct_normal_irradiance": 600.0,
                "diffuse_radiation": 100.0,
                "temperature_2m": 22.0,
            })
        optimizer = PVLayoutOptimizer(
            polygon, np.arange(9, dtype=float).reshape(3, 3),
            (0, 0, 100, 100), weather, 35.0, 51.0, 1, 1.1, 2.0,
            module_efficiency=0.20,
        )
        result = optimizer.optimize(max_slope_deg=45, row_gap_m=2, grid_step_m=2)
        self.assertEqual(len(result["panel_positions"]), 1)
        point = result["panel_positions"][0]
        self.assertTrue(0 <= point["x"] <= 100)
        self.assertTrue(0 <= point["y"] <= 100)
        self.assertGreater(result["estimated_array_kwh_year"], 0)
        self.assertTrue(result["top_candidates"])


if __name__ == "__main__":
    unittest.main()
