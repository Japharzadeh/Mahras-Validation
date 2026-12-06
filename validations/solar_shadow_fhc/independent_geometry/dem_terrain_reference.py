"""Independent DEM terrain-shadow reference using triangulated raster surfaces.

Coordinates are local east/north/up in metres. The reference intentionally uses
scalar Moller-Trumbore ray/triangle intersections and does not call Mahras'
SolarTopographyAnalyzer shadow implementation.
"""
from __future__ import annotations

import math
import numpy as np


def triangulate_dem(elevations, dx, dy):
    grid = np.asarray(elevations, dtype=float)
    if grid.ndim != 2 or min(grid.shape) < 2:
        raise ValueError("DEM must be a 2-D grid with at least 2x2 samples")
    if not (math.isfinite(dx) and math.isfinite(dy) and dx > 0 and dy > 0):
        raise ValueError("DEM spacing must be finite and positive")
    if not np.isfinite(grid).all():
        raise ValueError("Reference DEM must not contain NoData cells")
    rows, cols = grid.shape
    vertices = np.empty((rows * cols, 3), dtype=float)
    for r in range(rows):
        for c in range(cols):
            vertices[r * cols + c] = (c * dx, r * dy, grid[r, c])
    triangles = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            a = r * cols + c
            b, d, e = a + 1, (r + 1) * cols + c, (r + 1) * cols + c + 1
            # Fixed diagonal; orientation is immaterial for two-sided tests.
            triangles.extend(((a, b, e), (a, e, d)))
    return vertices, np.asarray(triangles, dtype=np.int64)


def ray_triangle_distance(origin, direction, triangle, eps=1e-10):
    """Scalar, two-sided Moller-Trumbore; return positive t or None."""
    v0, v1, v2 = np.asarray(triangle, dtype=float)
    edge1, edge2 = v1 - v0, v2 - v0
    pvec = np.cross(direction, edge2)
    det = float(np.dot(edge1, pvec))
    if abs(det) <= eps:
        return None
    inv_det = 1.0 / det
    tvec = origin - v0
    u = float(np.dot(tvec, pvec) * inv_det)
    if u < -eps or u > 1.0 + eps:
        return None
    qvec = np.cross(tvec, edge1)
    v = float(np.dot(direction, qvec) * inv_det)
    if v < -eps or u + v > 1.0 + eps:
        return None
    t = float(np.dot(edge2, qvec) * inv_det)
    return t if t > eps else None


def solar_ray_direction(altitude_deg, azimuth_deg):
    if not (math.isfinite(altitude_deg) and 0.0 < altitude_deg <= 90.0):
        raise ValueError("Solar altitude must be in (0, 90]")
    if not math.isfinite(azimuth_deg):
        raise ValueError("Solar azimuth must be finite")
    alt, az = math.radians(altitude_deg), math.radians(azimuth_deg)
    vector = np.array((math.sin(az) * math.cos(alt),
                       math.cos(az) * math.cos(alt),
                       math.sin(alt)), dtype=float)
    return vector / np.linalg.norm(vector)


def dem_mesh_shadow_mask(elevations, dx, dy, altitude_deg, azimuth_deg,
                         max_distance_m=None, origin_epsilon=1e-7):
    """Return bool mask: True where the sun ray from a DEM vertex hits terrain."""
    grid = np.asarray(elevations, dtype=float)
    vertices, faces = triangulate_dem(grid, dx, dy)
    direction = solar_ray_direction(altitude_deg, azimuth_deg)
    triangles = vertices[faces]
    mask = np.zeros(grid.shape, dtype=bool)
    rows, cols = grid.shape
    max_t = float(max_distance_m) if max_distance_m is not None else math.inf
    if not (max_t > 0):
        raise ValueError("max_distance_m must be positive")
    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            origin = vertices[idx] + direction * origin_epsilon
            for face_index, face in enumerate(faces):
                if idx in face:
                    continue
                distance = ray_triangle_distance(origin, direction, triangles[face_index])
                if distance is not None and distance <= max_t:
                    mask[r, c] = True
                    break
    return mask


def production_search_limit_m(dx, dy):
    """Maximum terrain-ray range used by the current production marcher."""
    if not (math.isfinite(dx) and math.isfinite(dy) and dx > 0 and dy > 0):
        raise ValueError("DEM spacing must be finite and positive")
    return 10.0 * min(float(dx), float(dy))


def production_shadow_mask(elevations, dx, dy, altitude_deg, azimuth_deg):
    """Run the existing Mahras production DEM shadow implementation."""
    from solar.radiation_calculate import SolarTopographyAnalyzer
    analyzer = SolarTopographyAnalyzer()
    analyzer.set_dem_data(np.asarray(elevations, dtype=float), dx, dy)
    output = np.zeros(np.asarray(elevations).shape, dtype=bool)
    for r in range(output.shape[0]):
        for c in range(output.shape[1]):
            output[r, c] = analyzer.calculate_shadow_factor(
                altitude_deg, azimuth_deg, float(elevations[r, c]), r, c
            ) == 0.0
    return output
