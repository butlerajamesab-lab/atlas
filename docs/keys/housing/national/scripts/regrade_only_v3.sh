#!/bin/bash
# grade step only, for a slice whose screen, check and editions are already final (the shared checks module changed after its grade)
set -u
ST=$1; st=$(echo $ST | tr A-Z a-z); H=/tmp/hnat
KEY=/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json
SAMZ=/tmp/hx/raw/sam/SAM_Exclusions_Public_Extract_V2_26354.ZIP; TSV=/tmp/hx/raw/fjc/nos443/fjc_idb_civil_nos443.tsv
cd $H
python3 -I key/grade_housing_national.py $KEY b4/$st/bundle rp4/$st/bundle --state $ST --blocked screen4/blocked_$st.txt --sam $SAMZ --courts $TSV \
  --readable b4/$st/$ST-housing-readable-DRAFT-v3-public.html --readable b4/$st/$ST-housing-readable-DRAFT-v3-admin.html --json b4/$st/grade-result.json > logs/$st.v3f.grade.txt 2>&1; GR=$?
CK=$(python3 -c "import json;d=json.load(open('b4/$st/check-result.json'));print(0 if d['status']=='complete' and not d['unmet'] else 1)")
RP=$(cmp -s b4/$st/bundle/SHA256SUMS rp4/$st/bundle/SHA256SUMS && echo same || echo DIFFERENT)
echo "$ST check=$CK grade=$GR replay=$RP $(head -1 logs/$st.v3f.grade.txt)"
