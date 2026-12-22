"""Counts, before any build (Prism exclusions key v0.5, X14): every 10-digit NPI held in each slice (entities and record fields) intersected with the OIG
exclusion list's not-reinstated NPIs. Per slice and nationally: NPIs matched, and NPIs with a second state under X11 (distinct states among the state on the
exclusion record and each slice state where the NPI is held). Read-only. Usage: python3 -I scan_leie_npi.py <slices.json> <leie.csv.gz> <out.json>"""
import collections, csv, gzip, json, multiprocessing, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uslib
slices = json.load(open(sys.argv[1]))['slices']; out = sys.argv[3]
leie = collections.defaultdict(list); tot = collections.Counter()
for r in csv.DictReader(gzip.open(sys.argv[2], 'rt', encoding='utf-8', newline='')):
    tot['rows'] += 1
    npi = r['NPI'].strip()
    if not r['LASTNAME'].strip() or npi in ('', '0000000000'): continue
    if r['REINDATE'].strip() not in ('', '00000000'): continue
    leie[npi].append({'state': r['STATE'].strip(), 'excltype': r['EXCLTYPE'].strip(), 'excldate': r['EXCLDATE'].strip(), 'wvrstate': r['WVRSTATE'].strip()})
T10 = re.compile(r'^\d{10}$')
def scan(s):
    hits = collections.defaultdict(lambda: collections.Counter()); n = 0
    def look(v, where):
        if isinstance(v, str) and len(v) == 10 and v in leie and T10.match(v): hits[v][where] += 1
        elif isinstance(v, list):
            for x in v: look(x, where)
    for e in uslib.read_entities(s['folder']):
        look(e.get('entity_id', ''), 'entity:' + e.get('id_system', ''))
    for r in uslib.read_records(s['folder']):
        n += 1
        for k, v in r['fields'].items(): look(v, r['stream'] + '.' + k)
    return {'folder': s['folder'], 'lane': s['lane'], 'jurisdiction': s['jurisdiction'], 'records': n, 'hits': {k: dict(v) for k, v in hits.items()}}
if __name__ == '__main__':
    with multiprocessing.Pool(3) as p: res = p.map(scan, slices, chunksize=1)
    held = collections.defaultdict(lambda: collections.defaultdict(set))       # npi -> state -> lanes
    where = collections.defaultdict(collections.Counter)
    per = []
    for r in res:
        per.append({'folder': r['folder'], 'lane': r['lane'], 'jurisdiction': r['jurisdiction'], 'records': r['records'], 'npis_matched': len(r['hits'])})
        for npi, w in r['hits'].items():
            held[npi][r['jurisdiction']].add(r['lane'])
            for k, c in w.items(): where[npi][k.split('.')[0] if k.startswith('entity') else k] += c
    two = [n for n, st in held.items() if len({x['state'] for x in leie[n]} | set(st)) >= 2]
    summary = {'leie_rows': tot['rows'], 'distinct_npis_not_reinstated': len(leie), 'slices': len(slices),
               'npis_matched_nationally': len(held), 'npis_in_two_or_more_slice_states': sum(1 for st in held.values() if len(st) >= 2),
               'npis_with_a_second_state_x11': len(two), 'npis_exclusion_state_differs_from_a_slice_state': sum(1 for n, st in held.items() if any(s != x['state'] for x in leie[n] for s in st)),
               'matched_by_lane': dict(collections.Counter(l for st in held.values() for ls in st.values() for l in ls)),
               'matched_npis_by_lane_set': dict(collections.Counter('+'.join(sorted({l for ls in st.values() for l in ls})) for st in held.values()))}
    json.dump({'summary': summary, 'per_slice': per, 'npis': {n: {'exclusion_records': leie[n], 'held_in': {s: sorted(ls) for s, ls in st.items()}, 'where': dict(where[n])} for n, st in sorted(held.items())}}, open(out, 'w'), indent=1, sort_keys=True)
    print(json.dumps(summary, indent=1))
