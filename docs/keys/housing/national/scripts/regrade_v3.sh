#!/bin/bash
# one jurisdiction, v3 final pass with the final renderer, screen builder and grader (no rebuild: the builder and the seals are unchanged):
# render both editions, rebuild the screen list, run the shared checks, grade
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat
KEY=/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
cd $H
for e in public admin; do python3 -I tools/render_housing_readable.py b4/$st/bundle b4/$st/$ST-housing-readable-DRAFT-v3-$e.pdf $e > logs/$st.v3f.render.$e.log 2>&1; done
SCR=screen4/blocked_$st.txt
python3 -I /tmp/hx/tools/make_screen_060.py b4/$st/bundle $SAMZ $TSV /home/user/atlas/docs/keys/housing/exclusions-courts/recount_courts_v2.py /tmp/hb/screen/blocked_names.txt $SCR > logs/$st.v3f.screen.json 2>&1 || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py b4/$st/bundle --docs in4/$st --docs in4/$st/law --blocked $SCR --json > b4/$st/check-result.json 2>&1; CK=$?
python3 -I key/grade_housing_national.py $KEY b4/$st/bundle rp4/$st/bundle --state $ST --blocked $SCR --sam $SAMZ --courts $TSV \
  --readable b4/$st/$ST-housing-readable-DRAFT-v3-public.html --readable b4/$st/$ST-housing-readable-DRAFT-v3-admin.html --json b4/$st/grade-result.json > logs/$st.v3f.grade.txt 2>&1; GR=$?
RP=$(cmp -s b4/$st/bundle/SHA256SUMS rp4/$st/bundle/SHA256SUMS && echo same || echo DIFFERENT)
echo "$ST check=$CK grade=$GR replay=$RP $(head -1 logs/$st.v3f.grade.txt)"
