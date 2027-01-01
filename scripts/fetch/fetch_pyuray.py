import json,urllib.request,urllib.error
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"datasets"/"pyuray"
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mahras-Validation/1.0"})
    with urllib.request.urlopen(req,timeout=60) as r: return r.read()
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    github="https://api.github.com/repos/sj-mei/PyUray"; doi="https://zenodo.org/api/records/22153465"
    try:
        repo=json.loads(get(github)); repo_status={"status":"found","full_name":repo.get("full_name")}
    except urllib.error.HTTPError as e: repo_status={"status":"unavailable","http_status":e.code}
    record=json.loads(get(doi)); title=record.get("metadata",{}).get("title","")
    report={"checked_utc":datetime.now(timezone.utc).isoformat(),"repository":repo_status,"doi":"10.5281/zenodo.22153465","zenodo_title":title,"license":record.get("metadata",{}).get("license"),"status":"BLOCKED_IDENTITY_MISMATCH" if "uray" not in title.lower() or repo_status["status"]!="found" else "REVIEW_REQUIRED","note":"دانلود تا تأیید هویت، مجوز و قابلیت قرص خورشید محدود متوقف است."}
    (OUT/"source_identity_check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report["status"]=="BLOCKED_IDENTITY_MISMATCH": raise SystemExit(2)
if __name__=="__main__": main()
