from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from shapely.geometry import Polygon
from shapely import wkb

from validation.taser.real_geometry.mountain.discover_glacier_peak_tile import (
    _gpkg_blob_to_wkb,
    select_tile,
)


def gpkg_blob(geometry: Polygon) -> bytes:
    # GeoPackage binary header: magic, version 0, little-endian/no-envelope flags,
    # SRS id 26910; followed by ISO WKB.
    return b"GP" + bytes([0, 1]) + (26910).to_bytes(4, "little", signed=True) + wkb.dumps(geometry)


class GlacierPeakTileDiscoveryTests(unittest.TestCase):
    def make_gpkg(self, path: Path):
        connection = sqlite3.connect(path)
        connection.executescript(
            """
            CREATE TABLE gpkg_contents (
                table_name TEXT, data_type TEXT, identifier TEXT,
                description TEXT, last_change TEXT, min_x REAL, min_y REAL,
                max_x REAL, max_y REAL, srs_id INTEGER
            );
            CREATE TABLE gpkg_geometry_columns (
                table_name TEXT, column_name TEXT, geometry_type_name TEXT,
                srs_id INTEGER, z TINYINT, m TINYINT
            );
            CREATE TABLE gpkg_spatial_ref_sys (
                srs_name TEXT, srs_id INTEGER, organization TEXT,
                organization_coordsys_id INTEGER, definition TEXT, description TEXT
            );
            CREATE TABLE tile_index (
                fid INTEGER PRIMARY KEY,
                tile_name TEXT,
                url TEXT,
                geom BLOB
            );
            """
        )
        connection.execute(
            "INSERT INTO gpkg_contents(table_name,data_type,srs_id) VALUES('tile_index','features',26910)"
        )
        connection.execute(
            "INSERT INTO gpkg_geometry_columns VALUES('tile_index','geom','POLYGON',26910,0,0)"
        )
        connection.execute(
            "INSERT INTO gpkg_spatial_ref_sys VALUES('NAD83 / UTM zone 10N',26910,'EPSG',26910,'', '')"
        )
        # target (-121.113,48.112) is around (640454,5330471) in EPSG:26910.
        containing = Polygon([
            (640000, 5330000), (641000, 5330000),
            (641000, 5331000), (640000, 5331000),
            (640000, 5330000),
        ])
        nearby = Polygon([
            (641000, 5330000), (642000, 5330000),
            (642000, 5331000), (641000, 5331000),
            (641000, 5330000),
        ])
        connection.execute(
            "INSERT INTO tile_index(tile_name,url,geom) VALUES(?,?,?)",
            ("tile_containing", "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/tile_containing.copc.laz", gpkg_blob(containing)),
        )
        connection.execute(
            "INSERT INTO tile_index(tile_name,url,geom) VALUES(?,?,?)",
            ("tile_nearby", "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/tile_nearby.copc.laz", gpkg_blob(nearby)),
        )
        connection.commit()
        connection.close()

    def test_selected_processing_centre_is_tile_representative_point(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "index.gpkg"
            self.make_gpkg(path)
            tile = select_tile(path)
            self.assertTrue(tile["tile_contains_target"])
            self.assertEqual(
                tile["processing_center_wgs84"],
                tile["tile_representative_point_wgs84"],
            )
            self.assertEqual(len(tile["processing_center_wgs84"]), 2)
            self.assertTrue(all(isinstance(value, float) for value in tile["processing_center_wgs84"]))

    def test_selects_polygon_containing_glacier_peak_target(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "index.gpkg"
            self.make_gpkg(path)
            tile = select_tile(path)
            self.assertTrue(tile["tile_contains_target"])
            self.assertEqual(tile["filename"], "tile_containing.copc.laz")
            self.assertEqual(tile["tile_index_epsg"], 26910)

    def test_gpkg_geometry_header_is_removed_correctly(self):
        poly = Polygon([(0, 0), (1, 0), (1, 1), (0, 0)])
        raw = gpkg_blob(poly)
        parsed = wkb.loads(_gpkg_blob_to_wkb(raw))
        self.assertAlmostEqual(parsed.area, poly.area)

    def test_rejects_tiles_too_far_from_peak(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "index.gpkg"
            self.make_gpkg(path)
            with self.assertRaises(RuntimeError):
                select_tile(path, target_lonlat=(-120.80,48.30), max_distance_m=10.0)


if __name__ == "__main__":
    unittest.main()
