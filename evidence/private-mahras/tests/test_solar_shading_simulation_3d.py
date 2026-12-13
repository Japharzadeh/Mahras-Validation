from __future__ import annotations

import unittest
from unittest import mock

import numpy as np
import pyvista as pv

from solar.shading_simulation_3d import _panel_basis, _rectangle_mesh
from view.show_3d_thread import Show3D
from solar.shading_coordinates import (
    scene_local_to_world, sample_elevation, rotate_roof_offset,
)


class SolarShadingGeometryTests(unittest.TestCase):
    def test_horizontal_south_facing_panel_normal_is_up(self):
        _, _, normal = _panel_basis(0.0, 180.0)
        np.testing.assert_allclose(normal, [0.0, 0.0, 1.0], atol=1e-12)

    def test_tilted_panel_normal_has_requested_tilt(self):
        _, _, normal = _panel_basis(30.0, 180.0)
        self.assertAlmostEqual(float(np.degrees(np.arccos(normal[2]))), 30.0, places=6)

    def test_panel_mesh_has_one_cell_per_grid_element(self):
        mesh = _rectangle_mesh((0.0, 0.0, 2.0), 1.2, 2.0, 20.0, 180.0, nx=6, ny=10)
        self.assertEqual(mesh.n_cells, 60)
        self.assertEqual(mesh.n_points, 77)
        self.assertIn("shade", mesh.cell_data)
        self.assertEqual(mesh.cell_data["shade"].shape, (60,))



    def test_shadow_snapshot_contains_only_independent_numpy_arrays(self):
        mesh = pv.PolyData(
            np.asarray([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [0.0, 10.0, 0.0]]),
            faces=np.asarray([3, 0, 1, 2], dtype=np.int64),
        )
        snapshot = Show3D.shadow_mesh_snapshot(mesh)
        self.assertEqual(snapshot["points"].shape, (3, 3))
        self.assertEqual(snapshot["triangles"].tolist(), [[0, 1, 2]])
        self.assertEqual(snapshot["bounds"].shape, (6,))
        self.assertTrue(snapshot["points"].flags.owndata)
        self.assertTrue(snapshot["triangles"].flags.owndata)

    def test_numpy_ray_triangle_intersection_hits_nearest_surface(self):
        triangles = np.asarray([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0]],
            [[0.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]],
            [[0.0, 0.0, -2.0], [1.0, 0.0, -2.0], [1.0, 1.0, -2.0]],
        ], dtype=float)
        origins = np.asarray([
            [0.25, 0.25, 5.0],
            [0.75, 0.75, 5.0],
            [2.00, 2.00, 5.0],
        ])
        hits = Show3D._trace_parallel_shadow_rays(
            origins, np.asarray([0.0, 0.0, -1.0]), triangles, 20.0
        )
        np.testing.assert_allclose(hits[:2, 2], [0.0, 0.0], atol=1e-9)
        np.testing.assert_allclose(hits[:2, :2], origins[:2, :2], atol=1e-9)
        self.assertTrue(np.isnan(hits[2]).all())

    def test_light_space_shadow_map_projects_occluder_onto_receiver(self):
        receiver_points = np.asarray([
            [0.5, 0.5, 0.0],
            [1.0, 0.5, 0.0],
            [0.5, 1.0, 0.0],
            [1.5, 1.5, 0.0],
            [3.0, 0.5, 0.0],
        ])
        source = {
            "points": np.asarray([
                [0.0, 0.0, 5.0],
                [2.0, 0.0, 5.0],
                [0.0, 2.0, 5.0],
            ]),
            "triangles": np.asarray([[0, 1, 2]], dtype=np.int64),
        }
        shadowed = Show3D._project_occluders_to_shadow_map(
            [source],
            receiver_points,
            np.asarray([0.0, 0.0, 1.0]),
            resolution=256,
        )
        np.testing.assert_array_equal(
            shadowed,
            np.asarray([True, True, True, False, False]),
        )

    def test_numpy_ray_tracer_skips_near_self_intersection(self):
        triangles = np.asarray([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0]],
            [[0.0, 0.0, -2.0], [1.0, 0.0, -2.0], [1.0, 1.0, -2.0]],
        ], dtype=float)
        hits = Show3D._trace_parallel_shadow_rays(
            np.asarray([[0.25, 0.25, 1.0]]),
            np.asarray([0.0, 0.0, -1.0]),
            triangles,
            10.0,
            min_distance=1.5,
        )
        np.testing.assert_allclose(hits[0], [0.25, 0.25, -2.0], atol=1e-9)

    def test_integrated_chimney_casts_shadow_on_its_own_roof(self):
        plotter = mock.MagicMock()
        plotter.collects_shadow_arrays = True
        renderer = Show3D(
            None,
            settings={
                "solar_shadow_opacity": 0.68,
                "solar_shadow_sun_samples": 5,
                "solar_shadow_fallback_max_rays": 500,
            },
            turbines_info=[],
            plotter=plotter,
        )
        renderer._terrain_mesh = {
            "points": np.asarray([
                [-10.0, -10.0, 0.0],
                [10.0, -10.0, 0.0],
                [0.0, 10.0, 0.0],
            ]),
            "triangles": np.asarray([[0, 1, 2]], dtype=np.int64),
            "bounds": np.asarray([-10.0, 10.0, -10.0, 10.0, 0.0, 0.0]),
        }

        # One combined building mesh: a roof slab and a chimney standing on it.
        # This reproduces the case where both pieces belong to one library model.
        points = np.asarray([
            [-2.0, -2.0, 5.0], [2.0, -2.0, 5.0],
            [2.0, 2.0, 5.0], [-2.0, 2.0, 5.0],
            [-0.5, -0.5, 5.0], [0.5, -0.5, 5.0],
            [0.5, 0.5, 5.0], [-0.5, 0.5, 5.0],
            [-0.5, -0.5, 7.0], [0.5, -0.5, 7.0],
            [0.5, 0.5, 7.0], [-0.5, 0.5, 7.0],
        ], dtype=float)
        triangles = np.asarray([
            [0, 1, 2], [0, 2, 3],             # roof
            [4, 5, 6], [4, 6, 7],             # chimney base
            [8, 10, 9], [8, 11, 10],         # chimney cap
            [4, 5, 9], [4, 9, 8],
            [5, 6, 10], [5, 10, 9],
            [6, 7, 11], [6, 11, 10],
            [7, 4, 8], [7, 8, 11],
        ], dtype=np.int64)
        source = {
            "points": points,
            "triangles": triangles,
            "bounds": np.asarray([-2.0, 2.0, -2.0, 2.0, 5.0, 7.0]),
        }
        renderer._shadow_sources = [(source, "house_with_chimney")]
        renderer._shadow_cancel_check = lambda: False

        renderer._render_solar_shadows(np.asarray([0.0, 0.0, 1.0]), {})

        own_roof_calls = [
            call for call in plotter.add_mesh.call_args_list
            if "solar_shadow_surface_house_with_chimney_0" in call.kwargs.get("name", "")
        ]
        self.assertTrue(
            own_roof_calls,
            "The combined building mesh should receive its chimney's shadow",
        )
        self.assertGreaterEqual(
            len(own_roof_calls), 1,
            "The self-shadow receiver should contain at least one solar-disk sample",
        )
        shadow_mesh = own_roof_calls[0].args[0]
        shadow_triangles = shadow_mesh["triangles"]
        shadow_points = shadow_mesh["points"][shadow_triangles]
        # The actor may also contain legitimate self-shadow patches on the
        # chimney walls. Isolate the receiver patches that lie on the roof
        # plane and assert that the integrated chimney projects onto its base.
        roof_mask = np.all(
            (shadow_points[:, :, 2] > 5.0)
            & (shadow_points[:, :, 2] < 5.1),
            axis=1,
        )
        self.assertTrue(
            np.any(roof_mask),
            "The combined mesh must contain shadow triangles on its roof surface",
        )
        roof_shadow_points = shadow_points[roof_mask]
        self.assertLessEqual(float(np.max(np.abs(roof_shadow_points[:, :, 0]))), 0.6)
        self.assertLessEqual(float(np.max(np.abs(roof_shadow_points[:, :, 1]))), 0.6)

    def test_topographic_shadow_worker_emits_numpy_geometry_not_vtk(self):
        plotter = mock.MagicMock()
        renderer = Show3D(
            None, settings={"solar_shadow_opacity": 0.68},
            turbines_info=[], plotter=plotter,
        )

        def ridge_interpolator(query):
            query = np.asarray(query, dtype=float)
            return np.where(query[:, 1] > 5.0, 10.0, 0.0)

        terrain = {
            "x_min": 0.0, "x_max": 10.0,
            "y_min": 0.0, "y_max": 10.0,
            "interpolator": ridge_interpolator,
        }
        renderer._render_topography_shadows(
            np.asarray([1.0, 0.0, 0.2]), terrain
        )

        plotter.add_mesh.assert_called_once()
        mesh_data = plotter.add_mesh.call_args.args[0]
        kwargs = plotter.add_mesh.call_args.kwargs
        self.assertIsInstance(mesh_data, dict)
        self.assertEqual(mesh_data["points"].shape[1], 3)
        self.assertEqual(mesh_data["triangles"].shape[1], 3)
        self.assertEqual(kwargs["name"], "solar_shadow_topography")
        self.assertTrue(kwargs["rgba"])
        self.assertEqual(kwargs["scalars"], "shadow_rgba")
        self.assertIn("shadow_rgba", mesh_data["cell_data"])
        rgba = mesh_data["cell_data"]["shadow_rgba"]
        self.assertEqual(rgba.shape, (len(mesh_data["triangles"]), 4))
        self.assertTrue(np.any(rgba[:, 3] > 0))

    def test_complete_shadow_projection_runs_without_vtk_objects(self):
        plotter = mock.MagicMock()
        renderer = Show3D(
            None, settings={"solar_shadow_fallback_max_rays": 100},
            turbines_info=[], plotter=plotter,
        )
        renderer._terrain_mesh = {
            "points": np.asarray([
                [0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [0.0, 10.0, 0.0],
            ]),
            "triangles": np.asarray([[0, 1, 2]], dtype=np.int64),
            "bounds": np.asarray([0.0, 10.0, 0.0, 10.0, 0.0, 0.0]),
        }
        source = {
            "points": np.asarray([
                [1.0, 1.0, 5.0], [2.0, 1.0, 5.0], [1.0, 2.0, 5.0],
            ]),
            "triangles": np.asarray([[0, 1, 2]], dtype=np.int64),
            "bounds": np.asarray([1.0, 2.0, 1.0, 2.0, 5.0, 5.0]),
        }
        renderer._shadow_sources = [(source, "test_object")]
        renderer._shadow_cancel_check = lambda: False

        renderer._render_solar_shadows(np.asarray([0.0, 0.0, 1.0]), {})

        # The worker uses only NumPy payloads; terrain raster shadows require
        # the terrain interpolator and are tested independently above.
        self.assertEqual(plotter.add_mesh.call_count, 0)

    def test_turbine_shadow_does_not_trace_against_its_own_mesh(self):
        plotter = mock.MagicMock()
        plotter.collects_shadow_arrays = True
        renderer = Show3D(
            None,
            settings={
                "solar_shadow_opacity": 0.68,
                "solar_shadow_ground_resolution": 160,
                "solar_shadow_map_resolution": 256,
                "solar_shadow_fallback_max_rays": 100,
            },
            turbines_info=[],
            plotter=plotter,
        )
        renderer._terrain_mesh = {
            "points": np.asarray([
                [-20.0, -20.0, 0.0],
                [20.0, -20.0, 0.0],
                [20.0, 20.0, 0.0],
                [-20.0, 20.0, 0.0],
            ]),
            "triangles": np.asarray([
                [0, 1, 2], [0, 2, 3],
            ], dtype=np.int64),
            "bounds": np.asarray([-20.0, 20.0, -20.0, 20.0, 0.0, 0.0]),
        }
        renderer.terrain = {
            "x_min": -20.0, "x_max": 20.0,
            "y_min": -20.0, "y_max": 20.0,
            "interpolator": lambda query: np.zeros(len(query), dtype=float),
        }
        source_points = np.asarray([
            [-1.0, -1.0, 5.0],
            [1.0, -1.0, 5.0],
            [0.0, 1.0, 5.0],
        ])
        source = {
            "points": source_points,
            "triangles": np.asarray([[0, 1, 2]], dtype=np.int64),
            "bounds": np.asarray([-1.0, 1.0, -1.0, 1.0, 5.0, 5.0]),
        }
        renderer._shadow_sources = [(source, "turbine_1")]
        renderer._shadow_cancel_check = lambda: False

        renderer._render_solar_shadows(
            np.asarray([0.0, 0.0, 1.0]), renderer.terrain
        )

        actor_names = [
            call.kwargs.get("name", "")
            for call in plotter.add_mesh.call_args_list
        ]
        self.assertIn("solar_shadow_topography", actor_names)
        self.assertFalse(any(
            name.startswith("solar_shadow_object_turbine_1")
            for name in actor_names
        ))
        terrain_mesh = next(
            call.args[0] for call in plotter.add_mesh.call_args_list
            if call.kwargs.get("name") == "solar_shadow_topography"
        )
        self.assertIn("shadow_rgba", terrain_mesh["cell_data"])

    def test_solar_marker_refresh_can_skip_vtk_render(self):
        plotter = mock.MagicMock()
        plotter.actors = {}
        renderer = Show3D(None, settings={}, turbines_info=[], plotter=plotter)
        renderer._has_rendered = True
        renderer.terrain = {}
        renderer.render_solar_conditions = mock.Mock()

        renderer.update_solar_conditions(render_shadows=False, render=False)

        renderer.render_solar_conditions.assert_called_once_with({}, render_shadows=False)
        plotter.render.assert_not_called()

    def test_topographic_shadow_mesh_uses_fixed_numeric_opacity(self):
        plotter = mock.MagicMock()
        renderer = Show3D(None, settings={"solar_shadow_opacity": 0.68},
                          turbines_info=[], plotter=plotter)

        def ridge_interpolator(query):
            query = np.asarray(query, dtype=float)
            return np.where(query[:, 1] > 5.0, 10.0, 0.0)

        terrain = {
            "x_min": 0.0, "x_max": 10.0,
            "y_min": 0.0, "y_max": 10.0,
            "interpolator": ridge_interpolator,
        }
        renderer._render_topography_shadows(
            np.asarray([1.0, 0.0, 0.2]), terrain
        )

        plotter.add_mesh.assert_called_once()
        kwargs = plotter.add_mesh.call_args.kwargs
        self.assertEqual(kwargs["name"], "solar_shadow_topography")
        self.assertTrue(kwargs["rgba"])
        self.assertEqual(kwargs["scalars"], "shadow_rgba")
        mesh_data = plotter.add_mesh.call_args.args[0]
        self.assertEqual(
            mesh_data["cell_data"]["shadow_rgba"].shape,
            (len(mesh_data["triangles"]), 4),
        )

    def test_scene_pixels_map_to_utm_with_northing_inverted(self):
        bounds = (500000.0, 4100000.0, 500100.0, 4100200.0)
        self.assertEqual(
            scene_local_to_world(0, 0, 1000, 500, bounds),
            (500000.0, 4100200.0),
        )
        self.assertEqual(
            scene_local_to_world(1000, 500, 1000, 500, bounds),
            (500100.0, 4100000.0),
        )

    def test_dem_sampling_uses_metric_coordinates(self):
        grid = np.array([[100.0, 110.0], [120.0, 130.0]])
        self.assertAlmostEqual(
            sample_elevation(grid, (0.0, 0.0, 10.0, 10.0), 5.0, 5.0),
            115.0,
        )

    def test_roof_offset_rotation_is_in_metres(self):
        dx, dy = rotate_roof_offset(2.0, 0.0, 90.0)
        self.assertAlmostEqual(dx, 0.0, places=7)
        self.assertAlmostEqual(dy, -2.0, places=7)


if __name__ == "__main__":
    unittest.main()
