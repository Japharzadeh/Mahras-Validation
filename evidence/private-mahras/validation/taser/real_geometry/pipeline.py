"""Real-geometry TASER validation from AHN4 LAS/LAZ point clouds."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from view.solar_shadow_geometry import prepare_triangle_bvh, trace_parallel_shadow_rays

DSM_CLASSES = (1, 2, 3, 4, 5, 6, 17)
GROUND_CLASS = 2


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def terrain_quality_metrics(ground: np.ndarray, cell_size_m: float) -> dict[str, Any]:
    """Summarize measured ground relief and a smoothed finite-difference slope field.

    Slope is estimated after a 3x3 valid-neighbour mean filter. Cells with
    insufficient neighbourhood support are excluded rather than filled across
    NoData gaps. This is a local terrain descriptor, not a survey-grade slope
    product.
    """
    values = np.asarray(ground, dtype=np.float64)
    if values.ndim != 2 or cell_size_m <= 0 or not math.isfinite(cell_size_m):
        raise ValueError("ground must be a 2-D grid and cell_size_m must be positive")
    valid = np.isfinite(values)
    count_ground = int(np.count_nonzero(valid))
    if count_ground < 25:
        raise RuntimeError("Too few valid class-2 ground cells for terrain metrics")

    elevations = values[valid]
    p05, p50, p95 = np.quantile(elevations, [0.05, 0.50, 0.95])

    padded = np.pad(values, 1, mode="constant", constant_values=np.nan)
    total = np.zeros_like(values)
    neighbours = np.zeros(values.shape, dtype=np.uint8)
    rows, cols = values.shape
    for dy in range(3):
        for dx in range(3):
            window = padded[dy:dy + rows, dx:dx + cols]
            mask = np.isfinite(window)
            total += np.where(mask, window, 0.0)
            neighbours += mask.astype(np.uint8)
    smoothed = np.full(values.shape, np.nan, dtype=np.float64)
    enough = neighbours >= 5
    smoothed[enough] = total[enough] / neighbours[enough]

    if rows < 3 or cols < 3:
        raise RuntimeError("Ground grid is too small for finite-difference slope")
    dzdx = (smoothed[1:-1, 2:] - smoothed[1:-1, :-2]) / (2.0 * cell_size_m)
    dzdy = (smoothed[2:, 1:-1] - smoothed[:-2, 1:-1]) / (2.0 * cell_size_m)
    slope_valid = np.isfinite(dzdx) & np.isfinite(dzdy)
    if not np.any(slope_valid):
        raise RuntimeError("No complete neighbouring ground cells for slope estimation")
    slope_deg = np.degrees(np.arctan(np.hypot(dzdx[slope_valid], dzdy[slope_valid])))
    slope_p50, slope_p90, slope_p95 = np.quantile(slope_deg, [0.50, 0.90, 0.95])

    return {
        "ground_valid_cells": count_ground,
        "ground_valid_fraction": float(np.mean(valid)),
        "ground_elevation_min_m": float(np.min(elevations)),
        "ground_elevation_max_m": float(np.max(elevations)),
        "ground_elevation_p05_m": float(p05),
        "ground_elevation_median_m": float(p50),
        "ground_elevation_p95_m": float(p95),
        "ground_relief_p95_p05_m": float(p95 - p05),
        "slope_method": "3x3_valid_neighbour_mean_then_central_finite_difference",
        "slope_cell_size_m": float(cell_size_m),
        "slope_valid_cells": int(len(slope_deg)),
        "slope_p50_deg": float(slope_p50),
        "slope_p90_deg": float(slope_p90),
        "slope_p95_deg": float(slope_p95),
        "slope_max_deg": float(np.max(slope_deg)),
        "slope_fraction_ge_10deg": float(np.mean(slope_deg >= 10.0)),
        "slope_fraction_ge_20deg": float(np.mean(slope_deg >= 20.0)),
        "slope_fraction_ge_30deg": float(np.mean(slope_deg >= 30.0)),
    }


def sun_vector_grid_azimuth(azimuth_deg: float, altitude_deg: float) -> np.ndarray:
    """Unit vector to sun; azimuth clockwise from projected grid north."""
    if not (0.0 <= altitude_deg <= 90.0):
        raise ValueError("altitude_deg must be in [0, 90]")
    if not math.isfinite(azimuth_deg):
        raise ValueError("azimuth_deg must be finite")
    az = math.radians(azimuth_deg % 360.0)
    alt = math.radians(altitude_deg)
    return np.asarray(
        [math.cos(alt) * math.sin(az),
         math.cos(alt) * math.cos(az),
         math.sin(alt)],
        dtype=np.float64,
    )


def build_triangles_from_dsm(
    dsm: np.ndarray,
    x_centres: np.ndarray,
    y_centres: np.ndarray,
    receiver_x: float,
    receiver_y: float,
    receiver_z: float,
) -> np.ndarray:
    """Triangulate complete 2x2 DSM cells; never bridge NoData holes."""
    values = np.asarray(dsm, dtype=np.float64)
    xs = np.asarray(x_centres, dtype=np.float64)
    ys = np.asarray(y_centres, dtype=np.float64)
    if values.ndim != 2 or values.shape != (len(ys), len(xs)):
        raise ValueError("DSM shape must be (len(y_centres), len(x_centres))")
    if len(xs) < 2 or len(ys) < 2:
        raise ValueError("DSM must have at least 2 rows and 2 columns")
    valid = np.isfinite(values)
    quads = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
    if not np.any(quads):
        return np.empty((0, 3, 3), dtype=np.float64)

    xx, yy = np.meshgrid(xs - receiver_x, ys - receiver_y)
    zz = values - receiver_z
    vertices = np.stack((xx, yy, zz), axis=-1)
    p00 = vertices[:-1, :-1]
    p10 = vertices[:-1, 1:]
    p01 = vertices[1:, :-1]
    p11 = vertices[1:, 1:]
    first = np.stack((p00, p10, p11), axis=2)[quads]
    second = np.stack((p00, p11, p01), axis=2)[quads]
    return np.ascontiguousarray(np.concatenate((first, second), axis=0), dtype=np.float64)



def _select_receiver_candidate(
    candidates: list[dict[str, float]],
    *,
    centre_x: float,
    centre_y: float,
) -> dict[str, float]:
    """Prefer a prescreened partial-shadow patch; otherwise use median context."""
    median_elevated = float(np.median(
        [item["elevated_surrounding_cells"] for item in candidates]
    ))
    partial = [
        item for item in candidates
        if 0.10 <= item.get("pilot_shadow_fraction_9x9", -1.0) <= 0.90
    ]
    if partial:
        partial.sort(key=lambda item: (
            abs(item["pilot_shadow_fraction_9x9"] - 0.50),
            -item["receiver_dsm_coverage"],
            item["ground_relief_p95_p05_m"],
            math.hypot(item["receiver_x_m"] - centre_x, item["receiver_y_m"] - centre_y),
        ))
        chosen = dict(partial[0])
        chosen["selection_strategy"] = "coarse_9x9_partial_shadow_screen_target_0.5"
    else:
        ordered = sorted(candidates, key=lambda item: (
            abs(item["elevated_surrounding_cells"] - median_elevated),
            -item["receiver_dsm_coverage"],
            item["ground_relief_p95_p05_m"],
            math.hypot(item["receiver_x_m"] - centre_x, item["receiver_y_m"] - centre_y),
        ))
        chosen = dict(ordered[0])
        chosen["selection_strategy"] = "median_neighbour_obstruction_fallback"
    chosen["candidate_patch_count"] = float(len(candidates))
    chosen["median_elevated_surrounding_cells_among_candidates"] = median_elevated
    chosen["partial_shadow_candidate_count_9x9"] = float(len(partial))
    return chosen

def choose_clear_receiver(
    dsm: np.ndarray,
    ground: np.ndarray,
    x_centres: np.ndarray,
    y_centres: np.ndarray,
    *,
    half_width_m: float,
    receiver_height_m: float,
    cell_size_m: float,
    search_margin_m: float = 30.0,
    max_ground_relief_m: float = 0.75,
    occluder_triangles_global: np.ndarray | None = None,
    sun_direction: np.ndarray | None = None,
    screen_max_distance_m: float = 320.0,
    screen_samples_per_axis: int = 9,
    candidate_spacing_m: float = 5.0,
    prepared_bvh_global: dict | None = None,
) -> dict[str, float]:
    """Find a locally flat, clear patch with elevated geometry nearby."""
    if half_width_m <= 0 or receiver_height_m <= 0 or cell_size_m <= 0:
        raise ValueError("receiver and grid dimensions must be positive")
    if not math.isfinite(candidate_spacing_m) or candidate_spacing_m <= 0.0:
        raise ValueError("candidate_spacing_m must be positive and finite")
    dsm = np.asarray(dsm, dtype=np.float64)
    ground = np.asarray(ground, dtype=np.float64)
    if dsm.shape != ground.shape or dsm.shape != (len(y_centres), len(x_centres)):
        raise ValueError("DSM, ground and coordinate grids must have matching shapes")

    radius = max(1, int(math.floor(half_width_m / cell_size_m)))
    margin = max(radius + 1, int(math.ceil(search_margin_m / cell_size_m)))
    stride = max(1, int(round(candidate_spacing_m / cell_size_m)))
    ny, nx = dsm.shape
    candidates: list[dict[str, float]] = []

    for iy in range(margin, ny - margin, stride):
        for ix in range(margin, nx - margin, stride):
            ys = slice(iy - radius, iy + radius + 1)
            xs = slice(ix - radius, ix + radius + 1)
            local_ground = ground[ys, xs]
            local_dsm = dsm[ys, xs]
            g = local_ground[np.isfinite(local_ground)]
            s = local_dsm[np.isfinite(local_dsm)]
            if g.size < 5 or s.size < 5:
                continue
            if g.size / local_ground.size < 0.5:
                continue
            if np.count_nonzero(np.isfinite(local_dsm)) / local_dsm.size < 0.8:
                continue
            g05, g50, g95 = np.quantile(g, [0.05, 0.50, 0.95])
            relief = float(g95 - g05)
            if relief > max_ground_relief_m:
                continue
            receiver_z = float(g50 + receiver_height_m)
            if float(np.quantile(s, 0.95)) >= receiver_z - 0.10:
                continue

            outer_y = slice(iy - margin, iy + margin + 1)
            outer_x = slice(ix - margin, ix + margin + 1)
            surround = dsm[outer_y, outer_x]
            ring_mask = np.ones(surround.shape, dtype=bool)
            ring_mask[margin-radius:margin+radius+1,
                      margin-radius:margin+radius+1] = False
            ring_values = surround[ring_mask]
            elevated = int(np.count_nonzero(
                np.isfinite(ring_values) & (ring_values > receiver_z + 1.0)
            ))
            if elevated == 0:
                continue

            coverage = float(np.count_nonzero(np.isfinite(local_dsm)) / local_dsm.size)
            location = {
                "receiver_x_m": float(x_centres[ix]),
                "receiver_y_m": float(y_centres[iy]),
                "receiver_z_m": receiver_z,
                "ground_relief_p95_p05_m": relief,
                "receiver_dsm_coverage": coverage,
                "elevated_surrounding_cells": float(elevated),
            }
            candidates.append(location)

    if not candidates:
        raise RuntimeError(
            "No clear, locally flat receiver patch was found. "
            "Inspect the crop or adjust receiver parameters; no patch was fabricated."
        )

    if (occluder_triangles_global is None) != (sun_direction is None):
        raise ValueError("global occluder triangles and sun_direction must be supplied together")
    if occluder_triangles_global is not None and len(occluder_triangles_global):
        sun = np.asarray(sun_direction, dtype=np.float64).reshape(3)
        sun_norm = float(np.linalg.norm(sun))
        if not math.isfinite(sun_norm) or sun_norm <= 1e-12 or sun[2] <= 0:
            raise ValueError("sun_direction must be finite, non-zero and point upward")
        sun /= sun_norm
        if screen_samples_per_axis < 2:
            raise ValueError("screen_samples_per_axis must be >= 2")
        offsets = (
            (np.arange(screen_samples_per_axis, dtype=np.float64) + 0.5)
            / screen_samples_per_axis * (2.0 * half_width_m) - half_width_m
        )
        ox, oy = np.meshgrid(offsets, offsets)
        local_xy = np.column_stack((ox.ravel(), oy.ravel()))
        batches = []
        for candidate in candidates:
            z = np.full((len(local_xy), 1), candidate["receiver_z_m"], dtype=np.float64)
            xy = local_xy + np.asarray(
                [candidate["receiver_x_m"], candidate["receiver_y_m"]], dtype=np.float64
            )
            batches.append(np.column_stack((xy, z)))
        sample_points = np.concatenate(batches, axis=0)
        origins = sample_points + sun[None, :] * 1e-5
        bvh = (
            prepared_bvh_global
            if prepared_bvh_global is not None
            else prepare_triangle_bvh(occluder_triangles_global)
        )
        hits = trace_parallel_shadow_rays(
            origins, sun, occluder_triangles_global,
            max_distance=screen_max_distance_m,
            min_distance=1e-5,
            prepared_bvh=bvh,
        )
        blocked = np.all(np.isfinite(hits), axis=1)
        per_patch = blocked.reshape(len(candidates), -1).mean(axis=1)
        for candidate, fraction in zip(candidates, per_patch):
            candidate["pilot_shadow_fraction_9x9"] = float(fraction)
        candidates_with_partial = sum(
            0.10 <= item["pilot_shadow_fraction_9x9"] <= 0.90
            for item in candidates
        )
    else:
        candidates_with_partial = 0

    centre_x = float((x_centres[0] + x_centres[-1]) * 0.5)
    centre_y = float((y_centres[0] + y_centres[-1]) * 0.5)
    chosen = _select_receiver_candidate(
        candidates, centre_x=centre_x, centre_y=centre_y
    )
    chosen["pilot_screen_samples_per_axis"] = float(screen_samples_per_axis)
    chosen["pilot_screen_ray_count"] = float(
        len(candidates) * screen_samples_per_axis * screen_samples_per_axis
        if occluder_triangles_global is not None else 0
    )
    return chosen


def load_laz_grid(
    input_path: Path,
    *,
    roi_width_m: float = 160.0,
    cell_size_m: float = 1.0,
    roi_center_wgs84: tuple[float, float] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Stream LAZ into a first-return DSM and class-2 ground grid."""
    try:
        import laspy
        from pyproj import CRS, Transformer
    except ImportError as exc:
        raise RuntimeError("Install laspy[lazrs] and pyproj") from exc

    if roi_width_m <= 0 or cell_size_m <= 0:
        raise ValueError("ROI width and cell size must be positive")

    with laspy.open(str(input_path)) as reader:
        header = reader.header
        source_crs = header.parse_crs()
        if source_crs is None:
            raise RuntimeError("LAS/LAZ has no embedded CRS; refusing coordinate assumptions")
        crs = CRS.from_user_input(source_crs)
        horizontal = crs.to_2d()
        if not horizontal.is_projected:
            raise RuntimeError(f"Projected metric CRS required, got: {crs.name}")
        units = [axis.unit_name.lower() for axis in horizontal.axis_info[:2]]
        if len(units) != 2 or any(
            unit not in ("metre", "meter", "metres", "meters") for unit in units
        ):
            raise RuntimeError(f"Horizontal axes must use metres, got: {units}")
        vertical_crs = next((sub for sub in crs.sub_crs_list if sub.is_vertical), None)
        vertical_units = (
            [axis.unit_name.lower() for axis in vertical_crs.axis_info]
            if vertical_crs is not None else []
        )
        if vertical_units and any(
            unit not in ("metre", "meter", "metres", "meters") for unit in vertical_units
        ):
            raise RuntimeError(f"Vertical axis must use metres, got: {vertical_units}")

        mins = np.asarray(header.mins, dtype=np.float64)
        maxs = np.asarray(header.maxs, dtype=np.float64)
        if roi_center_wgs84 is None:
            centre_x = float((mins[0] + maxs[0]) * 0.5)
            centre_y = float((mins[1] + maxs[1]) * 0.5)
            roi_center_source = "las_header_bounds_center"
        else:
            lon, lat = (float(roi_center_wgs84[0]), float(roi_center_wgs84[1]))
            if not (math.isfinite(lon) and math.isfinite(lat)
                    and -180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                raise ValueError("roi_center_wgs84 must be finite (longitude, latitude)")
            transformer = Transformer.from_crs(
                CRS.from_epsg(4326), horizontal, always_xy=True
            )
            centre_x, centre_y = transformer.transform(lon, lat)
            if not (math.isfinite(centre_x) and math.isfinite(centre_y)):
                raise RuntimeError("Could not transform WGS84 ROI centre to source CRS")
            roi_center_source = "explicit_wgs84_transformed_to_source_crs"
        x_min = centre_x - roi_width_m / 2.0
        y_min = centre_y - roi_width_m / 2.0
        if (
            x_min < mins[0] or y_min < mins[1]
            or x_min + roi_width_m > maxs[0]
            or y_min + roi_width_m > maxs[1]
        ):
            raise RuntimeError(
                "Requested ROI is not fully contained by the LAZ header bounds; "
                "refusing to silently shift or truncate the terrain sample"
            )
        n = int(math.ceil(roi_width_m / cell_size_m))
        x_centres = x_min + (np.arange(n, dtype=np.float64) + 0.5) * cell_size_m
        y_centres = y_min + (np.arange(n, dtype=np.float64) + 0.5) * cell_size_m
        dsm = np.full((n, n), -np.inf, dtype=np.float64)
        ground_sum = np.zeros((n, n), dtype=np.float64)
        ground_count = np.zeros((n, n), dtype=np.uint32)
        dsm_count = np.zeros((n, n), dtype=np.uint32)
        class_counts: dict[str, int] = {}
        points_in_roi = first_returns_used = ground_returns_used = 0

        for points in reader.chunk_iterator(1_000_000):
            x = np.asarray(points.x, dtype=np.float64)
            y = np.asarray(points.y, dtype=np.float64)
            z = np.asarray(points.z, dtype=np.float64)
            classification = np.asarray(points.classification, dtype=np.uint8)
            inside = (
                (x >= x_min) & (x < x_min + roi_width_m)
                & (y >= y_min) & (y < y_min + roi_width_m)
                & np.isfinite(z)
            )
            if not np.any(inside):
                continue
            points_in_roi += int(np.count_nonzero(inside))
            local_cls = classification[inside]
            unique, counts = np.unique(local_cls, return_counts=True)
            for class_id, count in zip(unique, counts):
                key = str(int(class_id))
                class_counts[key] = class_counts.get(key, 0) + int(count)

            ix = np.floor((x[inside] - x_min) / cell_size_m).astype(np.int64)
            iy = np.floor((y[inside] - y_min) / cell_size_m).astype(np.int64)
            flat = iy * n + ix
            local_z = z[inside]
            local_class = classification[inside]
            returns = np.asarray(points.return_number, dtype=np.uint8)[inside]

            first = (returns == 1) & np.isin(local_class, DSM_CLASSES)
            if np.any(first):
                flat_first, z_first = flat[first], local_z[first]
                np.maximum.at(dsm.reshape(-1), flat_first, z_first)
                np.add.at(dsm_count.reshape(-1), flat_first, 1)
                first_returns_used += int(np.count_nonzero(first))

            ground_mask = local_class == GROUND_CLASS
            if np.any(ground_mask):
                np.add.at(ground_sum.reshape(-1), flat[ground_mask], local_z[ground_mask])
                np.add.at(ground_count.reshape(-1), flat[ground_mask], 1)
                ground_returns_used += int(np.count_nonzero(ground_mask))

        dsm[~np.isfinite(dsm)] = np.nan
        ground = np.full((n, n), np.nan, dtype=np.float64)
        valid_ground = ground_count > 0
        ground[valid_ground] = ground_sum[valid_ground] / ground_count[valid_ground]

        metadata = {
            "file_name": input_path.name,
            "file_size_bytes": input_path.stat().st_size,
            "sha256": sha256_file(input_path),
            "las_version": str(header.version),
            "point_format": str(header.point_format),
            "header_point_count": int(header.point_count),
            "points_in_roi": points_in_roi,
            "first_returns_used_for_dsm": first_returns_used,
            "class_2_ground_returns_used": ground_returns_used,
            "classification_histogram_in_roi": class_counts,
            "source_crs_name": crs.name,
            "source_crs_wkt": crs.to_wkt(),
            "horizontal_units": units,
            "horizontal_crs_name": horizontal.name,
            "horizontal_crs_wkt": horizontal.to_wkt(),
            "horizontal_epsg": horizontal.to_epsg(),
            "vertical_crs_name": vertical_crs.name if vertical_crs is not None else None,
            "vertical_epsg": vertical_crs.to_epsg() if vertical_crs is not None else None,
            "vertical_crs_datum": (
                vertical_crs.datum.name if vertical_crs is not None and vertical_crs.datum else None
            ),
            "vertical_units": vertical_units,
            "vertical_reference_status": (
                "declared_in_source_crs" if vertical_crs is not None else "not_declared_in_source_crs"
            ),
            "header_bounds_xyz": {"min": mins.tolist(), "max": maxs.tolist()},
            "processing_roi_bounds_xy": [
                x_min, x_min + roi_width_m, y_min, y_min + roi_width_m
            ],
            "processing_roi_center_xy": [float(centre_x), float(centre_y)],
            "processing_roi_center_source": roi_center_source,
            "processing_roi_center_wgs84": (
                list(roi_center_wgs84) if roi_center_wgs84 is not None else None
            ),
            "cell_size_m": cell_size_m,
            "grid_shape_rows_cols": [n, n],
            "valid_dsm_cells": int(np.count_nonzero(np.isfinite(dsm))),
            "valid_ground_cells": int(np.count_nonzero(np.isfinite(ground))),
            "dsm_point_density_per_m2": float(first_returns_used / (roi_width_m ** 2)),
            "dsm_return_classes": list(DSM_CLASSES),
            "ground_return_class": GROUND_CLASS,
            "terrain_metrics": terrain_quality_metrics(ground, cell_size_m),
        }
        if first_returns_used == 0 or ground_returns_used == 0:
            raise RuntimeError("ROI lacks first returns or class-2 ground returns")
    return dsm, ground, x_centres, y_centres, metadata


def run_scene(
    input_path: Path,
    output_dir: Path,
    *,
    scene_id: str,
    roi_width_m: float,
    cell_size_m: float,
    receiver_half_width_m: float,
    receiver_height_m: float,
    grid_azimuth_deg: float,
    solar_altitude_deg: float,
    max_rays: int,
    reference_samples_axis: int,
    max_receiver_ground_relief_m: float = 0.75,
    roi_center_wgs84: tuple[float, float] | None = None,
    candidate_spacing_m: float = 5.0,
) -> dict[str, Any]:
    from solar.taser_adaptive import taser_adaptive_shadow_fraction, uniform_shadow_fraction

    started = time.perf_counter()
    dsm, ground, x_centres, y_centres, metadata = load_laz_grid(
        input_path, roi_width_m=roi_width_m, cell_size_m=cell_size_m,
        roi_center_wgs84=roi_center_wgs84,
    )
    sun = sun_vector_grid_azimuth(grid_azimuth_deg, solar_altitude_deg)
    global_triangles = build_triangles_from_dsm(
        dsm, x_centres, y_centres, 0.0, 0.0, 0.0
    )
    if len(global_triangles) < 2:
        raise RuntimeError("DSM produced too few obstacle triangles")

    receiver = choose_clear_receiver(
        dsm, ground, x_centres, y_centres,
        half_width_m=receiver_half_width_m,
        receiver_height_m=receiver_height_m,
        cell_size_m=cell_size_m,
        max_ground_relief_m=max_receiver_ground_relief_m,
        occluder_triangles_global=global_triangles,
        sun_direction=sun,
        screen_max_distance_m=roi_width_m * 2.0,
        screen_samples_per_axis=9,
        candidate_spacing_m=candidate_spacing_m,
    )
    triangles = build_triangles_from_dsm(
        dsm, x_centres, y_centres,
        receiver["receiver_x_m"], receiver["receiver_y_m"],
        receiver["receiver_z_m"],
    )
    if len(triangles) < 2:
        raise RuntimeError("DSM produced too few obstacle triangles")
    half = receiver_half_width_m
    receiver_bounds = (-half, half, -half, half)

    t0 = time.perf_counter()
    taser = taser_adaptive_shadow_fraction(
        receiver_bounds, triangles, sun,
        absolute_tolerance=0.0025, max_rays=max_rays,
        max_depth=12, max_cells=8000,
        max_distance=roi_width_m * 2.0, direct_energy_weight=1.0,
    )
    taser_seconds = time.perf_counter() - t0

    t0 = time.perf_counter()
    reference_fraction, reference_rays = uniform_shadow_fraction(
        receiver_bounds, triangles, sun,
        samples_per_axis=reference_samples_axis,
        max_distance=roi_width_m * 2.0,
    )
    reference_seconds = time.perf_counter() - t0

    result = {
        "classification": "REAL_LIDAR_GEOMETRY_NUMERICAL_REFERENCE",
        "stage": "01_real_geometry",
        "scene_id": scene_id,
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_commit": os.environ.get("GITHUB_SHA", "unknown"),
        "software": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "source": metadata,
        "receiver": {
            **receiver,
            "half_width_m": receiver_half_width_m,
            "height_above_local_median_ground_m": receiver_height_m,
            "receiver_bounds_local_m": list(receiver_bounds),
            "placement_note": "Algorithmically selected test patch; not a surveyed PV installation.",
        },
        "geometry": {
            "dsm_valid_fraction": float(np.isfinite(dsm).mean()),
            "ground_valid_fraction": float(np.isfinite(ground).mean()),
            "obstacle_triangle_count": int(len(triangles)),
            "triangle_model": "2.5D upper-surface triangulation from first-return gridded point cloud; incomplete 2x2 cells omitted",
        },
        "sun": {
            "grid_azimuth_deg_clockwise_from_grid_north": grid_azimuth_deg % 360.0,
            "altitude_deg": solar_altitude_deg,
            "unit_vector_toward_sun_local_grid_ENU": sun.tolist(),
        },
        "taser": {
            "shadow_fraction": float(taser.shadow_fraction),
            "estimated_absolute_error": float(taser.estimated_absolute_error),
            "rays_cast": int(taser.rays_cast),
            "refined_cells": int(taser.refined_cells),
            "leaf_cells": int(taser.leaf_cells),
            "maximum_depth_reached": int(taser.maximum_depth_reached),
            "status": taser.status,
            "runtime_seconds": taser_seconds,
        },
        "dense_uniform_numerical_reference": {
            "shadow_fraction": float(reference_fraction),
            "rays_cast": int(reference_rays),
            "samples_per_axis": reference_samples_axis,
            "runtime_seconds": reference_seconds,
            "not_ground_truth": True,
        },
        "comparison": {
            "absolute_fraction_difference_to_dense_uniform_reference": float(
                abs(taser.shadow_fraction - reference_fraction)
            ),
            "interpretation": "Numerical cross-check on the same LiDAR-derived mesh, not independently observed shadow truth.",
        },
        "total_runtime_seconds": time.perf_counter() - started,
        "limitations": [
            "Current TASER core accepts only a horizontal rectangular receiver at z=0.",
            "The DSM mesh is a 2.5D raster-derived surface, not a watertight building/terrain solid.",
            "The receiver patch is algorithmically placed, not a surveyed physical PV panel.",
            "Solar direction is a controlled grid-azimuth input, not a timestamp-derived sun position.",
            "This is not field-shadow, irradiance, electrical-power or energy-yield validation.",
            "Terrain metrics describe the gridded class-2 DTM and do not validate tilted receivers.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"{scene_id}_real_geometry.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    np.savez_compressed(
        output_dir / f"{scene_id}_dsm_local.npz",
        dsm=dsm.astype(np.float32), ground=ground.astype(np.float32),
        x_centres=x_centres.astype(np.float64), y_centres=y_centres.astype(np.float64),
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--roi-width-m", type=float, default=160.0)
    parser.add_argument("--cell-size-m", type=float, default=1.0)
    parser.add_argument("--receiver-half-width-m", type=float, default=2.5)
    parser.add_argument("--receiver-height-m", type=float, default=1.8)
    parser.add_argument("--grid-azimuth-deg", type=float, default=135.0)
    parser.add_argument("--solar-altitude-deg", type=float, default=35.0)
    parser.add_argument("--max-rays", type=int, default=250000)
    parser.add_argument("--reference-samples-axis", type=int, default=192)
    parser.add_argument("--max-receiver-ground-relief-m", type=float, default=0.75)
    args = parser.parse_args()

    inputs = [
        ("enschede_centre", args.raw_dir / "34FN2_13.LAZ"),
        ("enschede_rigtersbleek", args.raw_dir / "34FN2_12.LAZ"),
        ("tollebeek_rural", args.raw_dir / "20FN1_14.LAZ"),
    ]
    outputs: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for scene_id, path in inputs:
        if not path.is_file():
            failures.append({"scene_id": scene_id, "error": f"Missing input: {path}"})
            continue
        try:
            print(f"[START] {scene_id}: {path}", flush=True)
            result = run_scene(
                path, args.output_dir, scene_id=scene_id,
                roi_width_m=args.roi_width_m, cell_size_m=args.cell_size_m,
                receiver_half_width_m=args.receiver_half_width_m,
                receiver_height_m=args.receiver_height_m,
                grid_azimuth_deg=args.grid_azimuth_deg,
                solar_altitude_deg=args.solar_altitude_deg,
                max_rays=args.max_rays,
                reference_samples_axis=args.reference_samples_axis,
                max_receiver_ground_relief_m=args.max_receiver_ground_relief_m,
            )
            outputs.append(result)
            print(
                f"[DONE] {scene_id}: TASER={result['taser']['shadow_fraction']:.8f}, "
                f"reference={result['dense_uniform_numerical_reference']['shadow_fraction']:.8f}, "
                f"delta={result['comparison']['absolute_fraction_difference_to_dense_uniform_reference']:.8g}, "
                f"status={result['taser']['status']}", flush=True,
            )
        except Exception as exc:
            failures.append({"scene_id": scene_id, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[FAIL] {scene_id}: {failures[-1]['error']}", flush=True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "classification": "REAL_LIDAR_GEOMETRY_NUMERICAL_REFERENCE",
        "completed_scenes": [item["scene_id"] for item in outputs],
        "failed_scenes": failures,
        "important_note": "Only completed scenes with JSON records count as executed; download alone is not validation.",
    }
    (args.output_dir / "stage01_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if outputs:
        fields = [
            "scene_id", "points_in_roi", "valid_dsm_cells", "obstacle_triangle_count",
            "receiver_z_m", "shadow_fraction_taser", "shadow_fraction_reference",
            "absolute_difference", "taser_runtime_seconds", "reference_runtime_seconds",
            "taser_status",
        ]
        with (args.output_dir / "stage01_summary.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for item in outputs:
                writer.writerow({
                    "scene_id": item["scene_id"],
                    "points_in_roi": item["source"]["points_in_roi"],
                    "valid_dsm_cells": item["source"]["valid_dsm_cells"],
                    "obstacle_triangle_count": item["geometry"]["obstacle_triangle_count"],
                    "receiver_z_m": item["receiver"]["receiver_z_m"],
                    "shadow_fraction_taser": item["taser"]["shadow_fraction"],
                    "shadow_fraction_reference": item["dense_uniform_numerical_reference"]["shadow_fraction"],
                    "absolute_difference": item["comparison"]["absolute_fraction_difference_to_dense_uniform_reference"],
                    "taser_runtime_seconds": item["taser"]["runtime_seconds"],
                    "reference_runtime_seconds": item["dense_uniform_numerical_reference"]["runtime_seconds"],
                    "taser_status": item["taser"]["status"],
                })
    if failures or len(outputs) != len(inputs):
        raise SystemExit(f"Stage 01 incomplete: {len(outputs)} scenes succeeded, {len(failures)} failed")


if __name__ == "__main__":
    main()
