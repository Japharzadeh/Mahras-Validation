from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np

from view.solar_shadow_geometry import (
    find_surface_shadow_triangles,
    prepare_triangle_bvh,
    subdivide_surface_triangles,
    trace_parallel_shadow_rays,
)


class SolarShadowGeometryTests(unittest.TestCase):
    def test_ray_hits_triangle_from_receiver_toward_sun(self):
        triangle = np.asarray(
            [[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]],
            dtype=float,
        )
        hits = trace_parallel_shadow_rays(
            [[0.2, 0.2, 1.0]],
            [0.0, 0.0, -1.0],
            triangle,
            max_distance=2.0,
            min_distance=0.01,
        )
        self.assertTrue(np.all(np.isfinite(hits[0])))
        np.testing.assert_allclose(hits[0], [0.2, 0.2, 0.0], atol=1e-9)

    def test_ray_misses_triangle_without_false_barycentric_tolerance(self):
        triangle = np.asarray(
            [[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]],
            dtype=float,
        )
        hits = trace_parallel_shadow_rays(
            [[0.8, 0.8, 1.0]],
            [0.0, 0.0, -1.0],
            triangle,
            max_distance=2.0,
            min_distance=0.05,
        )
        self.assertFalse(np.any(np.isfinite(hits[0])))

    def test_bvh_returns_nearest_hit_and_respects_ray_limits(self):
        triangles = np.asarray([
            [[0.0, 0.0, -2.0], [2.0, 0.0, -2.0], [0.0, 2.0, -2.0]],
            [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 2.0, 0.0]],
            [[4.0, 4.0, 1.0], [5.0, 4.0, 1.0], [4.0, 5.0, 1.0]],
        ], dtype=np.float64)
        origins = np.asarray([
            [0.25, 0.25, 3.0],
            [0.25, 0.25, 3.0],
            [3.5, 3.5, 3.0],
        ])
        nearest = trace_parallel_shadow_rays(
            origins, [0.0, 0.0, -4.0], triangles, max_distance=10.0,
            min_distance=0.01,
        )
        np.testing.assert_allclose(nearest[0], [0.25, 0.25, 0.0], atol=1e-9)
        farther = trace_parallel_shadow_rays(
            origins[:1], [0.0, 0.0, -1.0], triangles, max_distance=10.0,
            min_distance=3.5,
        )
        np.testing.assert_allclose(farther[0], [0.25, 0.25, -2.0], atol=1e-9)
        self.assertTrue(np.isnan(nearest[2]).all())

    def test_bvh_rejects_hits_beyond_maximum_distance(self):
        triangle = np.asarray([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
        ])
        hits = trace_parallel_shadow_rays(
            [[0.2, 0.2, 2.0]], [0.0, 0.0, -1.0],
            triangle, max_distance=1.0, min_distance=0.01,
        )
        self.assertTrue(np.isnan(hits[0]).all())

    def test_prepared_bvh_matches_direct_trace_without_rebuilding(self):
        triangles = np.asarray([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            [[0.0, 0.0, -1.0], [1.0, 0.0, -1.0], [0.0, 1.0, -1.0]],
        ], dtype=np.float64)
        origins = np.asarray([[0.2, 0.2, 2.0], [0.7, 0.1, 2.0]])
        expected = trace_parallel_shadow_rays(
            origins, [0.0, 0.0, -1.0], triangles,
            max_distance=5.0, min_distance=0.01,
        )
        prepared = prepare_triangle_bvh(triangles)
        self.assertIsNotNone(prepared)
        # If the prepared hierarchy is actually reused, the builder is not
        # called by the ray-tracing function.
        with patch("view.solar_shadow_geometry._build_triangle_bvh",
                   side_effect=AssertionError("unexpected BVH rebuild")):
            actual = trace_parallel_shadow_rays(
                origins, [0.0, 0.0, -1.0], triangles,
                max_distance=5.0, min_distance=0.01,
                prepared_bvh=prepared,
            )
        np.testing.assert_allclose(actual, expected, equal_nan=True, atol=1e-12)

    def test_subdivision_preserves_area_and_has_sixteen_children(self):
        triangle = np.asarray(
            [[[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 2.0, 0.0]]],
            dtype=float,
        )
        children = subdivide_surface_triangles(triangle, levels=2)
        self.assertEqual(len(children), 16)

        def area(values):
            cross = np.cross(
                values[:, 1] - values[:, 0],
                values[:, 2] - values[:, 0],
            )
            return float(np.sum(np.linalg.norm(cross, axis=1)) * 0.5)

        self.assertAlmostEqual(area(children), area(triangle), places=10)

    def test_chimney_casts_shadow_onto_roof_receiver(self):
        roof = np.asarray(
            [
                [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0]],
                [[0.0, 0.0, 0.0], [2.0, 2.0, 0.0], [0.0, 2.0, 0.0]],
            ],
            dtype=float,
        )
        # The chimney cap is 1 m above the roof and occupies the roof centre.
        chimney_cap = np.asarray(
            [
                [[0.8, 0.8, 1.0], [1.2, 0.8, 1.0], [1.2, 1.2, 1.0]],
                [[0.8, 0.8, 1.0], [1.2, 1.2, 1.0], [0.8, 1.2, 1.0]],
            ],
            dtype=float,
        )
        shadow_triangles, normals = find_surface_shadow_triangles(
            roof,
            chimney_cap,
            sun_direction=[0.0, 0.0, 1.0],
            max_distance=5.0,
            ray_epsilon=0.001,
            min_distance=0.002,
            subdivision_levels=2,
        )
        self.assertGreater(len(shadow_triangles), 0)
        self.assertEqual(shadow_triangles.shape[1:], (3, 3))
        self.assertEqual(normals.shape, (len(shadow_triangles), 3))
        self.assertTrue(np.all(normals[:, 2] > 0.99))

        # Every generated receiver sample must lie on the original roof plane.
        self.assertTrue(np.allclose(shadow_triangles[:, :, 2], 0.0))

    def test_fine_subdivision_keeps_narrow_chimney_shadow_localized(self):
        roof = np.asarray(
            [
                [[-2.0, -2.0, 5.0], [2.0, -2.0, 5.0], [2.0, 2.0, 5.0]],
                [[-2.0, -2.0, 5.0], [2.0, 2.0, 5.0], [-2.0, 2.0, 5.0]],
            ],
            dtype=float,
        )
        chimney_cap = np.asarray(
            [
                [[-0.5, -0.5, 7.0], [0.5, -0.5, 7.0], [0.5, 0.5, 7.0]],
                [[-0.5, -0.5, 7.0], [0.5, 0.5, 7.0], [-0.5, 0.5, 7.0]],
            ],
            dtype=float,
        )
        shadow_triangles, _ = find_surface_shadow_triangles(
            roof,
            chimney_cap,
            sun_direction=[0.0, 0.0, 1.0],
            max_distance=5.0,
            ray_epsilon=0.001,
            min_distance=0.002,
            subdivision_levels=5,
        )
        self.assertGreater(len(shadow_triangles), 0)
        shadow_points = shadow_triangles.reshape(-1, 3)
        self.assertLessEqual(float(np.max(np.abs(shadow_points[:, 0]))), 0.6)
        self.assertLessEqual(float(np.max(np.abs(shadow_points[:, 1]))), 0.6)
        self.assertTrue(np.allclose(shadow_points[:, 2], 5.0))

    def test_reversed_receiver_winding_still_receives_shadow(self):
        roof = np.asarray(
            [
                [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0]],
                [[0.0, 0.0, 0.0], [2.0, 2.0, 0.0], [0.0, 2.0, 0.0]],
            ],
            dtype=float,
        )[:, [0, 2, 1], :]
        chimney_cap = np.asarray(
            [
                [[0.8, 0.8, 1.0], [1.2, 0.8, 1.0], [1.2, 1.2, 1.0]],
                [[0.8, 0.8, 1.0], [1.2, 1.2, 1.0], [0.8, 1.2, 1.0]],
            ],
            dtype=float,
        )
        shadow_triangles, normals = find_surface_shadow_triangles(
            roof,
            chimney_cap,
            sun_direction=[0.0, 0.0, 1.0],
            max_distance=5.0,
            ray_epsilon=0.001,
            min_distance=0.002,
            subdivision_levels=2,
        )
        self.assertGreater(len(shadow_triangles), 0)
        self.assertTrue(np.all(normals[:, 2] > 0.99))

    def test_object_outside_sun_ray_does_not_shadow_roof(self):
        roof = np.asarray(
            [
                [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 2.0, 0.0]],
                [[0.0, 0.0, 0.0], [2.0, 2.0, 0.0], [0.0, 2.0, 0.0]],
            ],
            dtype=float,
        )
        remote_object = np.asarray(
            [
                [[3.0, 3.0, 1.0], [4.0, 3.0, 1.0], [4.0, 4.0, 1.0]],
                [[3.0, 3.0, 1.0], [4.0, 4.0, 1.0], [3.0, 4.0, 1.0]],
            ],
            dtype=float,
        )
        shadow_triangles, _ = find_surface_shadow_triangles(
            roof,
            remote_object,
            sun_direction=[0.0, 0.0, 1.0],
            max_distance=5.0,
            ray_epsilon=0.001,
            min_distance=0.002,
            subdivision_levels=2,
        )
        self.assertEqual(len(shadow_triangles), 0)


if __name__ == "__main__":
    unittest.main()
