from __future__ import annotations

import math
import unittest

import numpy as np

from solar.radiation_calculate import SolarTopographyAnalyzer


class SolarTerrainIntegrationTests(unittest.TestCase):
    def test_flat_surface_has_zero_slope_and_no_preferred_aspect(self):
        analyzer = SolarTopographyAnalyzer()
        analyzer.set_dem_data(np.full((5, 5), 125.0), cell_size=10.0, cell_size_y=20.0)
        slope, aspect = analyzer.calculate_slope_aspect()
        self.assertTrue(np.allclose(slope, 0.0))
        self.assertTrue(np.all(aspect == -1.0))

    def test_slope_uses_actual_grid_spacing_and_downslope_orientation(self):
        analyzer = SolarTopographyAnalyzer()
        elevations = np.tile(np.arange(5, dtype=float) * 10.0, (5, 1))
        analyzer.set_dem_data(elevations, cell_size=10.0, cell_size_y=20.0)
        slope, aspect = analyzer.calculate_slope_aspect()
        self.assertAlmostEqual(float(slope[2, 2]), 45.0, places=6)
        self.assertAlmostEqual(float(aspect[2, 2]), 270.0, places=6)

    def test_radiation_uses_weather_irradiance_instead_of_clear_sky_fallback(self):
        analyzer = SolarTopographyAnalyzer()
        result = analyzer.calculate_solar_radiation(
            altitude_deg=30.0,
            azimuth_deg=180.0,
            elevation_m=100.0,
            slope_deg=0.0,
            aspect_deg=0.0,
            shadow_factor=1.0,
            ghi_w_m2=230.0,
            dni_w_m2=300.0,
            dhi_w_m2=80.0,
        )
        self.assertAlmostEqual(result["direct"], 150.0, places=6)
        self.assertAlmostEqual(result["diffuse"], 80.0, places=6)
        self.assertAlmostEqual(result["reflected"], 0.0, places=6)
        self.assertAlmostEqual(result["total"], 230.0, places=6)
        self.assertIsNone(result["air_mass"])

    def test_missing_weather_irradiance_is_not_silently_replaced_if_partially_supplied(self):
        analyzer = SolarTopographyAnalyzer()
        result = analyzer.calculate_solar_radiation(
            altitude_deg=30.0, azimuth_deg=180.0,
            elevation_m=100.0, slope_deg=0.0, aspect_deg=0.0,
            ghi_w_m2=100.0, dni_w_m2=None, dhi_w_m2=20.0,
        )
        self.assertIsNone(result["total"])

    def test_shadow_trace_uses_sunward_terrain_and_actual_cell_size(self):
        terrain = np.zeros((5, 5), dtype=float)
        terrain[3, 2] = 100.0
        analyzer = SolarTopographyAnalyzer()
        analyzer.set_dem_data(terrain, cell_size=10.0, cell_size_y=10.0)
        shadowed = analyzer.calculate_shadow_factor(
            altitude_deg=10.0, azimuth_deg=0.0,
            current_elev=0.0, current_x=2, current_y=2,
        )
        unshadowed = analyzer.calculate_shadow_factor(
            altitude_deg=10.0, azimuth_deg=180.0,
            current_elev=0.0, current_x=2, current_y=2,
        )
        self.assertEqual(shadowed, 0.0)
        self.assertEqual(unshadowed, 1.0)


if __name__ == "__main__":
    unittest.main()
