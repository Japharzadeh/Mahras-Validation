from datetime import date, datetime, timedelta, timezone
import unittest

from weather.simulation_input import (
    WeatherInputValidationError,
    build_weather_simulation_input,
)


METADATA = {
    "site_id": "site-123",
    "source": "Open-Meteo Historical Weather API",
    "civil_timezone": "Asia/Tehran",
    "coordinate_crs": "EPSG:32639",
    "polygon_utm_m": [[100.0, 200.0], [110.0, 200.0], [110.0, 210.0]],
}


def hourly(stamp, speed=6.0, direction=270.0):
    return {
        "timestamp": stamp,
        "wind_speed_100m": speed,
        "wind_direction_100m": direction,
        "temperature_2m": 15.0,
        "surface_pressure": 1013.0,
    }


def full_day(day):
    start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
    return [
        hourly((start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"))
        for index in range(24)
    ]


class WeatherSimulationInputTests(unittest.TestCase):
    def test_builds_exact_hourly_snapshot_and_preserves_source(self):
        rows = full_day(date(2026, 1, 1))
        rows[1] = hourly("2026-01-01T01:00Z", 8.0, 90.0)
        snapshot = build_weather_simulation_input(
            rows, METADATA, date(2026, 1, 1), date(2026, 1, 1)
        )
        self.assertEqual(snapshot.record_count, 24)
        self.assertEqual(snapshot.records[1]["wind_speed_100m"], 8.0)
        self.assertEqual(snapshot.source, METADATA["source"])
        self.assertEqual(snapshot.timezone_name, "Asia/Tehran")
        self.assertTrue(snapshot.quality_report["eligible"])

    def test_rejects_missing_hour_without_interpolation(self):
        rows = full_day(date(2026, 1, 1))
        rows.pop(1)
        with self.assertRaises(WeatherInputValidationError) as caught:
            build_weather_simulation_input(
                rows, METADATA, date(2026, 1, 1), date(2026, 1, 1)
            )
        self.assertEqual(caught.exception.report["missing_hours"], [
            "2026-01-01T01:00:00+00:00"
        ])

    def test_rejects_duplicate_and_invalid_wind_records(self):
        rows = full_day(date(2026, 1, 1))
        rows.append(hourly("2026-01-01T00:00Z", direction=400.0))
        with self.assertRaises(WeatherInputValidationError) as caught:
            build_weather_simulation_input(
                rows, METADATA, date(2026, 1, 1), date(2026, 1, 1)
            )
        self.assertTrue(caught.exception.report["duplicate_hours"])
        self.assertTrue(caught.exception.report["invalid_wind_records"])

    def test_rejects_records_outside_selected_range(self):
        rows = full_day(date(2026, 1, 1))
        rows.append(hourly("2025-12-31T23:00Z"))
        with self.assertRaises(WeatherInputValidationError) as caught:
            build_weather_simulation_input(
                rows, METADATA, date(2026, 1, 1), date(2026, 1, 1)
            )
        self.assertTrue(caught.exception.report["out_of_range_records"])

    def test_rejects_missing_site_provenance(self):
        with self.assertRaises(WeatherInputValidationError):
            build_weather_simulation_input(
                full_day(date(2026, 1, 1)),
                {"site_id": "site-123"},
                date(2026, 1, 1),
                date(2026, 1, 1),
            )


if __name__ == "__main__":
    unittest.main()
