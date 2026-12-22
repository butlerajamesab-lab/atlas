#!/usr/bin/env python3
"""What changed between a housing bundle built with builder 0.8.1 and the same one built with 0.9.0, from the same raw files.
Usage: python3 -I compare_none_listed.py <old bundle> <new bundle>. Exit 0 only when every difference is one key v0.9 names:
records, entities, findings, law, quotes, documents, gaps, property views and explorer rows are compared one by one."""
import collections, json, os, sys
A, B = sys.argv[1:3]
L = lambda b, f: json.load(open(os.path.join(b, 'data', f), encoding='utf-8'))
bad, note = [], collections.OrderedDict()
SIDE = {'hud_owner_participant': 'owner_participant_id', 'hud_mgmt_agent_participant': 'mgmt_agent_participant_id'}
AGT, OWN = 'export.housing.management_agent_reach_by_participant_id', 'export.housing.owner_portfolio_by_participant_id'
ra, rb = ({r['record_id']: r for r in L(x, 'records.json')} for x in (A, B))
gone = set(ra) - set(rb)
zero = {k: r for k, r in ra.items() if r['stream'] in SIDE and r['fields'][SIDE[r['stream']]] == '0'}
if gone != set(zero): bad.append(f'records gone {len(gone)}, ID 0 records {len(zero)}')
if set(rb) - set(ra): bad.append(f'{len(set(rb) - set(ra))} new records')
relabeled = 0
for k in set(ra) & set(rb):
    if ra[k] != rb[k]:
        x = dict(ra[k]); y = dict(rb[k])
        if (x.pop('visibility_reason', None), y.pop('visibility_reason', None)) == ('name_only', 'address_only') and x == y: relabeled += 1
        else: bad.append('record changed ' + k)
note['records'] = f'{len(rb)} kept as they were, {len(gone)} ID 0 records gone, {relabeled} address matches relabeled'
ents = [{e['entity_id']: e for e in L(x, 'entities.json')} for x in (A, B)]
z = {e for e in ('hud_owner:0', 'hud_mgmt_agent:0') if e in ents[0]}
if set(ents[0]) - set(ents[1]) != z or set(ents[1]) - set(ents[0]) or any(ents[0][k] != ents[1][k] for k in ents[1]): bad.append('entities')
note['entities gone'] = sorted(z)
fa, fb = ({f['definition_id']: f for f in L(x, 'findings.json')} for x in (A, B))
for f in ('law.json', 'quotes.json', 'documents.json', 'contradictions.json', 'routing.json', 'gaps.json'):
    x, y = L(A, f), L(B, f)
    if f == 'gaps.json':   # a gap names the finding it blocks by ID; a finding whose count is corrected gets a new ID, so both sides are read by definition
        for lst, defs in ((x, fa), (y, fb)):
            ids = {q['finding_id']: d for d, q in defs.items()}
            for g in lst: g['blocks'] = sorted(ids.get(i, i) for i in g['blocks'])
    if x != y:
        d = [i for i, (p, q) in enumerate(zip(x, y)) if p != q] if len(x) == len(y) else ['length']
        # the rule and key cited can differ only by version; anything else is listed for reading
        bad.append(f'{f} differs at {d[:3]}')
moved = sorted(d for d in set(fa) | set(fb) if fa.get(d) != fb.get(d))
allow = {d for d, s in ((OWN, 'hud_owner:0'), (AGT, 'hud_mgmt_agent:0')) if s in z}
if not set(moved) <= allow: bad.append(f'findings changed: {sorted(set(moved) - allow)}')
note['findings changed'] = moved
ta, tb = ({t['id']: t for t in json.load(open(os.path.join(x, 'manifest.json')))['totals']} for x in (A, B))
mt = [i for i in ta if {k: v for k, v in ta[i].items()} != {k: v for k, v in tb.get(i, {}).items() if k != 'properties_none_listed'}]
mv = [i for i in ta if ta[i]['value'] != tb[i]['value']]
if set(ta) != set(tb) or not set(mt) <= {'T04', 'T05', 'T24'} or not set(mv) <= {'T04', 'T05', 'T24'}: bad.append(f'totals {mt}')
note['total values changed'] = mv
fid = lambda x: {f['finding_id']: d for d, f in (fa if x is A else fb).items()}
def views(x):
    out, ids = {}, fid(x)
    for v in L(x, 'cross_vector.json'):
        s = json.dumps({k: w for k, w in v.items() if k != 'view_id'}, sort_keys=True)
        for i, dn in ids.items(): s = s.replace(i, dn)
        key = (v['property_id'] if v['view'] == 'property' else tuple(sorted(v['findings'])) if v['view'] == 'finding_overlap'
               else (ids[v['finding_id']],) if v['view'] == 'finding_property_set' else 'one')
        out[(v['view'], key)] = s
    return out
va, vb = views(A), views(B)
zp = {r['fields']['property_id'] for r in zero.values()}
if set(va) != set(vb): bad.append(f'views: {len(set(va) ^ set(vb))} only on one side')
cv = [k for k in set(va) & set(vb) if va[k] != vb[k]]
odd = [k for k in cv if not (k[0] == 'property' and k[1] in zp or k[0] in ('finding_overlap', 'finding_property_set') and set(k[1]) & allow)]
if odd: bad.append(f'views changed: {odd[:3]}')
if {k[1] for k in cv if k[0] == 'property'} != zp: bad.append('a property HUD lists none for has an unchanged view')
note['property views changed'] = len(zp)
sp = [collections.Counter(json.dumps({k: w for k, w in r.items() if k not in ('visibility_reason', 'spine_row_id')}, sort_keys=True) for r in L(x, 'spine.json')) for x in (A, B)]
if sp[1] - sp[0] or sum((sp[0] - sp[1]).values()) != len(zero): bad.append('explorer rows')
note['explorer rows'] = f'{sum(sp[1].values())} kept, {sum((sp[0] - sp[1]).values())} ID 0 rows gone'
print(json.dumps({'old': os.path.basename(os.path.dirname(A.rstrip('/'))), 'holds': not bad, 'not_expected': bad, **note}))
sys.exit(1 if bad else 0)
