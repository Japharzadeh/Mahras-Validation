import csv,json,os,platform,sys,time
from pathlib import Path
import numpy as np
from solar.obstacle_shadow_geometry import panel_sample_points,panel_shadow_fraction
from validations.solar_shadow_fhc.independent_geometry.reference import box_shadow_fraction

GRIDS=(5,7,9,11,13,17,21,31)
P={"id":"receiver","x":0.,"y":0.,"z":5.,"width_m":2.,"depth_m":2.,"tilt":0.,"azimuth":180.}
CASES=(
("partial_strip",{"id":"a","x":0.,"y":3.,"z":5.,"width_m":.8,"depth_m":.8,"height_m":3.},0.,30.),
("behind_receiver",{"id":"b","x":0.,"y":-3.,"z":5.,"width_m":.8,"depth_m":.8,"height_m":3.},0.,30.),
("full_cover",{"id":"c","x":0.,"y":3.,"z":5.,"width_m":5.,"depth_m":.8,"height_m":3.},0.,30.),
("rotated_wall",{"id":"d","x":0.,"y":3.,"z":5.,"width_m":4.,"depth_m":.4,"height_m":4.,"rotation_deg":90.},0.,25.),
("oblique_sun",{"id":"e","x":1.,"y":2.5,"z":5.,"width_m":1.2,"depth_m":.5,"height_m":2.5,"rotation_deg":25.},35.,28.))
def main():
 out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("validations/solar_shadow_fhc/independent_geometry/results/latest");out.mkdir(parents=True,exist_ok=True)
 rows=[];summaries=[]
 for name,o,az,el in CASES:
  t=time.perf_counter();ref=box_shadow_fraction(P,o,az,el);rt=time.perf_counter()-t;vals=[]
  for n in GRIDS:
   samples=panel_sample_points(P,n);t=time.perf_counter();val=float(panel_shadow_fraction(P,[o],az,el,samples=samples));dt=time.perf_counter()-t;vals.append(val)
   rows.append({"case":name,"azimuth_deg":az,"elevation_deg":el,"grid":n,"samples":n*n,"reference_fraction":ref,"mahras_fraction":val,"absolute_error":abs(val-ref),"signed_error":val-ref,"runtime_seconds":dt})
  err=np.asarray(vals)-ref;ab=np.abs(err)
  summaries.append({"case":name,"reference_fraction":ref,"reference_runtime_seconds":rt,"mae":float(ab.mean()),"rmse":float(np.sqrt(np.mean(err**2))),"bias":float(err.mean()),"max_absolute_error":float(ab.max()),"mean_relative_error":float(np.mean(ab/abs(ref))) if abs(ref)>1e-12 else None,"finest_grid_fraction":vals[-1],"finest_grid_absolute_error":float(ab[-1])})
 with (out/"convergence.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 data={"schema_version":"1.0","reference":"independent convex-box projection, convex hull and Sutherland-Hodgman clipping","secondary_reference":"independent Moller-Trumbore ray-triangle routine; unit tested","production":"Mahras panel_sample_points and panel_shadow_fraction","grid_sizes":list(GRIDS),"units":"metres; local east/north/up","environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"commit":os.getenv("GITHUB_SHA"),"run_id":os.getenv("GITHUB_RUN_ID")},"cases":summaries,"limitations":["Reference is exact only for one planar rectangular receiver and one convex vertical rectangular prism per synthetic case.","Not surveyed field ground truth; does not validate DEM, arbitrary OBJ, overlapping obstacles, diffuse sky, or turbine motion.","Relative error is null for zero reference."]}
 (out/"metrics.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
 lines=["# Independent geometric reference","", "| Case | Reference | Mahras 31x31 | Absolute error |","|---|---:|---:|---:|"]
 for s in summaries:lines.append(f"| {s['case']} | {s['reference_fraction']:.8f} | {s['finest_grid_fraction']:.8f} | {s['finest_grid_absolute_error']:.8f} |")
 lines += ["","Grid resolutions: "+str(list(GRIDS))+". See convergence.csv for per-grid metrics and runtimes.","","The analytical implementation uses sunward half-space clipping, parallel projection, a convex hull and Sutherland-Hodgman clipping. It imports no Mahras geometry functions. Metrics are computed against this independent reference, not between repeated production runs.","","Limitations: synthetic convex-prism reference only; not field-survey validation; arbitrary OBJ, DEM, obstacle unions, diffuse-sky obstruction and rotating turbines are outside this benchmark."]
 (out/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
 try:
  import matplotlib
  matplotlib.use("Agg")
  import matplotlib.pyplot as plt
  fig,ax=plt.subplots(figsize=(8,5))
  for name,*_ in CASES:
   q=[r for r in rows if r["case"]==name];ax.plot([r["grid"] for r in q],[r["absolute_error"] for r in q],marker="o",label=name)
  ax.set_xlabel("Grid samples per panel axis");ax.set_ylabel("Absolute shaded-fraction error");ax.legend();ax.grid(True,alpha=.3);fig.tight_layout();fig.savefig(out/"convergence.png",dpi=160);plt.close(fig)
 except ImportError:pass
if __name__=="__main__":main()
