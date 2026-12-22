#!/bin/bash
# The fifth housing roll-up: stage, build, shared checks, a second build from a copied inputs folder run from another directory,
# the readable PDF, and the grade against national key v0.9 (committed before this build). Scratch paths; nothing is placed here.
set -u
T=/home/user/atlas/export-format/tools; N=/home/user/atlas/docs/keys/housing/national
K=$N/US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json; AK="export.key.us-housing-federal-slices-2026-12 v0.9"
RU=/tmp/hnat/ru6; IN=$RU/in; SL="/tmp/hnat/b6/{st}/bundle"; W=/tmp/kcb/v7/final/out/bundle; PREV=/tmp/hnat/ru4/out/bundle
SAM=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP
SCR=$RU/screen/blocked_rollup_v5.txt      # scratch only: the roll-up's first list and Washington's seventh-version list, never placed or committed
mkdir -p $RU/screen $RU/rp && sort -u /tmp/hb/screen/blocked_names.txt /tmp/kcb/v7/final/screen/blocked_wa_v7.txt > $SCR
rm -rf $IN $RU/out $RU/rp/in $RU/rp/out && mkdir -p $RU/out $RU/rp/out
python3 -I $N/scripts/stage_rollup_v5.py /tmp/hnat/ru3/in $IN $N/../names/housing-names-rule-2026-12-21.md /tmp/housing/m6/manifest-inputs.json $K || exit 1
python3 -I $T/build_housing_rollup.py $IN $IN/manifest-inputs.json $K "$SL" $W $RU/out/bundle --answer-key "$AK" > $RU/build.log 2>&1 || { tail -5 $RU/build.log; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $RU/out/bundle --docs $IN --docs $IN/rules --blocked $SCR --json > $RU/check-result.json 2>&1; CK=$?
cp -rL $IN $RU/rp/in
( cd /tmp && python3 -I $T/build_housing_rollup.py $RU/rp/in $RU/rp/in/manifest-inputs.json $K "$SL" $W $RU/rp/out/bundle --answer-key "$AK" > $RU/rp/build.log 2>&1 )
S1=$(sha256sum $RU/out/bundle/SHA256SUMS | cut -c1-64); S2=$(sha256sum $RU/rp/out/bundle/SHA256SUMS | cut -c1-64)
python3 -I $T/render_housing_rollup_readable.py $RU/out/bundle $RU/out/US-housing-rollup-readable-DRAFT-v5.pdf > $RU/render.log 2>&1; RD=$?
python3 -I $N/grade_housing_rollup.py $K $RU/out/bundle "$SL" $W --blocked $SCR --sam $SAM --prev $PREV --json $RU/grade-rollup-v0.9.json > $RU/grade.txt 2>&1; GR=$?
echo "roll-up v5 check=$CK render=$RD grade=$GR seal=$S1 replay=$S2 $(head -1 $RU/grade.txt)"
