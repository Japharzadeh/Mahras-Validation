"""Independent Möller–Trumbore reference for arbitrary triangle meshes.

This module deliberately does not import Mahras geometry code. Rays are
two-sided, parallel solar rays. Degenerate triangles and coplanar ray/triangle
pairs are treated as non-intersections; barycentric boundary hits are included.
"""
from __future__ import annotations
import numpy as np


def ray_triangle_distance(origin, direction, triangle, min_distance=1e-9,
                          barycentric_tolerance=1e-10):
    origin = np.asarray(origin, dtype=np.float64).reshape(3)
    direction = np.asarray(direction, dtype=np.float64).reshape(3)
    triangle = np.asarray(triangle, dtype=np.float64).reshape(3, 3)
    if not (np.all(np.isfinite(origin)) and np.all(np.isfinite(direction))
            and np.all(np.isfinite(triangle))):
        return None
    norm = float(np.linalg.norm(direction))
    if norm <= 1e-15:
        raise ValueError("ray direction must be non-zero")
    direction = direction / norm
    edge1, edge2 = triangle[1] - triangle[0], triangle[2] - triangle[0]
    scale = float(np.linalg.norm(edge1) * np.linalg.norm(edge2))
    if scale <= 1e-24:
        return None
    pvec = np.cross(direction, edge2)
    determinant = float(edge1 @ pvec)
    if abs(determinant) <= 1e-12 * scale:
        return None
    inverse = 1.0 / determinant
    tvec = origin - triangle[0]
    u = float(tvec @ pvec) * inverse
    if u < -barycentric_tolerance or u > 1.0 + barycentric_tolerance:
        return None
    qvec = np.cross(tvec, edge1)
    v = float(direction @ qvec) * inverse
    if v < -barycentric_tolerance or u + v > 1.0 + barycentric_tolerance:
        return None
    distance = float(edge2 @ qvec) * inverse
    return distance if distance > float(min_distance) else None


def ray_mesh_hit(origin, direction, triangles, min_distance=1e-9):
    tris = np.asarray(triangles, dtype=np.float64).reshape(-1, 3, 3)
    return any(ray_triangle_distance(origin, direction, tri, min_distance)
               is not None for tri in tris)


def sun_direction(azimuth_deg, elevation_deg):
    elevation = float(elevation_deg)
    if not 0.0 < elevation <= 90.0:
        raise ValueError("solar elevation must be in (0, 90]")
    azimuth = np.deg2rad(float(azimuth_deg) % 360.0)
    altitude = np.deg2rad(elevation)
    return np.asarray([np.cos(altitude) * np.sin(azimuth),
                       np.cos(altitude) * np.cos(azimuth),
                       np.sin(altitude)], dtype=np.float64)


def mesh_shadow_fraction(panel, triangles, azimuth_deg, elevation_deg,
                         grid_size=151):
    """Independent midpoint quadrature of direct-beam mesh occlusion."""
    if int(grid_size) < 2:
        raise ValueError("grid_size must be at least 2")
    width, depth = float(panel["width_m"]), float(panel["depth_m"])
    if width <= 0.0 or depth <= 0.0:
        raise ValueError("panel dimensions must be positive")
    tilt = np.deg2rad(float(panel.get("tilt", 0.0)))
    azimuth = np.deg2rad(float(panel.get("azimuth", 180.0)) % 360.0)
    center = np.asarray([panel["x"], panel["y"], panel["z"]], dtype=np.float64)
    right = np.asarray([np.cos(azimuth), -np.sin(azimuth), 0.0])
    normal = np.asarray([np.sin(tilt) * np.sin(azimuth),
                         np.sin(tilt) * np.cos(azimuth), np.cos(tilt)])
    down_slope = np.cross(right, normal)
    down_slope /= np.linalg.norm(down_slope)
    sun = sun_direction(azimuth_deg, elevation_deg)
    if float(sun @ normal) <= 1e-12:
        return 0.0
    coords = (np.arange(int(grid_size), dtype=np.float64) + 0.5) / int(grid_size) - 0.5
    blocked = 0
    tris = np.asarray(triangles, dtype=np.float64).reshape(-1, 3, 3)
    for v in coords:
        for u in coords:
            origin = center + right * (u * width) + down_slope * (v * depth)
            if ray_mesh_hit(origin, sun, tris):
                blocked += 1
    return blocked / float(int(grid_size) ** 2)
