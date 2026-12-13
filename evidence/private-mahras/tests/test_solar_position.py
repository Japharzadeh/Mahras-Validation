import unittest
from datetime import datetime

import numpy as np

from solar.radiation_calculate import SolarTopographyAnalyzer
from solar.solar_position import calculate_solar_position


class SolarPositionTests(unittest.TestCase):
    def test_equinox_noon_places_sun_near_zenith_at_equator(self):
        result = calculate_solar_position(
            datetime(2024, 3, 20, 12, 0, 0), 0.0, 0.0, "UTC"
        )
        self.assertTrue(result.daylight)
        self.assertGreater(result.elevation_deg, 87.0)
        self.assertLess(result.elevation_deg, 90.0)
        self.assertGreater(result.azimuth_deg, 70.0)
        self.assertLess(result.azimuth_deg, 110.0)

    def test_midnight_sun_is_below_horizon_at_mid_latitude(self):
        result = calculate_solar_position(
            datetime(2024, 6, 21, 0, 0, 0), 40.0, 0.0, "UTC"
        )
        self.assertFalse(result.daylight)
        self.assertLess(result.elevation_deg, 0.0)

    def test_timezone_conversion_preserves_the_solar_position(self):
        tehran = calculate_solar_position(
            datetime(2024, 6, 21, 14, 0, 0), 35.7, 51.4, "Asia/Tehran"
        )
        utc = calculate_solar_position(
            datetime(2024, 6, 21, 10, 30, 0), 35.7, 51.4, "UTC"
        )
        self.assertAlmostEqual(tehran.elevation_deg, utc.elevation_deg, places=8)
        self.assertAlmostEqual(tehran.azimuth_deg, utc.azimuth_deg, places=8)

    def test_shadow_calculation_handles_nan_dem_elevation(self):
        analyzer = SolarTopographyAnalyzer()
        analyzer.set_dem_data(np.zeros((3, 3)), cell_size=100.0)
        factor = analyzer.calculate_shadow_factor(
            altitude_deg=30.0,
            azimuth_deg=180.0,
            current_elev=float("nan"),
            current_x=1,
            current_y=1,
        )
        self.assertEqual(factor, 1.0)

    def test_invalid_coordinates_are_rejected(self):
        with self.assertRaises(ValueError):
            calculate_solar_position(
                datetime(2024, 6, 21, 12, 0, 0), 91.0, 0.0, "UTC"
            )


if __name__ == "__main__":
    unittest.main()
