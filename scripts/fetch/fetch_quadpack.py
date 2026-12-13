from pathlib import Path
import hashlib, json, urllib.request
from datetime import datetime, timezone
BASE="https://people.sc.fsu.edu/~jburkardt/f_src/quadpack_test/"
NAMES=["quadpack_test.f90","quadpack_test.sh","quadpack_test.txt"]
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"datasets"/"quadpack"
def main():
    OUT.mkdir(parents=True,exist_ok=True); records=[]
    for name in NAMES:
        url=BASE+name
        req=urllib.request.Request(url,headers={"User-Agent":"Mahras-Validation/1.0"})
        with urllib.request.urlopen(req,timeout=60) as response:
            data=response.read(); final_url=response.geturl()
        if not data or len(data)<20: raise RuntimeError(f"دریافت نامعتبر: {name}")
        (OUT/name).write_bytes(data)
        records.append({"file":name,"url":final_url,"retrieved_utc":datetime.now(timezone.utc).isoformat(),"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
    (OUT/"download_manifest.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(records,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
