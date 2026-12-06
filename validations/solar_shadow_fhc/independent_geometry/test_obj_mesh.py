import unittest
import numpy as np
from solar.obstacle_shadow_geometry import build_obj_obstacle_triangles, panel_sample_points, panel_shadow_fraction
from validations.solar_shadow_fhc.independent_geometry.obj_mesh_reference import mesh_shadow_fraction, ray_triangle_distance, ray_mesh_hit


def box_obj():
    return """v -0.5 -0.5 0
v 0.5 -0.5 0
v 0.5 0.5 0
v -0.5 0.5 0
v -0.5 -0.5 1
v 0.5 -0.5 1
v 0.5 0.5 1
v -0.5 0.5 1
f 1 4 3 2
f 5 6 7 8
f 1 2 6 5
f 2 3 7 6
f 3 4 8 7
f 4 1 5 8
"""


class IndependentObjMeshReferenceTests(unittest.TestCase):
    def setUp(self):
        self.panel = {"id": "receiver", "x": 0.0, "y": 0.0, "z": 5.0,
                      "width_m": 2.0, "depth_m": 2.0, "tilt": 0.0, "azimuth": 180.0}
        self.triangles = build_obj_obstacle_triangles(
            box_obj(), width_m=0.8, depth_m=0.8, height_m=3.0,
            x=0.0, y=3.0, base_z=5.0, ground_z=5.0)
        self.assertIsNotNone(self.triangles)

    def test_obj_quad_triangulation_and_transform(self):
        self.assertEqual(self.triangles.shape, (12, 3, 3))
        points = self.triangles.reshape(-1, 3)
        self.assertAlmostEqual(float(points[:, 0].min()), -0.4)
        self.assertAlmostEqual(float(points[:, 0].max()), 0.4)
        self.assertAlmostEqual(float(points[:, 1].min()), 2.6)
        self.assertAlmostEqual(float(points[:, 1].max()), 3.4)
        self.assertAlmostEqual(float(points[:, 2].min()), 5.03)
        self.assertAlmostEqual(float(points[:, 2].max()), 8.03)

    def test_independent_mesh_shadow_fraction(self):
        self.assertAlmostEqual(mesh_shadow_fraction(self.panel, self.triangles, 0, 30, 151), 0.4, delta=0.025)

    def test_production_mesh_ray_tracer_against_independent_reference(self):
        independent = mesh_shadow_fraction(self.panel, self.triangles, 0, 30, 151)
        points = panel_sample_points(self.panel, 31)
        bounds = (float(self.triangles[:, :, 0].min()), float(self.triangles[:, :, 1].min()),
                  float(self.triangles[:, :, 2].min()), float(self.triangles[:, :, 0].max()),
                  float(self.triangles[:, :, 1].max()), float(self.triangles[:, :, 2].max()))
        production = panel_shadow_fraction(self.panel, [{"id": "obj", "mesh_triangles": self.triangles,
            "mesh_bounds": bounds}], 0, 30, samples=points)
        self.assertLessEqual(abs(production - independent), 0.03)

    def test_behind_receiver_is_not_shadowed(self):
        behind = self.triangles.copy()
        behind[:, :, 1] *= -1.0
        self.assertEqual(mesh_shadow_fraction(self.panel, behind, 0, 30, 31), 0.0)

    def test_winding_invariance(self):
        reversed_winding = self.triangles[:, [0, 2, 1], :]
        a = mesh_shadow_fraction(self.panel, self.triangles, 0, 30, 61)
        b = mesh_shadow_fraction(self.panel, reversed_winding, 0, 30, 61)
        self.assertEqual(a, b)

    def test_rotation_transform_is_finite(self):
        rotated = build_obj_obstacle_triangles(box_obj(), width_m=0.8, depth_m=0.4, height_m=3,
            x=1, y=3, base_z=5, ground_z=5, rotation_deg=37)
        self.assertEqual(rotated.shape, (12, 3, 3))
        self.assertTrue(np.all(np.isfinite(rotated)))
        self.assertGreater(float(np.ptp(rotated[:, :, 0])), 0.4)

    def test_negative_obj_indices(self):
        source = "v 0 0 0\nv 1 0 0\nv 0 1 1\nf -3 -2 -1\n"
        mesh = build_obj_obstacle_triangles(source, width_m=1, depth_m=1, height_m=1,
            x=0, y=0, base_z=0, ground_z=0)
        self.assertEqual(mesh.shape, (1, 3, 3))

    def test_degenerate_triangle_is_ignored(self):
        tri = np.array([[0, 0, 1], [1, 0, 1], [2, 0, 1]], float)
        self.assertIsNone(ray_triangle_distance([0.5, 0, 0], [0, 0, 1], tri))

    def test_edge_and_vertex_hits_are_included(self):
        tri = np.array([[0, 0, 1], [1, 0, 1], [0, 1, 1]], float)
        self.assertAlmostEqual(ray_triangle_distance([0.5, 0, 0], [0, 0, 1], tri), 1.0)
        self.assertAlmostEqual(ray_triangle_distance([0, 0, 0], [0, 0, 1], tri), 1.0)

    def test_coplanar_ray_is_non_intersection(self):
        tri = np.array([[0, 0, 1], [1, 0, 1], [0, 1, 1]], float)
        self.assertIsNone(ray_triangle_distance([0.2, 0.2, 1], [1, 0, 0], tri))

    def test_near_parallel_and_minimum_distance(self):
        tri = np.array([[0, 0, 1], [1, 0, 1], [0, 1, 1]], float)
        self.assertIsNone(ray_triangle_distance([0.2, 0.2, 0], [1, 0, 1e-14], tri))
        self.assertIsNone(ray_triangle_distance([0.2, 0.2, 1], [0, 0, 1], tri))
        self.assertTrue(ray_mesh_hit([0.2, 0.2, 0], [0, 0, 1], [tri]))

    def test_invalid_sun_elevation_and_grid(self):
        with self.assertRaises(ValueError):
            mesh_shadow_fraction(self.panel, self.triangles, 0, 0, 10)
        with self.assertRaises(ValueError):
            mesh_shadow_fraction(self.panel, self.triangles, 0, 30, 1)


if __name__ == "__main__":
    unittest.main()
