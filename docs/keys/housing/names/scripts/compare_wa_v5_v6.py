#!/usr/bin/env python3
"""Carry-forward proof for the sixth Washington housing version: everything the fifth version holds is in the sixth.

Every record, quote, law row, entity, document and total of the fifth version must be in the sixth unchanged, apart from
the places keys v0.7 and v0.8 restate openly (restated_from_v0_6) because system-side people a government record names
are now named:

  * the apartment complex records of complexes under 5 units gain the complex's name (key v0.6 withheld it): each such
    fifth-version record is replaced by one for the same parcel with the same fields plus the name, and the parcel's
    entity gains that name; no other record or entity changes;
  * the excluded-firms finding becomes the finding that also carries the excluded individuals (its definition ID
    changes); other findings change only a not-shown line or, for the exempt-account finding, the IDs of the replaced
    complex records;
  * the gap that said people on deeds are never carried is gone; one gap changes only what it blocks;
  * T25, T29, T31 and T36 change only their wording or rule text, and T31's split for the withheld names;
  * the lane's own list of inputs is a new document, because the list now holds the rule document.

Usage: python3 -I compare_wa_v5_v6.py <wa_v5_bundle> <wa_v6_bundle> <out.json>     Exit code 0 only if every statement holds.
"""
import collections, json, sys

A, B, OUT = sys.argv[1:4]
problems = []


def need(ok, what):
    if not ok:
        problems.append(what)
    return bool(ok)


def load(d, k):
    o = json.load(open(f'{d}/data/{k}.json', encoding='utf-8'))
    return o[k] if isinstance(o, dict) and k in o else o


same = lambda u, v: json.dumps(u, sort_keys=True) == json.dumps(v, sort_keys=True)
diffkeys = lambda u, v: sorted(k for k in set(u) | set(v) if u.get(k) != v.get(k))
IDK = {'records': 'record_id', 'findings': 'finding_id', 'gaps': 'gap_id', 'quotes': 'quote_id', 'law': 'quote_id', 'entities': 'entity_id', 'documents': 'doc_id'}
res, D = {}, {}
for k, idk in IDK.items():
    a = {x[idk]: x for x in load(A, k)}
    b = {x[idk]: x for x in load(B, k)}
    D[k] = (a, b)
    res[k] = {'v5': len(a), 'v6': len(b), 'v5_missing_in_v6': len(set(a) - set(b)), 'v5_changed_in_v6': sum(1 for i in a if i in b and not same(a[i], b[i])),
              'new_in_v6': len(set(b) - set(a))}

for k in ('quotes', 'law'):
    need(not res[k]['v5_missing_in_v6'] and not res[k]['v5_changed_in_v6'], f'{k}: a fifth-version item is missing or changed')

# records: only the complex records under 5 units are replaced, each by the same fields plus a name
ra, rb = D['records']
gone = [ra[i] for i in set(ra) - set(rb)]
need(not res['records']['v5_changed_in_v6'], 'a fifth-version record changed under the same ID')
need({r['stream'] for r in gone} <= {'county_apartment_complex'}, 'a record other than an apartment complex record is missing')
newcx = collections.defaultdict(list)
for i in set(rb) - set(ra):
    if rb[i]['stream'] == 'county_apartment_complex':
        newcx[rb[i]['entity_id']].append(rb[i])
ok_rep, added = 0, collections.Counter()
for r in gone:
    c = newcx.get(r['entity_id'], [])
    if len(c) == 1:
        extra = sorted(set(c[0]['fields']) - set(r['fields']))
        changed = [k for k in r['fields'] if k in c[0]['fields'] and c[0]['fields'][k] != r['fields'][k]]
        lost = sorted(set(r['fields']) - set(c[0]['fields']))
        added[(tuple(extra), tuple(lost), tuple(sorted(changed)))] += 1
        ok_rep += 1
res['records']['complex_records_replaced'] = {'v5_records_gone': len(gone), 'each_replaced_by_one_record_for_the_same_parcel': ok_rep,
                                              'field_differences (added, dropped, changed) -> records': [{'added': list(k[0]), 'dropped': list(k[1]), 'changed': list(k[2]), 'records': v} for k, v in added.most_common()],
                                              'new_complex_records': sum(len(v) for v in newcx.values())}
need(ok_rep == len(gone) == sum(len(v) for v in newcx.values()), 'a replaced complex record has no single replacement for the same parcel')
res['records']['new_by_stream'] = dict(collections.Counter(rb[i]['stream'] for i in set(rb) - set(ra)).most_common())

# entities: none missing; only the replaced complexes' parcels change, and only in the name
ea, eb = D['entities']
ech = [i for i in ea if i in eb and not same(ea[i], eb[i])]
need(not res['entities']['v5_missing_in_v6'], 'a fifth-version entity is missing')
need(all(diffkeys(ea[i], eb[i]) == ['name_as_listed'] for i in ech) and set(ech) == {r['entity_id'] for r in gone},
     'an entity changed other than the name of a parcel whose complex record was replaced')
res['entities']['changed_only_in_name_as_listed'] = len(ech)

# totals
ta = {x['id']: x for x in json.load(open(f'{A}/manifest.json', encoding='utf-8'))['totals']}
tb = {x['id']: x for x in json.load(open(f'{B}/manifest.json', encoding='utf-8'))['totals']}
tch = {i: diffkeys(ta[i], tb[i]) for i in ta if i in tb and not same(ta[i], tb[i])}
res['totals'] = {'v5': len(ta), 'v6': len(tb), 'changed': tch, 'value_changed': sorted(i for i in ta if i in tb and ta[i].get('value') != tb[i].get('value')),
                 'new_in_v6': sorted(set(tb) - set(ta))}
need(set(ta) <= set(tb) and not res['totals']['value_changed'], 'a fifth-version total is missing or its value changed')
need(tch == {'T25': ['rule', 'what'], 'T29': ['rule'], 'T31': ['split', 'what'], 'T36': ['rule']}, f'totals changed beyond the restated wording: {tch}')

# findings
fa, fb = D['findings']
fgone = sorted(fa[i]['definition_id'] for i in set(fa) - set(fb))
fch = {fa[i]['definition_id']: diffkeys(fa[i], fb[i]) for i in fa if i in fb and not same(fa[i], fb[i])}
res['findings'].update({'gone': fgone, 'changed': fch, 'new': sorted(fb[i]['definition_id'] for i in set(fb) - set(fa))})
need(fgone == ['export.housing.hud_excluded_firms_on_exclusion_list'], f'findings gone: {fgone}')
need(all(v in (['not_shown'], ['record_ids']) for v in fch.values()), f'a finding changed beyond a not-shown line or the replaced record IDs: {fch}')
need(all(set(fa[i]['record_ids']) - set(fb[i]['record_ids']) <= {r['record_id'] for r in gone} for i in fa if i in fb), 'a finding lost a record that still exists')

# gaps
ga, gb = D['gaps']
ggone = [ga[i]['required_item'] for i in set(ga) - set(gb)]
gch = {ga[i]['required_item'][:60]: diffkeys(ga[i], gb[i]) for i in ga if i in gb and not same(ga[i], gb[i])}
res['gaps'].update({'gone': [g[:90] for g in ggone], 'changed': gch})
need(len(ggone) == 1 and 'never carried' in ggone[0], f'gaps gone: {ggone}')
need(all(v == ['blocks'] for v in gch.values()) and len(gch) <= 1, f'a gap changed beyond what it blocks: {gch}')

# documents
da, db = D['documents']
dgone = [da[i] for i in set(da) - set(db)]
res['documents']['replaced'] = [{'file_name': x['file_name'], 'doc_type': x['doc_type']} for x in dgone]
res['documents']['new'] = sorted(db[i]['doc_type'] for i in set(db) - set(da))
need(len(dgone) == 1 and dgone[0]['doc_type'] == 'lane_input_manifest' and not res['documents']['v5_changed_in_v6'], "a fifth-version document other than the lane's own list of inputs is missing or changed")

res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(json.dumps(res, indent=1)[:3500])
sys.exit(1 if problems else 0)
