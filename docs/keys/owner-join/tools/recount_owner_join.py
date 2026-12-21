"""Independent recount of the Washington owner join, written before the builder. Same party rows (ojlib), its own link logic
(plain dictionaries and a breadth-first search, no union-find and no row ids). Prints and writes the expected counts the key pins.
Usage: python3 -I recount_owner_join.py <fields.json> <out.json>"""
import collections, itertools, json, sys
sys.path.insert(0, '/mnt/project-files/wa-owner-join/tools')
import ojlib

fields = ojlib.load_fields(sys.argv[1]); out_path = sys.argv[2]
LANES = fields['lane_order']
rows = []
dropped = collections.Counter()
for lane in LANES:
    recs = ojlib.read_records(fields['inputs'][lane]['folder'])
    rows += ojlib.party_rows(lane, recs, fields)
rows = ojlib.keep_filter(rows, fields)
n = len(rows)
by_type = collections.Counter(r['party_type'] for r in rows)
by_lane = collections.Counter(r['lane'] for r in rows)

# ---- official IDs (V01)
idrows = collections.defaultdict(list)           # (system,value) -> row numbers
for i, r in enumerate(rows):
    for sv in r['ids']: idrows[sv].append(i)
def places(ix): return {(rows[i]['lane'], f) for i in ix for f in rows[i]['facilities']}
l1_links = {}
for sv, ix in idrows.items():
    p = places(ix)
    if len(p) >= 2: l1_links[sv] = (p, ix)
l1_cross = {sv: v for sv, v in l1_links.items() if len({l for l, _ in v[0]}) >= 2}
l1_within = {sv: v for sv, v in l1_links.items() if len({l for l, _ in v[0]}) == 1}
combo = lambda p: '+'.join(sorted({l for l, _ in p}))
res = {}
res['rows'] = n
res['rows_by_lane'] = dict(by_lane)
res['rows_by_party_type'] = dict(sorted(by_type.items()))
res['rows_with_no_name'] = sum(1 for r in rows if not r['name_as_listed'])
res['distinct_official_ids_by_system'] = dict(sorted(collections.Counter(sv[0] for sv in idrows).items()))
res['l1_links'] = len(l1_links)
res['l1_cross_lane'] = len(l1_cross)
res['l1_cross_lane_by_lanes'] = dict(sorted(collections.Counter(combo(v[0]) for v in l1_cross.values()).items()))
res['l1_cross_lane_by_system'] = dict(sorted(collections.Counter(sv[0] for sv in l1_cross).items()))
res['l1_within_lane_by_lane'] = dict(sorted(collections.Counter(combo(v[0]) for v in l1_within.values()).items()))
res['l1_within_lane_by_system'] = dict(sorted(collections.Counter(sv[0] for sv in l1_within).items()))
res['l1_member_rows_cross_lane'] = len({i for v in l1_cross.values() for i in v[1]})
res['l1_member_rows_within_lane'] = len({i for v in l1_within.values() for i in v[1]})

# ---- components of the official-ID graph (breadth-first)
adj = collections.defaultdict(set)
for sv, ix in idrows.items():
    for a, b in itertools.combinations(sorted(set(ix)), 2) if len(set(ix)) < 60 else [(min(ix), j) for j in set(ix)]:
        adj[a].add(b); adj[b].add(a)
comp = [None] * n; ncomp = 0
for s in range(n):
    if comp[s] is not None: continue
    comp[s] = ncomp; q = [s]
    while q:
        x = q.pop()
        for y in adj[x]:
            if comp[y] is None: comp[y] = ncomp; q.append(y)
    ncomp += 1
res['components'] = ncomp

# ---- names (V03 inside a record, V04 across records) and name + address (V02, V02b)
byname = collections.defaultdict(list)
for i, r in enumerate(rows):
    k = ojlib.name_key(r['name_as_listed'])
    if k: byname[k].append(i)
def addr_ok(r):
    a = r['address']
    if not a or not ojlib.zip5(a['zip']): return False
    return bool(a['street'].strip())
pub_v02 = pub_v02b = name_only = 0; name_rows = set(); pub_rows = set()
nm_by_lanes = collections.Counter(); pub_by_lanes = collections.Counter()
for k, ix in byname.items():
    lanes = {rows[i]['lane'] for i in ix}; cs = {comp[i] for i in ix}
    if len(lanes) < 2 or len(cs) < 2: continue
    hit02 = hit02b = False
    for a, b in itertools.combinations(ix, 2):
        ra, rb = rows[a], rows[b]
        if ra['lane'] == rb['lane'] or comp[a] == comp[b] or not (addr_ok(ra) and addr_ok(rb)): continue
        if ojlib.zip5(ra['address']['zip']) != ojlib.zip5(rb['address']['zip']): continue
        sa, sb = ra['address']['street'], rb['address']['street']
        pa, pb = ojlib.po_box(sa), ojlib.po_box(sb)
        if (pa and pa == pb) or (not pa and not pb and ojlib.street_v02(sa) == ojlib.street_v02(sb)): hit02 = True
        elif not pa and not pb:
            xa, xb = ojlib.street_v02b(sa), ojlib.street_v02b(sb)
            if xa and xa == xb and xa.split()[0] == ojlib.street_v02b(sb).split()[0]: hit02b = True
    c = '+'.join(sorted(lanes)); name_rows |= set(ix)
    if hit02: pub_v02 += 1; pub_by_lanes[c] += 1
    elif hit02b: pub_v02b += 1; pub_by_lanes[c] += 1
    else: name_only += 1; nm_by_lanes[c] += 1
res['name_groups_cross_lane'] = pub_v02 + pub_v02b + name_only
res['name_groups_public_v02'] = pub_v02
res['name_groups_public_v02b'] = pub_v02b
res['name_groups_name_only_admin'] = name_only
res['name_groups_name_only_by_lanes'] = dict(sorted(nm_by_lanes.items()))
res['name_groups_public_by_lanes'] = dict(sorted(pub_by_lanes.items()))
res['name_group_member_rows'] = len(name_rows)

# ---- address only (V09): same street + ZIP5 (or PO box + ZIP5), different names, different components, two lanes
byaddr = collections.defaultdict(list)
for i, r in enumerate(rows):
    if not addr_ok(r): continue
    z = ojlib.zip5(r['address']['zip']); po = ojlib.po_box(r['address']['street'])
    byaddr[('PO ' + po if po else ojlib.street_v02(r['address']['street']), z)].append(i)
ao = 0; ao_rows = set(); ao_by = collections.Counter()
for k, ix in byaddr.items():
    if len({rows[i]['lane'] for i in ix}) < 2 or len({comp[i] for i in ix}) < 2: continue
    if len({ojlib.name_key(rows[i]['name_as_listed']) for i in ix}) < 2: continue
    ao += 1; ao_rows |= set(ix); ao_by['+'.join(sorted({rows[i]['lane'] for i in ix}))] += 1
res['address_only_groups'] = ao
res['address_only_groups_by_lanes'] = dict(sorted(ao_by.items()))
res['address_only_member_rows'] = len(ao_rows)
res['rows_with_street_and_zip'] = sum(1 for r in rows if addr_ok(r) and ojlib.zip5(r['address']['zip']))
json.dump(res, open(out_path, 'w'), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
