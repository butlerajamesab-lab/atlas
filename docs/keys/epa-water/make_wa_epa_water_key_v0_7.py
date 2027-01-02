#!/usr/bin/env python3
"""Writes WA_EPA_WATER_KEY_v0.7.json: key v0.6 with every figure kept, and the names of the listed Washington water systems left out.

Run: python3 -I make_wa_epa_water_key_v0_7.py <key v0.6.json> <US_EPA_WATER_annex_system_names_left_out_v0.6.tsv> <written UTC> <out.json>
"""
import csv, hashlib, json, sys

OLD, LIST, WRITTEN, OUT = sys.argv[1:5]
k = json.load(open(OLD, encoding='utf-8'))
ids = sorted(r['system'] for r in csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t') if r['system'][:2] == 'WA')
MARK, done = '[name left out]', []


def walk(v):
    """A list row in this key is [system number, system name, ...]."""
    if isinstance(v, dict):
        return {a: walk(b) for a, b in v.items()}
    if isinstance(v, list) and len(v) > 2 and isinstance(v[0], str) and v[0] in ids:
        done.append(v[0]); return [v[0], MARK, *v[2:]]
    return [walk(x) for x in v] if isinstance(v, list) else v


k = walk(k)
assert ids and sorted(done) == ids
k.update(key_version='0.7', written=WRITTEN, supersedes='WA_EPA_WATER_KEY_v0.6.json (kept beside this file, unchanged). No v0.6 count is wrong; v0.7 only leaves out names.', written_before_run=True,
         status='written before the builder was changed to match it; not frozen')
k['decided'].append({'when': '2026-12-31T01:17Z', 'who': 'Alexander (voice)', 'what': 'I said system side names only.'})
k['decided'].append({'when': '2027-01-02T09:28Z', 'who': 'Alexander (decision card)', 'what': 'The water packets also leave out every name the Explorer withholds.'})
k['names_left_out'] = {'systems': ids, 'in_its_place': MARK, 'columns': ['PWS_NAME', 'ORG_NAME', 'ADMIN_NAME'], 'list': 'us/' + LIST.rsplit('/', 1)[-1], 'list_sha256': hashlib.sha256(open(LIST, 'rb').read()).hexdigest(),
                       'rule': "A water system whose name may be a private person's is listed by its number. Its name, organization and contact are left out of every file of the packet and both editions. Every count includes it."}
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(ids, 'left out')
