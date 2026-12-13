from __future__ import annotations

import unittest

from utils.site_reference import (
    make_site_payload,
    normalize_site_payload,
    resolve_utm_reference,
    site_geometry_id,
    validate_utm_boundary,
)


class SiteReferenceTests(unittest.TestCase):
    def setUp(self):
        self.points = [
            (282340.0, 4168800.0),
            (282111.0, 4168881.0),
            (282133.0, 4169307.0),
            (282438.0, 4169201.0),
        ]

    def test_explicit_hemisphere_is_not_confused_with_latitude_band(self):
        hemisphere, band = resolve_utm_reference(
            "S", hemisphere="N", latitude_band="S",
            coordinate_type="latitude_band",
        )
        self.assertEqual(hemisphere, "N")
        self.assertEqual(band, "S")

    def test_latitude_band_s_is_northern_hemisphere(self):
        hemisphere, band = resolve_utm_reference(
            "S", latitude_band="S", coordinate_type="latitude_band"
        )
        self.assertEqual(hemisphere, "N")
        self.assertEqual(band, "S")

    def test_legacy_n_is_unambiguous(self):
        hemisphere, _ = resolve_utm_reference("N")
        self.assertEqual(hemisphere, "N")

    def test_legacy_s_is_rejected_as_ambiguous(self):
        with self.assertRaisesRegex(ValueError, "بدون نوع مرجع"):
            resolve_utm_reference("S")

    def test_boundary_checks_zone_units_and_area(self):
        points, zone, area = validate_utm_boundary(self.points, 39)
        self.assertEqual(zone, 39)
        self.assertEqual(len(points), 4)
        self.assertGreater(area, 0)
        with self.assertRaises(ValueError):
            validate_utm_boundary([(1, 2), (3, 4), (5, 6)], 39)
        with self.assertRaises(ValueError):
            validate_utm_boundary(self.points, 61)

    def test_site_id_includes_geometry_not_only_center(self):
        other = list(self.points)
        other[0] = (other[0][0] + 5.0, other[0][1])
        self.assertNotEqual(
            site_geometry_id(self.points, 39, "N"),
            site_geometry_id(other, 39, "N"),
        )


    def test_site_payload_infers_band_from_coordinates_not_hemisphere(self):
        payload = make_site_payload(
            self.points, 39, hemisphere="N", coordinate_type="hemisphere"
        )
        self.assertEqual(payload["hemisphere"], "N")
        self.assertEqual(payload["latitude_band"], "S")
        self.assertEqual(payload["zone_letter"], "S")
        self.assertEqual(payload["coordinate_crs"], "EPSG:32639")

    def test_legacy_n_hemisphere_payload_normalizes_real_band(self):
        payload = normalize_site_payload({
            "points": self.points, "zone": 39, "zone_letter": "N"
        })
        self.assertEqual(payload["hemisphere"], "N")
        self.assertEqual(payload["latitude_band"], "S")

    def test_ambiguous_legacy_s_payload_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "بدون نوع مرجع"):
            normalize_site_payload({
                "points": self.points, "zone": 39, "zone_letter": "S"
            })


if __name__ == "__main__":
    unittest.main()
