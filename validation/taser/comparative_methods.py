"""Independent comparison methods for TASER Stage 03.

The geometry-aware quadtree is an in-house baseline, not a third-party or
state-of-the-art implementation. It uses midpoint samples and a projected
obstacle-footprint safeguard, but a conventional area-error priority instead
of TASER's B/D/I priority indicators.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Iterable

import numpy as np

from solar.taser_adaptive import (
    _build_projected_shadow_index,
    _projected_shadow_area,
    _unit_vector,
    _validate_bounds,
    _validate_triangles,
)
from view.solar_shadow_geometry import (
    prepare_triangle_bvh,
    trace_parallel_shadow_rays,
)


@dataclass(frozen=True)
class QuadtreeResult:
    shadow_fraction: float
    estimated_absolute_error: float
    rays_cast: int
    refined_cells: int
    leaf_cells: int
    maximum_depth_reached: int
    status: str
    cells_evaluated: int


@dataclass
class _Cell:
    bounds: tuple[float, float, float, float]
    depth: int
    coarse_shadow: float
    child_centre_shadows: np.ndarray
    fine_shadow: float
    estimated_error: float
    priority: float


def _cell_centres(bounds: tuple[float, float, float, float]) -> np.ndarray:
    x0, x1, y0, y1 = bounds
    xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    return np.asarray(
        [
            [xm, ym, 0.0],
            [(x0 + xm) * 0.5, (y0 + ym) * 0.5, 0.0],
            [(xm + x1) * 0.5, (y0 + ym) * 0.5, 0.0],
            [(x0 + xm) * 0.5, (ym + y1) * 0.5, 0.0],
            [(xm + x1) * 0.5, (ym + y1) * 0.5, 0.0],
        ],
        dtype=np.float64,
    )


def _child_bounds(bounds: tuple[float, float, float, float]):
    x0, x1, y0, y1 = bounds
    xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    return (
        (x0, xm, y0, ym),
        (xm, x1, y0, ym),
        (x0, xm, ym, y1),
        (xm, x1, ym, y1),
    )


def _trace_blocked(
    points: np.ndarray,
    sun: np.ndarray,
    triangles: np.ndarray,
    bvh: dict | None,
    *,
    max_distance: float,
    ray_epsilon: float,
) -> np.ndarray:
    if len(points) == 0:
        return np.empty(0, dtype=bool)
    if not len(triangles):
        return np.zeros(len(points), dtype=bool)
    origins = points + sun[None, :] * ray_epsilon
    hits = trace_parallel_shadow_rays(
        origins, sun, triangles,
        max_distance=max_distance,
        min_distance=ray_epsilon,
        prepared_bvh=bvh,
    )
    return np.all(np.isfinite(hits), axis=1)


def geometry_aware_quadtree_shadow_fraction(
    receiver_bounds: Iterable[float],
    obstacle_triangles: np.ndarray,
    sun_direction: Iterable[float],
    *,
    absolute_tolerance: float = 0.0025,
    max_rays: int = 250_000,
    max_depth: int = 12,
    max_cells: int = 8_000,
    max_distance: float = 10_000.0,
    ray_epsilon: float = 1e-5,
) -> QuadtreeResult:
    """Estimate shadow fraction with a midpoint quadtree and geometric cue.

    One ray is placed at a cell centre; four child-centre rays estimate the
    cell's fine fraction. If all five samples are clear, the projected
    obstacle-footprint area is used as a conservative missed-shadow trigger.
    The method refines the largest local area-error estimate first.
    """
    bounds = _validate_bounds(receiver_bounds)
    triangles = _validate_triangles(obstacle_triangles)
    sun = _unit_vector(sun_direction)
    tol = float(absolute_tolerance)
    if not math.isfinite(tol) or tol <= 0.0:
        raise ValueError("absolute_tolerance must be positive and finite")
    if isinstance(max_rays, bool) or int(max_rays) != max_rays or int(max_rays) < 5:
        raise ValueError("max_rays must be an integer >= 5")
    if isinstance(max_depth, bool) or int(max_depth) != max_depth or int(max_depth) < 0:
        raise ValueError("max_depth must be a non-negative integer")
    if isinstance(max_cells, bool) or int(max_cells) != max_cells or int(max_cells) < 1:
        raise ValueError("max_cells must be a positive integer")
    if not math.isfinite(max_distance) or max_distance <= ray_epsilon:
        raise ValueError("max_distance must be finite and greater than ray_epsilon")
    if not math.isfinite(ray_epsilon) or ray_epsilon <= 0.0:
        raise ValueError("ray_epsilon must be positive and finite")

    bvh = prepare_triangle_bvh(triangles) if len(triangles) else None
    projection_index = _build_projected_shadow_index(
        triangles, sun, max_distance, ray_epsilon
    )
    area_total = (bounds[1] - bounds[0]) * (bounds[3] - bounds[2])

    root_points = _cell_centres(bounds)
    root_hits = _trace_blocked(
        root_points, sun, triangles, bvh,
        max_distance=max_distance, ray_epsilon=ray_epsilon,
    )
    rays_cast = len(root_points)
    cells_evaluated = 1

    def make_cell(cell_bounds, depth, coarse, child_hits):
        fine = float(np.mean(child_hits))
        area = (
            (cell_bounds[1] - cell_bounds[0])
            * (cell_bounds[3] - cell_bounds[2])
        )
        area_fraction = area / area_total
        error = area_fraction * abs(fine - float(coarse))
        if not np.any(child_hits) and not bool(coarse):
            possible_area = _projected_shadow_area(cell_bounds, projection_index)
            error = max(error, possible_area / area_total)
        priority = error / 16.0
        return _Cell(
            bounds=cell_bounds,
            depth=depth,
            coarse_shadow=float(coarse),
            child_centre_shadows=np.asarray(child_hits, dtype=np.float64),
            fine_shadow=fine,
            estimated_error=float(error),
            priority=float(priority),
        )

    root = make_cell(bounds, 0, root_hits[0], root_hits[1:])
    leaves: dict[int, _Cell] = {0: root}
    heap: list[tuple[float, int]] = [(-root.priority, 0)]
    next_id = 1
    refined = 0
    status = "CONVERGED"
    depth_limited = False

    def total_error():
        return float(sum(cell.estimated_error for cell in leaves.values()))

    while total_error() > tol:
        selected_id = None
        selected = None
        while heap:
            _neg_priority, cell_id = heapq.heappop(heap)
            cell = leaves.get(cell_id)
            if cell is None:
                continue
            if cell.depth >= max_depth:
                depth_limited = True
                continue
            selected_id, selected = cell_id, cell
            break
        if selected is None:
            status = "MAX_DEPTH_REACHED" if depth_limited else "NO_ELIGIBLE_REFINEMENT"
            break
        if len(leaves) + 3 > max_cells:
            status = "MAX_CELLS_REACHED"
            break
        if rays_cast + 16 > max_rays:
            status = "BUDGET_EXHAUSTED"
            break

        children = _child_bounds(selected.bounds)
        child_points = np.concatenate(
            [_cell_centres(item)[1:] for item in children], axis=0
        )
        child_hits = _trace_blocked(
            child_points, sun, triangles, bvh,
            max_distance=max_distance, ray_epsilon=ray_epsilon,
        ).reshape(4, 4)
        rays_cast += 16
        cells_evaluated += 4
        del leaves[selected_id]
        for index, child in enumerate(children):
            item = make_cell(
                child, selected.depth + 1,
                selected.child_centre_shadows[index],
                child_hits[index],
            )
            leaves[next_id] = item
            heapq.heappush(heap, (-item.priority, next_id))
            next_id += 1
        refined += 1

    estimate = sum(
        (
            (cell.bounds[1] - cell.bounds[0])
            * (cell.bounds[3] - cell.bounds[2])
        ) * cell.fine_shadow
        for cell in leaves.values()
    ) / area_total
    return QuadtreeResult(
        shadow_fraction=float(np.clip(estimate, 0.0, 1.0)),
        estimated_absolute_error=total_error(),
        rays_cast=int(rays_cast),
        refined_cells=int(refined),
        leaf_cells=int(len(leaves)),
        maximum_depth_reached=max((cell.depth for cell in leaves.values()), default=0),
        status=status,
        cells_evaluated=int(cells_evaluated),
    )


def monte_carlo_shadow_fraction(
    receiver_bounds: Iterable[float],
    obstacle_triangles: np.ndarray,
    sun_direction: Iterable[float],
    *,
    sample_budget: int,
    seed: int,
    max_distance: float = 10_000.0,
    ray_epsilon: float = 1e-5,
) -> tuple[float, int]:
    """Plain seeded Monte Carlo estimate with exactly sample_budget rays."""
    bounds = _validate_bounds(receiver_bounds)
    triangles = _validate_triangles(obstacle_triangles)
    sun = _unit_vector(sun_direction)
    if isinstance(sample_budget, bool) or int(sample_budget) != sample_budget or sample_budget < 1:
        raise ValueError("sample_budget must be a positive integer")
    if not math.isfinite(max_distance) or max_distance <= ray_epsilon:
        raise ValueError("max_distance must be finite and greater than ray_epsilon")
    rng = np.random.default_rng(int(seed))
    count = int(sample_budget)
    x = rng.uniform(bounds[0], bounds[1], count)
    y = rng.uniform(bounds[2], bounds[3], count)
    points = np.column_stack((x, y, np.zeros(count, dtype=np.float64)))
    bvh = prepare_triangle_bvh(triangles) if len(triangles) else None
    blocked = _trace_blocked(
        points, sun, triangles, bvh,
        max_distance=max_distance, ray_epsilon=ray_epsilon,
    )
    return float(np.mean(blocked)), count
