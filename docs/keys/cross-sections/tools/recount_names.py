"""Independent recount of the name index for the cross-section editions (version 3).

Reads ONLY sealed slice files (data/spine.json, data/records_spine.json, data/slim_index.json), each checked
against its slice's SHA256SUMS, and the field list name-index-fields-v0.1.json. For each cross-section it counts
which public rows name a party, how they fall into sections A, B and C, and which role and title words the
source records carry for them. Written before the builder is changed; shares no code with it.
Usage: python3 -I recount_names.py <slices.json> <name-index-fields.json> <out.json>
"""
import collections, hashlib, json, os, sys, zipfile
B = '/mnt/project-files/export-format/bundles'
sha = lambda b: hashlib.sha256(b).hexdigest()
SL = json.load(open(sys.argv[1])); FM = json.load(open(sys.argv[2])); OWN = set(FM['own_record_key_systems'])

def files(s, names):
    d = f"{B}/{s['folder']}"
    if os.path.isdir(d + '/bundle/data'): rd = lambda n: open(f'{d}/bundle/{n}', 'rb').read()
    else:
        z = zipfile.ZipFile(d + '/bundle.zip'); rd = z.read
    sums = rd('SHA256SUMS')
    if sha(sums) != s['seal']: raise SystemExit('seal mismatch ' + s['folder'])
    want = dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in sums.decode().splitlines() if l.strip())
    out = []
    for n in names:
        b = rd(n)
        if sha(b) != want[n]: raise SystemExit(f"{s['folder']}: {n} != SHA256SUMS")
        out.append(json.loads(b))
    return out

def details(rec):
    """[(label, source field, kind, value)] for the non-empty listed fields of one record, in list order."""
    m = FM['streams'].get(rec['stream'])
    if m is None: raise SystemExit('stream of a party row is not in the field list: ' + str(rec['stream']))
    f = rec['fields']; out = []
    for label, field, kind in m['print']:
        v = f.get(field)
        if v not in (None, ''): out.append((label, field, kind, v if isinstance(v, str) else json.dumps(v)))
    for field in m['flags']:
        if f.get(field) == 'Y': out.append(('CMS flag', field, 'pdf', 'Y'))
    return out

per = collections.defaultdict(lambda: {'party': [], 'non_party_rows': 0, 'public_rows': 0, 'admin_rows': 0, 'public_not_official': 0})
for s in SL['slices']:
    spine, recs, si = files(s, ['data/spine.json', 'data/records_spine.json', 'data/slim_index.json'])
    it = recs if isinstance(recs, list) else recs.get('records', list(recs.values()))
    rec = {r['record_id']: r for r in it}
    for r in spine:
        p = per[r['spine_id']]
        if r['visibility'] != 'public': p['admin_rows'] += 1; continue
        p['public_rows'] += 1
        if r['label'] != 'official_id': p['public_not_official'] += 1; continue
        named = bool(r.get('name_as_listed'))
        if r['key_system'] in OWN and not named: p['non_party_rows'] += 1; continue
        x = rec.get(r['record_id'])
        if x is None: raise SystemExit(f"{s['folder']}: row {r['spine_row_id']} has no record in records_spine.json")
        p['party'].append((s, r, x['stream'], details(x), [x['fields'].get(f) or '' for f in FM['streams'][x['stream']]['name_fields']]))

out = {'slice_list_sha256': sha(open(sys.argv[1], 'rb').read()), 'field_list_sha256': sha(open(sys.argv[2], 'rb').read()), 'spines': {}}
for sp, p in sorted(per.items()):
    ids = collections.defaultdict(list); B_rows = []
    for t in p['party']:
        s, r = t[0], t[1]
        if r['key_system'] in OWN: B_rows.append(t)
        else: ids[(r['key_system'], r['key_value'])].append(t)
    A = {k: v for k, v in ids.items() if any(t[1].get('name_as_listed') for t in v)}
    C = {k: v for k, v in ids.items() if k not in A}
    line = lambda t: f"{t[0]['folder']}|{t[1]['spine_row_id']}"
    dl = lambda t: line(t) + '|' + '|'.join(f'{f}={v}' for _, f, _, v in t[3])
    allp = p['party']
    lab = collections.Counter(); val = collections.defaultdict(collections.Counter)
    for t in allp:
        for label, f, kind, v in t[3]:
            lab[f'{t[2]}: {f}'] += 1
            if f in ('ROLE TEXT - OWNER',): val[f][v] += 1
    c_with_src_name = sum(1 for k, v in C.items() if any(any(n for n in t[4]) for t in v))
    out['spines'][sp] = {
        'public_rows': p['public_rows'], 'admin_rows': p['admin_rows'], 'public_rows_not_official_id': p['public_not_official'],
        'party_rows': len(allp), 'non_party_rows': p['non_party_rows'],
        'section_A_ids': len(A), 'section_A_rows': sum(len(v) for v in A.values()),
        'section_A_distinct_names': len({t[1]['name_as_listed'] for v in A.values() for t in v if t[1].get('name_as_listed')}),
        'section_B_rows': len(B_rows), 'section_B_distinct_name_texts': len({t[1]['name_as_listed'] for t in B_rows}),
        'section_C_ids': len(C), 'section_C_rows': sum(len(v) for v in C.values()),
        'section_C_ids_with_a_name_field_in_the_source_record': c_with_src_name,
        'detail_values': sum(len(t[3]) for t in allp),
        'detail_values_by_stream_field': dict(sorted(lab.items())),
        'role_text_owner_values': dict(sorted(val['ROLE TEXT - OWNER'].items())),
        'streams': dict(sorted(collections.Counter(t[2] for t in allp).items())),
        'party_rows_sha256': sha('\n'.join(sorted(line(t) for t in allp)).encode()),
        'details_sha256': sha('\n'.join(sorted(dl(t) for t in allp)).encode()),
        'source_name_fields_sha256': sha('\n'.join(sorted(line(t) + '|' + '|'.join(t[4]) for t in allp)).encode()),
        'party_rows_with_empty_name_as_listed': sum(1 for t in allp if not t[1].get('name_as_listed')),
        'section_A_ids_sha256': sha('\n'.join(sorted(f'{a}:{b}' for a, b in A)).encode()),
        'section_C_ids_sha256': sha('\n'.join(sorted(f'{a}:{b}' for a, b in C)).encode()),
        'wa_proof_party_rows': dict(sorted(collections.Counter(t[0]['lane'] for t in allp if t[0]['role'] == 'wa_proof').items())),
    }
    v = out['spines'][sp]
    print(sp, {k: v[k] for k in ('public_rows', 'party_rows', 'non_party_rows', 'section_A_ids', 'section_A_rows', 'section_B_rows', 'section_C_ids', 'section_C_rows', 'section_C_ids_with_a_name_field_in_the_source_record', 'detail_values', 'public_rows_not_official_id')})
json.dump(out, open(sys.argv[3], 'w'), indent=1, sort_keys=True, ensure_ascii=False)
