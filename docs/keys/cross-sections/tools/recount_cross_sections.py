"""Independent recount for the cross-section (spine) editions answer key.

Reads ONLY sealed slice files, checks each file it reads against the slice's SHA256SUMS,
checks seal = sha256(SHA256SUMS) against the slice list, and counts.
Written before any builder exists. Usage: python3 -I recount_cross_sections.py <slices.json> <out.json>
"""
import hashlib, json, os, sys, zipfile, collections
B = '/mnt/project-files/export-format/bundles'
sha = lambda b: hashlib.sha256(b).hexdigest()

class Slice:
    def __init__(self, s):
        self.__dict__.update(s)
        d = f"{B}/{s['folder']}"
        self.zip = None if os.path.isdir(d + '/bundle/data') else zipfile.ZipFile(d + '/bundle.zip')
        self.dir = d + '/bundle'
        self.sums = dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in self.raw('SHA256SUMS', check=False).decode().splitlines() if l.strip())
        got = sha(self.raw('SHA256SUMS', check=False))
        if got != s['seal']:
            raise SystemExit(f"seal mismatch {s['folder']}: {got} != {s['seal']}")
    def raw(self, name, check=True):
        b = self.zip.read(name) if self.zip else open(f'{self.dir}/{name}', 'rb').read()
        if check and sha(b) != self.sums[name]:
            raise SystemExit(f'{self.folder}: {name} does not match SHA256SUMS')
        return b
    def js(self, name): return json.loads(self.raw(name))

def main(slices_path, out_path):
    L = json.load(open(slices_path))
    per = collections.defaultdict(list)         # spine -> slice blocks
    ids = collections.defaultdict(lambda: collections.defaultdict(set))  # (spine,ks,kv) -> (lane,jur) -> entities
    missing = collections.defaultdict(list)
    readings = collections.defaultdict(collections.Counter)  # spine -> sha256(reading text) -> slices declaring it
    names = {}
    for s in L['slices']:
        sl = Slice(s)
        si = sl.js('data/slim_index.json'); rows = sl.js('data/spine.json')
        for e in si.get('entities', []):
            names[(s['lane'], e['entity_id'])] = e.get('name_as_listed')
        decl = si.get('spines', {})
        by = collections.defaultdict(collections.Counter)
        for r in rows:
            c = by[r['spine_id']]; c['rows'] += 1; c[r['label']] += 1; c['vis_' + r['visibility']] += 1
            if r['label'] == 'official_id':
                ids[(r['spine_id'], r['key_system'], r['key_value'])][(s['lane'], s['jurisdiction'])].add(r['entity_id'])
        for sp in sorted(set(decl) | set(by)):
            d = decl.get(sp, {}); c = by[sp]
            blk = {'folder': s['folder'], 'lane': s['lane'], 'jurisdiction': s['jurisdiction'], 'seal': s['seal'],
                   'role': s['role'], 'declared_rows': d.get('rows'), 'counted_rows': c['rows'],
                   'official_id_rows': c['official_id'], 'name_only_rows': c['shared_detail_not_identity'],
                   'public_rows': c['vis_public'], 'admin_rows': c['vis_admin'],
                   'population_total': d.get('population_total'), 'population_unit': d.get('population_unit'),
                   'declared': sp in decl}
            per[sp].append(blk)
            if isinstance(d.get('reading'), str): readings[sp][sha(d['reading'].encode())] += 1
    lanes_all = sorted({s['lane'] for s in L['slices']})
    out = {'slice_list_sha256': sha(open(slices_path, 'rb').read()), 'spines': {}}
    for sp, blks in sorted(per.items()):
        cross_lane, cross_state = [], []
        for (s2, ks, kv), m in sorted(ids.items()):
            if s2 != sp: continue
            if len({l for l, j in m}) > 1: cross_lane.append(f'{ks}:{kv}')
            if len({j for l, j in m}) > 1: cross_state.append(f'{ks}:{kv}')
        t = collections.Counter()
        for b in blks:
            for k in ('counted_rows', 'official_id_rows', 'name_only_rows', 'public_rows', 'admin_rows'): t[k] += b[k]
        out['spines'][sp] = {
            'slices_declaring': sum(b['declared'] for b in blks),
            'declared_equals_counted_everywhere': all((b['declared_rows'] or 0) == b['counted_rows'] for b in blks),
            'jurisdictions': sorted({b['jurisdiction'] for b in blks if b['declared']}),
            'lanes': sorted({b['lane'] for b in blks if b['declared']}),
            'lanes_not_declaring': [l for l in lanes_all if l not in {b['lane'] for b in blks if b['declared']}],
            'totals': dict(t),
            'distinct_official_ids': len({(ks, kv) for (s2, ks, kv) in ids if s2 == sp}),
            'cross_lane_ids': len(cross_lane), 'cross_lane_sha256': sha('\n'.join(cross_lane).encode()), 'cross_lane_first': cross_lane[:3],
            'cross_state_ids': len(cross_state), 'cross_state_sha256': sha('\n'.join(cross_state).encode()), 'cross_state_first': cross_state[:3],
            'readings_declared': dict(sorted(readings[sp].items())),
            'per_slice': blks}
    # WA proof (deep slices only)
    wa = {}
    for s in L['slices']:
        if s['role'] != 'wa_proof': continue
        rows = Slice(s).js('data/spine.json')
        for sp in sorted({r['spine_id'] for r in rows}):
            rr = [r for r in rows if r['spine_id'] == sp]
            wa[f"{s['lane']}:{sp}"] = {'rows': len(rr), 'entities': len({r['entity_id'] for r in rr}),
                                      'official_ids': len({(r['key_system'], r['key_value']) for r in rr if r['label'] == 'official_id'})}
    ec = {r for (s2, ks, kv), m in ids.items() if s2 == 'prescriber' for r in [kv] if ('ec', 'WA') in m and ('mh', 'WA') in m}
    wa['prescriber_npis_in_both_wa_lanes'] = sorted(ec)
    out['wa_proof'] = wa
    json.dump(out, open(out_path, 'w'), indent=1, sort_keys=True)

if __name__ == '__main__':
    main(*sys.argv[1:])
