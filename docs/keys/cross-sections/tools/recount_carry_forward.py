"""Carry-forward recount for a new version of the cross-section editions.

For each spine that has a sealed earlier edition: reads that edition's rows (after checking its
SHA256SUMS and seal), reads the same spine's rows from the new slice list's slices (each file checked
against its slice's SHA256SUMS), and counts, by (lane, jurisdiction, slice role, spine_row_id):
kept identical, kept with a changed row object, no longer in any slice, and new. A row that is gone
but whose record (record_id, key system, key value) is carried under another entity in the same place
is counted as re-keyed by the slice, and listed.
From version 4 of the editions: a row that is gone but whose slice carries, in the same place, a row equal to it in
every field except name_as_listed, spine_row_id, record_id and doc_id (the slice re-issued the row, for example
with a name filled in) is counted first as re-issued by the slice, split by same record id and new record id.
Re-keyed is then counted among the rest only, and gone_unexplained is what neither explains.
Written before the builder is changed. Shares no code with the builder.
Usage: python3 -I recount_carry_forward.py <new slices.json> <previous editions parent dir> <previous seals json> <out.json>
<previous seals json>: {"<spine_id>": {"edition": "<folder>", "seal": "<sha256>"}}"""
import collections, gzip, hashlib, json, os, sys, zipfile
B = '/mnt/project-files/export-format/bundles'
sha = lambda b: hashlib.sha256(b).hexdigest()
SL = json.load(open(sys.argv[1])); prev_root = sys.argv[2]; PREV = json.load(open(sys.argv[3]))
def slice_rows(s):
    d = f"{B}/{s['folder']}"
    if os.path.isdir(d + '/bundle/data'):
        sums = open(d + '/bundle/SHA256SUMS', 'rb').read(); b = open(d + '/bundle/data/spine.json', 'rb').read()
    else:
        z = zipfile.ZipFile(d + '/bundle.zip'); sums = z.read('SHA256SUMS'); b = z.read('data/spine.json')
    if sha(sums) != s['seal']: raise SystemExit('seal mismatch ' + s['folder'])
    if dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in sums.decode().splitlines())['data/spine.json'] != sha(b): raise SystemExit('spine.json mismatch ' + s['folder'])
    return json.loads(b)
new = collections.defaultdict(dict)
for s in SL['slices']:
    for r in slice_rows(s):
        k = (s['lane'], s['jurisdiction'], s['role'], r['spine_row_id'])
        if k in new[r['spine_id']] and new[r['spine_id']][k] != r: raise SystemExit(f'two different rows under {k}')
        new[r['spine_id']][k] = r
out = {'new_slice_list_sha256': sha(open(sys.argv[1], 'rb').read()), 'spines': {}}
for sp in sorted(new.keys() | PREV.keys()):
    p = PREV.get(sp)
    if not p:
        out['spines'][sp] = {'previous_edition': None, 'new_rows': len(new[sp])}; continue
    d = f"{prev_root}/{p['edition']}/bundle"; sums = open(d + '/SHA256SUMS', 'rb').read()
    if sha(sums) != p['seal']: raise SystemExit('previous edition seal mismatch ' + p['edition'])
    for l in sums.decode().splitlines():
        h, f = l.split('  ', 1)
        if sha(open(f'{d}/{f}', 'rb').read()) != h: raise SystemExit(f'{p["edition"]}: {f} != SHA256SUMS')
    old = {}
    for l in gzip.open(d + '/data/rows.jsonl.gz', 'rt', encoding='utf-8'):
        x = json.loads(l); old[(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id'])] = x['row']
    N = new[sp]
    same = sum(1 for k, r in old.items() if N.get(k) == r)
    changed = sorted(k for k, r in old.items() if k in N and N[k] != r)
    gone = sorted(k for k in old if k not in N)
    added = sorted(k for k in N if k not in old)
    # re-issued by the slice: same place, row equal except the four fields a re-issue changes
    REISSUE = ('name_as_listed', 'spine_row_id', 'record_id', 'doc_id')
    sig = lambda k, r: json.dumps([k[0], k[1], k[2], {f: v for f, v in r.items() if f not in REISSUE}], sort_keys=True)
    pool = collections.defaultdict(list)
    for k in added: pool[sig(k, N[k])].append(k)
    reissued = {}
    for same_record in (True, False):       # pair rows that kept their record id first
        for k in gone:
            if k in reissued: continue
            c = pool.get(sig(k, old[k]), [])
            j = next((i for i, a_ in enumerate(c) if (N[a_]['record_id'] == old[k]['record_id']) or not same_record), None)
            if j is not None: reissued[k] = c.pop(j)
    used = set(reissued.values())
    rec = collections.defaultdict(set)
    for k in added:
        if k not in used: rec[(k[0], k[1], k[2], N[k]['record_id'], N[k]['key_system'], N[k]['key_value'])].add(N[k]['entity_id'])
    rekeyed = sorted((k, old[k]['entity_id'], sorted(rec[(k[0], k[1], k[2], old[k]['record_id'], old[k]['key_system'], old[k]['key_value'])])) for k in gone if k not in reissued and rec.get((k[0], k[1], k[2], old[k]['record_id'], old[k]['key_system'], old[k]['key_value'])))
    out['spines'][sp] = {'previous_edition': p['edition'], 'previous_seal': p['seal'], 'previous_rows': len(old), 'new_rows': len(N),
                         'kept_identical': same, 'kept_changed': len(changed), 'gone': len(gone), 'added': len(added),
                         'gone_re_keyed_by_slice': len(rekeyed), 'gone_re_keyed_entities': sorted({f'{k[0]}:{k[1]} {a} -> {",".join(b)}' for k, a, b in rekeyed}),
                         'gone_reissued_by_slice': len(reissued), 'gone_reissued_same_record': sum(1 for k, a_ in reissued.items() if N[a_]['record_id'] == old[k]['record_id']),
                         'gone_reissued_new_record': sum(1 for k, a_ in reissued.items() if N[a_]['record_id'] != old[k]['record_id']),
                         'gone_reissued_name_filled': sum(1 for k, a_ in reissued.items() if not (old[k].get('name_as_listed') or '') and (N[a_].get('name_as_listed') or '')),
                         'gone_reissued_name_changed': sum(1 for k, a_ in reissued.items() if (old[k].get('name_as_listed') or '') and (N[a_].get('name_as_listed') or '') != old[k]['name_as_listed']),
                         'gone_reissued_by_place': dict(sorted(collections.Counter(f'{k[0]}:{k[1]}' for k in reissued).items())),
                         'gone_reissued_sha256': sha('\n'.join('|'.join(k) + '>' + reissued[k][3] for k in sorted(reissued)).encode()),
                         'gone_unexplained': len(gone) - len(reissued) - len(rekeyed), 'added_new': len(added) - len(reissued) - len(rekeyed),
                         'gone_by_place': dict(sorted(collections.Counter(f'{l}:{j}' for l, j, _, _ in gone).items())),
                         'added_by_place': dict(sorted(collections.Counter(f'{l}:{j}' for l, j, _, _ in added).items())),
                         'changed_by_place': dict(sorted(collections.Counter(f'{l}:{j}' for l, j, _, _ in changed).items())),
                         'gone_sha256': sha('\n'.join('|'.join(k) for k in gone).encode()),
                         'previous_rows_file_sha256': sha(open(d + '/data/rows.jsonl.gz', 'rb').read())}
json.dump(out, open(sys.argv[4], 'w'), indent=1, sort_keys=True)
for sp, v in out['spines'].items(): print(sp, {k: v[k] for k in v if k in ('previous_rows', 'new_rows', 'kept_identical', 'kept_changed', 'gone', 'gone_reissued_by_slice', 'gone_reissued_same_record', 'gone_reissued_new_record', 'gone_reissued_name_filled', 'gone_reissued_name_changed', 'gone_re_keyed_by_slice', 'gone_unexplained', 'added', 'added_new')})
