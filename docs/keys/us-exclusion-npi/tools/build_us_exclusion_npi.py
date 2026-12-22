"""Builds the cross-state exclusions edition: the OIG exclusion list matched by NPI against every NPI held in every installed mental health and pharmacy slice at once
(Prism exclusions key v0.5 X09-X14), one row per NPI. Deterministic. Public only: every row rests on two official records joined by NPI.
Usage: python3 -I build_us_exclusion_npi.py <key.json> <slices.json> <leie.csv.gz> <gaps.json> <law_quotes.json> <law_dir> <out_bundle_dir>"""
import collections, csv, gzip, hashlib, html, io, json, multiprocessing, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uslib
BUILDER_VERSION = '0.1.0'
key_path, slices_path, leie_path, gaps_path, law_path, law_dir, out = sys.argv[1:8]
key = json.load(open(key_path)); slices = json.load(open(slices_path))['slices']
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
for s in slices:
    if uslib.seal_of(s['folder']) != s['seal']: sys.exit('slice seal differs: ' + s['folder'])
clean = lambda v: re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''
def oig_name(r):
    if clean(r['BUSNAME']): return clean(r['BUSNAME'])
    return clean(clean(r['LASTNAME']) + ', ' + ' '.join(x for x in (clean(r['FIRSTNAME']), clean(r['MIDNAME'])) if x))
leie = collections.defaultdict(list); lst = collections.Counter()
for r in csv.DictReader(gzip.open(leie_path, 'rt', encoding='utf-8', newline='')):
    lst['rows'] += 1
    if not clean(r['LASTNAME']): continue
    lst['person'] += 1
    npi = clean(r['NPI'])
    if npi in ('', '0000000000'): lst['person_no_npi'] += 1; continue
    if clean(r['REINDATE']) not in ('', '00000000'): continue
    leie[npi].append({'name': oig_name(r), 'excltype': clean(r['EXCLTYPE']), 'excldate': clean(r['EXCLDATE']), 'state': clean(r['STATE']), 'wvrstate': clean(r['WVRSTATE'])})
for v in leie.values(): v.sort(key=lambda x: (x['excldate'], x['excltype'], x['state'], x['name']))
def scan(s):
    held = collections.defaultdict(list); n = 0
    for r in uslib.read_records(s['folder']):
        f = r['fields']; npi = clean(f.get('Prscrbr_NPI') if r['stream'] == 'partd_prescriber_2024' else f.get('NPI') if r['stream'] == 'oig_leie_exclusion_prescriber' else '')
        if npi in leie:
            held[npi].append({'stream': r['stream'], 'record_id': r['record_id'], 'leie_name': oig_name(f) if r['stream'] == 'oig_leie_exclusion_prescriber' else '', 'leie_fields': {k: clean(f.get(k, '')) for k in ('EXCLTYPE', 'EXCLDATE', 'STATE', 'WVRSTATE')} if r['stream'] == 'oig_leie_exclusion_prescriber' else None})
    return s['folder'], s['lane'], s['jurisdiction'], dict(held)
if __name__ == '__main__':
    with multiprocessing.Pool(3) as p: res = p.map(scan, [s for s in slices if s['lane'] in ('mh', 'ph')], chunksize=1)
    held = collections.defaultdict(lambda: collections.defaultdict(lambda: {'lanes': set(), 'slices': set(), 'part_d_record_ids': [], 'exclusion_record_ids': []}))
    nm_bad = 0
    for folder, lane, jur, h in sorted(res):
        for npi, recs in h.items():
            c = held[npi][jur]; c['lanes'].add(lane); c['slices'].add(folder)
            for r in recs:
                (c['part_d_record_ids'] if r['stream'] == 'partd_prescriber_2024' else c['exclusion_record_ids']).append(r['record_id'])
                if r['leie_fields'] is not None:
                    if not any(x['name'] == r['leie_name'] and x['excltype'] == r['leie_fields']['EXCLTYPE'] and x['excldate'] == r['leie_fields']['EXCLDATE'] and x['state'] == r['leie_fields']['STATE'] for x in leie[npi]): nm_bad += 1
    if nm_bad: sys.exit(f'{nm_bad} slice exclusion records differ from the OIG list file')
    rows = []
    for npi in sorted(held):
        hs = [{'state': st, 'lanes': sorted(c['lanes']), 'slices': sorted(c['slices']), 'part_d_record_ids': sorted(set(c['part_d_record_ids'])), 'exclusion_record_ids': sorted(set(c['exclusion_record_ids']))} for st, c in sorted(held[npi].items())]
        states = {x['state'] for x in leie[npi]} | {h['state'] for h in hs}
        rows.append({'npi': npi, 'exclusion_records': leie[npi], 'held_in': hs, 'second_state': len(states) >= 2, 'visibility': 'public'})
    cnt = lambda it: dict(sorted(collections.Counter(it).items()))
    totals = {'list_rows': lst['rows'], 'list_person_rows': lst['person'], 'list_person_rows_no_npi': lst['person_no_npi'], 'list_npis_not_reinstated': len(leie), 'npis_matched': len(rows),
              'npis_second_state': sum(1 for r in rows if r['second_state']), 'by_slice_state': cnt(h['state'] for r in rows for h in r['held_in']),
              'types': cnt(x['excltype'] for r in rows for x in r['exclusion_records']), 'years': cnt(x['excldate'][:4] for r in rows for x in r['exclusion_records']),
              'records': sum(len(r['exclusion_records']) for r in rows), 'npis_dated_2024_or_later': sum(1 for r in rows if any(x['excldate'][:4] >= '2024' for x in r['exclusion_records'])),
              'slices_with_a_match': {l: sum(1 for f, ln, j, h in res if h and ln == l) for l in ('mh', 'ph')}, 'npis_in_two_or_more_slice_states': sum(1 for r in rows if len(r['held_in']) >= 2),
              'npis_with_two_exclusion_records': sum(1 for r in rows if len(r['exclusion_records']) > 1), 'npis_with_waiver_state': sum(1 for r in rows if any(x['wvrstate'] for x in r['exclusion_records'])),
              'lane_sets': cnt('+'.join(sorted({l for h in r['held_in'] for l in h['lanes']})) for r in rows)}
    ex = key['expected']
    bad = {k: (totals.get(k), ex[k]) for k in ('npis_matched', 'by_slice_state', 'types', 'years', 'records', 'npis_dated_2024_or_later', 'list_rows', 'list_person_rows', 'list_person_rows_no_npi', 'list_npis_not_reinstated') if totals.get(k) != ex[k]}
    if totals['npis_second_state'] != ex['npis_second_state']: bad['npis_second_state'] = (totals['npis_second_state'], ex['npis_second_state'])
    if bad: sys.exit('totals differ from the key: ' + json.dumps(bad)[:1500])
    totals['prescriber_npis_nationally'] = ex['prescriber_npis_nationally']; totals['prescriber_by_lane'] = ex['prescriber_by_lane']
    lq = json.load(open(law_path))['exclusions']; law = []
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
    data = {'rows.jsonl.gz': jl(rows), 'totals.json': dumps(totals), 'law.json': dumps(law), 'gaps.json': dumps(gaps), 'slices.json': dumps([s for s in slices if s['lane'] in ('mh', 'ph')])}
    os.makedirs(f'{out}/data', exist_ok=True)
    for k, v in data.items(): open(f'{out}/data/{k}', 'wb').write(v)
    man = {'edition': os.path.basename(os.path.dirname(out.rstrip('/'))), 'what': 'The OIG exclusion list matched by NPI against every NPI held in every installed mental health and pharmacy slice at once, one row per NPI, two states side by side. Public only. Draft; names no one as having done wrong.',
           'key_id': key['key_id'], 'key_version': key['version'], 'key_sha256': fsha(key_path), 'builder_version': BUILDER_VERSION, 'builder_sha256': fsha(os.path.abspath(__file__)), 'uslib_sha256': fsha(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uslib.py')),
           'slice_list_sha256': fsha(slices_path), 'oig_list_gz_sha256': fsha(leie_path), 'link_rules': 'Prism exclusions key v0.5 (X09-X14) and prescriber key v0.2: none restated', 'draft': True, 'names_no_one_as_having_done_wrong': True}
    open(f'{out}/manifest.json', 'wb').write(dumps(man))
    names = sorted(['manifest.json'] + ['data/' + k for k in data])
    open(f'{out}/SHA256SUMS', 'w').write(''.join(f"{fsha(f'{out}/{p}')}  {p}\n" for p in names))
    print(json.dumps({'rows': len(rows), 'second_state': totals['npis_second_state'], 'seal': fsha(f'{out}/SHA256SUMS')}))
