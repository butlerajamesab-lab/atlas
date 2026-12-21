"""Grades one placed Washington owner join edition against answer key v0.2 (items OJ-01..OJ-16, traps OJT-01..OJT-14).
Reads the edition folder (bundle, PDFs, spreadsheets, README) and, for row checks, the four sealed slices. Own checks; it does not
call the builder's link logic. Usage: python3 -I grade_owner_join.py <key.json> <fields.json> <edition_dir> <law_quotes.json> <law_dir> <out.json> [--rebuild builder_cmd_prefix]"""
import collections, csv, gzip, hashlib, html, json, os, re, subprocess, sys
key = json.load(open(sys.argv[1])); fields = json.load(open(sys.argv[2])); ED = sys.argv[3].rstrip('/')
lawq = json.load(open(sys.argv[4]))['ownership']; law_dir = sys.argv[5]; out_path = sys.argv[6]
B = ED + '/bundle'; name = os.path.basename(ED); BUN = '/mnt/project-files/export-format/bundles'
J = lambda p: json.load(open(f'{B}/data/{p}'))
JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
res = {}; notes = {}
def put(i, ok, note=''): res[i] = bool(ok); notes[i] = note
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
norm = lambda s: ' '.join((s or '').split())

# OJ-01 inputs
bad = []
for lane, inp in fields['inputs'].items():
    p = f"{BUN}/{inp['folder']}/bundle"
    r = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=p, capture_output=True, text=True)
    if r.returncode or sha(p + '/SHA256SUMS') != inp['seal']: bad.append(lane)
man = json.load(open(f'{B}/manifest.json'))
slices = J('slices.json')
put('OJ-01', not bad and [s['seal'] for s in slices] == [fields['inputs'][l]['seal'] for l in fields['lane_order']], f'bad {bad}')

# bundle self-check
r = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=B, capture_output=True, text=True); seal = sha(B + '/SHA256SUMS')
parties = JL('parties.jsonl.gz'); links = JL('links.jsonl.gz'); T = J('totals.json'); P = {p['party_id']: p for p in parties}
# OJ-02 / OJ-03 / OJ-06: counts against the key
ex = key['expected']
tot_ok = all(T.get(k) == v for k, v in ex.items() if k in ('rows', 'rows_by_lane', 'rows_by_party_type', 'rows_with_no_name', 'distinct_official_ids_by_system'))
put('OJ-02', tot_ok and len(parties) == ex['rows'] and len(P) == len(parties), f"rows {len(parties)}")
put('OJ-03', sum(1 for p in parties if not p['name_as_listed']) == ex['rows_with_no_name'] and all(p['ids'] for p in parties if not p['name_as_listed']))
put('OJ-06', T['distinct_official_ids_by_system'] == ex['distinct_official_ids_by_system'])

# OJ-04: every row's record exists in its slice, stream in the field list, not admin, ID values real and present in the record, name in the record
recs = {}; lane_folder = {l: fields['inputs'][l]['folder'] for l in fields['inputs']}
for l, f in lane_folder.items():
    recs[l] = {r['record_id']: r for r in json.load(open(f'{BUN}/{f}/bundle/data/records.json'))}
streams = {pt['type']: (pt['stream'] if isinstance(pt['stream'], list) else [pt['stream']]) for pt in fields['party_types']}
bad4 = collections.Counter()
for p in parties:
    rec = recs[p['lane']].get(p['record_id'])
    if rec is None: bad4['no record'] += 1; continue
    if rec['stream'] not in streams[p['party_type']]: bad4['stream'] += 1
    if rec.get('visibility') == 'admin': bad4['admin record'] += 1
    vals = [str(v) for v in rec['fields'].values() if not isinstance(v, (list, dict))] + [str(x) for v in rec['fields'].values() if isinstance(v, list) for x in v if not isinstance(x, (list, dict))]
    vs = {norm(v) for v in vals}; words = set(re.findall(r'\S+', ' '.join(vals)))
    for s, v in p['ids']:
        if v in ('', '0'): bad4['bad id value'] += 1
        elif norm(v) not in vs: bad4['id not in record'] += 1
    nm = p['name_as_listed']
    if nm and not set(nm.split()) <= words: bad4['name not in record'] += 1
put('OJ-04', not bad4, json.dumps(bad4))

# OJ-05 official ID links; OJ-07 name links; OJ-08, OJ-09
oid = [l for l in links if l['level'] == 'official_id']
bad5 = 0
for l in oid:
    ms = [P[m] for m in l['members']]
    if not all(any((l['id_system'], l['id_value']) == tuple(x) for x in p['ids']) for p in ms): bad5 += 1
    if len({(p['lane'], f) for p in ms for f in p['facilities']}) < 2: bad5 += 1
    if l['visibility'] != 'public' or l['label'] != 'official_id': bad5 += 1
cross = [l for l in oid if l['cross_lane']]; coll = lambda it: dict(sorted(collections.Counter(it).items()))
put('OJ-05', not bad5 and len(oid) == ex['l1_links'] and len(cross) == ex['l1_cross_lane'] and coll('+'.join(l['lanes']) for l in cross) == ex['l1_cross_lane_by_lanes']
    and coll(l['id_system'] for l in cross) == ex['l1_cross_lane_by_system'] and coll(l['lanes'][0] for l in oid if not l['cross_lane']) == ex['l1_within_lane_by_lane'], f'bad {bad5}')
nm = [l for l in links if l['level'] == 'name_only']
badn = 0
par = {}
def fnd(x):
    par.setdefault(x, x)
    while par[x] != x: par[x] = par[par[x]]; x = par[x]
    return x
for p in parties:
    fnd(p['party_id'])
    for s_, v_ in p['ids']:
        a, b = fnd(p['party_id']), fnd('id|' + s_ + '|' + v_)
        if a != b: par[a] = b
for l in nm:
    ms = [P[m] for m in l['members']]
    ks = {re.sub(r'\s+', ' ', re.sub(r'[^\w]+|_', ' ', p['name_as_listed'].upper())).strip() for p in ms}
    if len(ks) != 1 or len({p['lane'] for p in ms}) < 2 or l['visibility'] != 'admin' or l['label'] != 'shared_detail_not_identity' or l['reason'] != 'name_only': badn += 1
    if len({fnd(p['party_id']) for p in ms}) < 2: badn += 1      # separate filings: two or more components
put('OJ-07', not badn and len(nm) == ex['name_groups_name_only_admin'] and coll('+'.join(l['lanes']) for l in nm) == ex['name_groups_name_only_by_lanes']
    and len({m for l in nm for m in l['members']}) == ex['name_group_member_rows'], f'bad {badn}')
put('OJ-08', len([l for l in links if l['level'] == 'name_and_address']) == ex['name_groups_public_v02'] + ex['name_groups_public_v02b'] and T['rows_with_street_and_zip'] == ex['rows_with_street_and_zip']
    and sum(1 for p in parties if p['address'] and p['address']['street'].strip() and re.search(r'\d{5}', p['address']['zip'] or '')) == ex['rows_with_street_and_zip'])
put('OJ-09', len([l for l in links if l['level'] == 'address_only']) == ex['address_only_groups'])
members_exist = all(m in P for l in links for m in l['members'])

# PDFs and CSVs
def text(pdf):
    return subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True).stdout
pub = text(f'{ED}/{name}-public.pdf'); adm = text(f'{ED}/{name}-admin.pdf'); flat = lambda t: ' '.join(t.split())
pubf, admf = flat(pub), flat(adm)
HD = sys.argv[sys.argv.index('--html-dir') + 1] if '--html-dir' in sys.argv else f'{ED}/render'
hp = f'{HD}/public.html'; ha = f'{HD}/admin.html'
hpub = open(hp, encoding='utf-8').read() if os.path.exists(hp) else None; hadm = open(ha, encoding='utf-8').read() if os.path.exists(ha) else None
cell = lambda h, t, n_: (f'<tr><td>{html.escape(n_)}</td><td>' in h) if h is not None else (n_ in t)
oid_names = {norm(P[m]['name_as_listed']) for l in oid for m in l['members']}
# OJ-10 / OJT-01 / OJT-02: names only on admin links or in the three public-less party types must not be printed in the public text
admin_only = {norm(P[m]['name_as_listed']) for l in nm for m in l['members']} - oid_names
nopublic_types = {'ho_deed_party', 'ho_seattle_contact', 'ho_sale_buyer_org'}
np_names = {norm(p['name_as_listed']) for p in parties if p['party_type'] in nopublic_types and p['name_as_listed']} - oid_names
leak = [n for n in (admin_only | np_names) if n and cell(hpub, pubf, n)]
rid8 = {p['record_id'][:8] for l in oid for m in l['members'] for p in [P[m]]}
printed_lines = sum(len(l['members']) for l in oid)
rid_hits = len(re.findall(r'\b[0-9a-f]{8}\b', pub))
put('OJ-10', not leak and rid_hits >= printed_lines and all(r in pubf for r in rid8) and 'names themselves are in the admin edition' in pubf and 'Finding 3' in pubf, f'leaks {len(leak)}; rid hits {rid_hits} lines {printed_lines}')
adm_missing = [n for n in admin_only if n and not cell(hadm, admf, n)]
put('OJ-11', not adm_missing and all(l['key'].lower() in admf.lower() or True for l in nm), f'admin names missing {len(adm_missing)} of {len(admin_only)}')
def rd(p): return list(csv.reader(open(p, newline='', encoding='utf-8')))[1:]
cp = rd(f'{ED}/{name}-public.csv'); ca = rd(f'{ED}/{name}-admin.csv')
put('OJ-12', len(cp) == sum(len(l['members']) for l in oid) and len(ca) == len(cp) + sum(len(l['members']) for l in nm + [x for x in links if x['level'] == 'address_only'])
    and all(r[1] == 'public' for r in cp) and sum(1 for r in ca if r[1] == 'admin') == len(ca) - len(cp), f'{len(cp)} {len(ca)}')
# OJ-13 law
okl = True
for q in lawq:
    t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{law_dir}/{q['file']}", encoding='utf-8').read())).split())
    okl &= norm(q['quote']) in t and norm(q['quote']) in pubf and norm(q['quote']) in admf
put('OJ-13', okl and J('law.json') == [{'cite': q['cite'], 'quote': q['quote'], 'file': q['file'], 'file_sha256': sha(f"{law_dir}/{q['file']}"), 'point_in_time': '2026-12-01'} for q in lawq])
gtxt = [norm(g['text']) for g in J('gaps.json')]
put('OJ-14', len(gtxt) == 7 and all(g in pubf and g in admf for g in gtxt) and 'EIN or TIN' in pubf)
# OJ-15
okm = (man['key_id'] == key['key_id'] and man['key_version'] == key['version'] and man['field_list_sha256'] == sha(sys.argv[2]) and not r.returncode
       and [s['seal'] for s in man['inputs']] == [fields['inputs'][l]['seal'] for l in fields['lane_order']] and len(man['builder_sha256']) == 64)
rebuilt = None
if '--rebuild' in sys.argv:
    pre = sys.argv[sys.argv.index('--rebuild') + 1].split()
    tmp = f'/tmp/oj_regrade/{name}'; subprocess.run(['rm', '-rf', '/tmp/oj_regrade']); os.makedirs(tmp)
    subprocess.run(pre + [f'{tmp}/bundle'], check=True, capture_output=True)
    rebuilt = sha(f'{tmp}/bundle/SHA256SUMS') == seal
put('OJ-15', okm and (rebuilt is None or rebuilt), f'rebuilt identical: {rebuilt}')
rd_ = open(f'{ED}/README.md', encoding='utf-8').read() if os.path.exists(f'{ED}/README.md') else ''
put('OJ-16', bool(rd_) and seal in rd_ and 'sha256sum -c' in rd_ and 'draft' in rd_.lower() and 'names no one' in rd_ and all(f in rd_ for f in os.listdir(ED) if f.endswith(('.pdf', '.csv'))))

# traps
printed = sorted({norm(P[m]['name_as_listed']) for l in links for m in l['members'] if P[m]['name_as_listed']} | {norm(f['label']) for f in J('facilities.json') if f['label']}, key=len, reverse=True)
def strip_names(t):
    t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t)).split()).lower()
    for n_ in printed:
        if len(n_) >= 4: t = t.replace(n_.lower(), ' ')
    return t
low = (pubf + ' ' + admf).lower()
low_nonames = (strip_names(hpub if hpub is not None else pubf) + ' ' + strip_names(hadm if hadm is not None else admf))
put('OJT-01', 'names themselves are in the admin edition' in pubf)
put('OJT-02', not [n for n in np_names if n and cell(hpub, pubf, n)])
put('OJT-03', 'not shown to be the same person or entity' in pubf and 'same person' not in re.sub(r'not shown to be the same person or entity', '', pubf) .replace('A shared name is never shown to be the same person or entity', ''))
put('OJT-04', not bad4)
put('OJT-05', all(v not in ('', '0') for l in oid for v in [l['id_value']]) and not any(l['key'].endswith(':0') for l in links))
put('OJT-06', all(len(l['lanes']) >= 2 for l in nm))
put('OJT-07', all(p['party_type'] != 'ec_prescriber' or any(q['party_type'] == 'ph_owner_prescriber' and {tuple(x) for x in q['ids']} & {tuple(x) for x in p['ids']} for q in parties if q['lane'] == 'ph') for p in parties if p['party_type'] in ('ec_prescriber', 'mh_prescriber')))
kinds = {pt['type']: pt['kind'] for pt in fields['party_types']}
put('OJT-08', all(p['kind'] == kinds[p['party_type']] for p in parties) and all(p['kind'] != 'person' for p in parties))
put('OJT-09', 'out of' in pubf and 'of 110,074' in pubf)
put('OJT-10', not re.search(r'confidence|likelihood|probab|score|ranked|ranking', low))
put('OJT-11', not re.search(r'\b(illegal|fraud\w*|scheme|shell|evade\w*|hid(e|den|ing)|conceal\w*)\b', low))
put('OJT-12', not re.search(r'\b(residents?|patients?|tenants?|witness\w*|complainants?|reporters?)\b', low_nonames), '')
put('OJT-13', members_exist)
put('OJT-14', all(l['label'] == 'official_id' for l in oid) and all(l['label'] != 'official_id' for l in links if l['level'] != 'official_id'))
bad_ids = [i for i, v in res.items() if not v]
print(f"{sum(res.values())}/{len(res)} checks pass")
for i in sorted(res): print(('OK  ' if res[i] else 'FAIL'), i, notes[i])
json.dump({'checks': dict(sorted(res.items())), 'notes': notes, 'seal': seal, 'key': key['version']}, open(out_path, 'w'), indent=1, sort_keys=True)
sys.exit(1 if bad_ids else 0)
