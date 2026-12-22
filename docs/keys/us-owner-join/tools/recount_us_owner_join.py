"""Independent recount of the national owner join, written before the builder. Same party rows as the Washington join (ojlib reads each record by the
field list); its own link logic: dictionaries from an official ID to the set of states, lanes, rows and kinds that hold it. Streams slice by slice.
Usage: python3 -I recount_us_owner_join.py <fields.json> <out.json>"""
import collections, json, os, sys
sys.path.insert(0, '/mnt/project-files/wa-owner-join/tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ojlib, uslib
fields = json.load(open(sys.argv[1])); out_path = sys.argv[2]
base = json.load(open(fields['wa_field_list']))
assert base['party_types'] == fields['party_types'] and base['ignore_id_values'] == fields['ignore_id_values']
sl = json.load(open(fields['slice_list']))['slices']
by_type = collections.Counter(); by_lane = collections.Counter(); by_state_lane = collections.Counter()
idx = collections.defaultdict(lambda: {'states': set(), 'lanes': set(), 'kinds': set(), 'rows': 0, 'places': set()})
nrows = 0; noname = 0; withid = 0
prescr_keep = collections.defaultdict(set)
pending = []     # prescriber rows wait for the keep rule
for s in sl:
    seal = uslib.seal_of(s['folder'])
    assert seal == s['seal'], s['folder']
    rows = ojlib.party_rows(s['lane'], uslib.read_records(s['folder']), fields)
    for r in rows:
        if r['party_type'] in ('ec_prescriber', 'mh_prescriber'): pending.append((s['jurisdiction'], r)); continue
        if r['party_type'] == 'ph_owner_prescriber':
            for sy, v in r['ids']:
                if sy == 'npi': prescr_keep[sy].add(v)
        pending.append((s['jurisdiction'], r))
final = []
for st, r in pending:
    if r['party_type'] in ('ec_prescriber', 'mh_prescriber') and not any(sy == 'npi' and v in prescr_keep['npi'] for sy, v in r['ids']): continue
    final.append((st, r))
for st, r in final:
    nrows += 1; by_type[r['party_type']] += 1; by_lane[r['lane']] += 1; by_state_lane[(st, r['lane'])] += 1
    if not r['name_as_listed']: noname += 1
    if r['ids']: withid += 1
    for sy, v in r['ids']:
        e = idx[(sy, v)]; e['states'].add(st); e['lanes'].add(r['lane']); e['rows'] += 1; e['places'].add((st, r['lane'], tuple(r['facilities'])))
        if r['kind'] != 'unknown': e['kinds'].add(r['kind'])
cross = {k: e for k, e in idx.items() if len(e['states']) >= 2}
res = {'slices': len(sl), 'jurisdictions': len({s['jurisdiction'] for s in sl}), 'rows': nrows, 'rows_by_lane': dict(by_lane), 'rows_by_party_type': dict(sorted(by_type.items())),
       'rows_with_no_name': noname, 'rows_with_an_official_id': withid,
       'distinct_official_ids_by_system': dict(sorted(collections.Counter(k[0] for k in idx).items())),
       'ids_in_two_or_more_states': len(cross),
       'ids_in_two_or_more_states_by_system': dict(sorted(collections.Counter(k[0] for k in cross).items())),
       'ids_in_two_or_more_states_by_lanes': dict(sorted(collections.Counter('+'.join(sorted(e['lanes'])) for e in cross.values()).items())),
       'ids_in_two_or_more_states_by_kind': dict(sorted(collections.Counter('+'.join(sorted(e['kinds'])) or 'unknown' for e in cross.values()).items())),
       'ids_in_two_or_more_states_by_system_and_kind': dict(sorted(collections.Counter(f"{k[0]}|{'+'.join(sorted(e['kinds'])) or 'unknown'}" for k, e in cross.items()).items())),
       'ids_in_ten_or_more_states_by_kind': dict(sorted(collections.Counter('+'.join(sorted(e['kinds'])) or 'unknown' for e in cross.values() if len(e['states']) >= 10).items())),
       'ids_in_two_or_more_states_by_state_count': dict(sorted(collections.Counter(len(e['states']) for e in cross.values()).items())),
       'member_rows_of_cross_state_ids': sum(e['rows'] for e in cross.values())}
json.dump(res, open(out_path, 'w'), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
