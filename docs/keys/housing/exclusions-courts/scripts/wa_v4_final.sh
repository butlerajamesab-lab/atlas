#!/bin/bash
# WA v4 final pass with the final renderer, screen builder and grader (no rebuild; seal unchanged)
set -u
H=/tmp/hnat; O=/tmp/hb4/out
KEY=/home/user/atlas/docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.5.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
SCR=/tmp/hx/screen/blocked_wa_v4.txt
cp $SCR /tmp/hx/screen/blocked_wa_v4_before_final.txt
for e in public admin; do python3 -I $H/tools/render_housing_readable.py $O/bundle $O/WA-housing-readable-DRAFT-v4-$e.pdf $e > /tmp/hb4/final.render.$e.log 2>&1; done
python3 -I /tmp/hx/tools/make_screen_060.py $O/bundle $SAMZ $TSV /home/user/atlas/docs/keys/housing/exclusions-courts/recount_courts_v2.py /tmp/hb/screen/blocked_names.txt $SCR > /tmp/hb4/final.screen.json 2>&1 || { echo "SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $O/bundle --docs /tmp/housing/inputs4 --docs /tmp/housing/inputs4/law --docs /tmp/housing/m4 --blocked $SCR --json > /tmp/hb4/final.check.json 2>&1; CK=$?
python3 -I $H/tools/grade_housing_key.py $KEY $O/bundle /tmp/hb4/rp/bundle --blocked $SCR --sam $SAMZ --courts $TSV \
  --readable $O/WA-housing-readable-DRAFT-v4-public.html --readable $O/WA-housing-readable-DRAFT-v4-admin.html --json /tmp/hb4/final.grade.json > /tmp/hb4/final.grade.txt 2>&1; GR=$?
echo "WA check=$CK grade=$GR $(head -1 /tmp/hb4/final.grade.txt)"
