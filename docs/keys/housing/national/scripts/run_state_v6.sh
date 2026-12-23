#!/bin/bash
# one of the six states that gain a city (national key v0.11, city key v0.8): the same steps as run_state_v5.sh, against the fourth version for everything outside
# the city layer. Ohio and Pennsylvania are sixth versions, the other four fifth. The steps that do not need each other run side by side.
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat; AK="export.key.us-housing-federal-slices-2026-12 v0.11"
# the tools as they stood when this version was built and merged (atlas PR 214): later builders and graders serve later keys
AT=/tmp/atlas-at-7bd60ec; [ -d $AT/docs ] || { mkdir -p $AT && git -C /home/user/atlas archive 7bd60ec export-format/tools docs/keys/housing | tar -x -C $AT; } || exit 1
N=$AT/docs/keys/housing; T=$AT/export-format/tools; CV=${CV_DIR:-/tmp/cv9}
KEY=$N/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json; CK=$N/city-code/US_HOUSING_CITY_CODE_KEY_v0.8.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv; BASE=/tmp/hb/screen/blocked_names.txt
SYS="fjc_443_individual_defendant_named:first_defendant_as_filed,fjc_443_individual_defendant_named:court_name_key,sam_hud_excluded_individual:First+Last"
IFS='|' read SUP V < <(python3 -I -c "import json; j=json.load(open('$KEY'))['per_jurisdiction']['$ST']; print(j['supersedes']+'|v'+j['folder'].rsplit('-v',1)[1])")
cd $H; mkdir -p logs8 f8 rp8 in8 screen8 st8
rm -rf in8/$st f8/$st rp8/${st}_in rp8/$st st8/$st
python3 -I $N/national/scripts/stage_state_v6.py $st in6/$st in8/$st $CV $CK > logs8/$st.stage.json 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
mkdir -p rp8/${st}_in && cp -rL in8/$st/. rp8/${st}_in/ && mv rp8/${st}_in/manifest-inputs.json rp8/${st}_in/list-renamed.json
(cd /tmp && python3 -I $T/build_housing_bundle.py $H/rp8/${st}_in $H/rp8/${st}_in/list-renamed.json $H/rp8/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > $H/logs8/$st.replay.log 2>&1) & RP=$!
python3 -I $T/build_housing_bundle.py in8/$st in8/$st/manifest-inputs.json f8/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > logs8/$st.build.log 2>&1 || { echo "$ST BUILD_FAIL"; exit 1; }
wait $RP; rm -rf rp8/${st}_in
SCR=screen8/blocked_$st.txt
python3 -I $N/national/scripts/make_screen_slice_080.py f8/$st/bundle $TSV $N/exclusions-courts/recount_courts_v2.py $BASE $SCR > logs8/$st.screen.json 2>&1 || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py f8/$st/bundle --docs in8/$st --docs in8/$st/law --docs in8/$st/rules --blocked $SCR --system-name-streams "$SYS" --json > f8/$st/check-result.json 2> logs8/$st.check.err & CP=$!
for e in public admin; do python3 -I $T/render_housing_readable.py f8/$st/bundle f8/$st/$ST-housing-readable-DRAFT-$V-$e.pdf $e > logs8/$st.render.$e.log 2>&1 & eval "R_$e=$!"; done
wait $CP; CKR=$?; wait $R_public $R_admin
python3 -I $N/city-code/grade_city_layer.py $KEY f8/$st/bundle --state $ST --inputs in8/$st --ties $CV/city_ties.json --replay rp8/$st/bundle \
  --public f8/$st/$ST-housing-readable-DRAFT-$V-public.html --admin f8/$st/$ST-housing-readable-DRAFT-$V-admin.html --json f8/$st/grade-city.json > logs8/$st.city.txt 2>&1; CG=$?
python3 -I $N/city-code/split_city_layer.py f8/$st/bundle b6/$st/bundle st8/$st/bundle f8/$st/split-result.json > logs8/$st.split.txt 2>&1; SP=$?
python3 -I $N/city-code/split_city_layer.py rp8/$st/bundle b6/$st/bundle st8/$st/replay st8/$st/replay.json > /dev/null 2>&1
for e in public admin; do python3 -I $T/render_housing_readable.py st8/$st/bundle st8/$st/split-$e.pdf $e > logs8/$st.split.$e.log 2>&1 & done; wait
python3 -I $N/national/grade_housing_national.py $KEY st8/$st/bundle st8/$st/replay --state $ST --blocked $SCR --blocked-base $BASE --sam $SAMZ --courts $TSV \
  --props in8/$st/MF-Properties-with-Assistance-Sec8-Contracts1.xlsx \
  --readable st8/$st/split-public.html --readable st8/$st/split-admin.html --json f8/$st/grade-result.json > logs8/$st.grade.txt 2>&1; GR=$?
RS=$(cmp -s f8/$st/bundle/SHA256SUMS rp8/$st/bundle/SHA256SUMS && echo same || echo DIFFERS)
echo "$ST check=$CKR city=$CG split=$SP grade=$GR replay=$RS $(head -1 logs8/$st.city.txt) | $(head -1 logs8/$st.grade.txt)"
