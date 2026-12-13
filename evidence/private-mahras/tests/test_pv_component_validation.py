import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

from solar.pv_component_validation import (
    align_interval_centers,
    interpolate_hourly_to_timestamps,
    dc_energy_kwh_per_kwp,
    monthly_metrics,
    noct_cell_temperature,
    summarize_pair,
)


class PVComponentValidationTests(unittest.TestCase):
    def test_open_meteo_preceding_hour_is_matched_by_interval_center(self):
        open_times = [
            "2022-12-31T23:00",
            "2023-01-01T00:00",
            "2023-01-01T01:00",
        ]
        pvgis_times = [
            "2022-12-31T23:10:00+00:00",
            "2023-01-01T00:10:00+00:00",
        ]
        pairs = align_interval_centers(open_times, pvgis_times)
        self.assertEqual([pair["open_meteo_index"] for pair in pairs], [1, 2])
        self.assertEqual([pair["center_minus_pvgis_minutes"] for pair in pairs], [20.0, 20.0])

    def test_interpolates_instant_values_to_exact_satellite_timestamp(self):
        source_times = ["2023-01-01T00:00", "2023-01-01T01:00"]
        target = [datetime(2023, 1, 1, 0, 9, tzinfo=timezone.utc)]
        result = interpolate_hourly_to_timestamps(source_times, [0.0, 100.0], target)
        self.assertAlmostEqual(float(result[0]), 15.0)

    def test_interpolation_rejects_extrapolation(self):
        with self.assertRaises(ValueError):
            interpolate_hourly_to_timestamps(
                ["2023-01-01T00:00", "2023-01-01T01:00"],
                [0.0, 100.0],
                [datetime(2023, 1, 1, 2, 0, tzinfo=timezone.utc)],
            )

    def test_rejects_duplicate_open_meteo_interval_mapping(self):
        with self.assertRaises(ValueError):
            align_interval_centers(
                ["2023-01-01T00:00", "2023-01-01T01:00"],
                ["2023-01-01T00:20+00:00", "2023-01-01T00:25+00:00"],
            )

    def test_metrics_are_finite_and_bias_is_signed(self):
        result = summarize_pair([110.0, 90.0], [100.0, 100.0])
        self.assertAlmostEqual(result["bias_sum_percent"], 0.0)
        self.assertAlmostEqual(result["mae"], 10.0)
        self.assertAlmostEqual(result["rmse"], 10.0)

    def test_noct_and_dc_energy_use_one_explicit_loss_factor(self):
        poa = np.asarray([800.0, 0.0])
        ambient = np.asarray([20.0, 20.0])
        cell = noct_cell_temperature(poa, ambient, 45.0)
        self.assertAlmostEqual(cell[0], 45.0)
        self.assertAlmostEqual(cell[1], 20.0)
        energy = dc_energy_kwh_per_kwp(poa, cell, gamma_per_c=-0.0035, system_loss_fraction=0.20)
        self.assertAlmostEqual(energy[0], 0.8 * (1.0 - 0.0035 * 20.0) * 0.8)
        self.assertEqual(energy[1], 0.0)

    def test_monthly_metrics_group_by_utc_month(self):
        rows = monthly_metrics(
            ["2023-01-31T23:30:00+00:00", "2023-02-01T00:30:00+00:00"],
            [110.0, 90.0], [100.0, 100.0],
        )
        self.assertEqual([row["month"] for row in rows], ["2023-01", "2023-02"])
        self.assertAlmostEqual(rows[0]["bias_sum_percent"], 10.0)
        self.assertAlmostEqual(rows[1]["bias_sum_percent"], -10.0)


if __name__ == "__main__":
    unittest.main()
