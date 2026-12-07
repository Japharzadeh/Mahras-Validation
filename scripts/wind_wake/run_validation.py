#!/usr/bin/env python3
"""Run reproducible analytic checks and inspect the pinned public PIV dataset.

This script imports the private Mahras source from --source-root. It emits only
sanitized test summaries and HDF5 schema metadata; no private source or raw data
are copied into the public validation repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def record(results, name, fn):
    try:
        details = fn()
        results.append({"name": name, "status": "PASS", "details": details or {}})
    except Exception as exc:
        results.append({
            "name": name,
            "status": "FAIL",
            "error_type": type(exc).__name__,
            "error": str(exc),
        })


def check_close(actual, expected, *, atol=1e-8, rtol=1e-7, message=""):
    if not np.allclose(actual, expected, atol=atol, rtol=rtol):
        raise AssertionError(message or f"actual={actual!r}, expected={expected!r}")


def analytic_checks(source_root: Path):
    sys.path.insert(0, str(source_root))
    from wind.core.wake_simulator_core import TurbineData, WindFarmWakeSimulator
    from wind.core.wake_3d_field import TerrainField, Wake3DField, WakeTurbine

    results = []

    def make_2d(angle=0.0, coords=((0.0, 0.0), (500.0, 0.0))):
        model = WindFarmWakeSimulator(
            U0=8.0, wind_angle=angle, TI=0.08,
            air_density=1.225, roughness_length=0.05,
        )
        k = model.calculate_wake_expansion_rate(0.08)
        for i, (x, y) in enumerate(coords):
            model.add_turbine(TurbineData(
                name=f"T{i+1}", x=x, y=y, D=100.0, r0=50.0,
                Ct=0.8, k=k, hub_height=100.0, rated_power=2.0,
            ))
        return model

    def check_ct_induction_inverse():
        values = []
        for ct in (0.0, 0.2, 0.5, 0.8, 0.95):
            a = TurbineData._calculate_axial_induction(ct)
            recovered = 4.0 * a * (1.0 - a)
            check_close(recovered, ct, atol=1e-12)
            values.append({"ct": ct, "a": a, "ct_recovered": recovered})
        return {"cases": values}

    record(results, "2D axial-induction inverse", check_ct_induction_inverse)

    def check_2d_upstream_and_symmetry():
        model = make_2d()
        source = model.turbines[0]
        ti = 0.08
        ct = source.Ct
        upstream = model._calculate_point_wake_deficit(source, -500.0, 0.0, ct, ti)
        right = model._calculate_point_wake_deficit(source, 500.0, 40.0, ct, ti)
        left = model._calculate_point_wake_deficit(source, 500.0, -40.0, ct, ti)
        center = model._calculate_point_wake_deficit(source, 500.0, 0.0, ct, ti)
        check_close(upstream, 0.0, atol=0.0)
        check_close(right, left, atol=1e-12)
        if not (0.0 < center < 1.0 and center > right):
            raise AssertionError("Unexpected physical ordering of centerline and off-axis deficit")
        return {
            "upstream_deficit": upstream,
            "centerline_at_5D": center,
            "off_axis_at_5D_y_0p4D": right,
        }

    record(results, "2D upstream-zero and lateral symmetry", check_2d_upstream_and_symmetry)

    def check_2d_rotation_invariance():
        base = make_2d(angle=0.0, coords=((0.0, 0.0), (500.0, 0.0)))
        rotated = make_2d(angle=90.0, coords=((0.0, 0.0), (0.0, 500.0)))
        _, u_base, _ = base.calculate_polar_data(np.array([0.0]))
        _, u_rotated, _ = rotated.calculate_polar_data(np.array([90.0]))
        check_close(u_base, u_rotated, atol=1e-10)
        return {
            "base_speeds_ms": u_base[:, 0].tolist(),
            "rotated_speeds_ms": u_rotated[:, 0].tolist(),
        }

    record(results, "2D coordinate-rotation invariance", check_2d_rotation_invariance)

    def check_2d_direction_convention():
        model = make_2d(angle=0.0)
        ux, uy = model._wind_unit_vector()
        check_close([ux, uy], [1.0, 0.0], atol=1e-12)
        model_90 = make_2d(angle=90.0)
        ux90, uy90 = model_90._wind_unit_vector()
        check_close([ux90, uy90], [0.0, 1.0], atol=1e-12)
        return {
            "zero_degrees_vector": [ux, uy],
            "ninety_degrees_vector": [ux90, uy90],
            "interpretation": "mathematical direction: +X at 0 deg, +Y at 90 deg; not meteorological FROM convention",
        }

    record(results, "2D wind-angle convention", check_2d_direction_convention)

    def check_3d_upstream_symmetry():
        engine = Wake3DField(
            wind_speed=8.0, wind_direction_deg=0.0,
            ambient_ti=0.08, air_density=1.225,
            grid_resolution=(24, 24, 24),
        )
        turbine = WakeTurbine(
            x=0.0, y=0.0, hub_z=100.0,
            diameter=100.0, ct=0.8, ambient_ti=0.08,
        )
        X = np.array([[[-500.0, 500.0, 500.0, 500.0]]])
        Y = np.array([[[0.0, 0.0, 40.0, -40.0]]])
        Z = np.full_like(X, 100.0)
        deficit, _, downstream = engine.calculate_single_wake(turbine, X, Y, Z)
        check_close(deficit[0, 0, 0], 0.0, atol=0.0)
        check_close(deficit[0, 0, 2], deficit[0, 0, 3], atol=1e-12)
        if not (0.0 < deficit[0, 0, 1] < 1.0):
            raise AssertionError("3D centerline wake deficit not in (0,1)")
        return {
            "upstream_deficit": float(deficit[0, 0, 0]),
            "centerline_at_5D": float(deficit[0, 0, 1]),
            "off_axis_symmetric": float(deficit[0, 0, 2]),
            "downstream_coordinate": float(downstream[0, 0, 1]),
        }

    record(results, "3D upstream-zero and lateral symmetry", check_3d_upstream_symmetry)

    def check_3d_rotation_invariance():
        base_engine = Wake3DField(wind_speed=8.0, wind_direction_deg=0.0, ambient_ti=0.08)
        rot_engine = Wake3DField(wind_speed=8.0, wind_direction_deg=90.0, ambient_ti=0.08)
        base_t = WakeTurbine(0.0, 0.0, 100.0, 100.0, 0.8, 0.08)
        rot_t = WakeTurbine(0.0, 0.0, 100.0, 100.0, 0.8, 0.08)
        xb = np.array([[[500.0]]]); yb = np.array([[[0.0]]]); zb = np.array([[[100.0]]])
        xr = np.array([[[0.0]]]); yr = np.array([[[500.0]]]); zr = np.array([[[100.0]]])
        db = base_engine.calculate_single_wake(base_t, xb, yb, zb)[0]
        dr = rot_engine.calculate_single_wake(rot_t, xr, yr, zr)[0]
        check_close(db, dr, atol=1e-10)
        return {"deficit_base": float(db.item()), "deficit_rotated": float(dr.item())}

    record(results, "3D coordinate-rotation invariance", check_3d_rotation_invariance)

    def check_3d_flat_terrain_equivalence():
        axis = np.linspace(-1000.0, 1000.0, 41)
        flat = TerrainField(axis, axis, np.zeros((len(axis), len(axis))))
        no_terrain = Wake3DField(wind_speed=8.0, wind_direction_deg=0.0, ambient_ti=0.08)
        with_terrain = Wake3DField(wind_speed=8.0, wind_direction_deg=0.0, ambient_ti=0.08, terrain=flat)
        turbine = WakeTurbine(0.0, 0.0, 100.0, 100.0, 0.8, 0.08)
        X = np.array([[100.0, 500.0]])
        Y = np.array([[0.0, 20.0]])
        downstream = np.array([[100.0, 500.0]])
        s0 = no_terrain.calculate_sigma_axes(turbine, downstream, X, Y)
        sf = with_terrain.calculate_sigma_axes(turbine, downstream, X, Y)
        check_close(s0[0], sf[0], atol=1e-10)
        check_close(s0[1], sf[1], atol=1e-10)
        return {"sigma_y": s0[0].tolist(), "sigma_z": s0[1].tolist()}

    record(results, "3D flat-terrain identity", check_3d_flat_terrain_equivalence)

    def check_wake_combination_bounds():
        engine = Wake3DField(wind_speed=8.0, wind_direction_deg=0.0, ambient_ti=0.08)
        a = np.array([0.2, 0.3])
        b = np.array([0.2, 0.4])
        linear = engine.combine_deficits([a, b], method="linear")
        rss = engine.combine_deficits([a, b], method="rss")
        maximum = engine.combine_deficits([a, b], method="maximum")
        if np.any((linear < 0) | (linear > engine.MAX_DEFICIT)):
            raise AssertionError("linear result outside physical clipping range")
        if np.any((rss < 0) | (rss > engine.MAX_DEFICIT)):
            raise AssertionError("RSS result outside physical clipping range")
        check_close(maximum, np.maximum(a, b), atol=1e-12)
        return {
            "linear": linear.tolist(),
            "rss": rss.tolist(),
            "maximum": maximum.tolist(),
        }

    record(results, "3D superposition bounds", check_wake_combination_bounds)

    # Diagnostic only: this quantifies the difference between the current speed
    # loss label and the cubic-power approximation, without changing production.
    def check_speed_loss_is_not_energy_loss():
        model = make_2d()
        speeds = np.array([[8.0], [6.0]])
        stats = model.calculate_wake_loss_statistics(speeds)
        speed_loss = stats["energy_loss_percent"]
        power_loss = (1.0 - ((8.0 / 8.0) ** 3 + (6.0 / 8.0) ** 3) / 2.0) * 100.0
        return {
            "reported_energy_loss_percent": speed_loss,
            "cubic_power_proxy_loss_percent": power_loss,
            "warning": "reported field is mean velocity loss, not measured electrical energy loss",
        }

    record(results, "Diagnostic: velocity loss versus cubic-power proxy", check_speed_loss_is_not_energy_loss)

    return results


def inspect_hdf5(path: Path):
    import h5py

    metadata = {
        "file_name": path.name,
        "file_size_bytes": path.stat().st_size,
        "md5": hashlib.md5(path.read_bytes()).hexdigest(),
        "groups": [],
        "datasets": [],
    }

    def walk(name, obj):
        if isinstance(obj, h5py.Group):
            metadata["groups"].append(name)
            attrs = {}
            for key, value in obj.attrs.items():
                try:
                    attrs[str(key)] = np.asarray(value).tolist()
                except Exception:
                    attrs[str(key)] = str(value)
            if attrs:
                metadata.setdefault("group_attributes", {})[name] = attrs
        elif isinstance(obj, h5py.Dataset):
            dataset = {"path": name, "shape": list(obj.shape), "dtype": str(obj.dtype)}
            attrs = {}
            for key, value in obj.attrs.items():
                try:
                    attrs[str(key)] = np.asarray(value).tolist()
                except Exception:
                    attrs[str(key)] = str(value)
            if attrs:
                dataset["attributes"] = attrs
            metadata["datasets"].append(dataset)

    with h5py.File(path, "r") as handle:
        handle.visititems(walk)
        for key, value in handle.attrs.items():
            try:
                metadata.setdefault("root_attributes", {})[str(key)] = np.asarray(value).tolist()
            except Exception:
                metadata.setdefault("root_attributes", {})[str(key)] = str(value)
        metadata["top_level_keys"] = list(handle.keys())
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=False, type=Path)
    parser.add_argument("--piv-data", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--source-sha", default="unknown")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    source_available = args.source_root is not None and args.source_root.is_dir()
    test_results = analytic_checks(args.source_root) if source_available else []
    try:
        piv_metadata = inspect_hdf5(args.piv_data)
        data_status = "SCHEMA_INSPECTED"
    except Exception as exc:
        piv_metadata = {"error": type(exc).__name__, "message": str(exc)}
        data_status = "INSPECTION_FAILED"

    failed = [item for item in test_results if item["status"] == "FAIL"]
    payload = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_repository": "Japharzadeh/Mahras",
        "source_ref": "feature/solar-structures",
        "source_commit": args.source_sha,
        "source_checkout_status": "CHECKED_OUT" if source_available else "BLOCKED_PRIVATE_SOURCE_TOKEN_MISSING_OR_CHECKOUT_FAILED",
        "analytic_status": "EXECUTED" if source_available else "NOT_RUN",
        "analytic_checks": test_results,
        "analytic_check_count": len(test_results),
        "analytic_failures": len(failed),
        "piv_dataset": {
            "doi": "10.5281/zenodo.3607598",
            "status": data_status,
            "metadata": piv_metadata,
            "note": "The first run pins and inspects the data schema. Schema inspection alone is not model validation.",
        },
        "physical_validation_status": "NOT_YET_ESTABLISHED",
        "privacy": {
            "private_source_published": False,
            "raw_dataset_copied_to_repository": False,
            "private_logs_published": False,
        },
    }
    (args.output_dir / "wind_wake_validation_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (args.output_dir / "piv_dataset_schema.json").write_text(
        json.dumps(piv_metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "analytic_check_count": len(test_results),
        "analytic_failures": len(failed),
        "piv_status": data_status,
        "source_sha": args.source_sha,
        "source_checkout_status": "CHECKED_OUT" if source_available else "BLOCKED_PRIVATE_SOURCE_TOKEN_MISSING_OR_CHECKOUT_FAILED",
    }, indent=2))
    if failed:
        raise SystemExit(1)
    if data_status != "SCHEMA_INSPECTED":
        raise SystemExit(3)
    if not source_available:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
