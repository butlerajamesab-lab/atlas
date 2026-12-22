#!/bin/bash
# Washington v7: the shared checks and the key grade again on the sealed bundle, without rebuilding it.
set -u
T=/home/user/atlas/export-format/tools; D=/home/user/atlas/docs/keys/housing
I=/tmp/housing/inputs6; M=/tmp/housing/m6; W=${W:-/tmp/kcb/v7/final}; O=$W/out
KEY=$D/WA_HOUSING_BUNDLE_KEY_v0.9.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
SCR=$W/screen/blocked_wa_v7.txt
SYS=$(python3 -I -c "import json; print(json.load(open('$KEY'))['screen_v0_8']['check9_system_name_streams'])")
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $O/bundle --docs $I --docs $I/law --docs $I/county/53033 --docs $I/county/53033/desc --docs $I/rules --docs $M \
  --blocked $SCR --system-name-streams "$SYS" --json > $O/end-check-result.json 2> $W/check.err; CK=$?
python3 -I $T/grade_housing_key.py $KEY $O/bundle $W/rp/bundle --blocked $SCR --sam $SAMZ --courts $TSV --kc $I/county/53033 --inputs $I \
  --readable $O/WA-housing-readable-DRAFT-v7-public.html --readable $O/WA-housing-readable-DRAFT-v7-admin.html --json $O/grade-result-key-v0.9.json > $W/grade.txt 2>&1; GR=$?
echo "WA v7 check=$CK grade=$GR seal=$(sha256sum $O/bundle/SHA256SUMS | cut -c1-64) replay=$(sha256sum $W/rp/bundle/SHA256SUMS | cut -c1-64) $(head -1 $W/grade.txt)"
