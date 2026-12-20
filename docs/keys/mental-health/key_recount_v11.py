#!/usr/bin/env python3
"""Recount for mental health key v0.11, written before any v10 builder change.

v10 adds the Part D record of each prescriber on the exclusion list to the exclusions spine, so the
explorer can show the prescribing year beside the exclusion date from records_spine alone.
This reads the sealed v9 bundle (records are not changed in v10) and the v0.10 recount output, and
lists the Part D records of the 9 NPIs. It prints no names.

Usage: python3 -I key_recount_v11.py <MH v9 bundle dir> <key_recount_v10_output.json> <out.json>
"""
import hashlib, json, os, sys

v9, r10_p, out_p = sys.argv[1:4]
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
npis = json.load(open(r10_p))['matches']['npis']
recs = json.load(open(os.path.join(v9, 'data', 'records.json')))
spine = json.load(open(os.path.join(v9, 'data', 'spine.json')))
pd = sorted((r for r in recs if r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in set(npis)), key=lambda r: r['entity_id'])
assert [r['entity_id'] for r in pd] == npis, 'one Part D record per excluded NPI'
assert all(r['fields']['Prscrbr_NPI'] == r['entity_id'] for r in pd)
pairs = [f"{r['entity_id']}|{r['record_id']}" for r in pd]
leie = sorted(f"{x['key_value']}|{x['record_id']}" for x in spine if x.get('spine_id') == 'exclusions')
out = {
    'v9_records_json_sha256': hashlib.sha256(open(os.path.join(v9, 'data', 'records.json'), 'rb').read()).hexdigest(),
    'v9_records': len(recs),
    'partd_rows': len(pd),
    'partd_pairs': pairs,
    'partd_pairs_sha256': sha('\n'.join(pairs)),
    'partd_doc_ids': sorted({r['doc_id'] for r in pd}),
    'partd_release': sorted({r.get('release') for r in pd}),
    'v9_exclusions_rows': len(leie),
    'v9_exclusions_pairs_sha256': sha('\n'.join(leie)),
    'expected_v10': {'exclusions_rows': len(leie) + len(pd), 'distinct_key_values': len(npis),
                     'records_spine_rows': 217 + len(pd), 'records_spine_public': 145 + len(pd), 'records_spine_admin': 72},
}
json.dump(out, open(out_p, 'w'), indent=1)
print(json.dumps(out, indent=1))
