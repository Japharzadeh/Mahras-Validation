import csv,json,os,platform,sys,time
from pathlib import Path
import numpy as np,shapely
from solar.obstacle_shadow_geometry import panel_sample_points,panel_shadow_fraction
from validations.solar_shadow_fhc.independent_geometry.multi_obstacle import multi_box_shadow_fraction
GRIDS=(5,7,9,11,13,17,21,31)
P={"id":"receiver","x":0.,"y":0.,"z":5.,"width_m":2.,"depth_m":2.,"tilt":0.,"azimuth":180.}
def B(i,x,y=3.,w=.8,d=.8,h=3.,r=0.):return {"id":i,"x":x,"y":y,"z":5.,"width_m":w,"depth_m":d,"height_m":h,"rotation_deg":r}
CASES=(("overlap_pair",[B("a",-.15),B("b",.25)],0.,30.),("three_way_overlap",[B("a",-.45,.2,.9,.7,2.2),B("b",.15,.2,.9,.7,3.8,25),B("c",.55,.3,.8,.6,1.4,-20)],20.,32.),("disjoint_pair",[B("a",-.65,w=.35),B("b",.65,w=.35)],0.,30.),("contained_pair",[B("outer",0,w=1.2,d=.9),B("inner",0,w=.3,d=.3,h=1.2)],0.,30.),("rotated_height_mix",[B("a",-.3,w=1.1,d=.35,h=1.2,r=35),B("b",.35,w=.8,d=.5,h=4.5,r=-20)],25.,32.),("behind_and_front",[B("back",0,y=-3),B("front",.2,y=3)],0.,30.))
def main():
 out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("validations/solar_shadow_fhc/independent_geometry/results/multi_obstacle");out.mkdir(parents=True,exist_ok=True);rows=[];summaries=[]
 for name,obs,az,el in CASES:
  t=time.perf_counter();ref=multi_box_shadow_fraction(P,obs,az,el);rt=time.perf_counter()-t;vals=[]
  for n in GRIDS:
   samples=panel_sample_points(P,n);t=time.perf_counter();v=float(panel_shadow_fraction(P,obs,az,el,samples=samples));dt=time.perf_counter()-t;vals.append(v)
   rows.append({"case":name,"obstacle_count":len(obs),"azimuth_deg":az,"elevation_deg":el,"grid":n,"samples":n*n,"reference_fraction":ref,"mahras_fraction":v,"absolute_error":abs(v-ref),"signed_error":v-ref,"runtime_seconds":dt})
  err=np.asarray(vals)-ref;ab=np.abs(err)
  summaries.append({"case":name,"obstacle_count":len(obs),"reference_fraction":ref,"reference_runtime_seconds":rt,"mae":float(ab.mean()),"rmse":float(np.sqrt(np.mean(err**2))),"bias":float(err.mean()),"max_absolute_error":float(ab.max()),"mean_relative_error":float(np.mean(ab/abs(ref))) if abs(ref)>1e-12 else None,"finest_grid_fraction":vals[-1],"finest_grid_absolute_error":float(ab[-1])})
 with (out/"convergence.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 data={"schema_version":"1.0","reference":"independent convex-box projection plus Shapely/GEOS planar unary_union; polygons clipped to receiver before union","production":"Mahras panel_sample_points and panel_shadow_fraction","grid_sizes":list(GRIDS),"units":"metres; local east/north/up","environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"shapely":shapely.__version__,"geos":shapely.geos_version_string,"commit":os.getenv("GITHUB_SHA"),"run_id":os.getenv("GITHUB_RUN_ID")},"cases":summaries,"limitations":["Synthetic planar receiver and convex vertical rectangular-prism obstacles only.","Direct-beam shadow union only; no diffuse sky, terrain DEM, arbitrary OBJ, field-survey truth, refraction or penumbra.","GEOS performs robust planar overlay; this is a computational-geometry reference, not a symbolic closed-form union.","Sampling error remains resolution-dependent; no claim of field accuracy."]}
 (out/"metrics.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
 lines=["# Multi-obstacle independent geometric reference","","Each obstacle is independently projected onto the receiver plane; projected polygons are clipped to the receiver and unioned so overlap is counted once.","","| Case | Obstacles | Reference | Mahras 31x31 | Absolute error |","|---|---:|---:|---:|---:|"]
 for s in summaries:lines.append(f"| {s['case']} | {s['obstacle_count']} | {s['reference_fraction']:.8f} | {s['finest_grid_fraction']:.8f} | {s['finest_grid_absolute_error']:.8f} |")
 lines += ["","Grid resolutions: "+str(list(GRIDS))+". Full metrics and runtimes are in convergence.csv.","","## Limitations"]+["- "+x for x in data["limitations"]]
 (out/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
 try:
  import matplotlib;matplotlib.use("Agg");import matplotlib.pyplot as plt
  fig,ax=plt.subplots(figsize=(8,5))
  for name,*_ in CASES:
   q=[r for r in rows if r["case"]==name];ax.plot([r["grid"] for r in q],[r["absolute_error"] for r in q],marker="o",label=name)
  ax.set_xlabel("Grid samples per panel axis");ax.set_ylabel("Absolute shaded-fraction error");ax.legend();ax.grid(True,alpha=.3);fig.tight_layout();fig.savefig(out/"convergence.png",dpi=160);plt.close(fig)
 except ImportError:pass
if __name__=="__main__":main()
