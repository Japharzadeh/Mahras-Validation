"""30-repeat paired performance benchmark on Stage-01 real LiDAR cases.

TASER and UniformMidpointGrid are deterministic for fixed geometry, solar
position and settings. Repetition CIs quantify runtime variability, not
stochastic uncertainty in shadow-fraction accuracy.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, os, platform, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from solar.taser_adaptive import taser_adaptive_shadow_fraction, uniform_shadow_fraction
from validation.taser.real_geometry.pipeline import build_triangles_from_dsm

BOOTSTRAP_ITERATIONS = 10000
BOOTSTRAP_SEED = 20261203
MIN_REPEATS = 30
MAX_REFERENCE_DIFFERENCE = 0.005


def describe(values):
    x = np.asarray(values, dtype=np.float64)
    if x.size == 0 or not np.all(np.isfinite(x)):
        raise ValueError("Need one or more finite observations")
    q25, q75 = np.quantile(x, [0.25, 0.75])
    med = float(np.median(x))
    return {
        "n": int(x.size), "mean": float(np.mean(x)),
        "sample_sd": float(np.std(x, ddof=1)) if x.size > 1 else 0.0,
        "median": med, "q25": float(q25), "q75": float(q75),
        "iqr": float(q75-q25), "mad": float(np.median(np.abs(x-med))),
        "minimum": float(np.min(x)), "maximum": float(np.max(x)),
        "p95": float(np.quantile(x, 0.95)),
    }


def bootstrap_ci(values, statistic="median", iterations=BOOTSTRAP_ITERATIONS, seed=BOOTSTRAP_SEED):
    x = np.asarray(values, dtype=np.float64)
    if x.size < 2 or not np.all(np.isfinite(x)):
        raise ValueError("Bootstrap CI requires at least two finite observations")
    if statistic not in {"mean", "median"}:
        raise ValueError("statistic must be mean or median")
    rng = np.random.default_rng(seed)
    estimates = np.empty(iterations, dtype=np.float64)
    for start in range(0, iterations, 500):
        count = min(500, iterations-start)
        sample = x[rng.integers(0, x.size, size=(count, x.size))]
        estimates[start:start+count] = (
            np.mean(sample, axis=1) if statistic == "mean"
            else np.median(sample, axis=1)
        )
    return [float(v) for v in np.quantile(estimates, [0.025, 0.975])]


def sign_test_pvalue(differences):
    x = np.asarray(differences, dtype=np.float64)
    x = x[np.abs(x) > 1e-15]
    n = int(x.size)
    if n == 0:
        return 1.0
    k = min(int(np.count_nonzero(x > 0)), int(np.count_nonzero(x < 0)))
    return float(min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k+1)) / (2**n)))


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _case_paths(ahn_dir, mountain_dir):
    paths = list(Path(ahn_dir).glob("*_real_geometry.json"))
    paths += list(Path(mountain_dir).glob("**/*_real_geometry.json"))
    result = []
    for json_path in sorted(paths):
        stem = json_path.name.removesuffix("_real_geometry.json")
        npz_path = json_path.with_name(stem + "_dsm_local.npz")
        if not npz_path.is_file():
            raise FileNotFoundError(f"Missing processed mesh arrays: {npz_path}")
        result.append((json_path, npz_path))
    if len(result) != 6:
        raise RuntimeError(f"Expected 6 real LiDAR cases (3 AHN4 + 3 Glacier Peak), found {len(result)}")
    return result


def _load_case(json_path, npz_path):
    record = json.loads(json_path.read_text(encoding="utf-8"))
    with np.load(npz_path) as data:
        dsm = np.asarray(data["dsm"], dtype=np.float64)
        xs = np.asarray(data["x_centres"], dtype=np.float64)
        ys = np.asarray(data["y_centres"], dtype=np.float64)
    rec, src = record["receiver"], record["source"]
    triangles = build_triangles_from_dsm(
        dsm, xs, ys, float(rec["receiver_x_m"]),
        float(rec["receiver_y_m"]), float(rec["receiver_z_m"]),
    )
    if len(triangles) < 2:
        raise RuntimeError(f"{record['scene_id']}: insufficient triangles")
    bounds = tuple(float(v) for v in rec["receiver_bounds_local_m"])
    sun = np.asarray(record["sun"]["unit_vector_toward_sun_local_grid_ENU"], dtype=np.float64)
    roi = src["processing_roi_bounds_xy"]
    max_distance = 2.0 * max(float(roi[1])-float(roi[0]), float(roi[3])-float(roi[2]))
    reference_n = int(record["dense_uniform_numerical_reference"]["samples_per_axis"])
    max_rays = 400000 if float(src["cell_size_m"]) >= 2.0 else 250000

    def taser_call():
        return taser_adaptive_shadow_fraction(
            bounds, triangles, sun, absolute_tolerance=0.0025,
            max_rays=max_rays, max_depth=12, max_cells=8000,
            max_distance=max_distance, direct_energy_weight=1.0,
        )

    def uniform_call():
        return uniform_shadow_fraction(
            bounds, triangles, sun, samples_per_axis=reference_n,
            max_distance=max_distance,
        )

    return {
        "scene_id": record["scene_id"], "json_path": str(json_path),
        "npz_path": str(npz_path), "npz_sha256": _sha256(npz_path),
        "triangle_count": int(len(triangles)),
        "sun_azimuth_deg": float(record["sun"]["grid_azimuth_deg_clockwise_from_grid_north"]),
        "sun_altitude_deg": float(record["sun"]["altitude_deg"]),
        "reference_n": reference_n,
        "expected_reference_rays": int(record["dense_uniform_numerical_reference"]["rays_cast"]),
        "stage01_taser_fraction": float(record["taser"]["shadow_fraction"]),
        "bounds": bounds, "taser_call": taser_call, "uniform_call": uniform_call,
    }


def _measure(operation):
    start = time.perf_counter_ns()
    result = operation()
    return result, (time.perf_counter_ns()-start)/1e9


def _seed(case_index, slot):
    return BOOTSTRAP_SEED + case_index*1009 + slot*9176


def _write_csv(path, rows):
    if not rows:
        raise ValueError(f"No data rows for {path}")
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_benchmark(ahn_dir, mountain_dir, output_dir, repeats=30, warmups=3):
    if repeats < MIN_REPEATS:
        raise ValueError("At least 30 paired measured repetitions per case are required")
    if warmups < 1:
        raise ValueError("At least one warm-up per method is required")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    order_rng = np.random.default_rng(BOOTSTRAP_SEED)
    raw, cases, accuracy, failures = [], [], [], []

    for case_index, (json_path, npz_path) in enumerate(_case_paths(ahn_dir, mountain_dir)):
        case = _load_case(json_path, npz_path)
        sid = case["scene_id"]
        print(f"[CASE] {sid}: {case['triangle_count']} triangles", flush=True)
        for _ in range(warmups):
            case["taser_call"]()
            case["uniform_call"]()

        case_rows = []
        fractions = {"TASER": [], "UniformMidpointGrid": []}
        rays = {"TASER": [], "UniformMidpointGrid": []}
        runtimes = {"TASER": [], "UniformMidpointGrid": []}
        statuses = []
        for rep in range(1, repeats+1):
            order = ["TASER", "UniformMidpointGrid"]
            if int(order_rng.integers(0, 2)):
                order.reverse()
            pair = {}
            for position, method in enumerate(order, 1):
                if method == "TASER":
                    result, elapsed = _measure(case["taser_call"])
                    item = {
                        "fraction": float(result.shadow_fraction),
                        "rays": int(result.rays_cast),
                        "status": str(result.status),
                        "estimated_error": float(result.estimated_absolute_error),
                    }
                    statuses.append(item["status"])
                else:
                    (fraction, ray_count), elapsed = _measure(case["uniform_call"])
                    item = {
                        "fraction": float(fraction), "rays": int(ray_count),
                        "status": "FIXED_BUDGET", "estimated_error": "",
                    }
                pair[method] = item
                runtimes[method].append(elapsed)
                fractions[method].append(item["fraction"])
                rays[method].append(item["rays"])
                row = {
                    "scene_id": sid, "repetition": rep, "method": method,
                    "order_in_pair": position, "runtime_seconds": elapsed,
                    "shadow_fraction": item["fraction"], "rays_cast": item["rays"],
                    "status": item["status"],
                    "estimated_absolute_error": item["estimated_error"],
                }
                raw.append(row)
                case_rows.append(row)
            if pair["TASER"]["status"] != "CONVERGED":
                failures.append({"scene_id": sid, "repetition": rep, "error": pair["TASER"]["status"]})
            if pair["UniformMidpointGrid"]["rays"] != case["expected_reference_rays"]:
                failures.append({"scene_id": sid, "repetition": rep, "error": "Uniform ray count mismatch"})

        taser_time = describe(runtimes["TASER"])
        uniform_time = describe(runtimes["UniformMidpointGrid"])
        t_by_rep = {int(r["repetition"]): float(r["runtime_seconds"]) for r in case_rows if r["method"] == "TASER"}
        u_by_rep = {int(r["repetition"]): float(r["runtime_seconds"]) for r in case_rows if r["method"] == "UniformMidpointGrid"}
        differences = np.asarray([t_by_rep[i]-u_by_rep[i] for i in range(1, repeats+1)])
        ratios = np.asarray([u_by_rep[i]/t_by_rep[i] for i in range(1, repeats+1)])
        t_delta = float(max(fractions["TASER"])-min(fractions["TASER"]))
        u_delta = float(max(fractions["UniformMidpointGrid"])-min(fractions["UniformMidpointGrid"]))
        t_fraction, u_fraction = float(np.mean(fractions["TASER"])), float(np.mean(fractions["UniformMidpointGrid"]))
        agreement = abs(t_fraction-u_fraction)
        stage01_delta = abs(t_fraction-case["stage01_taser_fraction"])
        t_ray_mean, u_ray_mean = float(np.mean(rays["TASER"])), float(np.mean(rays["UniformMidpointGrid"]))
        summary = {
            "scene_id": sid, "sun_azimuth_deg": case["sun_azimuth_deg"],
            "sun_altitude_deg": case["sun_altitude_deg"],
            "triangle_count": case["triangle_count"],
            "repetitions_per_method": repeats, "warmups_per_method": warmups,
            "taser_runtime": {
                **taser_time,
                "mean_ci95": bootstrap_ci(runtimes["TASER"], "mean", seed=_seed(case_index, 1)),
                "median_ci95": bootstrap_ci(runtimes["TASER"], "median", seed=_seed(case_index, 2)),
            },
            "uniform_runtime": {
                **uniform_time,
                "mean_ci95": bootstrap_ci(runtimes["UniformMidpointGrid"], "mean", seed=_seed(case_index, 3)),
                "median_ci95": bootstrap_ci(runtimes["UniformMidpointGrid"], "median", seed=_seed(case_index, 4)),
            },
            "paired_runtime_difference_taser_minus_uniform": {
                **describe(differences),
                "mean_ci95": bootstrap_ci(differences, "mean", seed=_seed(case_index, 5)),
                "median_ci95": bootstrap_ci(differences, "median", seed=_seed(case_index, 6)),
            },
            "paired_speed_ratio_uniform_over_taser": {
                **describe(ratios),
                "median_ci95": bootstrap_ci(ratios, "median", seed=_seed(case_index, 7)),
            },
            "paired_sign_test_p_value": sign_test_pvalue(differences),
            "taser_faster_pair_fraction": float(np.mean(differences < 0)),
            "taser_shadow_fraction": t_fraction,
            "uniform_shadow_fraction": u_fraction,
            "absolute_fraction_difference": agreement,
            "difference_percentage_points": agreement*100,
            "taser_repeatability_range": t_delta,
            "uniform_repeatability_range": u_delta,
            "taser_rays_mean": t_ray_mean, "uniform_rays_mean": u_ray_mean,
            "ray_count_reduction_percent": 100*(1-t_ray_mean/u_ray_mean),
            "taser_statuses": sorted(set(statuses)),
            "stage01_taser_fraction": case["stage01_taser_fraction"],
            "stage01_reproduction_absolute_difference": stage01_delta,
            "taser_output_repeatability_pass": t_delta <= 1e-15,
            "uniform_output_repeatability_pass": u_delta <= 1e-15,
            "numerical_agreement_pass": agreement <= MAX_REFERENCE_DIFFERENCE,
            "stage01_reproduction_pass": stage01_delta <= MAX_REFERENCE_DIFFERENCE,
        }
        cases.append(summary)
        accuracy.append({
            "scene_id": sid, "azimuth_deg": case["sun_azimuth_deg"],
            "altitude_deg": case["sun_altitude_deg"], "taser_fraction": t_fraction,
            "uniform_fraction": u_fraction, "absolute_difference_fraction": agreement,
            "difference_percentage_points": agreement*100,
            "taser_rays_mean": t_ray_mean, "uniform_rays_mean": u_ray_mean,
            "ray_count_reduction_percent": summary["ray_count_reduction_percent"],
            "taser_repeatability_range": t_delta, "uniform_repeatability_range": u_delta,
        })
        print(f"[DONE] {sid}: TASER median {taser_time['median']:.4f}s, Uniform median {uniform_time['median']:.4f}s, Δ={agreement:.7f}", flush=True)

    all_t = [r["runtime_seconds"] for r in raw if r["method"] == "TASER"]
    all_u = [r["runtime_seconds"] for r in raw if r["method"] == "UniformMidpointGrid"]
    global_data = {
        "taser_runtime": {
            **describe(all_t),
            "mean_ci95": bootstrap_ci(all_t, "mean", seed=81001),
            "median_ci95": bootstrap_ci(all_t, "median", seed=81002),
        },
        "uniform_runtime": {
            **describe(all_u),
            "mean_ci95": bootstrap_ci(all_u, "mean", seed=81003),
            "median_ci95": bootstrap_ci(all_u, "median", seed=81004),
        },
        "taser_to_uniform_median_ratio": float(np.median(all_t)/np.median(all_u)),
        "total_paired_repetitions": repeats*len(cases),
        "total_timed_calls": len(raw),
        "mean_ray_reduction_percent_across_cases": float(np.mean([x["ray_count_reduction_percent"] for x in cases])),
        "mean_absolute_difference_fraction_across_cases": float(np.mean([x["absolute_fraction_difference"] for x in cases])),
        "maximum_absolute_difference_fraction": float(max(x["absolute_fraction_difference"] for x in cases)),
    }
    repeatable = all(x["taser_output_repeatability_pass"] and x["uniform_output_repeatability_pass"] for x in cases)
    reproduced = all(x["stage01_reproduction_pass"] for x in cases)
    agreement_ok = all(x["numerical_agreement_pass"] for x in cases)
    converged = all(x["taser_statuses"] == ["CONVERGED"] for x in cases)
    passed = len(cases) == 6 and not failures and repeatable and reproduced and agreement_ok and converged
    manifest = {
        "classification": "REAL_LIDAR_STATISTICAL_BENCHMARK",
        "stage": "02_statistical_benchmark",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "branch": os.environ.get("GITHUB_REF_NAME", "local"),
        "python": sys.version, "platform": platform.platform(), "numpy": np.__version__,
        "repeatability_design": {
            "measured_paired_repetitions_per_case": repeats,
            "warmups_per_method_per_case": warmups,
            "real_lidar_cases": len(cases),
            "pair_order": "randomized within each pair",
            "pair_order_seed": BOOTSTRAP_SEED,
            "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
            "confidence_level": 0.95,
            "bootstrap_interval": "percentile bootstrap",
            "paired_runtime_test": "two-sided exact sign test",
            "taser_algorithm_randomized": False,
            "accuracy_ci_from_repetitions": False,
            "accuracy_note": "TASER and UniformMidpointGrid are deterministic. Repeated calls do not create independent accuracy samples; CIs apply to runtime only. Accuracy is a deterministic numerical comparison on the same DSM-derived mesh.",
        },
        "cases": cases, "global": global_data, "failures": failures,
        "acceptance": {
            "minimum_repetitions_per_case": MIN_REPEATS,
            "taser_status_required": "CONVERGED",
            "max_taser_vs_uniform_abs_fraction_difference": MAX_REFERENCE_DIFFERENCE,
            "all_fraction_outputs_repeat_identically": repeatable,
            "all_stage01_outputs_reproduced_within_threshold": reproduced,
            "passed": bool(passed),
        },
        "limitations": [
            "The dense uniform reference uses the same DSM mesh and ray model; it is not field ground truth.",
            "Repeated calls quantify runtime variation and deterministic repeatability, not stochastic algorithmic uncertainty.",
            "Only six selected Stage-01 receiver/sun cases are included, not a random sample of all terrain or solar geometries.",
            "Wall-clock measurements are specific to the GitHub-hosted runner and its software environment.",
            "The core still supports horizontal receivers and direct-beam opaque-triangle geometry only.",
            "No field shadow photographs, measured irradiance, electrical output or energy yield are included.",
        ],
        "passed": bool(passed),
    }
    _write_csv(output_dir/"stage02_repeated_measurements.csv", raw)
    _write_csv(output_dir/"stage02_case_summary.csv", cases)
    _write_csv(output_dir/"stage02_accuracy_by_case.csv", accuracy)
    (output_dir/"stage02_summary.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    _write_report(output_dir/"STAGE02_STATISTICAL_REPORT.md", manifest)
    _write_svg(output_dir/"stage02_runtime_medians.svg", cases)
    if not passed:
        raise RuntimeError("Stage-02 statistical benchmark failed one or more acceptance gates")
    return manifest


def _write_report(path, data):
    g = data["global"]
    fmt = lambda ci: f"{ci[0]:.4f}–{ci[1]:.4f}"
    lines = [
        "# TASER Stage 02 — Statistical Benchmark on Real LiDAR Geometry", "",
        f"**Status: {'PASS' if data['passed'] else 'FAIL'}**", "",
        "## Protocol", "",
        "- Six fixed Stage-01 cases: three AHN4 scenes and three Glacier Peak solar directions.",
        f"- {data['repeatability_design']['measured_paired_repetitions_per_case']} measured paired repetitions per case and method, after {data['repeatability_design']['warmups_per_method_per_case']} unmeasured warm-ups per method.",
        f"- Total: {g['total_paired_repetitions']} paired repetitions and {g['total_timed_calls']} timed method calls.",
        "- TASER/Uniform order randomized within each pair; geometry, receiver, sun position and numerical settings fixed.",
        "- Runtime summaries: mean, sample SD, median, quartiles, MAD and p95; 95% percentile-bootstrap confidence intervals.",
        "- Paired runtime contrast: TASER minus Uniform; two-sided exact sign test.",
        "", "### Statistical boundary", "",
        "TASER and UniformMidpointGrid are deterministic for fixed inputs. Thirty repeated calls do not provide thirty independent accuracy estimates. The confidence intervals here apply to **runtime**, not shadow-fraction accuracy. Numerical agreement is a deterministic cross-check on the same DSM mesh, not field ground truth.",
        "", "## Per-case results", "",
        "| Case | TASER median s (95% CI) | Uniform median s (95% CI) | Median U/T (95% CI) | TASER rays | Uniform rays | Ray reduction | Δ shadow (pp) | Sign-test p |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for x in data["cases"]:
        lines.append(
            f"| {x['scene_id']} | {x['taser_runtime']['median']:.4f} ({fmt(x['taser_runtime']['median_ci95'])}) | "
            f"{x['uniform_runtime']['median']:.4f} ({fmt(x['uniform_runtime']['median_ci95'])}) | "
            f"{x['paired_speed_ratio_uniform_over_taser']['median']:.3f} ({fmt(x['paired_speed_ratio_uniform_over_taser']['median_ci95'])}) | "
            f"{x['taser_rays_mean']:.0f} | {x['uniform_rays_mean']:.0f} | {x['ray_count_reduction_percent']:.2f}% | "
            f"{x['difference_percentage_points']:.5f} | {x['paired_sign_test_p_value']:.4g} |"
        )
    lines += [
        "", "## Aggregate runtime", "",
        f"- TASER: median **{g['taser_runtime']['median']:.4f} s**, mean {g['taser_runtime']['mean']:.4f} s, median 95% CI {fmt(g['taser_runtime']['median_ci95'])} s.",
        f"- Uniform: median **{g['uniform_runtime']['median']:.4f} s**, mean {g['uniform_runtime']['mean']:.4f} s, median 95% CI {fmt(g['uniform_runtime']['median_ci95'])} s.",
        f"- Aggregate median TASER/Uniform time ratio: **{g['taser_to_uniform_median_ratio']:.3f}×** (>1 means TASER is slower).",
        f"- Mean ray-count reduction across cases: **{g['mean_ray_reduction_percent_across_cases']:.2f}%**.",
        "", "## Accuracy and repeatability", "",
        "| Case | TASER fraction | Uniform fraction | Absolute difference | Difference (pp) | TASER range | Uniform range |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for x in data["cases"]:
        lines.append(
            f"| {x['scene_id']} | {x['taser_shadow_fraction']:.9f} | {x['uniform_shadow_fraction']:.9f} | "
            f"{x['absolute_fraction_difference']:.9f} | {x['difference_percentage_points']:.6f} | "
            f"{x['taser_repeatability_range']:.3g} | {x['uniform_repeatability_range']:.3g} |"
        )
    lines += [
        "", f"- Mean absolute difference across cases: {g['mean_absolute_difference_fraction_across_cases']:.9f} fraction.",
        f"- Maximum absolute difference across cases: {g['maximum_absolute_difference_fraction']:.9f} fraction.",
        "- Repetition ranges should be zero because both estimators are deterministic under fixed inputs.",
        "", "## Acceptance", "",
        f"- At least 30 paired repetitions per case: **{'PASS' if all(x['repetitions_per_method'] >= 30 for x in data['cases']) else 'FAIL'}**",
        f"- All TASER executions converged: **{'PASS' if all(x['taser_statuses'] == ['CONVERGED'] for x in data['cases']) else 'FAIL'}**",
        f"- Exact output repeatability: **{'PASS' if data['acceptance']['all_fraction_outputs_repeat_identically'] else 'FAIL'}**",
        f"- Numerical agreement ≤0.005 fraction: **{'PASS' if all(x['numerical_agreement_pass'] for x in data['cases']) else 'FAIL'}**",
        f"- Stage-01 output reproduction within 0.005 fraction: **{'PASS' if data['acceptance']['all_stage01_outputs_reproduced_within_threshold'] else 'FAIL'}**",
        "", "## Limitations", "",
    ]
    lines.extend("- "+v for v in data["limitations"])
    lines += ["", "## Reproducibility", "",
        f"- Commit: {data['commit_sha']}", f"- Branch: {data['branch']}",
        f"- Python: {data['python'].split()[0]}", f"- NumPy: {data['numpy']}",
        "- Raw paired observations: stage02_repeated_measurements.csv.",
        "- Case statistics: stage02_case_summary.csv.",
        "- Deterministic accuracy comparisons: stage02_accuracy_by_case.csv.", ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def _write_svg(path, cases):
    width, height, left, top, plot_w, plot_h = 1200, 680, 110, 75, 1010, 470
    maximum = max(max(x["taser_runtime"]["median"], x["uniform_runtime"]["median"]) for x in cases)*1.2
    p = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="600" y="35" text-anchor="middle" font-family="sans-serif" font-size="23" font-weight="bold">Stage 02 — Median Runtime (30 Paired Repetitions)</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#333"/>',
        '<text x="25" y="310" transform="rotate(-90 25 310)" text-anchor="middle" font-family="sans-serif" font-size="15">Median runtime (seconds)</text>',
    ]
    for tick in range(6):
        val = maximum*tick/5
        y = top+plot_h-val/maximum*plot_h
        p += [f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="#e5e5e5"/>',
              f'<text x="{left-10}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{val:.2f}</text>']
    group_w, bar_w = plot_w/len(cases), 42
    for i, x in enumerate(cases):
        center = left+group_w*(i+0.5)
        for offset, key, fill in [(-bar_w/2, "taser_runtime", "#176b87"), (bar_w/2, "uniform_runtime", "#d18b2c")]:
            val=x[key]["median"]; h=val/maximum*plot_h
            p.append(f'<rect x="{center+offset-bar_w/2:.1f}" y="{top+plot_h-h:.1f}" width="{bar_w}" height="{h:.1f}" fill="{fill}"/>')
        label=x["scene_id"].replace("glacier_peak_", "GP ")
        p.append(f'<text x="{center:.1f}" y="{top+plot_h+23}" text-anchor="middle" font-family="sans-serif" font-size="12">{label}</text>')
    p += [
        '<rect x="440" y="610" width="18" height="18" fill="#176b87"/><text x="466" y="624" font-family="sans-serif" font-size="14">TASER</text>',
        '<rect x="565" y="610" width="18" height="18" fill="#d18b2c"/><text x="591" y="624" font-family="sans-serif" font-size="14">Uniform midpoint reference</text>',
        '<text x="600" y="655" text-anchor="middle" font-family="sans-serif" font-size="11">GitHub-hosted runner; fixed real LiDAR meshes; runtime only.</text>',
        "</svg>",
    ]
    Path(path).write_text("\n".join(p), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ahn-dir", type=Path, required=True)
    parser.add_argument("--mountain-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--warmups", type=int, default=3)
    args = parser.parse_args()
    result = run_benchmark(args.ahn_dir, args.mountain_dir, args.output_dir, args.repeats, args.warmups)
    print(f"STAGE02 {'PASS' if result['passed'] else 'FAIL'}: {result['global']['total_paired_repetitions']} pairs; {result['global']['total_timed_calls']} calls", flush=True)


if __name__ == "__main__":
    main()
