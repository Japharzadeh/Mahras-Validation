from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import cubature
import shapely
from shapely import contains_xy
from shapely.geometry import GeometryCollection, LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

BOOTSTRAP_SEED = 20261214
BOOTSTRAP_N = 5000
DEFAULT_MAX_DEPTH = 9
DEFAULT_ABS_TOL = 0.0025
RAY_EPSILON = 1e-5


def build_triangles_from_dsm(dsm, xs, ys, receiver_x, receiver_y, receiver_z):
    values = np.asarray(dsm, dtype=np.float64)
    xs = np.asarray(xs, dtype=np.float64)
    ys = np.asarray(ys, dtype=np.float64)
    valid = np.isfinite(values)
    quads = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
    xx, yy = np.meshgrid(xs - receiver_x, ys - receiver_y)
    zz = values - receiver_z
    vertices = np.stack((xx, yy, zz), axis=-1)
    p00, p10 = vertices[:-1, :-1], vertices[:-1, 1:]
    p01, p11 = vertices[1:, :-1], vertices[1:, 1:]
    first = np.stack((p00, p10, p11), axis=2)[quads]
    second = np.stack((p00, p11, p01), axis=2)[quads]
    return np.ascontiguousarray(np.concatenate((first, second), axis=0), dtype=np.float64)


def clip_z(poly, limit, keep_above):
    if len(poly) == 0:
        return np.empty((0, 3), dtype=np.float64)
    out = []
    prev = poly[-1]
    prev_in = prev[2] >= limit if keep_above else prev[2] <= limit
    for cur in poly:
        cur_in = cur[2] >= limit if keep_above else cur[2] <= limit
        if cur_in != prev_in:
            den = cur[2] - prev[2]
            if abs(den) > 1e-15:
                t = (limit - prev[2]) / den
                out.append(prev + t * (cur - prev))
        if cur_in:
            out.append(cur)
        prev, prev_in = cur, cur_in
    return np.asarray(out, dtype=np.float64).reshape(-1, 3)


def project_triangles(triangles, sun, max_distance, bounds, ray_epsilon=RAY_EPSILON):
    sun = np.asarray(sun, dtype=np.float64)
    if sun[2] <= 1e-12:
        raise ValueError('Sun vector must have positive vertical component')
    z_min = 2.0 * ray_epsilon * sun[2]
    z_max = (max_distance + ray_epsilon) * sun[2]
    x0, x1, y0, y1 = bounds
    receiver = box(x0, y0, x1, y1)
    projected = []
    clipped = []
    sum_clipped_area = 0.0
    invalid_count = 0
    for tri in triangles:
        poly = clip_z(tri, z_min, True)
        poly = clip_z(poly, z_max, False)
        if len(poly) < 3:
            continue
        xy = poly[:, :2] - (poly[:, 2] / sun[2])[:, None] * sun[:2][None, :]
        if not np.all(np.isfinite(xy)):
            continue
        p = Polygon(xy)
        was_invalid = not p.is_valid
        if was_invalid:
            invalid_count += 1
            p = p.buffer(0)
        if p.is_empty or p.area <= 1e-15:
            continue
        projected.append(p)
        q = p.intersection(receiver)
        if not q.is_empty and q.area > 1e-15:
            clipped.append(q)
            sum_clipped_area += float(q.area)
    if not clipped:
        union = GeometryCollection()
    else:
        union = unary_union(clipped)
        if not union.is_valid:
            union = union.buffer(0)
    return {
        'receiver': receiver,
        'polygons_projected': projected,
        'polygons_clipped': clipped,
        'union': union,
        'sum_triangle_areas_m2': float(sum_clipped_area),
        'union_area_m2': float(union.area),
        'polygon_count_projected': len(projected),
        'polygon_count_clipped': len(clipped),
        'union_parts': len(union.geoms) if hasattr(union, 'geoms') else (0 if union.is_empty else 1),
        'union_valid': bool(union.is_valid),
        'invalid_repaired_count': invalid_count,
    }


def iter_lines(geom):
    if geom.is_empty:
        return
    if isinstance(geom, LineString):
        yield geom
    elif isinstance(geom, MultiLineString) or isinstance(geom, GeometryCollection):
        for g in geom.geoms:
            yield from iter_lines(g)
    elif geom.geom_type == 'LinearRing':
        yield LineString(geom)


def point_membership_by_individual_polygons(tree, polys, x, y):
    p = Point(float(x), float(y))
    idx = tree.query(p)
    for i in np.asarray(idx, dtype=np.int64).reshape(-1):
        if polys[int(i)].covers(p):
            return True
    return False


def boundary_jump_test(union, polygons, bounds, cell_size, spacing_factor=0.5):
    """Probe both sides of the GEOS shadow-union boundary.

    Side states are independently queried against the individual projected
    triangle polygons (STRtree), then checked against the dissolved union.
    """
    if union.is_empty:
        return {
            'boundary_length_m': 0.0, 'boundary_segments': 0,
            'boundary_samples': 0, 'state_switches': 0,
            'switch_rate': 0.0, 'union_vs_individual_disagreements': 0,
            'union_vs_individual_disagreement_rate': 0.0,
            'offset_epsilon_m': max(1e-4, cell_size * 1e-3),
            'spacing_m': max(0.25, cell_size * spacing_factor),
            'runtime_seconds': 0.0,
        }
    t0 = time.perf_counter()
    boundary = union.boundary
    tree = STRtree(polygons)
    spacing = max(0.25, cell_size * spacing_factor)
    eps = max(1e-4, cell_size * 1e-3)
    samples = []
    segments = list(iter_lines(boundary))
    for line in segments:
        length = float(line.length)
        if length <= 1e-10:
            continue
        n = max(1, int(math.ceil(length / spacing)))
        for j in range(n):
            d = (j + 0.5) * length / n
            ds = min(length * 0.01, max(1e-5, spacing * 0.05))
            p0 = line.interpolate(max(0.0, d - ds))
            p1 = line.interpolate(min(length, d + ds))
            dx, dy = p1.x - p0.x, p1.y - p0.y
            norm = math.hypot(dx, dy)
            if norm <= 1e-14:
                continue
            nx, ny = -dy / norm, dx / norm
            p = line.interpolate(d)
            plus = (p.x + eps * nx, p.y + eps * ny)
            minus = (p.x - eps * nx, p.y - eps * ny)
            samples.append((plus, minus))
    switches = 0
    disagreements = 0
    for plus, minus in samples:
        up = bool(contains_xy(union, plus[0], plus[1]))
        um = bool(contains_xy(union, minus[0], minus[1]))
        ip = point_membership_by_individual_polygons(tree, polygons, *plus)
        im = point_membership_by_individual_polygons(tree, polygons, *minus)
        if ip != up:
            disagreements += 1
        if im != um:
            disagreements += 1
        if ip != im:
            switches += 1
    elapsed = time.perf_counter() - t0
    n = len(samples)
    nstates = max(1, n * 2)
    return {
        'boundary_length_m': float(boundary.length),
        'boundary_segments': len(segments),
        'boundary_samples': n,
        'state_switches': switches,
        'switch_rate': switches / n if n else 0.0,
        'union_vs_individual_disagreements': disagreements,
        'union_vs_individual_disagreement_rate': disagreements / nstates if n else 0.0,
        'offset_epsilon_m': eps,
        'spacing_m': spacing,
        'runtime_seconds': elapsed,
    }


def boundary_guided_quadtree(union, bounds, max_depth=DEFAULT_MAX_DEPTH, max_cells=2_000_000):
    """Boundary-aware midpoint quadtree using the projected discontinuity map.

    Cells not intersecting the shadow boundary are integrated exactly as 0 or
    1 from one interior point. Boundary cells are subdivided; terminal boundary
    leaves use their midpoint and contribute their full area to a conservative
    unresolved-area bound. The boundary geometry is supplied by the projected
    opaque-triangle footprints, not inferred from sparse quadrature samples.
    """
    x0, x1, y0, y1 = bounds
    area_total = (x1 - x0) * (y1 - y0)
    if union.is_empty or union.area <= 0.0:
        return {
            'shadow_fraction': 0.0,
            'error_upper_bound_fraction': 0.0,
            'boundary_terminal_cells': 0,
            'cells_processed': 1,
            'indicator_evaluations': 1,
            'maximum_depth': max_depth,
            'runtime_seconds': 0.0,
        }
    boundary = union.boundary
    from shapely.prepared import prep
    prepared_boundary = prep(boundary)
    stack = [((x0, x1, y0, y1), 0)]
    estimate_area = 0.0
    unresolved_area = 0.0
    n_eval = 0
    n_cells = 0
    n_boundary_terminal = 0
    t0 = time.perf_counter()
    while stack:
        (a, b, c, d), depth = stack.pop()
        n_cells += 1
        if n_cells > max_cells:
            raise RuntimeError(f'Boundary quadtree exceeded max_cells={max_cells}')
        cell = box(a, c, b, d)
        has_boundary = prepared_boundary.intersects(cell)
        if not has_boundary:
            mx, my = (a + b) * 0.5, (c + d) * 0.5
            val = bool(contains_xy(union, mx, my))
            estimate_area += (b - a) * (d - c) * float(val)
            n_eval += 1
            continue
        if depth >= max_depth:
            mx, my = (a + b) * 0.5, (c + d) * 0.5
            val = bool(contains_xy(union, mx, my))
            ca = (b - a) * (d - c)
            estimate_area += ca * float(val)
            unresolved_area += ca
            n_eval += 1
            n_boundary_terminal += 1
            continue
        mx, my = (a + b) * 0.5, (c + d) * 0.5
        stack.extend([
            ((a, mx, c, my), depth + 1),
            ((mx, b, c, my), depth + 1),
            ((a, mx, my, d), depth + 1),
            ((mx, b, my, d), depth + 1),
        ])
    elapsed = time.perf_counter() - t0
    return {
        'shadow_fraction': estimate_area / area_total,
        'error_upper_bound_fraction': unresolved_area / area_total,
        'boundary_terminal_cells': n_boundary_terminal,
        'cells_processed': n_cells,
        'indicator_evaluations': n_eval,
        'maximum_depth': max_depth,
        'runtime_seconds': elapsed,
    }


def run_genz_malik(union, bounds, abs_tol_fraction=DEFAULT_ABS_TOL, max_subdivisions=3000):
    x0, x1, y0, y1 = bounds
    area = (x1 - x0) * (y1 - y0)
    counter = {'n': 0}
    if union.is_empty or union.area <= 0.0:
        return {
            'shadow_fraction': 0.0,
            'estimated_error_fraction': 0.0,
            'status': 'converged_empty_domain',
            'subdivisions': 0,
            'indicator_evaluations': 0,
            'runtime_seconds': 0.0,
            'requested_abs_tolerance_fraction': float(abs_tol_fraction),
        }

    def integrand(x):
        xx = x[:, 0]
        yy = x[:, 1]
        counter['n'] += int(len(x))
        return contains_xy(union, xx, yy).astype(np.float64)

    t0 = time.perf_counter()
    res = cubature(
        integrand,
        a=np.asarray([x0, y0], dtype=np.float64),
        b=np.asarray([x1, y1], dtype=np.float64),
        rule='genz-malik',
        rtol=0.0,
        atol=float(abs_tol_fraction) * area,
        max_subdivisions=int(max_subdivisions),
    )
    elapsed = time.perf_counter() - t0
    estimate_area = float(np.asarray(res.estimate).reshape(-1)[0])
    error_area = float(np.asarray(res.error).reshape(-1)[0])
    return {
        'shadow_fraction': estimate_area / area,
        'estimated_error_fraction': error_area / area,
        'status': str(res.status),
        'subdivisions': int(res.subdivisions),
        'indicator_evaluations': counter['n'],
        'runtime_seconds': elapsed,
        'requested_abs_tolerance_fraction': float(abs_tol_fraction),
    }


def bootstrap_ci(values, seed, n_boot=BOOTSTRAP_N):
    a = np.asarray(values, dtype=np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    means = a[idx].mean(axis=1)
    return [float(np.quantile(means, .025)), float(np.quantile(means, .975))]


def summarize(values):
    a = np.asarray(values, dtype=np.float64)
    return {
        'n': int(len(a)), 'mean': float(a.mean()), 'sd': float(a.std(ddof=1)) if len(a)>1 else 0.0,
        'median': float(np.median(a)), 'min': float(a.min()), 'max': float(a.max()),
        'ci95_mean_bootstrap': bootstrap_ci(a, BOOTSTRAP_SEED + len(a)),
    }


def read_cases(input_dir, stage02_csv):
    ref = {}
    with open(stage02_csv, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            ref[row['scene_id']] = float(row['uniform_fraction'])
    files = sorted(Path(input_dir, 'ahn-results').glob('*_real_geometry.json'))
    files += sorted(Path(input_dir, 'mountain-results').glob('**/*_real_geometry.json'))
    cases = []
    for jp in files:
        data = json.loads(jp.read_text(encoding='utf-8'))
        stem = jp.name.removesuffix('_real_geometry.json')
        npz = jp.with_name(stem + '_dsm_local.npz')
        with np.load(npz) as z:
            dsm = z['dsm'].astype(np.float64)
            xs = z['x_centres'].astype(np.float64)
            ys = z['y_centres'].astype(np.float64)
        receiver = data['receiver']
        triangles = build_triangles_from_dsm(
            dsm, xs, ys, receiver['receiver_x_m'], receiver['receiver_y_m'], receiver['receiver_z_m']
        )
        bounds = tuple(float(v) for v in receiver['receiver_bounds_local_m'])
        sun = np.asarray(data['sun']['unit_vector_toward_sun_local_grid_ENU'], dtype=np.float64)
        roi = data['source']['processing_roi_bounds_xy']
        max_distance = 2.0 * max(float(roi[1])-float(roi[0]), float(roi[3])-float(roi[2]))
        if data['scene_id'] not in ref:
            raise ValueError(f"Missing Stage-02 reference for {data['scene_id']}")
        cases.append({
            'scene_id': data['scene_id'], 'json_path': str(jp), 'npz_path': str(npz),
            'triangles': triangles, 'bounds': bounds, 'sun': sun,
            'max_distance': max_distance,
            'cell_size_m': float(data['source']['cell_size_m']),
            'stage02_uniform_reference_fraction': ref[data['scene_id']],
            'receiver_area_m2': (bounds[1]-bounds[0])*(bounds[3]-bounds[2]),
            'triangle_count': len(triangles),
        })
    if len(cases) != 6:
        raise RuntimeError(f'Expected exactly 6 LiDAR cases, found {len(cases)}')
    return cases


def benchmark_case(case, repeats=5, warmups=1, max_depth=DEFAULT_MAX_DEPTH, gm_repeats=5, max_subdivisions=3000):
    sid = case['scene_id']
    bounds = case['bounds']
    for _ in range(warmups):
        project_triangles(case['triangles'], case['sun'], case['max_distance'], bounds)
    union_observations = []
    last = None
    for repetition in range(1, repeats + 1):
        t0 = time.perf_counter()
        last = project_triangles(case['triangles'], case['sun'], case['max_distance'], bounds)
        elapsed = time.perf_counter() - t0
        union_observations.append({
            'repetition': repetition,
            'runtime_seconds': elapsed,
            'union_area_m2': float(last['union_area_m2']),
            'sum_triangle_areas_m2': float(last['sum_triangle_areas_m2']),
            'polygon_count_clipped': int(last['polygon_count_clipped']),
            'union_valid': bool(last['union_valid']),
        })
    union_times = [x['runtime_seconds'] for x in union_observations]
    union_result = last
    exact_fraction = union_result['union_area_m2'] / case['receiver_area_m2']
    raw_sum_fraction = union_result['sum_triangle_areas_m2'] / case['receiver_area_m2']
    overlap_excess = max(0.0, raw_sum_fraction - exact_fraction)
    overlap_ratio = overlap_excess / raw_sum_fraction if raw_sum_fraction > 0 else 0.0

    boundary_runs = [boundary_jump_test(
        union_result['union'], union_result['polygons_clipped'], bounds, case['cell_size_m']
    ) for _ in range(repeats)]
    boundary_stats = {
        'boundary_samples': int(boundary_runs[-1]['boundary_samples']),
        'boundary_length_m': boundary_runs[-1]['boundary_length_m'],
        'boundary_segments': boundary_runs[-1]['boundary_segments'],
        'state_switches': int(boundary_runs[-1]['state_switches']),
        'switch_rate': boundary_runs[-1]['switch_rate'],
        'union_vs_individual_disagreements': int(boundary_runs[-1]['union_vs_individual_disagreements']),
        'union_vs_individual_disagreement_rate': boundary_runs[-1]['union_vs_individual_disagreement_rate'],
        'epsilon_m': boundary_runs[-1]['offset_epsilon_m'],
        'spacing_m': boundary_runs[-1]['spacing_m'],
        'runtime_seconds_summary': summarize([x['runtime_seconds'] for x in boundary_runs]),
        'raw_observations': [
            {
                'repetition': i + 1,
                'runtime_seconds': x['runtime_seconds'],
                'boundary_samples': x['boundary_samples'],
                'state_switches': x['state_switches'],
                'switch_rate': x['switch_rate'],
                'union_vs_individual_disagreements': x['union_vs_individual_disagreements'],
            }
            for i, x in enumerate(boundary_runs)
        ],
    }

    bq = boundary_guided_quadtree(union_result['union'], bounds, max_depth=max_depth)

    gm_runs = [run_genz_malik(union_result['union'], bounds, max_subdivisions=max_subdivisions) for _ in range(gm_repeats)]
    gm_fraction = gm_runs[-1]['shadow_fraction']
    gm_stats = {
        **gm_runs[-1],
        'runtime_summary': summarize([x['runtime_seconds'] for x in gm_runs]),
        'error_to_geos_union_fraction': abs(gm_fraction - exact_fraction),
        'mean_indicator_evaluations': float(np.mean([x['indicator_evaluations'] for x in gm_runs])),
        'mean_subdivisions': float(np.mean([x['subdivisions'] for x in gm_runs])),
        'status_all_converged': all(x['status'] in {'converged', 'converged_empty_domain'} for x in gm_runs),
        'raw_observations': [
            {'repetition': i + 1, **x} for i, x in enumerate(gm_runs)
        ],
    }

    return {
        'scene_id': sid,
        'triangle_count': case['triangle_count'],
        'cell_size_m': case['cell_size_m'],
        'receiver_area_m2': case['receiver_area_m2'],
        'stage02_uniform_reference_fraction': case['stage02_uniform_reference_fraction'],
        'geos_union_shadow_area_m2': union_result['union_area_m2'],
        'geos_union_shadow_fraction': exact_fraction,
        'sum_of_triangle_footprint_areas_m2': union_result['sum_triangle_areas_m2'],
        'sum_of_triangle_footprint_fraction': raw_sum_fraction,
        'overlap_excess_area_m2': overlap_excess * case['receiver_area_m2'],
        'overlap_reduction_vs_naive_sum_percent': 100.0 * overlap_ratio,
        'difference_geos_vs_stage02_reference_fraction': exact_fraction - case['stage02_uniform_reference_fraction'],
        'absolute_difference_geos_vs_stage02_reference_fraction': abs(exact_fraction - case['stage02_uniform_reference_fraction']),
        'geos_union_parts': union_result['union_parts'],
        'geos_union_valid': union_result['union_valid'],
        'geos_union_runtime_summary': summarize(union_times),
        'geos_union_raw_observations': union_observations,
        'boundary_detector': boundary_stats,
        'boundary_quadtree_B_only': bq,
        'genz_malik': gm_stats,
        '_union_geometry': union_result['union'],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input-dir', required=True)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--repeats', type=int, default=5)
    p.add_argument('--warmups', type=int, default=1)
    p.add_argument('--gm-repeats', type=int, default=5)
    p.add_argument('--max-depth', type=int, default=7)
    p.add_argument('--max-subdivisions', type=int, default=3000)
    p.add_argument('--case-id', default=None)
    a = p.parse_args()
    out = Path(a.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    refs = read_cases(a.input_dir, Path(a.input_dir)/'statistical-results'/'stage02_accuracy_by_case.csv')
    detailed = []
    if a.case_id:
        refs = [case for case in refs if case['scene_id'] == a.case_id]
        if not refs:
            raise SystemExit(f"Unknown --case-id: {a.case_id}")
    for case in refs:
        print(f"[RUN] {case['scene_id']} triangles={case['triangle_count']}", flush=True)
        r = benchmark_case(case, repeats=a.repeats, warmups=a.warmups, max_depth=a.max_depth, gm_repeats=a.gm_repeats, max_subdivisions=a.max_subdivisions)
        detailed.append(r)
        case_dir = out / 'cases'
        case_dir.mkdir(parents=True, exist_ok=True)
        case_clean = {k:v for k,v in r.items() if not k.startswith('_')}
        (case_dir / f"{r['scene_id']}.json").write_text(json.dumps(case_clean, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"[DONE] {case['scene_id']} GEOS={r['geos_union_shadow_fraction']:.8f} "+
              f"A−Stage02={r['difference_geos_vs_stage02_reference_fraction']:+.8f} "+
              f"Bq={r['boundary_quadtree_B_only']['shadow_fraction']:.8f} "+
              f"GM={r['genz_malik']['shadow_fraction']:.8f} ({r['genz_malik']['status']})", flush=True)

    clean = []
    rows = []
    for r in detailed:
        q = {k:v for k,v in r.items() if not k.startswith('_')}
        clean.append(q)
        rows.append({
            'scene_id': r['scene_id'],
            'triangles': r['triangle_count'],
            'stage02_uniform_reference': r['stage02_uniform_reference_fraction'],
            'A_geos_union_fraction': r['geos_union_shadow_fraction'],
            'A_raw_sum_fraction': r['sum_of_triangle_footprint_fraction'],
            'A_overlap_reduction_pct': r['overlap_reduction_vs_naive_sum_percent'],
            'B_boundary_switch_rate': r['boundary_detector']['switch_rate'],
            'B_boundary_samples': r['boundary_detector']['boundary_samples'],
            'B_only_quadtree_fraction': r['boundary_quadtree_B_only']['shadow_fraction'],
            'B_only_error_upper_bound': r['boundary_quadtree_B_only']['error_upper_bound_fraction'],
            'B_only_evaluations': r['boundary_quadtree_B_only']['indicator_evaluations'],
            'AplusB_fraction': r['boundary_quadtree_B_only']['shadow_fraction'],
            'AplusB_abs_difference_vs_A': abs(r['boundary_quadtree_B_only']['shadow_fraction'] - r['geos_union_shadow_fraction']),
            'AplusB_boundary_switch_rate': r['boundary_detector']['switch_rate'],
            'GenzMalik_fraction': r['genz_malik']['shadow_fraction'],
            'GenzMalik_error_estimate': r['genz_malik']['estimated_error_fraction'],
            'GenzMalik_error_to_geos': r['genz_malik']['error_to_geos_union_fraction'],
            'GenzMalik_status': r['genz_malik']['status'],
            'GenzMalik_evaluations': r['genz_malik']['indicator_evaluations'],
            'GenzMalik_subdivisions': r['genz_malik']['subdivisions'],
            'GenzMalik_runtime_median_s': r['genz_malik']['runtime_summary']['median'],
            'GEOS_runtime_median_s': r['geos_union_runtime_summary']['median'],
            'B_detector_runtime_median_s': r['boundary_detector']['runtime_seconds_summary']['median'],
        })

    (out/'stage04_geometry_corrections.json').write_text(json.dumps({
        'schema_version':'1.0',
        'experiment':'TASER Stage 04 — geometric union, boundary discontinuity validation, and Genz–Malik cubature',
        'classification':'REAL_LIDAR_GEOMETRY_DERIVED_FROM_STAGE02_INPUTS',
        'environment': {'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'shapely':shapely.__version__},
        'configuration': {'repeats':a.repeats,'warmups':a.warmups,'genz_malik_repeats':a.gm_repeats,'boundary_quadtree_max_depth':a.max_depth,'GenzMalik_max_subdivisions':a.max_subdivisions,'GenzMalik_absolute_tolerance_fraction':DEFAULT_ABS_TOL},
        'source': {'Stage02_artifact_id':15751272065,'Stage02_run_id':47152227334,'Stage03_baseline_artifact_id':15761828992,'Stage03_baseline_run_id':47162466917,'source_branch':'feature/solar-structures','source_commit_Stage02':'6cc3795143a8ac33c748451d7224455cb697c373','source_commit_Stage03':'cebe359f4815c66971d203208841f4cecff35d4c'},
        'methods': {
           'A':'Shapely/GEOS union of projected opaque-triangle footprints clipped to the receiver rectangle; exact in the planar projected polygon model up to floating-point geometry operations.',
           'B':'Boundary-directed quadtree: cells intersecting the projected union boundary are recursively subdivided; non-boundary cells are classified exactly from one interior point; unresolved terminal boundary-cell area is a conservative absolute-error upper bound. Boundary normal-offset state tests use individual projected triangle polygons as a cross-check.',
           'A_plus_B':'GEOS projected-union geometry A followed by B boundary-guided quadtree integration of the same union indicator; normal-offset tests are a separate internal boundary-consistency diagnostic.',
           'Genz_Malik':'SciPy adaptive cubature rule=genz-malik applied to the same binary projected-union indicator; error checked against GEOS union area.',
        },
        'cases': clean,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    with open(out/'stage04_case_summary.csv','w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    files = []
    for case in refs:
        for path in [Path(case['json_path']),Path(case['npz_path'])]:
            files.append({'path':str(path.relative_to(a.input_dir)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'size_bytes':path.stat().st_size})
    rpath=Path(a.input_dir)/'statistical-results'/'stage02_accuracy_by_case.csv'
    files.append({'path':'statistical-results/stage02_accuracy_by_case.csv','sha256':hashlib.sha256(rpath.read_bytes()).hexdigest(),'size_bytes':rpath.stat().st_size})
    (out/'stage04_input_manifest.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"Wrote {out}",flush=True)

if __name__ == '__main__':
    main()
