"""Deterministic adaptive shadow-area integration prototype for TASER.

Scope: a horizontal rectangular receiver in the z=0 plane and opaque
world-space triangle obstacles. Uses Mahras' NumPy BVH/Moller-Trumbore ray
tracer. The reported coarse/fine discrepancy is an a-posteriori estimator,
not a mathematically guaranteed error bound.

Not implemented: tilted/arbitrary receivers, stochastic terrain UQ,
solar-disc integration, diffuse-sky/ground visibility, vegetation transmission,
or PV cell/bypass-diode electrical mismatch.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Iterable

import numpy as np

from view.solar_shadow_geometry import prepare_triangle_bvh, trace_parallel_shadow_rays

_QUADRATURE_ORDER = 3
_SAMPLES_PER_CELL = _QUADRATURE_ORDER ** 2
_CHILDREN_PER_SPLIT = 4
_RAYS_PER_CELL_ESTIMATE = _SAMPLES_PER_CELL * (1 + _CHILDREN_PER_SPLIT)
_RAYS_PER_SPLIT = _CHILDREN_PER_SPLIT * _RAYS_PER_CELL_ESTIMATE


@dataclass(frozen=True)
class TASERResult:
    shadow_fraction: float
    estimated_absolute_error: float
    rays_cast: int
    refined_cells: int
    leaf_cells: int
    maximum_depth_reached: int
    status: str
    direct_energy_weight: float
    cells_evaluated: int = 0
    max_cells: int = 0


@dataclass
class _Cell:
    bounds: tuple[float, float, float, float]
    depth: int
    coarse_shadow: float
    fine_shadow: float
    boundary_score: float
    discrepancy_score: float
    importance_score: float
    estimated_error: float
    priority: float
    rays_used: int


def _unit_vector(vector: Iterable[float]) -> np.ndarray:
    value = np.asarray(vector, dtype=np.float64).reshape(3)
    if not np.all(np.isfinite(value)):
        raise ValueError("sun_direction must contain finite values")
    norm = float(np.linalg.norm(value))
    if norm <= 1e-12:
        raise ValueError("sun_direction must be non-zero")
    if value[2] <= 0.0:
        raise ValueError("sun_direction must point into the upper hemisphere")
    return value / norm


def _validate_bounds(receiver_bounds: Iterable[float]) -> tuple[float, float, float, float]:
    try:
        values = tuple(float(v) for v in receiver_bounds)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("receiver_bounds must contain four finite values") from exc
    if len(values) != 4:
        raise ValueError("receiver_bounds must be (xmin, xmax, ymin, ymax)")
    x0, x1, y0, y1 = values
    if not all(math.isfinite(v) for v in values) or x1 <= x0 or y1 <= y0:
        raise ValueError("receiver_bounds must define a finite positive rectangle")
    area = (x1 - x0) * (y1 - y0)
    if not math.isfinite(area) or area <= 0.0:
        raise ValueError("receiver_bounds produce an invalid area")
    return x0, x1, y0, y1


def _validate_triangles(obstacle_triangles: np.ndarray) -> np.ndarray:
    try:
        triangles = np.asarray(obstacle_triangles, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("obstacle_triangles must be a numeric array") from exc
    if triangles.size == 0:
        return np.empty((0, 3, 3), dtype=np.float64)
    if triangles.ndim != 3 or triangles.shape[1:] != (3, 3):
        raise ValueError("obstacle_triangles must have shape (n, 3, 3)")
    if not np.all(np.isfinite(triangles)):
        raise ValueError("obstacle_triangles must contain only finite coordinates")
    return np.ascontiguousarray(triangles, dtype=np.float64)



def _clip_polygon_z(polygon: np.ndarray, limit: float, keep_above: bool) -> np.ndarray:
    """Clip a 3-D convex polygon against one horizontal z half-space."""
    if len(polygon) == 0:
        return np.empty((0, 3), dtype=np.float64)
    output: list[np.ndarray] = []
    previous = polygon[-1]
    previous_inside = previous[2] >= limit if keep_above else previous[2] <= limit
    for current in polygon:
        current_inside = current[2] >= limit if keep_above else current[2] <= limit
        if current_inside != previous_inside:
            denominator = current[2] - previous[2]
            if abs(denominator) > 1e-15:
                fraction = (limit - previous[2]) / denominator
                output.append(previous + fraction * (current - previous))
        if current_inside:
            output.append(current)
        previous, previous_inside = current, current_inside
    return np.asarray(output, dtype=np.float64).reshape(-1, 3)


def _clip_polygon_2d_axis(
    polygon: np.ndarray, axis: int, limit: float, keep_above: bool
) -> np.ndarray:
    if len(polygon) == 0:
        return np.empty((0, 2), dtype=np.float64)
    output: list[np.ndarray] = []
    previous = polygon[-1]
    previous_inside = previous[axis] >= limit if keep_above else previous[axis] <= limit
    for current in polygon:
        current_inside = current[axis] >= limit if keep_above else current[axis] <= limit
        if current_inside != previous_inside:
            denominator = current[axis] - previous[axis]
            if abs(denominator) > 1e-15:
                fraction = (limit - previous[axis]) / denominator
                output.append(previous + fraction * (current - previous))
        if current_inside:
            output.append(current)
        previous, previous_inside = current, current_inside
    return np.asarray(output, dtype=np.float64).reshape(-1, 2)


def _polygon_area_2d(polygon: np.ndarray) -> float:
    if len(polygon) < 3:
        return 0.0
    return float(abs(np.dot(polygon[:, 0], np.roll(polygon[:, 1], -1))
                     - np.dot(polygon[:, 1], np.roll(polygon[:, 0], -1))) * 0.5)


def _build_projected_shadow_index(
    triangles: np.ndarray,
    sun_direction: np.ndarray,
    max_distance: float,
    ray_epsilon: float,
) -> dict | None:
    """Build 2-D projected triangle footprints for the z=0 receiver plane.

    The sum of clipped projected triangle areas is an upper bound on the
    union's area (overlap is intentionally not subtracted). It is used only
    when all quadrature samples miss the shadow, to prevent false convergence.
    """
    if not len(triangles) or sun_direction[2] <= 1e-12:
        return None
    z_min = 2.0 * ray_epsilon * sun_direction[2]
    z_max = (max_distance + ray_epsilon) * sun_direction[2]
    if z_max <= z_min:
        return None

    polygons: list[np.ndarray] = []
    min_x: list[float] = []
    max_x: list[float] = []
    min_y: list[float] = []
    max_y: list[float] = []
    for triangle in triangles:
        polygon = _clip_polygon_z(triangle, z_min, keep_above=True)
        polygon = _clip_polygon_z(polygon, z_max, keep_above=False)
        if len(polygon) < 3:
            continue
        projected = polygon[:, :2] - (
            polygon[:, 2] / sun_direction[2]
        )[:, None] * sun_direction[:2][None, :]
        if not np.all(np.isfinite(projected)) or _polygon_area_2d(projected) <= 1e-15:
            continue
        polygons.append(projected)
        min_x.append(float(np.min(projected[:, 0])))
        max_x.append(float(np.max(projected[:, 0])))
        min_y.append(float(np.min(projected[:, 1])))
        max_y.append(float(np.max(projected[:, 1])))

    if not polygons:
        return None
    order = np.argsort(np.asarray(min_x), kind="mergesort")
    return {
        "polygons": polygons,
        "min_x": np.asarray(min_x, dtype=np.float64)[order],
        "max_x": np.asarray(max_x, dtype=np.float64)[order],
        "min_y": np.asarray(min_y, dtype=np.float64)[order],
        "max_y": np.asarray(max_y, dtype=np.float64)[order],
        "order": order,
    }


def _projected_shadow_area(
    bounds: tuple[float, float, float, float], index: dict | None
) -> float:
    """Return a conservative projected-occluder area sum clipped to a cell."""
    if index is None:
        return 0.0
    x0, x1, y0, y1 = bounds
    candidate_end = int(np.searchsorted(index["min_x"], x1, side="right"))
    if candidate_end == 0:
        return 0.0
    candidate_positions = np.arange(candidate_end, dtype=np.int64)
    candidate_ids = index["order"][candidate_positions]
    mask = (
        (index["max_x"][candidate_positions] >= x0)
        & (index["min_y"][candidate_positions] <= y1)
        & (index["max_y"][candidate_positions] >= y0)
    )
    candidate_ids = candidate_ids[mask]
    if not len(candidate_ids):
        return 0.0

    area_sum = 0.0
    for polygon_id in candidate_ids:
        polygon = index["polygons"][int(polygon_id)]
        clipped = _clip_polygon_2d_axis(polygon, 0, x0, True)
        clipped = _clip_polygon_2d_axis(clipped, 0, x1, False)
        clipped = _clip_polygon_2d_axis(clipped, 1, y0, True)
        clipped = _clip_polygon_2d_axis(clipped, 1, y1, False)
        area_sum += _polygon_area_2d(clipped)
    cell_area = (x1 - x0) * (y1 - y0)
    return min(cell_area, area_sum)


def _receiver_points(
    bounds: tuple[float, float, float, float], order: int = _QUADRATURE_ORDER
) -> tuple[np.ndarray, np.ndarray]:
    """Tensor Gauss-Legendre points and normalized area weights in a cell."""
    x0, x1, y0, y1 = bounds
    nodes, weights = np.polynomial.legendre.leggauss(order)
    xs = x0 + (nodes + 1.0) * 0.5 * (x1 - x0)
    ys = y0 + (nodes + 1.0) * 0.5 * (y1 - y0)
    points = np.asarray([(x, y) for y in ys for x in xs], dtype=np.float64)
    points = np.column_stack((points, np.zeros(len(points), dtype=np.float64)))
    normalized_weights = np.asarray(
        [wx * wy for wy in weights for wx in weights], dtype=np.float64
    ) / 4.0
    return points, normalized_weights


def _visibility(
    points: np.ndarray,
    sun_direction: np.ndarray,
    triangles: np.ndarray,
    max_distance: float,
    ray_epsilon: float,
    prepared_bvh: dict | None = None,
) -> np.ndarray:
    """Return True for unblocked receiver samples."""
    if len(points) == 0:
        return np.empty(0, dtype=bool)
    if len(triangles) == 0:
        return np.ones(len(points), dtype=bool)
    origins = points + sun_direction[None, :] * ray_epsilon
    hits = trace_parallel_shadow_rays(
        origins, sun_direction, triangles,
        max_distance=max_distance, min_distance=ray_epsilon,
        prepared_bvh=prepared_bvh,
    )
    return ~np.all(np.isfinite(hits), axis=1)


def _calculate_priority(
    estimated_error: float,
    uncertainty_score: float,
    boundary_score: float,
    discrepancy_score: float,
    importance_score: float,
    score_weights: tuple[float, float, float, float],
    incremental_cost: int,
) -> float:
    """Implement Pi_C = E_C * S_C / incremental_cost exactly."""
    scores = (uncertainty_score, boundary_score, discrepancy_score, importance_score)
    if any(not math.isfinite(v) or v < 0.0 or v > 1.0 for v in scores):
        raise ValueError("priority indicators must be finite values in [0, 1]")
    if not math.isfinite(estimated_error) or estimated_error < 0.0:
        raise ValueError("estimated_error must be finite and non-negative")
    if (isinstance(incremental_cost, bool)
            or int(incremental_cost) != incremental_cost
            or incremental_cost <= 0):
        raise ValueError("incremental_cost must be a positive integer")
    combined_score = sum(w * score for w, score in zip(score_weights, scores))
    # An active indicator can legitimately be zero in a cell even while the
    # aggregate error estimator remains positive. A zero priority would then
    # leave the heap with arbitrary insertion-order ties and can starve cells
    # whose error is still unresolved. Use an error-per-cost fallback only in
    # that degenerate case; it does not activate or borrow an inactive B/D/I
    # indicator, and preserves the requested ablation everywhere its cue is
    # informative.
    if estimated_error > 0.0 and combined_score <= 0.0:
        combined_score = 1.0
    return float(estimated_error * combined_score / int(incremental_cost))


def _can_split(bounds: tuple[float, float, float, float]) -> bool:
    x0, x1, y0, y1 = bounds
    xm, ym = x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5
    return x0 < xm < x1 and y0 < ym < y1


def _estimate_cell(
    bounds: tuple[float, float, float, float],
    depth: int,
    sun_direction: np.ndarray,
    triangles: np.ndarray,
    prepared_bvh: dict | None,
    projected_shadow_index: dict | None,
    max_distance: float,
    ray_epsilon: float,
    direct_energy_weight: float,
    area_total: float,
    error_scale: float,
    weights: tuple[float, float, float, float],
) -> _Cell:
    """Estimate a cell from a 3x3 parent rule and four 3x3 child rules."""
    x0, x1, y0, y1 = bounds
    xm, ym = x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5
    children = (
        (x0, xm, y0, ym), (xm, x1, y0, ym),
        (x0, xm, ym, y1), (xm, x1, ym, y1),
    )

    coarse_points, coarse_weights = _receiver_points(bounds)
    child_point_sets: list[np.ndarray] = []
    child_weight_sets: list[np.ndarray] = []
    for child_bounds in children:
        points, quadrature_weights = _receiver_points(child_bounds)
        child_point_sets.append(points)
        child_weight_sets.append(quadrature_weights)

    # Batch the parent and all four child estimators into one BVH traversal.
    # This preserves the exact quadrature points/order while avoiding five
    # small Python/BVH calls per cell estimate.
    batch_points = np.concatenate([coarse_points, *child_point_sets], axis=0)
    batch_visible = _visibility(
        batch_points, sun_direction, triangles, max_distance, ray_epsilon,
        prepared_bvh,
    )
    coarse_visible = batch_visible[:len(coarse_points)]
    coarse_shadow = float(np.dot(
        1.0 - coarse_visible.astype(float), coarse_weights
    ))

    child_shadows: list[float] = []
    child_samples: list[float] = []
    cursor_samples = len(coarse_points)
    for quadrature_weights in child_weight_sets:
        next_cursor = cursor_samples + len(quadrature_weights)
        visible = batch_visible[cursor_samples:next_cursor]
        blocked = 1.0 - visible.astype(float)
        child_shadows.append(float(np.dot(blocked, quadrature_weights)))
        child_samples.extend(blocked.tolist())
        cursor_samples = next_cursor

    rays_used = len(batch_points)
    fine_shadow = float(np.mean(child_shadows))
    discrepancy = abs(fine_shadow - coarse_shadow)
    discrepancy_score = min(1.0, discrepancy / max(error_scale, 1e-15))

    # Fraction of child cells containing both illuminated and blocked samples.
    child_mixed = 0
    cursor = 0
    for _ in children:
        local = child_samples[cursor:cursor + _SAMPLES_PER_CELL]
        cursor += _SAMPLES_PER_CELL
        if min(local) < 0.5 < max(local):
            child_mixed += 1
    boundary_score = child_mixed / float(_CHILDREN_PER_SPLIT)

    cell_area = (x1 - x0) * (y1 - y0)
    local_area_fraction = cell_area / area_total
    # A-posteriori coarse/fine discrepancy estimator, not a guaranteed bound.
    estimated_error = local_area_fraction * discrepancy
    # If all 45 samples are clear, use the projected obstacle footprint as a
    # conservative missed-shadow risk. Summed triangle areas upper-bound the
    # projected union; overlapping triangles may overestimate it.
    if coarse_shadow == 0.0 and fine_shadow == 0.0:
        missed_shadow_area = _projected_shadow_area(bounds, projected_shadow_index)
        estimated_error = max(estimated_error, missed_shadow_area / area_total)

    # In this horizontal planar prototype, energy relevance is a normalized
    # dimensionless [0, 1] input. It is not DNI or energy in physical units.
    # The former energy_error/(tolerance*same_weight) expression cancelled
    # the setting algebraically. A future general receiver should compute a
    # cell-local |dQ/dq_C| and normalize against a fixed, documented scale.
    importance_score = direct_energy_weight
    uncertainty_score = 0.0  # Stochastic terrain/input UQ is not implemented.
    priority = _calculate_priority(
        estimated_error, uncertainty_score, boundary_score,
        discrepancy_score, importance_score, weights, _RAYS_PER_SPLIT,
    )
    return _Cell(
        bounds=bounds, depth=depth, coarse_shadow=coarse_shadow,
        fine_shadow=fine_shadow, boundary_score=boundary_score,
        discrepancy_score=discrepancy_score, importance_score=importance_score,
        estimated_error=estimated_error, priority=priority, rays_used=rays_used,
    )


def taser_adaptive_shadow_fraction(
    receiver_bounds: tuple[float, float, float, float],
    obstacle_triangles: np.ndarray,
    sun_direction: Iterable[float],
    *,
    absolute_tolerance: float = 0.002,
    max_rays: int = 200_000,
    max_depth: int = 12,
    max_cells: int = 20_000,
    max_distance: float = 10_000.0,
    ray_epsilon: float = 1e-5,
    direct_energy_weight: float = 1.0,
    score_weights: tuple[float, float, float, float] = (0.25, 0.25, 0.25, 0.25),
) -> TASERResult:
    """Estimate direct-beam shadowed area fraction on a horizontal rectangle.

    direct_energy_weight is a dimensionless energy-relevance score in [0, 1],
    not DNI or energy in physical units. max_cells limits active leaf cells.
    estimated_absolute_error sums local coarse/fine discrepancy estimators; it
    is not a rigorous upper bound on the true integration error.
    """
    bounds = _validate_bounds(receiver_bounds)
    x0, x1, y0, y1 = bounds

    if not math.isfinite(absolute_tolerance) or absolute_tolerance <= 0.0:
        raise ValueError("absolute_tolerance must be positive and finite")
    if (isinstance(max_rays, bool) or int(max_rays) != max_rays
            or int(max_rays) < _RAYS_PER_CELL_ESTIMATE):
        raise ValueError(f"max_rays must be an integer >= {_RAYS_PER_CELL_ESTIMATE}")
    if isinstance(max_depth, bool) or int(max_depth) != max_depth or int(max_depth) < 0:
        raise ValueError("max_depth must be a non-negative integer")
    if isinstance(max_cells, bool) or int(max_cells) != max_cells or int(max_cells) < 1:
        raise ValueError("max_cells must be a positive integer")
    if not math.isfinite(ray_epsilon) or ray_epsilon <= 0.0:
        raise ValueError("ray_epsilon must be positive and finite")
    if not math.isfinite(max_distance) or max_distance <= ray_epsilon:
        raise ValueError("max_distance must be finite and greater than ray_epsilon")
    if not math.isfinite(direct_energy_weight) or not 0.0 <= direct_energy_weight <= 1.0:
        raise ValueError("direct_energy_weight must be a normalized value in [0, 1]")

    try:
        weights = tuple(float(w) for w in score_weights)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("score_weights must contain four finite values") from exc
    if len(weights) != 4 or any(not math.isfinite(w) or w < 0.0 for w in weights):
        raise ValueError("score_weights must contain four finite non-negative weights")
    if not math.isclose(sum(weights), 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError("score_weights must sum to one")
    # U is currently identically zero; do not allow all active B/D/I weights off.
    if weights[1] == 0.0 and weights[2] == 0.0 and not (
        weights[3] > 0.0 and direct_energy_weight > 0.0
    ):
        raise ValueError("at least one active B, D, or non-zero I indicator needs positive weight")

    triangles = _validate_triangles(obstacle_triangles)
    sun = _unit_vector(sun_direction)
    prepared_bvh = prepare_triangle_bvh(triangles) if len(triangles) else None
    projected_shadow_index = _build_projected_shadow_index(
        triangles, sun, max_distance, ray_epsilon
    )
    area_total = (x1 - x0) * (y1 - y0)
    error_scale = max(float(absolute_tolerance), 1e-12)

    root = _estimate_cell(
        bounds, 0, sun, triangles, prepared_bvh, projected_shadow_index,
        max_distance, ray_epsilon,
        direct_energy_weight, area_total, error_scale, weights,
    )
    rays_cast = root.rays_used
    cells_evaluated = 1
    leaves: dict[int, _Cell] = {0: root}
    next_id = 1
    heap: list[tuple[float, int, int]] = [(-root.priority, 0, 0)]
    refined = 0
    status = "CONVERGED"
    depth_limited_seen = False
    minimum_cell_size_seen = False

    def aggregate_error() -> float:
        return float(sum(cell.estimated_error for cell in leaves.values()))

    while aggregate_error() > absolute_tolerance:
        chosen_id: int | None = None
        chosen: _Cell | None = None
        # A max-depth leaf is skipped, not selected merely because another
        # eligible leaf exists. Stale entries are ignored after a split.
        while heap:
            _negative_priority, cell_id, _version = heapq.heappop(heap)
            cell = leaves.get(cell_id)
            if cell is None:
                continue
            if cell.depth >= max_depth:
                depth_limited_seen = True
                continue
            if not _can_split(cell.bounds):
                minimum_cell_size_seen = True
                continue
            chosen_id, chosen = cell_id, cell
            break

        if chosen is None or chosen_id is None:
            if depth_limited_seen:
                status = "MAX_DEPTH_REACHED"
            elif minimum_cell_size_seen:
                status = "MIN_CELL_SIZE_REACHED"
            else:
                status = "NO_ELIGIBLE_REFINEMENT"
            break

        # A split replaces one leaf with four, increasing active leaves by 3.
        if len(leaves) + 3 > max_cells:
            status = "MAX_CELLS_REACHED"
            break
        if rays_cast + _RAYS_PER_SPLIT > max_rays:
            status = "BUDGET_EXHAUSTED"
            break

        a, b, c, d = chosen.bounds
        mx, my = a + (b - a) * 0.5, c + (d - c) * 0.5
        child_bounds = (
            (a, mx, c, my), (mx, b, c, my),
            (a, mx, my, d), (mx, b, my, d),
        )
        del leaves[chosen_id]
        for child_bounds_ in child_bounds:
            child = _estimate_cell(
                child_bounds_, chosen.depth + 1, sun, triangles, prepared_bvh,
                projected_shadow_index, max_distance, ray_epsilon, direct_energy_weight,
                area_total, error_scale,
                weights,
            )
            leaves[next_id] = child
            heapq.heappush(heap, (-child.priority, next_id, 0))
            next_id += 1
            rays_cast += child.rays_used
            cells_evaluated += 1
        refined += 1

    estimate = sum(
        ((cell.bounds[1] - cell.bounds[0]) * (cell.bounds[3] - cell.bounds[2]))
        * cell.fine_shadow
        for cell in leaves.values()
    ) / area_total
    return TASERResult(
        shadow_fraction=float(np.clip(estimate, 0.0, 1.0)),
        estimated_absolute_error=aggregate_error(),
        rays_cast=int(rays_cast),
        refined_cells=int(refined),
        leaf_cells=len(leaves),
        maximum_depth_reached=max((cell.depth for cell in leaves.values()), default=0),
        status=status,
        direct_energy_weight=float(direct_energy_weight),
        cells_evaluated=cells_evaluated,
        max_cells=int(max_cells),
    )


def uniform_shadow_fraction(
    receiver_bounds: tuple[float, float, float, float],
    obstacle_triangles: np.ndarray,
    sun_direction: Iterable[float],
    *,
    samples_per_axis: int = 64,
    max_distance: float = 10_000.0,
    ray_epsilon: float = 1e-5,
) -> tuple[float, int]:
    """Uniform midpoint-grid baseline returning (shadow_fraction, ray_count)."""
    x0, x1, y0, y1 = _validate_bounds(receiver_bounds)
    if (isinstance(samples_per_axis, bool) or int(samples_per_axis) != samples_per_axis
            or int(samples_per_axis) < 1):
        raise ValueError("samples_per_axis must be a positive integer")
    if not math.isfinite(ray_epsilon) or ray_epsilon <= 0.0:
        raise ValueError("ray_epsilon must be positive and finite")
    if not math.isfinite(max_distance) or max_distance <= ray_epsilon:
        raise ValueError("max_distance must be finite and greater than ray_epsilon")

    n = int(samples_per_axis)
    xs = x0 + (np.arange(n, dtype=np.float64) + 0.5) * (x1 - x0) / n
    ys = y0 + (np.arange(n, dtype=np.float64) + 0.5) * (y1 - y0) / n
    points = np.asarray([(x, y, 0.0) for y in ys for x in xs], dtype=np.float64)
    sun = _unit_vector(sun_direction)
    triangles = _validate_triangles(obstacle_triangles)
    blocked = ~_visibility(points, sun, triangles, max_distance, ray_epsilon)
    return float(np.mean(blocked)), len(points)
