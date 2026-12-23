#!/bin/bash
# The eighth housing roll-up: stage, build, shared checks, a second build from a copied inputs folder run from another directory, the readable PDF, and the grade against
# national key v0.13 (v0.12's numbers, committed before any build; v0.13 adds only the seal of Washington's eighth version). Scratch paths; nothing is placed here.
set -u
T=/home/user/atlas/export-format/tools; N=/home/user/atlas/docs/keys/housing/national
K=$N/US_HOUSING_FEDERAL_SLICE_KEY_v0.13.json; AK="export.key.us-housing-federal-slices-2026-12 v0.13"
F=${OUT_DIR:-/tmp/h3/final}; RU=/tmp/h3/ru; IN=$RU/in; SL="$F/{st}/bundle"; W=$F/wa/bundle; PREV=/tmp/hnat/ru8/out/bundle
SAM=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP
SCR=$RU/screen.txt      # scratch only: the roll-up's first list and Washington's, never placed or committed
rm -rf $RU; mkdir -p $RU/out $RU/rp/out; sort -u /tmp/hb/screen/blocked_names.txt $F/wa/screen.txt > $SCR
python3 -I $N/scripts/stage_rollup_v8.py /tmp/hnat/ru8/in $F/al/in $IN || exit 1
cp -rL $IN $RU/rp/in
( cd / && python3 -I $T/build_housing_rollup.py $RU/rp/in $RU/rp/in/manifest-inputs.json $K "$SL" $W $RU/rp/out/bundle --answer-key "$AK" > $RU/rp/build.log 2>&1 ) & RP=$!
python3 -I $T/build_housing_rollup.py $IN $IN/manifest-inputs.json $K "$SL" $W $RU/out/bundle --answer-key "$AK" > $RU/build.log 2>&1 || { tail -5 $RU/build.log; exit 1; }
wait $RP
python3 -I /mnt/project-files/export-format/tools/check_bundle.py $RU/out/bundle --docs $IN --docs $IN/rules --docs $IN/law --blocked $SCR --json > $RU/check-result.json 2>&1; CK=$?
S1=$(sha256sum $RU/out/bundle/SHA256SUMS | cut -c1-64); S2=$(sha256sum $RU/rp/out/bundle/SHA256SUMS | cut -c1-64)
python3 -I $T/render_housing_rollup_readable.py $RU/out/bundle $RU/out/US-housing-rollup-readable-DRAFT-v8.pdf > $RU/render.log 2>&1; RD=$?
python3 -I $N/grade_housing_rollup.py $K $RU/out/bundle "$SL" $W --blocked $SCR --sam $SAM --prev $PREV --json $RU/grade-rollup-v0.13.json > $RU/grade.txt 2>&1; GR=$?
echo "roll-up v8 check=$CK render=$RD grade=$GR seal=$S1 replay=$S2 $(head -1 $RU/grade.txt)"
