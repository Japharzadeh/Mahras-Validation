import argparse,json,platform,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]
RUNS={
 "quadpack":("01_quadpack","QUADPACK parent-child discrepancy versus true integration error",["datasets/quadpack/quadpack_test.f90","datasets/quadpack/quadpack_test.txt"],"TASER adapter and independently computed exact/reference integrals are absent."),
 "bsrn":("02_bsrn","BSRN clear-sky radiation and TASER shadow fraction",["datasets/bsrn"],"DOI-qualified minute data, quality/cloud flags, receiver geometry and private Mahras runtime are required."),
 "soltrace":("03_soltrace","SolTrace versus TASER matched geometry",["datasets/soltrace/SolTrace-v4.0.0-beta-source.zip"],"Matched scene, SolTrace adapter and private Mahras runtime are required."),
 "ahn":("04_ahn","AHN3 versus AHN4 DSM shadow sensitivity",["datasets/ahn4"],"Matched AHN3/AHN4 rasters, CRS/vertical datum and private Mahras runtime are required."),
 "pyuray":("05_pyuray","Finite solar-disc penumbra comparison",["datasets/pyuray/source_identity_check.json"],"PyUray repository unavailable and DOI identity is not confirmed.")
}
def main():
    p=argparse.ArgumentParser(); p.add_argument("--all",action="store_true"); p.add_argument("--source",choices=list(RUNS)); a=p.parse_args()
    selected=list(RUNS) if a.all else [a.source] if a.source else []
    if not selected: p.error("یکی از --all یا --source الزامی است")
    for key in selected:
        folder,title,required,reason=RUNS[key]; started=time.monotonic()
        missing=[x for x in required if not (ROOT/x).exists()]
        if key=="pyuray" and (ROOT/"datasets/pyuray/source_identity_check.json").exists():
            identity=json.loads((ROOT/"datasets/pyuray/source_identity_check.json").read_text())
            reason=identity.get("note",reason)
        out=ROOT/"validation_runs"/folder; (out/"figures").mkdir(parents=True,exist_ok=True)
        summary={"test":key,"title":title,"status":"BLOCKED","started_utc":datetime.now(timezone.utc).isoformat(),"duration_seconds":round(time.monotonic()-started,6),"python":platform.python_version(),"missing_inputs":missing,"blocking_reason":reason,"numeric_result":None,"synthetic_data_used":False}
        (out/"results.csv").write_text("test,status,numeric_result\n"+f"{key},BLOCKED,\n",encoding="utf-8")
        (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (out/"log.txt").write_text(f"{summary['started_utc']} | {key} | BLOCKED\n{reason}\nMissing inputs: {missing}\nNo numerical values generated.\n",encoding="utf-8")
        (out/"README.md").write_text(f"# {title}\n\n- وضعیت: BLOCKED\n- ورودی‌های مفقود: {missing}\n- علت توقف: {reason}\n- خروجی عددی تولید نشده است.\n",encoding="utf-8")
        print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__": main()
