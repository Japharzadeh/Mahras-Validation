from __future__ import annotations

import unittest

import numpy as np

from validation.taser.real_geometry.mountain.discover_mountain_tile import (
    select_laz_feature,
)
from validation.taser.real_geometry.mountain.run_mountain_scene import (
    evaluate_mountain_acceptance,
    select_sun_cases,
)
from validation.taser.real_geometry.pipeline import (
    terrain_quality_metrics,
)


class MountainStageSmokeTests(unittest.TestCase):
    def test_sun_case_selector_chooses_two_partial_directions_and_clear_control(self):
        screens = [
            {"case_name": "a", "solar_azimuth_deg": 0.0, "solar_altitude_deg": 10.0,
             "selected_pilot_shadow_fraction": 0.0, "partial_candidate_count": 0},
            {"case_name": "b", "solar_azimuth_deg": 45.0, "solar_altitude_deg": 20.0,
             "selected_pilot_shadow_fraction": 0.48, "partial_candidate_count": 8},
            {"case_name": "c", "solar_azimuth_deg": 90.0, "solar_altitude_deg": 30.0,
             "selected_pilot_shadow_fraction": 0.52, "partial_candidate_count": 6},
            {"case_name": "d", "solar_azimuth_deg": 135.0, "solar_altitude_deg": 40.0,
             "selected_pilot_shadow_fraction": 0.97, "partial_candidate_count": 0},
        ]
        selected = select_sun_cases(screens)
        self.assertEqual(len(selected), 3)
        self.assertEqual({item["case_name"] for item in selected}, {"a", "b", "c"})
        self.assertEqual(
            len({item["solar_azimuth_deg"] for item in selected if item["case_name"] != "a"}),
            2,
        )

    def test_sun_case_selector_rejects_insufficient_partial_directions(self):
        screens = [
            {"case_name": "a", "solar_azimuth_deg": 0.0, "solar_altitude_deg": 10.0,
             "selected_pilot_shadow_fraction": 0.0, "partial_candidate_count": 0},
            {"case_name": "b", "solar_azimuth_deg": 45.0, "solar_altitude_deg": 20.0,
             "selected_pilot_shadow_fraction": 0.48, "partial_candidate_count": 8},
            {"case_name": "c", "solar_azimuth_deg": 135.0, "solar_altitude_deg": 40.0,
             "selected_pilot_shadow_fraction": 0.97, "partial_candidate_count": 0},
        ]
        with self.assertRaises(RuntimeError):
            select_sun_cases(screens)

    def test_accepts_two_partial_shadow_directions_and_one_unshaded_control(self):
        runs = [
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": False, "taser_shadow_fraction": 0.0},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.714},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.429},
        ]
        result = evaluate_mountain_acceptance(runs, [])
        self.assertTrue(result["passed"])
        self.assertEqual(result["partial_shadow_case_count"], 2)
        self.assertEqual(result["saturated_case_count"], 1)

    def test_rejects_only_one_partial_shadow_direction(self):
        runs = [
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": False, "taser_shadow_fraction": 0.0},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.714},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": False, "taser_shadow_fraction": 1.0},
        ]
        result = evaluate_mountain_acceptance(runs, [])
        self.assertFalse(result["passed"])

    def test_rejects_any_case_that_fails_numerical_or_terrain_gate(self):
        runs = [
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.4},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": False,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.6},
            {"terrain_ok": True, "converged": True, "numerical_agreement_ok": True,
             "partial_shadow_context_ok": True, "taser_shadow_fraction": 0.7},
        ]
        self.assertFalse(evaluate_mountain_acceptance(runs, [])["passed"])

    def test_mountain_threshold_is_reached_by_steep_rugged_synthetic_reference(self):
        yy, xx = np.mgrid[0:200, 0:200]
        ground = 2800.0 + 0.35 * xx + 0.12 * yy + 0.002 * (xx - 100.0) ** 2
        metrics = terrain_quality_metrics(ground, 1.0)
        self.assertGreaterEqual(metrics["slope_p95_deg"], 12.0)
        self.assertGreaterEqual(metrics["ground_relief_p95_p05_m"], 30.0)

    def test_dataset_selector_never_confuses_catalog_record_with_laz_file(self):
        data = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {
                    "lpc_link": "https://rockyweb.usgs.gov/workunit/LAZ/",
                    "tile": "https://rockyweb.usgs.gov/workunit/tile_001.LAZ",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-110.4, 40.7], [-110.3, 40.7],
                        [-110.3, 40.8], [-110.4, 40.8], [-110.4, 40.7],
                    ]],
                },
            }],
        }
        result = select_laz_feature(
            data, target_lonlat=(-110.35, 40.75), max_distance_m=3000
        )
        self.assertTrue(result["selected_url"].endswith("tile_001.LAZ"))


if __name__ == "__main__":
    unittest.main()
