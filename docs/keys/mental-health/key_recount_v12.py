#!/usr/bin/env python3
"""Recount for mental health key v0.12, written before any v11 builder change.

v11 adds the prescriber spine: one public official_id row for each official-ID link record (pharmacy lane,
facility enrollment ASSOCIATE ID = reassignment Group PAC ID) whose facility is one of the 33 roster hospitals,
keyed by the prescriber's NPI, pointing at the facility CCN. The explorer lane's key
(prism docs/keys/explorer-prescriber-spine.key.json, 8ba46a5) asks for exactly this.

This reads the frozen pharmacy-lane link file directly (not the builder), the roster from key v0.11, and the
sealed v10 bundle (whose records v11 does not change), and pairs each roster link row with its v10 record.
It prints no names.

Usage: python3 -I key_recount_v12.py <links.csv> <key_v0.11.json> <MH v10 bundle dir> <out.json>
"""
import collections, csv, hashlib, json, os, sys

links_p, key_p, v10, out_p = sys.argv[1:5]
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
roster = json.load(open(key_p))['slice']['facility_entity_ids']
assert len(roster) == 33
rows = list(csv.DictReader(open(links_p, encoding='utf-8')))
inr = [r for r in rows if r['facility_ccn'] in set(roster)]
pairs_src = collections.Counter((r['prescriber_npi'], r['facility_ccn']) for r in rows)
recs = json.load(open(os.path.join(v10, 'data', 'records.json')))
lk = [r for r in recs if r['stream'] == 'prescriber_official_id_link']
by_pair = collections.defaultdict(list)
for r in lk:
    by_pair[(r['fields']['prescriber_npi'], r['fields']['facility_ccn'])].append(r)
matched = []
for r in inr:
    cand = [x for x in by_pair[(r['prescriber_npi'], r['facility_ccn'])]
            if all(x['fields'].get(c) == r[c] for c in r)]
    assert len(cand) == 1, ('each roster link row has exactly one v10 record with the same fields', r['prescriber_npi'], r['facility_ccn'])
    matched.append(cand[0])
spine_pairs = sorted(f"{x['fields']['prescriber_npi']}|{x['fields']['facility_ccn']}|{x['record_id']}" for x in matched)
per_ccn = {c: len({x['fields']['prescriber_npi'] for x in matched if x['fields']['facility_ccn'] == c}) for c in roster}
addr = [r for r in recs if r['stream'] == 'prescriber_address_link']
spine10 = json.load(open(os.path.join(v10, 'data', 'spine.json')))
rs10 = json.load(open(os.path.join(v10, 'data', 'records_spine.json')))
pub10 = sum(1 for x in rs10 if x.get('visibility') == 'public')
out = {
    'links_file_sha256': fsha(links_p),
    'links_rows': len(rows),
    'links_distinct_npis': len({r['prescriber_npi'] for r in rows}),
    'links_repeated_npi_ccn_pairs': sum(1 for v in pairs_src.values() if v > 1),
    'links_record_types': dict(sorted(collections.Counter(r['cms_record_type'] for r in rows).items())),
    'roster_sha256': sha('\n'.join(roster)),
    'roster_link_rows': len(inr),
    'roster_link_npis': len({r['prescriber_npi'] for r in inr}),
    'roster_link_ccns': sorted({r['facility_ccn'] for r in inr}),
    'roster_link_record_types': dict(sorted(collections.Counter(r['cms_record_type'] for r in inr).items())),
    'roster_link_labels': dict(sorted(collections.Counter(x['label'] for x in matched).items())),
    'npis_per_roster_ccn': per_ccn,
    'roster_ccns_without_link': sorted(c for c, n in per_ccn.items() if n == 0),
    'v10_records_json_sha256': fsha(os.path.join(v10, 'data', 'records.json')),
    'v10_records': len(recs),
    'v10_link_records': len(lk),
    'v10_address_link_records': len(addr),
    'spine_pairs_rule': 'sorted lines NPI|CCN|record_id of the v10 prescriber_official_id_link records whose facility_ccn is a roster CCN',
    'spine_pairs_sha256': sha('\n'.join(spine_pairs)),
    'spine_record_ids_sha256': sha('\n'.join(sorted(x['record_id'] for x in matched))),
    'link_releases': sorted({x.get('release') for x in matched}),
    'link_doc_ids': sorted({x['doc_id'] for x in matched}),
    'v10_spine_rows': len(spine10),
    'v10_records_spine_rows': len(rs10),
    'expected_v11': {
        'prescriber_spine_rows': len(matched),
        'prescriber_distinct_key_values': len({x['fields']['prescriber_npi'] for x in matched}),
        'prescriber_entities': sorted({x['fields']['facility_ccn'] for x in matched}),
        'spine_rows_total': len(spine10) + len(matched),
        'records_spine_rows': len(rs10) + len(matched),
        'records_spine_public': pub10 + len(matched),
        'records_spine_admin': len(rs10) - pub10,
        'population_total': len(roster),
    },
}
json.dump(out, open(out_p, 'w'), indent=1)
print(json.dumps(out, indent=1))
