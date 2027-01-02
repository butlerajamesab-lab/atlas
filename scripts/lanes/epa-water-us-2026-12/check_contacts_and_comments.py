#!/usr/bin/env python3
"""Checks the last part of report 01 and its records, in the every-state packets and in Washington's own, against EPA's national files and key v0.9. Shares no code with the builder.

Run: python3 -I check_contacts_and_comments.py <dir with EPA's CSV files> <key folder> <folder of packets> <Washington's own packet folder> --pages <folder of HTML pages> --wa-pages <public.html> <admin.html> [--json out.json] [--only CODE,CODE]
"""
import argparse, collections, csv, hashlib, html, json, os, re

csv.field_size_limit(1 << 30)
ap = argparse.ArgumentParser()
for x in ('nat', 'kd', 'built', 'wa'):
    ap.add_argument(x)
ap.add_argument('--pages'); ap.add_argument('--wa-pages', nargs=2, default=[]); ap.add_argument('--json'); ap.add_argument('--only')
a = ap.parse_args()
KEY = json.load(open(os.path.join(a.kd, 'US_EPA_WATER_KEY_v0.9.json'), encoding='utf-8'))
pins = dict(reversed(l.split()) for l in open(os.path.join(a.kd, 'national_csv_sha256.txt')))
tsv = lambda f: [dict(zip(h, l.rstrip('\n').split('\t'))) for fh in [open(os.path.join(a.kd, f), encoding='utf-8')] for h in [next(fh).rstrip('\n').split('\t')] for l in fh]
HOME = {r['permit'] for r in tsv('US_EPA_WATER_annex_home_permits_v0.9.tsv')}
GAPS = collections.defaultdict(list)
for r in tsv('US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv'):
    GAPS[r['system'], r['visit']].append((int(r['start']), int(r['end'])))
N, A, WA = '[name left out]', '[address left out]', 'WA_own_packet'
STREAM = {'c': 'epa_sdwis_water_system_contact_details', 'a': 'epa_icis_npdes_facility_address', 'm': 'epa_sdwis_sanitary_survey_comments'}
CC = ['PWSID', 'EMAIL_ADDR', 'PHONE_NUMBER', 'PHONE_EXT_NUMBER', 'ALT_PHONE_NUMBER', 'FAX_NUMBER', 'ADDRESS_LINE1', 'ADDRESS_LINE2', 'CITY_NAME', 'STATE_CODE', 'ZIP_CODE', 'COUNTRY_CODE']
AC = ['NPDES_ID', 'LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT', 'ZIP']
MC = ['PWSID', 'VISIT_ID', 'VISIT_DATE', 'VISIT_COMMENTS']
load = lambda d, f: json.load(open(os.path.join(d, f), encoding='utf-8'))
packs = [p for p in [*KEY['jurisdictions'], WA] if not a.only or p in a.only.split(',')]
where = lambda p: a.wa if p == WA else os.path.join(a.built, p)
R = {p: load(where(p), 'data/records.json') for p in packs}
need = {k: {r['fields'][c] for p in packs for r in R[p] if r['stream'] == st} for k, st, c in (('c', 'epa_sdwis_public_water_system', 'PWSID'), ('m', 'epa_sdwis_complete_sanitary_surveys', 'PWSID'), ('a', 'epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR'))}


def epa(f, cols, ids, test=lambda r: True):
    h = hashlib.sha256()
    with open(os.path.join(a.nat, f), 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 22), b''):
            h.update(x)
    if h.hexdigest() != pins[f]:
        raise SystemExit('not the pinned EPA file: ' + f)
    with open(os.path.join(a.nat, f), newline='', encoding='utf-8', errors='replace') as fh:
        rd = csv.reader(fh); head = next(rd); i = [head.index(c) for c in cols]; at = {c: n for n, c in enumerate(head)}
        for r in rd:
            if r[i[0]] in ids and test(lambda c: r[at[c]]):
                yield [r[x] for x in i]


contact = {r[0]: r for r in epa('SDWA_PUB_WATER_SYSTEMS.csv', CC, need['c'])}
address = {r[0]: r for r in epa('ICIS_FACILITIES.csv', AC, need['a'])}
comment, hidden = collections.defaultdict(list), collections.defaultdict(set)
for r in epa('SDWA_SITE_VISITS.csv', MC, need['m'], lambda g: g('VISIT_REASON_CODE') == 'SNSV' and g('VISIT_COMMENTS').strip()):
    t, at, out = r[3], 0, ''
    for x, y in sorted(GAPS.get((r[0], r[1]), ())):
        hidden[r[0]].add(t[x:y]); out += t[at:x] + N; at = y
    comment[r[0]].append([r[0], r[1], r[2], out + t[at:]])
home_street = {p: [x.strip() for x in address[p][1:3] if x.strip()] for p in HOME if p in address}
for p in home_street:
    address[p] = [p] + [A if x.strip() else x for x in address[p][1:3]] + [address[p][3]]
plain = lambda s: re.sub(r'[\s"|/]+', '', s)
page_text = lambda f: plain(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<style.*?</style>', ' ', re.sub(r'</?q>', '"', open(f, encoding='utf-8').read())))))
rows = []


def put(p, item, ok, detail=''):
    rows.append({'packet': p, 'item': item, 'pass': bool(ok), 'detail': str(detail)[:200]})


for p in packs:
    d = where(p); by = collections.defaultdict(list)
    for r in R[p]:
        by[r['stream']].append(r['fields'])
    md = ''.join(open(os.path.join(d, 'report/01-record.md'), encoding='utf-8').read().partition("# Report 01, last part: contact details, addresses and inspectors' comments\n")[1:])
    systems, surveyed = {f['PWSID'] for f in by['epa_sdwis_public_water_system']}, {f['PWSID'] for f in by['epa_sdwis_complete_sanitary_surveys']}
    permits = {f['EXTERNAL_PERMIT_NMBR']: f for f in by['epa_icis_npdes_individual_permit']}
    said = [m for s in surveyed for m in comment.get(s, ())]
    for k, cols, want, what in (('c', CC, [contact[s] for s in systems], 'contact row'), ('a', AC, [address[x] for x in permits], 'facility address'), ('m', MC, said, 'comment')):
        got = [[f.get(c) for c in cols] for f in by[STREAM[k]]]
        put(p, f"records: every {what} EPA's file gives, each once, character for character, and no other column", sorted(got) == sorted(want) and all(set(f) == set(cols) for f in by[STREAM[k]]), f'{len(got)} held, {len(want)} expected')
    tab = collections.defaultdict(list)
    for l in md.split('\n'):
        if l.startswith('| ') and not l.startswith(('| System ID |', '| Permit |')):
            c = [x.strip() for x in l[1:-1].split('|')]; tab[len(c)].append(c)
    see = lambda s: ' '.join(s.split()).replace('|', '/') or '(blank)'
    many = lambda xs: see(', '.join(x.strip() for x in xs if x.strip()))
    want = [[s, see(r[1]), see(r[2].strip() + (' ext. ' + r[3].strip() if r[3].strip() else '')), see(r[4]), see(r[5]), many(r[6:])] for s in sorted(systems) for r in [contact[s]]]
    put(p, 'page: every contact row is printed, in system ID order', [[c[0], *c[2:7]] for c in tab[8]] == want, f'{len(tab[8])} rows')
    past = sorted(x for x, f in permits.items() if f['PERMIT_STATUS_CODE'] in ('ADC', 'EXP'))
    past = [x for x in past if permits[x]['PERMIT_STATUS_CODE'] == 'ADC'] if p == WA else past                       # Washington's own packet lists its Continued permits
    put(p, 'page: the address of every permit past its end date is printed, in number order', [c[:3] for c in tab[4]] == [[x, many(address[x][1:3]), see(address[x][3])] for x in past], f'{len(tab[4])} rows')
    iso = lambda s: f'{s[6:]}-{s[:2]}-{s[3:5]}' if re.fullmatch(r'\d\d/\d\d/\d{4}', s) else s
    put(p, 'page: every comment is printed whole, in system ID order, then by date', [c[:4] for c in tab[5]] == [[m[0], iso(m[2]) or '(blank)', see(m[1]), see(m[3])] for m in sorted(said, key=lambda m: (m[0], iso(m[2]), m[1]))], f'{len(tab[5])} rows')
    K = (KEY['contacts_and_comments']['washington_own_packet'] if p == WA else KEY['jurisdictions'][p]['expected'])['contacts_and_comments']
    put(p, 'total: equals the key, field by field', next((t['value'] for t in load(d, 'manifest.json')['totals'] if t['id'] == 'contacts_and_comments'), None) == K, '')
    have = lambda *i: sum(any(contact[s][x].strip() for x in i) for s in systems)
    mine = {'systems': len(systems), 'with_an_email': have(1), 'with_a_phone': have(2, 4), 'with_a_fax': have(5), 'with_a_street_or_box_address': have(6, 7), 'facilities': len(permits),
            'facilities_with_a_street_address_printed': sum(bool(''.join(address[x][1:3]).strip()) and x not in HOME for x in permits), 'facilities_where_it_is_left_out': sum(x in home_street and bool(home_street[x]) for x in permits),
            'comments': len(said), 'systems_with_a_comment': len({m[0] for m in said}), 'comments_with_a_name_left_out': sum((m[0], m[1]) in GAPS for m in said), 'names_left_out_of_comments': sum(len(GAPS.get((m[0], m[1]), ())) for m in said)}
    put(p, 'total: the key equals a count made here', mine == K, {k: (v, K.get(k)) for k, v in mine.items() if v != K.get(k)})
    pages = a.wa_pages if p == WA else [os.path.join(a.pages, p + '.html')] if a.pages else []
    blob = {f: open(f, encoding='utf-8').read() for f in [os.path.join(x, y) for x, _, ys in os.walk(d) for y in ys if not y.endswith('.zip')] + pages}
    names = {x for s in surveyed for x in hidden.get(s, ())}
    hit = [f for f, t in blob.items() for x in names if x.lower() in html.unescape(t).lower()]
    put(p, 'names: none of the names left out of a comment is in any file or on any page (X25)', not hit, [os.path.basename(f) for f in hit][:3])
    kept_streets = {plain(x).lower() for q in permits if q not in HOME for x in address[q][1:3]} | {plain(x).lower() for s in systems for x in contact[s][6:8]}
    lost = {plain(x).lower() for q in permits for x in home_street.get(q, ()) if re.search(r'\d', x) and len(x) > 9} - kept_streets
    joined = '\n'.join(kept_streets); lost = {x for x in lost if x not in joined}                       # a road's name alone, also part of an address that stays, tells nothing
    text = {f: plain(html.unescape(t)).lower() for f, t in blob.items()} if lost else {}
    hit = [x for x in lost for t in text.values() if x in t]
    put(p, 'addresses: no street address at a permit for one home is in any file or on any page (X25)', not hit, f'{len(hit)} found of {len(lost)} looked for')
    put(p, 'X17: the security evaluation code is in no record', not any('EVAL_CODE' in c for r in R[p] for c in r['fields']), '')
    body = '\n'.join(re.sub(r'^(#+ |- |_(?=.*_$))', '', l).rstrip('_') if not l.startswith('|') else l for l in md.split('\n') if not re.fullmatch(r'\|[|\s-]+', l))
    strip = lambda s: plain(re.sub(r'\[[DR]:[0-9a-f]{12}\]', '', s))
    put(p, 'page: the last part of report 01 is printed whole on every page view, nothing changed', all(strip(body) in strip(re.sub(r'\[\s*([DR]):\s*([0-9a-f]{12})\s*\]', r'[\1:\2]', page_text(f))) for f in pages), f'{len(pages)} views')
    bad = [l[:60] for l in md.split('\n') if l.strip() and not l.startswith('#') and not re.fullmatch(r'[|\s-]+', l) and not re.search(r'\[[DR]:', l)]
    put(p, 'the last part of report 01: every line carries a citation', not bad, bad[:2])
ok = sum(r['pass'] for r in rows)
for r in rows:
    if not r['pass']:
        print('FAIL', r)
print(f'{ok} of {len(rows)} items pass at {len(packs)} packets')
if a.json:
    json.dump(rows, open(a.json, 'w'), indent=1)
raise SystemExit(ok != len(rows))
