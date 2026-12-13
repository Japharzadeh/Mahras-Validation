"""Geometric direct-sun obstruction tests for fixed photovoltaic panels.

All coordinates are metric world coordinates (UTM east, north, elevation).
Obstacle volumes are oriented rectangular prisms. The calculation samples the
panel plane and traces parallel rays toward the sun; no GUI or VTK dependency.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def true_to_grid_azimuth(
    true_azimuth_deg: float,
    latitude_deg: float,
    longitude_deg: float,
    utm_zone: int | None,
) -> float:
    """Convert true-north azimuth to the local UTM grid-north convention."""
    azimuth = float(true_azimuth_deg) % 360.0
    if utm_zone is None:
        return azimuth
    central_meridian = float(int(utm_zone) * 6 - 183)
    latitude = math.radians(float(latitude_deg))
    longitude_offset = math.radians(float(longitude_deg) - central_meridian)
    convergence = math.degrees(
        math.atan(math.tan(longitude_offset) * math.sin(latitude))
    )
    return (azimuth - convergence) % 360.0


def normalize_panel_irradiance_integral(
    area_weighted_irradiance_sum: float,
    total_installed_panel_area_m2: float,
) -> float:
    """Normalize an array's summed Wh contribution to Wh/m² of module area."""
    area = max(1e-9, _finite(total_installed_panel_area_m2, 0.0))
    return _finite(area_weighted_irradiance_sum, 0.0) / area


def _finite(value, fallback=0.0):
    try:
        result = float(value)
        return result if math.isfinite(result) else float(fallback)
    except (TypeError, ValueError, OverflowError):
        return float(fallback)


def _roof_panel_basis(
    roof_normal, azimuth_rad, tilt_rad, roof_tangent_x=None
):
    """Reproduce RooftopPVDialog._make_panel_mesh's world-frame panel basis."""
    normal = np.asarray(roof_normal, dtype=np.float64).reshape(3).copy()
    norm = float(np.linalg.norm(normal))
    if not math.isfinite(norm) or norm <= 1e-12:
        normal = np.asarray([0.0, 0.0, 1.0], dtype=np.float64)
    else:
        normal /= norm
    tangent_x = np.asarray(
        roof_tangent_x if roof_tangent_x is not None else [1.0, 0.0, 0.0],
        dtype=np.float64,
    ).reshape(3).copy()
    tangent_x -= normal * float(np.dot(tangent_x, normal))
    if np.linalg.norm(tangent_x) < 1e-7:
        tangent_x = np.asarray([0.0, 1.0, 0.0], dtype=np.float64)
        tangent_x -= normal * float(np.dot(tangent_x, normal))
    tangent_x /= max(float(np.linalg.norm(tangent_x)), 1e-12)
    tangent_y = np.cross(normal, tangent_x)
    tangent_x_rotated = (
        tangent_x * math.cos(azimuth_rad)
        + tangent_y * math.sin(azimuth_rad)
    )
    tangent_y_rotated = np.cross(normal, tangent_x_rotated)
    panel_depth_axis = (
        tangent_y_rotated * math.cos(tilt_rad)
        + normal * math.sin(tilt_rad)
    )
    panel_normal = np.cross(tangent_x_rotated, panel_depth_axis)
    panel_normal /= max(float(np.linalg.norm(panel_normal)), 1e-12)
    return tangent_x_rotated, panel_depth_axis, panel_normal, normal


def panel_surface_normal(panel: dict) -> np.ndarray:
    """Return the geometric outward normal consistent with the rendered panel."""
    tilt = math.radians(float(np.clip(_finite(panel.get("tilt"), 20.0), 0.0, 90.0)))
    azimuth = math.radians(_finite(panel.get("azimuth"), 180.0) % 360.0)
    if bool(panel.get("roof_anchor", False)):
        _, _, panel_normal, _ = _roof_panel_basis(
            panel.get("roof_normal", [0.0, 0.0, 1.0]), azimuth, tilt,
            panel.get("roof_tangent_x"),
        )
        return panel_normal
    return np.asarray([
        math.sin(tilt) * math.sin(azimuth),
        math.sin(tilt) * math.cos(azimuth),
        math.cos(tilt),
    ], dtype=np.float64)


def panel_sample_points(panel: dict, grid_size: int = 5) -> np.ndarray:
    """Sample the physical panel plane, including roof anchor, tilt and dimensions."""
    count = max(1, int(grid_size))
    x = _finite(panel.get("x"))
    y = _finite(panel.get("y"))
    z = _finite(panel.get("z"), 1.0)
    tilt = math.radians(float(np.clip(_finite(panel.get("tilt"), 20.0), 0.0, 90.0)))
    azimuth = math.radians(_finite(panel.get("azimuth"), 180.0) % 360.0)
    width = max(0.01, _finite(panel.get("width_m"), 1.0))
    depth = max(0.01, _finite(panel.get("depth_m"), 0.6))
    roof_anchor = bool(panel.get("roof_anchor", False))

    if roof_anchor:
        # x/y/z are the saved lower-edge roof_point. Match the mesh transform
        # exactly: the centre is lifted along the roof normal by half-depth
        # times sin(tilt), while the panel's local Y axis carries its slope.
        right, panel_depth_axis, _panel_normal, roof_normal = _roof_panel_basis(
            panel.get("roof_normal", [0.0, 0.0, 1.0]),
            azimuth,
            tilt,
            panel.get("roof_tangent_x"),
        )
        center = np.asarray([x, y, z], dtype=np.float64)
        center += roof_normal * (depth * 0.5 * abs(math.sin(tilt)))
    else:
        # Ground-mounted panels use the conventional fixed-tilt basis used by
        # the ground-panel preview and are already supplied at their centre.
        right = np.asarray([math.cos(azimuth), -math.sin(azimuth), 0.0])
        normal = np.asarray([
            math.sin(tilt) * math.sin(azimuth),
            math.sin(tilt) * math.cos(azimuth),
            math.cos(tilt),
        ])
        panel_depth_axis = np.cross(right, normal)
        panel_depth_axis /= max(float(np.linalg.norm(panel_depth_axis)), 1e-12)
        center = np.asarray([x, y, z], dtype=np.float64)

    offsets = np.linspace(-0.5, 0.5, count)
    samples = []
    for v in offsets:
        for u in offsets:
            samples.append(
                center + right * (u * width) + panel_depth_axis * (v * depth)
            )
    return np.asarray(samples, dtype=np.float64)


def recommended_panel_grid_size(panel: dict, obstacles: Iterable[dict]) -> int:
    """Choose enough panel samples to resolve the smallest configured obstacle.

    The grid is bounded to keep annual hourly analyses practical. Small rooftop
    objects (chimneys, vents, railings) trigger denser sampling than large
    ground obstacles.
    """
    panel_span = max(
        0.1,
        _finite(panel.get("width_m"), 1.0),
        _finite(panel.get("depth_m"), 0.6),
    )
    feature_size = min(
        (
            max(0.05, min(
                _finite(obstacle.get("width_m"), 1.0),
                _finite(obstacle.get("depth_m"), 1.0),
            ))
            for obstacle in (obstacles or ())
            if isinstance(obstacle, dict)
        ),
        default=0.6,
    )
    target_spacing = max(0.12, min(0.35, feature_size * 0.5))
    return int(np.clip(math.ceil(panel_span / target_spacing) + 1, 5, 13))


def build_obj_obstacle_triangles(
    obj_data,
    *,
    width_m: float,
    depth_m: float,
    height_m: float,
    x: float,
    y: float,
    base_z: float,
    ground_z: float,
    rotation_deg: float = 0.0,
    ground_grid: np.ndarray | None = None,
    ground_bounds: tuple[float, float, float, float] | None = None,
    max_triangles: int = 50000,
) -> np.ndarray | None:
    """Parse an OBJ and transform its triangles into the site's UTM frame.

    This mirrors Show3D's library-object transform: centre X/Y, place the
    source minimum Z at zero, scale independently to the configured dimensions,
    rotate around the vertical axis, translate to the scene position, and drape
    each vertex over the DEM. The result is immutable world-space triangles.
    A missing/invalid/oversized mesh returns None so the caller can use its
    oriented bounding prism as a deterministic fallback.
    """
    if obj_data is None:
        return None
    if isinstance(obj_data, bytes):
        try:
            source = obj_data.decode("utf-8-sig", errors="replace")
        except (AttributeError, UnicodeError):
            return None
    else:
        source = str(obj_data)
    if not source.strip():
        return None

    vertices = []
    faces = []
    for line in source.splitlines():
        fields = line.strip().split()
        if not fields or fields[0].startswith("#"):
            continue
        if fields[0] == "v" and len(fields) >= 4:
            try:
                vertex = [float(fields[1]), float(fields[2]), float(fields[3])]
            except (TypeError, ValueError, OverflowError):
                continue
            if all(math.isfinite(value) for value in vertex):
                vertices.append(vertex)
        elif fields[0] == "f" and len(fields) >= 4:
            face = []
            try:
                for token in fields[1:]:
                    raw_index = int(token.split("/", 1)[0])
                    index = len(vertices) + raw_index if raw_index < 0 else raw_index - 1
                    if index < 0 or index >= len(vertices):
                        raise ValueError("OBJ face index out of range")
                    face.append(index)
            except (TypeError, ValueError, OverflowError):
                continue
            for index in range(1, len(face) - 1):
                faces.append((face[0], face[index], face[index + 1]))
                if len(faces) > max(1, int(max_triangles)):
                    return None

    if len(vertices) < 3 or not faces:
        return None

    points = np.asarray(vertices, dtype=np.float64)
    source_min = np.min(points, axis=0)
    source_max = np.max(points, axis=0)
    source_dimensions = source_max - source_min
    if np.any(source_dimensions <= 1e-12):
        return None

    target_dimensions = np.asarray([
        max(0.01, _finite(width_m, 1.0)),
        max(0.01, _finite(depth_m, 1.0)),
        max(0.01, _finite(height_m, 1.0)),
    ])
    scale = target_dimensions / source_dimensions
    center_x = (source_min[0] + source_max[0]) * 0.5
    center_y = (source_min[1] + source_max[1]) * 0.5

    local = points - np.asarray([center_x, center_y, source_min[2]])
    local *= scale
    angle = math.radians(_finite(rotation_deg, 0.0))
    c, sn = math.cos(angle), math.sin(angle)
    local_x = local[:, 0].copy()
    local_y = local[:, 1].copy()
    world_x = _finite(x) + c * local_x - sn * local_y
    world_y = _finite(y) + sn * local_x + c * local_y

    terrain_values = np.full(len(points), _finite(ground_z), dtype=np.float64)
    if ground_grid is not None and ground_bounds is not None:
        grid = np.asarray(ground_grid, dtype=np.float64)
        if grid.ndim == 2 and min(grid.shape) >= 2:
            min_x, min_y, max_x, max_y = map(float, ground_bounds)
            if max_x > min_x and max_y > min_y:
                fx = np.clip((world_x - min_x) / (max_x - min_x), 0.0, 1.0) * (grid.shape[1] - 1)
                fy = np.clip((world_y - min_y) / (max_y - min_y), 0.0, 1.0) * (grid.shape[0] - 1)
                x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
                x1 = np.minimum(x0 + 1, grid.shape[1] - 1)
                y1 = np.minimum(y0 + 1, grid.shape[0] - 1)
                dx, dy = fx - x0, fy - y0
                values = np.column_stack((
                    grid[y0, x0], grid[y0, x1],
                    grid[y1, x0], grid[y1, x1],
                ))
                weights = np.column_stack((
                    (1.0 - dx) * (1.0 - dy),
                    dx * (1.0 - dy),
                    (1.0 - dx) * dy,
                    dx * dy,
                ))
                valid = np.isfinite(values) & (weights > 0.0)
                weight_sum = np.sum(np.where(valid, weights, 0.0), axis=1)
                weighted = np.sum(np.where(valid, values * weights, 0.0), axis=1)
                sampled = np.divide(
                    weighted, weight_sum,
                    out=terrain_values.copy(),
                    where=weight_sum > 0.0,
                )
                terrain_values = sampled

    vertical_offset = _finite(base_z) - _finite(ground_z) + 0.03
    world_points = np.column_stack((
        world_x,
        world_y,
        terrain_values + local[:, 2] + vertical_offset,
    ))
    triangles = world_points[np.asarray(faces, dtype=np.int64)]
    if triangles.ndim != 3 or triangles.shape[1:] != (3, 3):
        return None
    finite = np.all(np.isfinite(triangles), axis=(1, 2))
    triangles = np.ascontiguousarray(triangles[finite])
    return triangles if len(triangles) else None



def _mesh_bounds(triangles: np.ndarray) -> tuple[float, float, float, float, float, float]:
    points = np.asarray(triangles, dtype=np.float64).reshape(-1, 3)
    return (
        float(np.min(points[:, 0])), float(np.min(points[:, 1])),
        float(np.min(points[:, 2])), float(np.max(points[:, 0])),
        float(np.max(points[:, 1])), float(np.max(points[:, 2])),
    )


def build_panel_obstacle_triangles(panel: dict) -> np.ndarray:
    """Return the exact two-triangle surface of one fixed PV module."""
    corners = panel_sample_points(panel, grid_size=2)
    if corners.shape != (4, 3) or not np.all(np.isfinite(corners)):
        return np.empty((0, 3, 3), dtype=np.float64)
    # panel_sample_points order: lower-left, lower-right, upper-left, upper-right.
    return np.ascontiguousarray(
        np.asarray([
            [corners[0], corners[1], corners[3]],
            [corners[0], corners[3], corners[2]],
        ], dtype=np.float64)
    )


def build_dem_obstacle_meshes(
    elevation_grid: np.ndarray,
    bounds: tuple[float, float, float, float],
    *,
    tile_cells: int = 24,
) -> list[dict]:
    """Triangulate the DEM into bounded tiles for terrain-horizon ray tests.

    Row zero is the southern edge, matching sample_elevation(). Tiles keep
    broad-phase AABBs local so every solar hour does not test the whole DEM.
    """
    grid = np.asarray(elevation_grid, dtype=np.float64)
    if grid.ndim != 2 or min(grid.shape) < 2:
        raise ValueError("DEM must be a two-dimensional grid of at least 2x2")
    min_x, min_y, max_x, max_y = map(float, bounds)
    if not (max_x > min_x and max_y > min_y):
        raise ValueError("Invalid DEM bounds")
    xs = np.linspace(min_x, max_x, grid.shape[1], dtype=np.float64)
    ys = np.linspace(min_y, max_y, grid.shape[0], dtype=np.float64)
    step = max(1, int(tile_cells))
    meshes = []
    for row_start in range(0, grid.shape[0] - 1, step):
        row_end = min(row_start + step, grid.shape[0] - 1)
        for col_start in range(0, grid.shape[1] - 1, step):
            col_end = min(col_start + step, grid.shape[1] - 1)
            rows, cols = np.mgrid[row_start:row_end, col_start:col_end]
            z00 = grid[rows, cols]
            z10 = grid[rows, cols + 1]
            z01 = grid[rows + 1, cols]
            z11 = grid[rows + 1, cols + 1]
            valid = (
                np.isfinite(z00) & np.isfinite(z10)
                & np.isfinite(z01) & np.isfinite(z11)
            )
            if not np.any(valid):
                continue
            x0, x1 = xs[cols], xs[cols + 1]
            y0, y1 = ys[rows], ys[rows + 1]
            p00 = np.stack((x0, y0, z00), axis=-1)
            p10 = np.stack((x1, y0, z10), axis=-1)
            p01 = np.stack((x0, y1, z01), axis=-1)
            p11 = np.stack((x1, y1, z11), axis=-1)
            triangles = np.stack((
                np.stack((p00, p10, p11), axis=2),
                np.stack((p00, p11, p01), axis=2),
            ), axis=2).reshape(-1, 3, 3)
            cell_valid = np.repeat(valid.reshape(-1), 2)
            triangles = np.ascontiguousarray(triangles[cell_valid])
            if not len(triangles):
                continue
            meshes.append({
                "id": f"dem-tile-{row_start}-{col_start}",
                "name": "DEM terrain",
                "geometry_model": "DEM triangulated surface",
                "mesh_triangles": triangles,
                "mesh_bounds": _mesh_bounds(triangles),
            })
    return meshes


def _box_mesh(center, axis_a, axis_b, axis_c) -> np.ndarray:
    center = np.asarray(center, dtype=np.float64)
    a, b, c = (np.asarray(v, dtype=np.float64) for v in (axis_a, axis_b, axis_c))
    vertices = np.asarray([
        center - a - b - c, center + a - b - c,
        center + a + b - c, center - a + b - c,
        center - a - b + c, center + a - b + c,
        center + a + b + c, center - a + b + c,
    ])
    faces = (
        (0, 1, 2), (0, 2, 3), (4, 7, 6), (4, 6, 5),
        (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
        (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
    )
    return vertices[np.asarray(faces, dtype=np.int64)]


def build_fixed_turbine_obstacle_triangles(
    *,
    x: float,
    y: float,
    ground_z: float,
    hub_height_m: float,
    blade_length_m: float,
    yaw_deg: float = 0.0,
) -> np.ndarray:
    """Build a static tower/nacelle/three-blade turbine mesh.

    Rotor orientation is frozen at yaw_deg; no rotational time-series is used.
    """
    hub_height = max(1.0, _finite(hub_height_m, 12.0))
    radius = max(0.5, _finite(blade_length_m, 8.0))
    yaw = math.radians(_finite(yaw_deg, 0.0))
    axis = np.asarray([math.sin(yaw), math.cos(yaw), 0.0])
    lateral = np.asarray([math.cos(yaw), -math.sin(yaw), 0.0])
    vertical = np.asarray([0.0, 0.0, 1.0])
    base = np.asarray([_finite(x), _finite(y), _finite(ground_z)])
    hub = base + vertical * hub_height

    # Tapered tower shell, represented as four solid side faces and caps.
    base_radius = max(0.45, radius * 0.075)
    top_radius = max(0.3, base_radius * 0.55)
    lower = [base + lateral * sx * base_radius + axis * sy * base_radius
             for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    upper = [hub + lateral * sx * top_radius + axis * sy * top_radius
             for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    tower_faces = []
    for i in range(4):
        j = (i + 1) % 4
        tower_faces.extend((
            [lower[i], lower[j], upper[j]],
            [lower[i], upper[j], upper[i]],
        ))
    tower_faces.extend((
        [lower[0], lower[2], lower[1]], [lower[0], lower[3], lower[2]],
        [upper[0], upper[1], upper[2]], [upper[0], upper[2], upper[3]],
    ))
    parts = [np.asarray(tower_faces, dtype=np.float64)]

    # Nacelle behind the rotor hub.
    nacelle_center = hub - axis * max(0.8, radius * 0.07)
    parts.append(_box_mesh(
        nacelle_center,
        axis * max(1.0, radius * 0.09),
        lateral * max(0.6, radius * 0.045),
        vertical * max(0.5, radius * 0.04),
    ))

    # Three fixed blades in the rotor plane, 120 degrees apart.
    for angle_deg in (90.0, 210.0, 330.0):
        angle = math.radians(angle_deg)
        radial = lateral * math.cos(angle) + vertical * math.sin(angle)
        tangential = np.cross(axis, radial)
        center = hub + radial * (radius * 0.5)
        parts.append(_box_mesh(
            center,
            radial * (radius * 0.5),
            tangential * max(0.12, radius * 0.018),
            axis * max(0.08, radius * 0.012),
        ))
    return np.ascontiguousarray(np.concatenate(parts, axis=0), dtype=np.float64)


def _ray_intersects_aabb(origin: np.ndarray, direction: np.ndarray, bounds) -> bool:
    """Cheap ray/AABB test used to reject mesh objects before triangle tracing."""
    lower = np.asarray(bounds[:3], dtype=np.float64)
    upper = np.asarray(bounds[3:], dtype=np.float64)
    t_min, t_max = 0.0, math.inf
    for axis in range(3):
        component = float(direction[axis])
        coordinate = float(origin[axis])
        if abs(component) <= 1e-12:
            if coordinate < lower[axis] - 1e-9 or coordinate > upper[axis] + 1e-9:
                return False
            continue
        first = (lower[axis] - coordinate) / component
        second = (upper[axis] - coordinate) / component
        t_min = max(t_min, min(first, second))
        t_max = min(t_max, max(first, second))
        if t_max < max(t_min, 1e-4):
            return False
    return t_max >= max(t_min, 1e-4)


def _rays_intersect_aabb(
    origins: np.ndarray,
    direction: np.ndarray,
    bounds,
) -> np.ndarray:
    """Vectorized ray/AABB test for many sample origins and one sun vector."""
    origins = np.asarray(origins, dtype=np.float64).reshape(-1, 3)
    direction = np.asarray(direction, dtype=np.float64).reshape(3)
    if not len(origins):
        return np.zeros(0, dtype=bool)
    lower = np.asarray(bounds[:3], dtype=np.float64)
    upper = np.asarray(bounds[3:], dtype=np.float64)
    enter = np.zeros(len(origins), dtype=np.float64)
    leave = np.full(len(origins), np.inf, dtype=np.float64)
    valid = np.all(np.isfinite(origins), axis=1)
    for axis in range(3):
        component = float(direction[axis])
        coordinate = origins[:, axis]
        if abs(component) <= 1e-12:
            valid &= (
                (coordinate >= lower[axis] - 1e-9)
                & (coordinate <= upper[axis] + 1e-9)
            )
            continue
        first = (lower[axis] - coordinate) / component
        second = (upper[axis] - coordinate) / component
        enter = np.maximum(enter, np.minimum(first, second))
        leave = np.minimum(leave, np.maximum(first, second))
        valid &= leave >= np.maximum(enter, 1e-4)
    return valid & (leave >= np.maximum(enter, 1e-4))


def _rays_intersect_triangle_mesh(
    origins: np.ndarray,
    direction: np.ndarray,
    triangles: np.ndarray,
    *,
    triangle_max_projection: np.ndarray | None = None,
    sample_projection: np.ndarray | None = None,
    chunk_size: int = 2048,
) -> np.ndarray:
    """Trace many parallel rays against one triangle mesh in vectorized batches.

    A chunk bounds temporary memory while broadcasting sample origins against
    triangles. Projection depth is a cheap necessary condition: triangles
    whose furthest vertex lies behind a particular receiver are not tested.
    """
    origins = np.asarray(origins, dtype=np.float64).reshape(-1, 3)
    direction = np.asarray(direction, dtype=np.float64).reshape(3)
    triangles = np.asarray(triangles, dtype=np.float64).reshape(-1, 3, 3)
    ray_count = len(origins)
    hits = np.zeros(ray_count, dtype=bool)
    if ray_count == 0 or len(triangles) == 0:
        return hits

    if triangle_max_projection is not None:
        triangle_max_projection = np.asarray(
            triangle_max_projection, dtype=np.float64
        ).reshape(-1)
        if len(triangle_max_projection) != len(triangles):
            raise ValueError("Triangle projection array length does not match mesh")
    if sample_projection is not None:
        sample_projection = np.asarray(
            sample_projection, dtype=np.float64
        ).reshape(-1)
        if len(sample_projection) != ray_count:
            raise ValueError("Receiver projection array length does not match rays")

    # Limit temporary (ray × triangle × XYZ) arrays to roughly 250k
    # ray/triangle pairs even when a panel uses the maximum 13×13 samples.
    safe_chunk = max(64, min(int(chunk_size), 262144 // max(1, ray_count)))
    for start in range(0, len(triangles), safe_chunk):
        active_rays = np.flatnonzero(~hits)
        if not len(active_rays):
            break
        tri = triangles[start:start + safe_chunk]
        v0 = tri[:, 0, :]
        edge1 = tri[:, 1, :] - v0
        edge2 = tri[:, 2, :] - v0

        # For parallel rays pvec and the triangle determinant are shared by
        # every ray and are calculated once per triangle.
        pvec = np.cross(direction[None, :], edge2)
        determinant = np.einsum("ij,ij->i", edge1, pvec)
        valid_triangles = np.abs(determinant) > 1e-10
        if not np.any(valid_triangles):
            continue
        inverse_determinant = np.zeros_like(determinant)
        inverse_determinant[valid_triangles] = 1.0 / determinant[valid_triangles]

        # Remove degenerate triangles once and keep projection metadata aligned.
        if not np.all(valid_triangles):
            v0 = v0[valid_triangles]
            edge1 = edge1[valid_triangles]
            edge2 = edge2[valid_triangles]
            pvec = pvec[valid_triangles]
            inverse_determinant = inverse_determinant[valid_triangles]
            if triangle_max_projection is not None:
                local_max_projection = triangle_max_projection[
                    start:start + safe_chunk
                ][valid_triangles]
            else:
                local_max_projection = None
        else:
            local_max_projection = (
                triangle_max_projection[start:start + safe_chunk]
                if triangle_max_projection is not None else None
            )

        ray_origins = origins[active_rays]
        tvec = ray_origins[:, None, :] - v0[None, :, :]
        u = np.einsum("rtj,tj->rt", tvec, pvec) * inverse_determinant[None, :]
        qvec = np.cross(tvec, edge1[None, :, :])
        v = np.einsum("j,rtj->rt", direction, qvec) * inverse_determinant[None, :]
        distance = (
            np.einsum("tj,rtj->rt", edge2, qvec)
            * inverse_determinant[None, :]
        )

        candidate = (
            (u >= -1e-9)
            & (v >= -1e-9)
            & (u + v <= 1.0 + 1e-9)
            & (distance > 1e-4)
        )
        if (
            local_max_projection is not None
            and sample_projection is not None
        ):
            candidate &= (
                local_max_projection[None, :]
                > sample_projection[active_rays, None] + 1e-4
            )
        hits[active_rays] |= np.any(candidate, axis=1)
    return hits


def _ray_intersects_triangle_mesh(
    origin: np.ndarray,
    direction: np.ndarray,
    triangles: np.ndarray,
    chunk_size: int = 4096,
) -> bool:
    """Single-ray compatibility wrapper around the batched Möller–Trumbore tracer."""
    return bool(
        _rays_intersect_triangle_mesh(
            np.asarray(origin, dtype=np.float64).reshape(1, 3),
            direction,
            triangles,
            chunk_size=chunk_size,
        )[0]
    )


def _ray_intersects_oriented_prism(
    origins: np.ndarray,
    direction: np.ndarray,
    obstacle: dict,
    min_distance: float = 1e-4,
) -> np.ndarray:
    """Vectorized ray/slab intersection against a rotated rectangular prism."""
    origins = np.asarray(origins, dtype=np.float64).reshape(-1, 3)
    direction = np.asarray(direction, dtype=np.float64).reshape(3)
    result = np.zeros(len(origins), dtype=bool)
    if not len(origins) or not np.all(np.isfinite(origins)):
        return result

    width = max(0.01, _finite(obstacle.get("width_m"), 1.0))
    depth = max(0.01, _finite(obstacle.get("depth_m"), 1.0))
    height = max(0.01, _finite(obstacle.get("height_m"), 1.0))
    center_x = _finite(obstacle.get("x"))
    center_y = _finite(obstacle.get("y"))
    base_z = _finite(obstacle.get("z"))
    rotation = math.radians(_finite(obstacle.get("rotation_deg"), 0.0))
    c, s = math.cos(rotation), math.sin(rotation)

    delta_x = origins[:, 0] - center_x
    delta_y = origins[:, 1] - center_y
    # Inverse of the local-to-world rotation used by rotate_roof_offset().
    local_origins = np.column_stack((
        c * delta_x + s * delta_y,
        -s * delta_x + c * delta_y,
        origins[:, 2],
    ))
    local_direction = np.asarray([
        c * direction[0] + s * direction[1],
        -s * direction[0] + c * direction[1],
        direction[2],
    ], dtype=np.float64)

    lower = np.asarray([-width * 0.5, -depth * 0.5, base_z])
    upper = np.asarray([width * 0.5, depth * 0.5, base_z + height])
    enter = np.zeros(len(origins), dtype=np.float64)
    leave = np.full(len(origins), np.inf, dtype=np.float64)
    valid = np.ones(len(origins), dtype=bool)

    for axis in range(3):
        component = float(local_direction[axis])
        coordinate = local_origins[:, axis]
        if abs(component) <= 1e-12:
            valid &= (
                (coordinate >= lower[axis] - 1e-9)
                & (coordinate <= upper[axis] + 1e-9)
            )
            continue

        first = (lower[axis] - coordinate) / component
        second = (upper[axis] - coordinate) / component
        axis_enter = np.minimum(first, second)
        axis_leave = np.maximum(first, second)
        enter = np.maximum(enter, axis_enter)
        leave = np.minimum(leave, axis_leave)
        valid &= leave >= np.maximum(enter, float(min_distance))

    return valid & (leave >= np.maximum(enter, float(min_distance)))


def panel_shadow_fraction(
    panel: dict,
    obstacles: Iterable[dict],
    sun_azimuth_deg: float,
    sun_elevation_deg: float,
    samples: np.ndarray | None = None,
    prepared_cache: dict | None = None,
) -> float:
    """Return the fraction of sampled panel area blocked from direct sunlight."""
    elevation = float(sun_elevation_deg)
    if elevation <= 0.0:
        return 0.0
    obstacle_list = [
        obstacle for obstacle in (obstacles or ())
        if isinstance(obstacle, dict)
    ]

    azimuth = math.radians(float(sun_azimuth_deg) % 360.0)
    altitude = math.radians(elevation)
    sun_direction = np.asarray([
        math.cos(altitude) * math.sin(azimuth),
        math.cos(altitude) * math.cos(azimuth),
        math.sin(altitude),
    ], dtype=np.float64)

    panel_samples = (
        panel_sample_points(
            panel, grid_size=recommended_panel_grid_size(panel, obstacle_list)
        )
        if samples is None
        else np.asarray(samples, dtype=np.float64).reshape(-1, 3)
    )
    if not len(panel_samples):
        return 0.0

    blocked = np.zeros(len(panel_samples), dtype=bool)
    host_id = panel.get("host_building_id")
    for obstacle in obstacle_list:
        mesh_triangles = obstacle.get("mesh_triangles")
        is_host_building = (
            host_id is not None
            and str(obstacle.get("id")) == str(host_id)
        )
        # A coarse host-building prism is only the support below the panel and
        # must not black out its roof array. A real OBJ mesh is different: it
        # may include an integrated chimney, vent or parapet, which must remain
        # eligible to cast a shadow on panels mounted to that same building.
        if is_host_building and mesh_triangles is None:
            continue
        if mesh_triangles is not None:
            # All panels in one weather hour share the exact same sun vector.
            # Cache the expensive OBJ projection/filtering once per obstacle
            # and hour instead of repeating it for every panel.
            cache_key = id(obstacle)
            cached = prepared_cache.get(cache_key) if prepared_cache is not None else None
            if cached is None:
                triangles = np.asarray(mesh_triangles, dtype=np.float64).reshape(-1, 3, 3)
                if not len(triangles):
                    if prepared_cache is not None:
                        prepared_cache[cache_key] = False
                    continue
                triangle_projection = np.einsum(
                    "ijk,k->ij", triangles, sun_direction
                )
                triangle_max_projection = np.max(triangle_projection, axis=1)
                mesh_bounds = obstacle.get("mesh_bounds")
                if mesh_bounds is None:
                    mesh_bounds = (
                        np.min(triangles[:, :, 0]), np.min(triangles[:, :, 1]),
                        np.min(triangles[:, :, 2]), np.max(triangles[:, :, 0]),
                        np.max(triangles[:, :, 1]), np.max(triangles[:, :, 2]),
                    )
                else:
                    mesh_bounds = tuple(mesh_bounds)
                cached = (triangles, triangle_max_projection, mesh_bounds)
                if prepared_cache is not None:
                    prepared_cache[cache_key] = cached
            if cached is False:
                continue
            triangles, triangle_max_projection, mesh_bounds = cached
            sample_projection = panel_samples @ sun_direction
            relevant = triangle_max_projection > (
                float(np.min(sample_projection)) + 1e-4
            )
            if not np.any(relevant):
                continue
            candidate_triangles = triangles[relevant]
            candidate_max_projection = triangle_max_projection[relevant]
            aabb_hits = _rays_intersect_aabb(
                panel_samples, sun_direction, mesh_bounds
            )
            candidate_samples = np.flatnonzero((~blocked) & aabb_hits)
            if len(candidate_samples):
                mesh_hits = _rays_intersect_triangle_mesh(
                    panel_samples[candidate_samples],
                    sun_direction,
                    candidate_triangles,
                    triangle_max_projection=candidate_max_projection,
                    sample_projection=sample_projection[candidate_samples],
                )
                blocked[candidate_samples] |= mesh_hits
        else:
            blocked |= _ray_intersects_oriented_prism(
                panel_samples,
                sun_direction,
                obstacle,
            )
        if np.all(blocked):
            return 1.0

    return float(np.mean(blocked))



def panels_shadow_fractions(
    panels: Iterable[dict],
    obstacles: Iterable[dict],
    sun_azimuth_deg: float,
    sun_elevation_deg: float,
    samples_list: Iterable[np.ndarray] | None = None,
    prepared_cache: dict | None = None,
) -> list[float]:
    """Trace one sun direction against all panel samples in a single batch.

    This avoids repeating OBJ projection, mesh broad-phase tests and
    ray/triangle setup for every receiving panel. Results retain one
    independent shaded fraction per panel.
    """
    panel_list = [panel for panel in (panels or ()) if isinstance(panel, dict)]
    if not panel_list:
        return []
    obstacle_list = [
        obstacle for obstacle in (obstacles or ())
        if isinstance(obstacle, dict)
    ]
    elevation = float(sun_elevation_deg)
    if elevation <= 0.0:
        return [0.0] * len(panel_list)

    if samples_list is None:
        sample_groups = [
            panel_sample_points(
                panel, grid_size=recommended_panel_grid_size(panel, obstacle_list)
            )
            for panel in panel_list
        ]
    else:
        sample_groups = [
            np.asarray(samples, dtype=np.float64).reshape(-1, 3)
            for samples in samples_list
        ]
        if len(sample_groups) != len(panel_list):
            raise ValueError("Panel sample group count does not match panel count")

    counts = [len(group) for group in sample_groups]
    offsets = np.cumsum([0] + counts)
    nonempty = [group for group in sample_groups if len(group)]
    if not nonempty:
        return [0.0] * len(panel_list)
    all_samples = np.ascontiguousarray(np.concatenate(nonempty, axis=0), dtype=np.float64)
    # Keep offsets aligned with the concatenated array even if an input panel
    # has no valid sample points.
    offsets = np.cumsum([0] + counts)
    sun_azimuth = math.radians(float(sun_azimuth_deg) % 360.0)
    altitude = math.radians(elevation)
    sun_direction = np.asarray([
        math.cos(altitude) * math.sin(sun_azimuth),
        math.cos(altitude) * math.cos(sun_azimuth),
        math.sin(altitude),
    ], dtype=np.float64)
    blocked = np.zeros(len(all_samples), dtype=bool)
    sample_projection = all_samples @ sun_direction
    panel_host_ids = [panel.get("host_building_id") for panel in panel_list]
    panel_index_by_id = {
        str(panel.get("id")): index
        for index, panel in enumerate(panel_list) if panel.get("id") is not None
    }

    for obstacle in obstacle_list:
        mesh_triangles = obstacle.get("mesh_triangles")
        if mesh_triangles is not None:
            cache_key = id(obstacle)
            cached = prepared_cache.get(cache_key) if prepared_cache is not None else None
            if cached is None:
                triangles = np.asarray(mesh_triangles, dtype=np.float64).reshape(-1, 3, 3)
                if not len(triangles):
                    if prepared_cache is not None:
                        prepared_cache[cache_key] = False
                    continue
                triangle_projection = np.einsum("ijk,k->ij", triangles, sun_direction)
                triangle_max_projection = np.max(triangle_projection, axis=1)
                mesh_bounds = obstacle.get("mesh_bounds")
                if mesh_bounds is None:
                    mesh_bounds = (
                        np.min(triangles[:, :, 0]), np.min(triangles[:, :, 1]),
                        np.min(triangles[:, :, 2]), np.max(triangles[:, :, 0]),
                        np.max(triangles[:, :, 1]), np.max(triangles[:, :, 2]),
                    )
                else:
                    mesh_bounds = tuple(mesh_bounds)
                cached = (triangles, triangle_max_projection, mesh_bounds)
                if prepared_cache is not None:
                    prepared_cache[cache_key] = cached
            if cached is False:
                continue
            triangles, triangle_max_projection, mesh_bounds = cached
            relevant = triangle_max_projection > (float(np.min(sample_projection)) + 1e-4)
            if not np.any(relevant):
                continue
            aabb_hits = _rays_intersect_aabb(all_samples, sun_direction, mesh_bounds)
            candidate_mask = (~blocked) & aabb_hits
            excluded_panel_id = obstacle.get("exclude_panel_id")
            excluded_index = panel_index_by_id.get(str(excluded_panel_id))
            if excluded_index is not None:
                candidate_mask[offsets[excluded_index]:offsets[excluded_index + 1]] = False
            candidate_samples = np.flatnonzero(candidate_mask)
            if len(candidate_samples):
                candidate_triangles = triangles[relevant]
                candidate_max_projection = triangle_max_projection[relevant]
                mesh_hits = _rays_intersect_triangle_mesh(
                    all_samples[candidate_samples],
                    sun_direction,
                    candidate_triangles,
                    triangle_max_projection=candidate_max_projection,
                    sample_projection=sample_projection[candidate_samples],
                )
                blocked[candidate_samples] |= mesh_hits
        else:
            prism_hits = _ray_intersects_oriented_prism(
                all_samples, sun_direction, obstacle
            )
            # Match the single-panel implementation: a coarse host-building
            # prism supports roof panels but must not shade its own panels.
            for panel_index, host_id in enumerate(panel_host_ids):
                if host_id is not None and str(obstacle.get("id")) == str(host_id):
                    prism_hits[offsets[panel_index]:offsets[panel_index + 1]] = False
            blocked |= prism_hits

        if np.all(blocked):
            break

    return [
        float(np.mean(blocked[offsets[index]:offsets[index + 1]]))
        if counts[index] else 0.0
        for index in range(len(panel_list))
    ]

def panel_is_shadowed(panel, obstacle, azimuth_deg, elevation_deg) -> bool:
    """Compatibility helper for callers/tests that need a Boolean answer."""
    return panel_shadow_fraction(
        panel, [obstacle], azimuth_deg, elevation_deg
    ) > 0.0
