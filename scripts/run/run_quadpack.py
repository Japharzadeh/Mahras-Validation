#!/usr/bin/env python3
"""Numerical reference suite using SciPy's QUADPACK-backed integrate.quad.
This validates quadrature behavior against analytic references; it does not call private Mahras/TASER code.
"""
from __future__ import annotations
import csv, hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import j0
from scipy.stats import spearmanr
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"datasets"/"quadpack"
OUT=ROOT/"validation_runs"/"01_quadpack"
NODES,WEIGHTS=np.polynomial.legendre.leggauss(15)
def gauss15(func,a,b):
    x=(a+b)/2+(b-a)/2*NODES
    return float((b-a)/2*np.dot(WEIGHTS,[func(float(v)) for v in x]))
def verify_manifest():
    manifest=json.loads((DATA/"download_manifest.json").read_text(encoding="utf-8"))
    verified=[]
    for item in manifest:
        path=DATA/item["file"]; payload=path.read_bytes(); digest=hashlib.sha256(payload).hexdigest()
        if len(payload)!=item["size_bytes"] or digest!=item["sha256"]: raise RuntimeError("Source manifest mismatch: "+path.name)
        verified.append({"file":path.name,"size_bytes":len(payload),"sha256":digest})
    return verified
def canonical_cases():
    return [
      ("dqag_cos_100_sin_x",lambda x:math.cos(100*math.sin(x)),0.,math.pi,math.pi*float(j0(100)),[]),
      ("dqagp_log_singularities",lambda x:x**3*math.log(abs((x*x-1)*(x*x-2))),0.,3.,61*math.log(2)+77*math.log(7)/4-27,[1.,math.sqrt(2)]),
      ("dqags_log_over_sqrt",lambda x:math.log(x)/math.sqrt(x),0.,1.,-4.,[]),
      ("dqk_sqrt_log",lambda x:math.sqrt(x)*math.log(x),0.,1.,-4/9,[])
    ]
def indicator_cases():
    rows=[]
    for k in [3,5,10,20,40,60,80,100,150,200]:
      for a,b in [(0.,math.pi/2),(0.,math.pi),(.1,2.4),(1.,3.)]:
        f=lambda x,k=k:math.cos(k*x); rows.append(("cosine",k,a,b,f,(math.sin(k*b)-math.sin(k*a))/k))
    for p in [.2,.5,1.,2.,4.,8.]:
      for a,b in [(0.,1.),(0.,2.),(.1,1.),(.2,3.)]:
        f=lambda x,p=p:x**p; rows.append(("power",p,a,b,f,(b**(p+1)-a**(p+1))/(p+1)))
    for k in [1,2,4,8,16,32,64,100]:
      for a,b in [(0.,1.),(0.,2.),(.2,1.5),(1.,3.)]:
        f=lambda x,k=k:math.exp(-x)*math.sin(k*x)
        primitive=lambda x,k=k:-math.exp(-x)*(math.sin(k*x)+k*math.cos(k*x))/(1+k*k)
        rows.append(("damped_sine",k,a,b,f,primitive(b)-primitive(a)))
    return rows
def main():
    OUT.mkdir(parents=True,exist_ok=True); verified=verify_manifest(); canonical=[]
    for name,func,a,b,exact,points in canonical_cases():
      value,estimated=quad(func,a,b,epsabs=1e-10,epsrel=1e-10,points=points or None,limit=1000)
      error=abs(value-exact)
      canonical.append({"case":name,"integral":value,"reference":exact,"estimated_abs_error":estimated,"actual_abs_error":error,"status":"PASS" if error<=1e-8 else "FAIL"})
    samples=[]
    for family,param,a,b,func,exact in indicator_cases():
      parent=gauss15(func,a,b); mid=(a+b)/2; child=gauss15(func,a,mid)+gauss15(func,mid,b)
      samples.append({"family":family,"parameter":param,"a":a,"b":b,"parent_estimate":parent,"children_estimate":child,"parent_child_indicator":abs(child-parent),"children_true_abs_error":abs(child-exact),"reference_integral":exact})
    corr=spearmanr([x["parent_child_indicator"] for x in samples],[x["children_true_abs_error"] for x in samples])
    rho,pvalue=float(corr.statistic),float(corr.pvalue)
    passed=all(x["status"]=="PASS" for x in canonical) and math.isfinite(rho) and rho>=.60
    fields=["record_type","status","case","family","parameter","a","b","integral","reference","estimated_abs_error","actual_abs_error","parent_estimate","children_estimate","parent_child_indicator","children_true_abs_error","reference_integral"]
    with (OUT/"results.csv").open("w",newline="",encoding="utf-8") as f:
      w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
      for row in canonical:w.writerow({"record_type":"canonical",**row})
      for row in samples:w.writerow({"record_type":"parent_child",**row})
    summary={"test":"quadpack_reference_and_parent_child_indicator","status":"PASS" if passed else "FAIL",
      "engine":"scipy.integrate.quad (QUADPACK-backed) plus deterministic 15-point Gauss-Legendre parent/child probe",
      "started_utc":datetime.now(timezone.utc).isoformat(),"source_files_verified":verified,"canonical_cases":canonical,
      "parent_child_samples":len(samples),"spearman_rho_indicator_vs_true_error":rho,"spearman_p_value":pvalue,
      "max_canonical_absolute_error":max(x["actual_abs_error"] for x in canonical),
      "scientific_scope":"External quadrature reference benchmark only; not a TASER/Mahras adapter test.","synthetic_data_used":False}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    (OUT/"log.txt").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    (OUT/"README.md").write_text("# QUADPACK reference validation\n\nStatus: "+summary["status"]+"\n\nFour canonical integrals and 96 parent/child samples. Spearman rho: "+str(rho)+". External benchmark only; no TASER adapter.\n",encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False))
    if not passed:sys.exit(1)
if __name__=="__main__":main()
