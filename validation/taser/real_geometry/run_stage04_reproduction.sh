#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="$ROOT/reproduced"
mkdir -p "$OUT"
python -m unittest -v "$ROOT/test_stage04_geometry_corrections.py"
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id enschede_centre --repeats 5 --warmups 1 --gm-repeats 5 --max-depth 11 --max-subdivisions 3000
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id enschede_rigtersbleek --repeats 5 --warmups 1 --gm-repeats 5 --max-depth 11 --max-subdivisions 3000
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id tollebeek_rural --repeats 5 --warmups 1 --gm-repeats 5 --max-depth 11 --max-subdivisions 3000
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id glacier_peak_az045_el20 --repeats 2 --warmups 1 --gm-repeats 2 --max-depth 11 --max-subdivisions 1500
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id glacier_peak_az090_el10 --repeats 1 --warmups 0 --gm-repeats 3 --max-depth 11 --max-subdivisions 1500
python "$ROOT/taser_stage04_geometry_corrections.py" --input-dir "$ROOT/inputs" --output-dir "$OUT" --case-id glacier_peak_az225_el10 --repeats 1 --warmups 0 --gm-repeats 3 --max-depth 11 --max-subdivisions 1500
python "$ROOT/aggregate_stage04_results.py" --results-dir "$OUT"
