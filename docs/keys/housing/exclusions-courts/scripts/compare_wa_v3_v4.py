#!/usr/bin/env python3
"""Carry-forward proof for builder 0.6.0: every Washington v3 record, finding, gap, quote, law row and entity is in v4 unchanged.
Usage: python3 -I compare_wa_v3_v4.py <wa_v3_bundle> <wa_v4_bundle> <out.json>"""
import json, sys
A, B, OUT = sys.argv[1:4]
def load(d, k):
    o = json.load(open(f'{d}/data/{k}.json', encoding='utf-8'))
    return o[k] if isinstance(o, dict) and k in o else o
IDK = {'records': 'record_id', 'findings': 'finding_id', 'gaps': 'gap_id', 'quotes': 'quote_id', 'law': 'quote_id', 'entities': 'entity_id', 'documents': 'doc_id'}
res = {}
for k, idk in IDK.items():
    a = {x[idk]: x for x in load(A, k)}; b = {x[idk]: x for x in load(B, k)}
    changed = sorted(i for i in a if i in b and json.dumps(a[i], sort_keys=True) != json.dumps(b[i], sort_keys=True))
    res[k] = {'v3': len(a), 'v4': len(b), 'v3_missing_in_v4': sorted(set(a) - set(b)), 'v3_changed_in_v4': changed, 'new_in_v4': len(set(b) - set(a))}
ta = {x['id']: x for x in json.load(open(f'{A}/manifest.json'))['totals']}; tb = {x['id']: x for x in json.load(open(f'{B}/manifest.json'))['totals']}
res['totals'] = {'v3': len(ta), 'v4': len(tb), 'v3_changed_in_v4': sorted(i for i in ta if json.dumps(ta[i], sort_keys=True) != json.dumps(tb.get(i), sort_keys=True)),
                 'new_in_v4': sorted(set(tb) - set(ta))}
json.dump(res, open(OUT, 'w'), indent=1)
for k, v in res.items(): print(k, {kk: (vv if not isinstance(vv, list) or len(vv) < 8 else f'{len(vv)} items') for kk, vv in v.items()})
