#!/usr/bin/env python3
"""Take the declared city code items out of a copy of a slice, and hold what is left to the fourth version it is built on.

Usage: python3 -I split_city_layer.py <v5 bundle> <v4 bundle> <out bundle copy> <out differences.json>
What is taken out is named here and nowhere else: four record streams, findings named export.housing.city_code_*, totals T60 and up, the city_code
spine, the "city code records" cells and the address-text-only cell of the grid, the city documents, quotes and gaps, and the manifest's city layer.
Everything left must equal the fourth version, apart from the lines listed under ALLOWED. The copy keeps the fifth version's reports whole, so the national
grader still reads every sentence; it then grades the copy as it graded the fourth version. Reads only its inputs; writes only the two outputs."""
import collections, gzip, hashlib, json, os, shutil, sys
V5, V4, OUT, REP = sys.argv[1:5]
STREAMS = {'city_code_record', 'city_code_place_match', 'city_code_address_only', 'city_code_coverage'}
FID, SPINE, VEC = 'export.housing.city_code_', 'city_code', 'city code records'
CELL = 'city code records matched by address text only (count of records)'
J = lambda b, *p: json.load(open(os.path.join(b, *p), encoding='utf-8'))
def dump(path, o, like):
    txt = open(like, encoding='utf-8').read(400)
    ind = 1 if '\n ' in txt else None
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(o, f, ensure_ascii=False, sort_keys=True, **({'indent': 1} if ind else {'separators': (',', ':')})); f.write('\n')
if os.path.exists(OUT):
    shutil.rmtree(OUT)
shutil.copytree(V5, OUT)
D = {f[:-5]: J(V5, 'data', f) for f in os.listdir(os.path.join(V5, 'data')) if f.endswith('.json')}
O = {f[:-5]: J(V4, 'data', f) for f in os.listdir(os.path.join(V4, 'data')) if f.endswith('.json')}
M, MO = J(V5, 'manifest.json'), J(V4, 'manifest.json')
city_rec = {r['record_id'] for r in D['records'] if r['stream'] in STREAMS}
city_f = {f['finding_id']: f['definition_id'] for f in D['findings'] if f['definition_id'].startswith(FID)}
olddoc, oldgap = {x['doc_id'] for x in O['documents']}, {g['gap_id'] for g in O['gaps']}
city_doc = {x['doc_id'] for x in D['documents']} - olddoc
taken = collections.Counter()
def cut(name, keep):
    n = len(D[name]); D[name] = [x for x in D[name] if keep(x)]; taken[name] = n - len(D[name])
cut('records', lambda r: r['record_id'] not in city_rec)
cut('findings', lambda f: f['finding_id'] not in city_f)
cut('documents', lambda x: x['doc_id'] not in city_doc)   # the inputs list is a new document too: it is put back below
cut('quotes', lambda q: q['doc_id'] not in city_doc)
cut('spine', lambda x: x['spine_id'] != SPINE and x['record_id'] not in city_rec)
cut('records_spine', lambda x: x['record_id'] not in city_rec)
oldent = {e['entity_id'] for e in O['entities']}
cut('entities', lambda e: e['entity_id'] in oldent)
state_old = next(g for g in O['gaps'] if 'city rental registries' in g['required_item'])
restated = [g for g in D['gaps'] if 'code records of every city but' in g['required_item']]
city_gap = [g for g in D['gaps'] if g['gap_id'] not in oldgap and g not in restated]
assert len(restated) == 1
cut('gaps', lambda g: g['gap_id'] in oldgap)
D['gaps'] = sorted(D['gaps'] + [state_old], key=lambda g: [x['gap_id'] for x in O['gaps']].index(g['gap_id']))
CV = []
for r in D['cross_vector']:
    r = json.loads(json.dumps(r))
    if r.get('finding_id') in city_f or (r.get('view') == 'finding_overlap' and set(r['finding_ids']) & set(city_f)):
        taken['cross_vector rows'] += 1; continue
    if 'cells' in r:
        n = len(r['cells'])
        r['cells'] = [c for c in r['cells'] if c['vector'] != VEC and c['field'] != CELL]
        taken['cells'] += n - len(r['cells'])
        r['finding_ids'] = [x for x in r['finding_ids'] if x not in city_f]
        r['in_findings'] = [x for x in r['in_findings'] if not x.startswith(FID)]
    CV.append(r)
D['cross_vector'] = CV
sx, so = D['slim_index'], O['slim_index']
ns = sx['spines'].pop(SPINE, None)   # a state whose only city prints no map point has no city spine
taken['slim entities'] = len(sx['entities']) - len([e for e in sx['entities'] if e['entity_id'] in oldent])
sx['entities'] = [e for e in sx['entities'] if e['entity_id'] in oldent]
sx['findings'] = [f for f in sx['findings'] if f['finding_id'] not in city_f]
sx['totals'] = [t for t in sx['totals'] if int(t['id'][1:]) < 60]
sx['entities_note'] = sx['entities_note'].replace(' So are the city places the code records sit at.', '')
cnt = lambda rows: {'public': sum(x['visibility'] == 'public' for x in rows), 'admin': sum(x['visibility'] == 'admin' for x in rows)}
sx['visibility'].update({'findings': cnt(D['findings']), 'quotes': cnt(D['quotes'])})
sx['records_spine'].update({'rows': len(D['records_spine']), 'visibility': cnt(D['records_spine'])})
sa = [x for x in D['spine'] if x['spine_id'] == 'shared_address']
sx['spines']['shared_address'].update({'rows': len(sa), 'name_only_rows': len(sa), 'visibility': cnt(sa)})
for r in D['cross_vector']:
    if r.get('view') == 'not_shown':
        r['vectors'] = [v for v in r['vectors'] if v != VEC]
        r['findings_touching_no_property'] = [f for f in r['findings_touching_no_property'] if not f.startswith(FID)]
        r['not_shown'] = [x for x in r['not_shown'] if not x.startswith(('no property: city code records', 'city code records:'))]
        r['view_id'] = next(x['view_id'] for x in O['cross_vector'] if x.get('view') == 'not_shown')
M.pop('city_code_layer')
M['totals'] = [t for t in M['totals'] if int(t['id'][1:]) < 60]
for k in ('record_columns_kept', 'record_streams'):
    M[k] = {a: b for a, b in M[k].items() if a not in STREAMS}
M['build_engine']['definitions'] = [x for x in M['build_engine']['definitions'] if not x.startswith(FID)]
# the only lines a fifth version may change outside the city layer: what it is, what it follows, what it was read from
ALLOWED = {('manifest', '/builder/builder_sha256'), ('manifest', '/builder/builder_version'), ('manifest', '/bundle'), ('manifest', '/scope/answer_key'), ('manifest', '/scope/held'),
           ('manifest', '/supersedes'), ('slim_index', '/bundle'), ('documents', 'the inputs list itself')}
diffs = []
def compare(name, new, old, path=''):
    if new == old:
        return
    if isinstance(new, dict) and isinstance(old, dict):
        for k in sorted(set(new) | set(old)):
            if k not in new or k not in old:
                diffs.append([name, f'{path}/{k}', 'only in v5' if k in new else 'only in v4', json.dumps(new.get(k, old.get(k)), ensure_ascii=False)[:300]])
            else:
                compare(name, new[k], old[k], f'{path}/{k}')
    elif isinstance(new, list) and isinstance(old, list) and len(new) == len(old):
        for i, (a, b) in enumerate(zip(new, old)):
            compare(name, a, b, f'{path}[{i}]')
    else:
        diffs.append([name, path, json.dumps(new, ensure_ascii=False)[:300], json.dumps(old, ensure_ascii=False)[:300]])
inputs_old = [x for x in O['documents'] if x['file_name'] == 'manifest-inputs.json']
compare('documents', D['documents'], [x for x in O['documents'] if x not in inputs_old])
diffs.append(['documents', 'the inputs list itself', 'manifest-inputs.json, with the city files added', 'manifest-inputs.json'])
D['documents'] += [x for x in J(V5, 'data', 'documents.json') if x['file_name'] == 'manifest-inputs.json']
for k in sorted((set(D) | set(O)) - {'documents'}):
    compare(k, D.get(k), O.get(k))
compare('manifest', M, MO)
bad = [x for x in diffs if (x[0], x[1]) not in ALLOWED]
res = {'taken_out': dict(taken), 'records_taken': len(city_rec), 'findings_taken': sorted(city_f.values()), 'gaps_taken': [g['required_item'] for g in city_gap], 'restated_gap': restated[0]['required_item'],
       'allowed_differences': [x for x in diffs if (x[0], x[1]) in ALLOWED], 'other_differences': bad}
json.dump(res, open(REP, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
for k, v in D.items():
    dump(os.path.join(OUT, 'data', k + '.json'), v, os.path.join(V5, 'data', k + '.json'))
dump(os.path.join(OUT, 'manifest.json'), M, os.path.join(V5, 'manifest.json'))
cols = ('spine_id', 'key_system', 'key_value', 'entity_id', 'visibility', 'label', 'name_as_listed', 'record_id')
xi = {**{k: sx.get(k) for k in ('facility_total', 'facility_unit', 'facility_entity_ids', 'spines', 'domain', 'jurisdiction')},
      'entities': [[e['entity_id'], e['name_as_listed']] for e in sx['entities']], 'rows': [[x[c] for c in cols] for x in D['spine']]}
gz = lambda n, b: open(os.path.join(OUT, 'data', n), 'wb').write(gzip.compress(b, mtime=0))
gz('explorer_index.json.gz', json.dumps(xi, ensure_ascii=False).encode())
gz('records_spine.json.gz', open(os.path.join(OUT, 'data', 'records_spine.json'), 'rb').read())
lines = []
for rt, _, fs in sorted(os.walk(OUT)):
    for f in sorted(fs):
        rel = os.path.relpath(os.path.join(rt, f), OUT)
        if rel not in ('SHA256SUMS', 'export_meta.json'):
            lines.append(hashlib.sha256(open(os.path.join(rt, f), 'rb').read()).hexdigest() + '  ' + rel)
open(os.path.join(OUT, 'SHA256SUMS'), 'w').write('\n'.join(lines) + '\n')
print(f"{'PASS' if not bad else 'FAIL'} everything outside the city layer equals the fourth version; {len(diffs) - len(bad)} allowed lines differ, {len(bad)} others", dict(taken))
sys.exit(0 if not bad else 1)
