#!/bin/bash
# one jurisdiction: stage, build, check, replay from another folder, render both editions, grade
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat; AK="export.key.us-housing-federal-slices-2026-12 v0.2"
KEY=$H/key/US_HOUSING_FEDERAL_SLICE_KEY_v0.2.json; SCR=/tmp/hb/screen/blocked_names.txt
cd $H
rm -rf in/$st b2/$st rp/${st}_in rp/$st
python3 -I scripts/stage_state.py $ST in/$st $KEY > logs/$st.stage.json 2>&1 || { echo "$ST STAGE_FAIL"; exit 1; }
python3 -I tools/build_housing_bundle.py in/$st in/$st/manifest-inputs.json b2/$st/bundle --state $ST --answer-key "$AK" > logs/$st.build.log 2>&1 || { echo "$ST BUILD_FAIL"; exit 1; }
python3 -I tools/check_bundle.py b2/$st/bundle --docs in/$st --docs in/$st/law --blocked $SCR --json > logs/$st.check.json 2>&1; CK=$?
mkdir -p rp/${st}_in && cp -rL in/$st/. rp/${st}_in/ && mv rp/${st}_in/manifest-inputs.json rp/${st}_in/list-renamed.json
python3 -I tools/build_housing_bundle.py rp/${st}_in rp/${st}_in/list-renamed.json rp/$st/bundle --state $ST --answer-key "$AK" > logs/$st.replay.log 2>&1
for e in public admin; do python3 -I tools/render_housing_readable.py b2/$st/bundle b2/$st/$ST-housing-readable-DRAFT-v1-$e.pdf $e > logs/$st.render.$e.log 2>&1; done
python3 -I key/grade_housing_national.py $KEY b2/$st/bundle rp/$st/bundle --state $ST --blocked $SCR \
  --readable b2/$st/$ST-housing-readable-DRAFT-v1-public.html --readable b2/$st/$ST-housing-readable-DRAFT-v1-admin.html --json b2/$st/grade-result.json > logs/$st.grade.txt 2>&1; GR=$?
rm -rf rp/${st}_in
echo "$ST check=$CK grade=$GR $(head -1 logs/$st.grade.txt)"
