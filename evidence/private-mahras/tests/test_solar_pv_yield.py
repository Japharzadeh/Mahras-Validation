import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

from solar.pv_yield import calculate_fixed_tilt_yield, validate_hourly_inputs


class PVYieldValidationTests(unittest.TestCase):
    def setUp(self):
        self.times = [
            (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=i)).isoformat()
            for i in range(24)
        ]
        self.ghi = [0.0] * 24
        self.dni = [0.0] * 24
        self.dhi = [0.0] * 24
        self.temp = [20.0] * 24

    def test_valid_hourly_series_is_accepted(self):
        report = validate_hourly_inputs(
            self.times, self.ghi, self.dni, self.dhi, self.temp,
        )
        self.assertEqual(report["record_count"], 24)
        self.assertEqual(report["gap_hours"], 0)
        self.assertEqual(report["duplicate_timestamps"], 0)

    def test_missing_irradiance_is_not_silently_treated_as_zero(self):
        ghi = list(self.ghi)
        ghi[12] = None
        with self.assertRaisesRegex(ValueError, "گمشده"):
            validate_hourly_inputs(self.times, ghi, self.dni, self.dhi, self.temp)

    def test_hourly_gap_is_rejected(self):
        times = list(self.times)
        for index in range(12, len(times)):
            times[index] = (
                datetime.fromisoformat(times[index]) + timedelta(hours=1)
            ).isoformat()
        with self.assertRaisesRegex(ValueError, "شکاف"):
            validate_hourly_inputs(times, self.ghi, self.dni, self.dhi, self.temp)

    def test_duplicate_timestamp_is_rejected(self):
        times = list(self.times)
        times[12] = times[11]
        with self.assertRaisesRegex(ValueError, "تکراری"):
            validate_hourly_inputs(times, self.ghi, self.dni, self.dhi, self.temp)

    def test_invalid_irradiance_range_is_rejected(self):
        dni = list(self.dni)
        dni[10] = -1.0
        with self.assertRaisesRegex(ValueError, "محدودهٔ فیزیکی"):
            validate_hourly_inputs(self.times, self.ghi, dni, self.dhi, self.temp)

    def test_temperature_correction_and_losses_are_applied_once(self):
        n = 24
        ghi = np.full(n, 500.0)
        dni = np.full(n, 500.0)
        dhi = np.full(n, 250.0)
        elevation = np.full(n, np.radians(30.0))
        azimuth = np.full(n, np.radians(180.0))
        ambient = np.full(n, 20.0)
        result = calculate_fixed_tilt_yield(
            ghi, dni, dhi, elevation, azimuth, 0.0, 180.0, ambient,
            system_loss_fraction=0.20,
        )
        self.assertAlmostEqual(result["raw_poa_kwh_m2"], 12.0, places=6)
        self.assertLess(
            result["temperature_corrected_kwh_kwp_before_losses"],
            result["raw_poa_kwh_m2"],
        )
        self.assertAlmostEqual(
            result["yield_kwh_kwp"],
            result["temperature_corrected_kwh_kwp_before_losses"] * 0.8,
            places=8,
        )

    def test_nighttime_direct_beam_is_not_counted(self):
        result = calculate_fixed_tilt_yield(
            [0.0], [900.0], [0.0], [np.radians(-5.0)], [0.0],
            30.0, 180.0, [15.0], system_loss_fraction=0.0,
        )
        self.assertEqual(result["yield_kwh_kwp"], 0.0)
        self.assertEqual(result["raw_poa_kwh_m2"], 0.0)


if __name__ == "__main__":
    unittest.main()
