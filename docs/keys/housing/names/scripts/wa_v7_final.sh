#!/bin/bash
# Washington housing, seventh version (participant ID 0 corrected): build, both editions, the complete screen list, the 12 shared checks, replay
# from another folder with the inputs list renamed, and the grade against key v0.9. Paths are this session's scratch
# folders; the inputs are the files pinned in manifest-inputs.json (their fingerprints are in the bundle's documents.json).
set -u
T=/home/user/atlas/export-format/tools; D=/home/user/atlas/docs/keys/housing
I=/tmp/housing/inputs6; M=/tmp/housing/m6; W=${W:-/tmp/kcb/v7/final}; O=$W/out
KEY=$D/WA_HOUSING_BUNDLE_KEY_v0.9.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
SCR=$W/screen/blocked_wa_v7.txt
SYS=$(python3 -I -c "import json; print(json.load(open('$KEY'))['screen_v0_8']['check9_system_name_streams'])")
rm -rf $W; mkdir -p $O $W/screen $W/rp; cd /tmp
( time python3 -I $T/build_housing_bundle.py $I $M/manifest-inputs.json $O/bundle --state WA ) > $W/build.log 2>&1 || { echo BUILD_FAIL; tail -5 $W/build.log; exit 1; }
for e in public admin; do python3 -I $T/render_housing_readable.py $O/bundle $O/WA-housing-readable-DRAFT-v7-$e.pdf $e > $W/render.$e.log 2>&1 || echo "RENDER_FAIL $e"; done
python3 -I $D/names/scripts/make_screen_080.py $O/bundle $I/wa_ag_all.csv $TSV $D/exclusions-courts/recount_courts_v2.py $SCR /tmp/hb/screen/blocked_names.txt > $W/screen.json 2> $W/screen.err || { echo SCREEN_FAIL; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $O/bundle --docs $I --docs $I/law --docs $I/county/53033 --docs $I/county/53033/desc --docs $I/rules --docs $M \
  --blocked $SCR --system-name-streams "$SYS" --json > $O/end-check-result.json 2> $W/check.err; CK=$?
# replay: the same inputs copied to another folder, the inputs list under another name, run from another working directory
cp -rL $I $W/rp/in && cp $M/manifest-inputs.json $W/rp/in/list-renamed.json
( cd /tmp && python3 -I $T/build_housing_bundle.py $W/rp/in $W/rp/in/list-renamed.json $W/rp/bundle --state WA > $W/replay.log 2>&1 ) || { echo REPLAY_FAIL; exit 1; }
rm -rf $W/rp/in
python3 -I $T/grade_housing_key.py $KEY $O/bundle $W/rp/bundle --blocked $SCR --sam $SAMZ --courts $TSV --kc $I/county/53033 --inputs $I \
  --readable $O/WA-housing-readable-DRAFT-v7-public.html --readable $O/WA-housing-readable-DRAFT-v7-admin.html --json $O/grade-result-key-v0.9.json > $W/grade.txt 2>&1; GR=$?
find $T -name __pycache__ -prune -exec rm -rf {} \;
echo "WA v7 check=$CK grade=$GR seal=$(sha256sum $O/bundle/SHA256SUMS | cut -c1-64) replay=$(sha256sum $W/rp/bundle/SHA256SUMS | cut -c1-64) $(head -1 $W/grade.txt)"
