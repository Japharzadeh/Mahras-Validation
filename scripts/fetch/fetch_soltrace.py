from pathlib import Path
import urllib.request,hashlib,json,zipfile,io
from datetime import datetime,timezone
URL="https://github.com/NLR-SolTrace/SolTrace/archive/refs/tags/v4.0.0-beta.zip"
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"soltrace"
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    req=urllib.request.Request(URL,headers={"User-Agent":"Mahras-Validation/1.0"})
    with urllib.request.urlopen(req,timeout=180) as r: data,final_url=r.read(),r.geturl()
    if not data.startswith(b"PK"): raise SystemExit("BLOCKED: GitHub archive نامعتبر است.")
    (OUT/"SolTrace-v4.0.0-beta-source.zip").write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        licenses=[n for n in z.namelist() if n.lower().endswith(("license","license.txt","copying"))][:10]
    rec={"source_url":final_url,"tag":"v4.0.0-beta","retrieved_utc":datetime.now(timezone.utc).isoformat(),"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"license_files":licenses,"note":"Source archive; beta; verify license before reuse."}
    (OUT/"download_manifest.json").write_text(json.dumps(rec,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(rec,indent=2))
if __name__=="__main__": main()
