import argparse,json,urllib.request
from pathlib import Path
from datetime import datetime,timezone
import hashlib
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"bsrn"
def main():
    p=argparse.ArgumentParser(description="دریافت رکورد ماهانه BSRN از PANGAEA با DOI صریح")
    p.add_argument("--doi",required=True); p.add_argument("--url",required=True)
    p.add_argument("--station",required=True); p.add_argument("--year",required=True,type=int)
    p.add_argument("--output-name",default="bsrn_monthly_export.tab"); a=p.parse_args()
    if "pangaea.de" not in a.url.lower() or not a.doi.startswith("10.1594/PANGAEA."):
        raise SystemExit("BLOCKED: فقط DOI و URL رسمی PANGAEA پذیرفته می‌شود.")
    OUT.mkdir(parents=True,exist_ok=True)
    req=urllib.request.Request(a.url,headers={"User-Agent":"Mahras-Validation/1.0"})
    with urllib.request.urlopen(req,timeout=120) as r: data,final_url=r.read(),r.geturl()
    if not data or b"<html" in data[:500].lower(): raise SystemExit("BLOCKED: پاسخ tabular معتبر نیست یا نیازمند مجوز است.")
    dest=OUT/a.output_name; dest.write_bytes(data)
    rec={"doi":a.doi,"station":a.station,"year":a.year,"source_url":final_url,"retrieved_utc":datetime.now(timezone.utc).isoformat(),"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"license":"BSRN Data Release Guidelines; cite exact PANGAEA dataset; non-commercial use"}
    (OUT/(a.output_name+".json")).write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(rec,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
