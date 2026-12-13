import runpy, sys
from pathlib import Path
runner=Path(__file__).with_name("run_external_validation.py")
sys.argv=[str(runner),"--source","soltrace"]
runpy.run_path(str(runner),run_name="__main__")
