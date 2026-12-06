import csv, json, math, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

root=Path(sys.argv[1]); out=Path(sys.argv[2]); base=root/"taser-stage03-results"
checks=[]; failures=[]
def ck(n, ok, d):
    checks.append((n,bool(ok),str(d)))
    if not ok: failures.append(n+": "+str(d))
def rows(name):
    p=base/name
    if not p.exists(): ck("file "+name,False,"missing"); return []
    with p.open(newline="",encoding="utf-8-sig") as f:
        rd=csv.DictReader(f); a=list(rd)
        ck("file "+name,bool(rd.fieldnames) and bool(a),f"rows={len(a)} cols={rd.fieldnames}")
        return a
def n(r,k):
    x=float(r[k])
    if not math.isfinite(x): raise ValueError(k+" nonfinite")
    return x
def near(a,b): return math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-9)

try: m=json.loads((base/"stage03_summary.json").read_text())
except Exception as e: m={}; ck("summary JSON",False,repr(e))
mr=rows("stage03_method_summary.csv"); ar=rows("stage03_ablation_summary.csv")
br=rows("stage03_budget_comparison.csv"); dr=rows("stage03_deterministic_method_measurements.csv")
mc=rows("stage03_monte_carlo_seed_measurements.csv")
cases=m.get("cases",[]); scenes=[str(x.get("scene_id","")) for x in cases]
refs={str(x["scene_id"]):float(x["dense_reference_fraction"]) for x in cases}
ck("six unique LiDAR cases",len(cases)==6 and len(set(scenes))==6,f"count={len(cases)}")
d=[float(x.get("stage02_reference_reproduction_delta",float("inf"))) for x in cases]
ck("Stage02 reference reproduced",len(d)==6 and all(x<=1e-12 for x in d),f"max_delta={max(d) if d else 'none'}")
ck("benchmark acceptance flag",m.get("acceptance",{}).get("passed") is True,str(m.get("acceptance",{})))

weights={"TASER_BDI_current_default":[.25,.25,.25,.25],"TASER_B_only":[0,1,0,0],
"TASER_D_only":[0,0,1,0],"TASER_I_only":[0,0,0,1],"TASER_B_plus_D":[0,.5,.5,0],
"TASER_B_plus_I":[0,.5,0,.5],"TASER_D_plus_I":[0,0,.5,.5]}
counts=Counter((r.get("scene_id"),r.get("method")) for r in ar)
ck("42 ablation rows",len(ar)==42 and set(r.get("method") for r in ar)==set(weights)
   and all(counts[(s,w)]==1 for s in scenes for w in weights),f"rows={len(ar)}")
bad=[]
for r in ar:
    try:
        got=json.loads(r["score_weights_U_B_D_I"])
        if len(got)!=4 or any(not near(a,b) for a,b in zip(got,weights[r["method"]])): bad.append(r.get("method"))
    except Exception as e: bad.append(str(e))
ck("ablation weights",not bad,str(bad[:8]))

groups=defaultdict(list); seen=set(); mc_bad=[]; mc_count=Counter()
for r in mc:
    try:
        s=str(r["scene_id"]); b=int(r["budget"]); seed=int(r["seed"]); key=(s,b,seed)
        if key in seen: mc_bad.append("duplicate "+str(key))
        seen.add(key); mc_count[(s,b)]+=1
        est=n(r,"shadow_fraction"); err=n(r,"absolute_error_to_dense_reference")
        if int(r["rays_cast"])!=b or n(r,"runtime_seconds")<=0 or not 0<=est<=1: mc_bad.append("bad sample "+str(key))
        if s not in refs or not near(err,abs(est-refs[s])): mc_bad.append("error mismatch "+str(key))
        groups[(s,b)].append(est)
    except Exception as e: mc_bad.append(repr(e))
pairs={(s,b) for s in scenes for b in (256,1024,4096,16384)}
ck("720 Monte Carlo records / 30 seeds per group",len(mc)==720 and set(mc_count)==pairs and all(mc_count[x]==30 for x in pairs),f"rows={len(mc)} groups={len(mc_count)} sizes={set(mc_count.values())}")
ck("Monte Carlo raw integrity",not mc_bad,str(mc_bad[:10]))

ms=[r for r in br if r.get("method")=="MonteCarlo"]; ms_bad=[]
for r in ms:
    try:
        s=str(r["scene_id"]); b=int(r.get("requested_budget") or r.get("budget")); vals=groups[(s,b)]
        e=[x-refs[s] for x in vals]; mae=statistics.mean(abs(x) for x in e); rmse=math.sqrt(statistics.mean(x*x for x in e))
        if len(vals)!=30 or not near(n(r,"mae"),mae) or not near(n(r,"rmse"),rmse): ms_bad.append(s+"/"+str(b))
        if int(r.get("seed_count",0))!=30: ms_bad.append("seed count "+s+"/"+str(b))
    except Exception as e: ms_bad.append(repr(e))
ck("recomputed MC MAE/RMSE",len(ms)==24 and not ms_bad,f"summary_rows={len(ms)} errors={ms_bad[:10]}")

det=[r for r in dr if r.get("method_kind")!="SEEDED_RANDOM_SAMPLE"]; dg=defaultdict(list); db=[]
for r in det: dg[(str(r.get("scene_id")),str(r.get("method")))].append(r)
for key,rs in dg.items():
    try:
        if len(rs)!=20: db.append(str(key)+" count "+str(len(rs))); continue
        sig=[(n(x,"shadow_fraction"),int(x["rays_cast"]),x.get("status"),x.get("estimated_absolute_error","")) for x in rs]
        if any(x!=sig[0] for x in sig[1:]): db.append(str(key)+" non-repeatable")
        if any(n(x,"runtime_seconds")<=0 for x in rs): db.append(str(key)+" bad runtime")
    except Exception as e: db.append(repr(e))
ck("78 deterministic method-case groups x 20 repeats",len(dg)==78 and not db,f"groups={len(dg)} rows={len(det)} issues={db[:10]}")
ck("78 method summary rows",len(mr)==78,str(len(mr)))
ck("48 budget rows",len(br)==48,str(len(br)))

schemas={
"stage03_method_summary.csv":(mr,{"scene_id","method","method_kind","repetitions","status","rays_cast","absolute_error_to_dense_reference","repeatability_pass"}),
"stage03_ablation_summary.csv":(ar,{"scene_id","method","score_weights_U_B_D_I","active_indicators","converged"}),
"stage03_budget_comparison.csv":(br,{"scene_id","method","requested_budget","actual_rays","status"}),
"stage03_deterministic_method_measurements.csv":(dr,{"scene_id","method","method_kind","repetition","runtime_seconds","shadow_fraction","rays_cast"}),
"stage03_monte_carlo_seed_measurements.csv":(mc,{"scene_id","budget","seed","replicate","shadow_fraction","absolute_error_to_dense_reference","rays_cast","runtime_seconds"})}
for fn,(rs,need) in schemas.items():
    p=base/fn
    if p.exists():
        with p.open(newline="",encoding="utf-8-sig") as f: head=set(next(csv.reader(f),[]))
        ck("schema "+fn,need<=head,str(sorted(need-head)))

# Summarize measured accuracy, convergence, ray use, and runtime from the raw artifact.
import ast
def median_runtime(row):
    try:
        return float(ast.literal_eval(row.get("runtime", "{}")).get("median", float("nan")))
    except Exception:
        return float("nan")
metric_lines=[]
for method in sorted(set(str(r.get("method")) for r in mr)):
    subset=[r for r in mr if str(r.get("method"))==method]
    errs=[float(r["absolute_error_to_dense_reference"]) for r in subset]
    rays=[float(r["rays_cast"]) for r in subset]
    times=[median_runtime(r) for r in subset]
    adaptive=method.startswith("TASER_") or method=="GeometryAwareAdaptiveQuadtree"
    conv=sum(str(r.get("status"))=="CONVERGED" for r in subset) if adaptive else None
    line=(f"{method}: n={len(subset)}, mean_abs_error={statistics.mean(errs):.8g}, "
          f"max_abs_error={max(errs):.8g}, mean_rays={statistics.mean(rays):.1f}, "
          f"mean_case_median_runtime_s={statistics.mean(times):.6g}")
    if adaptive:
        line+=f", converged={conv}/6"
    metric_lines.append(line)
mc_metric_lines=[]
for budget in (256,1024,4096,16384):
    subset=[r for r in ms if int(r.get("requested_budget") or r.get("budget"))==budget]
    if subset:
        mc_metric_lines.append(
            f"MonteCarlo budget={budget}: mean_case_MAE={statistics.mean(float(r['mae']) for r in subset):.8g}, "
            f"mean_case_RMSE={statistics.mean(float(r['rmse']) for r in subset):.8g}"
        )

warnings=[
"Dense uniform reference uses the same DSM-derived mesh and ray model; it is not physical ground truth.",
"Six fixed cases do not support population-wide generalization.",
"Quadtree is an in-house comparator sharing projected-geometry helpers, not an external state-of-the-art baseline.",
"U_C is identically zero/unimplemented; this is B/D/I ablation, not full U/B/D/I ablation.",
"I_C is a supplied normalized scalar, not physical QoI sensitivity; B_C/D_C are proxies, not guaranteed error bounds.",
"No synchronized field-shadow, irradiance, electrical-power, or energy-yield validation is present.",
"Runtime is GitHub-runner-specific; triangle-test counts, BVH node visits, and peak RSS are not instrumented.",
"The benchmark pass gate checks coverage, repeatability, reference reproduction and failures; it does not require adaptive convergence or a maximum-error bound.",
"Monte Carlo seed intervals are conditional on fixed geometries, not independent site-level uncertainty."
]
ok=all(x[1] for x in checks)
lines=["# TASER Stage 03 — Independent Artifact Audit","", "**Automated integrity verdict: "+("PASS" if ok else "FAIL")+"**","",
"Source run: 47162466917","Commit: "+str(m.get("commit_sha","unknown")),"Branch: "+str(m.get("branch","unknown")),
f"Cases: {len(cases)}; method summaries: {len(mr)}; ablations: {len(ar)}; budget rows: {len(br)}; deterministic rows: {len(det)}; MC rows: {len(mc)}","",
"| Check | Result | Detail |","|---|---|---|"]
for name,passed,detail in checks: lines.append("| "+name+" | "+("PASS" if passed else "FAIL")+" | "+detail.replace("|","/")+" |")
lines+=["","## Observed method metrics",""]+["- "+x for x in metric_lines]+[""]+["- "+x for x in mc_metric_lines]+["","## Scientific limitations",""]+["- "+x for x in warnings]+["","## Failed checks",""]+(["- "+x for x in failures] if failures else ["- None in automated integrity/recalculation checks."])
lines+=["","## Decision","",("Artifact passed structural and numerical recalculation checks. This is not field validation or complete scientific sign-off; adaptive convergence and error-threshold behavior still need explicit interpretation." if ok else "Do not sign off Stage 03. Correct failures, regenerate artifact, and rerun audit."),""]

out.write_text("\n".join(lines),encoding="utf-8")
print("AUDIT "+("PASS" if ok else "FAIL"))
for name,passed,detail in checks: print(("PASS " if passed else "FAIL ")+name+": "+detail)
print("OBSERVED METHOD METRICS")
for line in metric_lines: print(line)
print("MONTE CARLO BUDGET METRICS")
for line in mc_metric_lines: print(line)
sys.exit(0 if ok else 1)

# Audit workflow trigger revision: token interpolation fixed in workflow.
