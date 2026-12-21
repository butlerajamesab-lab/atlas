#!/bin/bash
# one jurisdiction, fourth version (the names layer, national key v0.8): stage, build, screen, shared checks, replay from another folder,
# render both editions, grade. READER names the reader's folder (default: the repository's tools).
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat; AK="export.key.us-housing-federal-slices-2026-12 v0.8"
N=/home/user/atlas/docs/keys/housing; T=/home/user/atlas/export-format/tools; READER=${READER:-$T}
KEY=$N/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.8.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv; BASE=/tmp/hb/screen/blocked_names.txt
# the court name key is the named defendant's own name without punctuation (found on the Illinois slice: a screen string sat inside it)
SYS="fjc_443_individual_defendant_named:first_defendant_as_filed,fjc_443_individual_defendant_named:court_name_key,sam_hud_excluded_individual:First+Last"
SUP=$(python3 -I -c "import json,sys; print(json.load(open('$KEY'))['per_jurisdiction']['$ST']['supersedes'])")
cd $H; mkdir -p logs5 b5 rp5 in5 screen5
rm -rf in5/$st b5/$st rp5/${st}_in rp5/$st
python3 -I $N/national/scripts/stage_state_v4.py $ST in4/$st in5/$st $N/names/housing-names-rule-2026-12-21.md /tmp/housing/m6/manifest-inputs.json $KEY > logs5/$st.stage.json 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
python3 -I $T/build_housing_bundle.py in5/$st in5/$st/manifest-inputs.json b5/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > logs5/$st.build.log 2>&1 || { echo "$ST BUILD_FAIL"; exit 1; }
SCR=screen5/blocked_$st.txt
python3 -I $N/national/scripts/make_screen_slice_080.py b5/$st/bundle $TSV $N/exclusions-courts/recount_courts_v2.py $BASE $SCR > logs5/$st.screen.json 2>&1 || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py b5/$st/bundle --docs in5/$st --docs in5/$st/law --docs in5/$st/rules --blocked $SCR --system-name-streams "$SYS" --json > b5/$st/check-result.json 2> logs5/$st.check.err; CK=$?
mkdir -p rp5/${st}_in && cp -rL in5/$st/. rp5/${st}_in/ && mv rp5/${st}_in/manifest-inputs.json rp5/${st}_in/list-renamed.json
(cd /tmp && python3 -I $T/build_housing_bundle.py $H/rp5/${st}_in $H/rp5/${st}_in/list-renamed.json $H/rp5/$st/bundle --state $ST --answer-key "$AK" --supersedes "$SUP" > $H/logs5/$st.replay.log 2>&1)
for e in public admin; do python3 -I $READER/render_housing_readable.py b5/$st/bundle b5/$st/$ST-housing-readable-DRAFT-v4-$e.pdf $e > logs5/$st.render.$e.log 2>&1; done
python3 -I $N/national/grade_housing_national.py $KEY b5/$st/bundle rp5/$st/bundle --state $ST --blocked $SCR --blocked-base $BASE --sam $SAMZ --courts $TSV \
  --props in5/$st/MF-Properties-with-Assistance-Sec8-Contracts1.xlsx \
  --readable b5/$st/$ST-housing-readable-DRAFT-v4-public.html --readable b5/$st/$ST-housing-readable-DRAFT-v4-admin.html --json b5/$st/grade-result.json > logs5/$st.grade.txt 2>&1; GR=$?
rm -rf rp5/${st}_in
RS=$(cmp -s b5/$st/bundle/SHA256SUMS rp5/$st/bundle/SHA256SUMS && echo same || echo DIFFERS)
echo "$ST check=$CK grade=$GR replay=$RS $(head -1 logs5/$st.grade.txt)"
