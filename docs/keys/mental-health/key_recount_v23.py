#!/usr/bin/env python3
"""Independent recount for WA_MENTAL_HEALTH_BUNDLE_KEY v0.23 (bundle v18: DSHS residential settings tied to behavioral support).

Reads the DSHS lookup exports and the Enhanced Services Facilities locator exactly as downloaded on 2026-12-20 (project files
atlas-mental-health/dshs-residential-support-2026-12-20/), the Atlas capture cross-check beside them, and the sealed v17 bundle.
It does not import or call the bundle builder.

Population rule (DSHS's own terms):
  - every Enhanced Services Facility on DSHS's ESF locator (license number from its reports link);
  - every adult family home whose contract list names "Expanded Community Services" (Specialized Behavior Support homes are
    counted as figures; each must also hold ECS, checked);
  - every assisted living facility whose contract list names "Assisted Living Services ECS" (Community Stability Supports
    homes are counted as figures; each must also hold ECS, checked).
Each license counts once. population id = "dshs:<esf|afh|alf>:<license number>".

Usage: python3 -I key_recount_v23.py <dshs folder> <v17 bundle dir> <out.json>
"""
import csv, hashlib, html, json, os, re, sys
from collections import Counter

D, B17, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
md5_s = lambda s: hashlib.md5(s.encode('utf-8')).hexdigest()

AFH_F = os.path.join(D, 'dshs', 'afh_all_counties_2026-12-20.csv')
ALF_F = os.path.join(D, 'dshs', 'alf_all_counties_2026-12-20.csv')
ESF_F = os.path.join(D, 'dshs', 'esf_locator_2026-12-20.html')
XC = json.load(open(os.path.join(D, 'atlas_capture_crosscheck_2026-12-20.json')))

DROP = ['FacilityPOC', 'POCId', 'TelephoneNmbr', 'FaxNmbr', 'ConfidentialFaxNmbr', 'MailAddress', 'MailCity', 'MailState', 'MailZipCode']


def read_csv(p):
    with open(p, encoding='utf-8-sig', newline='') as fh:
        rd = csv.DictReader(fh)
        return rd.fieldnames, list(rd)


afh_cols, AFH = read_csv(AFH_F)
alf_cols, ALF = read_csv(ALF_F)
ECS_AFH, SBS = 'Expanded Community Services', 'Specialized Behavior Support'
ECS_ALF, CSS = 'Assisted Living Services ECS', 'Community Stability Supports'
labels = lambda r: [x.strip() for x in r['contract'].split(',')]

# ---- adult family homes
assert len({r['LicenseNumber'] for r in AFH}) == len(AFH)
afh_ecs = [r for r in AFH if ECS_AFH in labels(r)]
afh_sbs = [r for r in AFH if SBS in labels(r)]
afh_sbs_no_ecs = [r['LicenseNumber'] for r in afh_sbs if ECS_AFH not in labels(r)]
afh_spmi = sum('SPMI' in r['SpecialityCode'] for r in AFH)
afh_codes_for_ecs = Counter(r['ContractCode'].strip() for r in afh_ecs)

# ---- assisted living (one license appears on two identical rows)
alf_by_lic = {}
alf_dup = []
for r in ALF:
    k = r['LicenseNumber']
    if k in alf_by_lic:
        assert alf_by_lic[k] == r, 'duplicate ALF license rows differ'
        alf_dup.append(k)
    else:
        alf_by_lic[k] = r
ALF_U = list(alf_by_lic.values())
alf_ecs = [r for r in ALF_U if ECS_ALF in labels(r)]
alf_css = [r for r in ALF_U if any(x.startswith('Community Stability Supports') or x == 'EARC Community Stability Supports' for x in labels(r))]
alf_css_no_ecs = [r['LicenseNumber'] for r in alf_css if ECS_ALF not in labels(r)]
alf_ecs_label_variants = sorted({x for r in ALF_U for x in labels(r) if 'ECS' in x or 'Expanded' in x})

# ---- enhanced services facilities (HTML table: facility cell, contact cell, Medicaid cell)
t = open(ESF_F, encoding='utf-8', errors='strict').read()
body = t[t.index('<div id="content_search_results">'):]
body = body[:body.index('</table>')]
ESF = []
for m in re.finditer(r'<tr>\s*<td valign="top"><strong>(.*?)</strong>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>', body, re.S):
    name, fac_rest, contact, medicaid = m.groups()
    lic = re.search(r'ESFForms\.aspx\?ref=pub&amp;Lic=(\d+)', fac_rest)
    lines = [html.unescape(x).strip() for x in re.split(r'<br\s*/?>', contact)]
    county = re.search(r'County:\s*<strong>(.*?)</strong>', contact)
    csz = [x for x in lines if re.search(r', WA \d{5}', x)]
    assert len(csz) == 1, lines
    i = lines.index(csz[0])
    city, rest = csz[0].rsplit(', ', 1)
    st, zipc = rest.split(' ')
    ESF.append({'LicenseNumber': lic.group(1) if lic else None, 'FacilityName': html.unescape(name).strip(),
                'LocationAddress': lines[i - 1], 'LocationCity': city, 'LocationState': st, 'LocationZipCode': zipc,
                'LocationCounty': html.unescape(county.group(1)).strip() if county else None,
                'AcceptsMedicaid': html.unescape(re.sub(r'<[^>]+>', '', medicaid)).strip(),
                'Reports Location': ('https://fortress.wa.gov/dshs/adsaapps/lookup/ESFForms.aspx?ref=pub&Lic=' + lic.group(1)) if lic else None})
numbered = [e for e in ESF if e['LicenseNumber']]
assert len({e['LicenseNumber'] for e in numbered}) == len(numbered)
links_on_page = set(re.findall(r'ESFForms\.aspx\?ref=pub&amp;Lic=(\d+)', t))
assert links_on_page == {e['LicenseNumber'] for e in numbered}
# A facility listed with "This facility has no reports" shows no license number anywhere on the page. Its id says so:
# dshs:esf:unnumbered:<first 12 hex of sha256 of 'name|street|city' as listed>. Never a guessed license number.
UNNUM = lambda e: 'unnumbered:' + sha_s('|'.join((e['FacilityName'], e['LocationAddress'], e['LocationCity'])))[:12]
esf_key = lambda e: e['LicenseNumber'] or UNNUM(e)

# ---- population
pop = ([('esf', esf_key(e)) for e in ESF] + [('afh', r['LicenseNumber']) for r in afh_ecs] + [('alf', r['LicenseNumber']) for r in alf_ecs])
ids = sorted(f'dshs:{k}:{v}' for k, v in pop)
assert len(ids) == len(set(ids))

# ---- address check against the 33 roster hospitals (POS records in v17), with the bundle's own address key (key address_key):
# street line 1 and city uppercased, non A-Z0-9 to spaces; house number = first all-digit token; street core = first later token
# that is not a direction word, FIRST..TWENTIETH as 1ST..20TH; city tokens with MT as MOUNT; key = house | core | city
DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDW = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH '
        'SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
SUF = lambda i: 'TH' if 11 <= i % 100 <= 13 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(i % 10, 'TH')
ORD = {w: f'{i}{SUF(i)}' for i, w in enumerate(ORDW, 1)}
words = lambda x: re.sub(r'[^A-Z0-9]+', ' ', (x or '').upper()).split()
def akey(line, city):
    t_ = words(line)
    h = next((i for i, w in enumerate(t_) if w.isdigit()), None)
    if h is None:
        return None
    c = next((ORD.get(w, w) for w in t_[h + 1:] if w not in DIRS), None)
    if c is None:
        return None
    return '|'.join((t_[h], c, ' '.join('MOUNT' if w == 'MT' else w for w in words(city))))
recs17 = json.load(open(os.path.join(B17, 'data', 'records.json')))
slim17 = json.load(open(os.path.join(B17, 'data', 'slim_index.json')))
roster = set(slim17['facility_entity_ids'])
hosp_addr = {}
for r in recs17:
    if r['stream'] in ('cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital') and r['entity_id'] in roster:
        hosp_addr[akey(r['fields']['ST_ADR'], r['fields']['CITY_NAME'])] = r['entity_id']
assert len(set(hosp_addr.values())) == 33
pop_rows = ([('esf', e) for e in ESF] + [('afh', r) for r in afh_ecs] + [('alf', r) for r in alf_ecs])
no_key = sorted(f'dshs:{k}:{esf_key(r) if k == "esf" else r["LicenseNumber"]}' for k, r in pop_rows if akey(r['LocationAddress'], r['LocationCity']) is None)
addr_matches = sorted({(f'dshs:{k}:{esf_key(r) if k == "esf" else r["LicenseNumber"]}', hosp_addr[akey(r['LocationAddress'], r['LocationCity'])])
                       for k, r in pop_rows if akey(r['LocationAddress'], r['LocationCity']) in hosp_addr})
# addresses shared between population members of different types (figure only)
by_addr = {}
for k, r in pop_rows:
    by_addr.setdefault(akey(r['LocationAddress'], r['LocationCity']), []).append(f'dshs:{k}:{esf_key(r) if k == "esf" else r["LicenseNumber"]}')
shared_addr_groups = sorted(v for k_, v in by_addr.items() if k_ is not None and len(v) > 1)

# ---- v17 overlap: are any population ids or license numbers already in v17?
ents17 = json.load(open(os.path.join(B17, 'data', 'entities.json')))
already = sorted(e['entity_id'] for e in ents17 if e['entity_id'] in set(ids))

# ---- fields kept per record
afh_kept = [c for c in afh_cols if c and c not in DROP]
alf_kept = [c for c in alf_cols if c and c not in DROP]
esf_kept = ['LicenseNumber', 'FacilityName', 'LocationAddress', 'LocationCity', 'LocationState', 'LocationZipCode', 'LocationCounty',
            'AcceptsMedicaid', 'Reports Location']
empty_cols = {'afh': [c for c in afh_cols if c not in DROP and all(not (r.get(c) or '').strip() for r in AFH)],
              'alf': [c for c in alf_cols if c not in DROP and all(not (r.get(c) or '').strip() for r in ALF)]}
fields_rows = ([json.dumps({'id': f'dshs:esf:{esf_key(e)}', 'fields': {c: e[c] for c in esf_kept}}, sort_keys=True, ensure_ascii=False) for e in ESF]
               + [json.dumps({'id': f'dshs:afh:{r["LicenseNumber"]}', 'fields': {c: r[c] for c in afh_kept}}, sort_keys=True, ensure_ascii=False) for r in afh_ecs]
               + [json.dumps({'id': f'dshs:alf:{r["LicenseNumber"]}', 'fields': {c: r[c] for c in alf_kept}}, sort_keys=True, ensure_ascii=False) for r in alf_ecs])
num_md5 = lambda rows: md5_s(','.join(sorted((r['LicenseNumber'] for r in rows), key=int)))
xc = {x['stream_id']: x for x in XC['result']}
counties = Counter(r['LocationCounty'] for _, r in pop_rows)

out = {
    'files_sha256': {os.path.basename(p): sha_f(p) for p in (AFH_F, ALF_F, ESF_F)},
    'afh_rows': len(AFH), 'afh_licenses': len({r['LicenseNumber'] for r in AFH}),
    'afh_ecs': len(afh_ecs), 'afh_sbs': len(afh_sbs), 'afh_sbs_without_ecs': afh_sbs_no_ecs,
    'afh_ecs_beds': sum(int(r['LicensedBedCount']) for r in afh_ecs), 'afh_sbs_beds': sum(int(r['LicensedBedCount']) for r in afh_sbs),
    'afh_with_mental_health_specialty': afh_spmi,
    'afh_contract_codes_of_ecs_homes': dict(afh_codes_for_ecs),
    'alf_rows': len(ALF), 'alf_licenses': len(ALF_U), 'alf_duplicate_license_rows': alf_dup,
    'alf_ecs': len(alf_ecs), 'alf_css': len(alf_css), 'alf_css_without_ecs': alf_css_no_ecs,
    'alf_ecs_beds': sum(int(r['LicensedBedCount']) for r in alf_ecs), 'alf_ecs_label_variants': alf_ecs_label_variants,
    'esf_listed': len(ESF), 'esf_with_license_number_shown': len(numbered),
    'esf_without_license_number': [{'id': 'dshs:esf:' + UNNUM(e), 'FacilityName': e['FacilityName'], 'LocationCity': e['LocationCity']} for e in ESF if not e['LicenseNumber']],
    'esf_accepts_medicaid': dict(Counter(e['AcceptsMedicaid'] for e in ESF)),
    'esf_license_numbers': sorted(e['LicenseNumber'] for e in numbered),
    'population_total': len(ids), 'population_by_type': {'esf': len(ESF), 'afh': len(afh_ecs), 'alf': len(alf_ecs)},
    'population_ids_sha256': sha_s('\n'.join(ids)), 'population_ids_rule': 'sha256 of the population ids in ascending string order, one per line, no trailing newline',
    'population_counties': len(counties), 'population_by_county': dict(sorted(counties.items())),
    'address_matches_to_roster_hospitals': addr_matches, 'population_without_address_key': no_key,
    'shared_address_groups_within_population': shared_addr_groups,
    'population_ids_already_entities_in_v17': already,
    'fields_kept': {'esf': esf_kept, 'afh': afh_kept, 'alf': alf_kept}, 'fields_not_kept': DROP,
    'columns_empty_in_every_row': empty_cols,
    'records_fields_sha256': sha_s('\n'.join(sorted(fields_rows))),
    'records_fields_rule': "sha256 of json {'id': population id, 'fields': kept fields as listed} with sorted keys, one per record, sorted, one per line",
    'atlas_crosscheck': {
        'afh': {'atlas_2026_11_09_rows': xc['wa_dshs_afh_directory']['rows'], 'atlas_ecs': xc['wa_dshs_afh_directory']['ecs'], 'atlas_sbs': xc['wa_dshs_afh_directory']['sbs'],
                'fresh_rows': len(AFH), 'fresh_ecs': len(afh_ecs), 'fresh_sbs': len(afh_sbs),
                'ecs_lists_identical': num_md5(afh_ecs) == xc['wa_dshs_afh_directory']['ecs_md5_numeric_order']},
        'alf': {'atlas_2026_11_09_rows': xc['wa_dshs_alf_directory']['rows'], 'atlas_ecs': xc['wa_dshs_alf_directory']['ecs'], 'atlas_css': xc['wa_dshs_alf_directory']['css'],
                'fresh_rows': len(ALF), 'fresh_licenses': len(ALF_U), 'fresh_ecs': len(alf_ecs), 'fresh_css': len(alf_css),
                'ecs_lists_identical': num_md5(alf_ecs) == xc['wa_dshs_alf_directory']['ecs_md5_numeric_order']}},
    'v17_seal': json.load(open(os.path.join(B17, 'export_meta.json')))['seal'],
}
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in out.items() if k not in ('population_by_county', 'fields_kept', 'esf_license_numbers')}, indent=1)[:4000])
