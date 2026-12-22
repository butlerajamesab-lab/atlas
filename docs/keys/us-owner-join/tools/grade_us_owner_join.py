"""Grades one placed national owner join edition against answer key v0.2 (items UJ-01..UJ-14, traps UJT-01..UJT-13). Own reading of the sources: it rebuilds every
party row from the field list with its own code and its own link logic, kept in a cache so that altered-copy runs do not read 7 GB again.
Usage: python3 -I grade_us_owner_join.py <key.json> <fields.json> <edition_dir> <law_quotes.json> <law_dir> <out.json> --cache <cache.json.gz> [--html-dir D] [--rebuild 'cmd prefix']"""
import collections, csv, gzip, hashlib, html, json, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uslib
a = sys.argv; key = json.load(open(a[1])); fields = json.load(open(a[2])); ED = a[3].rstrip('/'); lawq = json.load(open(a[4]))['ownership']; law_dir = a[5]; out_path = a[6]
CACHE = a[a.index('--cache') + 1]; B = ED + '/bundle'; name = os.path.basename(ED)
slices = json.load(open(fields['slice_list']))['slices']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest(); clean = lambda v: re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''
res = {}; notes = {}
def put(i, ok, note=''): res[i] = bool(ok); notes[i] = note

def expect_rows(lane, recs, state):
    out = {}
    for pt in fields['party_types']:
        if pt['lane'] != lane: continue
        streams = pt['stream'] if isinstance(pt['stream'], list) else [pt['stream']]
        for rec in recs:
            if rec['stream'] not in streams: continue
            f = rec['fields']; sp = pt['name']
            if 'join' in sp: names = [clean(' '.join(x for x in (clean(f.get(k, '')) for k in sp['join']) if x))]
            elif 'first_nonblank' in sp: names = [next((clean(f[k]) for k in sp['first_nonblank'] if clean(f.get(k, ''))), '')]
            elif 'field' in sp: names = [clean(f.get(sp['field'], ''))]
            else: v = f.get(sp['list']) or []; names = [clean(x) for x in (v if isinstance(v, list) else [v])]
            ids = []
            for i in pt['ids']:
                v = clean(f.get(i['field'], ''))
                if not v or v in fields['ignore_id_values']: continue
                sy = i['system'] if 'system' in i else i['system_by_side'].get(f.get(i['side_field']), '')
                if sy: ids.append([sy, v])
            fa = pt['facility']; g = lambda r_: rec['entity_id'] if r_ == 'entity_id' else f.get(r_[7:] if r_.startswith('fields.') else r_, '')
            if 'from_list' in fa: facs = [fa['prefix'] + clean(x) for x in (f.get(fa['from_list']) or [])]
            elif 'join_fields' in fa: facs = [fa['prefix'] + ':'.join(clean(f.get(k, '')) for k in fa['join_fields'])]
            else: facs = [fa['prefix'] + clean(g(fa['from']))]
            role = clean(f.get(pt['role']['field'], '')) if 'field' in pt['role'] else pt['role']['text']
            if 'prefix' in pt['role'] and role: role = pt['role']['prefix'] + role
            adr = None
            if 'address' in pt:
                ad = pt['address']; adr = {k: (clean(f.get(ad[k], '')) if ad.get(k) else '') for k in ('street', 'city', 'state', 'zip')}
                if not any(adr.values()): adr = None
            for k, nm in enumerate(names):
                if not nm and not ids: continue
                out[(pt['type'], rec['record_id'], k)] = {'party_type': pt['type'], 'lane': lane, 'state': state, 'stream': rec['stream'], 'record_id': rec['record_id'], 'list_position': k,
                    'kind': pt['kind'], 'name_as_listed': nm, 'role_as_listed': role, 'ids': ids, 'address': adr, 'facilities': facs, 'entity_id': rec['entity_id'], 'visibility': rec.get('visibility')}
    return out
def make_cache():
    allrows = {}
    for s in slices:
        allrows.update(expect_rows(s['lane'], uslib.read_records(s['folder']), s['jurisdiction']))
    keep = {v for e in allrows.values() if e['party_type'] == 'ph_owner_prescriber' for sy, v in e['ids'] if sy == 'npi'}
    for k_ in [k_ for k_, e in allrows.items() if e['party_type'] in ('ec_prescriber', 'mh_prescriber') and not any(sy == 'npi' and v in keep for sy, v in e['ids'])]: del allrows[k_]
    idst = collections.defaultdict(set); idrows = collections.defaultdict(list)
    for k_, e in allrows.items():
        for sy, v in e['ids']: idst[(sy, v)].add(e['state']); idrows[(sy, v)].append(k_)
    cross = {sv for sv, st in idst.items() if len(st) >= 2}
    members = {k_: allrows[k_] for sv in cross for k_ in idrows[sv]}
    links = {}
    for sv in cross:
        rs = [allrows[k_] for k_ in idrows[sv]]; kinds = sorted({r['kind'] for r in rs if r['kind'] != 'unknown'})
        links[f'{sv[0]}:{sv[1]}'] = {'states': sorted(idst[sv]), 'lanes': sorted({r['lane'] for r in rs}), 'kind': kinds[0] if kinds else 'unknown', 'kinds_seen': kinds, 'rows': len(set(idrows[sv])),
            'names': dict(collections.Counter(r['name_as_listed'] for r in rs if r['name_as_listed'])), 'facilities': len({(r['state'], r['lane'], f) for r in rs for f in r['facilities']})}
    tot = {'rows': len(allrows), 'rows_by_lane': dict(collections.Counter(e['lane'] for e in allrows.values())), 'rows_by_party_type': dict(sorted(collections.Counter(e['party_type'] for e in allrows.values()).items())),
           'rows_with_no_name': sum(1 for e in allrows.values() if not e['name_as_listed']), 'rows_with_an_official_id': sum(1 for e in allrows.values() if e['ids']),
           'distinct_by_system': dict(sorted(collections.Counter(sv[0] for sv in idst).items())), 'admin_visibility_rows': sum(1 for e in allrows.values() if e['visibility'] == 'admin')}
    c = {'totals': tot, 'links': links, 'members': [[list(k_), v] for k_, v in sorted(members.items())]}
    with gzip.open(CACHE, 'wt', encoding='utf-8') as g: json.dump(c, g)
    return c
if not os.path.exists(CACHE): make_cache()
C = json.load(gzip.open(CACHE, 'rt', encoding='utf-8')); EXPM = {tuple(k_): v for k_, v in C['members']}
_sc = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=B, capture_output=True, text=True)
if _sc.returncode:
    put('UJ-13', False, 'SHA256SUMS does not match the files: ' + ' '.join(l for l in _sc.stdout.splitlines() if not l.endswith('OK'))[:200])
    print('0 of 27 read: the files do not match their own fingerprints'); json.dump({'checks': res, 'notes': notes, 'stopped_early': True}, open(out_path, 'w'), indent=1); sys.exit(1)
J = lambda p: json.load(open(f'{B}/data/{p}')); JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
man = json.load(open(f'{B}/manifest.json')); T = J('totals.json'); links = JL('links.jsonl.gz'); parties = JL('parties.jsonl.gz'); P = {p['party_id']: p for p in parties}
ex = key['expected']; seal = sha(B + '/SHA256SUMS')
# UJ-01
bad = [s['folder'] for s in slices if uslib.seal_of(s['folder']) != s['seal']]
put('UJ-01', not bad and J('slices.json') == slices and sha(fields['slice_list']) == fields['slice_list_sha256'] and len(slices) == ex['slices'] and man['slice_list_sha256'] == fields['slice_list_sha256'], f'bad {bad}')
# UJ-02..UJ-07 totals: the key, the bundle and the grader's own reading agree
ct = C['totals']
put('UJ-02', T['rows'] == ex['rows'] == ct['rows'] and T['rows_by_lane'] == ex['rows_by_lane'] == ct['rows_by_lane'] and T['rows_by_party_type'] == ex['rows_by_party_type'] == ct['rows_by_party_type'])
put('UJ-03', T['rows_with_no_name'] == ex['rows_with_no_name'] == ct['rows_with_no_name'] and T['rows_with_an_official_id'] == ex['rows_with_an_official_id'] == ct['rows_with_an_official_id'])
put('UJ-04', T['distinct_official_ids_by_system'] == ex['distinct_official_ids_by_system'] == ct['distinct_by_system'] and all(l['id_value'] not in ('', '0') for l in links))
lk = {l['key']: l for l in links}
bl = 0
for k_, e in C['links'].items():
    l = lk.get(k_)
    if not l or l['states'] != e['states'] or l['lanes'] != e['lanes'] or l['kind'] != e['kind'] or len(l['members']) != e['rows'] or dict(l['names']) != e['names'] or l['facilities'] != e['facilities']: bl += 1
c5 = collections.Counter
wrong_member = sum(1 for l in links for m in l['members'] if [l['id_system'], l['id_value']] not in [list(x) for x in P[m]['ids']])
put('UJ-05', not bl and not wrong_member and set(lk) == set(C['links']) and len(links) == ex['ids_in_two_or_more_states'] and T['ids_in_two_or_more_states_by_system'] == ex['ids_in_two_or_more_states_by_system'] and T['ids_in_two_or_more_states_by_lanes'] == ex['ids_in_two_or_more_states_by_lanes']
    and all(len(l['states']) >= 2 and len(set(l['states'])) == len(l['states']) for l in links), f'link differences {bl}; members that do not carry their link ID {wrong_member}')
put('UJ-06', T['ids_in_two_or_more_states_by_kind'] == ex['ids_in_two_or_more_states_by_kind'] == dict(sorted(c5(l['kind'] for l in links).items())) and T['ids_in_two_or_more_states_by_system_and_kind'] == ex['ids_in_two_or_more_states_by_system_and_kind']
    and T['ids_in_ten_or_more_states_by_kind'] == ex['ids_in_ten_or_more_states_by_kind'] and all(len(e['kinds_seen']) <= 1 for e in C['links'].values()) and all(l['kind'] == 'unknown' for l in links if l['id_system'].startswith('hud_')))
put('UJ-07', T['ids_in_two_or_more_states_by_state_count'] == ex['ids_in_two_or_more_states_by_state_count'] and T['member_rows_of_cross_state_ids'] == ex['member_rows_of_cross_state_ids'] == sum(len(l['members']) for l in links))
put('UJ-08', not any(l['id_system'] == 'npi' for l in links) and 'npi' in T['distinct_official_ids_by_system'])
# rows field by field against the grader's own rebuild
diff = c5()
got = {(p['party_type'], p['record_id'], p['list_position']): p for p in parties}
if set(got) != set(EXPM): diff['member row set differs'] = len(set(got) ^ set(EXPM))
for k_, e in EXPM.items():
    p = got.get(k_)
    if p is None: continue
    for fld in ('kind', 'name_as_listed', 'role_as_listed', 'ids', 'address', 'facilities', 'entity_id', 'lane', 'state', 'stream'):
        if p[fld] != e[fld]: diff[fld] += 1
    if e['visibility'] == 'admin': diff['admin record'] += 1
ok_members = all(m in P for l in links for m in l['members']) and {m for l in links for m in l['members']} == set(P)
put('UJT-11', ok_members and not diff, json.dumps(diff))
put('UJT-13', not diff and ct['admin_visibility_rows'] == 0)
put('UJT-04', all(v not in ('', '0') for p in parties for sy, v in p['ids']) and all(l['id_value'] not in ('', '0') for l in links))
put('UJT-05', all(len(set(l['states'])) == len(l['states']) for l in links))
put('UJT-06', len([s for s in slices if s['jurisdiction'] == 'WA' and s['lane'] == 'mh']) == 1 and len({(s['lane'], s['jurisdiction']) for s in slices}) == len(slices))
phn = {v for p in parties if p['party_type'] == 'ph_owner_prescriber' for sy, v in p['ids'] if sy == 'npi'}
put('UJT-12', all(p['party_type'] not in ('ec_prescriber', 'mh_prescriber') or any(sy == 'npi' and v in phn for sy, v in p['ids']) for p in parties))
put('UJT-03', all(p['kind'] == {pt['type']: pt['kind'] for pt in fields['party_types']}[p['party_type']] for p in parties) and not any(l['kind'] != 'unknown' for l in links if l['id_system'].startswith('hud_')))
# renderings
HD = a[a.index('--html-dir') + 1] if '--html-dir' in a else f'{ED}/render'
hp = f'{HD}/public.html'; hpub = open(hp, encoding='utf-8').read() if os.path.exists(hp) else None
raw = subprocess.run(['pdftotext', f'{ED}/{name}-public.pdf', '-'], capture_output=True, text=True).stdout; flat = ' '.join(raw.split())
sq = lambda t: re.sub(r'[^0-9A-Za-z]+', '', t).upper(); pdfsq = sq(raw)
# UJ-09: each link's id, kind label, every name and the record ids per state (six per state at most) are in the delivered PDF
KINDW = {'individual': 'person', 'organization': 'company', 'unknown': 'person or company not given'}
miss = c5(); by_state = {}
for l in links:
    if f"{l['id_system']} {l['id_value']}" not in flat: miss['id'] += 1; continue
    for n_, _c in l['names']:
        if sq(n_) not in pdfsq: miss['name'] += 1
    by = collections.defaultdict(list)
    for m in l['members']: by[P[m]['state']].append(P[m])
    for st, rs in by.items():
        rs = sorted(rs, key=lambda p: (p['lane'], p['record_id']))
        for p in rs[:6]:
            if p['record_id'][:8] not in raw: miss['rid8'] += 1
csv_path = f'{ED}/{name}-public.csv.zip'
import io
if os.path.exists(csv_path):
    z = zipfile.ZipFile(csv_path); cr = list(csv.reader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8'))))
else:
    cr = list(csv.reader(open(f'{ED}/{name}-public.csv', newline='', encoding='utf-8')))
cr = cr[1:]
LANE = {'ec': 'Elder care', 'mh': 'Mental health', 'ho': 'Housing', 'ph': 'Pharmacy'}
fmap = {(f_['state'], f_['lane'], f_['facility']): f_['label'] for f_ in J('facilities.json')}
expcsv = []
for l in links:
    for m in l['members']:
        p = P[m]; expcsv.append((l['id_system'], l['id_value'], l['kind'], p['state'], LANE[p['lane']], p['party_type'], p['name_as_listed'] or 'the source lists no name for this ID', p['role_as_listed'], '; '.join(p['facilities']), '; '.join(fmap.get((p['state'], p['lane'], x)) or x for x in p['facilities']), p['record_id']))
put('UJ-09', not miss and sorted(map(tuple, cr)) == sorted(expcsv) and len(cr) == T['member_rows_of_cross_state_ids'] and (hpub is None or all(f"{KINDW[l['kind']]}" in hpub for l in links[:50])), json.dumps(miss))
txt = flat.lower()
_g1 = ' '.join(J('gaps.json')[0]['text'].split()).lower()
txt_nogap = txt.replace(_g1, ' ')
put('UJ-10', 'there is no admin edition' in txt and not os.path.exists(f'{ED}/{name}-admin.pdf') and 'name-only' not in txt_nogap and 'name-only' in txt)
okl = all(' '.join(q['quote'].split()) in ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{law_dir}/{q['file']}", encoding='utf-8').read())).split()) and ' '.join(q['quote'].split()) in flat for q in lawq)
put('UJ-11', okl and J('law.json') == [{'cite': q['cite'], 'quote': q['quote'], 'file': q['file'], 'file_sha256': sha(f"{law_dir}/{q['file']}"), 'point_in_time': '2026-12-01'} for q in lawq])
gt = [' '.join(g['text'].split()) for g in J('gaps.json')]
put('UJ-12', len(gt) == 7 and all(g in flat for g in gt))
r = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=B, capture_output=True, text=True)
okm = (man['key_id'] == key['key_id'] and man['key_version'] == key['version'] and man['field_list_sha256'] == sha(a[2]) and not r.returncode and man['slice_list_sha256'] == fields['slice_list_sha256'] and len(man['builder_sha256']) == 64)
rebuilt = None
if '--rebuild' in a:
    pre = a[a.index('--rebuild') + 1].split(); tmp = f'/tmp/uj_regrade/{name}'; subprocess.run(['rm', '-rf', '/tmp/uj_regrade']); os.makedirs(tmp)
    subprocess.run(pre + [f'{tmp}/bundle'], check=True, capture_output=True); rebuilt = sha(f'{tmp}/bundle/SHA256SUMS') == seal
put('UJ-13', okm and (rebuilt is None or rebuilt), f'rebuilt identical: {rebuilt}')
rd = open(f'{ED}/README.md', encoding='utf-8').read() if os.path.exists(f'{ED}/README.md') else ''
put('UJ-14', bool(rd) and seal in rd and 'sha256sum -c' in rd and 'draft' in rd.lower() and 'names no one' in rd and all(f in rd for f in os.listdir(ED) if f.endswith(('.pdf', '.csv', '.zip'))))
# traps over the text
printed = sorted({sq(n_) for l in links for n_, _c in l['names']}, key=len, reverse=True)
low = flat.lower(); strip = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', hpub)).split()).lower() if hpub else low
for n_ in sorted({n_.lower() for l in links for n_, _c in l['names']} | {v.lower() for v in fmap.values() if v}, key=len, reverse=True):
    if len(n_) >= 4: strip = strip.replace(n_, ' ')
put('UJT-01', 'name-only' not in low.replace(_g1, ' ') and not any(l['level'] != 'official_id' for l in links))
put('UJT-02', not re.search(r'\b(moved|relocated|fled|evad\w*|practised|practiced|migrat\w*)\b', low.replace('not a move', '')))
put('UJT-07', 'of 157,930' in flat and re.search(r'\d of [\d,]+', flat) is not None)
put('UJT-08', not re.search(r'confidence|likelihood|probab|score|ranked|ranking', low))
put('UJT-09', not re.search(r'\b(illegal|fraud\w*|scheme|shell|hid(e|den|ing)|conceal\w*)\b', strip))
put('UJT-10', not re.search(r'\b(residents?|patients?|tenants?|witness\w*|complainants?|reporters?)\b', strip))
bad_ids = [i for i, v in res.items() if not v]
print(f"{sum(res.values())}/{len(res)} checks pass")
for i in sorted(res): print(('OK  ' if res[i] else 'FAIL'), i, notes[i])
json.dump({'checks': dict(sorted(res.items())), 'notes': notes, 'seal': seal, 'key': key['version']}, open(out_path, 'w'), indent=1, sort_keys=True)
sys.exit(1 if bad_ids else 0)
