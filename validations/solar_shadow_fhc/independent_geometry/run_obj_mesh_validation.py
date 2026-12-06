import csv, json, os, platform, sys, time
from pathlib import Path
import numpy as np
from solar.obstacle_shadow_geometry import build_obj_obstacle_triangles, panel_sample_points, panel_shadow_fraction
from validations.solar_shadow_fhc.independent_geometry.obj_mesh_reference import mesh_shadow_fraction

OBJ = """v -0.5 -0.5 0
v 0.5 -0.5 0
v 0.5 0.5 0
v -0.5 0.5 0
v -0.5 -0.5 1
v 0.5 -0.5 1
v 0.5 0.5 1
v -0.5 0.5 1
f 1 4 3 2
f 5 6 7 8
f 1 2 6 5
f 2 3 7 6
f 3 4 8 7
f 4 1 5 8
"""
PANEL = {"id":"receiver","x":0.0,"y":0.0,"z":5.0,"width_m":2.0,"depth_m":2.0,"tilt":0.0,"azimuth":180.0}
CASES = (("axis_aligned_box",0.0,0.0,3.0,0.8,0.8,30.0),
         ("rotated_thin_box",37.0,1.0,3.0,0.8,0.4,30.0),
         ("short_near_grazing",15.0,0.0,2.0,0.8,0.8,12.0),
         ("high_oblique_sun",0.0,0.0,3.0,0.8,0.8,55.0))


def main():
    out = Path(sys.argv[1]) if len(sys.argv)>1 else Path("validations/solar_shadow_fhc/independent_geometry/results/obj_mesh")
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name,rotation,x,height,width,depth,elevation in CASES:
        triangles=build_obj_obstacle_triangles(OBJ,width_m=width,depth_m=depth,height_m=height,
            x=x,y=3.0,base_z=5.0,ground_z=5.0,rotation_deg=rotation)
        if triangles is None: raise RuntimeError(f"OBJ conversion failed: {name}")
        bounds=(float(triangles[:,:,0].min()),float(triangles[:,:,1].min()),float(triangles[:,:,2].min()),
                float(triangles[:,:,0].max()),float(triangles[:,:,1].max()),float(triangles[:,:,2].max()))
        obstacle={"id":name,"mesh_triangles":triangles,"mesh_bounds":bounds}
        start=time.perf_counter(); reference=mesh_shadow_fraction(PANEL,triangles,0,elevation,151); ref_time=time.perf_counter()-start
        start=time.perf_counter(); samples=panel_sample_points(PANEL,31)
        production=float(panel_shadow_fraction(PANEL,[obstacle],0,elevation,samples=samples)); prod_time=time.perf_counter()-start
        rows.append({"scenario":name,"rotation_deg":rotation,"sun_azimuth_deg":0.0,"sun_elevation_deg":elevation,
            "triangle_count":int(len(triangles)),"reference_grid":151,"production_grid":31,
            "reference_fraction":reference,"mahras_fraction":production,"signed_error":production-reference,
            "absolute_error":abs(production-reference),"reference_runtime_seconds":ref_time,
            "production_runtime_seconds":prod_time})
    errors=np.asarray([r["absolute_error"] for r in rows],float)
    metrics={"schema_version":"1.0","reference":"independent scalar two-sided Moller-Trumbore ray/triangle; 151x151 midpoint quadrature",
        "production":"Mahras OBJ transform, panel sampling and vectorized mesh tracer","units":"metres; local east/north/up",
        "environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,
            "commit":os.getenv("GITHUB_SHA"),"run_id":os.getenv("GITHUB_RUN_ID")},
        "summary":{"scenario_count":len(rows),"mae":float(errors.mean()),"rmse":float(np.sqrt(np.mean(errors**2))),
            "max_absolute_error":float(errors.max()),"bias":float(np.mean([r["signed_error"] for r in rows]))},
        "scenarios":rows,"limitations":["Synthetic closed convex box meshes only; no arbitrary production OBJ corpus.",
            "Reference uses finite midpoint quadrature, not an analytic exact mesh-area solution.",
            "Coplanar rays are non-intersections; edge and vertex hits are included within tolerance.",
            "Self-intersecting or non-manifold topology is not repaired or certified.",
            "No diffuse sky, DEM uncertainty, refraction, moving objects or surveyed ground truth."]}
    (out/"metrics.json").write_text(json.dumps(metrics,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (out/"comparison.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=["# Independent OBJ mesh shadow validation","","| Scenario | Triangles | Independent fraction | Mahras fraction | Absolute error |",
        "|---|---:|---:|---:|---:|"]
    for r in rows: lines.append(f"| {r['scenario']} | {r['triangle_count']} | {r['reference_fraction']:.6f} | {r['mahras_fraction']:.6f} | {r['absolute_error']:.6f} |")
    lines += ["",f"MAE: {metrics['summary']['mae']:.6f}; RMSE: {metrics['summary']['rmse']:.6f}; maximum absolute error: {metrics['summary']['max_absolute_error']:.6f}.",
        "","This is a synthetic numerical cross-check, not measured field accuracy.",
        "","Limitations: convex closed test boxes only; finite-grid reference; no arbitrary topology repair, manifold certification, diffuse sky, DEM uncertainty, moving geometry, or field ground truth."]
    (out/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig,ax=plt.subplots(figsize=(8,5));ax.bar([r["scenario"] for r in rows],[r["absolute_error"] for r in rows])
        ax.set_ylabel("Absolute shaded-fraction difference");ax.set_title("Mahras OBJ mesh tracer vs independent ray reference")
        ax.tick_params(axis="x",rotation=20);fig.tight_layout();fig.savefig(out/"comparison.png",dpi=160);plt.close(fig)
    except ImportError: pass


if __name__=="__main__": main()
