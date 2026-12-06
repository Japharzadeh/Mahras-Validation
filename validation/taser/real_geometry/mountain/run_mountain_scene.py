"""Run TASER on high-relief NOAA-hosted USGS Glacier Peak LiDAR."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.taser.real_geometry.pipeline import (
    build_triangles_from_dsm,
    choose_clear_receiver,
    load_laz_grid,
    run_scene,
    sun_vector_grid_azimuth,
)
from view.solar_shadow_geometry import prepare_triangle_bvh

SUN_SCAN_AZIMUTHS_DEG = tuple(float(value) for value in range(0, 360, 45))
SUN_SCAN_ALTITUDES_DEG = (10.0, 20.0, 30.0, 40.0)
SELECTED_SUN_CASE_COUNT = 3
MIN_TERRAIN_SLOPE_P95_DEG = 12.0
MIN_TERRAIN_RELIEF_P95_P05_M = 30.0
MAX_REFERENCE_DIFFERENCE = 0.005
MIN_PARTIAL_SHADOW_CASES = 2
MAX_SATURATED_CASES = 1


def evaluate_mountain_acceptance(runs: list[dict], failures: list[dict]) -> dict:
    """Apply case-wise numerical gates and portfolio-level sun-direction coverage."""
    core_quality = all(
        item.get("terrain_ok") and item.get("converged")
        and item.get("numerical_agreement_ok")
        for item in runs
    )
    partial_count = sum(bool(item.get("partial_shadow_context_ok")) for item in runs)
    saturated_count = sum(
        float(item.get("taser_shadow_fraction", 0.0)) <= 0.05
        or float(item.get("taser_shadow_fraction", 0.0)) >= 0.95
        for item in runs
    )
    complete = len(runs) == SELECTED_SUN_CASE_COUNT and not failures
    return {
        "complete_sun_case_set": complete,
        "all_cases_pass_core_quality_gates": core_quality,
        "partial_shadow_case_count": int(partial_count),
        "minimum_partial_shadow_cases_required": MIN_PARTIAL_SHADOW_CASES,
        "saturated_case_count": int(saturated_count),
        "maximum_saturated_cases_allowed": MAX_SATURATED_CASES,
        "passed": (
            complete and core_quality
            and partial_count >= MIN_PARTIAL_SHADOW_CASES
            and saturated_count <= MAX_SATURATED_CASES
        ),
    }


def select_sun_cases(screen_results: list[dict]) -> list[dict]:
    """Select two distinct partial-shadow directions and one saturation control.

    The direction grid is fixed before inspecting full-resolution TASER results.
    Among partial-shadow screens, select fractions closest to 0.5. Prefer
    different azimuths for the first two cases. The third case is an unshaded
    or fully shaded control when available; otherwise use the next distinct
    partial-shadow direction.
    """
    partial = [
        item for item in screen_results
        if item.get("partial_candidate_count", 0) > 0
        and 0.10 <= item.get("selected_pilot_shadow_fraction", -1.0) <= 0.90
    ]
    partial.sort(key=lambda item: (
        abs(float(item["selected_pilot_shadow_fraction"]) - 0.5),
        -int(item["partial_candidate_count"]),
        float(item["solar_altitude_deg"]),
        float(item["solar_azimuth_deg"]),
    ))
    chosen: list[dict] = []
    used_azimuths: set[float] = set()
    for item in partial:
        az = float(item["solar_azimuth_deg"])
        if az in used_azimuths:
            continue
        chosen.append(item)
        used_azimuths.add(az)
        if len(chosen) == 2:
            break
    if len(chosen) < 2:
        for item in partial:
            key = (float(item["solar_azimuth_deg"]), float(item["solar_altitude_deg"]))
            if any(
                key == (float(other["solar_azimuth_deg"]), float(other["solar_altitude_deg"]))
                for other in chosen
            ):
                continue
            chosen.append(item)
            if len(chosen) == 2:
                break
    if len(chosen) < 2:
        raise RuntimeError(
            "Pre-screen found fewer than two partial-shadow solar directions "
            "on the selected real mountain tile; extend the predeclared scan grid."
        )

    saturated = [
        item for item in screen_results
        if float(item.get("selected_pilot_shadow_fraction", -1.0)) <= 0.05
        or float(item.get("selected_pilot_shadow_fraction", -1.0)) >= 0.95
    ]
    saturated.sort(key=lambda item: (
        0 if float(item["selected_pilot_shadow_fraction"]) <= 0.05 else 1,
        float(item["solar_altitude_deg"]),
        float(item["solar_azimuth_deg"]),
    ))
    if saturated:
        control = next(
            (
                item for item in saturated
                if float(item["solar_azimuth_deg"]) not in used_azimuths
            ),
            saturated[0],
        )
    else:
        remaining = [
            item for item in partial
            if (
                float(item["solar_azimuth_deg"]),
                float(item["solar_altitude_deg"]),
            ) not in {
                (float(other["solar_azimuth_deg"]), float(other["solar_altitude_deg"]))
                for other in chosen
            }
        ]
        if not remaining:
            raise RuntimeError("Pre-screen has no third distinct solar direction")
        control = remaining[0]

    chosen.append(control)
    return chosen


def screen_sun_direction_grid(
    input_path: Path,
    *,
    roi_center_wgs84: tuple[float, float],
    roi_width_m: float,
    cell_size_m: float,
    receiver_half_width_m: float,
    receiver_height_m: float,
    max_receiver_ground_relief_m: float = 2.0,
    candidate_spacing_m: float = 20.0,
) -> tuple[list[dict], dict]:
    """Screen a predeclared azimuth/altitude grid once on the real LiDAR mesh."""
    dsm, ground, x_centres, y_centres, source = load_laz_grid(
        input_path,
        roi_width_m=roi_width_m,
        cell_size_m=cell_size_m,
        roi_center_wgs84=roi_center_wgs84,
    )
    triangles = build_triangles_from_dsm(
        dsm, x_centres, y_centres, 0.0, 0.0, 0.0
    )
    if len(triangles) < 2:
        raise RuntimeError("Mountain pre-screen produced too few DSM triangles")
    prepared_bvh = prepare_triangle_bvh(triangles)
    records: list[dict] = []
    for altitude in SUN_SCAN_ALTITUDES_DEG:
        for azimuth in SUN_SCAN_AZIMUTHS_DEG:
            case_name = f"az{int(azimuth):03d}_el{int(altitude):02d}"
            try:
                sun = sun_vector_grid_azimuth(azimuth, altitude)
                receiver = choose_clear_receiver(
                    dsm, ground, x_centres, y_centres,
                    half_width_m=receiver_half_width_m,
                    receiver_height_m=receiver_height_m,
                    cell_size_m=cell_size_m,
                    max_ground_relief_m=max_receiver_ground_relief_m,
                    occluder_triangles_global=triangles,
                    sun_direction=sun,
                    screen_max_distance_m=roi_width_m * 2.0,
                    screen_samples_per_axis=9,
                    candidate_spacing_m=candidate_spacing_m,
                    prepared_bvh_global=prepared_bvh,
                )
                records.append({
                    "case_name": case_name,
                    "solar_azimuth_deg": float(azimuth),
                    "solar_altitude_deg": float(altitude),
                    "selected_pilot_shadow_fraction": float(
                        receiver.get("pilot_shadow_fraction_9x9", -1.0)
                    ),
                    "partial_candidate_count": int(
                        receiver.get("partial_shadow_candidate_count_9x9", 0.0)
                    ),
                    "eligible_candidate_patch_count": int(
                        receiver.get("candidate_patch_count", 0.0)
                    ),
                    "selected_receiver_xy_m": [
                        float(receiver["receiver_x_m"]),
                        float(receiver["receiver_y_m"]),
                    ],
                    "selection_strategy": receiver.get("selection_strategy"),
                    "status": "SCREENED",
                })
            except Exception as exc:
                records.append({
                    "case_name": case_name,
                    "solar_azimuth_deg": float(azimuth),
                    "solar_altitude_deg": float(altitude),
                    "status": "SCREEN_FAILED",
                    "error": f"{type(exc).__name__}: {exc}",
                })
    screening = {
        "grid_azimuths_deg": list(SUN_SCAN_AZIMUTHS_DEG),
        "grid_altitudes_deg": list(SUN_SCAN_ALTITUDES_DEG),
        "direction_count": len(records),
        "roi_center_wgs84": list(roi_center_wgs84),
        "roi_width_m": roi_width_m,
        "cell_size_m": cell_size_m,
        "receiver_half_width_m": receiver_half_width_m,
        "candidate_spacing_m": candidate_spacing_m,
        "screen_samples_per_axis": 9,
        "screening_classification": "PRESELECTION_ONLY_NOT_ACCURACY_VALIDATION",
        "source_terrain_metrics": source.get("terrain_metrics"),
        "directions": records,
    }
    return records, screening


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_mountain_validation(
    input_path: Path | None,
    selection_path: Path,
    raw_dir: Path,
    output_dir: Path,
    *,
    roi_width_m: float = 500.0,
    cell_size_m: float = 2.0,
    receiver_half_width_m: float = 2.5,
    receiver_height_m: float = 1.8,
    max_rays: int = 400_000,
    reference_samples_axis: int = 256,
) -> dict:
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    selected = selection.get("selected_tile") or {}
    expected_url = selection.get("raw_point_cloud_url")
    if input_path is None:
        relative = selection.get("raw_relative_path")
        if not relative:
            raise RuntimeError("Mountain selection is missing raw_relative_path")
        input_path = raw_dir / relative
    if not input_path.is_file():
        raise FileNotFoundError(f"Selected mountain LAZ file is missing: {input_path}")
    metadata_path = input_path.with_name(input_path.name + ".metadata.json")
    download_meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    if download_meta.get("source_url") != expected_url:
        raise RuntimeError("Downloaded LAZ provenance URL does not match the discovered source")
    if download_meta.get("sha256") != sha256_file(input_path):
        raise RuntimeError("Downloaded LAZ SHA-256 does not match its provenance record")
    if int(download_meta.get("file_size_bytes", -1)) != input_path.stat().st_size:
        raise RuntimeError("Downloaded LAZ size does not match its provenance record")

    lon = float(selection["target"]["longitude"])
    lat = float(selection["target"]["latitude"])
    processing_centre = (
        selection.get("processing_center_wgs84")
        or selected.get("processing_center_wgs84")
        or selected.get("tile_representative_point_wgs84")
        or [lon, lat]
    )
    roi_lon, roi_lat = float(processing_centre[0]), float(processing_centre[1])
    output_dir.mkdir(parents=True, exist_ok=True)
    screen_results, direction_screening = screen_sun_direction_grid(
        input_path,
        roi_center_wgs84=(roi_lon, roi_lat),
        roi_width_m=roi_width_m,
        cell_size_m=cell_size_m,
        receiver_half_width_m=receiver_half_width_m,
        receiver_height_m=receiver_height_m,
        max_receiver_ground_relief_m=2.0,
        candidate_spacing_m=20.0,
    )
    (output_dir / "sun_direction_prescreen.json").write_text(
        json.dumps(direction_screening, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    selected_sun_cases = select_sun_cases(screen_results)
    direction_screening["selected_cases"] = selected_sun_cases
    (output_dir / "sun_direction_prescreen.json").write_text(
        json.dumps(direction_screening, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    runs = []
    failures = []
    for selected_case in selected_sun_cases:
        case_name = selected_case["case_name"]
        azimuth = float(selected_case["solar_azimuth_deg"])
        altitude = float(selected_case["solar_altitude_deg"])
        scene_id = f"glacier_peak_{case_name}"
        print(
            f"[START] {scene_id} file={input_path.name} "
            f"target=({lon:.7f},{lat:.7f})",
            flush=True,
        )
        try:
            result = run_scene(
                input_path,
                output_dir / case_name,
                scene_id=scene_id,
                roi_width_m=roi_width_m,
                cell_size_m=cell_size_m,
                receiver_half_width_m=receiver_half_width_m,
                receiver_height_m=receiver_height_m,
                grid_azimuth_deg=azimuth,
                solar_altitude_deg=altitude,
                max_rays=max_rays,
                reference_samples_axis=reference_samples_axis,
                max_receiver_ground_relief_m=2.0,
                roi_center_wgs84=(roi_lon, roi_lat),
                candidate_spacing_m=20.0,
            )
            terrain = result["source"]["terrain_metrics"]
            source = result["source"]
            actual_roi_centre = source.get("processing_roi_center_wgs84")
            if actual_roi_centre is None:
                raise RuntimeError("Processing ROI centre provenance is missing from the result")
            if (
                abs(float(actual_roi_centre[0]) - roi_lon) > 1e-7
                or abs(float(actual_roi_centre[1]) - roi_lat) > 1e-7
            ):
                raise RuntimeError(
                    "The processed ROI centre does not match the selected tile-contained "
                    f"centre: requested=({roi_lon},{roi_lat}), actual={actual_roi_centre}"
                )
            if source.get("vertical_reference_status") != "declared_in_source_crs":
                raise RuntimeError(
                    "The LAS/LAZ header does not declare a vertical CRS; "
                    "vertical-datum ambiguity is not accepted for mountain validation"
                )
            if source.get("vertical_epsg") is None:
                raise RuntimeError("The LAS/LAZ header vertical CRS has no resolvable EPSG code")
            if not any(
                unit in ("metre", "meter", "metres", "meters")
                for unit in source.get("vertical_units", [])
            ):
                raise RuntimeError("Vertical LAS/LAZ coordinates are not declared in metres")
            usgs_meta = selection.get("usgs_workunit_metadata") or {}
            expected_horiz = str(usgs_meta.get("horiz_crs") or "").strip()
            expected_horiz_name = str(usgs_meta.get("horizontal_crs_name") or "").strip()
            expected_vert = str(usgs_meta.get("vert_crs") or "").strip()
            if expected_horiz:
                if source.get("horizontal_epsg") is None:
                    raise RuntimeError(
                        f"Expected horizontal EPSG:{expected_horiz}, but LAS header CRS "
                        "has no resolvable EPSG identifier"
                    )
                if str(source["horizontal_epsg"]) != expected_horiz:
                    raise RuntimeError(
                        f"Horizontal CRS mismatch: expected EPSG:{expected_horiz}, "
                        f"LAS header={source['horizontal_epsg']}"
                    )
            if expected_horiz_name:
                actual_horiz_name = str(source.get("horizontal_crs_name") or "")
                if actual_horiz_name != expected_horiz_name:
                    raise RuntimeError(
                        f"Horizontal CRS name mismatch: expected {expected_horiz_name!r}, "
                        f"LAS header={actual_horiz_name!r}"
                    )
            if expected_vert and source.get("vertical_epsg") is not None:
                if str(source["vertical_epsg"]) != expected_vert:
                    raise RuntimeError(
                        f"Vertical CRS mismatch: USGS index={expected_vert}, "
                        f"LAZ header={source['vertical_epsg']}"
                    )
            taser = result["taser"]
            comparison = result["comparison"]
            receiver = result["receiver"]
            terrain_ok = (
                terrain["slope_p95_deg"] >= MIN_TERRAIN_SLOPE_P95_DEG
                and terrain["ground_relief_p95_p05_m"] >= MIN_TERRAIN_RELIEF_P95_P05_M
            )
            converged = taser["status"] == "CONVERGED"
            numerical_agreement = (
                comparison["absolute_fraction_difference_to_dense_uniform_reference"]
                <= MAX_REFERENCE_DIFFERENCE
            )
            partial_context = (
                receiver.get("partial_shadow_candidate_count_9x9", 0.0) > 0
                and 0.05 <= taser["shadow_fraction"] <= 0.95
            )
            # Per-case pass means core geometry/terrain/numerical quality only.
            # Partial-shadow coverage is assessed across the full solar-direction set.
            passed = terrain_ok and converged and numerical_agreement
            record = {
                "case": case_name,
                "scene_id": scene_id,
                "azimuth_deg": azimuth,
                "altitude_deg": altitude,
                "terrain_ok": terrain_ok,
                "converged": converged,
                "numerical_agreement_ok": numerical_agreement,
                "partial_shadow_context_ok": partial_context,
                "passed": passed,
                "taser_shadow_fraction": taser["shadow_fraction"],
                "reference_shadow_fraction": result["dense_uniform_numerical_reference"]["shadow_fraction"],
                "absolute_fraction_difference": comparison["absolute_fraction_difference_to_dense_uniform_reference"],
                "taser_rays": taser["rays_cast"],
                "reference_rays": result["dense_uniform_numerical_reference"]["rays_cast"],
                "terrain_slope_p95_deg": terrain["slope_p95_deg"],
                "terrain_relief_p95_p05_m": terrain["ground_relief_p95_p05_m"],
                "receiver_ground_relief_p95_p05_m": receiver["ground_relief_p95_p05_m"],
                "receiver_selection_strategy": receiver.get("selection_strategy"),
            }
            runs.append(record)
            print(
                f"[DONE] {scene_id}: slope_p95={terrain['slope_p95_deg']:.3f}deg "
                f"relief={terrain['ground_relief_p95_p05_m']:.2f}m "
                f"TASER={taser['shadow_fraction']:.6f} "
                f"reference={result['dense_uniform_numerical_reference']['shadow_fraction']:.6f} "
                f"delta={record['absolute_fraction_difference']:.6f} "
                f"status={taser['status']} passed={passed}",
                flush=True,
            )
        except Exception as exc:
            failures.append({
                "case": case_name,
                "error": f"{type(exc).__name__}: {exc}",
            })
            print(f"[FAIL] {scene_id}: {failures[-1]['error']}", flush=True)

    terrain_values = [
        run["terrain_slope_p95_deg"] for run in runs
    ]
    relief_values = [
        run["terrain_relief_p95_p05_m"] for run in runs
    ]
    acceptance = evaluate_mountain_acceptance(runs, failures)
    summary = {
        "classification": "REAL_MOUNTAIN_LIDAR_GEOMETRY_VALIDATION",
        "stage": "01_real_geometry_mountain_extension",
        "dataset": selection["dataset"],
        "workunit": selection.get("dataset_id", selection["dataset"]),
        "source_url": expected_url,
        "raw_file": input_path.name,
        "raw_file_size_bytes": input_path.stat().st_size,
        "raw_file_sha256": sha256_file(input_path),
        "download_provenance": download_meta,
        "selected_tile": selected,
        "target": selection["target"],
        "processing_center_wgs84": [roi_lon, roi_lat],
        "sun_direction_screening": direction_screening,
        "acceptance_thresholds": {
            "terrain_slope_p95_deg_min": MIN_TERRAIN_SLOPE_P95_DEG,
            "terrain_relief_p95_p05_m_min": MIN_TERRAIN_RELIEF_P95_P05_M,
            "max_taser_vs_dense_uniform_abs_fraction_difference": MAX_REFERENCE_DIFFERENCE,
            "taser_status_required": "CONVERGED",
            "partial_shadow_fraction_interval": [0.05, 0.95],
            "minimum_partial_shadow_sun_cases": MIN_PARTIAL_SHADOW_CASES,
            "predeclared_screen_grid_azimuths_deg": list(SUN_SCAN_AZIMUTHS_DEG),
            "predeclared_screen_grid_altitudes_deg": list(SUN_SCAN_ALTITUDES_DEG),
            "maximum_unshaded_or_fully_shaded_sun_cases": MAX_SATURATED_CASES,
            "receiver_ground_relief_p95_p05_m_max": 2.0,
        },
        "terrain_summary": {
            "minimum_slope_p95_deg_across_sun_cases": min(terrain_values) if terrain_values else None,
            "minimum_relief_p95_p05_m_across_sun_cases": min(relief_values) if relief_values else None,
        },
        "runs": runs,
        "sun_case_coverage": acceptance,
        "failures": failures,
        "passed": acceptance["passed"],
        "limitations": [
            "The tested receiver remains horizontal; this does not validate tilted or terrain-conforming PV receivers.",
            "The source mesh is a 2.5D first-return DSM surface, not a watertight solid or complete subsurface terrain model.",
            "A dense uniform ray grid on the same mesh is a numerical reference, not independent observed shadow truth.",
            "No field shadow photographs, irradiance, electrical power or energy-yield measurements are included.",
            "Slope metrics are computed from the class-2 ground grid after a 3x3 neighbourhood mean filter.",
            "One fully unshaded or fully shaded solar direction is allowed as a saturation control; at least two of three directions must have partial shadow.",

        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "mountain_stage01_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if failures or not summary["passed"]:
        raise SystemExit(
            "Mountain geometry validation did not meet all acceptance criteria. "
            "Inspect mountain_stage01_summary.json and per-case outputs."
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path", type=Path)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--roi-width-m", type=float, default=500.0)
    parser.add_argument("--cell-size-m", type=float, default=2.0)
    parser.add_argument("--receiver-half-width-m", type=float, default=2.5)
    parser.add_argument("--receiver-height-m", type=float, default=1.8)
    parser.add_argument("--max-rays", type=int, default=400000)
    parser.add_argument("--reference-samples-axis", type=int, default=256)
    args = parser.parse_args()
    run_mountain_validation(
        args.input_path, args.selection, args.raw_dir, args.output_dir,
        roi_width_m=args.roi_width_m,
        cell_size_m=args.cell_size_m,
        receiver_half_width_m=args.receiver_half_width_m,
        receiver_height_m=args.receiver_height_m,
        max_rays=args.max_rays,
        reference_samples_axis=args.reference_samples_axis,
    )


if __name__ == "__main__":
    main()
