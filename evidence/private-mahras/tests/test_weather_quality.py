from __future__ import annotations

import unittest

from weather.quality import inspect_hourly_records


class HourlyQualityTests(unittest.TestCase):
    def test_complete_hourly_series_has_full_coverage(self):
        records = [
            {"timestamp": "2026-01-01T00:00", "wind_speed_10m": 4.2, "temperature_2m": 10},
            {"timestamp": "2026-01-01T01:00Z", "wind_speed_10m": 5.1, "temperature_2m": 11},
            {"timestamp": "2026-01-01T02:00+00:00", "wind_speed_10m": 4.8, "temperature_2m": 10},
        ]
        report = inspect_hourly_records(records)
        self.assertTrue(report["timestamp_valid"])
        self.assertTrue(report["ordered"])
        self.assertEqual(report["gap_hours"], 0)
        self.assertEqual(report["coverage_fraction"], 1.0)
        self.assertEqual(report["warnings"], [])

    def test_missing_hour_is_reported(self):
        records = [
            {"timestamp": "2026-01-01T00:00Z"},
            {"timestamp": "2026-01-01T02:00Z"},
        ]
        report = inspect_hourly_records(records)
        self.assertEqual(report["gap_hours"], 1)
        self.assertIn("hourly_gaps", report["warnings"])
        self.assertEqual(report["coverage_fraction"], 0.666667)

    def test_duplicate_and_out_of_order_timestamps_are_reported(self):
        records = [
            {"timestamp": "2026-01-01T01:00Z"},
            {"timestamp": "2026-01-01T00:00Z"},
            {"timestamp": "2026-01-01T00:00Z"},
        ]
        report = inspect_hourly_records(records)
        self.assertFalse(report["ordered"])
        self.assertEqual(report["duplicate_timestamps"], 1)
        self.assertIn("timestamps_not_strictly_increasing", report["warnings"])

    def test_physically_implausible_value_is_reported(self):
        records = [
            {"timestamp": "2026-01-01T00:00Z", "relative_humidity_2m": 140},
        ]
        report = inspect_hourly_records(records)
        self.assertEqual(report["invalid_values"]["relative_humidity_2m"], 1)
        self.assertIn("values_outside_plausible_ranges", report["warnings"])

    def test_empty_series_is_not_valid(self):
        report = inspect_hourly_records([])
        self.assertEqual(report["record_count"], 0)
        self.assertFalse(report["timestamp_valid"])
        self.assertIn("no_records", report["warnings"])


if __name__ == "__main__":
    unittest.main()
