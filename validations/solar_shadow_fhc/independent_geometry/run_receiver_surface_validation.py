"""Run receiver-plane shadow validation and persist machine-readable evidence."""
from __future__ import annotations
import csv, json, os, platform, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .receiver_surface_validation import run_receiver_validation

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"/"receiver_surfaces"


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=run_receiver_validation()
    errors=np.asarray([r["absolute_error"] for r in rows],dtype=float)
    summary={
      "schema_version":1,
      "scope":"synthetic direct-beam validation on idealized planar receiver surfaces; not field validation",
      "environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"commit":os.getenv("GITHUB_SHA"),"run_id":os.getenv("GITHUB_RUN_ID")},
      "method":{"independent_reference":"scalar two-sided Moller-Trumbore ray/triangle reference with midpoint quadrature","production":"Mahras panel sample points and vectorized OBJ mesh ray tracer","sun_azimuth_deg":180.0,"solar_altitudes_deg":[55.0,8.0]},
      "summary":{"scenario_count":len(rows),"mae":float(errors.mean()),"rmse":float(np.sqrt(np.mean(errors**2))),"max_absolute_error":float(errors.max()),"bias":float(np.mean([r["signed_error"] for r in rows]))},
      "scenarios":rows,
      "limitations":[
        "Ground, roof and wall are represented as finite idealized planar rectangles; real terrain and building surface roughness are not modeled.",
        "The PV receiver is an ideal planar module; cell layout, bypass diodes, electrical mismatch and row-to-row shading are not modeled.",
        "The sun is a point source and the outputs are binary direct-beam shadow fractions; penumbra, solar-disk radiance and diffuse-sky irradiance are not modeled.",
        "Only one synthetic closed convex OBJ box is used as the occluder.",
        "The independent reference uses finite midpoint quadrature; it is not an analytic exact-area solution.",
        "No surveyed field masks, measured irradiance, atmospheric refraction or moving-object measurements are included."
      ]
    }
    (OUT/"metrics.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (OUT/"comparison.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    labels=[r["receiver_type"]+"\n"+str(int(r["solar_altitude_deg"]))+"°" for r in rows]
    x=np.arange(len(rows)); width=0.38
    fig,ax=plt.subplots(figsize=(10,5))
    ax.bar(x-width/2,[r["reference_shadow_fraction"]*100 for r in rows],width,label="Independent reference")
    ax.bar(x+width/2,[r["mahras_shadow_fraction"]*100 for r in rows],width,label="Mahras")
    ax.set_xticks(x,labels);ax.set_ylabel("Direct-beam shadowed area fraction (%)")
    ax.set_title("Receiver-plane shadow comparison");ax.legend();ax.grid(axis="y",alpha=.25)
    fig.tight_layout();fig.savefig(OUT/"receiver_comparison.png",dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4))
    ax.bar(x,[r["absolute_error"]*100 for r in rows])
    ax.set_xticks(x,labels);ax.set_ylabel("Absolute difference (percentage points)")
    ax.set_title("Mahras vs independent receiver-plane reference")
    ax.grid(axis="y",alpha=.25);fig.tight_layout();fig.savefig(OUT/"absolute_error.png",dpi=160);plt.close(fig)
    lines=["# Receiver-surface shadow validation","","## Scope",summary["scope"],"",
      "The receiver geometries are idealized finite planes. Solar azimuth is 180°; solar altitudes are 55° (high sun) and 8° (low sun).",
      "The independent reference uses a scalar ray/triangle implementation and midpoint quadrature; production uses Mahras panel sampling and vectorized mesh tracing.","",
      "| Receiver | Solar altitude | Reference shade | Mahras shade | Absolute error |",
      "|---|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['receiver_type']} | {r['solar_altitude_deg']:.1f}° | {r['reference_shadow_fraction']:.3%} | {r['mahras_shadow_fraction']:.3%} | {100*r['absolute_error']:.3f} pp |")
    lines += ["",f"MAE: {100*summary['summary']['mae']:.3f} pp; RMSE: {100*summary['summary']['rmse']:.3f} pp; maximum absolute error: {100*summary['summary']['max_absolute_error']:.3f} pp.","","## Limitations"]+[f"- {x}" for x in summary["limitations"]]
    (OUT/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
