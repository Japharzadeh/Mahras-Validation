from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

import numpy as np

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "enschede_centre",
    "enschede_rigtersbleek",
    "tollebeek_rural",
    "glacier_peak_az045_el20",
    "glacier_peak_az090_el10",
    "glacier_peak_az225_el10",
}


def load_cases(results_dir):
    cases_dir = results_dir / "cases"
    found = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in cases_dir.glob("*.json")}
    if set(found) != EXPECTED:
        raise SystemExit(f"Expected exactly six cases; missing={sorted(EXPECTED-set(found))}, extra={sorted(set(found)-EXPECTED)}")
    return [found[name] for name in sorted(EXPECTED)]


def error_metrics(values):
    values = np.asarray(values, dtype=np.float64)
    return {
        "n": int(len(values)),
        "MAE": float(np.mean(np.abs(values))),
        "RMSE": float(np.sqrt(np.mean(np.square(values)))),
        "maximum_absolute_difference": float(np.max(np.abs(values))),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    results_dir = args.results_dir.resolve()
    results_dir.mkdir(parents=True, exist_ok=True)
    cases = load_cases(results_dir)
    A_diff = [c["difference_geos_vs_stage02_reference_fraction"] for c in cases]
    AB_diff = [c["boundary_quadtree_B_only"]["shadow_fraction"] - c["geos_union_shadow_fraction"] for c in cases]
    gm_cases = [c for c in cases if c["genz_malik"]["status"] == "converged"]
    gm_diff = [c["genz_malik"]["shadow_fraction"] - c["geos_union_shadow_fraction"] for c in gm_cases]
    switch_samples = sum(c["boundary_detector"]["boundary_samples"] for c in cases)
    switches = sum(c["boundary_detector"]["state_switches"] for c in cases)
    disagreements = sum(c["boundary_detector"]["union_vs_individual_disagreements"] for c in cases)
    metrics = {
        "A_GEos_vs_Stage02_dense_uniform_reference": error_metrics(A_diff),
        "A_plus_B_boundary_quadtree_vs_A_GEos": error_metrics(AB_diff),
        "A_plus_B_max_unresolved_area_bound_fraction": max(c["boundary_quadtree_B_only"]["error_upper_bound_fraction"] for c in cases),
        "Genz_Malik_vs_A_GEos_nonempty_domains": error_metrics(gm_diff),
        "Genz_Malik_nonempty_case_count": len(gm_cases),
        "Genz_Malik_all_nonempty_runs_converged": all(c["genz_malik"]["status"] == "converged" for c in gm_cases),
        "Genz_Malik_function_evaluations": {
            "minimum": min(c["genz_malik"]["indicator_evaluations"] for c in gm_cases),
            "median": float(statistics.median(c["genz_malik"]["indicator_evaluations"] for c in gm_cases)),
            "maximum": max(c["genz_malik"]["indicator_evaluations"] for c in gm_cases),
        },
        "boundary_normal_offset_consistency": {
            "samples": switch_samples,
            "observed_switches": switches,
            "switch_rate": switches / switch_samples if switch_samples else 0.0,
            "union_vs_individual_membership_mismatches": disagreements,
        },
        "timing_repetition_counts": {
            c["scene_id"]: {
                "GEOS_repetitions": c["geos_union_runtime_summary"]["n"],
                "Genz_Malik_repetitions": c["genz_malik"]["runtime_summary"]["n"],
                "boundary_probe_repetitions": c["boundary_detector"]["runtime_seconds_summary"]["n"],
            }
            for c in cases
        },
    }
    rows = []
    raw_rows = []
    for c in cases:
        sid = c["scene_id"]
        for obs in c.get("geos_union_raw_observations", []):
            raw_rows.append({
                "scene_id": sid, "method": "A_GEos_project_clip_union",
                "repetition": obs["repetition"], "runtime_seconds": obs["runtime_seconds"],
                "estimate_fraction": obs["union_area_m2"] / c["receiver_area_m2"],
                "secondary_fraction": obs["sum_triangle_areas_m2"] / c["receiver_area_m2"],
                "function_evaluations": "", "subdivisions": "", "estimated_error_fraction": "",
                "status": "valid" if obs["union_valid"] else "invalid",
            })
        for obs in c["boundary_detector"].get("raw_observations", []):
            raw_rows.append({
                "scene_id": sid, "method": "B_boundary_normal_probe",
                "repetition": obs["repetition"], "runtime_seconds": obs["runtime_seconds"],
                "estimate_fraction": "", "secondary_fraction": obs["switch_rate"],
                "function_evaluations": obs["boundary_samples"], "subdivisions": "",
                "estimated_error_fraction": "", "status": f"switches={obs['state_switches']};mismatches={obs['union_vs_individual_disagreements']}",
            })
        b = c["boundary_quadtree_B_only"]
        raw_rows.append({
            "scene_id": sid, "method": "AplusB_boundary_quadtree",
            "repetition": 1, "runtime_seconds": b["runtime_seconds"],
            "estimate_fraction": b["shadow_fraction"], "secondary_fraction": "",
            "function_evaluations": b["indicator_evaluations"], "subdivisions": b["cells_processed"],
            "estimated_error_fraction": b["error_upper_bound_fraction"], "status": f"depth={b['maximum_depth']}",
        })
        for obs in c["genz_malik"].get("raw_observations", []):
            raw_rows.append({
                "scene_id": sid, "method": "Genz_Malik_cubature",
                "repetition": obs["repetition"], "runtime_seconds": obs["runtime_seconds"],
                "estimate_fraction": obs["shadow_fraction"], "secondary_fraction": "",
                "function_evaluations": obs["indicator_evaluations"], "subdivisions": obs["subdivisions"],
                "estimated_error_fraction": obs["estimated_error_fraction"], "status": obs["status"],
            })
    for c in cases:
        b = c["boundary_quadtree_B_only"]
        gm = c["genz_malik"]
        rows.append({
            "scene_id": c["scene_id"],
            "triangles": c["triangle_count"],
            "cell_size_m": c["cell_size_m"],
            "stage02_uniform_reference_fraction": c["stage02_uniform_reference_fraction"],
            "naive_footprint_sum_fraction": c["sum_of_triangle_footprint_fraction"],
            "A_geos_union_fraction": c["geos_union_shadow_fraction"],
            "A_abs_difference_vs_stage02": c["absolute_difference_geos_vs_stage02_reference_fraction"],
            "A_overlap_reduction_percent": c["overlap_reduction_vs_naive_sum_percent"],
            "AplusB_quadtree_fraction": b["shadow_fraction"],
            "AplusB_abs_difference_vs_A": abs(b["shadow_fraction"] - c["geos_union_shadow_fraction"]),
            "AplusB_unresolved_area_bound_fraction": b["error_upper_bound_fraction"],
            "AplusB_max_depth": b["maximum_depth"],
            "AplusB_indicator_evaluations": b["indicator_evaluations"],
            "AplusB_runtime_seconds": b["runtime_seconds"],
            "boundary_samples": c["boundary_detector"]["boundary_samples"],
            "boundary_switches": c["boundary_detector"]["state_switches"],
            "boundary_membership_mismatches": c["boundary_detector"]["union_vs_individual_disagreements"],
            "GenzMalik_fraction": gm["shadow_fraction"],
            "GenzMalik_status": gm["status"],
            "GenzMalik_abs_difference_vs_A": gm["error_to_geos_union_fraction"],
            "GenzMalik_estimated_error_fraction": gm["estimated_error_fraction"],
            "GenzMalik_function_evaluations": gm["indicator_evaluations"],
            "GenzMalik_subdivisions": gm["subdivisions"],
            "GenzMalik_runtime_median_seconds": gm["runtime_summary"]["median"],
            "GenzMalik_runtime_repetitions": gm["runtime_summary"]["n"],
            "GEOS_project_clip_union_runtime_median_seconds": c["geos_union_runtime_summary"]["median"],
            "GEOS_runtime_repetitions": c["geos_union_runtime_summary"]["n"],
        })
    (results_dir / "stage04_aggregate_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    with (results_dir / "stage04_raw_measurements.csv").open("w", newline="", encoding="utf-8") as f:
        raw_fields = ["scene_id", "method", "repetition", "runtime_seconds", "estimate_fraction", "secondary_fraction", "function_evaluations", "subdivisions", "estimated_error_fraction", "status"]
        w = csv.DictWriter(f, fieldnames=raw_fields)
        w.writeheader(); w.writerows(raw_rows)
    with (results_dir / "stage04_case_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    bundle = {
        "schema_version": "1.1",
        "classification": "REAL_LIDAR_GEOMETRY_DERIVED_FROM_STAGE02_INPUTS",
        "provenance": {
            "stage02_run_id": 47152227334,
            "stage02_artifact_id": 15751272065,
            "stage02_commit": "6cc3795143a8ac33c748451d7224455cb697c373",
            "stage03_run_id": 47162466917,
            "stage03_artifact_id": 15761828992,
            "stage03_commit": "cebe359f4815c66971d203208841f4cecff35d4c",
        },
        "method_definitions": {
            "A": "Project and clip every opaque DSM triangle footprint, then dissolve all overlapping polygons with GEOS unary_union. This is the piecewise-planar projected-geometry reference, subject to floating-point geometry operations.",
            "B": "Use the boundary of A's GEOS union to direct quadtree subdivision. Cells not intersecting the boundary have constant indicator and are classified from an interior point. Terminal boundary cells use midpoint classification and contribute their full area to a conservative unresolved-area bound.",
            "A_plus_B": "Combined estimator: GEOS projected-union geometry A plus B's boundary-guided quadtree integration of the union indicator. The reported A+B fraction is the quadtree estimate, not the exact GEOS union fraction.",
            "boundary_normal_probe": "Separate internal consistency diagnostic: sample offset pairs on both sides of the GEOS union boundary and compare union membership with membership in individual clipped footprint polygons. It is not a ray-tracing or field validation.",
            "Genz_Malik": "SciPy scipy.integrate.cubature(rule='genz-malik') applied to the same binary projected-union indicator; reported convergence is not a universal error guarantee for discontinuous integrands.",
        },
        "aggregate_metrics": metrics,
        "cases": cases,
    }
    (results_dir / "stage04_geometry_corrections.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    input_files = []
    for subdir in (ROOT / "inputs" / "ahn-results", ROOT / "inputs" / "mountain-results"):
        for path in sorted(subdir.rglob("*_real_geometry.json")):
            stem = path.name.removesuffix("_real_geometry.json")
            companions = [path, path.with_name(stem + "_dsm_local.npz")]
            for item in companions:
                if not item.is_file():
                    raise FileNotFoundError(f"Missing reproducibility input: {item}")
                input_files.append({
                    "path": item.relative_to(ROOT / "inputs").as_posix(),
                    "sha256": hashlib.sha256(item.read_bytes()).hexdigest(),
                    "size_bytes": item.stat().st_size,
                })
    accuracy_csv = ROOT / "inputs" / "statistical-results" / "stage02_accuracy_by_case.csv"
    input_files.append({
        "path": accuracy_csv.relative_to(ROOT / "inputs").as_posix(),
        "sha256": hashlib.sha256(accuracy_csv.read_bytes()).hexdigest(),
        "size_bytes": accuracy_csv.stat().st_size,
    })
    if len(input_files) != 13:
        raise RuntimeError(f"Expected 13 input assets (6 JSON + 6 NPZ + 1 reference CSV), got {len(input_files)}")
    (results_dir / "stage04_input_manifest.json").write_text(json.dumps(input_files, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
