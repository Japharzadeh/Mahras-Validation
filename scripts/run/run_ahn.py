import csv,json
from pathlib import Path
import numpy as np
import rasterio
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/"datasets"/"ahn"; OUT=ROOT/"validation_runs"/"04_ahn"
def main():
 OUT.mkdir(parents=True,exist_ok=True); a=DATA/"38EZ1_AHN3_DSM_05m.tif"; b=DATA/"38EZ1_AHN4_DSM_05m.tif"
 if not a.exists() or not b.exists():
  summary={"test":"ahn3_ahn4_dsm_comparison","status":"BLOCKED","reason":"Both matched Cabauw tile rasters are required.","numeric_result":None}
 else:
  with rasterio.open(a) as x,rasterio.open(b) as y:
   if x.crs!=y.crs or x.transform!=y.transform or x.width!=y.width or x.height!=y.height:
    raise RuntimeError("AHN3/AHN4 are not exactly co-registered; resampling is not implicit.")
   xa=x.read(1,masked=True).astype("float64"); ya=y.read(1,masked=True).astype("float64")
   valid=~(np.ma.getmaskarray(xa)|np.ma.getmaskarray(ya)|~np.isfinite(xa.filled(np.nan))|~np.isfinite(ya.filled(np.nan)))
   diff=np.asarray(ya.filled(np.nan)-xa.filled(np.nan))[valid]
   if not diff.size: raise RuntimeError("No common valid raster cells.")
   summary={"test":"ahn3_ahn4_dsm_comparison","status":"PASS","tile_id":"38EZ1","crs":str(x.crs),
    "shape":[x.height,x.width],"valid_cells":int(diff.size),"bias_ahn4_minus_ahn3_m":float(np.mean(diff)),
    "mae_m":float(np.mean(np.abs(diff))),"rmse_m":float(np.sqrt(np.mean(diff**2))),
    "std_difference_m":float(np.std(diff)),"p95_abs_difference_m":float(np.percentile(np.abs(diff),95)),
    "scope":"DSM change/sensitivity only; not shadow-fraction or TASER validation."}
 (OUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
 with (OUT/"results.csv").open("w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(summary)); w.writeheader(); w.writerow(summary)
 (OUT/"log.txt").write_text(json.dumps(summary,indent=2)+"\n")
 print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__": main()
