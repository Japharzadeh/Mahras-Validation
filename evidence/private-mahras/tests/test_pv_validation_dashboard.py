import csv
import json
import tempfile
import unittest
from pathlib import Path

from validations.build_dashboard import build_dashboard


class PVDashboardTests(unittest.TestCase):
    def test_dashboard_uses_validation_outputs_and_discloses_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "hourly_poa_summary.json").write_text(json.dumps({
                "hours": 2,
                "annual_bias_percent": -0.55,
                "hourly_mae_w_m2": 65.1,
                "hourly_rmse_w_m2": 143.6,
                "hourly_correlation": 0.9,
                "metadata": {
                    "common_year": 2023,
                    "site": {"latitude": 37.64, "longitude": 48.53},
                    "requested_orientation": {
                        "tilt_deg": 32,
                        "azimuth_from_north_deg": 190
                    }
                },
                "open_meteo_internal_poa_vs_gti": {
                    "annual_bias_percent": -0.4
                }
            }), encoding="utf-8")
            self._write_csv(root / "monthly_poa_bias.csv", [
                {"month": "2023-01", "internal": 10, "pvgis": 9, "bias_percent": 11.1}
            ])
            self._write_csv(root / "time_lag_sensitivity.csv", [
                {"lag_hours": 0, "mae": 2, "rmse": 3}
            ])
            self._write_csv(root / "open_meteo_hourly_poa_comparison.csv", [
                {
                    "timestamp_utc": "2023-01-01T00:00",
                    "internal_isotropic_poa_w_m2": 10,
                    "open_meteo_gti_w_m2": 11,
                    "internal_minus_gti_w_m2": -1
                },
                {
                    "timestamp_utc": "2023-01-01T01:00",
                    "internal_isotropic_poa_w_m2": 20,
                    "open_meteo_gti_w_m2": 18,
                    "internal_minus_gti_w_m2": 2
                }
            ])
            output = build_dashboard(root)
            html = output.read_text(encoding="utf-8")
            self.assertIn('id="monthly"', html)
            self.assertIn('id="timeseries"', html)
            self.assertIn('id="scatter"', html)
            self.assertIn('id="residual"', html)
            self.assertIn("اعتبارسنجی میدانی", html)
            self.assertIn("plotly-2.35.2.min.js", html)
            self.assertTrue(output.exists())

    @staticmethod
    def _write_csv(path, rows):
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    unittest.main()
