#!/bin/bash
# One jurisdiction's edition with HUD's inspection file of December 1, 2026 (national key v0.12, Washington key v0.10, inspection history key v0.2): stage, build, a second build from a
# copied inputs folder with the list renamed, the 12 shared checks, both readable editions, the hold on everything outside the layer, and the grade of the layer.
# The edition before was graded in full by the earlier keys' graders; split_history_layer.py holds this one to it value for value and line for line. Paths are scratch folders.
set -u
ST=$1; st=${ST,,}; H=/tmp/hnat; O=${OUT_DIR:-/tmp/h3/final}; D=/home/user/atlas/docs/keys/housing; T=/home/user/atlas/export-format/tools; S=$D/inspection-history/scripts
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv; BASE=/tmp/hb/screen/blocked_names.txt
W=$O/$st; rm -rf $W; mkdir -p $W/logs $W/rp
if [ $ST = WA ]; then
  KEY=$D/WA_HOUSING_BUNDLE_KEY_v0.10.json; OLD=/tmp/kcb/v7/final/out/bundle; PRE=/tmp/housing/inputs6; MAN=/tmp/housing/m6/manifest-inputs.json; V=v8; ARGS=(--state WA)
  SYS=$(python3 -I -c "import json; print(json.load(open('$KEY'))['screen_v0_8']['check9_system_name_streams'])"); DOCS=(--docs $W/in/county/53033 --docs $W/in/county/53033/desc)
else
  KEY=$D/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.12.json
  for g in 8 7; do [ -d $H/f$g/$st/bundle ] && { OLD=$H/f$g/$st/bundle; PRE=$H/in$g/$st; break; }; OLD=$H/b6/$st/bundle; PRE=$H/in6/$st; done
  MAN=$PRE/manifest-inputs.json
  IFS='|' read SUP V < <(python3 -I -c "import json; j=json.load(open('$KEY'))['per_jurisdiction']['$ST']; print(j['supersedes']+'|v'+j['folder'].rsplit('-v',1)[1])")
  ARGS=(--state $ST --answer-key "export.key.us-housing-federal-slices-2026-12 v0.12" --supersedes "$SUP"); DOCS=()
  SYS="fjc_443_individual_defendant_named:first_defendant_as_filed,fjc_443_individual_defendant_named:court_name_key,sam_hud_excluded_individual:First+Last"
fi
python3 -I $S/stage_history.py $ST $PRE $MAN $W/in /tmp/h3/raw $V > $W/logs/stage.log 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
cp -rL $W/in $W/rp/in && mv $W/rp/in/manifest-inputs.json $W/rp/in/list-renamed.json
( cd / && python3 -I $T/build_housing_bundle.py $W/rp/in $W/rp/in/list-renamed.json $W/rp/bundle "${ARGS[@]}" > $W/logs/replay.log 2>&1 ) & RP=$!
python3 -I $T/build_housing_bundle.py $W/in $W/in/manifest-inputs.json $W/bundle "${ARGS[@]}" > $W/logs/build.log 2>&1 || { echo "$ST BUILD_FAIL $(tail -1 $W/logs/build.log)"; exit 1; }
wait $RP; rm -rf $W/rp/in
SCR=$W/screen.txt   # scratch only: never placed or committed
if [ $ST = WA ]; then python3 -I $D/names/scripts/make_screen_080.py $W/bundle $W/in/wa_ag_all.csv $TSV $D/exclusions-courts/recount_courts_v2.py $SCR $BASE > $W/logs/screen.log 2>&1
else python3 -I $D/national/scripts/make_screen_slice_080.py $W/bundle $TSV $D/exclusions-courts/recount_courts_v2.py $BASE $SCR > $W/logs/screen.log 2>&1; fi || { echo "$ST SCREEN_FAIL"; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $W/bundle --docs $W/in --docs $W/in/law --docs $W/in/rules "${DOCS[@]}" --blocked $SCR --system-name-streams "$SYS" --json > $W/check-result.json 2> $W/logs/check.err & CP=$!
for e in public admin; do python3 -I $T/render_housing_readable.py $W/bundle $W/$ST-housing-readable-DRAFT-$V-$e.pdf $e > $W/logs/render.$e.log 2>&1 & eval "R_$e=$!"; done
python3 -I $S/split_history_layer.py $W/bundle $OLD $KEY $W/split-result.json ${COPY:+--copy $W/split-copy} > $W/logs/split.txt 2>&1; SP=$?
wait $CP; CK=$?; wait $R_public; RA=$?; wait $R_admin; RB=$?
python3 -I $S/grade_history_layer.py $W/bundle /tmp/h3/ref.json $W/in --replay $W/rp/bundle --public $W/$ST-housing-readable-DRAFT-$V-public.html --admin $W/$ST-housing-readable-DRAFT-$V-admin.html \
  --json $W/grade-history.json > $W/logs/grade.txt 2>&1; GR=$?
echo "$ST $V check=$CK render=$RA$RB split=$SP grade=$GR $(head -1 $W/logs/grade.txt) seal=$(sha256sum $W/bundle/SHA256SUMS | cut -c1-64)"
