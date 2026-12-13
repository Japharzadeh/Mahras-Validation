from __future__ import annotations

import csv
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from validation.taser.comparative_methods import (
    geometry_aware_quadtree_shadow_fraction,
    monte_carlo_shadow_fraction,
)
from validation.taser.benchmark_real_geometry_comparative import _write_csv


def vertical_wall(x0=0.40, x1=0.43, y=1.5, height=1.0):
    a = np.array([x0, y, 0.0], dtype=np.float64)
    b = np.array([x1, y, 0.0], dtype=np.float64)
    c = np.array([x1, y, height], dtype=np.float64)
    d = np.array([x0, y, height], dtype=np.float64)
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


def roof():
    a = np.array([-1.0, -1.0, 1.0])
    b = np.array([2.0, -1.0, 1.0])
    c = np.array([2.0, 2.0, 1.0])
    d = np.array([-1.0, 2.0, 1.0])
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


class ComparativeMethodsTests(unittest.TestCase):
    def setUp(self):
        self.bounds = (0.0, 1.0, 0.0, 1.0)
        self.sun = np.asarray([0.0, 0.5, math.sqrt(3.0) / 2.0])

    def test_quadtree_empty_scene_is_exact_and_cheap(self):
        result = geometry_aware_quadtree_shadow_fraction(
            self.bounds, np.empty((0, 3, 3)), self.sun,
        )
        self.assertAlmostEqual(result.shadow_fraction, 0.0, places=14)
        self.assertEqual(result.status, "CONVERGED")
        self.assertEqual(result.rays_cast, 5)

    def test_quadtree_full_roof_is_exact(self):
        result = geometry_aware_quadtree_shadow_fraction(
            self.bounds, roof(), [0.0, 0.0, 1.0],
        )
        self.assertAlmostEqual(result.shadow_fraction, 1.0, places=14)
        self.assertEqual(result.status, "CONVERGED")

    def test_quadtree_geometry_cue_does_not_false_converge_on_narrow_wall(self):
        result = geometry_aware_quadtree_shadow_fraction(
            self.bounds, vertical_wall(), self.sun,
            absolute_tolerance=0.0005, max_rays=300_000,
            max_depth=12, max_cells=8000,
        )
        self.assertGreater(result.refined_cells, 0)
        self.assertTrue(
            result.shadow_fraction > 0.0 or result.status != "CONVERGED",
            "A zero estimate with CONVERGED would be a missed narrow shadow",
        )

    def test_quadtree_never_exceeds_ray_or_leaf_budget(self):
        result = geometry_aware_quadtree_shadow_fraction(
            self.bounds, vertical_wall(), self.sun,
            absolute_tolerance=1e-12, max_rays=21,
            max_depth=12, max_cells=4,
        )
        self.assertLessEqual(result.rays_cast, 21)
        self.assertLessEqual(result.leaf_cells, 4)
        self.assertIn(
            result.status,
            {"CONVERGED", "BUDGET_EXHAUSTED", "MAX_CELLS_REACHED", "MAX_DEPTH_REACHED"},
        )

    def test_monte_carlo_is_reproducible_for_fixed_seed(self):
        triangles = vertical_wall()
        first = monte_carlo_shadow_fraction(
            self.bounds, triangles, self.sun, sample_budget=4096, seed=123,
        )
        second = monte_carlo_shadow_fraction(
            self.bounds, triangles, self.sun, sample_budget=4096, seed=123,
        )
        self.assertEqual(first, second)
        self.assertEqual(first[1], 4096)


    def test_stage03_csv_writer_preserves_union_of_heterogeneous_columns(self):
        rows = [
            {"scene_id": "site_a", "method": "Uniform", "runtime": 0.1},
            {"scene_id": "site_a", "method": "MonteCarlo", "seed": 42, "mae": 0.01},
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "mixed.csv"
            _write_csv(output, rows)
            with output.open("r", newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                records = list(reader)
                self.assertIn("seed", reader.fieldnames)
                self.assertIn("mae", reader.fieldnames)
                self.assertIn("runtime", reader.fieldnames)
                self.assertEqual(len(records), 2)
                self.assertEqual(records[1]["seed"], "42")
                self.assertEqual(records[1]["mae"], "0.01")

    def test_monte_carlo_changes_across_seeds_for_nontrivial_scene(self):
        triangles = vertical_wall()
        a = monte_carlo_shadow_fraction(
            self.bounds, triangles, self.sun, sample_budget=512, seed=1,
        )[0]
        b = monte_carlo_shadow_fraction(
            self.bounds, triangles, self.sun, sample_budget=512, seed=2,
        )[0]
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
