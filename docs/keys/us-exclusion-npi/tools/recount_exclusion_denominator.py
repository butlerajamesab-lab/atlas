"""Independent recount, before any builder (Prism exclusions key v0.5 X14, XT04): the prescriber population the exclusion matches are counted against.
Distinct 10-digit Prscrbr_NPI of stream partd_prescriber_2024 in every mental health and pharmacy slice, nationally and by state and lane.
Usage: python3 -I recount_exclusion_denominator.py <slices.json> <out.json>"""
import collections, json, multiprocessing, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uslib
slices = [s for s in json.load(open(sys.argv[1]))['slices'] if s['lane'] in ('mh', 'ph')]
def one(s):
    n = set(); streams = collections.Counter()
    for r in uslib.read_records(s['folder']):
        streams[r['stream']] += 1
        if r['stream'] == 'partd_prescriber_2024':
            v = str(r['fields'].get('Prscrbr_NPI', '')).strip()
            if re.fullmatch(r'\d{10}', v): n.add(v)
    return s['folder'], s['lane'], s['jurisdiction'], sorted(n), dict(streams)
if __name__ == '__main__':
    with multiprocessing.Pool(3) as p: res = p.map(one, slices, chunksize=1)
    by = collections.defaultdict(set); lane = collections.defaultdict(set); per = []
    for f, l, j, n, st in res:
        by[j] |= set(n); lane[l] |= set(n); per.append({'folder': f, 'lane': l, 'jurisdiction': j, 'prescriber_npis': len(n)})
    allp = set().union(*lane.values())
    out = {'slices_read': len(res), 'distinct_partd_prescriber_npis_nationally': len(allp), 'by_lane': {k: len(v) for k, v in lane.items()}, 'states_with_prescribers': len(by),
           'by_state_distinct': {k: len(v) for k, v in sorted(by.items())}, 'sum_of_state_distinct': sum(len(v) for v in by.values()), 'per_slice': per}
    json.dump(out, open(sys.argv[2], 'w'), indent=1, sort_keys=True); print(json.dumps({k: v for k, v in out.items() if k not in ('by_state_distinct', 'per_slice')}))
