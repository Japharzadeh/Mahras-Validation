import csv,json,math,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/"datasets"/"bsrn"; OUT=ROOT/"validation_runs"/"02_bsrn"
LAT,LON=51.968,4.928
def solar_zenith(dt):
 n=dt.timetuple().tm_yday; hour=dt.hour+dt.minute/60+dt.second/3600
 gamma=2*math.pi/365*(n-1+(hour-12)/24)
 eq=229.18*(0.000075+0.001868*math.cos(gamma)-0.032077*math.sin(gamma)-0.014615*math.cos(2*gamma)-0.040849*math.sin(2*gamma))
 dec=(0.006918-0.399912*math.cos(gamma)+0.070257*math.sin(gamma)-0.006758*math.cos(2*gamma)+0.000907*math.sin(2*gamma)-0.002697*math.cos(3*gamma)+0.00148*math.sin(3*gamma))
 true_solar=(hour*60+eq+4*LON)%1440; ha=math.radians(true_solar/4-180); lat=math.radians(LAT)
 cosz=max(-1.,min(1.,math.sin(lat)*math.sin(dec)+math.cos(lat)*math.cos(dec)*math.cos(ha)))
 return math.acos(cosz)
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 files=list(DATA.glob("*.tab"))
 if not files:
  summary={"test":"bsrn_horizontal_radiation_closure","status":"BLOCKED","reason":"No PANGAEA tabular export is available; credentials or access may be required.","numeric_result":None}
 else:
  lines=files[0].read_text(encoding="utf-8",errors="replace").splitlines()
  header_idx=None; names=None
  for i,line in enumerate(lines):
   cells=[x.strip() for x in line.split("\t")]
   low=[x.lower() for x in cells]
   if any("date/time" in x for x in low) and any(x=="swd" or "short-wave downward" in x for x in low) and any(x=="dir" or "direct radiation" in x for x in low) and any(x=="dif" or "diffuse radiation" in x for x in low):
    header_idx=i; names=cells; break
  if header_idx is None: raise RuntimeError("Could not locate PANGAEA Date/Time, SWD, DIR and DIF table header.")
  def find_col(test):
   for j,name in enumerate(names):
    v=name.lower()
    if test(v): return j
   raise RuntimeError("Required BSRN parameter column missing.")
  ti=find_col(lambda x:"date/time" in x); si=find_col(lambda x:x=="swd" or "short-wave downward" in x)
  di=find_col(lambda x:x=="dir" or "direct radiation" in x); fi=find_col(lambda x:x=="dif" or "diffuse radiation" in x)
  rows=[]; residuals=[]
  for line in lines[header_idx+1:]:
   if not line.strip() or line.lstrip().startswith("#"): continue
   cells=line.split("\t")
   if max(ti,si,di,fi)>=len(cells): continue
   try:
    dt=datetime.fromisoformat(cells[ti].strip().replace("Z","+00:00"))
    swd,beam,diffuse=[float(cells[k]) for k in (si,di,fi)]
    if not dt.tzinfo: dt=dt.replace(tzinfo=timezone.utc)
    if not all(math.isfinite(v) and 0<=v<=1600 for v in (swd,beam,diffuse)): continue
    zen=solar_zenith(dt)
    if math.degrees(zen)<5 or math.degrees(zen)>85: continue
    closure=beam*math.cos(zen)+diffuse
    residual=swd-closure; residuals.append(residual)
    rows.append((dt.isoformat(),swd,beam,diffuse,math.degrees(zen),closure,residual))
   except (ValueError,IndexError): continue
  if len(rows)<100: raise RuntimeError(f"Too few valid daylight samples: {len(rows)}")
  absr=sorted(abs(x) for x in residuals); med=sorted(residuals)[len(residuals)//2]
  summary={"test":"bsrn_horizontal_radiation_closure","status":"PASS","doi":"10.1594/PANGAEA.989868","station":"CAB/Cabauw",
   "source_file":files[0].name,"valid_daylight_samples":len(rows),"solar_zenith_filter_deg":[5,85],
   "bias_w_m2":sum(residuals)/len(residuals),"median_residual_w_m2":med,
   "mae_w_m2":sum(abs(x) for x in residuals)/len(residuals),
   "rmse_w_m2":math.sqrt(sum(x*x for x in residuals)/len(residuals)),
   "p95_abs_residual_w_m2":absr[min(len(absr)-1,int(.95*len(absr)))],
   "equation":"SWD - (DIR*cos(solar_zenith) + DIF)",
   "quality_limitations":"The PANGAEA export columns used here do not establish BSRN quality flags or cloud-free selection. This is a radiometric closure diagnostic, not a shadow-fraction comparison.",
   "citation":"Knap, Wouter (2026): Basic and other measurements of radiation at station Cabauw (2025-12). PANGAEA. https://doi.org/10.1594/PANGAEA.989868"}
  with (OUT/"results.csv").open("w",newline="",encoding="utf-8") as f:
   w=csv.writer(f); w.writerow(["utc","SWD_W_m2","DIR_W_m2","DIF_W_m2","solar_zenith_deg","DIR_horizontal_plus_DIF_W_m2","closure_residual_W_m2"]); w.writerows(rows)
 (OUT/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
 (OUT/"log.txt").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
 (OUT/"README.md").write_text("# BSRN radiation closure\n\n"+json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
 print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":main()
