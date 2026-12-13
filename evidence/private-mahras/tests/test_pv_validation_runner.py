import unittest

from validations.run_validation import azimuth_from_north_to_api_aspect


class PVValidationRunnerTests(unittest.TestCase):
    def test_south_north_east_west_conversion(self):
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(180), 0)
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(0), -180)
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(90), -90)
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(270), 90)

    def test_site_orientation_conversion(self):
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(190), 10)
        self.assertAlmostEqual(azimuth_from_north_to_api_aspect(175), -5)


if __name__ == "__main__":
    unittest.main()
