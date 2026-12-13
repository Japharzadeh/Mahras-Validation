import argparse,hashlib,json,urllib.request,zipfile,io
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"ahn"
def main():
 p=argparse.ArgumentParser(description="Fetch matched AHN3/AHN4 0.5 m DSM archives for Cabauw tile 38EZ1.")
 p.add_argument("--tile-id",default="38EZ1")
 p.add_argument("--ahn3-url",default="https://basisdata.nl/hwh-ahn/AHN3/DSM_05m/R_38EZ1.zip")
 p.add_argument("--ahn4-url",default="https://basisdata.nl/hwh-ahn/ahn4/03a_DSM_05m/R_38EZ1.zip"); a=p.parse_args()
 if a.tile_id!="38EZ1": raise SystemExit("BLOCKED: this benchmark is tied to Cabauw tile 38EZ1.")
 OUT.mkdir(parents=True,exist_ok=True); records=[]
 for version,url in (("AHN3",a.ahn3_url),("AHN4",a.ahn4_url)):
  req=urllib.request.Request(url,headers={"User-Agent":"Mahras-Validation/1.0"})
  with urllib.request.urlopen(req,timeout=240) as r: payload,final_url=r.read(),r.geturl()
  if not payload.startswith(b"PK"): raise SystemExit(f"BLOCKED: {version} response is not a ZIP archive.")
  archive=zipfile.ZipFile(io.BytesIO(payload)); tiffs=[n for n in archive.namelist() if n.lower().endswith((".tif",".tiff"))]
  if len(tiffs)!=1: raise SystemExit(f"BLOCKED: expected exactly one TIFF in {version}; found {tiffs}.")
  raster=archive.read(tiffs[0]); filename=f"{a.tile_id}_{version}_DSM_05m.tif"; (OUT/filename).write_bytes(raster)
  records.append({"version":version,"tile_id":a.tile_id,"source_url":final_url,"archive_size_bytes":len(payload),
   "archive_sha256":hashlib.sha256(payload).hexdigest(),"raster_file":filename,"raster_size_bytes":len(raster),
   "retrieved_utc":datetime.now(timezone.utc).isoformat(),"license":"CC0"})
 (OUT/"download_manifest.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(records,indent=2))
if __name__=="__main__": main()
