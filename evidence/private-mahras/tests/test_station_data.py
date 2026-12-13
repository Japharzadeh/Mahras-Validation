from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from weather.station_data import (
    WeatherDataManager, convert_record, detect_columns, inspect_station_record, _timestamp,
)


class StationDataTests(unittest.TestCase):
    def test_unit_conversion_and_utc_normalization(self):
        mapping = {"timestamp": "time", "wind_speed": "ws", "wind_direction": "wd",
                   "air_temperature": "temp", "pressure": "p", "relative_humidity": "", "wind_gust": ""}
        row = {"time": "2026-01-01T03:30:00+03:30", "ws": "36", "wd": "360",
               "temp": "20", "p": "1013.25"}
        result = convert_record(row, mapping, {"wind_speed": "km/h", "temperature": "°C", "pressure": "hPa"}, "UTC")
        self.assertEqual(result["timestamp"], "2026-01-01T00:00:00Z")
        self.assertAlmostEqual(result["wind_speed_ms"], 10.0)
        self.assertAlmostEqual(result["temperature_k"], 293.15)
        self.assertAlmostEqual(result["pressure_pa"], 101325.0)
        self.assertEqual(result["wind_direction_deg"], 0.0)

    def test_naive_timestamp_requires_explicit_timezone(self):
        mapping = {"timestamp": "time", "wind_speed": "ws", "wind_direction": "wd",
                   "air_temperature": "temp", "pressure": "p", "relative_humidity": "", "wind_gust": ""}
        with self.assertRaisesRegex(ValueError, "timezone_required"):
            convert_record({"time": "2026-01-01 00:00", "ws": "4", "wd": "90", "temp": "10", "p": "1000"},
                           mapping, {"wind_speed": "m/s", "temperature": "°C", "pressure": "hPa"}, "")

    def test_dst_ambiguous_and_nonexistent_local_times_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "ambiguous_local_timestamp"):
            _timestamp("2026-10-25T02:30:00", "Europe/Berlin")
        with self.assertRaisesRegex(ValueError, "nonexistent_local_timestamp"):
            _timestamp("2026-03-29T02:30:00", "Europe/Berlin")

    def test_wind_direction_outside_contract_is_rejected(self):
        mapping = {"timestamp": "time", "wind_speed": "ws", "wind_direction": "wd",
                   "air_temperature": "temp", "pressure": "p", "relative_humidity": "", "wind_gust": ""}
        with self.assertRaisesRegex(ValueError, "wind_direction_out_of_range"):
            convert_record({"time": "2026-01-01T00:00:00Z", "ws": "4", "wd": "361", "temp": "10", "p": "1000"},
                           mapping, {"wind_speed": "m/s", "temperature": "°C", "pressure": "hPa"}, "UTC")

    def test_detect_columns_and_physical_qc(self):
        mapping = detect_columns(["timestamp", "wind_speed", "wind_direction", "temperature", "pressure"])
        self.assertEqual(mapping["wind_speed"], "wind_speed")
        record = {"wind_speed_ms": 5, "wind_direction_deg": 90, "temperature_k": 290,
                  "pressure_pa": 101000, "relative_humidity_pct": 50, "wind_gust_ms": 3}
        self.assertIn("gust_below_mean_wind", [flag["code"] for flag in inspect_station_record(record)])

    def test_import_preserves_raw_file_and_stores_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "station.csv"
            path.write_text("timestamp,wind_speed,wind_direction,temperature,pressure\n"
                            "2026-01-01T00:00:00Z,4,90,10,1013.25\n"
                            "2026-01-01T01:00:00Z,5,100,11,1012.5\n", encoding="utf-8")
            manager = WeatherDataManager(Path(tmp) / "weather.sqlite3")
            result = manager.import_csv(path, "test-site", "test station")
            self.assertEqual(result["accepted_rows"], 2)
            self.assertEqual(result["rejected_rows"], 0)
            with manager._connect() as db:
                batch = db.execute("SELECT raw_file,sha256 FROM weather_import_batches").fetchone()
                count = db.execute("SELECT COUNT(*) FROM station_observations").fetchone()[0]
            self.assertEqual(bytes(batch[0]), path.read_bytes())
            self.assertEqual(len(batch[1]), 64)
            self.assertEqual(count, 2)

    def test_validation_folder_reference_files(self):
        root = Path(__file__).resolve().parents[1] / "validation" / "weather"
        with tempfile.TemporaryDirectory() as tmp:
            manager = WeatherDataManager(Path(tmp) / "test-weather.sqlite3")
            valid = manager.import_csv(root / "station_sample_valid.csv", "fixture-site", "synthetic reference")
            self.assertEqual(valid["total_rows"], 24)
            self.assertEqual(valid["accepted_rows"], 24)
            self.assertEqual(valid["suspect_rows"], 0)
            self.assertEqual(valid["rejected_rows"], 0)
            edge = manager.import_csv(root / "station_sample_edge_cases.csv", "edge-site", "synthetic edge cases")
            self.assertEqual(edge["total_rows"], 4)
            self.assertEqual(edge["suspect_rows"], 1)
            self.assertEqual(edge["rejected_rows"], 2)

    def test_reimport_of_identical_file_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "station.csv"
            path.write_text("timestamp,wind_speed,wind_direction,temperature,pressure\n"
                            "2026-01-01T00:00:00Z,4,90,10,1013.25\n", encoding="utf-8")
            manager = WeatherDataManager(Path(tmp) / "weather.sqlite3")
            first = manager.import_csv(path, "same-site", "test")
            second = manager.import_csv(path, "same-site", "test")
            self.assertFalse(first.get("already_imported", False))
            self.assertTrue(second["already_imported"])
            with manager._connect() as db:
                batches = db.execute("SELECT COUNT(*) FROM weather_import_batches").fetchone()[0]
                observations = db.execute("SELECT COUNT(*) FROM station_observations").fetchone()[0]
            self.assertEqual(batches, 1)
            self.assertEqual(observations, 1)

    def test_parameter_history_and_physics(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = WeatherDataManager(Path(tmp) / "weather.sqlite3")
            original = manager.parameters()["wind_shear_exponent"]["value"]
            manager.save_parameter("wind_shear_exponent", 0.2, reason="test")
            self.assertAlmostEqual(manager.wind_speed_at_height(5, 10, 100), 5 * 10 ** 0.2)
            self.assertGreater(manager.air_density(101325, 288.15), 1.0)
            with self.assertRaisesRegex(ValueError, "فشار مطلق ایستگاه"):
                manager.air_density(101325, 288.15, pressure_reference="sea_level")
            with manager._connect() as db:
                count = db.execute("SELECT COUNT(*) FROM physical_parameter_history WHERE parameter_key='wind_shear_exponent'").fetchone()[0]
            self.assertEqual(count, 1)
            with self.assertRaises(ValueError):
                manager.save_parameter("wind_shear_exponent", 2.0)
            manager.save_parameter("wind_shear_exponent", original)


if __name__ == "__main__":
    unittest.main()
