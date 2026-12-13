from __future__ import annotations

import math
import unittest

import numpy as np

from solar.taser_adaptive import (
    _build_projected_shadow_index,
    _calculate_priority,
    _projected_shadow_area,
    taser_adaptive_shadow_fraction,
    uniform_shadow_fraction,
)


def vertical_wall_triangles(x0=0.25, x1=0.75, y=1.5, height=1.0):
    a = np.array([x0, y, 0.0])
    b = np.array([x1, y, 0.0])
    c = np.array([x1, y, height])
    d = np.array([x0, y, height])
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


def horizontal_roof_triangles(x0=-1.0, x1=2.0, y0=-1.0, y1=2.0, z=1.0):
    a = np.array([x0, y0, z])
    b = np.array([x1, y0, z])
    c = np.array([x1, y1, z])
    d = np.array([x0, y1, z])
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


class TASERAnalyticSceneTests(unittest.TestCase):
    def setUp(self):
        self.receiver = (0.0, 1.0, 0.0, 1.0)
        self.sun = np.array([0.0, 0.5, math.sqrt(3.0) / 2.0])

    def test_empty_scene_has_zero_shadow(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, np.empty((0, 3, 3)), self.sun,
            absolute_tolerance=0.001,
        )
        self.assertAlmostEqual(result.shadow_fraction, 0.0, places=12)
        self.assertEqual(result.status, "CONVERGED")
        self.assertEqual(result.rays_cast, 45)

    def test_horizontal_opaque_roof_fully_blocks_receiver(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, horizontal_roof_triangles(), [0.0, 0.0, 1.0],
            absolute_tolerance=0.001,
        )
        self.assertAlmostEqual(result.shadow_fraction, 1.0, places=12)
        self.assertEqual(result.status, "CONVERGED")

    def test_wall_shadow_matches_analytic_polygon_area(self):
        shadow_depth = self.sun[1] / self.sun[2]
        exact_fraction = 0.5 * (1.0 - (1.5 - shadow_depth))
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=0.001, max_rays=300_000, max_depth=13,
        )
        self.assertLessEqual(abs(result.shadow_fraction - exact_fraction), 0.006)
        # This is an estimator tolerance check, not a proof of an error bound.
        self.assertLessEqual(result.estimated_absolute_error, 0.0015)
        self.assertGreater(result.refined_cells, 0)

    def test_projected_shadow_index_uses_sorted_positions_and_original_polygon_ids(self):
        # Deliberately list the right-hand obstacle first. The spatial index
        # sorts projected polygons by min_x; candidate bounds must be indexed
        # by sorted positions while polygon lookup uses original identifiers.
        right_wall = vertical_wall_triangles(x0=0.70, x1=0.90, y=1.5, height=1.0)
        left_wall = vertical_wall_triangles(x0=0.10, x1=0.30, y=1.5, height=1.0)
        triangles = np.concatenate((right_wall, left_wall), axis=0)
        index = _build_projected_shadow_index(
            triangles, self.sun, max_distance=100.0, ray_epsilon=1e-5,
        )
        self.assertIsNotNone(index)
        cell = (0.0, 0.5, 0.0, 1.0)
        expected = 0.20 * (1.0 - (1.5 - self.sun[1] / self.sun[2]))
        actual = _projected_shadow_area(cell, index)
        self.assertAlmostEqual(actual, expected, places=10)

    def test_narrow_wall_between_quadrature_nodes_is_not_false_convergence(self):
        # The wall projects to a narrow strip at x in [0.40, 0.43] and
        # y in [1.5 - h*sy/sz, 1.5]. The initial 3x3 parent/child samples
        # can all miss this strip; the projected-geometry cue must still
        # trigger refinement instead of reporting a false zero-shadow result.
        triangles = vertical_wall_triangles(x0=0.40, x1=0.43, y=1.5, height=1.0)
        exact_fraction = 0.03 * (1.0 - (1.5 - self.sun[1] / self.sun[2]))
        result = taser_adaptive_shadow_fraction(
            self.receiver, triangles, self.sun,
            absolute_tolerance=0.0005, max_rays=300_000, max_depth=12,
        )
        self.assertGreater(result.refined_cells, 0)
        self.assertGreater(result.shadow_fraction, 0.0)
        self.assertLess(abs(result.shadow_fraction - exact_fraction), 0.0015)

    def test_uniform_reference_is_reproducible_and_close(self):
        exact = 0.5 * (1.0 - (1.5 - self.sun[1] / self.sun[2]))
        first = uniform_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            samples_per_axis=128,
        )
        second = uniform_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            samples_per_axis=128,
        )
        self.assertEqual(first, second)
        self.assertLess(abs(first[0] - exact), 0.01)

    def test_object_behind_receiver_does_not_cast_shadow(self):
        triangles = vertical_wall_triangles(y=-1.5)
        result = taser_adaptive_shadow_fraction(
            self.receiver, triangles, self.sun, absolute_tolerance=0.001,
        )
        self.assertAlmostEqual(result.shadow_fraction, 0.0, places=12)

    def test_budget_exhaustion_is_reported_not_called_converged(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=1e-8, max_rays=1000, max_depth=13,
        )
        self.assertEqual(result.status, "BUDGET_EXHAUSTED")
        self.assertLessEqual(result.rays_cast, 1000)

    def test_max_depth_is_applied_to_selected_cell(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=1e-10, max_rays=100_000, max_depth=0,
        )
        self.assertEqual(result.status, "MAX_DEPTH_REACHED")
        self.assertEqual(result.maximum_depth_reached, 0)
        self.assertEqual(result.leaf_cells, 1)
        self.assertEqual(result.rays_cast, 45)

    def test_max_cells_limits_active_leaf_cells(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=1e-10, max_rays=100_000,
            max_depth=10, max_cells=1,
        )
        self.assertEqual(result.status, "MAX_CELLS_REACHED")
        self.assertEqual(result.leaf_cells, 1)
        self.assertLessEqual(result.leaf_cells, result.max_cells)

    def test_max_rays_accepts_initial_estimator_and_stops_before_overrun(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=1e-10, max_rays=45,
            max_depth=10,
        )
        self.assertEqual(result.status, "BUDGET_EXHAUSTED")
        self.assertEqual(result.rays_cast, 45)

    def test_selected_leaf_never_exceeds_max_depth(self):
        result = taser_adaptive_shadow_fraction(
            self.receiver, vertical_wall_triangles(), self.sun,
            absolute_tolerance=1e-10, max_rays=2_000,
            max_depth=1, max_cells=100,
        )
        self.assertLessEqual(result.maximum_depth_reached, 1)
        self.assertLessEqual(result.leaf_cells, 100)

    def test_energy_importance_weight_changes_priority_and_can_change_order(self):
        weights = (0.25, 0.25, 0.25, 0.25)
        # Boundary-driven cell A initially outranks low-energy cell B.
        priority_a = _calculate_priority(
            0.10, 0.0, 1.0, 0.0, 0.0, weights, 180,
        )
        priority_b_low = _calculate_priority(
            0.20, 0.0, 0.0, 0.0, 0.1, weights, 180,
        )
        priority_b_high = _calculate_priority(
            0.20, 0.0, 0.0, 0.0, 1.0, weights, 180,
        )
        self.assertGreater(priority_a, priority_b_low)
        self.assertGreater(priority_b_high, priority_a)

    def test_priority_uses_weighted_sum_without_additive_one(self):
        weights = (0.25, 0.25, 0.25, 0.25)
        result = _calculate_priority(
            0.4, 0.0, 0.5, 0.25, 0.5, weights, 10,
        )
        expected = 0.4 * (0.25 * 0.5 + 0.25 * 0.25 + 0.25 * 0.5) / 10
        self.assertAlmostEqual(result, expected, places=15)

    def test_zero_active_indicator_uses_error_per_cost_fallback(self):
        # B-only ablation: a cell can have unresolved estimated error while
        # its local mixed-child boundary cue is zero. It must not receive a
        # zero heap priority and be selected only by insertion-order ties.
        result = _calculate_priority(
            0.003, 0.0, 0.0, 0.8, 1.0, (0.0, 1.0, 0.0, 0.0), 180,
        )
        self.assertAlmostEqual(result, 0.003 / 180.0, places=15)

    def test_zero_error_keeps_zero_priority(self):
        result = _calculate_priority(
            0.0, 0.0, 0.0, 0.0, 1.0, (0.0, 0.0, 0.0, 1.0), 180,
        )
        self.assertEqual(result, 0.0)

    def test_invalid_sun_direction_is_rejected(self):
        for direction in ([0.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 0.0, np.inf]):
            with self.subTest(direction=direction):
                with self.assertRaises(ValueError):
                    taser_adaptive_shadow_fraction(
                        self.receiver, np.empty((0, 3, 3)), direction
                    )

    def test_invalid_or_non_finite_triangles_are_rejected(self):
        invalid = (
            np.zeros((3, 3)),
            np.full((1, 3, 3), np.nan),
            np.full((1, 3, 3), np.inf),
        )
        for triangles in invalid:
            with self.subTest(shape=triangles.shape):
                with self.assertRaises(ValueError):
                    taser_adaptive_shadow_fraction(
                        self.receiver, triangles, self.sun,
                    )

    def test_invalid_bounds_and_budgets_are_rejected(self):
        with self.assertRaises(ValueError):
            taser_adaptive_shadow_fraction((0.0, np.nan, 0.0, 1.0), [], self.sun)
        with self.assertRaises(ValueError):
            taser_adaptive_shadow_fraction(self.receiver, [], self.sun, max_cells=0)
        with self.assertRaises(ValueError):
            taser_adaptive_shadow_fraction(self.receiver, [], self.sun, max_rays=44)
        with self.assertRaises(ValueError):
            taser_adaptive_shadow_fraction(
                self.receiver, [], self.sun, direct_energy_weight=1.5,
            )


if __name__ == "__main__":
    unittest.main()
