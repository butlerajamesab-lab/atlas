#!/bin/bash
# Build, replay, grade and end-check one state's pharmacy bundle.
# Usage: run_state_bundle.sh <ST> <out_root>
#   writes <out_root>/b/<st> (the bundle), <out_root>/g/<st>.json (grade), <out_root>/c/<st>.json (end checks) and prints one line:
#   "<ST> seal <first 12> replay same|DIFFERENT | grade <ST> n / n | end checks n of 12, unmet [...] | size"
# Exit status: 0 only when the replay is byte-identical and every grade check passes; 1 otherwise (the line is still printed).
# End checks are reported, not gated: check 9 (the private names list) is run by the exports thread, so 11 of 12 is expected here.
# The system-side name fields: Part D first+last name, and the CMS owner-file names in owner_role_official_id (prescriber, owner and
# facility names as CMS publishes them). Widened 2026-12-21 after the exports thread's check 9 run (first run: 9 false hits on a
# shared first name in those fields; second run with them: all 54 pass with 0 files).
# 2026-12-22 (builder 0.2.0, key v0.5): the grade also compares the bundle with the placed bundle it supersedes (WA v3, every other
# state v1), read from BUNDLES; the spine release folders are added to --docs and the new streams' CMS name fields to the name fields.
# Paths: L = pharmacy-lane folder, T = export-format tools, S = this folder, K = the state key (override by environment).
st=$1; s=$(echo $st | tr A-Z a-z); O=$2
L=${L:-/mnt/project-files/pharmacy-lane}; T=${T:-/mnt/project-files/export-format/tools}; S=${S:-$(cd "$(dirname "$0")" && pwd)}
K=${K:-$S/../../../docs/keys/pharmacy-lane/US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json}
BUNDLES=${BUNDLES:-/mnt/project-files/export-format/bundles}
PREV=$BUNDLES/$s-pharmacy-lane-2026-12-v1/bundle; [ "$st" = "WA" ] && PREV=$BUNDLES/wa-pharmacy-lane-2026-12-v3/bundle
rm -rf $O/b/$s $O/r/$s; mkdir -p $O/b $O/r $O/g $O/c
python3 -I $S/build_us_pharmacy_state_bundle.py $st $L $T $O/b/$s > $O/b/$s.log 2>&1 || { echo "$st BUILD FAIL"; tail -3 $O/b/$s.log; exit 1; }
python3 -I $S/build_us_pharmacy_state_bundle.py $st $L $T $O/r/$s > $O/r/$s.log 2>&1 || { echo "$st REPLAY FAIL"; exit 1; }
if diff -rq $O/b/$s $O/r/$s > /dev/null; then rp=same; else rp=DIFFERENT; fi
rm -rf $O/r/$s
V2=""; [ "$st" = "WA" ] && V2=$BUNDLES/wa-pharmacy-lane-2026-12-v2/bundle
set -o pipefail
g=$(python3 -I $S/grade_us_pharmacy_state_bundle.py $K $st $O/b/$s $O/g/$s.json $PREV $V2 2>&1 | tail -1); gs=$?
set +o pipefail
D="--docs $L/prescriber-spine-2026-12-v1/$s --docs $L/prescriber-spine-2026-12-v1 --docs $L/national-2026-12-v1/$s --docs $L/national-2026-12-v1/national --docs $L/national-2026-12-v1 --docs $L/dea-arcos-2026-12-v1/$s --docs $L/dea-arcos-2026-12-v1 --docs $L/raw-inputs/2026-12 --docs $L/raw-inputs/2026-12/cms-nursing-homes --docs $L/raw-inputs/2026-12-national --docs $L/raw-inputs/2026-12/ecfr --docs $L/wa-2026-12-v1/medicaid-sdud --docs $L/wa-2026-12-v1/hospitals/reference"
if [ "$st" = "WA" ]; then for d in industry-payments owner-id-bridge medicaid-sdud wa-pmp hospitals; do D="$D --docs $L/wa-2026-12-v1/$d"; done; D="$D --docs $L/wa-2026-12-v2/nursing-homes"; fi
python3 -I $T/check_bundle.py $O/b/$s $D --system-name-streams partd_prescriber_2024:Prscrbr_First_Name+Prscrbr_Last_Org_Name,owner_role_official_id:prescriber_name,owner_role_official_id:owner_name_as_published,owner_role_official_id:facility_name_as_published,prescriber_owner_role_by_facility_state:prescriber_name,prescriber_owner_role_by_facility_state:owner_name_as_published,prescriber_owner_role_by_facility_state:facility_name_as_published,cms_facility_enrollment:organization_name_as_published,cms_facility_enrollment:doing_business_as_name_as_published --json > $O/c/$s.json 2>/dev/null
c=$(python3 -I -c "import json; r=json.load(open('$O/c/$s.json')); print(sum(v['pass'] for v in r['checks'].values()), 'of 12, unmet', r['unmet'])")
seal=$(grep -o '"seal": "[0-9a-f]*"' $O/b/$s.log | cut -c10-21)
echo "$st seal $seal replay $rp | grade $g | end checks $c | $(du -sh $O/b/$s | cut -f1)"
[ "$rp" = same ] && [ $gs -eq 0 ] || exit 1
