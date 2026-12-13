from __future__ import annotations

import unittest

from validation.taser.real_geometry.mountain.discover_mountain_tile import (
    publicize_ckan_resource_url,
    usgs_rockyweb_casecorrect_url,
    usgs_cloud_browse_mirror_url,
    _distance_m,
    _geometry_bbox,
    _point_in_geometry,
    _extract_laz_urls,
    select_laz_feature,
)


class MountainDiscoveryTests(unittest.TestCase):
    def test_publicizes_ckan_internal_localhost_url(self):
        value = "http://localhost:5003/dataset/id/resource/resource-id/download/a.json"
        self.assertEqual(
            publicize_ckan_resource_url(value),
            "https://wifire-data.sdsc.edu/dataset/id/resource/resource-id/download/a.json",
        )

    def test_normalizes_rockyweb_and_s3_case_sensitive_project_paths(self):
        original = (
            "https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/"
            "LPC/Projects/UT_WestEast_B22/UT_WestEast_3_B22/LAZ/sample.laz"
        )
        expected_rockyweb = (
            "https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/"
            "LPC/projects/UT_WestEast_B22/UT_WestEast_3_B22/LAZ/sample.laz"
        )
        self.assertEqual(usgs_rockyweb_casecorrect_url(original), expected_rockyweb)

    def test_normalizes_case_sensitive_usgs_lpc_projects_directory(self):
        rockyweb = (
            "https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/"
            "LPC/Projects/UT_WestEast_B22/UT_WestEast_3_B22/LAZ/sample.laz"
        )
        expected = (
            "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/"
            "LPC/projects/UT_WestEast_B22/UT_WestEast_3_B22/LAZ/sample.laz"
        )
        self.assertEqual(usgs_cloud_browse_mirror_url(rockyweb), expected)

    def test_rejects_non_wifire_or_insecure_external_url(self):
        with self.assertRaises(ValueError):
            publicize_ckan_resource_url("http://example.com/a.json")

    def test_distance_is_zero_for_identical_points(self):
        self.assertAlmostEqual(_distance_m((-110.0, 40.0), (-110.0, 40.0)), 0.0, places=8)

    def test_polygon_contains_target_and_bbox_is_correct(self):
        geometry = {
            "type": "Polygon",
            "coordinates": [[
                [-110.4, 40.7], [-110.3, 40.7], [-110.3, 40.8],
                [-110.4, 40.8], [-110.4, 40.7],
            ]],
        }
        self.assertTrue(_point_in_geometry((-110.35, 40.75), geometry))
        self.assertEqual(_geometry_bbox(geometry), (-110.4, 40.7, -110.3, 40.8))

    def test_holes_are_not_treated_as_covered_area(self):
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]],
                [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]],
            ],
        }
        self.assertTrue(_point_in_geometry((2, 2), geometry))
        self.assertFalse(_point_in_geometry((5, 5), geometry))

    def test_only_https_usgs_laz_links_are_extracted(self):
        props = {
            "download_url": "https://rockyweb.usgs.gov/data/tile_001.LAZ",
            "bad_http": "http://rockyweb.usgs.gov/data/nope.laz",
            "foreign": "https://example.com/data/nope.laz",
        }
        urls = _extract_laz_urls(props, "https://wifire-data.sdsc.edu/")
        self.assertEqual(urls, ["https://rockyweb.usgs.gov/data/tile_001.LAZ"])

    def test_selects_tile_containing_target_over_nearer_nonmatching_feature(self):
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"url": "https://rockyweb.usgs.gov/a.laz"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-110.38, 40.76], [-110.37, 40.76],
                            [-110.37, 40.77], [-110.38, 40.77], [-110.38, 40.76],
                        ]],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {"url": "https://rockyweb.usgs.gov/b.laz"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-110.40, 40.77], [-110.35, 40.77],
                            [-110.35, 40.80], [-110.40, 40.80], [-110.40, 40.77],
                        ]],
                    },
                },
            ],
        }
        result = select_laz_feature(
            geojson, target_lonlat=(-110.3728151, 40.7763818), max_distance_m=3000
        )
        self.assertEqual(result["selected_url"], "https://rockyweb.usgs.gov/b.laz")
        self.assertTrue(result["contains_target"])

    def test_rejects_remote_tile_far_from_target(self):
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"url": "https://rockyweb.usgs.gov/a.laz"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[0, 0], [0.01, 0], [0.01, 0.01], [0, 0.01], [0, 0]]],
                },
            }],
        }
        with self.assertRaises(RuntimeError):
            select_laz_feature(
                geojson, target_lonlat=(-110.3728, 40.7764), max_distance_m=3000
            )


if __name__ == "__main__":
    unittest.main()
