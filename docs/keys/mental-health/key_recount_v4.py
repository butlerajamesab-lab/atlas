"""Independent recount for WA mental health bundle key v0.4 (written before the v4 builder).

Usage: python3 -I key_recount_v4.py <drw_pages_index.json> <drw_txt_dir> <pos_hospital_csv> <geo_csv>
       <npibn_wa_rows_csv> <npibn_full_csv> <nppes_zip> <nh_provider_csv> <prescriber_links_csv> <ipf_facility_csv> <ipf_state_csv> <ipf_national_csv> <out.json>
Separate code from the builder. Reads source files only.
"""
import csv, io, json, re, sys, zipfile, collections
(pages_idx, drw_txt, pos_csv, geo_csv, wa_rows_csv, full_csv, nppes_zip, nh_csv, links_csv, ipf_csv, ipf_state_csv, ipf_nat_csv, out) = sys.argv[1:14]
ROSTER = ['500002','500003','500008','500011','500015','500016','500024','500026','500027','500030','500036','500037',
          '500041','500044','500050','500051','500054','500064','500088','500108','500139','501329','501334','501338',
          '504002','504003','504004','504008','504009','504010','504011','504012','504013','504014','504015','504016']
res = {}
# roster names and addresses (POS Q3 2026)
pos = {}
for x in csv.DictReader(open(pos_csv, encoding='latin-1')):
    if x['PRVDR_NUM'] in ROSTER:
        pos[x['PRVDR_NUM']] = x
assert len(pos) == 36
# T44 DRW
idx = [p for p in json.load(open(pages_idx)) if p['page'] != 'feed.html']
pdfs = sorted({u for p in idx for u in p['pdfs']})
def fname(u): return u.replace('https://disabilityrightswa.org/wp-content/uploads/', '').replace('/', '_')[:-4] + '.txt'
named_by_report = {}
for p in idx:
    hit = set()
    for u in p['pdfs']:
        t = ' '.join(open(f'{drw_txt}/{fname(u)}', errors='replace').read().split()).upper()
        for c in ROSTER:
            n = pos[c]['FAC_NAME'].upper()
            if re.search(r'(?<![A-Z])' + re.escape(n) + r'(?![A-Z])', t):
                hit.add(c)
    if hit: named_by_report[p['page']] = sorted(hit)
fac_named = sorted({c for v in named_by_report.values() for c in v})
res['T44'] = [len(idx), len(pdfs), len(named_by_report), len(fac_named)]
res['T44_detail'] = {'reports_naming': named_by_report, 'facilities': fac_named}
# T45 CMS flags (national rows), read at the brand + generic pair CMS publishes
ap_y, ap_n, op_y, op_n = set(), set(), set(), set()
for x in csv.DictReader(open(geo_csv, encoding='utf-8-sig')):
    if x['Prscrbr_Geo_Lvl'] != 'National': continue
    pr = (x['Brnd_Name'], x['Gnrc_Name'])
    (ap_y if x['Antpsyct_Drug_Flag'] == 'Y' else ap_n).add(pr)
    (op_y if x['Opioid_Drug_Flag'] == 'Y' else op_n).add(pr)
res['T45'] = [len(ap_y), len({g for b, g in ap_y}), len(op_y), len({g for b, g in op_y}), len(ap_y & op_y)]
res['T45_mixed_generic'] = {'opioid_generic_Y_and_N': sorted({g for b, g in op_y} & {g for b, g in op_n})}
# T46 Part D by drug
nfull = sum(1 for _ in open(full_csv, encoding='utf-8')) - 1
wa = list(csv.DictReader(open(wa_rows_csv, encoding='utf-8')))
assert all(r['Prscrbr_State_Abrvtn'] == 'WA' for r in wa)
PAIR = lambda r: (r['Brnd_Name'], r['Gnrc_Name'])
nat_pairs = ap_y | ap_n
res['T46_pairs_not_in_national'] = sum(1 for r in wa if PAIR(r) not in nat_pairs)
ap_rows = [r for r in wa if PAIR(r) in ap_y]
op_rows = [r for r in wa if PAIR(r) in op_y]
res['T46'] = [nfull, len(wa), len(ap_rows), len({r['Prscrbr_NPI'] for r in ap_rows}), len(op_rows), len({r['Prscrbr_NPI'] for r in op_rows})]
# T47 NPPES
TAX = ['2084P0800X', '363LP0808X', '207QG0300X']
z = zipfile.ZipFile(nppes_zip)
mainf = [n for n in z.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)][0]
plf = [n for n in z.namelist() if re.fullmatch(r'pl_pfile_\d+-\d+\.csv', n)][0]
people = {}
with z.open(mainf) as f:
    rd = csv.DictReader(io.TextIOWrapper(f, encoding='utf-8', newline=''))
    for x in rd:
        if x['Entity Type Code'] != '1': continue
        tx = {x[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)}
        m = [t for t in TAX if t in tx]
        if m:
            people[x['NPI']] = {'tax': m, 'locs': [(x['Provider First Line Business Practice Location Address'], x['Provider Business Practice Location Address City Name'], x['Provider Business Practice Location Address State Name'])]}
with z.open(plf) as f:
    rd = csv.reader(io.TextIOWrapper(f, encoding='utf-8', newline=''))
    hdr = next(rd)
    for x in rd:
        if x[0] in people:
            people[x[0]]['locs'].append((x[1], x[3], x[4]))
wa_people = {n: v for n, v in people.items() if any(l[2] == 'WA' for l in v['locs'])}
res['T47'] = [len(people), len(wa_people)] + [sum(1 for v in wa_people.values() if t in v['tax']) for t in TAX]
# address key (definition in the key text)
DIR = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDW = 'FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH'.split()
def suffix(i):
    if 11 <= i % 100 <= 13: return 'TH'
    return {1: 'ST', 2: 'ND', 3: 'RD'}.get(i % 10, 'TH')
ORD = {w: f'{i}{suffix(i)}' for i, w in enumerate(ORDW, 1)}
def toks(s): return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()
def akey(line, city):
    t = toks(line)
    for i, w in enumerate(t):
        if w.isdigit():
            rest = [ORD.get(v, v) for v in t[i + 1:] if v not in DIR]
            if not rest: return None
            c = ['MOUNT' if v == 'MT' else v for v in toks(city)]
            return (w, rest[0], ' '.join(c))
    return None
bykey = collections.defaultdict(set)
for n, v in wa_people.items():
    for l in v['locs']:
        if l[2] == 'WA':
            k = akey(l[0], l[1])
            if k: bykey[k].add(n)
rlinks = {c: sorted(bykey.get(akey(pos[c]['ST_ADR'], pos[c]['CITY_NAME']), set())) for c in ROSTER}
res['T48'] = [sum(1 for v in rlinks.values() if v), sum(len(v) for v in rlinks.values()), len({n for v in rlinks.values() for n in v})]
res['T48_by_ccn'] = {c: len(v) for c, v in rlinks.items() if v}
nh = [x for x in csv.DictReader(open(nh_csv, encoding='utf-8-sig')) if x['State'] == 'WA']
hl = {x['CMS Certification Number (CCN)']: bykey.get(akey(x['Provider Address'], x['City/Town']), set()) for x in nh}
res['T49'] = [len(nh), sum(1 for v in hl.values() if v), sum(len(v) for v in hl.values())]
# T50 official-ID links (prescriber lane file) at the roster
L = [x for x in csv.DictReader(open(links_csv)) if x['facility_ccn'] in ROSTER]
res['T50'] = [len(L), len({x['facility_ccn'] for x in L}), len({x['prescriber_npi'] for x in L}),
              sum(1 for x in L if x['cms_record_type'] == 'Reassignment'), sum(1 for x in L if x['cms_record_type'] == 'Physician Assistant')]
# T51 flagged rows for linked prescribers
linked = {x['prescriber_npi'] for x in L} | {n for v in rlinks.values() for n in v}
both = {x['prescriber_npi'] for x in L} & {n for v in rlinks.values() for n in v}
fl = [r for r in wa if r['Prscrbr_NPI'] in linked and (PAIR(r) in ap_y or PAIR(r) in op_y)]
res['T51'] = [len(linked), len(both), len(fl), len({r['Prscrbr_NPI'] for r in fl}),
              sum(1 for r in fl if PAIR(r) in ap_y), sum(1 for r in fl if PAIR(r) in op_y)]
res['T51_blank_ge65'] = sum(1 for r in fl if r['GE65_Tot_Clms'] == '')
# T52 IPF label
ipf = list(csv.DictReader(open(ipf_csv, encoding='utf-8-sig')))
st = [x for x in csv.DictReader(open(ipf_state_csv, encoding='utf-8-sig')) if x['State'] == 'WA']
na = list(csv.DictReader(open(ipf_nat_csv, encoding='utf-8-sig')))
res['T52'] = [len(ipf), sum(1 for x in ipf if x['State'] == 'WA'), len(st) + len(na)]
# pharmacy lane v2 (named prescribers live there, not in the bundle)
Lall = list(csv.DictReader(open(links_csv)))
hl_links = {(c, n) for c, v in hl.items() for n in v}
rl_links = {(c, n) for c, v in rlinks.items() for n in v}
linked_all = {x['prescriber_npi'] for x in Lall} | {n for c, n in hl_links | rl_links}
fl_all = [r for r in wa if r['Prscrbr_NPI'] in linked_all and (PAIR(r) in ap_y or PAIR(r) in op_y)]
res['P'] = {'official_links_all': len(Lall), 'address_links_roster': len(rl_links), 'address_links_homes': len(hl_links),
            'linked_prescribers': len(linked_all), 'flagged_rows': len(fl_all), 'prescribers_with_flagged_row': len({r['Prscrbr_NPI'] for r in fl_all}),
            'antipsychotic_rows': sum(1 for r in fl_all if PAIR(r) in ap_y), 'opioid_rows': sum(1 for r in fl_all if PAIR(r) in op_y),
            'wa_nppes_individuals': len(wa_people)}
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if not k.endswith(('_detail', '_by_ccn'))}, indent=0))
