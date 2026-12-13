import argparse,hashlib,json,urllib.request
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"bsrn"
DEFAULT_DOI="10.1594/PANGAEA.989868"
DEFAULT_URL="https://doi.pangaea.de/10.1594/PANGAEA.989868?format=textfile"
def main():
 p=argparse.ArgumentParser(description="Fetch DOI-identified BSRN monthly data from PANGAEA.")
 p.add_argument("--doi",default=DEFAULT_DOI); p.add_argument("--url",default=DEFAULT_URL)
 p.add_argument("--station",default="CAB"); p.add_argument("--year",default=2025,type=int); a=p.parse_args()
 if "pangaea.de" not in a.url.lower() or not a.doi.startswith("10.1594/PANGAEA."): raise SystemExit("BLOCKED: explicit PANGAEA DOI required.")
 OUT.mkdir(parents=True,exist_ok=True)
 req=urllib.request.Request(a.url,headers={"User-Agent":"Mahras-Validation/1.0","Accept":"text/tab-separated-values"})
 with urllib.request.urlopen(req,timeout=180) as r: data,final_url,content_type=r.read(),r.geturl(),r.headers.get("Content-Type","")
 if len(data)<1024 or b"<html" in data[:1000].lower(): raise SystemExit("BLOCKED: no tabular PANGAEA export returned.")
 name=f"{a.station.lower()}_{a.year}_12.tab"; (OUT/name).write_bytes(data)
 rec={"doi":a.doi,"station":a.station,"year":a.year,"source_url":final_url,"content_type":content_type,
 "retrieved_utc":datetime.now(timezone.utc).isoformat(),"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
 "license":"BSRN-1.0; cite the exact PANGAEA dataset",
 "citation":"Knap, Wouter (2026): Basic and other measurements of radiation at station Cabauw (2025-12). PANGAEA. https://doi.org/10.1594/PANGAEA.989868"}
 (OUT/"download_manifest.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(rec,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
