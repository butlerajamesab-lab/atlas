#!/usr/bin/env bash
# Fresh recount from the cities' own files. Usage: run_all.sh <HUD MF-Properties workbook.xlsx> <empty folder>
# Needs SOCRATA_KEY_ID and SOCRATA_KEY_SECRET in the environment.
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"; export CV_DIR="$2" CV_PULLED="$(date -u +%F)"; mkdir -p "$CV_DIR/raw"
run() { echo "== $1"; python3 -I "$S/$1" "${@:2}"; }
run pull.py & A=$!; run pull_extra.py "$1" & B=$!; run geo.py & C=$!; wait $A; wait $B; wait $C
run check_complete.py
run test_match.py
run match.py
run coord.py & A=$!; run coord2.py & B=$!; wait $A; wait $B
run final.py
run pull_rows.py
run final_rows.py
cp "$CV_DIR/city_code_recount_v3_output.json" "$CV_DIR/city_code_recount_v4_output.json"
run make_city_code_key_v0_4.py "$CV_DIR" "$CV_DIR"
