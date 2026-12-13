import unittest

import numpy as np
import pandas as pd

from solar.poa_models import MODEL_ORDER, calculate_poa_models


class ComprehensiveSolarModelTests(unittest.TestCase):
    def setUp(self):
        self.times = pd.date_range(
            "2026-03-20T00:00:00Z", periods=48, freq="h", tz="UTC"
        )
        # Physically plausible, non-negative hourly test profile.
        hour = self.times.hour.to_numpy()
        daylight = np.maximum(np.sin(np.pi * (hour - 6.0) / 12.0), 0.0)
        self.data = pd.DataFrame({
            "timestamp": self.times.astype(str),
            "ghi": 700.0 * daylight,
            "dni": 650.0 * daylight,
            "dhi": 100.0 * daylight,
            "temperature_c": np.full(48, 20.0),
        })

    def test_all_five_models_return_finite_nonnegative_poa(self):
        result = calculate_poa_models(
            self.data, 35.7, 51.4, 30.0, 180.0, 0.2
        )
        self.assertEqual(set(result["results"]), set(MODEL_ORDER))
        for model in MODEL_ORDER:
            poa = result["results"][model]["poa_w_m2"]
            self.assertTrue(np.all(np.isfinite(poa)))
            self.assertTrue(np.all(poa >= 0.0))
            self.assertGreaterEqual(result["results"][model]["poa_kwh_m2"], 0.0)

    def test_horizontal_surface_models_converge_to_horizontal_irradiance(self):
        result = calculate_poa_models(
            self.data, 35.7, 51.4, 0.0, 180.0, 0.2
        )
        reference = result["results"]["isotropic"]["poa_w_m2"]
        for model in ("isotropic", "hay_davies", "perez", "reindl"):
            np.testing.assert_allclose(
                result["results"][model]["poa_w_m2"], reference,
                rtol=1e-8, atol=1e-7,
            )

    def test_duplicate_timestamps_are_rejected(self):
        broken = self.data.copy()
        broken.loc[5, "timestamp"] = broken.loc[4, "timestamp"]
        with self.assertRaisesRegex(ValueError, "تکراری"):
            calculate_poa_models(broken, 35.7, 51.4, 30.0, 180.0)

    def test_irregular_time_steps_are_rejected(self):
        broken = self.data.copy()
        broken.loc[10:, "timestamp"] = (
            pd.to_datetime(broken.loc[10:, "timestamp"], utc=True)
            + pd.Timedelta(hours=1)
        ).astype(str)
        with self.assertRaisesRegex(ValueError, "فواصل زمانی"):
            calculate_poa_models(broken, 35.7, 51.4, 30.0, 180.0)


if __name__ == "__main__":
    unittest.main()
