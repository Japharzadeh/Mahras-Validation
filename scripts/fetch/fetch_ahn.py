import argparse,urllib.request,hashlib,json
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"ahn4"
def main():
    p=argparse.ArgumentParser(description="Tileهای هم‌مکان AHN3/AHN4 با URL رسمی صریح")
    p.add_argument("--ahn4-url",required=True); p.add_argument("--ahn3-url",required=True); p.add_argument("--tile-id",required=True)
    a=p.parse_args()
    if not a.ahn4_url.startswith("https://") or not a.ahn3_url.startswith("https://"): raise SystemExit("BLOCKED: URLها باید HTTPS باشند.")
    OUT.mkdir(parents=True,exist_ok=True); records=[]
    for version,url in (("AHN4",a.ahn4_url),("AHN3",a.ahn3_url)):
        req=urllib.request.Request(url,headers={"User-Agent":"Mahras-Validation/1.0"})
        try:
            with urllib.request.urlopen(req,timeout=180) as r: data,final_url=r.read(),r.geturl()
        except Exception as exc: raise SystemExit(f"BLOCKED: دسترسی {version} برای tile {a.tile_id} تأیید نشد: {exc}")
        if len(data)<1024: raise SystemExit(f"BLOCKED: فایل {version} نامعتبر است.")
        name=f"{a.tile_id}_{version}.tif"; (OUT/name).write_bytes(data)
        records.append({"version":version,"tile_id":a.tile_id,"url":final_url,"retrieved_utc":datetime.now(timezone.utc).isoformat(),"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
    (OUT/"download_manifest.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(records,indent=2))
if __name__=="__main__": main()
