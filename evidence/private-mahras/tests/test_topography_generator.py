import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import utils.topography_generator as topography

from utils.topography_generator import (
    _normalize_utm_rectangle,
    _site_geometry_id_for_dem,
)
from utils.site_reference import site_geometry_id


class DEMSiteGeometryIdentityTests(unittest.TestCase):
    def test_dem_identity_uses_original_boundary_not_axis_aligned_envelope(self):
        points = [
            (282340.0, 4168800.0),
            (282111.0, 4168881.0),
            (282133.0, 4169307.0),
            (282438.0, 4169201.0),
        ]
        expected = site_geometry_id(points, 39, "N")
        actual = _site_geometry_id_for_dem(points, 39, "S")
        self.assertEqual(actual, expected)

        envelope = _normalize_utm_rectangle(points)
        envelope_id = site_geometry_id(envelope, 39, "N")
        self.assertNotEqual(actual, envelope_id)


class NormalizeUTMRectangleTests(unittest.TestCase):
    def test_orders_shuffled_corners_into_one_canonical_rectangle(self):
        points = [
            [280977.967, 4256864.423],
            [280522.260, 4256480.432],
            [280522.260, 4256864.423],
            [280977.967, 4256480.432],
        ]

        actual = _normalize_utm_rectangle(points)
        expected = np.asarray([
            [280522.260, 4256480.432],
            [280977.967, 4256480.432],
            [280977.967, 4256864.423],
            [280522.260, 4256864.423],
        ])

        np.testing.assert_allclose(actual, expected)

    def test_rejects_duplicate_corners(self):
        points = [
            [10.0, 10.0],
            [20.0, 10.0],
            [20.0, 20.0],
            [10.0, 10.0],
        ]

        with self.assertRaisesRegex(ValueError, "متمایز"):
            _normalize_utm_rectangle(points)

    def test_rejects_zero_width_or_height(self):
        points = [
            [10.0, 10.0],
            [20.0, 10.0],
            [30.0, 10.0],
            [40.0, 10.0],
        ]

        with self.assertRaises(ValueError):
            _normalize_utm_rectangle(points)


class CopernicusDEMSourceTests(unittest.TestCase):
    def test_builds_public_glo30_tile_url_without_credentials(self):
        url = topography._copernicus_tile_url(37, 48)
        self.assertEqual(
            url,
            "https://copernicus-dem-30m.s3.amazonaws.com/"
            "Copernicus_DSM_COG_10_N37_00_E048_00_DEM/"
            "Copernicus_DSM_COG_10_N37_00_E048_00_DEM.tif",
        )
        self.assertNotIn("elevation.mahras.ir", url)
        self.assertNotIn("api_key", url)

    def test_builds_southern_and_western_tile_names(self):
        url = topography._copernicus_tile_url(-12, -71)
        self.assertIn("Copernicus_DSM_COG_10_S12_00_W071_00_DEM", url)

    def test_builds_glo90_tile_url(self):
        url = topography._copernicus_tile_url(38, 48, resolution_code=30)
        self.assertTrue(url.startswith(topography.COPERNICUS_DEM_90_BASE_URL))
        self.assertIn("Copernicus_DSM_COG_30_N38_00_E048_00_DEM", url)

    def test_rejects_unsupported_copernicus_resolution_code(self):
        with self.assertRaises(ValueError):
            topography._copernicus_tile_url(38, 48, resolution_code=20)

    def test_reads_primary_dem_ifd_when_tiff_exposes_overview_frames(self):
        class MultiFrameSingleBandTIFF:
            n_frames = 3
            tag_v2 = {}

            def __init__(self):
                self.seeked_to = None

            def seek(self, frame):
                self.seeked_to = frame

            def load(self):
                return None

            def __array__(self, dtype=None):
                return np.asarray([[101.0, 102.0], [103.0, 104.0]], dtype=dtype)

        image = MultiFrameSingleBandTIFF()
        with (
            patch.object(topography.Image, "open", return_value=image),
            patch.object(
                topography, "_epsg_from_geotiff",
                return_value=topography.CRS.from_epsg(4326),
            ),
            patch.object(
                topography, "_geotiff_transform",
                return_value=(
                    np.asarray([[1 / 3600, 0, 48], [0, -1 / 3600, 38], [0, 0, 1]], dtype=float),
                    np.eye(3),
                ),
            ),
        ):
            values, crs, _transform, nodata = topography._read_geotiff(b"fake-tiff")

        self.assertEqual(image.seeked_to, 0)
        self.assertEqual(values.shape, (2, 2))
        self.assertEqual(crs.to_epsg(), 4326)
        self.assertIsNone(nodata)

    def test_downloads_tile_from_public_source(self):
        response = SimpleNamespace(
            status_code=200,
            ok=True,
            reason="OK",
            headers={},
            iter_content=lambda chunk_size: iter([b"geotiff-bytes"]),
        )
        decoded = (
            np.ones((2, 2), dtype=np.float32),
            topography.CRS.from_epsg(4326),
            np.asarray([[1 / 3600, 0, 48], [0, -1 / 3600, 38], [0, 0, 1]], dtype=float),
            None,
        )
        with tempfile.TemporaryDirectory() as cache_dir:
            with (
                patch.object(topography, "data_path", return_value=cache_dir),
                patch.object(topography.requests, "get", return_value=response) as get,
                patch.object(topography, "_read_geotiff", return_value=decoded),
            ):
                result = topography._download_dem_tile(37, 48)

        self.assertEqual(result[0].shape, (2, 2))
        get.assert_called_once()
        self.assertTrue(get.call_args.args[0].startswith(topography.COPERNICUS_DEM_BASE_URL))
        self.assertEqual(get.call_args.kwargs["stream"], True)


if __name__ == "__main__":
    unittest.main()
