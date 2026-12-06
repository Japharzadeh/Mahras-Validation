"""Run area-weighted DEM sensitivity benchmarks."""
from __future__ import annotations
import csv,json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from .dem_sensitivity import run_resolution_sensitivity,run_vertical_error_sensitivity
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"/"dem_sensitivity"

def write_csv(path,rows):
 with path.open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 resolution=run_resolution_sensitivity(); vertical=run_vertical_error_sensitivity()
 summary={"schema_version":2,"scope":"synthetic DEM sensitivity analysis; not empirical DEM accuracy validation",
  "area_integration":{"method":"tensor-product trapezoidal quadrature over DEM nodal shadow masks",
   "domain_area_formula":"(rows-1)*dy*(columns-1)*dx",
   "weights":"half weight on boundary nodes along each axis; quarter weight at corners",
   "interpretation":"area-weighted nodal estimate; not exact sub-cell shadow-boundary clipping"},
  "solar":{"altitude_deg":18.0,"azimuth_deg":135.0},
  "resolution_cases":resolution,"vertical_error_cases":vertical,
  "vertical_error_model":"zero-mean spatially correlated smooth perturbation, unit RMS scaled to listed amplitude",
  "limitations":["Analytic synthetic terrain only; no surveyed ground truth.",
   "Vertical error field is controlled sensitivity, not a measured Copernicus/SRTM error distribution.",
   "Resolution cases resample the same analytic surface; interpolation and georeferencing errors are not modeled.",
   "Area fractions are trapezoidal area-weighted nodal estimates; shadow boundaries are not clipped within each DEM triangle.",
   "Results depend on finite domain boundaries and specified solar geometry.",
   "No absolute positional or vertical accuracy claim is made for any DEM product."]}
 (OUT/"metrics.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
 write_csv(OUT/"resolution_sensitivity.csv",resolution); write_csv(OUT/"vertical_error_sensitivity.csv",vertical)
 fig,ax=plt.subplots(figsize=(7,4))
 ax.plot([r["spacing_m"] for r in resolution],[100*r["reference_shadow_fraction"] for r in resolution],marker="o",label="Independent reference")
 ax.plot([r["spacing_m"] for r in resolution],[100*r["production_shadow_fraction"] for r in resolution],marker="s",label="Mahras")
 ax.set_xlabel("DEM grid spacing (m)"); ax.set_ylabel("Area-weighted shadow fraction (%)")
 ax.set_title("DEM resolution sensitivity"); ax.legend(); ax.grid(True,alpha=.25)
 fig.tight_layout(); fig.savefig(OUT/"resolution_sensitivity.png",dpi=160); plt.close(fig)
 levels=sorted({r["vertical_error_rms_m"] for r in vertical})
 mr=[100*np.mean([r["reference_changed_fraction"] for r in vertical if r["vertical_error_rms_m"]==v]) for v in levels]
 mp=[100*np.mean([r["production_changed_fraction"] for r in vertical if r["vertical_error_rms_m"]==v]) for v in levels]
 fig,ax=plt.subplots(figsize=(7,4)); ax.plot(levels,mr,marker="o",label="Independent reference")
 ax.plot(levels,mp,marker="s",label="Mahras")
 ax.set_xlabel("Vertical error RMS (m)"); ax.set_ylabel("Area-weighted changed-mask fraction (%)")
 ax.set_title("Sensitivity to spatially correlated DEM elevation error"); ax.legend(); ax.grid(True,alpha=.25)
 fig.tight_layout(); fig.savefig(OUT/"vertical_error_sensitivity.png",dpi=160); plt.close(fig)
 lines=["# DEM resolution and vertical-error sensitivity","","## Scope",summary["scope"],"",
  "Solar altitude: 18°; azimuth: 135°. The same analytic terrain is sampled at multiple grid spacings.","",
  "Area integration uses tensor-product trapezoidal quadrature. Weights sum to the 160 m × 160 m domain area.",
  "These are area-weighted nodal estimates, not exact sub-cell shadow-boundary clipping.","",
  "## Resolution sensitivity","","| Grid spacing | Grid | Domain area | Reference shade | Mahras shade | Agreement | Ref. Δ vs finest |",
  "|---:|---:|---:|---:|---:|---:|---:|"]
 for r in resolution:
  lines.append(f"| {r['spacing_m']:.1f} m | {r['rows']}×{r['columns']} | {r['domain_area_m2']:.0f} m² | {r['reference_shadow_fraction']:.3%} | {r['production_shadow_fraction']:.3%} | {r['agreement']:.3%} | {r['reference_fraction_delta_vs_finest_pp']:+.3f} pp |")
 lines+=["","## Vertical-error sensitivity","","Each amplitude is the RMS magnitude of a smooth, zero-mean spatially correlated perturbation. Three deterministic seeds are used per amplitude.","",
  "| Error RMS | Mean ref. changed area | Mean Mahras changed area | Mean area agreement |","|---:|---:|---:|---:|"]
 for v in sorted({r["vertical_error_rms_m"] for r in vertical}):
  sub=[r for r in vertical if r["vertical_error_rms_m"]==v]
  lines.append(f"| {v:.2f} m | {100*np.mean([x['reference_changed_fraction'] for x in sub]):.3f}% | {100*np.mean([x['production_changed_fraction'] for x in sub]):.3f}% | {100*np.mean([x['agreement'] for x in sub]):.3f}% |")
 lines+=["","## Limitations"]+[f"- {x}" for x in summary["limitations"]]
 (OUT/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
 print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
