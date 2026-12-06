"""Synthetic DEM terrain-shadow comparison and resolution sensitivity report."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .dem_terrain_reference import dem_mesh_shadow_mask, production_shadow_mask, production_search_limit_m
from .dem_sensitivity import trapezoidal_node_weights, weighted_fraction

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "dem_terrain"


def terrain_cases():
    cases = {}
    n = 25
    y, x = np.mgrid[0:n, 0:n]
    ridge = np.zeros((n, n), dtype=float)
    ridge[13, 5:20] = 24.0
    cases["linear_ridge"] = (ridge, 10.0, 10.0, 20.0, 180.0)

    hill = 16.0 * np.exp(-(((x - 12) / 3.0) ** 2 + ((y - 12) / 5.0) ** 2))
    cases["gaussian_hill"] = (hill, 10.0, 10.0, 18.0, 90.0)

    rotated = np.zeros((n, n), dtype=float)
    for r in range(n):
        for c in range(n):
            if abs((c - 12) * 0.6 + (r - 12) * 0.8) < 1.0:
                rotated[r, c] = 20.0
    cases["diagonal_ridge"] = (rotated, 10.0, 15.0, 25.0, 135.0)
    return cases


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, summary = [], {"schema_version": 1, "scope": "synthetic triangulated DEM terrain; not field validation", "cases": []}
    for name, (dem, dx, dy, altitude, azimuth) in terrain_cases().items():
        ref = dem_mesh_shadow_mask(dem, dx, dy, altitude, azimuth, max_distance_m=production_search_limit_m(dx, dy))
        prod = production_shadow_mask(dem, dx, dy, altitude, azimuth)
        weights = trapezoidal_node_weights(dem.shape, dx, dy)
        domain_area = float(weights.sum())
        tp_mask = ref & prod
        fp_mask = ~ref & prod
        fn_mask = ref & ~prod
        tn_mask = ~ref & ~prod
        tp_area = float(weights[tp_mask].sum())
        fp_area = float(weights[fp_mask].sum())
        fn_area = float(weights[fn_mask].sum())
        tn_area = float(weights[tn_mask].sum())
        disagreement = float(weights[np.logical_xor(ref, prod)].sum() / domain_area)
        record = {"scenario": name, "rows": int(dem.shape[0]), "columns": int(dem.shape[1]),
                  "dx_m": dx, "dy_m": dy, "domain_area_m2": domain_area,
                  "solar_altitude_deg": altitude, "solar_azimuth_deg": azimuth,
                  "reference_shadow_fraction": weighted_fraction(ref, weights),
                  "production_shadow_fraction": weighted_fraction(prod, weights),
                  "reference_node_fraction_unweighted": float(ref.mean()),
                  "production_node_fraction_unweighted": float(prod.mean()),
                  "reference_shadow_area_m2": float(weights[ref].sum()),
                  "production_shadow_area_m2": float(weights[prod].sum()),
                  "agreement": 1.0-disagreement, "disagreement_fraction": disagreement,
                  "tp_area_m2": tp_area, "fp_area_m2": fp_area,
                  "fn_area_m2": fn_area, "tn_area_m2": tn_area,
                  "tp_nodes": int(tp_mask.sum()), "fp_nodes": int(fp_mask.sum()),
                  "fn_nodes": int(fn_mask.sum()), "tn_nodes": int(tn_mask.sum())}
        summary["cases"].append(record)
        rows.append(record)
        fig, ax = plt.subplots(1, 3, figsize=(12, 4))
        ax[0].imshow(dem); ax[0].set_title("DEM elevation (m)")
        ax[1].imshow(ref); ax[1].set_title("Independent mesh reference")
        ax[2].imshow(prod); ax[2].set_title("Mahras production")
        for axis in ax: axis.set_axis_off()
        fig.suptitle(name)
        fig.tight_layout()
        fig.savefig(OUT / f"{name}.png", dpi=160)
        plt.close(fig)

    summary["mean_disagreement_fraction"] = float(np.mean([x["disagreement_fraction"] for x in rows]))
    summary["limitations"] = [
        "Synthetic DEMs only; no surveyed terrain or independently measured shadow masks.",
        "Reference triangulates each raster cell with a fixed diagonal and uses scalar ray-triangle tests.",
        "Finite DEM boundaries truncate terrain horizons; no curvature/refraction or atmospheric effects.",
        "The production method samples along grid directions at cell-scale intervals and is not expected to match continuous mesh intersections exactly.",
        "No assessment of Copernicus vertical accuracy, geolocation error, vegetation/buildings, or native-resolution resampling bias."
    ]
    (OUT / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (OUT / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    lines = ["# Independent DEM terrain-shadow validation", "",
             "## Scope", summary["scope"], "",
             "This is a numerical cross-check on synthetic terrain, not empirical validation.", "",
             "All fractions and agreement values below are area-weighted nodal estimates using tensor-product trapezoidal quadrature.", "",
             "| Scenario | Domain area | Reference shade | Mahras shade | Agreement | Disagreement |",
             "|---:|---:|---:|---:|---:|---:|"]
    for x in rows:
        lines.append(f"| {x['scenario']} | {x['domain_area_m2']:.0f} m² | {x['reference_shadow_fraction']:.3%} | {x['production_shadow_fraction']:.3%} | {x['agreement']:.3%} | {x['disagreement_fraction']:.3%} |")
    lines += ["", f"Mean disagreement: {summary['mean_disagreement_fraction']:.3%}", "", "## Limitations"]
    lines += [f"- {item}" for item in summary["limitations"]]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
