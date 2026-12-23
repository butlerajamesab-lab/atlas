#!/bin/bash
# one of the seven city states, fifth version (national key v0.10, city key v0.7): stage, build, screen, shared checks, replay from another folder, render both
# editions, then two grades: everything outside the city layer by the split and the unchanged national grader, and the city layer by its own grader.
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat; AK="export.key.us-housing-federal-slices-2026-12 v0.10"
# the tools as they stood when this version was built and merged (atlas PR 210): later builders and graders serve later keys
AT=/tmp/atlas-at-75d63e3; [ -d $AT/docs ] || { mkdir -p $AT && git -C /home/user/atlas archive 75d63e3 export-format/tools docs/keys/housing | tar -x -C $AT; } || exit 1
N=$AT/docs/keys/housing; T=$AT/export-format/tools; CV=${CV_DIR:-/tmp/cv6}
KEY=$N/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.10.json; CK=$N/city-code/US_HOUSING_CITY_CODE_KEY_v0.7.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv; BASE=/tmp/hb/screen/blocked_names.txt
SYS="fjc_443_individual_defendant_named:first_defendant_as_filed,fjc_443_individual_defendant_named:court_name_key,sam_hud_excluded_individual:First+Last"
SUP=$(python3 -I -c "import json,sys; print(json.load(open('$KEY'))['per_jurisdiction']['$ST']['supersedes'])")
cd $H; mkdir -p logs7 f7 rp7 in7 screen7 st7
rm -rf in7/$st f7/$st rp7/${st}_in rp7/$st st7/$st
python3 -I $N/national/scripts/stage_state_v5.py $st in6/$st in7/$st $CV $CK > logs7/$st.stage.json 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
python3 -I $T/build_housing_bundle.py in7/$st in7/$st/manifest-inputs.json f7/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > logs7/$st.build.log 2>&1 || { echo "$ST BUILD_FAIL"; exit 1; }
SCR=screen7/blocked_$st.txt
python3 -I $N/national/scripts/make_screen_slice_080.py f7/$st/bundle $TSV $N/exclusions-courts/recount_courts_v2.py $BASE $SCR > logs7/$st.screen.json 2>&1 || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py f7/$st/bundle --docs in7/$st --docs in7/$st/law --docs in7/$st/rules --blocked $SCR --system-name-streams "$SYS" --json > f7/$st/check-result.json 2> logs7/$st.check.err; CKR=$?
mkdir -p rp7/${st}_in && cp -rL in7/$st/. rp7/${st}_in/ && mv rp7/${st}_in/manifest-inputs.json rp7/${st}_in/list-renamed.json
(cd /tmp && python3 -I $T/build_housing_bundle.py $H/rp7/${st}_in $H/rp7/${st}_in/list-renamed.json $H/rp7/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > $H/logs7/$st.replay.log 2>&1)
rm -rf rp7/${st}_in
for e in public admin; do python3 -I $T/render_housing_readable.py f7/$st/bundle f7/$st/$ST-housing-readable-DRAFT-v5-$e.pdf $e > logs7/$st.render.$e.log 2>&1; done
python3 -I $N/city-code/grade_city_layer.py $KEY f7/$st/bundle --state $ST --inputs in7/$st --ties $CV/city_ties.json --replay rp7/$st/bundle \
  --public f7/$st/$ST-housing-readable-DRAFT-v5-public.html --admin f7/$st/$ST-housing-readable-DRAFT-v5-admin.html --json f7/$st/grade-city.json > logs7/$st.city.txt 2>&1; CG=$?
python3 -I $N/city-code/split_city_layer.py f7/$st/bundle b6/$st/bundle st7/$st/bundle f7/$st/split-result.json > logs7/$st.split.txt 2>&1; SP=$?
python3 -I $N/city-code/split_city_layer.py rp7/$st/bundle b6/$st/bundle st7/$st/replay st7/$st/replay.json > /dev/null 2>&1
# the national grader reads editions rendered from the split copy; the full editions are read by the city grader
for e in public admin; do python3 -I $T/render_housing_readable.py st7/$st/bundle st7/$st/split-$e.pdf $e > logs7/$st.split.$e.log 2>&1 & done; wait
python3 -I $N/national/grade_housing_national.py $KEY st7/$st/bundle st7/$st/replay --state $ST --blocked $SCR --blocked-base $BASE --sam $SAMZ --courts $TSV \
  --props in7/$st/MF-Properties-with-Assistance-Sec8-Contracts1.xlsx \
  --readable st7/$st/split-public.html --readable st7/$st/split-admin.html --json f7/$st/grade-result.json > logs7/$st.grade.txt 2>&1; GR=$?
RS=$(cmp -s f7/$st/bundle/SHA256SUMS rp7/$st/bundle/SHA256SUMS && echo same || echo DIFFERS)
echo "$ST check=$CKR city=$CG split=$SP grade=$GR replay=$RS $(head -1 logs7/$st.city.txt) | $(head -1 logs7/$st.grade.txt)"
