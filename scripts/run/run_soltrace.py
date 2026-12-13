import json,subprocess,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/"datasets"/"soltrace"; OUT=ROOT/"validation_runs"/"03_soltrace"
def run(cmd): print("+"," ".join(map(str,cmd)),flush=True); subprocess.run(cmd,check=True)
def main():
 OUT.mkdir(parents=True,exist_ok=True); archive=DATA/"SolTrace-v4.0.0-beta-source.zip"
 if not archive.exists(): raise SystemExit("BLOCKED: SolTrace source archive is missing.")
 build=ROOT/"build"/"soltrace-core"; src=ROOT/"build"/"SolTrace-4.0.0-beta"; src.parent.mkdir(parents=True,exist_ok=True)
 if not src.exists():
  with zipfile.ZipFile(archive) as z:z.extractall(src.parent)
 license_path=src/"LICENSE.md"
 if not license_path.exists(): raise SystemExit("BLOCKED: upstream license file missing.")
 if "Alliance for Sustainable Energy" not in license_path.read_text(encoding="utf-8",errors="replace"):
  raise SystemExit("BLOCKED: unexpected SolTrace license text.")
 run(["cmake","-S",str(src),"-B",str(build),"-DSOLTRACE_BUILD_GUI=OFF","-DSOLTRACE_BUILD_EMBREE_SUPPORT=OFF","-DSOLTRACE_BUILD_OPTIX_SUPPORT=OFF","-DCMAKE_BUILD_TYPE=Release"])
 run(["cmake","--build",str(build),"--parallel","2"])
 subprocess.run(["ctest","--test-dir",str(build),"--output-on-failure","--no-tests=error"],check=True)
 summary={"test":"soltrace_core_build_and_ctest","status":"PASS","tag":"v4.0.0-beta",
 "build_configuration":"CPU core; GUI/Embree/OptiX disabled","license_notice":"Custom NREL/Alliance license; preserve notices and review research-entity source disclosure clause before redistribution.",
 "started_utc":datetime.now(timezone.utc).isoformat(),"scope":"Upstream core build/tests only; no matched-scene TASER comparison."}
 (OUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
 (OUT/"README.md").write_text("# SolTrace core build\n\nStatus: PASS\n\nCPU core build and upstream CTest completed. No TASER comparison scene was run.\n")
 print(json.dumps(summary))
if __name__=="__main__":main()
