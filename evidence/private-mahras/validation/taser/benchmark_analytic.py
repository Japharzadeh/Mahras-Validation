"""Analytic-only TASER benchmark with deterministic synthetic scenes.

This benchmark deliberately uses analytic geometry, not field observations.
It compares TASER with uniform midpoint sampling, seeded Monte Carlo, and a
simple adaptive quadtree baseline under a common sample-ray budget.

Memory numbers are tracemalloc Python-managed peak bytes and do not include
all native allocations made by NumPy or the operating system.
"""
from __future__ import annotations

import argparse
import csv
import heapq
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import tracemalloc

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import numpy as np

from solar.taser_adaptive import taser_adaptive_shadow_fraction, uniform_shadow_fraction
from view.solar_shadow_geometry import prepare_triangle_bvh, trace_parallel_shadow_rays


@dataclass(frozen=True)
class Scene:
    name: str
    triangles: np.ndarray
    sun: np.ndarray
    exact_fraction: float
    description: str


def vertical_wall_triangles(x0: float, x1: float, y: float, height: float) -> np.ndarray:
    a = np.array([x0, y, 0.0], dtype=np.float64)
    b = np.array([x1, y, 0.0], dtype=np.float64)
    c = np.array([x1, y, height], dtype=np.float64)
    d = np.array([x0, y, height], dtype=np.float64)
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


def roof_triangles() -> np.ndarray:
    a = np.array([-5.0, -5.0, 1.0], dtype=np.float64)
    b = np.array([5.0, -5.0, 1.0], dtype=np.float64)
    c = np.array([5.0, 5.0, 1.0], dtype=np.float64)
    d = np.array([-5.0, 5.0, 1.0], dtype=np.float64)
    return np.asarray([[a, b, c], [a, c, d]], dtype=np.float64)


def build_scenes(receiver_bounds: tuple[float, float, float, float]) -> list[Scene]:
    sun = np.asarray([0.0, 0.5, math.sqrt(3.0) / 2.0], dtype=np.float64)
    wall_depth = 1.0 * sun[1] / sun[2]
    wall_exact = 0.5 * (1.0 - (1.5 - wall_depth))
    narrow_exact = 0.03 * (1.0 - (1.5 - wall_depth))
    return [
        Scene(
            "empty",
            np.empty((0, 3, 3), dtype=np.float64),
            sun,
            0.0,
            "No obstacles; exact shadow fraction is zero.",
        ),
        Scene(
            "full_roof",
            roof_triangles(),
            np.asarray([0.0, 0.0, 1.0], dtype=np.float64),
            1.0,
            "Opaque horizontal roof covers the entire receiver projection.",
        ),
        Scene(
            "analytic_wall",
            vertical_wall_triangles(0.25, 0.75, 1.5, 1.0),
            sun,
            wall_exact,
            "Vertical wall with polygonal shadow area known analytically.",
        ),
        Scene(
            "narrow_wall",
            vertical_wall_triangles(0.40, 0.43, 1.5, 1.0),
            sun,
            narrow_exact,
            "Narrow wall intentionally placed between coarse quadrature nodes.",
        ),
    ]


def _blocked_fraction(points: np.ndarray, triangles: np.ndarray, sun: np.ndarray,
                      prepared_bvh: dict | None, ray_epsilon: float = 1e-5) -> np.ndarray:
    if len(triangles) == 0:
        return np.zeros(len(points), dtype=bool)
    origins = points + sun[None, :] * ray_epsilon
    hits = trace_parallel_shadow_rays(
        origins, sun, triangles,
        max_distance=10_000.0,
        min_distance=ray_epsilon,
        prepared_bvh=prepared_bvh,
    )
    return np.all(np.isfinite(hits), axis=1)


def monte_carlo_fraction(scene: Scene, receiver_bounds: tuple[float, float, float, float],
                         sample_budget: int, seed: int) -> tuple[float, int]:
    x0, x1, y0, y1 = receiver_bounds
    rng = np.random.default_rng(seed)
    xy = np.column_stack((
        rng.uniform(x0, x1, sample_budget),
        rng.uniform(y0, y1, sample_budget),
    ))
    points = np.column_stack((xy, np.zeros(sample_budget, dtype=np.float64)))
    bvh = prepare_triangle_bvh(scene.triangles) if len(scene.triangles) else None
    blocked = _blocked_fraction(points, scene.triangles, scene.sun, bvh)
    return float(np.mean(blocked)), sample_budget


def adaptive_quadtree_fraction(
    scene: Scene,
    receiver_bounds: tuple[float, float, float, float],
    *,
    sample_budget: int,
    max_depth: int = 12,
    max_cells: int = 4000,
    tolerance: float = 0.002,
) -> tuple[float, int, int, str]:
    """Simple 3x3 mixed-cell quadtree baseline; not TASER and not error-certified."""
    bvh = prepare_triangle_bvh(scene.triangles) if len(scene.triangles) else None
    x0, x1, y0, y1 = receiver_bounds
    total_area = (x1 - x0) * (y1 - y0)
    next_id = 1
    rays = 0
    leaves: dict[int, dict] = {}
    heap: list[tuple[float, int]] = []

    def evaluate(bounds: tuple[float, float, float, float], depth: int) -> dict:
        nonlocal rays
        ax, bx, ay, by = bounds
        xs = ax + (np.arange(3, dtype=np.float64) + 0.5) * (bx - ax) / 3.0
        ys = ay + (np.arange(3, dtype=np.float64) + 0.5) * (by - ay) / 3.0
        xy = np.asarray([(x, y) for y in ys for x in xs], dtype=np.float64)
        points = np.column_stack((xy, np.zeros(len(xy), dtype=np.float64)))
        blocked = _blocked_fraction(points, scene.triangles, scene.sun, bvh)
        rays += len(points)
        fraction = float(np.mean(blocked))
        mixed = bool(np.any(blocked) and not np.all(blocked))
        area_fraction = ((bx - ax) * (by - ay)) / total_area
        # A deliberately simple mixed-cell heuristic. It is not a rigorous
        # local integration error estimate and is only a comparison baseline.
        estimated_error = area_fraction if mixed else 0.0
        return {
            "bounds": bounds,
            "depth": depth,
            "fraction": fraction,
            "estimated_error": estimated_error,
        }

    root = evaluate(receiver_bounds, 0)
    leaves[0] = root
    heap.append((-root["estimated_error"], 0))
    status = "CONVERGED"
    refined = 0

    def aggregate_error() -> float:
        return float(sum(cell["estimated_error"] for cell in leaves.values()))

    while aggregate_error() > tolerance:
        chosen_id = None
        chosen = None
        while heap:
            _neg_priority, cell_id = heapq.heappop(heap)
            cell = leaves.get(cell_id)
            if cell is None:
                continue
            if cell["depth"] >= max_depth:
                continue
            ax, bx, ay, by = cell["bounds"]
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            if not (ax < mx < bx and ay < my < by):
                continue
            chosen_id, chosen = cell_id, cell
            break
        if chosen is None:
            status = "NO_ELIGIBLE_REFINEMENT"
            break
        if len(leaves) + 3 > max_cells:
            status = "MAX_CELLS_REACHED"
            break
        if rays + 36 > sample_budget:
            status = "BUDGET_EXHAUSTED"
            break

        ax, bx, ay, by = chosen["bounds"]
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        child_bounds = (
            (ax, mx, ay, my), (mx, bx, ay, my),
            (ax, mx, my, by), (mx, bx, my, by),
        )
        del leaves[chosen_id]
        for bounds in child_bounds:
            child = evaluate(bounds, chosen["depth"] + 1)
            leaves[next_id] = child
            heapq.heappush(heap, (-child["estimated_error"], next_id))
            next_id += 1
        refined += 1

    estimate = sum(
        ((cell["bounds"][1] - cell["bounds"][0])
         * (cell["bounds"][3] - cell["bounds"][2]))
        * cell["fraction"]
        for cell in leaves.values()
    ) / total_area
    return float(estimate), int(rays), int(refined), status


def _measure(method_name: str, operation):
    tracemalloc.start()
    start = time.perf_counter()
    result = operation()
    elapsed = time.perf_counter() - start
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return result, elapsed, int(peak)


def _svg_chart(rows: list[dict], output: Path) -> None:
    methods = ["TASER", "UniformMidpointGrid", "MonteCarlo", "AdaptiveQuadtree"]
    scenes = list(dict.fromkeys(row["scene"] for row in rows))
    width, height = 1100, 640
    left, top, plot_w, plot_h = 90, 90, 910, 420
    max_error = max((float(row["absolute_error"]) for row in rows), default=0.01)
    max_error = max(max_error, 1e-5) * 1.12
    palette = ["#176b87", "#d18b2c", "#568b54", "#875c9e"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="550" y="38" text-anchor="middle" font-family="sans-serif" font-size="24" font-weight="bold">SYNTHETIC / ANALYTIC — Absolute Shadow-Fraction Error</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#333"/>',
        f'<text x="28" y="300" transform="rotate(-90 28 300)" text-anchor="middle" font-family="sans-serif" font-size="15">Absolute error (dimensionless fraction)</text>',
    ]
    for tick in range(6):
        value = max_error * tick / 5
        y = top + plot_h - (value / max_error) * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="#e6e6e6"/>')
        parts.append(f'<text x="{left-12}" y="{y+5:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{value:.4g}</text>')

    group_w = plot_w / max(1, len(scenes))
    bar_w = 34
    for scene_index, scene in enumerate(scenes):
        center = left + group_w * (scene_index + 0.5)
        for method_index, method in enumerate(methods):
            row = next(item for item in rows if item["scene"] == scene and item["method"] == method)
            error = float(row["absolute_error"])
            bar_h = (error / max_error) * plot_h
            x = center + (method_index - 1.5) * (bar_w + 5) - bar_w / 2
            y = top + plot_h - bar_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w}" height="{bar_h:.1f}" fill="{palette[method_index]}"/>')
        parts.append(f'<text x="{center:.1f}" y="{top+plot_h+28}" text-anchor="middle" font-family="sans-serif" font-size="13">{scene}</text>')

    legend_x = left + 10
    for index, method in enumerate(methods):
        x = legend_x + index * 215
        parts.append(f'<rect x="{x}" y="560" width="18" height="18" fill="{palette[index]}"/>')
        parts.append(f'<text x="{x+26}" y="575" font-family="sans-serif" font-size="13">{method}</text>')
    parts.append('<text x="550" y="610" text-anchor="middle" font-family="sans-serif" font-size="12">Exact references are analytic polygon/plane areas. No field or LiDAR observations are included.</text>')
    parts.append("</svg>")
    output.write_text("\n".join(parts), encoding="utf-8")


def run_benchmark(output_dir: Path, sample_budget: int = 15876, seed: int = 20261203) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    receiver = (0.0, 1.0, 0.0, 1.0)
    uniform_n = int(math.floor(math.sqrt(sample_budget)))
    uniform_n = max(1, uniform_n)
    uniform_rays = uniform_n * uniform_n
    results: list[dict] = []

    for scene_index, scene in enumerate(build_scenes(receiver)):
        cases = []
        taser_result, elapsed, peak = _measure(
            "TASER",
            lambda: taser_adaptive_shadow_fraction(
                receiver, scene.triangles, scene.sun,
                absolute_tolerance=0.001,
                max_rays=sample_budget,
                max_depth=12,
                max_cells=4000,
                direct_energy_weight=1.0,
            ),
        )
        cases.append({
            "method": "TASER",
            "estimate": taser_result.shadow_fraction,
            "rays": taser_result.rays_cast,
            "cells": taser_result.leaf_cells,
            "refinements": taser_result.refined_cells,
            "status": taser_result.status,
            "runtime_seconds": elapsed,
            "python_peak_bytes": peak,
            "internal_estimated_error": taser_result.estimated_absolute_error,
        })

        (uniform_value, uniform_count), elapsed, peak = _measure(
            "UniformMidpointGrid",
            lambda: uniform_shadow_fraction(
                receiver, scene.triangles, scene.sun,
                samples_per_axis=uniform_n,
            ),
        )
        cases.append({
            "method": "UniformMidpointGrid",
            "estimate": uniform_value,
            "rays": uniform_count,
            "cells": uniform_count,
            "refinements": 0,
            "status": "FIXED_BUDGET",
            "runtime_seconds": elapsed,
            "python_peak_bytes": peak,
            "internal_estimated_error": "",
        })

        (mc_value, mc_count), elapsed, peak = _measure(
            "MonteCarlo",
            lambda: monte_carlo_fraction(
                scene, receiver, uniform_rays, seed + scene_index,
            ),
        )
        cases.append({
            "method": "MonteCarlo",
            "estimate": mc_value,
            "rays": mc_count,
            "cells": mc_count,
            "refinements": 0,
            "status": "FIXED_BUDGET_SEEDED",
            "runtime_seconds": elapsed,
            "python_peak_bytes": peak,
            "internal_estimated_error": "",
        })

        (qt_value, qt_rays, qt_refinements, qt_status), elapsed, peak = _measure(
            "AdaptiveQuadtree",
            lambda: adaptive_quadtree_fraction(
                scene, receiver, sample_budget=sample_budget,
                max_depth=12, max_cells=4000, tolerance=0.002,
            ),
        )
        cases.append({
            "method": "AdaptiveQuadtree",
            "estimate": qt_value,
            "rays": qt_rays,
            "cells": "",
            "refinements": qt_refinements,
            "status": qt_status,
            "runtime_seconds": elapsed,
            "python_peak_bytes": peak,
            "internal_estimated_error": "",
        })

        for item in cases:
            results.append({
                "classification": "SYNTHETIC_ANALYTIC",
                "scene": scene.name,
                "description": scene.description,
                "method": item["method"],
                "exact_shadow_fraction": scene.exact_fraction,
                "estimated_shadow_fraction": item["estimate"],
                "absolute_error": abs(float(item["estimate"]) - scene.exact_fraction),
                "rays_or_samples": item["rays"],
                "cells_or_samples": item["cells"],
                "refinements": item["refinements"],
                "status": item["status"],
                "runtime_seconds": item["runtime_seconds"],
                "python_traced_peak_bytes": item["python_peak_bytes"],
                "internal_estimated_error": item["internal_estimated_error"],
                "sample_budget": sample_budget,
                "seed": seed + scene_index,
            })

    csv_path = output_dir / "taser_analytic_benchmark_SYNTHETIC.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    manifest = {
        "classification": "SYNTHETIC_ANALYTIC",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "branch": os.environ.get("GITHUB_REF_NAME", "local"),
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__,
        "receiver_bounds_m": receiver,
        "sample_budget_per_method": sample_budget,
        "seed_base": seed,
        "scenes": [
            {
                "name": scene.name,
                "description": scene.description,
                "exact_shadow_fraction": scene.exact_fraction,
                "triangles": int(len(scene.triangles)),
                "sun_direction": scene.sun.tolist(),
            }
            for scene in build_scenes(receiver)
        ],
        "methods": [
            "TASER",
            "UniformMidpointGrid",
            "MonteCarlo",
            "AdaptiveQuadtree",
        ],
        "memory_note": (
            "python_traced_peak_bytes uses tracemalloc and excludes some "
            "native NumPy allocations and total process RSS."
        ),
        "validation_note": (
            "Analytic synthetic geometry only. Not LiDAR validation, not "
            "field validation, and not a claim of general algorithmic superiority."
        ),
    }
    (output_dir / "taser_analytic_benchmark_SYNTHETIC.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _svg_chart(results, output_dir / "taser_analytic_error_SYNTHETIC.svg")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="validation/taser/results/analytic")
    parser.add_argument("--sample-budget", type=int, default=15876)
    parser.add_argument("--seed", type=int, default=20261203)
    args = parser.parse_args()
    rows = run_benchmark(Path(args.output_dir), args.sample_budget, args.seed)
    print("SYNTHETIC_ANALYTIC benchmark results")
    for row in rows:
        print(
            f"{row['scene']:14s} {row['method']:22s} "
            f"error={row['absolute_error']:.8g} "
            f"samples={row['rays_or_samples']} "
            f"runtime={row['runtime_seconds']:.6f}s "
            f"status={row['status']}"
        )
    print(f"CSV/JSON/SVG written to {args.output_dir}")


if __name__ == "__main__":
    main()
