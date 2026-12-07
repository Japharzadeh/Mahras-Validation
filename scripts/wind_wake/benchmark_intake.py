#!/usr/bin/env python3
"""Independent wind/wake benchmark intake and optional Mahras PIV comparison.

The comparison imports the private production engine from --source-root.
Without that checkout, this script only verifies public benchmark archives and
records their schema; it never labels that activity as model validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def file_hash(path: Path) -> dict:
    digest = hashlib.md5()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return {"size_bytes": size, "md5": digest.hexdigest()}


def metric_summary(reference: np.ndarray, prediction: np.ndarray, u_inf: float) -> dict:
    ref = np.asarray(reference, dtype=float)
    pred = np.asarray(prediction, dtype=float)
    mask = np.isfinite(ref) & np.isfinite(pred)
    ref = ref[mask]
    pred = pred[mask]
    if ref.size == 0:
        raise ValueError("No valid PIV/model points remain after masking")
    residual = pred - ref
    rmse = float(np.sqrt(np.mean(residual ** 2)))
    denominator = float(np.sum((ref - np.mean(ref)) ** 2))
    return {
        "n": int(ref.size),
        "bias_ms": float(np.mean(residual)),
        "mae_ms": float(np.mean(np.abs(residual))),
        "rmse_ms": rmse,
        "nrmse_uinf": rmse / float(u_inf),
        "r2": float(1.0 - np.sum(residual ** 2) / denominator) if denominator > 0 else None,
    }


def compare_piv(source_root: Path, piv_path: Path, out_dir: Path) -> dict:
    import h5py
    sys.path.insert(0, str(source_root))
    from wind.core.wake_3d_field import Wake3DField, WakeTurbine
    rotor_diameter = 0.15
    hub_height = 0.125
    hub_speed = 4.88
    ambient_ti = 0.07
    ct_by_yaw = {0: 0.82, 10: 0.78, 20: 0.73, 30: 0.66}
    metrics_rows = []
    centres = []

    with h5py.File(piv_path, "r") as handle:
        for yaw in (0, 10, 20, 30):
            group = handle[f"Yaw_{yaw}"]
            u_group = group["u"]
            u_ref = np.asarray(u_group["avg"], dtype=float)
            x_raw = np.asarray(u_group["x"], dtype=float).reshape(-1)
            y_raw = np.asarray(u_group["y"], dtype=float).reshape(-1)

            if u_ref.shape != (y_raw.size, x_raw.size):
                raise ValueError(f"Yaw {yaw}: PIV velocity and axes do not match")

            # The public HDF5 stores x/y as coordinate vectors without unit labels.
            # The axis magnitude is used for a documented, conservative unit inference.
            if np.nanmax(np.abs(x_raw)) > 3.0:
                x_m = x_raw * rotor_diameter
                y_m = y_raw * rotor_diameter
                axis_units = "D-normalized (inferred from range)"
            else:
                x_m = x_raw
                y_m = y_raw
                axis_units = "metres (inferred from range)"

            X, Y = np.meshgrid(x_m, y_m)
            Z = np.full_like(X, hub_height)
            baseline = hub_speed
            upstream_mask = X < -rotor_diameter
            if np.any(upstream_mask):
                baseline = float(np.nanmedian(u_ref[upstream_mask]))

            yaw_signs = (1, -1) if yaw else (1,)
            for sign in yaw_signs:
                engine = Wake3DField(
                    wind_speed=baseline,
                    wind_direction_deg=0.0,
                    ambient_ti=ambient_ti,
                    air_density=1.2,
                )
                turbine = WakeTurbine(
                    x=0.0, y=0.0, hub_z=hub_height,
                    diameter=rotor_diameter,
                    ct=ct_by_yaw[yaw],
                    ambient_ti=ambient_ti,
                    yaw_deg=float(yaw * sign),
                )
                deficit, _, _ = engine.calculate_single_wake(turbine, X, Y, Z)
                u_pred = baseline * (1.0 - deficit)
                mask = (X >= 0.5 * rotor_diameter) & np.isfinite(u_ref)
                item = metric_summary(u_ref[mask], u_pred[mask], baseline)
                item.update({
                    "piv_yaw_deg": yaw,
                    "model_yaw_deg": yaw * sign,
                    "axis_units_inferred": axis_units,
                    "u_infinity_ms": baseline,
                    "rotor_diameter_m": rotor_diameter,
                    "hub_height_m": hub_height,
                    "ambient_ti": ambient_ti,
                    "ct_used": ct_by_yaw[yaw],
                    "velocity_component": "u (streamwise)",
                })
                metrics_rows.append(item)

                centre_abs_errors = []
                for ix, x_value in enumerate(x_m):
                    if x_value < 2.0 * rotor_diameter:
                        continue
                    measured_deficit = np.maximum(0.0, baseline - u_ref[:, ix])
                    model_deficit = np.maximum(0.0, baseline - u_pred[:, ix])
                    if measured_deficit.sum() <= 1e-10 or model_deficit.sum() <= 1e-10:
                        continue
                    measured_centre = float(np.sum(y_m * measured_deficit) / measured_deficit.sum())
                    model_centre = float(np.sum(y_m * model_deficit) / model_deficit.sum())
                    centre_abs_errors.append(abs(model_centre - measured_centre) / rotor_diameter)
                centres.append({
                    "piv_yaw_deg": yaw,
                    "model_yaw_deg": yaw * sign,
                    "wake_centre_mae_D": float(np.mean(centre_abs_errors)) if centre_abs_errors else None,
                    "streamwise_stations": len(centre_abs_errors),
                })

    csv_path = out_dir / "piv_model_comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(metrics_rows[0].keys()))
        writer.writeheader()
        writer.writerows(metrics_rows)

    return {
        "status": "COMPLETED",
        "model_source": "private Mahras Wake3DField production implementation",
        "dataset_doi": "10.5281/zenodo.3607598",
        "cases": metrics_rows,
        "wake_centre_metrics": centres,
        "csv": csv_path.name,
        "limitations": [
            "Only streamwise PIV velocity u is compared; Mahras does not return the measured v/w velocity components.",
            "The PIV axis units are inferred from coordinate magnitude because the HDF5 axes have no explicit unit attributes.",
            "Yaw sign variants are both reported; no sign is selected by fitting.",
            "Reference inflow 4.88 m/s, TI 7%, D=0.15 m and hub height 0.125 m are taken from the WIRE experimental literature.",
            "CT values by yaw are taken from the published experimental re-analysis: 0.82, 0.78, 0.73 and 0.66 for 0, 10, 20 and 30 degrees.",
        ],
    }


def inspect_tweet(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if not name.endswith("/")]
        relevant = [
            name for name in members
            if any(term in name.lower() for term in (
                "both wts", "single downstream", "inlet profile", "pitot"
            ))
        ]
        previews = {}
        for name in relevant:
            if name.lower().endswith(".dat"):
                raw = archive.read(name).decode("utf-8", errors="replace")
                lines = raw.splitlines()
                numeric_rows = []
                column_lines = []
                row_widths = []
                for line in lines:
                    stripped = line.strip()
                    if not stripped:
                        continue
                    tokens = stripped.replace(",", " ").split()
                    numeric = 0
                    for token in tokens:
                        try:
                            float(token.replace("D", "E").replace("d", "e"))
                            numeric += 1
                        except ValueError:
                            pass
                    if len(tokens) >= 3 and numeric / len(tokens) >= 0.9:
                        row_widths.append(len(tokens))
                        if len(numeric_rows) < 8:
                            numeric_rows.append(tokens)
                    elif any(term in stripped.lower() for term in ("power", "tsr", "ct", "cp", "torque")):
                        column_lines.append(stripped[:500])
                previews[name] = {
                    "column_header_candidates": column_lines[:8],
                    "numeric_row_count": len(row_widths),
                    "numeric_row_widths": sorted(set(row_widths)),
                    "first_numeric_rows": numeric_rows,
                    "total_lines": len(lines),
                }
    return {
        "status": "DOWNLOADED_AND_INVENTORIED",
        "doi": "10.5281/zenodo.13972361",
        "archive": path.name,
        "hash": file_hash(path),
        "member_count": len(members),
        "relevant_data_files": relevant,
        "file_previews": previews,
        "reference_geometry": {
            "rotor_diameter_m": 1.1,
            "hub_height_m": 0.82,
            "turbine_spacing_D": 5.0,
            "pitot_speed_case_1_ms": 5.74,
        },
        "numeric_comparison_status": "PENDING_DATA_COLUMN_MAPPING",
    }


def inspect_smarteole(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if not name.endswith("/")]
        inventory = []
        for name in members:
            if not name.lower().endswith(".csv"):
                continue
            with archive.open(name) as raw:
                reader = csv.reader((line.decode("utf-8-sig", errors="replace") for line in raw))
                header = next(reader, [])
                sample_rows = [next(reader, []) for _ in range(2)]
            inventory.append({
                "file": name,
                "column_count": len(header),
                "columns": header,
                "sample_rows": sample_rows,
            })
    return {
        "status": "DOWNLOADED_AND_INVENTORIED",
        "doi": "10.5281/zenodo.7342466",
        "archive": path.name,
        "hash": file_hash(path),
        "csv_files": inventory,
        "reference_farm": {
            "turbines": 7,
            "model": "Senvion MM82",
            "rotor_diameter_m": 82.0,
            "rated_power_mw": 2.05,
            "campaign": "2020-02-17 to 2020-05-25",
            "resolution": "1 min",
            "yaw_steering_turbine": "SMV6",
        },
        "field_comparison_status": "PENDING_COLUMN_AND_COORDINATE_MAPPING",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--piv-data", type=Path, required=True)
    parser.add_argument("--tweet-zip", type=Path, required=True)
    parser.add_argument("--smarteole-zip", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    source_available = args.source_root is not None and args.source_root.is_dir()

    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "private_source_available": source_available,
        "piv_file": {"path": args.piv_data.name, **file_hash(args.piv_data)},
        "tweet_ie": inspect_tweet(args.tweet_zip),
        "smarteole": inspect_smarteole(args.smarteole_zip),
        "piv_comparison": {"status": "NOT_RUN_PRIVATE_SOURCE_UNAVAILABLE"},
    }

    if source_available:
        try:
            result["piv_comparison"] = compare_piv(args.source_root, args.piv_data, args.output_dir)
        except Exception as exc:
            result["piv_comparison"] = {
                "status": "FAILED",
                "error_type": type(exc).__name__,
                "error": str(exc),
            }

    (args.output_dir / "wind_wake_benchmark_intake.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "private_source_available": source_available,
        "piv_comparison_status": result["piv_comparison"].get("status"),
        "tweet_status": result["tweet_ie"]["status"],
        "smarteole_status": result["smarteole"]["status"],
    }, indent=2))


if __name__ == "__main__":
    main()
