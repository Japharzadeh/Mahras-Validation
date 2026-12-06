"""Stage-03 comparative benchmark and active-indicator ablation on real LiDAR cases."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from solar.taser_adaptive import taser_adaptive_shadow_fraction, uniform_shadow_fraction
from validation.taser.comparative_methods import (
    geometry_aware_quadtree_shadow_fraction,
    monte_carlo_shadow_fraction,
)
from validation.taser.real_geometry.pipeline import build_triangles_from_dsm

DETERMINISTIC_REPEATS = 20
WARMUPS = 3
MONTE_CARLO_SEEDS = 30
MC_BUDGETS = (256, 1024, 4096, 16384)
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261204
ABSOLUTE_TOLERANCE = 0.0025
MAX_REFERENCE_DIFFERENCE = 0.005

# The first row exactly matches Stage-02's executable TASER configuration.
# U is identically zero in the current core. These are active B/D/I ablations,
# not a completed U/B/D/I study.
ABLATIONS = {
    "BDI_current_default": (0.25, 0.25, 0.25, 0.25),
    "B_only": (0.0, 1.0, 0.0, 0.0),
    "D_only": (0.0, 0.0, 1.0, 0.0),
    "I_only": (0.0, 0.0, 0.0, 1.0),
    "B_plus_D": (0.0, 0.5, 0.5, 0.0),
    "B_plus_I": (0.0, 0.5, 0.0, 0.5),
    "D_plus_I": (0.0, 0.0, 0.5, 0.5),
}
UNAVAILABLE_ABLATIONS = {
    "U_only": "U_C is identically zero and stochastic/input uncertainty propagation is not implemented.",
    "U_plus_B": "U_C is identically zero; this would not be a meaningful U ablation.",
    "U_plus_D": "U_C is identically zero; this would not be a meaningful U ablation.",
    "full_U_B_D_I": "A full four-indicator ablation cannot be claimed while U_C is disabled.",
}


def describe(values):
    data = np.asarray(values, dtype=np.float64)
    if data.size == 0 or not np.all(np.isfinite(data)):
        raise ValueError("Statistics require finite non-empty data")
    q25, q75 = np.quantile(data, [0.25, 0.75])
    med = float(np.median(data))
    return {
        "n": int(data.size),
        "mean": float(np.mean(data)),
        "sample_sd": float(np.std(data, ddof=1)) if data.size > 1 else 0.0,
        "median": med,
        "q25": float(q25),
        "q75": float(q75),
        "iqr": float(q75 - q25),
        "minimum": float(np.min(data)),
        "maximum": float(np.max(data)),
        "p95": float(np.quantile(data, 0.95)),
    }


def bootstrap_ci(values, statistic="median", seed=BOOTSTRAP_SEED):
    data = np.asarray(values, dtype=np.float64)
    if data.size < 2 or not np.all(np.isfinite(data)):
        raise ValueError("Bootstrap CI requires at least two finite observations")
    if statistic not in {"mean", "median"}:
        raise ValueError("statistic must be mean or median")
    rng = np.random.default_rng(seed)
    estimates = np.empty(BOOTSTRAP_ITERATIONS, dtype=np.float64)
    for start in range(0, BOOTSTRAP_ITERATIONS, 500):
        count = min(500, BOOTSTRAP_ITERATIONS - start)
        sample = data[rng.integers(0, data.size, size=(count, data.size))]
        estimates[start:start + count] = (
            np.mean(sample, axis=1) if statistic == "mean"
            else np.median(sample, axis=1)
        )
    lower, upper = np.quantile(estimates, [0.025, 0.975])
    return [float(lower), float(upper)]


def _load_stage02_accuracy(path):
    if not Path(path).is_file():
        raise FileNotFoundError(f"Stage-02 accuracy CSV is required: {path}")
    records = {}
    with Path(path).open("r", newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            scene_id = row["scene_id"]
            if scene_id in records:
                raise RuntimeError(f"Duplicate Stage-02 reference row for {scene_id}")
            records[scene_id] = {
                "uniform_fraction": float(row["uniform_fraction"]),
                "uniform_rays_mean": int(round(float(row["uniform_rays_mean"]))),
                "stage02_taser_fraction": float(row["taser_fraction"]),
            }
    if len(records) != 6:
        raise RuntimeError(f"Expected six Stage-02 reference rows, got {len(records)}")
    return records


def _case_paths(ahn_dir, mountain_dir):
    paths = list(Path(ahn_dir).glob("*_real_geometry.json"))
    paths += list(Path(mountain_dir).glob("**/*_real_geometry.json"))
    result = []
    for json_path in sorted(paths):
        stem = json_path.name.removesuffix("_real_geometry.json")
        npz_path = json_path.with_name(stem + "_dsm_local.npz")
        if not npz_path.is_file():
            raise FileNotFoundError(f"Missing processed mesh arrays: {npz_path}")
        result.append((json_path, npz_path))
    if len(result) != 6:
        raise RuntimeError(
            f"Expected exactly six Stage-01 LiDAR cases (3 AHN4 + 3 Glacier Peak); found {len(result)}"
        )
    return result


def _load_case(json_path, npz_path, stage02_reference_map):
    record = json.loads(json_path.read_text(encoding="utf-8"))
    with np.load(npz_path) as data:
        dsm = np.asarray(data["dsm"], dtype=np.float64)
        xs = np.asarray(data["x_centres"], dtype=np.float64)
        ys = np.asarray(data["y_centres"], dtype=np.float64)
    receiver = record["receiver"]
    source = record["source"]
    triangles = build_triangles_from_dsm(
        dsm, xs, ys,
        float(receiver["receiver_x_m"]),
        float(receiver["receiver_y_m"]),
        float(receiver["receiver_z_m"]),
    )
    if len(triangles) < 2:
        raise RuntimeError(f"{record['scene_id']}: fewer than two obstacle triangles")
    bounds = tuple(float(v) for v in receiver["receiver_bounds_local_m"])
    sun = np.asarray(
        record["sun"]["unit_vector_toward_sun_local_grid_ENU"], dtype=np.float64
    )
    roi = source["processing_roi_bounds_xy"]
    max_distance = 2.0 * max(
        float(roi[1]) - float(roi[0]),
        float(roi[3]) - float(roi[2]),
    )
    reference_n = int(record["dense_uniform_numerical_reference"]["samples_per_axis"])
    max_rays = 400000 if float(source["cell_size_m"]) >= 2.0 else 250000
    stage02_reference = stage02_reference_map.get(record["scene_id"])
    if stage02_reference is None:
        raise RuntimeError(f"No Stage-02 reference row for {record['scene_id']}")
    # Stage-03 uses the dense uniform estimate recomputed by Stage 02 from
    # the exact serialized float32 DSM arrays. The earlier Stage-01 JSON value
    # may differ by a few midpoint rays after array serialization.
    reference_fraction = float(stage02_reference["uniform_fraction"])
    reference_rays_expected = int(stage02_reference["uniform_rays_mean"])
    return {
        "scene_id": record["scene_id"],
        "classification": "REAL_LIDAR_GEOMETRY",
        "triangle_count": int(len(triangles)),
        "sun_azimuth_deg": float(record["sun"]["grid_azimuth_deg_clockwise_from_grid_north"]),
        "sun_altitude_deg": float(record["sun"]["altitude_deg"]),
        "bounds": bounds,
        "sun": sun,
        "triangles": triangles,
        "max_distance": max_distance,
        "max_rays": max_rays,
        "reference_n": reference_n,
        "reference_rays_expected": reference_rays_expected,
        "reference_fraction_recorded": reference_fraction,
        "reference_fraction": reference_fraction,
        "stage02_taser_fraction": float(stage02_reference["stage02_taser_fraction"]),
        "stage01_reference_fraction": float(
            record["dense_uniform_numerical_reference"]["shadow_fraction"]
        ),
        "stage01_taser_fraction": float(record["taser"]["shadow_fraction"]),
        "stage01_taser_rays": int(record["taser"]["rays_cast"]),
    }


def _measure(operation):
    start = time.perf_counter_ns()
    result = operation()
    elapsed = (time.perf_counter_ns() - start) / 1e9
    return result, elapsed


def _time_deterministic(
    *,
    case,
    method_name,
    method_kind,
    operation,
    raw_rows,
    repeats=DETERMINISTIC_REPEATS,
    warmups=WARMUPS,
):
    for _ in range(warmups):
        operation()

    times = []
    signatures = []
    first_result = None
    for repetition in range(1, repeats + 1):
        result, elapsed = _measure(operation)
        if first_result is None:
            first_result = result
        fraction = float(result.shadow_fraction)
        rays = int(result.rays_cast)
        status = str(result.status)
        estimated_error = float(result.estimated_absolute_error)
        times.append(elapsed)
        signatures.append((fraction, rays, status, estimated_error))
        raw_rows.append({
            "scene_id": case["scene_id"],
            "method": method_name,
            "method_kind": method_kind,
            "repetition": repetition,
            "runtime_seconds": elapsed,
            "shadow_fraction": fraction,
            "absolute_error_to_dense_reference": abs(
                fraction - case["reference_fraction"]
            ),
            "rays_cast": rays,
            "status": status,
            "estimated_absolute_error": estimated_error,
            "seed": "",
            "sample_budget": "",
            "score_weights": (
                json.dumps(operation.score_weights)
                if hasattr(operation, "score_weights") else ""
            ),
        })
    stat = describe(times)
    repeatability_pass = all(
        sig[0] == signatures[0][0]
        and sig[1] == signatures[0][1]
        and sig[2] == signatures[0][2]
        and abs(sig[3] - signatures[0][3]) <= 1e-15
        for sig in signatures
    )
    result = first_result
    return {
        "scene_id": case["scene_id"],
        "method": method_name,
        "method_kind": method_kind,
        "repetitions": repeats,
        "warmups": warmups,
        "runtime": {
            **stat,
            "mean_ci95": bootstrap_ci(times, "mean", seed=BOOTSTRAP_SEED + len(raw_rows) + 1),
            "median_ci95": bootstrap_ci(times, "median", seed=BOOTSTRAP_SEED + len(raw_rows) + 2),
        },
        "shadow_fraction": float(result.shadow_fraction),
        "reference_fraction": case["reference_fraction"],
        "absolute_error_to_dense_reference": abs(
            float(result.shadow_fraction) - case["reference_fraction"]
        ),
        "difference_percentage_points": abs(
            float(result.shadow_fraction) - case["reference_fraction"]
        ) * 100.0,
        "rays_cast": int(result.rays_cast),
        "ray_reduction_vs_dense_reference_percent": 100.0 * (
            1.0 - int(result.rays_cast) / case["reference_rays_expected"]
        ),
        "status": str(result.status),
        "estimated_absolute_error": float(result.estimated_absolute_error),
        "refined_cells": int(getattr(result, "refined_cells", 0)),
        "leaf_cells": int(getattr(result, "leaf_cells", 0)),
        "maximum_depth_reached": int(getattr(result, "maximum_depth_reached", 0)),
        "repeatability_pass": bool(repeatability_pass),
    }


def _sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_csv(path, rows):
    if not rows:
        raise ValueError(f"No data rows for {path}")
    # Some Stage-03 tables intentionally combine record types (for example,
    # fixed-grid rows and Monte Carlo rows). Preserve the union of all fields
    # rather than silently dropping columns or failing on later heterogeneous rows.
    fieldnames = []
    seen = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def run_stage03(
    ahn_dir,
    mountain_dir,
    output_dir,
    *,
    repeats=DETERMINISTIC_REPEATS,
    warmups=WARMUPS,
    mc_seeds=MONTE_CARLO_SEEDS,
    stage02_accuracy_csv=None,
):
    if stage02_accuracy_csv is None:
        raise ValueError("--stage02-accuracy-csv is required to freeze the Stage-02 numerical reference")
    stage02_reference_map = _load_stage02_accuracy(stage02_accuracy_csv)
    if repeats < 20:
        raise ValueError("Stage-03 deterministic comparisons require at least 20 timed repeats")
    if warmups < 1:
        raise ValueError("At least one warm-up per deterministic method is required")
    if mc_seeds < 30:
        raise ValueError("Monte Carlo sampling requires at least 30 independent seeds")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_rows = []
    method_rows = []
    budget_rows = []
    mc_raw_rows = []
    ablation_rows = []
    failures = []
    case_records = []

    for case_index, (json_path, npz_path) in enumerate(_case_paths(ahn_dir, mountain_dir)):
        case = _load_case(json_path, npz_path, stage02_reference_map)
        sid = case["scene_id"]
        print(
            f"[CASE] {sid}: triangles={case['triangle_count']} "
            f"reference_rays={case['reference_rays_expected']}",
            flush=True,
        )

        def uniform_reference_call():
            fraction, rays = uniform_shadow_fraction(
                case["bounds"], case["triangles"], case["sun"],
                samples_per_axis=case["reference_n"],
                max_distance=case["max_distance"],
            )
            from types import SimpleNamespace
            return SimpleNamespace(
                shadow_fraction=fraction, rays_cast=rays,
                status="FIXED_REFERENCE", estimated_absolute_error=0.0,
                refined_cells=0, leaf_cells=0, maximum_depth_reached=0,
            )

        reference_summary = _time_deterministic(
            case=case, method_name="UniformDenseReference",
            method_kind="NUMERICAL_REFERENCE", operation=uniform_reference_call,
            raw_rows=raw_rows, repeats=repeats, warmups=warmups,
        )
        reference_reproduction = abs(
            reference_summary["shadow_fraction"] - case["reference_fraction_recorded"]
        )
        if reference_reproduction > 1e-12:
            failures.append({
                "scene_id": sid,
                "method": "UniformDenseReference",
                "error": (
                    "Stage-02 dense reference was not reproduced: "
                    f"delta={reference_reproduction:.12g}"
                ),
            })
        case["reference_fraction"] = reference_summary["shadow_fraction"]
        case["reference_reproduction_delta"] = reference_reproduction
        method_rows.append(reference_summary)

        case_ablation_rows = []
        for ablation_name, weights in ABLATIONS.items():
            def make_taser(weights_value):
                def operation():
                    return taser_adaptive_shadow_fraction(
                        case["bounds"], case["triangles"], case["sun"],
                        absolute_tolerance=ABSOLUTE_TOLERANCE,
                        max_rays=case["max_rays"],
                        max_depth=12,
                        max_cells=8000,
                        max_distance=case["max_distance"],
                        direct_energy_weight=1.0,
                        score_weights=weights_value,
                    )
                operation.score_weights = weights_value
                return operation

            row = _time_deterministic(
                case=case,
                method_name="TASER_" + ablation_name,
                method_kind="TASER_ACTIVE_INDICATOR_ABLATION",
                operation=make_taser(weights),
                raw_rows=raw_rows,
                repeats=repeats,
                warmups=warmups,
            )
            row["score_weights_U_B_D_I"] = list(weights)
            row["active_indicators"] = [
                name for name, weight in zip(("U", "B", "D", "I"), weights)
                if weight > 0.0
            ]
            row["converged"] = row["status"] == "CONVERGED"
            method_rows.append(row)
            case_ablation_rows.append(row)
            if not row["repeatability_pass"]:
                failures.append({
                    "scene_id": sid, "method": row["method"],
                    "error": "Deterministic output changed across timed repetitions",
                })
        ablation_rows.extend(case_ablation_rows)

        def quadtree_call():
            return geometry_aware_quadtree_shadow_fraction(
                case["bounds"], case["triangles"], case["sun"],
                absolute_tolerance=ABSOLUTE_TOLERANCE,
                max_rays=case["max_rays"],
                max_depth=12,
                max_cells=8000,
                max_distance=case["max_distance"],
            )

        quadtree_summary = _time_deterministic(
            case=case, method_name="GeometryAwareAdaptiveQuadtree",
            method_kind="IN_HOUSE_GEOMETRY_AWARE_QUADTREE",
            operation=quadtree_call, raw_rows=raw_rows,
            repeats=repeats, warmups=warmups,
        )
        method_rows.append(quadtree_summary)
        if not quadtree_summary["repeatability_pass"]:
            failures.append({
                "scene_id": sid, "method": quadtree_summary["method"],
                "error": "Quadtree output changed across timed repetitions",
            })

        # Fixed-resolution ray tracing at a range of matched sample budgets.
        for budget_index, budget in enumerate(MC_BUDGETS):
            axis = max(1, int(math.floor(math.sqrt(budget))))
            actual_rays = axis * axis

            def make_uniform_budget(axis_value):
                def operation():
                    fraction, rays = uniform_shadow_fraction(
                        case["bounds"], case["triangles"], case["sun"],
                        samples_per_axis=axis_value,
                        max_distance=case["max_distance"],
                    )
                    from types import SimpleNamespace
                    return SimpleNamespace(
                        shadow_fraction=fraction, rays_cast=rays,
                        status="FIXED_BUDGET", estimated_absolute_error=0.0,
                        refined_cells=0, leaf_cells=0, maximum_depth_reached=0,
                    )
                return operation

            uniform_row = _time_deterministic(
                case=case,
                method_name=f"UniformMidpoint_{actual_rays}_rays",
                method_kind="FIXED_RESOLUTION_BUDGET",
                operation=make_uniform_budget(axis),
                raw_rows=raw_rows,
                repeats=repeats,
                warmups=warmups,
            )
            uniform_row["requested_sample_budget"] = budget
            uniform_row["actual_sample_budget"] = actual_rays
            method_rows.append(uniform_row)
            budget_rows.append({
                "scene_id": sid, "method": "UniformMidpointGrid",
                "requested_budget": budget, "actual_rays": actual_rays,
                "absolute_error_to_dense_reference": uniform_row["absolute_error_to_dense_reference"],
                "runtime_median_seconds": uniform_row["runtime"]["median"],
                "runtime_median_ci95_lower": uniform_row["runtime"]["median_ci95"][0],
                "runtime_median_ci95_upper": uniform_row["runtime"]["median_ci95"][1],
                "status": uniform_row["status"],
            })

            mc_estimates = []
            mc_times = []
            for seed_index in range(mc_seeds):
                seed = (
                    BOOTSTRAP_SEED + case_index * 100_003
                    + budget_index * 10_007 + seed_index
                )
                (fraction, rays), elapsed = _measure(
                    lambda seed_value=seed: monte_carlo_shadow_fraction(
                        case["bounds"], case["triangles"], case["sun"],
                        sample_budget=budget, seed=seed_value,
                        max_distance=case["max_distance"],
                    )
                )
                error = abs(float(fraction) - case["reference_fraction"])
                mc_estimates.append(float(fraction))
                mc_times.append(elapsed)
                mc_raw_rows.append({
                    "scene_id": sid,
                    "budget": budget,
                    "seed": seed,
                    "replicate": seed_index + 1,
                    "shadow_fraction": float(fraction),
                    "absolute_error_to_dense_reference": error,
                    "rays_cast": int(rays),
                    "runtime_seconds": elapsed,
                })
                raw_rows.append({
                    "scene_id": sid, "method": "MonteCarlo",
                    "method_kind": "SEEDED_RANDOM_SAMPLE",
                    "repetition": seed_index + 1,
                    "runtime_seconds": elapsed,
                    "shadow_fraction": float(fraction),
                    "absolute_error_to_dense_reference": error,
                    "rays_cast": int(rays),
                    "status": "SEEDED_RANDOM_SAMPLE",
                    "estimated_absolute_error": "",
                    "seed": seed,
                    "sample_budget": budget,
                    "score_weights": "",
                })

            mc_errors = np.abs(np.asarray(mc_estimates) - case["reference_fraction"])
            signed_errors = np.asarray(mc_estimates) - case["reference_fraction"]
            mc_summary = {
                "scene_id": sid,
                "method": "MonteCarlo",
                "budget": budget,
                "seed_count": mc_seeds,
                "mean_estimate": float(np.mean(mc_estimates)),
                "bias": float(np.mean(signed_errors)),
                "sample_sd_of_estimate": float(np.std(mc_estimates, ddof=1)),
                "mae": float(np.mean(mc_errors)),
                "mae_ci95": bootstrap_ci(
                    mc_errors, "mean",
                    seed=BOOTSTRAP_SEED + case_index * 1000 + budget_index * 20 + 1,
                ),
                "rmse": float(np.sqrt(np.mean(signed_errors ** 2))),
                "rmse_ci95": bootstrap_ci(
                    signed_errors ** 2, "mean",
                    seed=BOOTSTRAP_SEED + case_index * 1000 + budget_index * 20 + 2,
                ),
                "p95_absolute_error": float(np.quantile(mc_errors, 0.95)),
                "runtime": {
                    **describe(mc_times),
                    "median_ci95": bootstrap_ci(
                        mc_times, "median",
                        seed=BOOTSTRAP_SEED + case_index * 1000 + budget_index * 20 + 3,
                    ),
                },
                "actual_rays_per_replicate": budget,
            }
            mc_summary["rmse_ci95"] = [
                math.sqrt(max(0.0, mc_summary["rmse_ci95"][0])),
                math.sqrt(max(0.0, mc_summary["rmse_ci95"][1])),
            ]
            budget_rows.append({
                "scene_id": sid, "method": "MonteCarlo",
                "budget": budget,
                "requested_budget": budget, "actual_rays": budget,
                "seed_count": mc_seeds,
                "mae": mc_summary["mae"],
                "rmse": mc_summary["rmse"],
                "absolute_error_to_dense_reference": mc_summary["mae"],
                "mae_ci95_lower": mc_summary["mae_ci95"][0],
                "mae_ci95_upper": mc_summary["mae_ci95"][1],
                "rmse": mc_summary["rmse"],
                "rmse_ci95_lower": mc_summary["rmse_ci95"][0],
                "rmse_ci95_upper": mc_summary["rmse_ci95"][1],
                "runtime_median_seconds": mc_summary["runtime"]["median"],
                "runtime_median_ci95_lower": mc_summary["runtime"]["median_ci95"][0],
                "runtime_median_ci95_upper": mc_summary["runtime"]["median_ci95"][1],
                "seed_count": mc_seeds,
                "status": "COMPLETED",
            })
        print(
            f"[DONE] {sid}: {len(case_ablation_rows)} ablations, "
            f"quadtree={quadtree_summary['status']}, MC seeds={mc_seeds}",
            flush=True,
        )
        case_records.append({
            "scene_id": sid,
            "triangle_count": case["triangle_count"],
            "sun_azimuth_deg": case["sun_azimuth_deg"],
            "sun_altitude_deg": case["sun_altitude_deg"],
            "dense_reference_rays": case["reference_rays_expected"],
            "dense_reference_fraction": case["reference_fraction"],
            "stage01_json_reference_fraction": case["stage01_reference_fraction"],
            "stage01_to_stage02_reference_delta": abs(
                case["stage01_reference_fraction"] - case["reference_fraction"]
            ),
            "stage02_reference_reproduction_delta": case["reference_reproduction_delta"],
        })

    # Aggregate descriptive summaries across the six fixed test cases.
    aggregate_methods = []
    method_names = sorted(set(row["method"] for row in method_rows))
    for method_name in method_names:
        rows = [row for row in method_rows if row["method"] == method_name]
        errors = [row["absolute_error_to_dense_reference"] for row in rows]
        rays = [row["rays_cast"] for row in rows]
        times = [row["runtime"]["median"] for row in rows]
        adaptive = any(
            row["method_kind"] in {
                "TASER_ACTIVE_INDICATOR_ABLATION",
                "IN_HOUSE_GEOMETRY_AWARE_QUADTREE",
            }
            for row in rows
        )
        aggregate_methods.append({
            "method": method_name,
            "case_count": len(rows),
            "mean_absolute_error_across_cases": float(np.mean(errors)),
            "rmse_across_cases": float(np.sqrt(np.mean(np.asarray(errors) ** 2))),
            "median_absolute_error_across_cases": float(np.median(errors)),
            "mean_rays_across_cases": float(np.mean(rays)),
            "mean_runtime_median_seconds_across_cases": float(np.mean(times)),
            "adaptive_converged_cases": (
                sum(row["status"] == "CONVERGED" for row in rows) if adaptive else None
            ),
            "repeatability_all_cases": all(row.get("repeatability_pass", True) for row in rows),
        })

    repeatable = all(row.get("repeatability_pass", True) for row in method_rows)
    complete_method_coverage = (
        len(case_records) == 6
        and len(ablation_rows) == 6 * len(ABLATIONS)
        and len(mc_raw_rows) == 6 * len(MC_BUDGETS) * mc_seeds
    )
    stage02_reproduced = all(
        row["stage02_reference_reproduction_delta"] <= 1e-12
        for row in case_records
    )
    passed = complete_method_coverage and repeatable and stage02_reproduced and not failures

    manifest = {
        "classification": "REAL_LIDAR_COMPARATIVE_BENCHMARK_AND_ACTIVE_ABLATION",
        "stage": "03_competitive_method_comparison_and_active_indicator_ablation",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "branch": os.environ.get("GITHUB_REF_NAME", "local"),
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__,
        "input_provenance": {
            "stage02_accuracy_csv": str(Path(stage02_accuracy_csv)),
            "stage02_accuracy_csv_sha256": _sha256_file(Path(stage02_accuracy_csv)),
            "reference_selection": "uniform_fraction from stage02_accuracy_by_case.csv",
        },
        "design": {
            "real_lidar_cases": len(case_records),
            "deterministic_timed_repetitions_per_method_case": repeats,
            "warmups_per_deterministic_method_case": warmups,
            "monte_carlo_independent_seeds_per_case_budget": mc_seeds,
            "monte_carlo_budgets": list(MC_BUDGETS),
            "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
            "bootstrap_confidence_level": 0.95,
            "active_ablation_configurations": {
                name: list(weights) for name, weights in ABLATIONS.items()
            },
            "unavailable_ablation_configurations": UNAVAILABLE_ABLATIONS,
            "reference": (
                "Dense uniform midpoint result stored by Stage 01/02 on the same "
                "DSM-derived mesh and ray model; a numerical reference, not field ground truth."
            ),
            "quadtree_description": (
                "In-house midpoint quadtree using a projected-occluder-footprint safeguard "
                "and largest local area-error priority. It is not a third-party or state-of-the-art implementation."
            ),
            "statistical_inference": (
                "No inferential p-values across the six selected sites/cases are reported. "
                "Monte Carlo seed distributions quantify random-sampling variability conditional "
                "on each fixed geometry and numerical reference; they are not independent site samples."
            ),
            "uq_component_status": (
                "U_C is identically zero in the current TASER core; no U-only or full four-component "
                "U/B/D/I ablation is claimed."
            ),
        },
        "cases": case_records,
        "ablations": ablation_rows,
        "methods": method_rows,
        "monte_carlo_budget_summaries": [
            item for item in budget_rows if item["method"] == "MonteCarlo"
        ],
        "budget_comparison_summaries": budget_rows,
        "aggregate_method_summaries": aggregate_methods,
        "failures": failures,
        "acceptance": {
            "six_real_cases_completed": len(case_records) == 6,
            "at_least_20_deterministic_timing_repeats": all(
                row.get("repetitions", 0) >= 20 for row in method_rows
            ),
            "at_least_30_monte_carlo_seeds": mc_seeds >= 30,
            "stage02_dense_reference_reproduced_exactly": stage02_reproduced,
            "deterministic_methods_repeat_identically": repeatable,
            "all_method_budgets_and_seeds_completed": complete_method_coverage,
            "passed": bool(passed),
        },
        "limitations": [
            "The dense uniform reference uses the same DSM-derived mesh and ray model; it is not independent physical ground truth.",
            "The six cases are the fixed Stage-01 sites and solar directions; they are not a random sample of all environments.",
            "The geometry-aware quadtree is an in-house comparator, not an externally validated or state-of-the-art implementation.",
            "U_C is not implemented; U-related ablation cells remain unavailable.",
            "I_C is a supplied normalized relevance scalar, not a physical QoI sensitivity derivative.",
            "B_C is a mixed-child sample proxy; D_C is a parent/child discrepancy estimator, not a guaranteed error bound.",
            "Runtime measurements describe this GitHub-hosted runner and software environment, not pinned dedicated hardware.",
            "Triangle-test counts, BVH node visits and process peak RSS are not instrumented by the current ray-tracing core.",
            "No time-synchronized field-shadow, irradiance, electrical power or energy-yield measurements are included.",
        ],
        "passed": bool(passed),
    }

    _write_csv(output_dir / "stage03_deterministic_method_measurements.csv", raw_rows)
    _write_csv(output_dir / "stage03_monte_carlo_seed_measurements.csv", mc_raw_rows)
    _write_csv(output_dir / "stage03_method_summary.csv", method_rows)
    _write_csv(output_dir / "stage03_ablation_summary.csv", ablation_rows)
    _write_csv(output_dir / "stage03_budget_comparison.csv", budget_rows)
    (output_dir / "stage03_summary.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _write_report(output_dir / "STAGE03_COMPARATIVE_ABLATION_REPORT.md", manifest)
    _write_ablation_svg(output_dir / "stage03_ablation_error_and_rays.svg", aggregate_methods)
    _write_budget_svg(output_dir / "stage03_mc_budget_error.svg", budget_rows)

    if not passed:
        raise RuntimeError("Stage-03 execution failed one or more reproducibility/coverage gates")
    return manifest


def _write_report(path, data):
    lines = [
        "# TASER Stage 03 — Comparative Benchmark and Active-Indicator Ablation",
        "",
        f"**Execution status: {'PASS' if data['passed'] else 'FAIL'}**",
        "",
        "## Protocol",
        "",
        f"- Fixed real-LiDAR cases: {len(data['cases'])} (three AHN4 and three Glacier Peak solar directions).",
        f"- Deterministic methods: {data['design']['deterministic_timed_repetitions_per_method_case']} measured timings per method/case after {data['design']['warmups_per_deterministic_method_case']} unmeasured warm-ups.",
        f"- Monte Carlo: {data['design']['monte_carlo_independent_seeds_per_case_budget']} independent seeds per case and per budget.",
        f"- MC/fixed-grid budgets: {', '.join(str(x) for x in data['design']['monte_carlo_budgets'])} rays (the fixed grid uses the largest square not exceeding the requested budget).",
        "- Same Stage-02 DSM mesh, receiver rectangle, sun vector and maximum ray distance are used by all compared methods within a case.",
        "- Runtime intervals: 95% percentile bootstrap; Monte Carlo error intervals are conditional on random seeds for each fixed geometry.",
        "",
        "### Reference and inference boundary",
        "",
        "The numerical reference is the UniformMidpointGrid fraction in the Stage-02 statistical CSV, recomputed from the exact serialized DSM arrays. This controls the Stage-01 float64 versus Stage-02 float32-serialization discrepancy. It is not field ground truth. Monte Carlo seed replicates characterize random-sampling variability conditional on each fixed geometry; they are not independent sites. No inferential p-values are reported across the six selected cases.",
        "",
        "## Active B/D/I ablation",
        "",
        "The following configurations are executable. Weight order is (U,B,D,I).",
        "",
        "| Configuration | Weights | Cases | Mean absolute difference from dense reference | Mean rays | Mean median runtime (s) | Converged cases |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for name in [f"TASER_{key}" for key in ABLATIONS]:
        rows = [x for x in data["ablations"] if x["method"] == name]
        errors = [x["absolute_error_to_dense_reference"] for x in rows]
        rays = [x["rays_cast"] for x in rows]
        times = [x["runtime"]["median"] for x in rows]
        conv = sum(x["status"] == "CONVERGED" for x in rows)
        weights = json.dumps(rows[0]["score_weights_U_B_D_I"])
        lines.append(
            f"| {name} | weights={weights} | {len(rows)} | {np.mean(errors):.8f} | "
            f"{np.mean(rays):.0f} | {np.mean(times):.4f} | {conv}/6 |"
        )
    lines += [
        "",
        "### Ablations not executable",
        "",
        "| Configuration | Reason |",
        "|---|---|",
    ]
    for name, reason in UNAVAILABLE_ABLATIONS.items():
        lines.append(f"| {name} | {reason} |")
    lines += [
        "",
        "A full U/B/D/I ablation is not claimed. U is identically zero in the current implementation; B, D and I are active but have different semantics and limitations. B is a mixed-child sample proxy, D is a parent/child discrepancy estimator, and I is a supplied normalized scalar rather than a physical QoI derivative.",
        "",
        "## Competitor comparison across six cases",
        "",
        "| Method | Mean absolute difference | RMSE across cases | Mean rays | Mean median runtime (s) | Adaptive converged cases |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in data["aggregate_method_summaries"]:
        conv = "—" if item["adaptive_converged_cases"] is None else str(item["adaptive_converged_cases"]) + "/" + str(item["case_count"])
        lines.append(
            f"| {item['method']} | {item['mean_absolute_error_across_cases']:.8f} | "
            f"{item['rmse_across_cases']:.8f} | {item['mean_rays_across_cases']:.0f} | "
            f"{item['mean_runtime_median_seconds_across_cases']:.4f} | {conv} |"
        )
    lines += [
        "",
        "## Fixed-budget and Monte Carlo results",
        "",
        "The detailed budget-by-case results and all individual MC seeds are stored in CSV files. The MC table below pools the conditional absolute errors across the six fixed cases by budget; this is a descriptive summary and not a spatially independent site-level inferential estimate.",
        "",
        "| Budget (rays) | MC seed observations | Mean absolute error | Mean RMSE within case |",
        "|---:|---:|---:|---:|",
    ]
    for budget in data["design"]["monte_carlo_budgets"]:
        subset = [
            x for x in data["monte_carlo_budget_summaries"] if x["budget"] == budget
        ]
        lines.append(
            f"| {budget} | {sum(x['seed_count'] for x in subset)} | "
            f"{np.mean([x['mae'] for x in subset]):.8f} | "
            f"{np.mean([x['rmse'] for x in subset]):.8f} |"
        )
    lines += [
        "",
        "## Per-case metadata and exact reference",
        "",
        "| Case | Azimuth | Altitude | Triangles | Dense rays | Dense fraction | Stage-02 reproduction Δ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for x in data["cases"]:
        lines.append(
            f"| {x['scene_id']} | {x['sun_azimuth_deg']:.0f}° | {x['sun_altitude_deg']:.0f}° | "
            f"{x['triangle_count']} | {x['dense_reference_rays']} | "
            f"{x['dense_reference_fraction']:.9f} | {x['stage02_reference_reproduction_delta']:.3g} |"
        )
    lines += [
        "",
        "## Acceptance outcome",
        "",
    ]
    for key, value in data["acceptance"].items():
        if key == "passed":
            continue
        lines.append(f"- {key}: **{'PASS' if value else 'FAIL'}**")
    lines += [
        "",
        f"**Overall execution status: {'PASS' if data['passed'] else 'FAIL'}.** PASS indicates complete and reproducible execution, not algorithmic superiority.",
        "",
        "## Limitations",
        "",
    ]
    lines.extend("- " + item for item in data["limitations"])
    lines += [
        "",
        "## Reproducibility",
        "",
        f"- Commit: {data['commit_sha']}",
        f"- Branch: {data['branch']}",
        f"- Python: {data['python'].split()[0]}",
        f"- NumPy: {data['numpy']}",
        "- Raw deterministic timed runs: stage03_deterministic_method_measurements.csv.",
        "- Raw Monte Carlo seeds: stage03_monte_carlo_seed_measurements.csv.",
        "- Per-method summary: stage03_method_summary.csv.",
        "- Active-indicator ablation: stage03_ablation_summary.csv.",
        "- Fixed-grid/Monte Carlo budget comparison: stage03_budget_comparison.csv.",
        "",
    ]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def _write_ablation_svg(path, methods):
    chosen = [
        x for x in methods
        if x["method"].startswith("TASER_")
        or x["method"] == "GeometryAwareAdaptiveQuadtree"
        or x["method"] == "UniformDenseReference"
    ]
    width, height = 1240, 720
    left, top, plot_w, plot_h = 120, 80, 1040, 500
    max_error = max((x["mean_absolute_error_across_cases"] for x in chosen), default=0.01)
    max_error = max(max_error, 1e-8) * 1.15
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="620" y="38" text-anchor="middle" font-family="sans-serif" font-size="23" font-weight="bold">Stage 03 — Active B/D/I Ablation and Competitors</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#333"/>',
        '<text x="28" y="340" transform="rotate(-90 28 340)" text-anchor="middle" font-family="sans-serif" font-size="15">Mean absolute difference from dense reference</text>',
        '<text x="640" y="620" text-anchor="middle" font-family="sans-serif" font-size="14">Mean ray count across six fixed real-LiDAR cases (log scale)</text>',
    ]
    for tick in range(6):
        value = max_error * tick / 5
        y = top + plot_h - (value / max_error) * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="#e6e6e6"/>')
        parts.append(f'<text x="{left-10}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{value:.5g}</text>')
    min_log = 1.0
    max_log = math.log10(max(max(x["mean_rays_across_cases"] for x in chosen), 10))
    colors = ["#176b87", "#d18b2c", "#568b54", "#875c9e", "#8b5a2b", "#327f8e", "#b05252", "#595959", "#3b6ea8"]
    for index, item in enumerate(chosen):
        xval = math.log10(max(item["mean_rays_across_cases"], 1))
        x = left + (xval-min_log)/max(max_log-min_log, 1e-9)*plot_w
        y = top + plot_h - item["mean_absolute_error_across_cases"]/max_error*plot_h
        color = colors[index % len(colors)]
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{color}"/>')
        label = item["method"].replace("TASER_", "")
        parts.append(f'<text x="{x+9:.1f}" y="{y-8:.1f}" font-family="sans-serif" font-size="11">{label}</text>')
    parts += [
        '<text x="620" y="685" text-anchor="middle" font-family="sans-serif" font-size="11">Lower is better for both axes. Dense reference is a same-mesh numerical comparator, not field truth.</text>',
        "</svg>",
    ]
    Path(path).write_text("\n".join(parts), encoding="utf-8")


def _write_budget_svg(path, budget_rows):
    mc = [x for x in budget_rows if x["method"] == "MonteCarlo"]
    budgets = sorted(set(x["requested_budget"] for x in mc))
    if not mc or not budgets:
        return
    grouped = []
    for budget in budgets:
        rows = [x for x in mc if x["requested_budget"] == budget]
        grouped.append((budget, float(np.mean([x["rmse"] for x in rows]))))
    width, height, left, top, plot_w, plot_h = 1000, 620, 100, 70, 820, 420
    xmax = math.log10(max(budgets))
    max_error = max(x[1] for x in grouped) * 1.15
    p = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="500" y="35" text-anchor="middle" font-family="sans-serif" font-size="22" font-weight="bold">Monte Carlo — Conditional RMSE vs Ray Budget</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#333"/>',
        '<text x="25" y="300" transform="rotate(-90 25 300)" text-anchor="middle" font-family="sans-serif" font-size="14">Mean RMSE vs dense numerical reference</text>',
    ]
    for tick in range(6):
        val = max_error*tick/5
        y = top+plot_h-val/max_error*plot_h
        p.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="#e5e5e5"/>')
        p.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{val:.5g}</text>')
    points=[]
    for budget, error in grouped:
        x=left+math.log10(budget)/xmax*plot_w
        y=top+plot_h-error/max_error*plot_h
        points.append((x,y))
        p.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#176b87"/>')
        p.append(f'<text x="{x:.1f}" y="{top+plot_h+24}" text-anchor="middle" font-family="sans-serif" font-size="12">{budget}</text>')
    if points:
        p.insert(4, '<polyline points="'+" ".join(f"{x:.1f},{y:.1f}" for x,y in points)+'" fill="none" stroke="#176b87" stroke-width="2"/>')
    p += [
        '<text x="500" y="590" text-anchor="middle" font-family="sans-serif" font-size="11">30 independent random seeds per fixed case and budget; not independent terrain sites.</text>',
        "</svg>",
    ]
    Path(path).write_text("\n".join(p), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ahn-dir", type=Path, required=True)
    parser.add_argument("--mountain-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=DETERMINISTIC_REPEATS)
    parser.add_argument("--warmups", type=int, default=WARMUPS)
    parser.add_argument("--mc-seeds", type=int, default=MONTE_CARLO_SEEDS)
    parser.add_argument("--stage02-accuracy-csv", type=Path, required=True)
    args = parser.parse_args()
    result = run_stage03(
        args.ahn_dir, args.mountain_dir, args.output_dir,
        repeats=args.repeats, warmups=args.warmups, mc_seeds=args.mc_seeds,
        stage02_accuracy_csv=args.stage02_accuracy_csv,
    )
    print(
        f"STAGE03 {'PASS' if result['passed'] else 'FAIL'} — "
        f"{len(result['cases'])} real LiDAR cases, "
        f"{len(result['ablations'])} ablation summaries, "
        f"{result['design']['monte_carlo_independent_seeds_per_case_budget']} MC seeds per case/budget",
        flush=True,
    )


if __name__ == "__main__":
    main()
