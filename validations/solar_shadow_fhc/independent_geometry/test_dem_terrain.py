import unittest
import numpy as np

from validations.solar_shadow_fhc.independent_geometry.dem_terrain_reference import (
    dem_mesh_shadow_mask, production_shadow_mask, production_search_limit_m, ray_triangle_distance,
    solar_ray_direction, triangulate_dem,
)


class DEMTerrainReferenceTests(unittest.TestCase):
    def test_triangulation_has_two_faces_per_cell(self):
        vertices, faces = triangulate_dem(np.zeros((4, 5)), 10.0, 20.0)
        self.assertEqual(vertices.shape, (20, 3))
        self.assertEqual(faces.shape, (24, 3))

    def test_flat_dem_has_no_self_shadow(self):
        grid = np.full((9, 9), 120.0)
        mask = dem_mesh_shadow_mask(grid, 10.0, 10.0, 30.0, 180.0)
        self.assertFalse(mask.any())

    def test_ray_triangle_intersection_and_behind_ray(self):
        tri = np.array([[0, 0, 2], [1, 0, 2], [0, 1, 2]], dtype=float)
        self.assertAlmostEqual(ray_triangle_distance(
            np.array([0.2, 0.2, 0.0]), np.array([0, 0, 1.0]), tri
        ), 2.0)
        self.assertIsNone(ray_triangle_distance(
            np.array([0.2, 0.2, 3.0]), np.array([0, 0, 1.0]), tri
        ))

    def test_sun_direction_is_unit_and_points_upward(self):
        direction = solar_ray_direction(25.0, 135.0)
        self.assertAlmostEqual(float(np.linalg.norm(direction)), 1.0)
        self.assertGreater(direction[2], 0.0)

    def test_rejects_nodata_and_invalid_spacing(self):
        with self.assertRaises(ValueError):
            triangulate_dem(np.array([[1.0, np.nan], [2.0, 3.0]]), 10, 10)
        with self.assertRaises(ValueError):
            triangulate_dem(np.ones((3, 3)), 0, 10)

    def test_production_search_limit_is_ten_minimum_grid_steps(self):
        self.assertEqual(production_search_limit_m(10.0, 15.0), 100.0)
        self.assertEqual(production_search_limit_m(5.0, 5.0), 50.0)

    def test_production_and_reference_detect_a_synthetic_ridge(self):
        grid = np.zeros((15, 15), dtype=float)
        grid[8, 5:10] = 18.0
        reference = dem_mesh_shadow_mask(grid, 10.0, 10.0, 20.0, 180.0, max_distance_m=production_search_limit_m(10.0, 10.0))
        production = production_shadow_mask(grid, 10.0, 10.0, 20.0, 180.0)
        self.assertTrue(reference.any())
        self.assertTrue(production.any())
        # Compare only the interior; boundary rays are truncated by the finite DEM.
        self.assertGreater(np.logical_and(reference[2:-2, 2:-2],
                                          production[2:-2, 2:-2]).sum(), 0)


if __name__ == "__main__":
    unittest.main()
