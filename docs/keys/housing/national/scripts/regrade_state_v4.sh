#!/bin/bash
# run the shared checks and grade again, without rebuilding, one fourth-version slice already built by run_state_v4.sh (same bundle, same replay, same editions)
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat
N=/home/user/atlas/docs/keys/housing; KEY=$N/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.8.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv; BASE=/tmp/hb/screen/blocked_names.txt
cd $H
SYS="fjc_443_individual_defendant_named:first_defendant_as_filed,fjc_443_individual_defendant_named:court_name_key,sam_hud_excluded_individual:First+Last"
python3 -I /mnt/project-files/export-format/tools/check_bundle.py b5/$st/bundle --docs in5/$st --docs in5/$st/law --docs in5/$st/rules --blocked screen5/blocked_$st.txt --system-name-streams "$SYS" --json > b5/$st/check-result.json 2> logs5/$st.check.err; CK=$?
python3 -I $N/national/grade_housing_national.py $KEY b5/$st/bundle rp5/$st/bundle --state $ST --blocked screen5/blocked_$st.txt --blocked-base $BASE --sam $SAMZ --courts $TSV \
  --props in5/$st/MF-Properties-with-Assistance-Sec8-Contracts1.xlsx \
  --readable b5/$st/$ST-housing-readable-DRAFT-v4-public.html --readable b5/$st/$ST-housing-readable-DRAFT-v4-admin.html --json b5/$st/grade-result.json > logs5/$st.grade.txt 2>&1; GR=$?
RS=$(cmp -s b5/$st/bundle/SHA256SUMS rp5/$st/bundle/SHA256SUMS && echo same || echo DIFFERS)
echo "$ST check=$CK grade=$GR replay=$RS $(tail -1 logs5/$st.grade.txt)"
