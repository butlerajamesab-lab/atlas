#!/bin/bash
# The seventh housing roll-up: stage, build, shared checks, a second build from a copied inputs folder run from another directory,
# the readable PDF, and the grade against national key v0.11 (committed before this build). Scratch paths; nothing is placed here.
set -u
# the tools as they stood when this version was built and merged (atlas PR 214): later builders and graders serve later keys
AT=/tmp/atlas-at-7bd60ec; [ -d $AT/docs ] || { mkdir -p $AT && git -C /home/user/atlas archive 7bd60ec export-format/tools docs/keys/housing | tar -x -C $AT; } || exit 1
T=$AT/export-format/tools; N=$AT/docs/keys/housing/national
K=$N/US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json; AK="export.key.us-housing-federal-slices-2026-12 v0.11"
RU=/tmp/hnat/ru8; IN=$RU/in; SL="/tmp/hnat/ru8/members/{st}/bundle"; W=/tmp/kcb/v7/final/out/bundle; PREV=/tmp/hnat/ru7/out/bundle
SAM=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP
SCR=$RU/screen/blocked_rollup_v7.txt      # scratch only: the roll-up's first list and Washington's seventh-version list, never placed or committed
# the members: the six states built now, the fifth version for the other five city states, the fourth for the rest
rm -rf $RU/members; mkdir -p $RU/members; for d in /tmp/hnat/b6/*/; do s=$(basename $d); if [ -d /tmp/hnat/f8/$s/bundle ]; then ln -s /tmp/hnat/f8/$s $RU/members/$s; elif [ -d /tmp/hnat/f7/$s/bundle ]; then ln -s /tmp/hnat/f7/$s $RU/members/$s; else ln -s /tmp/hnat/b6/$s $RU/members/$s; fi; done
mkdir -p $RU/screen $RU/rp && sort -u /tmp/hb/screen/blocked_names.txt /tmp/kcb/v7/final/screen/blocked_wa_v7.txt > $SCR
rm -rf $IN $RU/out $RU/rp/in $RU/rp/out && mkdir -p $RU/out $RU/rp/out
python3 -I $N/scripts/stage_rollup_v7.py /tmp/hnat/ru7/in $IN ${CV_DIR:-/tmp/cv9}/city_ties.json $K || exit 1
python3 -I $T/build_housing_rollup.py $IN $IN/manifest-inputs.json $K "$SL" $W $RU/out/bundle --answer-key "$AK" > $RU/build.log 2>&1 || { tail -5 $RU/build.log; exit 1; }
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $RU/out/bundle --docs $IN --docs $IN/rules --blocked $SCR --json > $RU/check-result.json 2>&1; CK=$?
cp -rL $IN $RU/rp/in
( cd /tmp && python3 -I $T/build_housing_rollup.py $RU/rp/in $RU/rp/in/manifest-inputs.json $K "$SL" $W $RU/rp/out/bundle --answer-key "$AK" > $RU/rp/build.log 2>&1 )
S1=$(sha256sum $RU/out/bundle/SHA256SUMS | cut -c1-64); S2=$(sha256sum $RU/rp/out/bundle/SHA256SUMS | cut -c1-64)
python3 -I $T/render_housing_rollup_readable.py $RU/out/bundle $RU/out/US-housing-rollup-readable-DRAFT-v7.pdf > $RU/render.log 2>&1; RD=$?
python3 -I $N/grade_housing_rollup.py $K $RU/out/bundle "$SL" $W --blocked $SCR --sam $SAM --prev $PREV --json $RU/grade-rollup-v0.11.json > $RU/grade.txt 2>&1; GR=$?
echo "roll-up v7 check=$CK render=$RD grade=$GR seal=$S1 replay=$S2 $(head -1 $RU/grade.txt)"
