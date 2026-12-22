"""Builder for the national owner join (builder version 0.1.0). Reads the sealed slices named in the slice list, makes party rows by the field list
(ojlib, the Washington reading), links official IDs held on rows of two or more states (Prism link key v0.5, V01), marks each ID person, company or unknown
from the source's own file or column, and writes one sealed bundle. Read-only on the slices. No network. Deterministic.
Usage: python3 -I build_us_owner_join.py <fields.json> <key.json> <gaps.json> <law_quotes.json> <law_dir> <out_bundle_dir> [--expect recount.json]"""
import collections, gzip, hashlib, html, io, json, os, re, sys
sys.path.insert(0, '/mnt/project-files/wa-owner-join/tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ojlib, uslib
BUILDER_VERSION = '0.1.0'
fields_path, key_path, gaps_path, law_path, law_dir, out = sys.argv[1:7]
expect = sys.argv[sys.argv.index('--expect') + 1] if '--expect' in sys.argv else None
fields = json.load(open(fields_path)); key = json.load(open(key_path))
sha = lambda b: hashlib.sha256(b).hexdigest(); fsha = lambda p: sha(open(p, 'rb').read())
sl_path = fields['slice_list']; assert fsha(sl_path) == fields['slice_list_sha256']
base_path = fields['wa_field_list']; assert fsha(base_path) == fields['wa_field_list_sha256']
base = json.load(open(base_path)); assert base['party_types'] == fields['party_types']
slices = json.load(open(sl_path))['slices']

rows = []; pending = []; keep = set()
for s in slices:
    if uslib.seal_of(s['folder']) != s['seal']: sys.exit('seal mismatch ' + s['folder'])
    for r in ojlib.party_rows(s['lane'], uslib.read_records(s['folder']), fields):
        r['state'] = s['jurisdiction']; r['ids'] = [list(x) for x in r['ids']]
        if r['party_type'] == 'ph_owner_prescriber': keep |= {v for sy, v in r['ids'] if sy == 'npi'}
        pending.append(r)
for r in pending:
    if r['party_type'] in ('ec_prescriber', 'mh_prescriber') and not any(sy == 'npi' and v in keep for sy, v in r['ids']): continue
    r['party_id'] = sha(f"{r['party_type']}|{r['record_id']}|{r['list_position']}".encode()); rows.append(r)
del pending
if len({r['party_id'] for r in rows}) != len(rows): sys.exit('party ids are not unique')

by_id = collections.defaultdict(list)
for i, r in enumerate(rows):
    for sy, v in r['ids']: by_id[(sy, v)].append(i)
KORD = {'individual': 0, 'organization': 1, 'unknown': 2}
links = []; member_ix = set()
for sv in sorted(by_id):
    ix = sorted(set(by_id[sv])); states = sorted({rows[i]['state'] for i in ix})
    if len(states) < 2: continue
    kinds = sorted({rows[i]['kind'] for i in ix if rows[i]['kind'] != 'unknown'})
    if len(kinds) > 1: sys.exit(f'mixed kinds on {sv}: {kinds}')
    kind = kinds[0] if kinds else 'unknown'
    names = collections.Counter(rows[i]['name_as_listed'] for i in ix if rows[i]['name_as_listed'])
    kind_types = sorted({rows[i]['party_type'] for i in ix if rows[i]['kind'] != 'unknown'})
    facs = {(rows[i]['state'], rows[i]['lane'], f) for i in ix for f in rows[i]['facilities']}
    links.append({'level': 'official_id', 'label': 'official_id', 'visibility': 'public', 'id_system': sv[0], 'id_value': sv[1], 'key': f'{sv[0]}:{sv[1]}',
                  'kind': kind, 'kind_party_types': kind_types, 'states': states, 'lanes': sorted({rows[i]['lane'] for i in ix}), 'facilities': len(facs),
                  'names': [[n, c] for n, c in sorted(names.items(), key=lambda t: (-t[1], t[0]))], 'members': [rows[i]['party_id'] for i in ix]})
    member_ix |= set(ix)
links.sort(key=lambda l: (KORD[l['kind']], -len(l['states']), l['key']))
for l in links: l['link_id'] = sha(f"official_id|{l['key']}".encode())
cnt = lambda it: dict(sorted(collections.Counter(it).items()))
totals = {'slices': len(slices), 'jurisdictions': len({s['jurisdiction'] for s in slices}), 'rows': len(rows), 'rows_by_lane': cnt(r['lane'] for r in rows),
          'rows_by_party_type': cnt(r['party_type'] for r in rows), 'rows_with_no_name': sum(1 for r in rows if not r['name_as_listed']),
          'rows_with_an_official_id': sum(1 for r in rows if r['ids']), 'distinct_official_ids_by_system': cnt(sv[0] for sv in by_id),
          'ids_in_two_or_more_states': len(links), 'ids_in_two_or_more_states_by_system': cnt(l['id_system'] for l in links),
          'ids_in_two_or_more_states_by_lanes': cnt('+'.join(l['lanes']) for l in links), 'ids_in_two_or_more_states_by_kind': cnt(l['kind'] for l in links),
          'ids_in_two_or_more_states_by_system_and_kind': cnt(f"{l['id_system']}|{l['kind']}" for l in links),
          'ids_in_ten_or_more_states_by_kind': cnt(l['kind'] for l in links if len(l['states']) >= 10),
          'ids_in_two_or_more_states_by_state_count': cnt(len(l['states']) for l in links), 'member_rows_of_cross_state_ids': sum(len(l['members']) for l in links),
          'member_rows_distinct': len(member_ix), 'ids_with_a_state_in_each': cnt(st for l in links for st in l['states'])}
totals = json.loads(json.dumps(totals))          # object keys are text in the written file, so compare as text
if expect:
    ex = json.load(open(expect)); bad = {k: (totals.get(k), v) for k, v in ex.items() if totals.get(k) != v}
    if bad: sys.exit('totals differ from the recount: ' + json.dumps(bad)[:1500])

fmap = {}
for s in slices:
    for e in uslib.read_entities(s['folder']): fmap.setdefault(e['entity_id'], e['name_as_listed'])
used = sorted({(rows[i]['state'], rows[i]['lane'], f) for i in member_ix for f in rows[i]['facilities']})
def label(f):
    base_ = f.split(':', 1)[1] if ':' in f else f
    return fmap.get(base_, '') if f.startswith('ccn:') else (fmap.get(f, '') or fmap.get(base_, ''))
facilities = [{'state': st, 'lane': ln, 'facility': f, 'label': label(f)} for st, ln, f in used]
lq = json.load(open(law_path))['ownership']; law = []
for q in lq:
    t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{law_dir}/{q['file']}", encoding='utf-8').read())).split())
    if ' '.join(q['quote'].split()) not in t: sys.exit('law quote not found: ' + q['cite'])
    law.append({'cite': q['cite'], 'quote': q['quote'], 'file': q['file'], 'file_sha256': fsha(f"{law_dir}/{q['file']}"), 'point_in_time': '2026-12-01'})
gaps = json.load(open(gaps_path))
def jl(items):
    b = io.BytesIO()
    with gzip.GzipFile(fileobj=b, mode='wb', mtime=0, compresslevel=9) as g:
        for x in items: g.write((json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n').encode())
    return b.getvalue()
dumps = lambda x: (json.dumps(x, sort_keys=True, indent=1, ensure_ascii=False) + '\n').encode()
prow = [{k: rows[i][k] for k in ('party_id', 'party_type', 'lane', 'state', 'stream', 'record_id', 'doc_id', 'entity_id', 'list_position', 'kind', 'name_as_listed', 'role_as_listed', 'ids', 'address', 'facilities')} for i in sorted(member_ix)]
data = {'parties.jsonl.gz': jl(prow), 'links.jsonl.gz': jl(links), 'facilities.json': dumps(facilities), 'totals.json': dumps(totals), 'law.json': dumps(law), 'gaps.json': dumps(gaps), 'slices.json': dumps(slices)}
os.makedirs(f'{out}/data', exist_ok=True)
for k, v in data.items(): open(f'{out}/data/{k}', 'wb').write(v)
man = {'edition': os.path.basename(os.path.dirname(out.rstrip('/'))), 'what': 'National owner join: official IDs that sit on records of two or more states, across elder care, mental health, housing and pharmacy slices, each marked person, company or unknown from the source file itself.',
       'key_id': key['key_id'], 'key_version': key['version'], 'key_sha256': fsha(key_path), 'builder_version': BUILDER_VERSION, 'builder_sha256': fsha(os.path.abspath(__file__)),
       'ojlib_sha256': fsha('/mnt/project-files/wa-owner-join/tools/ojlib.py'), 'uslib_sha256': fsha(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uslib.py')),
       'field_list_sha256': fsha(fields_path), 'slice_list_sha256': fields['slice_list_sha256'], 'wa_field_list_sha256': fields['wa_field_list_sha256'],
       'link_rules': 'Prism explorer-link-visibility key v0.5: V01 applied across states (none restated, none added)', 'draft': True, 'names_no_one_as_having_done_wrong': True}
open(f'{out}/manifest.json', 'wb').write(dumps(man))
names = sorted(['manifest.json'] + ['data/' + k for k in data])
open(f'{out}/SHA256SUMS', 'w').write(''.join(f"{fsha(f'{out}/{p}')}  {p}\n" for p in names))
print(json.dumps({'rows': len(rows), 'links': len(links), 'member_rows': len(member_ix), 'seal': fsha(f'{out}/SHA256SUMS')}))
