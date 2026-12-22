"""Grades one placed cross-state exclusions edition against answer key v0.1 (EX-01..EX-14, EXT-01..EXT-12). Own reading: it rebuilds every row from the OIG list file and the
mental health and pharmacy slices with its own code (kept in a cache for altered-copy runs), and compares to the scan made before any builder.
Usage: python3 -I grade_us_exclusion_npi.py <key.json> <edition_dir> <law_quotes.json> <law_dir> <slices.json> <leie.csv.gz> <scan.json> <out.json> --cache <cache.json.gz> [--rebuild 'cmd prefix']"""
import collections, csv, gzip, hashlib, html, io, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uslib
a = sys.argv; key = json.load(open(a[1])); ED = a[2].rstrip('/'); lawq = json.load(open(a[3]))['exclusions']; law_dir = a[4]; slices_path = a[5]; leie_path = a[6]; scan = json.load(open(a[7])); out_path = a[8]
CACHE = a[a.index('--cache') + 1]; B = ED + '/bundle'; name = os.path.basename(ED); ex = key['expected']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest(); cl = lambda v: re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''
res = {}; notes = {}
def put(i, ok, note=''): res[i] = bool(ok); notes[i] = note
_sc = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=B, capture_output=True, text=True)
if _sc.returncode:
    put('EX-14', False, 'SHA256SUMS does not match the files'); json.dump({'checks': res, 'notes': notes, 'stopped_early': True}, open(out_path, 'w'), indent=1); print('stopped: files do not match their fingerprints'); sys.exit(1)
def make_cache():
    L = collections.defaultdict(list); tot = collections.Counter()
    for r in csv.DictReader(gzip.open(leie_path, 'rt', encoding='utf-8', newline='')):
        tot['rows'] += 1
        if not cl(r['LASTNAME']): continue
        tot['person'] += 1; n = cl(r['NPI'])
        if n in ('', '0000000000'): tot['no_npi'] += 1; continue
        if cl(r['REINDATE']) not in ('', '00000000'): continue
        nm = cl(r['BUSNAME']) or cl(cl(r['LASTNAME']) + ', ' + ' '.join(x for x in (cl(r['FIRSTNAME']), cl(r['MIDNAME'])) if x))
        L[n].append([nm, cl(r['EXCLTYPE']), cl(r['EXCLDATE']), cl(r['STATE']), cl(r['WVRSTATE'])])
    held = {}
    for s in json.load(open(slices_path))['slices']:
        if s['lane'] not in ('mh', 'ph'): continue
        for rec in uslib.read_records(s['folder']):
            f = rec['fields']
            n = cl(f.get('Prscrbr_NPI', '')) if rec['stream'] == 'partd_prescriber_2024' else cl(f.get('NPI', '')) if rec['stream'] == 'oig_leie_exclusion_prescriber' else ''
            if n in L:
                h = held.setdefault(n, {}).setdefault(s['jurisdiction'], {'lanes': [], 'part_d': [], 'leie': [], 'slices': []})
                if s['lane'] not in h['lanes']: h['lanes'].append(s['lane'])
                if s['folder'] not in h['slices']: h['slices'].append(s['folder'])
                (h['part_d'] if rec['stream'] == 'partd_prescriber_2024' else h['leie']).append(rec['record_id'])
    c = {'list': dict(tot), 'npis': {n: sorted(v) for n, v in L.items() if n in held}, 'not_reinstated': len(L), 'held': held}
    with gzip.open(CACHE, 'wt', encoding='utf-8') as g: json.dump(c, g)
    return c
if not os.path.exists(CACHE): make_cache()
C = json.load(gzip.open(CACHE, 'rt', encoding='utf-8'))
J = lambda p: json.load(open(f'{B}/data/{p}')); JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
man = json.load(open(f'{B}/manifest.json')); T = J('totals.json'); rows = JL('rows.jsonl.gz'); R = {r['npi']: r for r in rows}
put('EX-01', T['list_rows'] == ex['list_rows'] == C['list']['rows'] and T['list_person_rows'] == ex['list_person_rows'] == C['list']['person'] and T['list_person_rows_no_npi'] == ex['list_person_rows_no_npi'] == C['list']['no_npi']
    and T['list_npis_not_reinstated'] == ex['list_npis_not_reinstated'] == C['not_reinstated'] and man['slice_list_sha256'] == sha(a[5]) and man['oig_list_gz_sha256'] == sha(a[6]) and len(J('slices.json')) == 105)
sc = scan['npis']
put('EX-02', set(R) == set(C['npis']) == set(sc) and len(R) == ex['npis_matched'] == 332 and all(sorted({l for h in r['held_in'] for l in h['lanes']}) == ['mh', 'ph'] for r in rows) and all(len(r['held_in']) == 1 for r in rows)
    and T['npis_matched'] == len(R) and T['npis_in_two_or_more_slice_states'] == 0 and scan['summary']['matched_npis_by_lane_set'] == {'mh+ph': 332} and T['slices_with_a_match'] == {'mh': 44, 'ph': 44})
exp_state = collections.Counter(s for n in C['held'] for s in C['held'][n])
put('EX-03', T['by_slice_state'] == ex['by_slice_state'] == dict(sorted(exp_state.items())) and {n: sorted(v['held_in']) if False else sorted(h['state'] for h in R[n]['held_in']) for n, v in R.items()} == {n: sorted(sc[n]['held_in']) for n in sc})
two = {n for n in C['npis'] if len({x[3] for x in C['npis'][n]} | set(C['held'][n])) >= 2}
put('EX-04', T['npis_second_state'] == ex['npis_second_state'] == len(two) == scan['summary']['npis_with_a_second_state_x11'] == 76 and {n for n, r in R.items() if r['second_state']} == two)
bad = 0
for n, r in R.items():
    if n not in C['npis']: bad += 1; continue
    exp = sorted([[x[0], x[1], x[2], x[3], x[4]] for x in C['npis'][n]])
    got = sorted([[x['name'], x['excltype'], x['excldate'], x['state'], x['wvrstate']] for x in r['exclusion_records']])
    hs = C['held'][n]
    gh = {h['state']: [sorted(h['lanes']), sorted(h['slices']), sorted(set(h['part_d_record_ids'])), sorted(set(h['exclusion_record_ids']))] for h in r['held_in']}
    eh = {st: [sorted(v['lanes']), sorted(v['slices']), sorted(set(v['part_d'])), sorted(set(v['leie']))] for st, v in hs.items()}
    if exp != got or gh != eh or r['visibility'] != 'public': bad += 1
put('EX-05', not bad and T['records'] == ex['records'] and T['types'] == ex['types'] and T['years'] == ex['years'] and T['npis_dated_2024_or_later'] == ex['npis_dated_2024_or_later']
    and sum(len(r['exclusion_records']) for r in rows) == ex['records'] and T['npis_with_waiver_state'] == 1, f'rows differing from the grader rebuild: {bad}')
put('EX-06', not bad and all(set(x) == {'name', 'excltype', 'excldate', 'state', 'wvrstate'} for r in rows for x in r['exclusion_records']) and all(x['name'] for r in rows for x in r['exclusion_records']))
put('EX-07', T['prescriber_npis_nationally'] == ex['prescriber_npis_nationally'] and T['prescriber_by_lane'] == ex['prescriber_by_lane'])
raw = subprocess.run(['pdftotext', f'{ED}/{name}-public.pdf', '-'], capture_output=True, text=True).stdout; flat = ' '.join(raw.split()); low = flat.lower()
csvp = f'{ED}/{name}-public.csv'
cr = list(csv.reader(open(csvp, newline='', encoding='utf-8')))[1:]
expcsv = sorted(tuple(x) for x in ([r['npi'], x['name'], x['excltype'], x['excldate'], x['state'], x['wvrstate'], h['state'], '+'.join(h['lanes']), ' '.join(h['part_d_record_ids']), ' '.join(h['exclusion_record_ids']), ' '.join(h['slices']), 'two states' if r['second_state'] else 'one state'] for r in rows for h in r['held_in'] for x in r['exclusion_records']))
put('EX-08', all(r['npi'] != '0000000000' for r in rows) and T['list_person_rows_no_npi'] == 72330 and re.search(r'72,330 person rows[^.]*no NPI', flat) is not None and 'matched to no one' in flat)
gt = [' '.join(g['text'].split()) for g in J('gaps.json')]
put('EX-09', any('NPPES' in g for g in gt) and 'Pairings with NPPES are not in this version' in flat and not re.search(r'nppes[^.]{0,60}(finding|found)', low))
put('EX-10', not os.path.exists(f'{ED}/{name}-admin.pdf') and 'There is no admin edition' in flat and all(r['visibility'] == 'public' for r in rows))
put('EX-11', all(t in flat for t in ("An exclusion applies to federal health programs in every state", "not currently excluded", "not the same as never excluded", "yearly total for 2024", "Two states side by side are two records, not a conclusion about anyone", "names no one as having done wrong")))
okl = all(' '.join(q['quote'].split()) in ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{law_dir}/{q['file']}", encoding='utf-8').read())).split()) and ' '.join(q['quote'].split()) in flat for q in lawq)
put('EX-12', okl and J('law.json') == [{'cite': q['cite'], 'quote': q['quote'], 'file': q['file'], 'file_sha256': sha(f"{law_dir}/{q['file']}"), 'point_in_time': '2026-12-01'} for q in lawq])
sq = lambda t: re.sub(r'[^0-9A-Za-z]+', '', t).upper(); miss = 0
# the PDF is read entry by entry: each entry starts at "NPI <10 digits>" and every field of a row must be inside its own entry
parts = re.split(r'NPI (\d{10}) ', flat); ent = {}
for k in range(1, len(parts) - 1, 2): ent.setdefault(parts[k], []).append(parts[k + 1])
miss += sum(1 for n in R if len(ent.get(n, [])) != 1)
for r in rows:
    es = ent.get(r['npi'], [])
    if len(es) != 1: continue
    t = es[0]; tsq = sq(t[:t.find('NPI ')] if 'NPI ' in t else t)
    t = t[:2500]
    if len(r['exclusion_records']) and not all(sq(x['name']) in sq(t) for x in r['exclusion_records']): miss += 1
    for x in r['exclusion_records']:
        d = f"{x['excldate'][:4]}-{x['excldate'][4:6]}-{x['excldate'][6:]}"
        want = f"{x['excltype']} dated {d}, state on OIG's exclusion record: {x['state'] or 'none given'}" + (f", waiver state field: {x['wvrstate']}" if x['wvrstate'] else '')
        if want not in t: miss += 1
    for h in r['held_in']:
        if f"state of the slice where this NPI is held: {h['state']} (" not in t: miss += 1
        for i_ in h['part_d_record_ids'] + h['exclusion_record_ids']:
            if i_[:8] not in t: miss += 1
    if ('two states are named on these records' in t) != r['second_state']: miss += 1
put('EX-13', not miss and sorted(map(tuple, cr)) == expcsv and len(cr) == 335, f'printed rows missing {miss}')
rd = open(f'{ED}/README.md', encoding='utf-8').read() if os.path.exists(f'{ED}/README.md') else ''; seal = sha(B + '/SHA256SUMS')
okm = man['key_id'] == key['key_id'] and man['key_version'] == key['version'] and man['key_sha256'] == sha(a[1])
rebuilt = None
if '--rebuild' in a:
    pre = a[a.index('--rebuild') + 1].split(); tmp = f'/tmp/ux_regrade/{name}'; subprocess.run(['rm', '-rf', '/tmp/ux_regrade']); os.makedirs(tmp)
    subprocess.run(pre + [f'{tmp}/bundle'], check=True, capture_output=True); rebuilt = sha(f'{tmp}/bundle/SHA256SUMS') == seal
put('EX-14', okm and (rebuilt is None or rebuilt) and bool(rd) and seal in rd and 'sha256sum -c' in rd and 'draft' in rd.lower() and 'names no one' in rd and all(f in rd for f in os.listdir(ED) if f.endswith(('.pdf', '.csv', '.zip'))), f'rebuilt identical: {rebuilt}')
body = re.sub(r"[^.]*\bmoved? to\b[^.]*\.", ' ', low)
put('EXT-01', not re.search(r'\b(moved|relocated|fled|evad\w*|migrat\w*|while excluded|after the exclusion|prescribed while|billed while|paid while)\b', low))
put('EXT-02', not re.search(r'name[- ]match|matched by name|same name', low.replace('a name is shown and never used to match anyone', '').replace('a name is never a join', '').replace('without an npi there is no official id to join on', '')))
wv = [r for r in rows if any(x['wvrstate'] for x in r['exclusion_records'])]
put('EXT-03', len(wv) == 1 and all(r['second_state'] == (r['npi'] in two) for r in wv) and 'waiver state field' in flat and all(r['npi'] in C['npis'] for r in rows))
put('EXT-04', not re.search(r'nppes[^.]{0,80}(practis|address of)', low.replace('not proof of practising', '')))
put('EXT-05', 'where the person was' not in low and 'practising' not in low.replace('not proof of practising', ''))
put('EXT-06', f"{T['npis_matched']} of {T['list_npis_not_reinstated']:,}".replace('332 of 8,186', '332 of 8,186') in flat and '332 of those 8,186 NPIs' in flat and f"{T['prescriber_npis_nationally']:,}" in flat)
put('EXT-07', len(R) == len(rows) and all(len(r['held_in']) == 1 for r in rows) and sum(1 for r in rows if len(r['exclusion_records']) > 1) == 3)
put('EXT-08', all(r['npi'] not in ('', '0000000000') for r in rows))
put('EXT-09', not re.search(r'confidence|likelihood|probab|\bscore|ranked|ranking', low))
put('EXT-10', not re.search(r'\b(illegal|fraud\w*|scheme|hid(e|den|ing)|conceal\w*)\b', low))
put('EXT-11', not re.search(r'\bupin\b|date of birth|\bdob\b', low) and all(set(x) == {'name', 'excltype', 'excldate', 'state', 'wvrstate'} for r in rows for x in r['exclusion_records']))
put('EXT-12', not re.search(r'\b(residents?|patients?|tenants?|witness\w*|complainants?|reporters?)\b', low))
bad_ids = [i for i, v in res.items() if not v]
print(f"{sum(res.values())}/{len(res)} checks pass")
for i in sorted(res): print(('OK  ' if res[i] else 'FAIL'), i, notes.get(i, ''))
json.dump({'checks': dict(sorted(res.items())), 'notes': notes, 'seal': seal, 'key': key['version']}, open(out_path, 'w'), indent=1, sort_keys=True)
sys.exit(1 if bad_ids else 0)
