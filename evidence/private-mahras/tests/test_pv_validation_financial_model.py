from __future__ import annotations

import ast
import math
import unittest
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
ECONOMICS_SOURCE = ROOT / "solar" / "rooftop_pv_economics.py"


def load_production_economic_functions():
    """Load the exact pure economic functions from production source without importing Qt."""
    tree = ast.parse(ECONOMICS_SOURCE.read_text(encoding="utf-8"))
    wanted_functions = {"_irr", "_validate_economic_inputs", "_economic_model"}
    selected = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "ECONOMIC_DEFAULTS"
            for target in node.targets
        ):
            selected.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            selected.append(node)
    found = {
        node.name for node in selected if isinstance(node, ast.FunctionDef)
    }
    if found != wanted_functions or not any(
        isinstance(node, ast.Assign) for node in selected
    ):
        raise AssertionError("Production economic functions/defaults could not be located.")
    namespace = {"math": math, "np": np, "Any": Any}
    module = ast.Module(body=selected, type_ignores=[])
    exec(compile(module, str(ECONOMICS_SOURCE), "exec"), namespace)
    return namespace


CORE = load_production_economic_functions()
ECONOMIC_DEFAULTS = CORE["ECONOMIC_DEFAULTS"]
economic_model = CORE["_economic_model"]


def reference_npv(rate: float, cashflows: list[float]) -> float:
    return sum(value / ((1.0 + rate) ** year) for year, value in enumerate(cashflows))


def reference_irr(cashflows: list[float]) -> float:
    low, high = -0.99, 5.0
    f_low, f_high = reference_npv(low, cashflows), reference_npv(high, cashflows)
    if f_low * f_high > 0:
        raise AssertionError("Reference IRR is not bracketed.")
    for _ in range(240):
        mid = (low + high) / 2.0
        f_mid = reference_npv(mid, cashflows)
        if f_low * f_mid <= 0:
            high = mid
        else:
            low, f_low = mid, f_mid
    return (low + high) / 2.0


def sample_settings() -> dict[str, float]:
    settings = dict(ECONOMIC_DEFAULTS)
    settings.update({
        "sale_tariff_toman_kwh": 5854.0,
        "self_consumed_tariff_toman_kwh": 1442.0,
        "self_consumption_percent": 30.0,
        "panel_cost_toman": 16_000_000.0,
        "inverter_cost_toman_per_kw": 10_000_000.0,
        "structure_cost_toman_per_panel": 2_000_000.0,
        "installation_cost_toman_per_kw": 2_000_000.0,
        "bos_cost_toman_per_kw": 10_000_000.0,
        "engineering_percent": 3.0,
        "contingency_percent": 5.0,
        "annual_om_percent": 1.5,
        "annual_insurance_percent": 0.0,
        "opex_escalation_percent": 5.0,
        "tariff_escalation_percent": 0.0,
        "degradation_percent": 0.5,
        "discount_rate_percent": 10.0,
        "project_life_years": 25,
        "inverter_replacement_year": 12,
        "inverter_replacement_cost_toman_per_kw": 10_000_000.0,
        "system_losses_percent": 20.0,
    })
    return settings


class RooftopPVEconomicModelTests(unittest.TestCase):
    def setUp(self):
        self.energy_kwh = 41700.5
        self.capacity_kwp = 29.75
        self.panel_count = 70
        self.settings = sample_settings()
        self.result = economic_model(
            self.energy_kwh, self.capacity_kwp, self.panel_count, self.settings
        )

    def test_capacity_and_capex_reconcile_with_report(self):
        self.assertAlmostEqual(self.panel_count * 425.0 / 1000.0, self.capacity_kwp, places=9)
        self.assertAlmostEqual(self.result["direct_capex_toman"], 1_914_500_000.0, places=5)
        self.assertAlmostEqual(self.result["engineering_capex_toman"], 57_435_000.0, places=5)
        self.assertAlmostEqual(self.result["contingency_capex_toman"], 98_596_750.0, places=5)
        self.assertAlmostEqual(self.result["indirect_capex_toman"], 156_031_750.0, places=5)
        self.assertAlmostEqual(self.result["capex_toman"], 2_070_531_750.0, places=5)

    def test_first_year_revenue_and_opex_match_visible_inputs(self):
        blended_tariff = 0.30 * 1442.0 + 0.70 * 5854.0
        expected_revenue = self.energy_kwh * blended_tariff
        expected_opex = self.result["capex_toman"] * 0.015
        self.assertAlmostEqual(self.result["tariff_blended_toman_kwh"], 4530.4, places=8)
        self.assertAlmostEqual(self.result["first_year_revenue_toman"], expected_revenue, places=5)
        self.assertAlmostEqual(self.result["first_year_opex_toman"], expected_opex, places=5)
        # The PDF/report displays rounded production and money; its revenue differs by
        # only about 122 Toman from a calculation using the displayed 41,700.5 kWh.
        self.assertLess(abs(self.result["first_year_revenue_toman"] - 188_919_823.0), 200.0)

    def test_cashflows_npv_and_irr_match_independent_recalculation(self):
        rows = self.result["annual_cashflows"]
        cashflows = [-self.result["capex_toman"]] + [
            row["net_cashflow_toman"] for row in rows
        ]
        rate = self.settings["discount_rate_percent"] / 100.0
        expected_npv = reference_npv(rate, cashflows)
        self.assertAlmostEqual(self.result["npv_toman"], expected_npv, delta=0.05)
        expected_irr = reference_irr(cashflows)
        self.assertIsNotNone(self.result["irr_percent"])
        self.assertAlmostEqual(self.result["irr_percent"] / 100.0, expected_irr, places=8)
        self.assertAlmostEqual(self.result["irr_percent"], 2.4113, delta=0.01)
        self.assertAlmostEqual(self.result["npv_toman"], -939_609_524.0, delta=2_000.0)

    def test_opex_degradation_replacement_and_cumulative_cashflows(self):
        rows = self.result["annual_cashflows"]
        self.assertEqual(len(rows), 25)
        for row in rows:
            year = row["year"]
            expected_energy = self.energy_kwh * (1.0 - 0.005) ** (year - 1)
            expected_opex = self.result["capex_toman"] * 0.015 * 1.05 ** (year - 1)
            expected_replacement = self.capacity_kwp * 10_000_000.0 if year == 12 else 0.0
            self.assertAlmostEqual(row["energy_kwh"], expected_energy, places=7)
            self.assertAlmostEqual(row["opex_toman"], expected_opex, places=5)
            self.assertAlmostEqual(row["replacement_toman"], expected_replacement, places=5)
            self.assertAlmostEqual(
                row["net_cashflow_toman"],
                row["revenue_toman"] - row["opex_toman"] - row["replacement_toman"],
                places=5,
            )
        self.assertAlmostEqual(rows[11]["replacement_toman"], 297_500_000.0, places=5)
        self.assertEqual(sum(row["replacement_toman"] > 0 for row in rows), 1)

    def test_lcoe_is_independently_recomputed(self):
        rows = self.result["annual_cashflows"]
        rate = self.settings["discount_rate_percent"] / 100.0
        pv_energy = sum(row["energy_kwh"] / (1.0 + rate) ** row["year"] for row in rows)
        pv_costs = self.result["capex_toman"] + sum(
            (row["opex_toman"] + row["replacement_toman"]) /
            (1.0 + rate) ** row["year"]
            for row in rows
        )
        self.assertGreater(pv_energy, 0)
        self.assertAlmostEqual(self.result["lcoe_toman_kwh"], pv_costs / pv_energy, places=8)
        self.assertAlmostEqual(self.result["lcoe_toman_kwh"], 7106.0125, delta=0.02)

    def test_invalid_inputs_are_rejected(self):
        bad = sample_settings()
        bad["system_losses_percent"] = 100.0
        with self.assertRaises(ValueError):
            economic_model(self.energy_kwh, self.capacity_kwp, self.panel_count, bad)
        bad = sample_settings()
        bad["self_consumption_percent"] = 101.0
        with self.assertRaises(ValueError):
            economic_model(self.energy_kwh, self.capacity_kwp, self.panel_count, bad)
        with self.assertRaises(ValueError):
            economic_model(-1.0, self.capacity_kwp, self.panel_count, sample_settings())


if __name__ == "__main__":
    unittest.main()
