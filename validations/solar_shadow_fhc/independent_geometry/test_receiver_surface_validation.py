import unittest
from .receiver_surface_validation import RECEIVERS, SOLAR_ALTITUDES, evaluate_case, run_receiver_validation

class ReceiverSurfaceValidationTests(unittest.TestCase):
    def test_matrix_covers_four_receiver_types_and_two_sun_altitudes(self):
        rows=run_receiver_validation(reference_grid=21,production_grid=11)
        self.assertEqual(len(rows),8)
        self.assertEqual({r["receiver_type"] for r in rows},{"ground","roof_plane","wall","pv_module"})
        self.assertEqual({r["solar_altitude_deg"] for r in rows},set(SOLAR_ALTITUDES))

    def test_fractions_and_errors_are_bounded(self):
        for row in run_receiver_validation(reference_grid=21,production_grid=11):
            self.assertGreaterEqual(row["reference_shadow_fraction"],0.0)
            self.assertLessEqual(row["reference_shadow_fraction"],1.0)
            self.assertGreaterEqual(row["mahras_shadow_fraction"],0.0)
            self.assertLessEqual(row["mahras_shadow_fraction"],1.0)
            self.assertAlmostEqual(row["absolute_error"],abs(row["signed_error"]))

    def test_receiver_without_occluder_reference_is_unshadowed(self):
        from .receiver_surface_validation import _obstacle_for
        from solar.obstacle_shadow_geometry import panel_sample_points,panel_shadow_fraction
        from .obj_mesh_reference import mesh_shadow_fraction
        panel=dict(RECEIVERS[0]); panel["id"]="ground"
        self.assertEqual(mesh_shadow_fraction(panel,[],180,55,21),0.0)
        self.assertEqual(panel_shadow_fraction(panel,[],180,55,samples=panel_sample_points(panel,11)),0.0)

if __name__=="__main__": unittest.main()
