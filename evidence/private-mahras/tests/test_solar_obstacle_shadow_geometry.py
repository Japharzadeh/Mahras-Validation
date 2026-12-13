from __future__ import annotations

import unittest

import numpy as np

from solar.obstacle_shadow_geometry import (
    panel_sample_points,
    panel_shadow_fraction,
    panels_shadow_fractions,
    panel_surface_normal,
    true_to_grid_azimuth,
    build_obj_obstacle_triangles,
    normalize_panel_irradiance_integral,
    build_panel_obstacle_triangles, build_dem_obstacle_meshes,
    build_fixed_turbine_obstacle_triangles,
    _ray_intersects_triangle_mesh,
    _rays_intersect_triangle_mesh,
)


class SolarObstacleShadowGeometryTests(unittest.TestCase):
    def setUp(self):
        self.panel = {
            "id": "pv-1",
            "x": 500000.0,
            "y": 4100000.0,
            "z": 106.0,
            "width_m": 2.0,
            "depth_m": 2.0,
            "tilt": 0.0,
            "azimuth": 180.0,
        }

    def test_rooftop_chimney_partially_shades_panel_from_sunward_side(self):
        chimney = {
            "id": "chimney-1",
            "x": 500000.0,
            "y": 4100003.0,
            "z": 106.0,
            "width_m": 0.8,
            "depth_m": 0.8,
            "height_m": 3.0,
            "rotation_deg": 0.0,
        }
        fraction = panel_shadow_fraction(
            self.panel, [chimney], sun_azimuth_deg=0.0,
            sun_elevation_deg=30.0,
        )
        self.assertGreater(fraction, 0.0)
        self.assertLess(fraction, 1.0)

    def test_object_behind_panel_relative_to_sun_does_not_cast_shadow(self):
        obstacle = {
            "id": "object-behind",
            "x": 500000.0,
            "y": 4099997.0,
            "z": 106.0,
            "width_m": 2.0,
            "depth_m": 2.0,
            "height_m": 5.0,
        }
        fraction = panel_shadow_fraction(
            self.panel, [obstacle], sun_azimuth_deg=0.0,
            sun_elevation_deg=35.0,
        )
        self.assertEqual(fraction, 0.0)

    def test_roof_host_is_ignored_but_independent_rooftop_obstacle_is_not(self):
        panel = dict(self.panel, host_building_id="building-1")
        host = {
            "id": "building-1",
            "x": 500000.0,
            "y": 4100000.0,
            "z": 100.0,
            "width_m": 15.0,
            "depth_m": 15.0,
            "height_m": 6.0,
        }
        chimney = {
            "id": "chimney-1",
            "x": 500000.0,
            "y": 4100003.0,
            "z": 106.0,
            "width_m": 0.8,
            "depth_m": 0.8,
            "height_m": 3.0,
        }
        self.assertEqual(
            panel_shadow_fraction(
                panel, [host], sun_azimuth_deg=0.0, sun_elevation_deg=30.0
            ),
            0.0,
        )
        self.assertGreater(
            panel_shadow_fraction(
                panel, [host, chimney], sun_azimuth_deg=0.0,
                sun_elevation_deg=30.0,
            ),
            0.0,
        )

    def test_rotated_obstacle_uses_its_oriented_footprint(self):
        panel = dict(self.panel, x=0.0, y=0.0, z=5.0)
        # Long axis is rotated 90 degrees; the obstacle spans east/west.
        obstacle = {
            "id": "rotated-wall",
            "x": 0.0,
            "y": 3.0,
            "z": 5.0,
            "width_m": 4.0,
            "depth_m": 0.4,
            "height_m": 4.0,
            "rotation_deg": 90.0,
        }
        fraction = panel_shadow_fraction(
            panel, [obstacle], sun_azimuth_deg=0.0,
            sun_elevation_deg=25.0,
        )
        self.assertGreater(fraction, 0.0)

    def test_panel_samples_follow_tilted_panel_plane(self):
        panel = dict(self.panel, tilt=30.0, azimuth=180.0)
        points = panel_sample_points(panel, grid_size=3)
        self.assertEqual(points.shape, (9, 3))
        self.assertGreater(float(np.ptp(points[:, 2])), 0.0)

    def test_roof_anchor_places_panel_samples_half_depth_up_the_tilt(self):
        panel = dict(self.panel, tilt=30.0, azimuth=180.0, roof_anchor=True)
        points = panel_sample_points(panel, grid_size=3)
        center = points.mean(axis=0)
        # RooftopPVDialog stores the lower edge as roof_point and translates
        # the panel mesh along the roof normal by half-depth*sin(tilt).
        self.assertAlmostEqual(center[2] - panel["z"], 0.5, places=6)
        self.assertAlmostEqual(center[1] - panel["y"], 0.0, places=6)
        # At azimuth 180 degrees the rendered panel's depth axis extends
        # toward negative northing in the building-local transform.
        self.assertLess(float(points[:, 1].min()), panel["y"])

    def test_rooftop_panel_normal_matches_rendered_panel_orientation(self):
        panel = dict(self.panel, tilt=30.0, azimuth=180.0, roof_anchor=True)
        normal = panel_surface_normal(panel)
        self.assertAlmostEqual(float(normal[0]), 0.0, places=6)
        self.assertAlmostEqual(float(normal[1]), 0.5, places=6)
        self.assertAlmostEqual(float(normal[2]), np.sqrt(3.0) / 2.0, places=6)

    def test_roof_normal_is_rotated_with_building_local_frame(self):
        panel = dict(
            self.panel,
            tilt=0.0,
            roof_anchor=True,
            roof_normal=[0.0, 0.6, 0.8],
        )
        normal = panel_surface_normal(panel)
        # A 90-degree panel azimuth rotates the tangent basis, but a level
        # panel (tilt=0) remains parallel to the sloped roof normal.
        np.testing.assert_allclose(normal, [0.0, 0.6, 0.8], atol=1e-8)

    def test_rooftop_panel_basis_rotates_with_parent_building(self):
        panel = dict(
            self.panel,
            x=0.0,
            y=0.0,
            z=5.0,
            tilt=30.0,
            azimuth=0.0,
            roof_anchor=True,
            roof_normal=[0.0, 0.0, 1.0],
            roof_tangent_x=[0.0, -1.0, 0.0],
        )
        normal = panel_surface_normal(panel)
        np.testing.assert_allclose(
            normal,
            [-0.5, 0.0, np.sqrt(3.0) / 2.0],
            atol=1e-8,
        )
        samples = panel_sample_points(panel, grid_size=3)
        self.assertGreater(float(np.ptp(samples[:, 1])), 0.0)
        self.assertGreater(float(np.ptp(samples[:, 0])), 0.0)
        self.assertAlmostEqual(float(np.mean(samples[:, 0])), 0.0, places=8)

    def test_true_solar_azimuth_is_corrected_to_utm_grid_north(self):
        # Zone 39 has a 51-degree central meridian. At 48 degrees east and
        # 37 degrees north, grid convergence is non-zero.
        corrected = true_to_grid_azimuth(180.0, 37.0, 48.0, 39)
        self.assertNotAlmostEqual(corrected, 180.0, places=4)
        self.assertAlmostEqual(
            true_to_grid_azimuth(180.0, 37.0, 51.0, 39),
            180.0,
            places=8,
        )
        self.assertEqual(
            true_to_grid_azimuth(180.0, 37.0, 48.0, None),
            180.0,
        )

    def test_exact_obj_triangle_mesh_casts_a_partial_chimney_shadow(self):
        panel = dict(self.panel, x=0.0, y=0.0, z=5.0)
        # A narrow vertical OBJ-like surface at the sunward side of the panel.
        triangles = np.asarray([
            [[-0.4, 3.0, 5.0], [0.4, 3.0, 5.0], [0.4, 3.0, 8.0]],
            [[-0.4, 3.0, 5.0], [0.4, 3.0, 8.0], [-0.4, 3.0, 8.0]],
        ], dtype=float)
        obstacle = {
            "id": "mesh-chimney",
            "mesh_triangles": triangles,
            "mesh_bounds": (-0.4, 3.0, 5.0, 0.4, 3.0, 8.0),
        }
        fraction = panel_shadow_fraction(
            panel, [obstacle], sun_azimuth_deg=0.0,
            sun_elevation_deg=30.0,
        )
        self.assertGreater(fraction, 0.0)
        self.assertLess(fraction, 1.0)

    def test_host_building_roof_surface_behind_panel_does_not_self_shadow(self):
        panel = dict(self.panel, x=0.0, y=0.0, z=5.0, host_building_id="building-1")
        roof_triangles = np.asarray([
            [[-2.0, -2.0, 5.0], [2.0, -2.0, 5.0], [2.0, 2.0, 5.0]],
            [[-2.0, -2.0, 5.0], [2.0, 2.0, 5.0], [-2.0, 2.0, 5.0]],
        ], dtype=float)
        building = {
            "id": "building-1",
            "mesh_triangles": roof_triangles,
            "mesh_bounds": (-2.0, -2.0, 5.0, 2.0, 2.0, 5.0),
        }
        self.assertEqual(
            panel_shadow_fraction(
                panel, [building], sun_azimuth_deg=0.0,
                sun_elevation_deg=90.0,
            ),
            0.0,
        )

    def test_integrated_rooftop_chimney_mesh_can_shadow_its_host_panels(self):
        panel = dict(self.panel, x=0.0, y=0.0, z=5.0, host_building_id="building-1")
        triangles = np.asarray([
            [[-0.4, 3.0, 5.0], [0.4, 3.0, 5.0], [0.4, 3.0, 8.0]],
            [[-0.4, 3.0, 5.0], [0.4, 3.0, 8.0], [-0.4, 3.0, 8.0]],
        ], dtype=float)
        integrated_building = {
            "id": "building-1",
            "name": "ساختمان با دودکش",
            "mesh_triangles": triangles,
            "mesh_bounds": (-0.4, 3.0, 5.0, 0.4, 3.0, 8.0),
        }
        fraction = panel_shadow_fraction(
            panel, [integrated_building], sun_azimuth_deg=0.0,
            sun_elevation_deg=30.0,
        )
        self.assertGreater(fraction, 0.0)
        self.assertLess(fraction, 1.0)

    def test_obj_builder_centres_scales_rotates_and_drapes_mesh(self):
        obj = b"""v -1 -0.5 0
v 1 -0.5 0
v 1 0.5 0
v -1 0.5 0
v -1 -0.5 1
v 1 -0.5 1
v 1 0.5 1
v -1 0.5 1
f 1 2 3 4
f 5 8 7 6
f 1 5 6 2
f 2 6 7 3
f 3 7 8 4
f 5 1 4 8
"""
        triangles = build_obj_obstacle_triangles(
            obj,
            width_m=2.0,
            depth_m=1.0,
            height_m=3.0,
            x=500000.0,
            y=4100000.0,
            base_z=106.0,
            ground_z=100.0,
            rotation_deg=90.0,
            ground_grid=np.full((3, 3), 100.0),
            ground_bounds=(499999.0, 4099999.0, 500001.0, 4100001.0),
        )
        self.assertIsNotNone(triangles)
        self.assertEqual(triangles.shape, (12, 3, 3))
        all_points = triangles.reshape(-1, 3)
        self.assertAlmostEqual(float(all_points[:, 0].min()), 499999.5, places=6)
        self.assertAlmostEqual(float(all_points[:, 0].max()), 500000.5, places=6)
        self.assertAlmostEqual(float(all_points[:, 1].min()), 4099999.0, places=6)
        self.assertAlmostEqual(float(all_points[:, 1].max()), 4100001.0, places=6)
        self.assertAlmostEqual(float(all_points[:, 2].min()), 106.03, places=6)
        self.assertAlmostEqual(float(all_points[:, 2].max()), 109.03, places=6)

    def test_invalid_obj_returns_none_for_prism_fallback(self):
        self.assertIsNone(build_obj_obstacle_triangles(
            b"this is not an OBJ mesh",
            width_m=2.0, depth_m=1.0, height_m=2.0,
            x=0.0, y=0.0, base_z=5.0, ground_z=0.0,
        ))

    def test_poa_irradiance_is_independent_of_module_count(self):
        one_panel = normalize_panel_irradiance_integral(
            area_weighted_irradiance_sum=1200.0,
            total_installed_panel_area_m2=12.0,
        )
        two_identical_panels = normalize_panel_irradiance_integral(
            area_weighted_irradiance_sum=2400.0,
            total_installed_panel_area_m2=24.0,
        )
        self.assertAlmostEqual(one_panel, 100.0)
        self.assertAlmostEqual(two_identical_panels, one_panel)

    def test_poa_normalization_is_weighted_by_physical_module_area(self):
        # 1 m² module receives 100 Wh/m²; 3 m² module receives 200 Wh/m².
        normalized = normalize_panel_irradiance_integral(
            area_weighted_irradiance_sum=100.0 * 1.0 + 200.0 * 3.0,
            total_installed_panel_area_m2=4.0,
        )
        self.assertAlmostEqual(normalized, 175.0)

    def test_batched_obj_ray_tracing_matches_individual_ray_results(self):
        triangles = np.asarray([
            [[-1.0, -1.0, 5.0], [1.0, -1.0, 5.0], [1.0, 1.0, 5.0]],
            [[-1.0, -1.0, 5.0], [1.0, 1.0, 5.0], [-1.0, 1.0, 5.0]],
        ], dtype=float)
        origins = np.asarray([
            [0.0, 0.0, 0.0],
            [0.75, 0.75, 0.0],
            [2.0, 0.0, 0.0],
            [0.0, 0.0, 6.0],
        ], dtype=float)
        direction = np.asarray([0.0, 0.0, 1.0])
        max_projection = np.max(
            np.einsum("ijk,k->ij", triangles, direction), axis=1
        )
        sample_projection = origins @ direction
        batched = _rays_intersect_triangle_mesh(
            origins,
            direction,
            triangles,
            triangle_max_projection=max_projection,
            sample_projection=sample_projection,
        )
        individual = np.asarray([
            _ray_intersects_triangle_mesh(origin, direction, triangles)
            for origin in origins
        ])
        np.testing.assert_array_equal(batched, individual)
        np.testing.assert_array_equal(batched, [True, True, False, False])

    def test_night_has_no_direct_shadow_fraction(self):
        obstacle = {
            "id": "chimney",
            "x": 500000.0,
            "y": 4100003.0,
            "z": 106.0,
            "width_m": 1.0,
            "depth_m": 1.0,
            "height_m": 4.0,
        }
        self.assertEqual(
            panel_shadow_fraction(
                self.panel, [obstacle], sun_azimuth_deg=0.0,
                sun_elevation_deg=-2.0,
            ),
            0.0,
        )


    def test_batched_100_panel_shadow_fractions_match_individual_results(self):
        panels = [
            dict(
                self.panel,
                id=f"pv-{index}",
                x=500000.0 + (index % 10) * 0.7,
                y=4100000.0 + (index // 10) * 0.7,
                host_building_id="building-1" if index % 3 == 0 else None,
            )
            for index in range(100)
        ]
        triangles = np.asarray([
            [[499999.0, 4100002.0, 106.0],
             [500008.0, 4100002.0, 106.0],
             [500008.0, 4100002.0, 112.0]],
            [[499999.0, 4100002.0, 106.0],
             [500008.0, 4100002.0, 112.0],
             [499999.0, 4100002.0, 112.0]],
        ], dtype=float)
        mesh = {
            "id": "building-1",
            "mesh_triangles": triangles,
            "mesh_bounds": (499999.0, 4100002.0, 106.0,
                            500008.0, 4100002.0, 112.0),
        }
        prism = {
            "id": "nearby-wall",
            "x": 500003.0, "y": 4100004.0, "z": 106.0,
            "width_m": 5.0, "depth_m": 0.5, "height_m": 4.0,
            "rotation_deg": 0.0,
        }
        obstacles = [mesh, prism]
        samples = [panel_sample_points(panel, grid_size=5) for panel in panels]
        batched = panels_shadow_fractions(
            panels, obstacles, sun_azimuth_deg=0.0,
            sun_elevation_deg=30.0, samples_list=samples,
        )
        individual = [
            panel_shadow_fraction(
                panel, obstacles, sun_azimuth_deg=0.0,
                sun_elevation_deg=30.0, samples=panel_samples,
            )
            for panel, panel_samples in zip(panels, samples)
        ]
        self.assertEqual(len(batched), 100)
        np.testing.assert_allclose(batched, individual, rtol=0.0, atol=1e-12)


    def test_panel_surface_mesh_matches_panel_corners_and_is_two_triangles(self):
        panel = dict(self.panel, tilt=25.0, azimuth=180.0)
        triangles = build_panel_obstacle_triangles(panel)
        self.assertEqual(triangles.shape, (2, 3, 3))
        unique_corners = np.unique(triangles.reshape(-1, 3), axis=0)
        np.testing.assert_allclose(
            np.sort(unique_corners, axis=0),
            np.sort(panel_sample_points(panel, grid_size=2), axis=0),
            atol=1e-10,
        )

    def test_dem_mesh_tiles_preserve_a_rising_terrain_surface(self):
        grid = np.asarray([
            [100.0, 101.0, 102.0],
            [101.0, 102.0, 103.0],
            [102.0, 103.0, 104.0],
        ])
        meshes = build_dem_obstacle_meshes(
            grid, (0.0, 0.0, 20.0, 20.0), tile_cells=1,
        )
        self.assertEqual(len(meshes), 4)
        self.assertTrue(all(mesh["mesh_triangles"].shape == (2, 3, 3) for mesh in meshes))
        all_z = np.concatenate([m["mesh_triangles"][:, :, 2].ravel() for m in meshes])
        self.assertEqual(float(all_z.min()), 100.0)
        self.assertEqual(float(all_z.max()), 104.0)

    def test_dem_mesh_skips_cells_with_missing_elevation(self):
        grid = np.asarray([[1.0, np.nan], [2.0, 3.0]])
        self.assertEqual(
            build_dem_obstacle_meshes(grid, (0.0, 0.0, 1.0, 1.0)),
            [],
        )

    def test_fixed_turbine_mesh_is_static_and_contains_tower_and_rotor_blades(self):
        mesh = build_fixed_turbine_obstacle_triangles(
            x=0.0, y=0.0, ground_z=100.0,
            hub_height_m=30.0, blade_length_m=20.0, yaw_deg=15.0,
        )
        self.assertEqual(mesh.shape[1:], (3, 3))
        self.assertGreater(len(mesh), 30)
        self.assertAlmostEqual(float(mesh[:, :, 2].min()), 100.0, places=6)
        self.assertGreaterEqual(float(mesh[:, :, 2].max()), 150.0)


    def test_panel_meshes_cast_shadows_between_distinct_modules_only(self):
        receiver = dict(self.panel, id="receiver", x=0.0, y=0.0, z=5.0,
                        width_m=2.0, depth_m=2.0, tilt=0.0)
        occluder = dict(self.panel, id="occluder", x=0.0, y=2.5, z=6.443375672974064,
                        width_m=2.0, depth_m=2.0, tilt=0.0)
        mesh = build_panel_obstacle_triangles(occluder)
        obstacle = {
            "id": "panel-surface-occluder",
            "exclude_panel_id": "occluder",
            "mesh_triangles": mesh,
            "mesh_bounds": (
                float(mesh[:, :, 0].min()), float(mesh[:, :, 1].min()),
                float(mesh[:, :, 2].min()), float(mesh[:, :, 0].max()),
                float(mesh[:, :, 1].max()), float(mesh[:, :, 2].max()),
            ),
        }
        samples = [
            panel_sample_points(receiver, grid_size=5),
            panel_sample_points(occluder, grid_size=5),
        ]
        fractions = panels_shadow_fractions(
            [receiver, occluder], [obstacle],
            sun_azimuth_deg=0.0, sun_elevation_deg=30.0,
            samples_list=samples,
        )
        self.assertGreater(fractions[0], 0.0)
        self.assertEqual(fractions[1], 0.0)

    def test_dem_terrain_surface_can_block_direct_sun(self):
        panel = dict(self.panel, id="ground-panel", x=0.0, y=0.0, z=5.0,
                     width_m=2.0, depth_m=2.0, tilt=0.0)
        terrain = build_dem_obstacle_meshes(
            np.asarray([[0.0, 0.0, 0.0], [4.0, 4.0, 4.0], [8.0, 8.0, 8.0]]),
            (-2.0, 0.0, 2.0, 4.0),
            tile_cells=2,
        )
        fraction = panel_shadow_fraction(
            panel, terrain, sun_azimuth_deg=0.0, sun_elevation_deg=30.0,
        )
        self.assertGreater(fraction, 0.0)


    def test_fixed_turbine_mesh_casts_shadow_without_rotational_input(self):
        panel = dict(self.panel, id="receiver", x=0.0, y=0.0, z=5.0,
                     width_m=2.0, depth_m=2.0, tilt=0.0)
        turbine_mesh = build_fixed_turbine_obstacle_triangles(
            x=0.0, y=3.0, ground_z=5.0,
            hub_height_m=8.0, blade_length_m=4.0, yaw_deg=0.0,
        )
        bounds = (
            float(turbine_mesh[:, :, 0].min()),
            float(turbine_mesh[:, :, 1].min()),
            float(turbine_mesh[:, :, 2].min()),
            float(turbine_mesh[:, :, 0].max()),
            float(turbine_mesh[:, :, 1].max()),
            float(turbine_mesh[:, :, 2].max()),
        )
        fraction = panel_shadow_fraction(
            panel, [{"id": "fixed-turbine", "mesh_triangles": turbine_mesh,
                     "mesh_bounds": bounds}],
            sun_azimuth_deg=0.0, sun_elevation_deg=30.0,
        )
        self.assertGreater(fraction, 0.0)


if __name__ == "__main__":
    unittest.main()
