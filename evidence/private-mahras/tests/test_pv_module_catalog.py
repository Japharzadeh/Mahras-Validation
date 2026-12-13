import sqlite3
import tempfile
import unittest
from pathlib import Path

from solar.pv_module_catalog import ensure_pv_module_catalog, _module_record


class PVModuleCatalogTests(unittest.TestCase):
    def test_module_record_maps_stc_values_and_temperature_coefficients(self):
        record = _module_record({
            "Manufacturer": "Example Solar",
            "Model": "EX-400",
            "Technology": "Mono-c-Si",
            "STC": "400",
            "A_c": "1.95",
            "I_sc_ref": "10.5",
            "V_oc_ref": "48.0",
            "I_mp_ref": "9.8",
            "V_mp_ref": "40.8",
            "alpha_sc": "0.00525",
            "beta_oc": "-0.12",
            "gamma_r": "-0.40",
            "T_NOCT": "45",
            "Length": "1.75",
            "Width": "1.11",
            "N_s": "72",
        })
        self.assertEqual(record["manufacturer"], "Example Solar")
        self.assertEqual(record["model"], "EX-400")
        self.assertAlmostEqual(record["pmax_stc_w"], 400)
        self.assertAlmostEqual(record["efficiency_stc_pct"], 400 / 1.95 / 1000 * 100)
        self.assertAlmostEqual(record["alpha_isc_pct_per_c"], 0.00525 / 10.5 * 100)
        self.assertAlmostEqual(record["beta_voc_pct_per_c"], -0.12 / 48 * 100)
        self.assertAlmostEqual(record["length_mm"], 1750)
        self.assertAlmostEqual(record["width_mm"], 1110)
        self.assertIsNone(record.get("weight_kg"))

    def test_schema_initializes_existing_database_without_destroying_other_tables(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "database.db"
            with sqlite3.connect(path) as connection:
                connection.execute("CREATE TABLE turbines (id INTEGER PRIMARY KEY, name TEXT)")
                connection.execute("INSERT INTO turbines (name) VALUES ('existing turbine')")
            count = ensure_pv_module_catalog(path, download_if_needed=False)
            self.assertEqual(count, 0)
            with sqlite3.connect(path) as connection:
                self.assertEqual(
                    connection.execute("SELECT name FROM turbines").fetchone()[0],
                    "existing turbine",
                )
                columns = {row[1] for row in connection.execute("PRAGMA table_info(pv_modules)")}
                self.assertIn("pmax_stc_w", columns)
                self.assertIn("source_record_json", columns)


if __name__ == "__main__":
    unittest.main()
