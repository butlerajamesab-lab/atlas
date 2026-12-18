#!/usr/bin/env python3
"""Prescriber lane v2 (shared pharmacy spine). Written after PRESCRIBER_LANE_KEY_v0.2 was committed
(atlas a7c1783), on Alexander's card of 2026-12-18 06:37 UTC ("Build v4, no per-day ratio").

Carries every v1 output unchanged: it re-runs the v1 builder on the same inputs and checks that both v1
files come out byte-identical (key item R14). Then it adds:
  - address links: NPPES individuals with taxonomy 2084P0800X, 363LP0808X or 207QG0300X whose WA practice
    location has the same address key as a roster hospital or a WA nursing home. Labeled shared_detail.
    A shared address is never called employment or identity.
  - Part D by drug, data year 2024: the WA rows that carry a CMS antipsychotic or opioid flag, for every
    prescriber linked by official ID (v1) or by address. CMS flags are read at the brand + generic pair on
    the national rows of the Geo file. Rows are copied as CMS publishes them; blanks stay blank.
Patients never appear. No per-prescriber totals across drugs, no ranking, no per-day ratio.

Usage: python3 -I build_prescriber_lane_v2.py <key_v0.2> <key_v0.1> <partd_by_provider.csv> <reassign.csv>
       <snf_enr.csv> <hosp_enr.csv> <partd_by_drug.csv> <geo.csv> <nppes.zip> <nh_provider.csv> <pos_hospital.csv>
       <reference_dir> <out_dir>
"""
import csv, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile

(KEY, KEY1, PD, RA, SNF, HOS, NPIBN, GEO, NPPES, NH, POS, REF, OUT) = sys.argv[1:14]
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(KEY))
E = K['expected']
os.makedirs(OUT, exist_ok=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# 1. v1 outputs, rebuilt and checked byte for byte
tmp = tempfile.mkdtemp(prefix='prescriber-v1-')
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_prescriber_lane.py'), KEY1, PD, RA, SNF, HOS, tmp],
               check=True, stdout=subprocess.DEVNULL)
v1 = json.load(open(os.path.join(tmp, 'lane-result.json')))
carried = {}
for name, want in E['R14_v1_files_carried_byte_identical'].items():
    got = sha(os.path.join(tmp, name))
    carried[name] = got
    shutil.copyfile(os.path.join(tmp, name), os.path.join(OUT, name))
official = list(csv.DictReader(open(os.path.join(OUT, 'wa-prescriber-facility-links.csv'))))
shutil.rmtree(tmp)

# 2. CMS drug flags at the brand + generic pair (national rows)
ap_y, ap_n, op_y, op_n = set(), set(), set(), set()
with open(GEO, encoding='utf-8-sig') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_Geo_Lvl'] != 'National':
            continue
        pair = (r['Brnd_Name'], r['Gnrc_Name'])
        (ap_y if r['Antpsyct_Drug_Flag'] == 'Y' else ap_n).add(pair)
        (op_y if r['Opioid_Drug_Flag'] == 'Y' else op_n).add(pair)

# 3. NPPES individuals with the three taxonomies
TAX = ['2084P0800X', '363LP0808X', '207QG0300X']
z = zipfile.ZipFile(NPPES)
main = [n for n in z.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)][0]
plf = [n for n in z.namelist() if re.fullmatch(r'pl_pfile_\d+-\d+\.csv', n)][0]
people = {}
with z.open(main) as f:
    rd = csv.reader(io.TextIOWrapper(f, encoding='utf-8', newline=''))
    h = next(rd)
    ix = {k: i for i, k in enumerate(h)}
    tcols = [ix[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)]
    for row in rd:
        if row[ix['Entity Type Code']] != '1':
            continue
        tx = {row[c] for c in tcols}
        hit = [t for t in TAX if t in tx]
        if not hit:
            continue
        people[row[ix['NPI']]] = {
            'name': ' '.join(x for x in (row[ix['Provider First Name']], row[ix['Provider Last Name (Legal Name)']]) if x),
            'credential': row[ix['Provider Credential Text']], 'tax': hit,
            'locs': [('primary', row[ix['Provider First Line Business Practice Location Address']],
                      row[ix['Provider Business Practice Location Address City Name']],
                      row[ix['Provider Business Practice Location Address State Name']])]}
with z.open(plf) as f:
    rd = csv.reader(io.TextIOWrapper(f, encoding='utf-8', newline=''))
    h = next(rd)
    ix = {k: i for i, k in enumerate(h)}
    for row in rd:
        p = people.get(row[ix['NPI']])
        if p:
            p['locs'].append(('secondary', row[ix['Provider Secondary Practice Location Address- Address Line 1']],
                              row[ix['Provider Secondary Practice Location Address - City Name']],
                              row[ix['Provider Secondary Practice Location Address - State Name']]))
wa_people = {n: p for n, p in people.items() if any(l[3] == 'WA' for l in p['locs'])}

# 4. address key, as defined in the key
DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDINALS = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH '
            'FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()


def ordinal(i):
    return f'{i}{"TH" if 11 <= i % 100 <= 13 else {1: "ST", 2: "ND", 3: "RD"}.get(i % 10, "TH")}'


ORD = {w: ordinal(i) for i, w in enumerate(ORDINALS, 1)}


def words(s):
    return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()


def address_key(line, city):
    t = words(line)
    house = next((i for i, w in enumerate(t) if w.isdigit()), None)
    if house is None:
        return None
    core = next((ORD.get(w, w) for w in t[house + 1:] if w not in DIRS), None)
    if core is None:
        return None
    return '|'.join((t[house], core, ' '.join('MOUNT' if w == 'MT' else w for w in words(city))))


by_key = {}
for n in sorted(wa_people):
    for kind, line, city, state in wa_people[n]['locs']:
        if state == 'WA':
            k = address_key(line, city)
            if k:
                by_key.setdefault(k, {}).setdefault(n, (kind, line, city))

ROSTER = K['roster_ccns']
facilities = []
with open(POS, encoding='latin-1') as fh:
    for r in csv.DictReader(fh):
        if r['PRVDR_NUM'] in ROSTER:
            kind = 'psychiatric hospital' if r['PRVDR_NUM'][2:4] == '40' else 'general hospital with psychiatric unit beds'
            facilities.append((r['PRVDR_NUM'], r['FAC_NAME'], kind, r['ST_ADR'], r['CITY_NAME']))
assert len(facilities) == len(ROSTER) == len({f[0] for f in facilities})
with open(NH, encoding='utf-8-sig') as fh:
    homes = [(r['CMS Certification Number (CCN)'], r['Provider Name'], 'nursing home', r['Provider Address'], r['City/Town'])
             for r in csv.DictReader(fh) if r['State'] == 'WA']
SENTENCE = ('shares a street address key with this facility in the NPPES registry (shared detail); '
            'not proof the person works there or treats anyone there')
addr_rows = []
for ccn, name, kind, street, city in sorted(facilities + homes):
    k = address_key(street, city)
    for n, (lkind, line, lcity) in sorted(by_key.get(k, {}).items()) if k else []:
        p = wa_people[n]
        addr_rows.append([n, p['name'], p['credential'], ' | '.join(p['tax']), ccn, name, kind, street, city,
                          lkind, line, lcity, k, 'shared_detail', SENTENCE])
acols = ['prescriber_npi', 'name_in_nppes', 'credential_in_nppes', 'taxonomies_matched', 'facility_ccn', 'facility_name_as_listed',
         'facility_kind', 'facility_street_as_listed', 'facility_city_as_listed', 'nppes_location_kind', 'nppes_location_line_1',
         'nppes_location_city', 'address_key', 'link_basis', 'link']
with open(os.path.join(OUT, 'wa-prescriber-address-links.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(acols)
    w.writerows(addr_rows)

# 5. Part D by drug: flagged WA rows for every linked prescriber
basis = {}
for r in official:
    basis.setdefault(r['prescriber_npi'], {}).setdefault('official_id', set()).add(r['facility_ccn'])
for r in addr_rows:
    basis.setdefault(r[0], {}).setdefault('shared_detail', set()).add(r[4])
KEEP = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_City', 'Prscrbr_Type', 'Brnd_Name', 'Gnrc_Name',
        'Tot_Clms', 'Tot_30day_Fills', 'Tot_Day_Suply', 'Tot_Drug_Cst', 'Tot_Benes', 'GE65_Sprsn_Flag', 'GE65_Tot_Clms',
        'GE65_Tot_30day_Fills', 'GE65_Tot_Drug_Cst', 'GE65_Tot_Day_Suply', 'GE65_Bene_Sprsn_Flag', 'GE65_Tot_Benes']
n_all = n_wa = 0
wa_ap, wa_ap_p, wa_op, wa_op_p = 0, set(), 0, set()
flagged = []
with open(NPIBN, encoding='utf-8', newline='') as fh:
    rd = csv.reader(fh)
    h = next(rd)
    ix = {k: i for i, k in enumerate(h)}
    st, npi, b, g = ix['Prscrbr_State_Abrvtn'], ix['Prscrbr_NPI'], ix['Brnd_Name'], ix['Gnrc_Name']
    keep = [ix[c] for c in KEEP]
    for row in rd:
        n_all += 1
        if row[st] != 'WA':
            continue
        n_wa += 1
        pair = (row[b], row[g])
        a, o = pair in ap_y, pair in op_y
        if a:
            wa_ap += 1; wa_ap_p.add(row[npi])
        if o:
            wa_op += 1; wa_op_p.add(row[npi])
        if (a or o) and row[npi] in basis:
            bs = basis[row[npi]]
            flagged.append([row[i] for i in keep] + [
                ' and '.join(x for x, y in (('antipsychotic', a), ('opioid', o)) if y),
                ' | '.join(sorted(bs)),
                ' | '.join(sorted(bs.get('official_id', ()))), ' | '.join(sorted(bs.get('shared_detail', ())))])
flagged.sort(key=lambda r: (r[0], r[5], r[6]))
fcols = KEEP + ['cms_drug_flag', 'link_basis', 'facility_ccns_by_official_id', 'facility_ccns_by_shared_address']
with open(os.path.join(OUT, 'wa-linked-prescribers-flagged-drugs-2024.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(fcols)
    w.writerows(flagged)

# 6. grade against the key written before this builder
ccn_kind = {f[0]: f[2] for f in facilities}
roster_rows = [r for r in addr_rows if r[4] in ccn_kind]
home_rows = [r for r in addr_rows if r[6] == 'nursing home']
got = dict({k: v1['values'][k] for k in v1['values']}, **{
    'R07_nppes_individuals_with_taxonomies': [len(people), len(wa_people)] + [sum(1 for p in wa_people.values() if t in p['tax']) for t in TAX],
    'R08_address_links_roster': [len(roster_rows), len({r[4] for r in roster_rows}), len({r[0] for r in roster_rows})],
    'R09_address_links_homes': [len(home_rows), len({r[4] for r in home_rows})],
    'R10_cms_flag_pairs': [len(ap_y), len({x[1] for x in ap_y}), len(op_y), len({x[1] for x in op_y}), len(ap_y & op_y)],
    'R11_wa_by_drug_rows': [n_wa, wa_ap, len(wa_ap_p), wa_op, len(wa_op_p)],
    'R12_linked_prescribers_all': len(basis),
    'R13_flagged_rows_for_linked': [len(flagged), len({r[0] for r in flagged}), sum(1 for r in flagged if 'antipsychotic' in r[19]),
                                    sum(1 for r in flagged if 'opioid' in r[19])],
    'R14_v1_files_carried_byte_identical': carried})
graded = {k: got[k] == v for k, v in E.items()}

# 7. traps that can be checked on the files themselves
BAD = re.compile(r'works at|employed by|on staff|staff of|polypharmacy', re.I)
traps = {
    'address rows all shared_detail with the sentence': all(r[13] == 'shared_detail' and r[14] == SENTENCE for r in addr_rows),
    'no employment wording in address or by-drug files': not any(BAD.search(','.join(r)) for r in addr_rows + flagged),
    'by-drug rows sorted by NPI, brand, generic': flagged == sorted(flagged, key=lambda r: (r[0], r[5], r[6])),
    'suppressed GE65 claims stay blank': all(r[13] == '' for r in flagged if r[12]),
    'no risk score or beneficiary demographic column': not any(re.search(r'risk|age|race|sex|dual', c, re.I) for c in fcols + acols),
}
summary = {'key': K['key_id'], 'key_version': K['key_version'], 'passed': sum(graded.values()), 'of': len(graded), 'graded': graded,
           'values': got, 'traps_checked': traps, 'part_d_by_drug_rows_read': n_all,
           'blank_ge65_claims_in_flagged_rows': sum(1 for r in flagged if r[13] == ''),
           'v1_record_types_behind_links': v1['record_types_behind_links'],
           'inputs_sha256': {os.path.basename(p): sha(p) for p in (PD, RA, SNF, HOS, NPIBN, GEO, NPPES, NH, POS)}}
json.dump(summary, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1)

# 8. tools, reference, checksums
for sub in ('tools', 'reference'):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
for p in (os.path.abspath(__file__), os.path.join(HERE, 'build_prescriber_lane.py'), KEY, KEY1):
    shutil.copyfile(p, os.path.join(OUT, 'tools', os.path.basename(p)))
for n in sorted(os.listdir(REF)):
    shutil.copyfile(os.path.join(REF, n), os.path.join(OUT, 'reference', n))
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for root, _, files in sorted(os.walk(OUT)):
        for n in sorted(files):
            p = os.path.join(root, n)
            rel = os.path.relpath(p, OUT)
            if rel != 'SHA256SUMS':
                fh.write(f'{sha(p)}  ./{rel}\n')
print(json.dumps({k: summary[k] for k in ('passed', 'of', 'graded', 'traps_checked')}, indent=1))
if summary['passed'] != summary['of'] or not all(traps.values()):
    sys.exit(1)
