"""Recount for mental health key v0.8 (clean slice: v6 records unchanged plus the explorer files).

Separate code from the builder and from slice_parts.py: reads the sealed v6 bundle directly.
Usage: python3 -I key_recount_v8.py <v6 bundle dir> <out.json>
"""
import hashlib, json, sys

B, OUT = sys.argv[1], sys.argv[2]
sums = dict(reversed(l.split('  ', 1)) for l in open(B + '/SHA256SUMS').read().splitlines())
recs = json.load(open(B + '/data/records.json'))
own_streams = ('cms_hospital_owner_individual', 'cms_hospital_owner_org')
own = [r for r in recs if r['stream'] in own_streams]
names = [r for r in recs if r['stream'] == 'prescriber_owner_name_match']
owner_ids = {r['fields']['ASSOCIATE ID - OWNER'] for r in own}
npis = {r['fields']['Prscrbr_NPI'] for r in names}
pairs = sorted(f"{r['fields']['ASSOCIATE ID - OWNER']}|{r['entity_id']}|{r['record_id']}" for r in own)
lead_rows = sorted(f"{r['fields']['Prscrbr_NPI']}|{r['entity_id']}|{r['record_id']}" for r in names)
out = {
    'v6_records_json_sha256': sums['data/records.json'],
    'v6_record_count': len(recs),
    'owner_rows_by_stream': {s: sum(1 for r in own if r['stream'] == s) for s in own_streams},
    'owner_rows': len(own),
    'owner_ids': len(owner_ids),
    'owner_entities': sorted({r['entity_id'] for r in own}),
    'name_only_rows': len(names),
    'name_only_npis': len(npis),
    'npi_equal_to_an_owner_id': sorted(npis & owner_ids),
    'owner_spine_pairs_sha256': hashlib.sha256('\n'.join(pairs).encode()).hexdigest(),
    'name_only_rows_sha256': hashlib.sha256('\n'.join(lead_rows).encode()).hexdigest(),
    'records_spine_rows': len(own) + len(names),
    'shared_with_elder_care_v18_by_prism_key': ['7719899897', '9931492931'],
    'both_present_in_mh_owner_ids': all(x in owner_ids for x in ('7719899897', '9931492931')),
    'findings_record_counts': {f['definition_id']: len(f['record_ids']) for f in json.load(open(B + '/data/findings.json'))},
    'quotes': len(json.load(open(B + '/data/quotes.json'))),
    'ocr_quotes': sum(1 for q in json.load(open(B + '/data/quotes.json')) if q.get('text_from') == 'OCR'),
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
