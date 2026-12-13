import unittest
from datetime import datetime, timedelta, timezone

from solar.pv_system_design import (
    PVDesignRequest,
    design_pv_system,
    optimize_orientation,
    pack_rooftop_rectangle,
    validate_string_configuration,
)


def sample_weather(hours=72):
    start = datetime(2025, 6, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(hours):
        stamp = start + timedelta(hours=index)
        daylight = 6 <= stamp.hour <= 18
        rows.append({
            "timestamp": stamp.isoformat(),
            "shortwave_radiation": 600.0 if daylight else 0.0,
            "direct_normal_irradiance": 700.0 if daylight else 0.0,
            "diffuse_radiation": 100.0 if daylight else 0.0,
            "temperature_2m": 22.0,
        })
    return rows


class PVSystemDesignTests(unittest.TestCase):
    def test_roof_packing_respects_setbacks_and_panel_dimensions(self):
        result = pack_rooftop_rectangle(
            12.0, 18.0, 1.1, 2.2, setback_m=1.0, row_gap_m=0.1,
            orientation="best",
        )
        self.assertGreater(result["count"], 0)
        for point in result["panel_positions"]:
            self.assertGreaterEqual(point["x"], 1.0)
            self.assertLessEqual(point["x"], 11.0)
            self.assertGreaterEqual(point["y"], 1.0)
            self.assertLessEqual(point["y"], 17.0)

    def test_roof_packing_rejects_impossible_setbacks(self):
        with self.assertRaises(ValueError):
            pack_rooftop_rectangle(2.0, 2.0, 1.1, 2.2, setback_m=1.1)

    def test_orientation_search_returns_documented_convention(self):
        result = optimize_orientation(
            sample_weather(), 35.0, 51.0, objective="annual",
        )
        self.assertGreaterEqual(result["tilt_deg"], 0)
        self.assertLessEqual(result["tilt_deg"], 80)
        self.assertGreaterEqual(result["azimuth_deg"], 90)
        self.assertLessEqual(result["azimuth_deg"], 270)
        self.assertEqual(result["weather_quality"]["record_count"], 72)

    def test_design_reports_roof_capacity_shortfall(self):
        module = {
            "manufacturer": "Test", "model": "M-500", "pmax_stc_w": 500,
            "width_mm": 1100, "length_mm": 2200,
        }
        request = PVDesignRequest(
            project_type="rooftop", latitude=35.0, longitude=51.0,
            target_power_kwp=10.0, module=module,
            weather_records=sample_weather(), roof_width_m=5.0,
            roof_length_m=6.0, roof_setback_m=0.5,
        )
        result = design_pv_system(request)
        self.assertEqual(result["module_count"], 20)
        self.assertLess(result["layout"]["placed_module_count"], 20)
        self.assertGreater(result["layout"]["capacity_shortfall_modules"], 0)

    def test_ground_design_requires_site_matched_dem_and_boundary(self):
        module = {
            "manufacturer": "Test", "model": "M-500", "pmax_stc_w": 500,
            "width_mm": 1100, "length_mm": 2200,
        }
        request = PVDesignRequest(
            project_type="ground", latitude=35.0, longitude=51.0,
            target_power_kwp=10.0, module=module,
            weather_records=sample_weather(),
        )
        with self.assertRaisesRegex(ValueError, "DEM"):
            design_pv_system(request)

    def test_string_design_does_not_guess_missing_datasheet_coefficients(self):
        result = validate_string_configuration(
            {"voc_stc_v": 50, "vmp_stc_v": 42, "isc_stc_a": 13, "imp_stc_a": 12},
            {"max_dc_voltage_v": 1000, "mppt_min_voltage_v": 200,
             "mppt_max_voltage_v": 850, "max_input_current_a": 30},
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["status"], "incomplete_datasheet")
        self.assertIn("beta_voc_pct_per_c", result["missing_parameters"])

    def test_string_design_checks_cold_voc_and_hot_mppt(self):
        module = {
            "pmax_stc_w": 500, "voc_stc_v": 50, "vmp_stc_v": 42,
            "isc_stc_a": 13, "imp_stc_a": 12,
            "beta_voc_pct_per_c": -0.28, "gamma_pmax_pct_per_c": -0.35,
        }
        inverter = {
            "max_dc_voltage_v": 1000, "mppt_min_voltage_v": 200,
            "mppt_max_voltage_v": 850, "max_input_current_a": 30,
        }
        result = validate_string_configuration(module, inverter)
        self.assertTrue(result["valid"])
        self.assertGreaterEqual(result["maximum_modules_per_string"],
                                result["minimum_modules_per_string"])
        self.assertGreater(result["voc_at_min_cell_temperature_v"], 50)


if __name__ == "__main__":
    unittest.main()
