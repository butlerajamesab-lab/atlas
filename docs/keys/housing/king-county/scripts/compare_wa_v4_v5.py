#!/usr/bin/env python3
"""Carry-forward proof for the fifth Washington housing version: everything the fourth version holds is in the fifth.

Every record, quote, law row, entity and total of the fourth version must be in the fifth unchanged. The only differences
allowed are the ones key v0.6 restates openly (restated_from_v0_5) because King County's land records are now held:

  * two findings (the owner portfolio and the mortgage counts) each change one not-shown line, and nothing else;
  * the county-parcels gap and the excise-tax-sale gap are restated for the other 38 counties (same gap type; the new
    text is the key's);
  * the lane's own list of inputs is a new document, because the list now holds the county files.

Usage: python3 -I compare_wa_v4_v5.py <wa_v4_bundle> <wa_v5_bundle> <key_v0.6.json> <out.json>     Exit code 0 only if every statement holds.
"""
import json, sys

A, B, KEY, OUT = sys.argv[1:5]
K = json.load(open(KEY, encoding='utf-8'))
RESTATED = {x['id']: x for x in K['restated_from_v0_5']}
problems = []


def need(ok, what):
    if not ok:
        problems.append(what)
    return bool(ok)


def load(d, k):
    o = json.load(open(f'{d}/data/{k}.json', encoding='utf-8'))
    return o[k] if isinstance(o, dict) and k in o else o


same = lambda u, v: json.dumps(u, sort_keys=True) == json.dumps(v, sort_keys=True)
IDK = {'records': 'record_id', 'findings': 'finding_id', 'gaps': 'gap_id', 'quotes': 'quote_id', 'law': 'quote_id', 'entities': 'entity_id', 'documents': 'doc_id'}
res, D = {}, {}
for k, idk in IDK.items():
    a = {x[idk]: x for x in load(A, k)}
    b = {x[idk]: x for x in load(B, k)}
    D[k] = (a, b)
    res[k] = {'v4': len(a), 'v5': len(b), 'v4_missing_in_v5': sorted(set(a) - set(b)), 'v4_changed_in_v5': sorted(i for i in a if i in b and not same(a[i], b[i])),
              'new_in_v5': len(set(b) - set(a))}
ta = {x['id']: x for x in json.load(open(f'{A}/manifest.json', encoding='utf-8'))['totals']}
tb = {x['id']: x for x in json.load(open(f'{B}/manifest.json', encoding='utf-8'))['totals']}
res['totals'] = {'v4': len(ta), 'v5': len(tb), 'v4_changed_in_v5': sorted(i for i in ta if not same(ta[i], tb.get(i))), 'new_in_v5': sorted(set(tb) - set(ta))}

for k in ('records', 'quotes', 'law', 'entities'):
    need(not res[k]['v4_missing_in_v5'] and not res[k]['v4_changed_in_v5'], f'{k}: a fourth-version item is missing or changed')
need(not res['totals']['v4_changed_in_v5'] and set(ta) <= set(tb), 'a fourth-version total is missing or changed')

# findings: none missing; the two restated ones differ in one not-shown line each
fa, fb = D['findings']
need(not res['findings']['v4_missing_in_v5'], 'a fourth-version finding is missing')
ch = []
for i in res['findings']['v4_changed_in_v5']:
    keys = sorted(k for k in set(fa[i]) | set(fb[i]) if fa[i].get(k) != fb[i].get(k))
    lines = [(u, v) for u, v in zip(fa[i]['not_shown'], fb[i]['not_shown']) if u != v] if keys == ['not_shown'] and len(fa[i]['not_shown']) == len(fb[i]['not_shown']) else None
    ch.append({'definition_id': fa[i]['definition_id'], 'fields_changed': keys, 'not_shown_lines_changed': len(lines) if lines is not None else None,
               'v4_line': lines[0][0] if lines else None, 'v5_line': lines[0][1] if lines else None})
res['findings']['changed'] = ch
need(sorted(x['definition_id'] for x in ch) == ['export.housing.mortgage_complaints_and_lending_counts', 'export.housing.owner_portfolio_by_participant_id'],
     'the findings that changed are not the owner portfolio and the mortgage counts')
need(all(x['fields_changed'] == ['not_shown'] and x['not_shown_lines_changed'] == 1 for x in ch), 'a restated finding changes more than one not-shown line')
need(all('were not reached' in x['v4_line'] and ("King County" in x['v5_line'] and 'other 38' in x['v5_line']) for x in ch if x['v4_line']),
     'a restated not-shown line does not say what is held and what is not')

# gaps: the two restated gaps, same type, the key's new text
ga, gb = D['gaps']
gone = [ga[i] for i in res['gaps']['v4_missing_in_v5']]
newtext = {x['required_item']: x for x in gb.values() if x['gap_id'] not in ga}
pairs = []
for rid in ('GAP_COUNTY_PARCELS', 'GAP_EXCISE_TAX_SALES'):
    want = RESTATED[rid]['v0_6']
    old = next((g for g in gone if g['required_item'].split(' (')[0].split(';')[0] == RESTATED[rid]['v0_5'].split(' (')[0].split(';')[0]), None)
    new = newtext.get(want)
    pairs.append({'restated': rid, 'v4_text': old['required_item'] if old else None, 'v5_text': new['required_item'] if new else None,
                  'same_gap_type': bool(old and new and old['gap_type'] == new['gap_type'])})
res['gaps']['restated'] = pairs
need(len(gone) == 2 and all(p['v4_text'] and p['v5_text'] and p['same_gap_type'] for p in pairs), 'the gaps that changed are not the two the key restates, with its text')
need(not res['gaps']['v4_changed_in_v5'], 'a fourth-version gap changed under the same ID')

# documents: only the lane's own list of inputs is replaced
da, db = D['documents']
gone_d = [da[i] for i in res['documents']['v4_missing_in_v5']]
res['documents']['replaced'] = [{'file_name': x['file_name'], 'doc_type': x['doc_type']} for x in gone_d]
need(len(gone_d) == 1 and gone_d[0]['doc_type'] == 'lane_input_manifest' and any(x['doc_type'] == 'lane_input_manifest' for i, x in db.items() if i not in da),
     "a fourth-version document other than the lane's own list of inputs is missing")
need(not res['documents']['v4_changed_in_v5'], 'a fourth-version document changed under the same ID')

res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
for k, v in res.items():
    print(k, {kk: (vv if not isinstance(vv, list) or len(vv) < 4 else f'{len(vv)} items') for kk, vv in v.items()} if isinstance(v, dict) else v)
sys.exit(1 if problems else 0)
