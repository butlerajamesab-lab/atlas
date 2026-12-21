"""Builder for the Washington owner join (builder version 0.1.0). Reads the four sealed Washington slices named in the field list,
makes party rows (ojlib), links them by the Prism link key v0.5 rules (V01, V02, V02b, V04, V09; none restated, none added), and writes one
sealed bundle. Read-only on the slices. No network. Deterministic: two builds are byte identical.
Usage: python3 -I build_owner_join.py <fields.json> <key.json> <gaps.json> <law_quotes.json> <law_dir> <out_bundle_dir> [--expect recount.json]"""
import collections, gzip, hashlib, io, itertools, json, os, re, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ojlib

BUILDER_VERSION = '0.1.0'
fields_path, key_path, gaps_path, law_path, law_dir, out = sys.argv[1:7]
expect = sys.argv[sys.argv.index('--expect') + 1] if '--expect' in sys.argv else None
fields = ojlib.load_fields(fields_path); key = json.load(open(key_path))
sha = lambda b: hashlib.sha256(b).hexdigest()
fsha = lambda p: sha(open(p, 'rb').read())
LANES = fields['lane_order']

# ---- inputs: each slice must hash to its pinned seal
seals = {}
for lane in LANES:
    inp = fields['inputs'][lane]
    s = ojlib.seal_of(inp['folder'])
    if s != inp['seal']: sys.exit(f"seal mismatch for {inp['folder']}: {s} != {inp['seal']}")
    seals[lane] = s

# ---- party rows
rows = []; ents = {}
for lane in LANES:
    folder = fields['inputs'][lane]['folder']
    rows += ojlib.party_rows(lane, ojlib.read_records(folder), fields)
    for e in json.load(open(f'{ojlib.BUNDLES}/{folder}/bundle/data/entities.json')):
        ents.setdefault(e['entity_id'], e['name_as_listed'])
rows = ojlib.keep_filter(rows, fields)
for r in rows:
    r['party_id'] = sha(f"{r['party_type']}|{r['record_id']}|{r['list_position']}".encode())
    r['ids'] = [list(x) for x in r['ids']]
if len({r['party_id'] for r in rows}) != len(rows): sys.exit('party ids are not unique')
n = len(rows)

# ---- official IDs (V01): an ID on rows at two or more places (a place is a lane and a facility)
by_id = collections.defaultdict(list)
for i, r in enumerate(rows):
    for s, v in r['ids']: by_id[(s, v)].append(i)
links = []
parent = list(range(n))
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for sv, ix in by_id.items():
    for j in ix[1:]:
        a, b = find(ix[0]), find(j)
        if a != b: parent[max(a, b)] = min(a, b)
comp = [find(i) for i in range(n)]
facs_used = set()
def places_of(ix): return sorted({(rows[i]['lane'], f) for i in ix for f in rows[i]['facilities']})
for sv in sorted(by_id):
    ix = sorted(set(by_id[sv])); pl = places_of(ix)
    if len(pl) < 2: continue
    facs_used |= set(pl)
    links.append({'level': 'official_id', 'label': 'official_id', 'visibility': 'public', 'reason': '', 'key': f'{sv[0]}:{sv[1]}',
                  'id_system': sv[0], 'id_value': sv[1], 'members': [rows[i]['party_id'] for i in ix], 'places': [list(p) for p in pl],
                  'lanes': sorted({p[0] for p in pl}), 'cross_lane': len({p[0] for p in pl}) >= 2})

# ---- names (V04), name and address (V02, V02b), address only (V09): only across separate filings (different components) and lanes
def addr_ok(r):
    a = r['address']
    return bool(a and a['street'].strip() and ojlib.zip5(a['zip']))
by_name = collections.defaultdict(list)
for i, r in enumerate(rows):
    k = ojlib.name_key(r['name_as_listed'])
    if k: by_name[k].append(i)
def street_match(ra, rb):
    sa, sb = ra['address']['street'], rb['address']['street']
    pa, pb = ojlib.po_box(sa), ojlib.po_box(sb)
    if pa or pb: return 'v02' if pa and pa == pb else ''
    if ojlib.street_v02(sa) == ojlib.street_v02(sb): return 'v02'
    xa, xb = ojlib.street_v02b(sa), ojlib.street_v02b(sb)
    return 'v02b' if xa and xa == xb else ''
for k in sorted(by_name):
    ix = by_name[k]
    if len({rows[i]['lane'] for i in ix}) < 2 or len({comp[i] for i in ix}) < 2: continue
    hit = ''
    for a, b in itertools.combinations(ix, 2):
        ra, rb = rows[a], rows[b]
        if ra['lane'] == rb['lane'] or comp[a] == comp[b] or not (addr_ok(ra) and addr_ok(rb)): continue
        if ojlib.zip5(ra['address']['zip']) != ojlib.zip5(rb['address']['zip']): continue
        m = street_match(ra, rb)
        if m == 'v02': hit = 'v02'; break
        if m == 'v02b': hit = 'v02b'
    pl = places_of(ix); facs_used |= set(pl)
    base = {'key': k, 'members': [rows[i]['party_id'] for i in ix], 'places': [list(p) for p in pl],
            'lanes': sorted({rows[i]['lane'] for i in ix}), 'cross_lane': True, 'id_system': '', 'id_value': ''}
    if hit: links.append(dict(base, level='name_and_address', label='name_and_address_as_listed', visibility='public', reason=hit))
    else: links.append(dict(base, level='name_only', label='shared_detail_not_identity', visibility='admin', reason='name_only'))
by_addr = collections.defaultdict(list)
for i, r in enumerate(rows):
    if addr_ok(r):
        po = ojlib.po_box(r['address']['street'])
        by_addr[('PO ' + po if po else ojlib.street_v02(r['address']['street']), ojlib.zip5(r['address']['zip']))].append(i)
for k in sorted(by_addr):
    ix = by_addr[k]
    if len({rows[i]['lane'] for i in ix}) < 2 or len({comp[i] for i in ix}) < 2: continue
    if len({ojlib.name_key(rows[i]['name_as_listed']) for i in ix}) < 2: continue
    pl = places_of(ix); facs_used |= set(pl)
    links.append({'level': 'address_only', 'label': 'shared_detail_not_identity', 'visibility': 'admin', 'reason': 'address_only',
                  'key': f'{k[0]}|{k[1]}', 'id_system': '', 'id_value': '', 'members': [rows[i]['party_id'] for i in ix],
                  'places': [list(p) for p in pl], 'lanes': sorted({rows[i]['lane'] for i in ix}), 'cross_lane': True})
order = {'official_id': 0, 'name_and_address': 1, 'name_only': 2, 'address_only': 3}
links.sort(key=lambda l: (order[l['level']], l['key']))
for l in links: l['link_id'] = sha(f"{l['level']}|{l['key']}".encode())

# ---- totals (counted here, from the links just made)
oid = [l for l in links if l['level'] == 'official_id']
cross = [l for l in oid if l['cross_lane']]; within = [l for l in oid if not l['cross_lane']]
pid = {r['party_id']: i for i, r in enumerate(rows)}
cnt = lambda it: dict(sorted(collections.Counter(it).items()))
mem = lambda ls: len({m for l in ls for m in l['members']})
nm = [l for l in links if l['level'] == 'name_only']; pa = [l for l in links if l['level'] == 'name_and_address']
ao = [l for l in links if l['level'] == 'address_only']
totals = {
    'rows': n, 'rows_by_lane': cnt(r['lane'] for r in rows), 'rows_by_party_type': cnt(r['party_type'] for r in rows),
    'rows_with_no_name': sum(1 for r in rows if not r['name_as_listed']),
    'distinct_official_ids_by_system': cnt(sv[0] for sv in by_id),
    'l1_links': len(oid), 'l1_cross_lane': len(cross),
    'l1_cross_lane_by_lanes': cnt('+'.join(l['lanes']) for l in cross), 'l1_cross_lane_by_system': cnt(l['id_system'] for l in cross),
    'l1_within_lane_by_lane': cnt('+'.join(l['lanes']) for l in within), 'l1_within_lane_by_system': cnt(l['id_system'] for l in within),
    'l1_member_rows_cross_lane': mem(cross), 'l1_member_rows_within_lane': mem(within), 'components': len(set(comp)),
    'name_groups_cross_lane': len(nm) + len(pa), 'name_groups_public_v02': sum(1 for l in pa if l['reason'] == 'v02'),
    'name_groups_public_v02b': sum(1 for l in pa if l['reason'] == 'v02b'), 'name_groups_name_only_admin': len(nm),
    'name_groups_name_only_by_lanes': cnt('+'.join(l['lanes']) for l in nm), 'name_groups_public_by_lanes': cnt('+'.join(l['lanes']) for l in pa),
    'name_group_member_rows': mem(nm + pa),
    'address_only_groups': len(ao), 'address_only_groups_by_lanes': cnt('+'.join(l['lanes']) for l in ao), 'address_only_member_rows': mem(ao),
    'rows_with_street_and_zip': sum(1 for r in rows if addr_ok(r)),
}
if expect:
    ex = json.load(open(expect)); bad = {k: (totals.get(k), v) for k, v in ex.items() if totals.get(k) != v}
    if bad: sys.exit('totals differ from the recount: ' + json.dumps(bad))

# ---- facilities (a label for each place that sits in a link)
def label(lane, f):
    base = f.split(':', 1)[1] if ':' in f else f
    if f.startswith('ccn:'): return ents.get(base, '')
    if f.startswith('county_parcel:'): return 'parcel ' + base.replace(':', ' ')
    return ents.get(f, '') or ents.get(base, '')
facilities = [{'lane': l, 'facility': f, 'label': label(l, f)} for l, f in sorted(facs_used)]

# ---- law (word for word from the pinned eCFR files)
lq = json.load(open(law_path))['ownership']; law = []
for q in lq:
    t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{law_dir}/{q['file']}", encoding='utf-8').read())).split())
    if ' '.join(q['quote'].split()) not in t: sys.exit('law quote not found: ' + q['cite'])
    law.append({'cite': q['cite'], 'quote': q['quote'], 'file': q['file'], 'file_sha256': fsha(f"{law_dir}/{q['file']}"), 'point_in_time': '2026-12-01'})
gaps = json.load(open(gaps_path))
slices = [{'lane': l, 'folder': fields['inputs'][l]['folder'], 'seal': seals[l]} for l in LANES]

# ---- write (deterministic: sorted keys, fixed gzip header)
def jl(items):
    b = io.BytesIO()
    with gzip.GzipFile(fileobj=b, mode='wb', mtime=0, compresslevel=9) as g:
        for x in items: g.write((json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n').encode())
    return b.getvalue()
dumps = lambda x: (json.dumps(x, sort_keys=True, indent=1, ensure_ascii=False) + '\n').encode()
prow = [{k: r[k] for k in ('party_id', 'party_type', 'lane', 'stream', 'record_id', 'doc_id', 'entity_id', 'list_position', 'kind', 'name_as_listed',
                           'role_as_listed', 'ids', 'address', 'facilities')} for r in rows]
data = {'parties.jsonl.gz': jl(prow), 'links.jsonl.gz': jl(links), 'facilities.json': dumps(facilities), 'totals.json': dumps(totals),
        'law.json': dumps(law), 'gaps.json': dumps(gaps), 'slices.json': dumps(slices)}
os.makedirs(f'{out}/data', exist_ok=True)
for k, v in data.items(): open(f'{out}/data/{k}', 'wb').write(v)
manifest = {'edition': os.path.basename(os.path.dirname(out.rstrip('/'))) if out.rstrip('/').endswith('bundle') else os.path.basename(out.rstrip('/')),
            'what': 'Washington cross-lane owner join: parties listed in government records, joined across elder care, mental health, housing and pharmacy by official ID (public) and by name (admin).',
            'key_id': key['key_id'], 'key_version': key['version'], 'key_sha256': fsha(key_path),
            'builder_version': BUILDER_VERSION, 'builder_sha256': fsha(os.path.abspath(__file__)), 'ojlib_sha256': fsha(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ojlib.py')),
            'field_list_sha256': fsha(fields_path), 'inputs': slices, 'link_rules': 'Prism explorer-link-visibility key v0.5: V01, V02, V02b, V04, V09 (none restated, none added)',
            'draft': True, 'names_no_one_as_having_done_wrong': True}
open(f'{out}/manifest.json', 'wb').write(dumps(manifest))
names = sorted(['manifest.json'] + ['data/' + k for k in data])
open(f'{out}/SHA256SUMS', 'w').write(''.join(f"{fsha(f'{out}/{p}')}  {p}\n" for p in names))
print(json.dumps({'rows': n, 'links': len(links), 'seal': fsha(f'{out}/SHA256SUMS')}))
