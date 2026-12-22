#!/usr/bin/env python3
"""Altered-copy tests for housing_none_listed_checks.py (key v0.9: NX43 to NX45, the same module as Washington's X57 to X59).
Usage: tamper_none_listed.py <key v0.9.json> <ST or WA> <bundle dir> <work dir> <result.json>
Each test copies the slice, puts in one defect, seals the copy again where the defect is not about the seal, and runs the module's three checks
on it. The unaltered copy must pass all three; each defect must fail the check it is aimed at."""
import gzip, hashlib, importlib.util, json, os, shutil, sys
KEY, ST, SRC, WORK, OUT = sys.argv[1:6]
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location('c', os.path.join(HERE, '..', 'housing_none_listed_checks.py')); C = importlib.util.module_from_spec(sp); sp.loader.exec_module(C)
_K = json.load(open(KEY, encoding='utf-8'))
if ST == 'WA':   # Washington has its own key; its traps are X57 to X59
    _n = _K['none_listed_v0_9']; N = {**_n['properties_hud_lists_none_for'], 'explorer_rows_by_official_id': _n['explorer_rows_by_official_id']}; NAME = lambda i: f'X{57 + i}'
else:
    N = _K['per_jurisdiction'][ST]['none_listed_v0_9']; NAME = lambda i: f'NX{43 + i}'
assert N['management_agent'], 'use a jurisdiction where HUD lists none for at least one property'
P = lambda w, f: os.path.join(w, f)
J = lambda w, f: json.load(open(P(w, f), encoding='utf-8'))
def W(w, f, o): open(P(w, f), 'w', encoding='utf-8').write(json.dumps(o, sort_keys=True, ensure_ascii=False, indent=1) + '\n')
def seal(w):
    fs = sorted(os.path.relpath(os.path.join(r, f), w) for r, _, x in os.walk(w) for f in x if f not in ('SHA256SUMS', 'export_meta.json'))
    open(P(w, 'SHA256SUMS'), 'w').write(''.join(f"{hashlib.sha256(open(P(w, f), 'rb').read()).hexdigest()}  {f}\n" for f in fs))
def edit(f, fn):
    def go(w): o = J(w, f); fn(o); W(w, f, o)
    return go
def pack(f, fn):
    def go(w): b = gzip.decompress(open(P(w, f), 'rb').read()); open(P(w, f), 'wb').write(gzip.compress(fn(b), mtime=0))
    return go
def both(*fs):
    def go(w): [f(w) for f in fs]
    return go
def recompact(w):   # the compact files follow the altered plain ones, so only the aimed check can fail
    s, x = J(w, 'data/spine.json'), J(w, 'data/slim_index.json'); f = P(w, 'data/explorer_index.json.gz'); i = json.loads(gzip.decompress(open(f, 'rb').read()))
    i['rows'] = [[r[c] for c in ('spine_id', 'key_system', 'key_value', 'entity_id', 'visibility', 'label', 'name_as_listed', 'record_id')] for r in s]
    i['entities'] = [[e['entity_id'], e['name_as_listed']] for e in x['entities']]
    open(f, 'wb').write(gzip.compress(json.dumps(i).encode(), mtime=0)); open(P(w, 'data/records_spine.json.gz'), 'wb').write(gzip.compress(open(P(w, 'data/records_spine.json'), 'rb').read(), mtime=0))
A = 'hud_mgmt_agent_participant'
one = lambda rs, s: next(r for r in rs if r['stream'] == s)
def agent0(rs):
    z = next(r for r in rs if r['stream'] == 'hud_mf_property' and r['fields']['mgmt_agent_participant_id'] == '0')
    c = json.loads(json.dumps(one(rs, A))); c['record_id'] = 'f' * 64; c['entity_id'] = 'hud_mgmt_agent:0'; c['fields'].update(mgmt_agent_participant_id='0', property_id=z['fields']['property_id']); rs.append(c)
def tot(i, fn): return edit('manifest.json', lambda m: fn(next(t for t in m['totals'] if t['id'] == i)))
def spine0(s): r = next(x for x in s if x['spine_id'] == 'management_agent'); s.append({**r, 'key_value': '0', 'spine_row_id': 'f' * 64})
def view(v): [x.update(json.loads(json.dumps(x).replace('HUD lists no management agent', 'no value'))) for x in v if x['view'] == 'property']
def relabel(fn): return lambda s: [x.update(visibility_reason='name_only') for x in s if fn(x)][:0]
T = [('an agent record with ID 0 put back', 0, edit('data/records.json', agent0)),
     ('an ID 0 entity put back', 0, edit('data/entities.json', lambda e: e.append({'entity_id': 'hud_mgmt_agent:0', 'id_system': 'hud_mgmt_agent_participant_id', 'name_as_listed': ''}))),
     ('an explorer row with ID 0', 0, both(edit('data/spine.json', spine0), recompact)),
     ('one agent explorer row missing', 0, both(edit('data/spine.json', lambda s: s.remove(next(x for x in s if x['spine_id'] == 'management_agent'))), recompact)),
     ('T05 does not say how many have none', 0, tot('T05', lambda t: t.pop('properties_none_listed'))),
     ('T04 says one owner is not listed', 0, tot('T04', lambda t: t.update(properties_none_listed=N['owner'] + 1))),
     ('the property view no longer says HUD lists none', 0, edit('data/cross_vector.json', view)),
     ("the property record's own 0 blanked", 0, edit('data/records.json', lambda rs: [r['fields'].update(mgmt_agent_participant_id='') for r in rs if r['stream'] == 'hud_mf_property' and r['fields']['mgmt_agent_participant_id'] == '0'])),
     ('ID 0 in a name match list', 0, edit('data/records.json', lambda rs: one(rs, 'hud_mf_property')['fields'].update(hud_agent_participant_ids=['0']))),
     ('compact index missing', 1, lambda w: os.remove(P(w, 'data/explorer_index.json.gz'))),
     ('compact index not under the seal', 1, 'noseal'),
     ('a row dropped from the compact index', 1, pack('data/explorer_index.json.gz', lambda b: json.dumps((lambda i: (i['rows'].pop(), i)[1])(json.loads(b))).encode())),
     ('one byte changed in the compact records', 1, pack('data/records_spine.json.gz', lambda b: b.replace(b'public', b'publik', 1))),
     ('the roster shortened in the compact index', 1, pack('data/explorer_index.json.gz', lambda b: json.dumps((lambda i: (i['facility_entity_ids'].pop(), i)[1])(json.loads(b))).encode())),
     ('address rows labeled name_only', 2, edit('data/spine.json', relabel(lambda x: x['spine_id'] == 'shared_address'))),
     ('address match records labeled name_only', 2, edit('data/records.json', relabel(lambda x: x.get('visibility_reason') == 'address_only'))),
     ('address matches labeled name_only in the explorer records', 2, both(edit('data/records_spine.json', relabel(lambda x: x.get('visibility_reason') == 'address_only')), recompact)),
     ('an owner row labeled address_only', 2, both(edit('data/spine.json', lambda s: next(x for x in s if x['spine_id'] == 'ownership').update(visibility_reason='address_only')), recompact))]
def grade(w):
    d = {k: J(w, f'data/{k}.json') for k in ('records', 'entities', 'slim_index', 'spine', 'records_spine')}
    return [bool(o) for o, _ in C.run(w, d, {t['id']: t for t in J(w, 'manifest.json')['totals']}, {k: N[k] for k in ('owner', 'management_agent')}, N['explorer_rows_by_official_id'])]
res = []
for i, (name, aim, fn) in enumerate([('unaltered copy', None, None)] + T):
    w = os.path.join(WORK, 't'); shutil.rmtree(w, ignore_errors=True); shutil.copytree(SRC, w)
    if fn == 'noseal':
        s = open(P(w, 'SHA256SUMS')).read().splitlines(True); open(P(w, 'SHA256SUMS'), 'w').writelines(l for l in s if 'explorer_index' not in l)
    elif fn: fn(w); seal(w)
    g = grade(w); res.append({'test': name, 'aimed_at': None if aim is None else NAME(aim), 'checks': g, 'as_expected': all(g) if aim is None else not g[aim]})
shutil.rmtree(os.path.join(WORK, 't'), ignore_errors=True)
json.dump({'state': ST, 'checks_sha256': hashlib.sha256(open(os.path.join(HERE, '..', 'housing_none_listed_checks.py'), 'rb').read()).hexdigest(), 'as_expected': sum(r['as_expected'] for r in res), 'of': len(res), 'tests': res}, open(OUT, 'w'), indent=1)
print(sum(r['as_expected'] for r in res), 'of', len(res)); [print('  MISS', r) for r in res if not r['as_expected']]
