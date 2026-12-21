#!/bin/bash
# one jurisdiction, v3 (exclusions and federal court cases, national key v0.6): stage, build, screen, check, replay from another folder,
# render both editions, grade
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat; AK="export.key.us-housing-federal-slices-2026-12 v0.6"
KEY=/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
SUP=$(python3 -I -c "import json,sys; print(json.load(open('$KEY'))['per_jurisdiction']['$ST']['supersedes'])")
cd $H; mkdir -p logs b4 rp4 in4 screen4
rm -rf in4/$st b4/$st rp4/${st}_in rp4/$st
python3 -I scripts/stage_state_v3.py $ST in4/$st $KEY > logs/$st.v3.stage.json 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
python3 -I tools/build_housing_bundle.py in4/$st in4/$st/manifest-inputs.json b4/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > logs/$st.v3.build.log 2>&1 || { echo "$ST BUILD_FAIL"; exit 1; }
SCR=screen4/blocked_$st.txt
python3 -I /tmp/hx/tools/make_screen_060.py b4/$st/bundle $SAMZ $TSV /home/user/atlas/docs/keys/housing/exclusions-courts/recount_courts_v2.py /tmp/hb/screen/blocked_names.txt $SCR > logs/$st.v3.screen.json 2>&1 || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py b4/$st/bundle --docs in4/$st --docs in4/$st/law --blocked $SCR --json > b4/$st/check-result.json 2>&1; CK=$?
mkdir -p rp4/${st}_in && cp -rL in4/$st/. rp4/${st}_in/ && mv rp4/${st}_in/manifest-inputs.json rp4/${st}_in/list-renamed.json
(cd /tmp && python3 -I $H/tools/build_housing_bundle.py $H/rp4/${st}_in $H/rp4/${st}_in/list-renamed.json $H/rp4/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > $H/logs/$st.v3.replay.log 2>&1)
for e in public admin; do python3 -I tools/render_housing_readable.py b4/$st/bundle b4/$st/$ST-housing-readable-DRAFT-v3-$e.pdf $e > logs/$st.v3.render.$e.log 2>&1; done
python3 -I key/grade_housing_national.py $KEY b4/$st/bundle rp4/$st/bundle --state $ST --blocked $SCR --sam $SAMZ --courts $TSV \
  --readable b4/$st/$ST-housing-readable-DRAFT-v3-public.html --readable b4/$st/$ST-housing-readable-DRAFT-v3-admin.html --json b4/$st/grade-result.json > logs/$st.v3.grade.txt 2>&1; GR=$?
rm -rf rp4/${st}_in
echo "$ST check=$CK grade=$GR $(head -1 logs/$st.v3.grade.txt)"
