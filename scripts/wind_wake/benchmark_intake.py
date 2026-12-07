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
import io
import json
import math
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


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

            # The published experimental figure defines the PIV axes as x/D and y/D
            # and the measured velocity field as u_bar/u_h. Convert both to physical
            # coordinates and m/s using the documented hub-height reference speed.
            x_m = x_raw * rotor_diameter
            y_m = y_raw * rotor_diameter
            axis_units = "x/D and y/D (paper figure definition)"

            X, Y = np.meshgrid(x_m, y_m)
            Z = np.full_like(X, hub_height)
            baseline = hub_speed
            u_ref_mps = u_ref * hub_speed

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
                item = metric_summary(u_ref_mps[mask], u_pred[mask], baseline)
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
                item.update({
                    "piv_u_normalized_min": float(np.nanmin(u_ref)),
                    "piv_u_normalized_median": float(np.nanmedian(u_ref)),
                    "piv_u_normalized_mean": float(np.nanmean(u_ref)),
                    "piv_u_normalized_max": float(np.nanmax(u_ref)),
                    "piv_u_mps_min": float(np.nanmin(u_ref_mps)),
                    "piv_u_mps_median": float(np.nanmedian(u_ref_mps)),
                    "piv_u_mps_mean": float(np.nanmean(u_ref_mps)),
                    "piv_u_mps_max": float(np.nanmax(u_ref_mps)),
                    "piv_u_mps_p01": float(np.nanpercentile(u_ref_mps, 1)),
                    "piv_u_mps_p99": float(np.nanpercentile(u_ref_mps, 99)),
                    "model_u_min": float(np.nanmin(u_pred)),
                    "model_u_mean": float(np.nanmean(u_pred)),
                    "model_u_max": float(np.nanmax(u_pred)),
                    "x_raw_min": float(np.nanmin(x_raw)),
                    "x_raw_max": float(np.nanmax(x_raw)),
                    "x_raw_first": float(x_raw[0]),
                    "x_raw_last": float(x_raw[-1]),
                    "y_raw_min": float(np.nanmin(y_raw)),
                    "y_raw_max": float(np.nanmax(y_raw)),
                    "y_raw_first": float(y_raw[0]),
                    "y_raw_last": float(y_raw[-1]),
                    "piv_velocity_normalization": "u_bar/u_h; multiplied by documented U_h=4.88 m/s",
                })
                metrics_rows.append(item)

                centre_abs_errors = []
                for ix, x_value in enumerate(x_m):
                    if x_value < 2.0 * rotor_diameter:
                        continue
                    measured_deficit = np.maximum(0.0, baseline - u_ref_mps[:, ix])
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



def _read_numeric_dat(archive, suffix: str) -> np.ndarray:
    matches = [name for name in archive.namelist() if name.lower().endswith(suffix.lower())]
    if len(matches) != 1:
        raise ValueError(f"Expected one TWEET file ending {suffix!r}; found {matches}")
    rows = []
    raw = archive.read(matches[0]).decode("utf-8", errors="replace")
    for line in raw.splitlines():
        tokens = line.strip().replace(",", " ").split()
        if len(tokens) < 5:
            continue
        try:
            values = [float(token.replace("D", "E").replace("d", "e")) for token in tokens]
        except ValueError:
            continue
        rows.append(values)
    if not rows:
        raise ValueError(f"No numeric rows in {matches[0]}")
    return np.asarray(rows, dtype=float)


def run_tweet_two_turbine(source_root: Path, zip_path: Path, out_dir: Path) -> dict:
    """Case 1 comparison: measured upstream CT -> Mahras wake -> downstream power."""
    import csv
    sys.path.insert(0, str(source_root))
    from wind.core.wake_simulator_core import TurbineData, WindFarmWakeSimulator

    D = 1.1
    R = D / 2.0
    rho = 1.20
    U_pitot = 5.74
    rpm_downstream = 574.0
    omega_down = 2.0 * math.pi * rpm_downstream / 60.0

    with zipfile.ZipFile(zip_path) as archive:
        single_down = _read_numeric_dat(
            archive, "single_downstream turbine_downstream position.dat"
        )
        upstream_case1 = _read_numeric_dat(
            archive, "both wts_upstream variable.dat"
        )
        downstream_case1 = _read_numeric_dat(
            archive, "both wts_downstream turbine_upstream variable.dat"
        )
        profile_up = _read_numeric_dat(
            archive, "inlet profile (upstream position).dat"
        )
        profile_down = _read_numeric_dat(
            archive, "inlet profile (downstream position).dat"
        )

    if single_down.shape[1] != 11 or upstream_case1.shape[1] != 15 or downstream_case1.shape[1] != 11:
        raise ValueError(
            f"Unexpected TWEET column count: single={single_down.shape[1]}, "
            f"upstream={upstream_case1.shape[1]}, downstream={downstream_case1.shape[1]}"
        )

    def hub_profile(profile):
        z = profile[:, 0]
        u = profile[:, 2]
        ti_percent = profile[:, 4]
        return (
            float(np.interp(0.82, z, u)),
            float(np.interp(0.82, z, ti_percent)) / 100.0,
        )

    U_up_hub, TI_up = hub_profile(profile_up)
    U_down_hub, TI_down = hub_profile(profile_down)

    # Convert Case-0 power at the downstream station to a local-hub Cp(TSR) curve.
    rpm_single = single_down[:, 10]
    P_single_W = single_down[:, 1]
    omega_single = 2.0 * math.pi * rpm_single / 60.0
    tsr_single_local = omega_single * R / U_down_hub
    area = math.pi * R**2
    cp_single_local = P_single_W / (0.5 * rho * U_down_hub**3 * area)

    valid_curve = (
        np.isfinite(tsr_single_local)
        & np.isfinite(cp_single_local)
        & (cp_single_local > 0.0)
        & (cp_single_local < 0.593)
    )
    tsr_curve = tsr_single_local[valid_curve]
    cp_curve = cp_single_local[valid_curve]
    order = np.argsort(tsr_curve)
    tsr_curve, cp_curve = tsr_curve[order], cp_curve[order]
    unique = np.concatenate(([True], np.diff(tsr_curve) > 1e-8))
    tsr_curve, cp_curve = tsr_curve[unique], cp_curve[unique]
    if tsr_curve.size < 5:
        raise ValueError("Insufficient valid Case-0 downstream Cp curve points")

    rows = []
    for up in upstream_case1:
        tsr_up = float(up[13])
        matches = downstream_case1[np.isclose(downstream_case1[:, 9], tsr_up, atol=1e-5)]
        if matches.shape[0] != 1:
            continue
        down = matches[0]
        ct_pitot = float(up[9])
        if not (0.0 < ct_pitot < 1.0):
            continue

        # Measured CT is normalized with the upstream Pitot velocity. Correct it
        # to the measured local upstream hub-height velocity before model input.
        ct_local = ct_pitot * (U_pitot / U_up_hub) ** 2

        engine = WindFarmWakeSimulator(
            U0=U_up_hub, wind_angle=0.0, TI=TI_up,
            air_density=rho, roughness_length=0.05,
        )
        k = engine.calculate_wake_expansion_rate(TI_up)
        engine.add_turbine(TurbineData(
            name="G1_upstream", x=0.0, y=0.0,
            D=D, r0=R, Ct=ct_local, k=k,
            hub_height=0.82, rated_power=0.01,
            properties={"TI": TI_up},
        ))
        engine.add_turbine(TurbineData(
            name="G1_downstream", x=5.0 * D, y=0.0,
            D=D, r0=R, Ct=0.80, k=k,
            hub_height=0.82, rated_power=0.01,
            properties={"TI": TI_down},
        ))
        ux, uy = engine._wind_unit_vector()
        turbine_order = engine._sorted_turbine_indices(ux, uy)
        U_model_uniform = engine._estimate_turbine_inflow_speed(
            1, turbine_order, ux, uy
        )

        # The empty-tunnel profiles at the two stations differ. Transfer the
        # absolute wake-induced velocity decrement to the downstream station.
        wake_drop = U_up_hub - U_model_uniform
        U_down_pred = U_down_hub - wake_drop
        if not (0.0 < U_down_pred <= U_down_hub):
            continue

        lambda_pred = omega_down * R / U_down_pred
        if lambda_pred < tsr_curve.min() or lambda_pred > tsr_curve.max():
            continue
        cp_pred = float(np.interp(lambda_pred, tsr_curve, cp_curve))
        p_pred = 0.5 * rho * area * U_down_pred**3 * cp_pred
        p_measured = float(down[1])
        lambda_single = omega_down * R / U_down_hub
        cp_single = float(np.interp(lambda_single, tsr_curve, cp_curve))
        p_single_baseline = 0.5 * rho * area * U_down_hub**3 * cp_single
        rows.append({
            "tsr_upstream": tsr_up,
            "upstream_rpm": float(up[14]),
            "upstream_ct_pitot": ct_pitot,
            "upstream_ct_local_corrected": ct_local,
            "upstream_hub_speed_ms": U_up_hub,
            "downstream_free_stream_hub_speed_ms": U_down_hub,
            "upstream_ti_fraction": TI_up,
            "downstream_ti_fraction": TI_down,
            "wake_drop_predicted_ms": wake_drop,
            "downstream_inflow_predicted_ms": U_down_pred,
            "downstream_tsr_predicted": lambda_pred,
            "downstream_cp_predicted": cp_pred,
            "downstream_rpm": rpm_downstream,
            "downstream_power_predicted_w": p_pred,
            "downstream_power_measured_w": p_measured,
            "downstream_power_single_turbine_baseline_w": p_single_baseline,
            "downstream_power_measured_cp_pitot": float(down[5]),
            "downstream_power_uncertainty_combined_w": float(down[4]),
        })

    if len(rows) < 10:
        raise ValueError(f"Only {len(rows)} matched Case-1 points within Case-0 Cp range")
    measured = np.asarray([r["downstream_power_measured_w"] for r in rows])
    predicted = np.asarray([r["downstream_power_predicted_w"] for r in rows])
    residual = predicted - measured
    denominator = np.sum((measured - measured.mean()) ** 2)
    metrics = {
        "n": int(len(rows)),
        "bias_w": float(np.mean(residual)),
        "mae_w": float(np.mean(np.abs(residual))),
        "rmse_w": float(np.sqrt(np.mean(residual**2))),
        "nrmse_measured_mean": float(np.sqrt(np.mean(residual**2)) / max(1.0, measured.mean())),
        "r2": float(1 - np.sum(residual**2) / denominator) if denominator > 0 else None,
        "measured_mean_power_w": float(measured.mean()),
        "predicted_mean_power_w": float(predicted.mean()),
        "mean_wake_power_loss_measured_vs_case0_w": float(np.mean(
            np.asarray([r["downstream_power_single_turbine_baseline_w"] for r in rows]) - measured
        )),
    }

    output_path = out_dir / "tweet_ie_case1_two_turbine_power_comparison.csv"
    with output_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return {
        "status": "COMPLETED_PRELIMINARY_TWO_TURBINE_BENCHMARK",
        "dataset_doi": "10.5281/zenodo.13972361",
        "case": "Case 1: upstream variable TSR, downstream fixed 574 rpm",
        "method": "Measured upstream CT -> Mahras 2D wake deficit -> Case-0 downstream single-turbine Cp(TSR) curve -> predicted downstream power",
        "metrics": metrics,
        "reference_conditions": {
            "U_pitot_ms": U_pitot,
            "upstream_hub_speed_ms": U_up_hub,
            "downstream_hub_speed_ms": U_down_hub,
            "TI_upstream_fraction": TI_up,
            "TI_downstream_fraction": TI_down,
            "rotor_diameter_m": D,
            "hub_height_m": 0.82,
            "spacing_D": 5.0,
            "rho_kg_m3_assumed": rho,
            "downstream_rpm": rpm_downstream,
        },
        "rows": len(rows),
        "csv": output_path.name,
        "limitations": [
            "The 2D Mahras engine has no wind-tunnel wall/blockage correction; TWEET-IE reports 20% blockage and explicitly notes that no blockage correction is applied.",
            "The measured upstream CT is converted from Pitot normalization to the local upstream-hub inflow.",
            "Case-0 downstream power is transformed to a local-hub Cp(TSR) curve using the downstream empty-tunnel velocity profile.",
            "The 2D source model uses point-hub inflow and no rotor-disk averaging.",
            "The combined measurement uncertainty is recorded but not used to weight the comparison.",
            "Density is assumed to be 1.20 kg/m3 for this first screening.",
        ],
    }

def inspect_tweet(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if not name.endswith("/")]
        relevant = [
            name for name in members
            if any(term in name.lower() for term in (
                "both wts", "single ", "inlet profile", "pitot"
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
                        if len(numeric_rows) < 100:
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
        "numeric_comparison_status": "PENDING_EXECUTION_IN_PRIVATE_WORKFLOW",
    }



def _mae_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    mask = np.isfinite(actual) & np.isfinite(predicted)
    y, p = actual[mask], predicted[mask]
    if y.size == 0:
        raise ValueError("No valid measured/predicted power pairs")
    residual = p - y
    denominator = np.sum((y - np.mean(y)) ** 2)
    return {
        "n": int(y.size),
        "bias_mw": float(np.mean(residual)),
        "mae_mw": float(np.mean(np.abs(residual))),
        "rmse_mw": float(np.sqrt(np.mean(residual ** 2))),
        "nrmse_rated": float(np.sqrt(np.mean(residual ** 2)) / 2.05),
        "r2": float(1 - np.sum(residual ** 2) / denominator) if denominator > 0 else None,
        "measured_mean_mw": float(np.mean(y)),
        "predicted_mean_mw": float(np.mean(p)),
    }


def run_smarteole_field_screening(source_root: Path, zip_path: Path, out_dir: Path) -> dict:
    """Preliminary zero-yaw SCADA screening against the active 2D farm engine."""
    sys.path.insert(0, str(source_root))
    from wind.core.wake_simulator_core import TurbineData, WindFarmWakeSimulator

    def read_member(archive, suffix):
        matches = [name for name in archive.namelist() if name.endswith(suffix)]
        if len(matches) != 1:
            raise ValueError(f"Expected one member ending {suffix!r}; got {len(matches)}")
        return pd.read_csv(io.BytesIO(archive.read(matches[0])))

    with zipfile.ZipFile(zip_path) as archive:
        scada = read_member(archive, "SMARTEOLE_WakeSteering_SCADA_1minData.csv")
        control = read_member(archive, "SMARTEOLE_WakeSteering_ControlLog_1minData.csv")
        windcube = read_member(archive, "SMARTEOLE_WakeSteering_WindCube_1minData.csv")
        coords = read_member(archive, "SMARTEOLE_WakeSteering_Coordinates_staticData.csv")
        curve = read_member(archive, "SMARTEOLE_WakeSteering_GuaranteedPowerCurve_staticData.csv")

    for frame in (scada, control, windcube):
        frame["time"] = pd.to_datetime(frame["time"], errors="coerce")
    coords["Turbine"] = coords["Turbine"].astype(str)
    coords = coords[coords["Turbine"].str.fullmatch(r"SMV[1-7]")].sort_values("Turbine")
    names = coords["Turbine"].tolist()
    if len(names) != 7:
        raise ValueError(f"Expected 7 turbine coordinates, got {len(names)}")
    positions = {
        row.Turbine: (float(row.X_RGF93), float(row.Y_RGF93))
        for row in coords.itertuples(index=False)
    }

    merged = scada.merge(
        control[["time", "control_log_offset_active_avg"]], on="time", how="inner"
    ).merge(
        windcube[["time", "ws_avg_80", "wa_80", "avail_80", "ti_10min_80"]],
        on="time", how="inner",
    )
    power_cols = [f"active_power_{i}_avg" for i in range(1, 8)]
    count_cols = [f"active_power_{i}_count" for i in range(1, 8)]
    required = power_cols + count_cols + [
        "control_log_offset_active_avg", "ws_avg_80", "wa_80", "avail_80", "ti_10min_80"
    ]
    missing = [key for key in required if key not in merged.columns]
    if missing:
        raise ValueError(f"Missing field columns: {missing}")
    for key in required:
        merged[key] = pd.to_numeric(merged[key], errors="coerce")

    mask = (
        (merged["avail_80"] >= 1)
        & merged["ws_avg_80"].between(4.0, 14.0)
        & merged["wa_80"].between(0.0, 360.0)
        & (merged["control_log_offset_active_avg"].abs() <= 0.25)
    )
    for key in power_cols:
        mask &= np.isfinite(merged[key])
    for key in count_cols:
        mask &= merged[key] >= 50
    subset = merged.loc[mask].copy()
    if subset.empty:
        raise ValueError("No eligible zero-yaw SCADA/WindCube samples after filters")

    # Aggregate 1-min data to 10-min bins and calculate circular mean direction.
    subset["time_bin"] = subset["time"].dt.floor("10min")
    radians = np.deg2rad(subset["wa_80"])
    subset["_sin_dir"] = np.sin(radians)
    subset["_cos_dir"] = np.cos(radians)
    fields = ["ws_avg_80", "ti_10min_80", "control_log_offset_active_avg",
              "_sin_dir", "_cos_dir"] + power_cols
    binned = subset.groupby("time_bin", as_index=False)[fields].mean()
    binned["wind_from_deg"] = (
        np.rad2deg(np.arctan2(binned["_sin_dir"], binned["_cos_dir"])) + 360.0
    ) % 360.0
    binned["ti_fraction"] = np.where(
        binned["ti_10min_80"] > 1.0,
        binned["ti_10min_80"] / 100.0,
        binned["ti_10min_80"],
    )
    binned = binned[binned["ti_fraction"].between(0.0, 0.5)].copy()

    # Build turbine curves in MW: the source engine treats curve powers <1e4 as MW.
    curve = curve.apply(pd.to_numeric, errors="coerce").dropna(subset=["V", "P", "Ct"])
    curve = curve.sort_values("V").drop_duplicates("V", keep="last")
    if len(curve) < 3:
        raise ValueError("Guaranteed power/thrust curve has insufficient points")
    power_curve = [{"U": float(row.V), "P": float(row.P) / 1000.0}
                   for row in curve.itertuples(index=False)]
    ct_curve = [{"U": float(row.V), "Ct": float(row.Ct)}
                for row in curve.itertuples(index=False)]
    static_ct = float(curve["Ct"].median())

    def has_aligned_pair(wind_from_deg, ti):
        flow_angle = math.radians((270.0 - float(wind_from_deg)) % 360.0)
        ux, uy = math.cos(flow_angle), math.sin(flow_angle)
        k = 0.3837 * float(ti) + 0.003678
        D = 82.0
        points = [positions[name] for name in names]
        for i, (sx, sy) in enumerate(points):
            for j, (tx, ty) in enumerate(points):
                if i == j:
                    continue
                dx, dy = tx - sx, ty - sy
                x_down = dx * ux + dy * uy
                y_cross = abs(-dx * uy + dy * ux)
                if 0.0 < x_down <= 15.0 * D:
                    if y_cross <= (D / 2.0 + k * x_down + D / 2.0):
                        return True
        return False

    binned["aligned_wake_pair"] = [
        has_aligned_pair(row.wind_from_deg, row.ti_fraction)
        for row in binned.itertuples(index=False)
    ]
    binned = binned[binned["aligned_wake_pair"]].copy()
    if binned.empty:
        raise ValueError("No 10-min bins contain a geometrically aligned turbine pair")

    # Convert meteorological FROM (clockwise from north) to the source engine's
    # mathematical downwind angle (zero +X, counter-clockwise positive).
    prediction_rows = []
    for row in binned.itertuples(index=False):
        U0 = float(row.ws_avg_80)
        ti = float(row.ti_fraction)
        angle = (270.0 - float(row.wind_from_deg)) % 360.0
        engine = WindFarmWakeSimulator(
            U0=U0, wind_angle=angle, TI=ti,
            air_density=1.225, roughness_length=0.05,
        )
        k = engine.calculate_wake_expansion_rate(ti)
        for name in names:
            x, y = positions[name]
            engine.add_turbine(TurbineData(
                name=name, x=x, y=y, D=82.0, r0=41.0,
                Ct=static_ct, k=k, hub_height=80.0, rated_power=2.05,
                properties={"power_curve": power_curve, "Ct_curve": ct_curve, "TI": ti},
            ))
        _, _, powers = engine.calculate_polar_data(np.asarray([angle], dtype=float))
        result = {
            "time_bin": str(row.time_bin),
            "wind_from_deg": float(row.wind_from_deg),
            "wind_speed_80m_ms": U0,
            "TI": ti,
        }
        for idx, name in enumerate(names):
            result[f"{name}_measured_mw"] = float(getattr(row, f"active_power_{idx+1}_avg")) / 1000.0
            result[f"{name}_predicted_mw"] = float(powers[idx, 0])
        prediction_rows.append(result)

    frame = pd.DataFrame(prediction_rows)
    csv_path = out_dir / "smarteole_field_power_comparison.csv"
    frame.to_csv(csv_path, index=False)
    per_turbine = {}
    actual_all, predicted_all = [], []
    for idx, name in enumerate(names, start=1):
        actual = frame[f"{name}_measured_mw"].to_numpy()
        predicted = frame[f"{name}_predicted_mw"].to_numpy()
        per_turbine[name] = _mae_metrics(actual, predicted)
        actual_all.extend(actual.tolist())
        predicted_all.extend(predicted.tolist())

    return {
        "status": "COMPLETED_PRELIMINARY_FIELD_SCREENING",
        "dataset_doi": "10.5281/zenodo.7342466",
        "method": "Mahras 2D WindFarmWakeSimulator vs raw SCADA active power",
        "reference_wind": "80 m ground WindCube (ws_avg_80, wa_80, ti_10min_80)",
        "filters": {
            "wind_speed_80m_ms": [4.0, 14.0],
            "WindCube availability": "avail_80 >= 1",
            "active yaw offset": "absolute value <= 0.25 degrees",
            "per-turbine power count": ">= 50",
            "time aggregation": "10-minute means; circular mean direction",
            "wake sector": "at least one geometrically aligned pair within 15D",
        },
        "sample_counts": {
            "eligible_1min_rows": int(len(subset)),
            "eligible_10min_bins_with_wake_pair": int(len(frame)),
        },
        "aggregate_metrics_all_turbines": _mae_metrics(
            np.asarray(actual_all), np.asarray(predicted_all)
        ),
        "per_turbine_metrics": per_turbine,
        "csv": csv_path.name,
        "limitations": [
            "Preliminary field screening, not a fully corrected replication of the field campaign paper.",
            "Only zero-yaw-control periods are retained because the active 2D model lacks a yawed-wake and yaw-power-loss model.",
            "No SMARTEOLE transfer/correction factors or nacelle transfer function are applied in this run.",
            "The 2D engine uses hub-centre inflow, a fixed geometric wake envelope, and no rotor-disk averaging.",
            "The OEM guaranteed power/thrust curve is used for model prediction; SCADA values are raw measured active power.",
            "Operational-state and derating filters beyond the preprocessed release and power-count threshold are not independently reconstructed.",
        ],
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
    parser.add_argument("--smarteole-zip", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    source_available = args.source_root is not None and args.source_root.is_dir()

    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "private_source_available": source_available,
        "piv_file": {"path": args.piv_data.name, **file_hash(args.piv_data)},
        "tweet_ie": inspect_tweet(args.tweet_zip),
        "smarteole": inspect_smarteole(args.smarteole_zip) if args.smarteole_zip else {"status": "NOT_DOWNLOADED_IN_THIS_RUN"},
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
        try:
            result["tweet_ie_two_turbine"] = run_tweet_two_turbine(
                args.source_root, args.tweet_zip, args.output_dir
            )
        except Exception as exc:
            result["tweet_ie_two_turbine"] = {
                "status": "FAILED",
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
        if args.smarteole_zip:
            try:
                result["smarteole_field_screening"] = run_smarteole_field_screening(
                    args.source_root, args.smarteole_zip, args.output_dir
                )
            except Exception as exc:
                result["smarteole_field_screening"] = {
                    "status": "FAILED",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
        else:
            result["smarteole_field_screening"] = {"status": "PREVIOUS_COMPLETED_SCREENING_AVAILABLE"}
    else:
        result["smarteole_field_screening"] = {"status": "NOT_RUN_PRIVATE_SOURCE_UNAVAILABLE"}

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
