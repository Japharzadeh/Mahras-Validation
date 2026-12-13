from __future__ import annotations

import unittest
import numpy as np

from validation.taser.real_geometry.pipeline import (
    _select_receiver_candidate, build_triangles_from_dsm,
    choose_clear_receiver, sun_vector_grid_azimuth,
)


class RealGeometryPipelineTests(unittest.TestCase):
    def test_candidate_selection_prefers_partial_shadow_screen(self):
        candidates = [
            {
                "receiver_x_m": 10.0, "receiver_y_m": 10.0,
                "receiver_z_m": 5.0, "elevated_surrounding_cells": 10.0,
                "receiver_dsm_coverage": 1.0, "ground_relief_p95_p05_m": 0.1,
                "pilot_shadow_fraction_9x9": 0.0,
            },
            {
                "receiver_x_m": 20.0, "receiver_y_m": 20.0,
                "receiver_z_m": 5.0, "elevated_surrounding_cells": 90.0,
                "receiver_dsm_coverage": 1.0, "ground_relief_p95_p05_m": 0.2,
                "pilot_shadow_fraction_9x9": 0.48,
            },
            {
                "receiver_x_m": 30.0, "receiver_y_m": 30.0,
                "receiver_z_m": 5.0, "elevated_surrounding_cells": 50.0,
                "receiver_dsm_coverage": 1.0, "ground_relief_p95_p05_m": 0.1,
                "pilot_shadow_fraction_9x9": 1.0,
            },
        ]
        result = _select_receiver_candidate(candidates, centre_x=20.0, centre_y=20.0)
        self.assertEqual(result["receiver_x_m"], 20.0)
        self.assertEqual(
            result["selection_strategy"],
            "coarse_9x9_partial_shadow_screen_target_0.5",
        )
        self.assertEqual(result["partial_shadow_candidate_count_9x9"], 1.0)

    def test_candidate_selection_falls_back_when_no_partial_shadow_exists(self):
        candidates = [
            {
                "receiver_x_m": 10.0, "receiver_y_m": 10.0,
                "receiver_z_m": 5.0, "elevated_surrounding_cells": 10.0,
                "receiver_dsm_coverage": 1.0, "ground_relief_p95_p05_m": 0.2,
                "pilot_shadow_fraction_9x9": 0.0,
            },
            {
                "receiver_x_m": 20.0, "receiver_y_m": 20.0,
                "receiver_z_m": 5.0, "elevated_surrounding_cells": 90.0,
                "receiver_dsm_coverage": 1.0, "ground_relief_p95_p05_m": 0.1,
                "pilot_shadow_fraction_9x9": 1.0,
            },
        ]
        result = _select_receiver_candidate(candidates, centre_x=20.0, centre_y=20.0)
        self.assertEqual(
            result["selection_strategy"],
            "median_neighbour_obstruction_fallback",
        )
        self.assertEqual(result["partial_shadow_candidate_count_9x9"], 0.0)

    def test_sun_vector_is_unit_and_uses_grid_north_convention(self):
        north = sun_vector_grid_azimuth(0.0, 30.0)
        east = sun_vector_grid_azimuth(90.0, 30.0)
        self.assertAlmostEqual(float(np.linalg.norm(north)), 1.0, places=12)
        self.assertGreater(north[1], 0.0)
        self.assertAlmostEqual(north[0], 0.0, places=12)
        self.assertGreater(east[0], 0.0)
        self.assertAlmostEqual(east[1], 0.0, places=12)

    def test_triangulation_omits_quads_touching_nodata(self):
        dsm = np.asarray([[10.0, 10.0, 10.0],
                          [10.0, np.nan, 10.0],
                          [10.0, 10.0, 10.0]])
        triangles = build_triangles_from_dsm(
            dsm, np.arange(3, dtype=float), np.arange(3, dtype=float), 1.0, 1.0, 0.0
        )
        self.assertEqual(len(triangles), 0)

    def test_triangulation_creates_two_faces_per_complete_quad(self):
        dsm = np.full((3, 4), 12.0, dtype=float)
        triangles = build_triangles_from_dsm(
            dsm, np.arange(4, dtype=float), np.arange(3, dtype=float),
            receiver_x=1.5, receiver_y=1.0, receiver_z=10.0,
        )
        self.assertEqual(len(triangles), 12)
        self.assertTrue(np.all(np.isfinite(triangles)))
        self.assertAlmostEqual(float(np.min(triangles[:, :, 2])), 2.0)

    def test_receiver_selection_finds_clear_flat_patch_near_obstacles(self):
        n = 101
        coords = np.arange(n, dtype=float) - 50.0
        dsm = np.full((n, n), 10.0, dtype=float)
        ground = np.full((n, n), 10.0, dtype=float)
        dsm[:15, :] = 20.0
        dsm[-15:, :] = 20.0
        dsm[:, :15] = 20.0
        dsm[:, -15:] = 20.0
        result = choose_clear_receiver(
            dsm, ground, coords, coords, half_width_m=2.0,
            receiver_height_m=1.8, cell_size_m=1.0, search_margin_m=30.0,
        )
        self.assertAlmostEqual(result["receiver_z_m"], 11.8, places=8)
        self.assertGreater(result["elevated_surrounding_cells"], 0)

    def test_receiver_selection_fails_instead_of_inventing_patch(self):
        dsm = np.full((80, 80), 30.0, dtype=float)
        ground = np.full((80, 80), 10.0, dtype=float)
        with self.assertRaises(RuntimeError):
            choose_clear_receiver(
                dsm, ground, np.arange(80, dtype=float), np.arange(80, dtype=float),
                half_width_m=2.0, receiver_height_m=1.8, cell_size_m=1.0,
            )


if __name__ == "__main__":
    unittest.main()
