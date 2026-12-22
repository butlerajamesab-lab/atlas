#!/usr/bin/env python3
"""United States roll-up of the 53 sealed state pharmacy bundles (export format 0.1-DRAFT), built with the shared bundle core.

Key: US_PHARMACY_STATE_BUNDLES_KEY_v0.3.json, committed before this builder (atlas 5e5812b). Alexander asked (2026-12-20
23:32 UTC) whether the pharmacy lane is statewide or nationwide; this roll-up stands over every state bundle.

What it does:
  - pins every member: seal = sha256 of the member's SHA256SUMS; the member's manifest.json must match its own SHA256SUMS
    line, and name the bundle and state the key names, before any total is read from it;
  - carries one summary record per member (its totals as it states them), one record per Part D state code with no bundle,
    one per hospital state code with no bundle, and DEA's national line for each year and drug beside the members' sum;
  - checks each member's totals against the national release files they came from, and stops on any difference;
  - carries no prescriber, citation or owner-role row and runs no finding definition (each lives in its state bundle);
  - never adds paying companies, facilities or grams across drugs; every list is in state-code order, never by size.

0.2.0 (2026-12-22), key v0.7: the roll-up of the members' next versions (WA v4, every other state v2), which add the
prescriber spine. It pins the new seals, checks each member's spine totals against the spine release, counts the national
distinct figures from the release's 53 role files (never from a sum of per-state counts), and adds U20 to U22 and two streams:
the national spine figures, and the roles at facilities whose state has no bundle. U01 to U13, every gap and every
non-member record are carried unchanged; a member record changes only in its bundle name, seal and superseded seal.
One gap is restated (key v0.7): v1 said facilities with a role are not counted nationally; filed by the facility's own
state they are counted once each (U20), so the gap now holds back companies and grams only.

Usage: python3 -I build_us_pharmacy_rollup.py <pharmacy-lane dir> <export-format tools dir> <member dir pattern with {st}> <key v0.7 json> <out_dir>
"""
import csv, collections, hashlib, json, os, sys
from decimal import Decimal

L, TOOLS, PATTERN, KEYP, OUT = sys.argv[1:6]
if '{st}' not in PATTERN:
    raise SystemExit(__doc__)
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402
from bundle_core import BuildError  # noqa: E402

BUILDER_VERSION = '0.2.0'
HERE = os.path.dirname(os.path.abspath(__file__))
KEY = json.load(open(KEYP, encoding='utf-8'))
if (KEY['key_id'], KEY['key_version']) != ('US_PHARMACY_STATE_BUNDLES_KEY', '0.7'):
    raise BuildError('the key given is not US_PHARMACY_STATE_BUNDLES_KEY v0.7')
J = KEY['definitions']['jurisdictions']
NAMES_B = KEY['definitions']['prescriber_spine']['bundles']   # the members' next versions
NAME = KEY['definitions']['prescriber_spine']['rollup']['name']
REL, AREL, SREL = 'national-2026-12-v1', 'dea-arcos-2026-12-v1', 'prescriber-spine-2026-12-v1'
STATE_NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
               'DC': 'District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa',
               'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts',
               'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana',
               'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico',
               'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico',
               'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia',
               'VT': 'Vermont', 'WA': 'Washington', 'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
CODE_NAMES = {'AA': 'Armed Forces Americas', 'AE': 'Armed Forces Europe', 'AP': 'Armed Forces Pacific', 'AS': 'American Samoa',
              'FM': 'Federated States of Micronesia', 'MP': 'Northern Mariana Islands', 'VI': 'U.S. Virgin Islands', 'XX': 'no state given (XX)',
              'ZZ': 'outside the U.S. (ZZ)'}
S = bc.S
P = lambda *a: os.path.join(L, *a)
f0 = lambda v: f'{v:,}'
money = lambda v: f'${Decimal(v):,.2f}'
pl = lambda v, one, many: f'{f0(v)} {one if v == 1 else many}'
dec = lambda v: Decimal(v) if v not in ('', None) else Decimal(0)
sha_b = lambda b: hashlib.sha256(b).hexdigest()
csv.field_size_limit(1 << 30)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 22), b''):
            h.update(x)
    return h.hexdigest()


def pins_of(fn):
    return dict(reversed(line.split()) for line in open(os.path.join(HERE, fn), encoding='utf-8') if line.strip())


def sums_of(folder, pin):
    b_ = open(P(folder, 'SHA256SUMS'), 'rb').read()
    if sha_b(b_) != pin:
        raise BuildError(f'{folder}: SHA256SUMS is not the one pinned')
    return dict(reversed(l.split('  ', 1)) for l in b_.decode().splitlines())


# each release: SHA256SUMS must match its pin and lists every data file; README.md and lane-result.json are pinned by name
REL_PINS, ARC_PINS, SP_PINS = pins_of('national-release-pins.sha256'), pins_of('dea-arcos-release-pins.sha256'), pins_of('prescriber-spine-release-pins.sha256')
REL_SUMS, ARC_SUMS, SP_SUMS = sums_of(REL, REL_PINS['SHA256SUMS']), sums_of(AREL, ARC_PINS['SHA256SUMS']), sums_of(SREL, SP_PINS['SHA256SUMS'])
for folder, pins_, sums_ in ((REL, REL_PINS, REL_SUMS), (AREL, ARC_PINS, ARC_SUMS), (SREL, SP_PINS, SP_SUMS)):
    for f_, h_ in pins_.items():
        if f_ != 'SHA256SUMS':
            sums_[f_] = h_
SP_SUMS['SHA256SUMS'] = SP_PINS['SHA256SUMS']
SEALS_BEFORE = pins_of('superseded-bundle-seals.sha256')   # the seals the superseded roll-up pinned, and its own (US)

b = bc.Bundle(NAME, os.path.abspath(__file__), 'pharmacy.us_rollup', BUILDER_VERSION,
              {'state': 'US', 'domain': 'pharmacy', 'what': 'United States roll-up of the 53 sealed state pharmacy bundles, with what no bundle holds',
               'members': len(J)})
LUM, CMS, DEA = 'Luminari pharmacy lane', 'Centers for Medicare & Medicaid Services (CMS)', 'U.S. Drug Enforcement Administration, Diversion Control Division'
ARC_URL = 'https://www.deadiversion.usdoj.gov/arcos/retail_drug_summary/'


def rdoc(key, folder, sums, rel_path, what, party, url, release, read='2026-12-21'):
    path = P(folder, rel_path)
    if rel_path not in sums:
        raise BuildError(f'{folder}/{rel_path} is not in its SHA256SUMS')
    b.doc(key, path, what, party, url, release, read, expect_sha=sums[rel_path])


rdoc('nat_readme', REL, REL_SUMS, 'README.md', 'pharmacy lane national release README (method, limits, key and grade)', LUM, f'pharmacy-lane/{REL}/', '2026-12')
rdoc('nat_result', REL, REL_SUMS, 'lane-result.json', 'pharmacy lane national release grade against its key (53 of 53, WA proof)', LUM, f'pharmacy-lane/{REL}/', '2026-12')
rdoc('nat_op_totals', REL, REL_SUMS, 'national/us-open-payments-totals-by-prescriber-state-2024.csv',
     'Open Payments PY2024 totals by prescriber Part D state code, every code (national release)', LUM, f'pharmacy-lane/{REL}/national/', '2026-12')
rdoc('nat_op_extra', REL, REL_SUMS, 'national/us-prescriber-industry-payments-2024-codes-without-a-bundle.csv',
     'Part D 2024 prescribers in state codes with no bundle, with their Open Payments PY2024 totals (national release)', LUM, f'pharmacy-lane/{REL}/national/', '2026-12')
rdoc('nat_roles_extra', REL, REL_SUMS, 'national/us-prescriber-owner-roles-codes-without-a-bundle.csv',
     'owner and control roles of prescribers in state codes with no bundle, by official ID (national release)', LUM, f'pharmacy-lane/{REL}/national/', '2026-12')
rdoc('nat_hosp_extra', REL, REL_SUMS, 'national/us-hospital-drug-citations-codes-without-a-bundle.csv',
     'QCOR hospital drug citations in state codes with no bundle (national release)', LUM, f'pharmacy-lane/{REL}/national/', '2026-12')
rdoc('arcos_readme', AREL, ARC_SUMS, 'README.md', 'pharmacy lane DEA ARCOS release README (method, limits, key and grade)', LUM, ARC_URL, '2026-12-21')
rdoc('arcos_result', AREL, ARC_SUMS, 'lane-result.json', "DEA ARCOS release grade against its key (checks A01-A07, the differences inside DEA's own reports)", LUM, ARC_URL, '2026-12-21')
rdoc('arcos_totals', AREL, ARC_SUMS, 'national/us-dea-arcos-drug-totals.csv', "DEA ARCOS Report 02 total line per year and drug, as DEA prints it", DEA, ARC_URL, '2026-12-21')
rdoc('arcos_extra', AREL, ARC_SUMS, 'national/us-dea-arcos-codes-without-a-bundle.csv', 'DEA ARCOS rows for American Samoa and the U.S. Virgin Islands (Reports 01 and 05)', DEA, ARC_URL, '2026-12-21')
SP_URL = f'pharmacy-lane/{SREL}/'
rdoc('spine_readme', SREL, SP_SUMS, 'README.md', 'pharmacy lane prescriber spine release README (method, limits, key and grade)', LUM, SP_URL, '2026-12-22', '2026-12-22')
rdoc('spine_result', SREL, SP_SUMS, 'lane-result.json', 'prescriber spine release grade against its key (checks S01-S09, with the national distinct counts)', LUM, SP_URL, '2026-12-22', '2026-12-22')
rdoc('spine_sums', SREL, SP_SUMS, 'SHA256SUMS', "fingerprint list of the prescriber spine release (names the 53 state role files the national distinct counts are counted from)", LUM, SP_URL, '2026-12-22', '2026-12-22')
rdoc('spine_table', SREL, SP_SUMS, 'national/us-prescriber-spine-by-facility-state.csv', 'roles, prescribers, facilities with a role and facilities enrolled, by facility state (prescriber spine release)', LUM, SP_URL + 'national/', '2026-12-22', '2026-12-22')
rdoc('spine_noslice_roles', SREL, SP_SUMS, 'national/us-prescriber-owner-roles-at-facilities-with-no-bundle.csv', 'owner and control roles that Part D prescribers hold, at facilities enrolled in a state code with no bundle (prescriber spine release)', LUM, SP_URL + 'national/', '2026-12-22', '2026-12-22')
rdoc('spine_noslice_pop', SREL, SP_SUMS, 'national/us-facility-enrollments-with-no-bundle.csv', "enrollments in CMS's six Enrollments files under a state code with no bundle (prescriber spine release)", LUM, SP_URL + 'national/', '2026-12-22', '2026-12-22')
b.doc('key', KEYP, 'answer key US_PHARMACY_STATE_BUNDLES_KEY v0.7 (committed before this builder was changed)', LUM, 'atlas docs/keys/pharmacy-lane/', '2026-12-22', '2026-12-22')
D_ = lambda k: f'[D:{S(b.doc_by_key[k])}]'

# ---------- members ----------
pins, MT, MAN = [], {}, {}
for st in J:
    d = PATTERN.replace('{st}', st.lower())
    sums_b = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
    listed = dict(reversed(l.split('  ', 1)) for l in sums_b.decode().splitlines())
    man_b = open(os.path.join(d, 'manifest.json'), 'rb').read()
    if listed.get('manifest.json') != sha_b(man_b):
        raise BuildError(f'{st}: manifest.json does not match its SHA256SUMS line')
    man = json.loads(man_b)
    if man['bundle'] != NAMES_B[st] or man['scope']['state'] != st:
        raise BuildError(f"{st}: the pinned bundle is {man['bundle']} for {man['scope']['state']}, not {NAMES_B[st]}")
    if man['national_release']['SHA256SUMS_sha256'] != REL_PINS['SHA256SUMS'] or man['dea_arcos_release']['SHA256SUMS_sha256'] != ARC_PINS['SHA256SUMS']:
        raise BuildError(f'{st}: built from another national or ARCOS release')
    if man.get('prescriber_spine_release', {}).get('SHA256SUMS_sha256') != SP_PINS['SHA256SUMS']:
        raise BuildError(f'{st}: built from another prescriber spine release, or from none')
    if man.get('supersedes') != SEALS_BEFORE[st]:
        raise BuildError(f'{st}: the member does not supersede the bundle the earlier roll-up pinned')
    MT[st] = {t['id']: t['value'] for t in man['totals']}
    MAN[st] = man
    b.doc(f'm_{st}', os.path.join(d, 'SHA256SUMS'), f'sealed bundle fingerprint list of {NAMES_B[st]} (its sha256 is the seal)', LUM,
          f'export-format/bundles/{NAMES_B[st]}/bundle/SHA256SUMS', '2026-12-22', '2026-12-22')
    pins.append({'jurisdiction': st, 'bundle': NAMES_B[st], 'seal': sha_b(sums_b), 'supersedes': man.get('supersedes')})

# ---------- national files, and the checks of every member against them ----------
rows = lambda k: list(csv.DictReader(open(b.doc_paths[k], encoding='utf-8', newline='')))
OPT = {r['state']: r for r in rows('nat_op_totals')}
OPX = rows('nat_op_extra')
RX = rows('nat_roles_extra')
HX = rows('nat_hosp_extra')
AT = rows('arcos_totals')
AX = rows('arcos_extra')
NR = json.load(open(b.doc_paths['nat_result'], encoding='utf-8'))['measured']
bad = []
for st in J:
    t, o, m = MT[st], OPT[st], NR[st]
    if [t['T02'][0], t['T02'][1], t['T02'][2], t['T02'][3]] != [int(o['general_payment_records']), int(o['prescribers_with_a_general_record']), o['general_total_usd'], int(o['general_paying_companies'])]:
        bad.append(f'{st} T02 vs national payments file')
    if t['T01'] != m['partd']['prescribers'] or t['T04'] != m['owner_roles'] or t['T05'] != [m['nursing_homes']['citations'], m['nursing_homes']['homes']] \
            or t['T08'] != [m['hospitals']['citations'], m['hospitals']['hospitals'], m['hospitals']['survey_events']]:
        bad.append(f'{st} totals vs the national release grade')
if bad:
    raise BuildError('a member differs from the national release: ' + '; '.join(bad))
EXTRA = sorted({r['Prscrbr_State_Abrvtn'] for r in OPX})
if EXTRA != sorted(KEY['expected']['extra_codes_prescribers']) or set(EXTRA) & set(J):
    raise BuildError(f'codes without a bundle are {EXTRA}')
if sorted(set(OPT) - set(J)) != EXTRA:
    raise BuildError('the payments totals file holds other codes than the members and the codes without a bundle')
ex_presc = collections.Counter(r['Prscrbr_State_Abrvtn'] for r in OPX)
npi_code = {r['Prscrbr_NPI']: r['Prscrbr_State_Abrvtn'] for r in OPX}
ex_roles = collections.defaultdict(list)
for r in RX:
    if r['prescriber_npi'] not in npi_code:
        raise BuildError(f"owner role of NPI {r['prescriber_npi']} names no prescriber of the codes without a bundle")
    ex_roles[npi_code[r['prescriber_npi']]].append(r)
for c in EXTRA:
    if int(OPT[c]['prescribers_with_a_general_record']) != sum(1 for r in OPX if r['Prscrbr_State_Abrvtn'] == c and int(r['general_payment_records'] or 0) > 0):
        raise BuildError(f'{c}: prescribers with a general record differ between the two national files')

# ---------- the prescriber spine: each member against the spine release, then the national distinct counts ----------
OF = ('hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc')
ST_TAB = {r['facility_enrollment_state']: r for r in rows('spine_table')}
if sorted(ST_TAB) != sorted(J):
    raise BuildError('the spine table does not hold exactly the 53 members')
bad = []
for st in J:
    t, r = MT[st], ST_TAB[st]
    if t.get('T20') != [int(r['roles']), int(r['prescribers']), int(r['facilities_with_a_role'])] or t.get('T21') != [int(r['enrollments_in_the_six_files'])] + [int(r['enrollments_' + k]) for k in OF] \
            or t.get('T22') != [int(r['roles_part_d_code_same_state']), int(r['roles_part_d_code_another_state_with_a_bundle']), int(r['roles_part_d_code_without_a_bundle']), int(r['prescribers_whose_part_d_code_is_not_this_state'])]:
        bad.append(st)
if bad:
    raise BuildError('a member\'s spine totals differ from the spine release: ' + ', '.join(bad))
ROLES = []   # every role row of the 53 state files, read from the release itself (each file must match its SHA256SUMS line)
for st in J:
    f_ = f'{st.lower()}/{st.lower()}-prescriber-owner-roles-by-facility-state.csv'
    if sha(P(SREL, f_)) != SP_SUMS[f_]:
        raise BuildError(f'{SREL}/{f_} differs from its SHA256SUMS line')
    ROLES += list(csv.DictReader(open(P(SREL, f_), encoding='utf-8', newline='')))
NSR, NSP = rows('spine_noslice_roles'), rows('spine_noslice_pop')
SP_NAT = [len(ROLES), len({r['prescriber_npi'] for r in ROLES}), len({r['enrollment_id'] for r in ROLES}), sum(MT[st]['T21'][0] for st in J)]
f53 = [r for r in ROLES + NSR if r['prescriber_part_d_state_2024'] in J]
home, fst = collections.defaultdict(set), collections.defaultdict(set)
for r in f53:
    home[r['prescriber_npi']].add(r['prescriber_part_d_state_2024'])
    fst[r['prescriber_npi']].add(r['facility_enrollment_state'])
SP_X = [sum(1 for k in home if any(x not in home[k] for x in fst[k])), sum(1 for k in home if len(fst[k]) >= 2), sum(1 for k in home if not (fst[k] & home[k]))]
SR = {c['id']: c for c in json.load(open(b.doc_paths['spine_result'], encoding='utf-8'))['checks']}
if not all(c['pass'] for c in SR.values()) or SR['S03']['measured'][:4] != SP_NAT[:3] + [len(NSR)] or SR['S05']['measured'][:2] != [len(f53), len(home)] or SR['S05']['measured'][2:] != SP_X \
        or SR['S09']['measured'][0] != SP_NAT[3] or SP_NAT[0] != sum(MT[st]['T20'][0] for st in J) or SP_NAT[2] != sum(MT[st]['T20'][2] for st in J):
    raise BuildError('the national spine counts differ from the spine release grade or from the members')
NS_CODES = sorted({r['enrollment_state'] for r in NSP})

# ---------- records ----------
for st in J:
    t, man = MT[st], MAN[st]
    fields = {'state': st, 'bundle': NAMES_B[st], 'seal': pins[J.index(st)]['seal'], 'supersedes': man.get('supersedes') or '',
              'partd_prescribers_2024': str(t['T01']), 'general_payment_records': str(t['T02'][0]), 'prescribers_with_a_general_record': str(t['T02'][1]),
              'general_total_usd': t['T02'][2], 'general_paying_companies': str(t['T02'][3]),
              'owner_roles': str(t['T04'][0]), 'prescribers_with_a_role': str(t['T04'][1]), 'facilities_with_a_role': str(t['T04'][2]),
              'nh_drug_citations': str(t['T05'][0]), 'nh_homes_cited': str(t['T05'][1]), 'nh_g_to_l_citations': str(t['T06'][0]), 'nh_g_to_l_homes': str(t['T06'][1]),
              'hospital_drug_citations': str(t['T08'][0]), 'hospitals_cited': str(t['T08'][1]), 'psychiatric_hospital_citations': str(t['T09'][0]),
              'medicaid_prescriptions_2024': str(t['T10'][0]) if 'T10' in t else '', 'medicaid_amount_usd_2024': t['T10'][1] if 'T10' in t else '',
              'pmp_dispensing_records': str(t['T11'][0]) if 'T11' in t else '',
              'cms_statements_published': str(t['T12'][0]), 'cms_statements_held_name_screen': str(t['T12'][1]), 'cms_statements_truncated_mark': str(t['T12'][2]),
              'arcos_drugs_listed': str(len(t['T13']))}
    b.record('rollup_member', NAMES_B[st], f'state:{st}', 'state', STATE_NAMES[st], fields, f'm_{st}')
for c in EXTRA:
    o = OPT[c]
    b.record('rollup_code_without_a_bundle', REL, f'code:{c}', 'part_d_state_code', CODE_NAMES[c],
             {'code': c, 'partd_prescribers_2024': str(ex_presc[c]), 'general_payment_records': o['general_payment_records'],
              'prescribers_with_a_general_record': o['prescribers_with_a_general_record'], 'general_total_usd': o['general_total_usd'],
              'owner_roles': str(len(ex_roles[c])), 'prescribers_with_a_role': str(len({r['prescriber_npi'] for r in ex_roles[c]}))},
             'nat_op_extra', extra={'also_from_doc_ids': [b.doc_by_key['nat_op_totals'], b.doc_by_key['nat_roles_extra']]})
HCODES = sorted({r['state'] for r in HX})
for c in HCODES:
    hr = [r for r in HX if r['state'] == c]
    b.record('rollup_hospitals_outside_the_53', REL, f'code:{c}', 'part_d_state_code', CODE_NAMES[c],
             {'code': c, 'hospital_drug_citations': str(len(hr)), 'hospitals_cited': str(len({r['ccn'] for r in hr})),
              'survey_events': str(len({r['survey_event_id'] for r in hr})), 'first_survey': min(r['survey_date'] for r in hr), 'last_survey': max(r['survey_date'] for r in hr),
              'held_by_name_screen': str(sum(1 for r in hr if r['status'] != 'published'))}, 'nat_hosp_extra')
AXS = collections.defaultdict(Decimal)
for r in AX:
    if r['report'] == '01':
        AXS[(r['year'], r['drug_code'], r['state'])] += Decimal(r['grams_total'])
ARC = []
for r in sorted(AT, key=lambda r: (r['year'], r['drug_code'])):
    y, dc = r['year'], r['drug_code']
    mem = [(st, row) for st in J for row in MT[st]['T13'] if row[0] == dc and row[1 if y == '2024' else 2] != '']
    msum = sum(Decimal(row[1 if y == '2024' else 2]) for _, row in mem)
    a_, v_ = AXS.get((y, dc, 'AS')), AXS.get((y, dc, 'VI'))
    diff = Decimal(r['grams_total']) - msum - (a_ or 0) - (v_ or 0)
    if abs(diff) > Decimal('0.10'):
        raise BuildError(f'ARCOS {y} {dc}: DEA total line differs from its rows by {diff} g')
    fields = {'year': y, 'drug_code': dc, 'drug_name': r['drug_name'], 'dea_total_line_grams': r['grams_total'],
              'dea_total_line_q1': r['grams_q1'], 'dea_total_line_q2': r['grams_q2'], 'dea_total_line_q3': r['grams_q3'], 'dea_total_line_q4': r['grams_q4'],
              'members_sum_grams': f'{msum:.2f}', 'members_with_a_row': str(len(mem)),
              'as_grams': f'{a_:.2f}' if a_ is not None else '', 'vi_grams': f'{v_:.2f}' if v_ is not None else '',
              'dea_total_line_minus_all_rows_grams': f'{diff:.2f}'}
    ARC.append(fields)
    b.record('rollup_dea_national_line', AREL, f'dea_drug:{dc}', 'dea_drug_code', r['drug_name'], fields, 'arcos_totals',
             extra={'also_from_doc_ids': [b.doc_by_key['arcos_extra']] + [b.doc_by_key[f'm_{st}'] for st, _ in mem]})
# the prescriber spine (0.2.0): made after every earlier record
b.record('rollup_prescriber_spine_national', SREL, 'country:US', 'country', 'United States',
         {'roles_at_facilities_in_the_53_members': str(SP_NAT[0]), 'prescribers_holding_them': str(SP_NAT[1]), 'facilities_with_a_role': str(SP_NAT[2]), 'facilities_enrolled_in_the_53_members': str(SP_NAT[3]),
          'roles_at_facilities_with_no_bundle': str(len(NSR)), 'prescribers_holding_those': str(len({r['prescriber_npi'] for r in NSR})),
          'roles_all_codes': str(len(ROLES) + len(NSR)), 'prescribers_all_codes': str(len({r['prescriber_npi'] for r in ROLES + NSR})), 'facilities_with_a_role_all_codes': str(len({r['enrollment_id'] for r in ROLES + NSR})),
          'roles_where_the_part_d_code_is_not_the_facility_state': str(sum(1 for r in ROLES if r['prescriber_part_d_state_2024'] != r['facility_enrollment_state'])),
          'roles_under_the_53_part_d_state_files': str(len(f53)), 'prescribers_under_the_53_part_d_state_files': str(len(home)),
          'prescribers_with_a_role_outside_their_part_d_state': str(SP_X[0]), 'prescribers_with_roles_in_two_or_more_facility_states': str(SP_X[1]), 'prescribers_with_every_role_outside_their_part_d_state': str(SP_X[2]),
          'counted_from': 'the 53 state role files and the no-bundle role file of the prescriber spine release, each prescriber and facility once'},
         'spine_result', extra={'also_from_doc_ids': [b.doc_by_key['spine_sums'], b.doc_by_key['spine_noslice_roles']]})
for c in NS_CODES:
    rr_ = [r for r in NSR if r['facility_enrollment_state'] == c]
    if rr_:
        b.record('rollup_roles_with_no_slice', SREL, f'code:{c}', 'part_d_state_code', CODE_NAMES[c],
                 {'facility_state_code': c, 'roles': str(len(rr_)), 'prescribers': str(len({r['prescriber_npi'] for r in rr_})), 'facilities_with_a_role': str(len({r['enrollment_id'] for r in rr_})),
                  'enrollments_in_the_six_files': str(sum(1 for r in NSP if r['enrollment_state'] == c))}, 'spine_noslice_roles', extra={'also_from_doc_ids': [b.doc_by_key['spine_noslice_pop']]})

# ---------- totals ----------
sm = lambda f: sum(f(MT[st]) for st in J)
m_presc, x_presc = sm(lambda t: t['T01']), sum(ex_presc.values())
m_op = [sm(lambda t: t['T02'][0]), sm(lambda t: t['T02'][1]), sum(Decimal(MT[st]['T02'][2]) for st in J)]
x_op = [sum(int(OPT[c]['general_payment_records']) for c in EXTRA), sum(int(OPT[c]['prescribers_with_a_general_record']) for c in EXTRA),
        sum(Decimal(OPT[c]['general_total_usd']) for c in EXTRA)]
m_roles, x_roles = [sm(lambda t: t['T04'][0]), sm(lambda t: t['T04'][1])], [len(RX), len({r['prescriber_npi'] for r in RX})]
med = [st for st in J if 'T10' in MT[st]]
m_med = [sum(MT[st]['T10'][0] for st in med), sum(Decimal(MT[st]['T10'][1]) for st in med)]
nh = [sm(lambda t: t['T05'][0]), sm(lambda t: t['T05'][1]), sm(lambda t: t['T06'][0]), sm(lambda t: t['T06'][1])]
cms = [sm(lambda t: t['T12'][0]), sm(lambda t: t['T12'][1]), sm(lambda t: t['T12'][2])]
hm = [sm(lambda t: t['T08'][0]), sm(lambda t: t['T08'][1]), sm(lambda t: t['T09'][0])]
hx = len(HX)
T = b.total
T('U01', 'State bundles pinned', len(J), 'bundles', "one per state code in CMS's nursing-home provider file (50 states, DC, GU, PR); seals listed under pins in the manifest",
  [f'm_{st}' for st in J])
T('U02', 'Part D prescribers 2024: national / in the 53 members / in codes with no bundle', [m_presc + x_presc, m_presc, x_presc], 'prescribers (NPI)',
  "members: each bundle's T01; codes with no bundle: rows of the national file", ['nat_op_extra'] + [f'm_{st}' for st in J])
b.totals[-1]['codes_without_a_bundle'] = dict(sorted(ex_presc.items()))
T('U03', 'Open Payments PY2024 general payment records: national / members / codes with no bundle', [m_op[0] + x_op[0], m_op[0], x_op[0]], 'records',
  "members: each bundle's T02; codes with no bundle: the national totals file", ['nat_op_totals'])
T('U04', 'Open Payments PY2024 general payments in US dollars: national / members / codes with no bundle', [str(m_op[2] + x_op[2]), str(m_op[2]), str(x_op[2])], 'US dollars',
  'summed to the cent from the same rows as U03', ['nat_op_totals'])
T('U05', 'Prescribers with at least one general payment record: national / members / codes with no bundle', [m_op[1] + x_op[1], m_op[1], x_op[1]], 'prescribers (NPI)',
  'a prescriber counts in one state code only (their Part D state)', ['nat_op_totals'])
T('U06', 'Owner or control roles held by prescribers, by official ID: national / members / codes with no bundle', [m_roles[0] + x_roles[0], m_roles[0], x_roles[0]], 'roles',
  "members: each bundle's T04; facilities are not added across states (one facility can hold roles of prescribers from several states)", ['nat_roles_extra'])
T('U07', 'Prescribers holding an owner or control role: national / members / codes with no bundle', [m_roles[1] + x_roles[1], m_roles[1], x_roles[1]], 'prescribers (NPI)',
  'a prescriber counts in one state code only', ['nat_roles_extra'])
T('U08', 'Nursing-home drug citations (F605, F755-F761): citations / homes / graded G to L / homes with one graded G to L', nh, 'citations / homes',
  "sum of each bundle's T05 and T06; every nursing-home drug citation is in a member", ['nat_result'])
T('U09', "CMS's own statement text for those citations: published / held by the lane's name screen / carrying CMS's own [TRUNCATED] mark", cms, 'citations',
  "sum of each bundle's T12", ['nat_result'])
T('U10', 'Hospital drug citations (QCOR): national / members / codes with no bundle', [hm[0] + hx, hm[0], hx], 'citations', "members: each bundle's T08", ['nat_hosp_extra'])
b.totals[-1]['codes_without_a_bundle'] = {c: sum(1 for r in HX if r['state'] == c) for c in HCODES}
T('U11', 'Hospital drug citations in the members: hospitals cited / citations at psychiatric hospitals', [hm[1], hm[2]], 'hospitals / citations', "sum of each bundle's T08 and T09", ['nat_result'])
T('U12', 'Medicaid 2024 in the members with rows: members / prescriptions / US dollars before rebates', [len(med), m_med[0], str(m_med[1])], 'members / prescriptions / US dollars',
  "sum of each bundle's T10; Guam has no rows in the State Drug Utilization Data", ['nat_readme'])
T('U13', "DEA ARCOS: drugs per year with a total line / largest difference between DEA's total line and the sum of its state rows (grams)",
  [len({x['drug_code'] for x in ARC}), str(max(abs(Decimal(x['dea_total_line_minus_all_rows_grams'])) for x in ARC))], 'drugs / grams',
  "DEA's Report 02 total line beside the members' T13 and the AS and VI rows; never added across drugs", ['arcos_totals', 'arcos_extra'])
T('U20', "Owner or control roles Part D prescribers hold at facilities enrolled in the 53 members: roles / prescribers / facilities with a role / facilities enrolled", SP_NAT, 'roles / prescribers (NPI) / facilities / facilities',
  "counted once each from the spine release's 53 role files; prescribers are distinct NPIs in the whole set, never a sum of the members' counts", ['spine_result', 'spine_sums', 'spine_table'])
T('U21', 'Roles at facilities enrolled under a state code with no bundle: roles / prescribers', [len(NSR), len({r['prescriber_npi'] for r in NSR})], 'roles / prescribers (NPI)',
  "rows of the release's no-bundle role file", ['spine_noslice_roles'])
b.totals[-1]['codes_without_a_bundle'] = {c: sum(1 for r in NSR if r['facility_enrollment_state'] == c) for c in NS_CODES}
T('U22', 'Prescribers under the 53 Part D state files with a role outside their Part D state / with roles in two or more facility states / with every role outside their Part D state', SP_X, 'prescribers (NPI)',
  "the Part D file's state for the prescriber beside the Enrollments file's state for the facility; counted over the 53 Part D state files", ['spine_result', 'spine_sums'])

# ---------- gaps ----------
G = {}
G['codes'] = b.gap('scope_limit', 'Part D state codes with no bundle (' + ', '.join(f'{c} {CODE_NAMES[c]}' for c in EXTRA) + ') and hospitals in MP and VI',
                   "a bundle is built for each state code in CMS's nursing-home provider file; these codes have no nursing home there",
                   ['a bundle for these codes; their prescribers, payments, roles and hospital citations are in the national release files, named there'],
                   'the national release files (pharmacy-lane/national-2026-12-v1/national/)')
G['pmp'] = b.gap('not_public', 'prescription monitoring program (PMP) dispensing data for every state but Washington',
                 'only Washington publishes PMP data openly (data.wa.gov); each other bundle names it as its own gap',
                 ['a national reading of controlled-substance dispensing'], "each state's PMP agency (records requests are drafted only; Luminar sends them)")
RG = KEY['expected']['carried_forward']['rollup']['restated_gap']['restated']   # key v0.7: the facilities with a role are counted once each in this version (U20)
G['notsum'] = b.gap('scope_limit', RG['item'],
                    'one company pays in many states, so a sum over states would count it again; grams of different drugs are not one quantity',
                    [RG['blocks']], 'the raw national files, counted once by company ID')
G['ratio'] = b.gap('scope_limit', "DEA's grams per 100,000 people and average grams per buyer", 'they are ratios, and the lane prints no ratio without Alexander\'s word',
                   ['any per-person reading of the ARCOS figures'], "DEA's ARCOS PDFs, held in the lane's raw inputs")
G['ward'] = b.gap('not_in_files', 'drugs given on a hospital ward or in a clinic, and prescriber-level Medicaid or private prescribing',
                  'Part D counts Medicare outpatient dispensing; Medicaid is published by state', ['any national prescriber-level view beyond Medicare'], 'not published')
G['spine_noslice'] = b.gap('scope_limit', 'a bundle for the roles at facilities enrolled in ' + ' and '.join(f'the {CODE_NAMES[c]} ({c})' for c in NS_CODES if any(r['facility_enrollment_state'] == c for r in NSR)),
                           'a role is filed in the bundle of the facility\'s state, and these state codes have no bundle',
                           ['reading those roles in a state bundle; they are counted here and listed in the prescriber spine release'], f'the prescriber spine release ({SP_URL}national/)')
G['spine_ties'] = b.gap('not_in_files', "a prescriber's ties to a facility other than a listed owner, officer, director or managing role, and the state of a prescriber's Part D record in any year but 2024",
                        "CMS's owner files list roles of ownership and control, and the lane holds one year of Part D", ['reading a role as care given at the facility, and any reading of a change of state over time'],
                        'CMS reassignment and enrollment files; earlier and later Part D files')
Gt = lambda k: f'[G:{S(G[k])}]'
TV = {t['id']: t['value'] for t in b.totals}

TV_NS = {c: sum(1 for r in NSR if r['facility_enrollment_state'] == c) for c in NS_CODES if any(r['facility_enrollment_state'] == c for r in NSR)}

# ---------- reports ----------
syn = ['# United States pharmacy lane, what public records show', '',
       f"Scope: {len(J)} sealed state bundles, one for each of the 50 states, the District of Columbia, Guam and Puerto Rico, and what no bundle holds. {D_('key')}",
       f"Sources: CMS Medicare Part D 2024, Open Payments program year 2024, CMS owner files, nursing-home and hospital inspection files, Medicaid drug data 2024, and DEA ARCOS 2024 and 2025, each fingerprinted in the lane's releases. {D_('nat_readme')} {D_('arcos_readme')}",
       f"Method: each bundle is pinned by its seal and read only when its own fingerprint list matches; every member's totals were checked against the national files they came from, and they agree. Nothing is added across companies, facilities or drugs; every list is in state-code order, never by size. {D_('nat_result')} {Gt('notsum')}", '',
       '## At a glance', '',
       f"- {f0(TV['U02'][0])} prescribers wrote Medicare Part D prescriptions in 2024: {f0(TV['U02'][1])} in the 53 bundles and {f0(TV['U02'][2])} in codes with no bundle (military mail, territories and freely associated states with no bundle, no state given, outside the U.S.). {D_('nat_op_extra')} {Gt('codes')}",
       f"- {f0(TV['U05'][0])} of them received {money(TV['U04'][0])} from drug and device companies in {f0(TV['U03'][0])} published general payment records. {D_('nat_op_totals')}",
       f"- {f0(TV['U07'][0])} prescribers hold {f0(TV['U06'][0])} owner or control roles at Medicare-enrolled facilities, each matched by official ID, never by name. {D_('nat_roles_extra')}",
       f"- Inspectors cited {f0(TV['U08'][0])} drug deficiencies at {f0(TV['U08'][1])} nursing homes; {f0(TV['U08'][2])} were graded actual harm or worse, at {f0(TV['U08'][3])} homes. CMS's own statement text prints for {f0(TV['U09'][0])} of them. {D_('nat_result')}",
       f"- Inspectors cited hospitals for {f0(TV['U10'][0])} drug deficiencies: {f0(TV['U10'][1])} at {f0(TV['U11'][0])} hospitals in the 53 bundles, and {f0(TV['U10'][2])} in the Northern Mariana Islands and the U.S. Virgin Islands. {D_('nat_hosp_extra')}",
       f"- Medicaid paid for {f0(TV['U12'][1])} prescriptions in 2024 in the {TV['U12'][0]} bundles with Medicaid rows (Guam has none), {money(TV['U12'][2])} before manufacturer rebates. {D_('nat_readme')}",
       f"- DEA's ARCOS total line for each of {TV['U13'][0]} controlled drugs is printed beside the sum of the state rows; the largest difference is {TV['U13'][1]} g, DEA's own rounding. {D_('arcos_totals')}", '',
       '## The members', '',
       f"- Each state's bundle carries its own synopsis, findings, named prescribers and facilities, the inspectors' words and its own DEA rows; the roll-up repeats none of them. {D_('key')}",
       f"- Washington's bundle (v4) is the proof set: like every member's new version, it carries every record of the version before it unchanged and adds the roles at its own facilities; it alone has the DSHS copies of the reports and the state's PMP dispensing data. {D_('m_WA')}", '',
       '## Across state lines', '',
       f"- {f0(TV['U20'][1])} Part D prescribers hold {f0(TV['U20'][0])} owner or control roles at {f0(TV['U20'][2])} facilities enrolled in the 53 members, of {f0(TV['U20'][3])} facilities enrolled there in CMS's six Enrollments files. Each prescriber and each facility is counted once. {D_('spine_result')} {D_('spine_table')}",
       f"- Of the prescribers whose Part D record is under one of the 53, {f0(TV['U22'][0])} hold a role at a facility enrolled in another state; {f0(TV['U22'][1])} hold roles in two or more facility states; {f0(TV['U22'][2])} hold every role outside the state of their Part D record. {D_('spine_result')}",
       f"- Each state's bundle now lists the roles at its own facilities with two states side by side, the Part D file's for the prescriber (2024) and the Enrollments file's for the facility (2026); neither file says why they differ. The roll-up names no prescriber. {D_('spine_readme')}",
       f"- {pl(TV['U21'][0], 'more role sits', 'more roles sit')} at facilities enrolled in " + ' and '.join(f"the {CODE_NAMES[c_]} ({TV_NS[c_]})" for c_ in sorted(TV_NS)) + f", which have no bundle. {D_('spine_noslice_roles')} {Gt('spine_noslice')}", '',
       "## What public files can't show", '',
       f"- Only Washington publishes its prescription monitoring (PMP) dispensing data openly; every other state's needs a records request. {Gt('pmp')}",
       f"- Drugs given on a hospital ward, and prescriber-level Medicaid, are in no public file. {Gt('ward')}",
       f"- {RG['synopsis_line']} {Gt('notsum')}",
       f"- DEA's per-person ARCOS figures and average grams per buyer are ratios, so they are left out. {Gt('ratio')}",
       f"- A role is a listed position of ownership or control; it doesn't show care given at the facility, and one year of Part D shows no change of state over time. {Gt('spine_ties')}", '',
       '_This synopsis is sealed inside the bundle, ahead of the reports._']
rec = ['# Report 01: the record', '', "_United States roll-up of the state pharmacy bundles: national totals, one pinned seal per member, and what no bundle holds. "
       "No prescriber, citation or owner-role row is carried here. Every list is in state-code order._", '', '## The record in numbers', '',
       f"| What | Value | Unit | Source (named on each row; the answer key {D_('key')}) |", '|---|---|---|---|']
for t in b.totals:
    v = t['value']
    v_ = ' / '.join(f0(x) if isinstance(x, int) else str(x) for x in v) if isinstance(v, list) else (f0(v) if isinstance(v, int) else str(v))
    rec.append(f"| {t['id']}. {t['what']} | {v_} | {t['count_unit']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'][:3])}{' and each member' if len(t['doc_ids']) > 3 else ''} |")
rid = {r['fields'].get('state') or r['fields'].get('code') or (r['fields']['year'] + r['fields']['drug_code']): r['record_id'] for r in b.records if r['stream'] in ('rollup_member', 'rollup_code_without_a_bundle')}
rec += ['', '## The members, in state-code order', '',
        f"| State | Bundle | Seal (first 16) | Prescribers | Payment records | Owner roles | Nursing-home drug citations | Hospital drug citations | Medicaid prescriptions 2024 | Record (key {D_('key')}) |",
        '|---|---|---|---|---|---|---|---|---|---|']
for p in pins:
    st, t = p['jurisdiction'], MT[p['jurisdiction']]
    rec.append(f"| {st} | {p['bundle']} | {p['seal'][:16]} | {f0(t['T01'])} | {f0(t['T02'][0])} | {f0(t['T04'][0])} | {f0(t['T05'][0])} | {f0(t['T08'][0])} | "
               f"{f0(t['T10'][0]) if 'T10' in t else 'no rows'} | [R:{S(rid[st])}] |")
rec += ['', "## Roles by the facility's state, in state-code order", '',
        f"_A prescriber with roles in two states is in two lines, so the prescriber column is not added; the national count is U20. {D_('spine_table')}_", '',
        f"| State | Facilities enrolled | Facilities with a role | Roles | Prescribers | Roles under another Part D state | Roles under a Part D code with no bundle | Prescribers whose Part D state is another | Record (from {D_('spine_table')}) |",
        '|---|---|---|---|---|---|---|---|---|']
for p in pins:
    st, t = p['jurisdiction'], MT[p['jurisdiction']]
    rec.append(f"| {st} | {f0(t['T21'][0])} | {f0(t['T20'][2])} | {f0(t['T20'][0])} | {f0(t['T20'][1])} | {f0(t['T22'][1])} | {f0(t['T22'][2])} | {f0(t['T22'][3])} | [R:{S(rid[st])}] |")
rec += ['', '## Codes with no bundle', '', f"| Code | Prescribers | General payment records | US dollars | Owner roles | Record (from {D_('nat_op_extra')}) |", '|---|---|---|---|---|---|']
for c in EXTRA:
    o = OPT[c]
    rec.append(f"| {c} {CODE_NAMES[c]} | {f0(ex_presc[c])} | {f0(int(o['general_payment_records']))} | {money(o['general_total_usd'])} | {f0(len(ex_roles[c]))} | [R:{S(rid[c])}] |")
hx_by = collections.Counter(r['state'] for r in HX)
rec.append(f"| hospitals: {', '.join(f'{c} {hx_by[c]}' for c in HCODES)} citations |  |  |  |  | {D_('nat_hosp_extra')} |")
arid = {(r['fields']['year'], r['fields']['drug_code']): r['record_id'] for r in b.records if r['stream'] == 'rollup_dea_national_line'}
rec += ['', "## DEA ARCOS: DEA's total line beside the rows it sums", '', f"| Year | DEA code | Drug (as DEA names it) | DEA total line, grams | Sum of the members' rows | AS | VI | Difference | Record (from {D_('arcos_totals')}) |",
        '|---|---|---|---|---|---|---|---|---|']
g2 = lambda v: f'{Decimal(v):,.2f}' if v not in ('', None) else 'no row'
for x in ARC:
    rec.append(f"| {x['year']} | {x['drug_code']} | {x['drug_name']} | {g2(x['dea_total_line_grams'])} | {g2(x['members_sum_grams'])} ({x['members_with_a_row']} members) | {g2(x['as_grams'])} | {g2(x['vi_grams'])} | "
               f"{x['dea_total_line_minus_all_rows_grams']} | [R:{S(arid[(x['year'], x['drug_code'])])}] |")
rec += ['', '## Sources', '']
for dd in sorted(b.documents, key=lambda x: x['doc_id']):
    rec.append(f"- {dd['file_name']}: {dd['doc_type']}; {dd['source_party']}; release {dd['release']}; sha256 {dd['doc_id']} [D:{S(dd['doc_id'])}]")
fin = ['# Report 02: findings', '', f"- No finding definition is run in the roll-up; each state bundle carries its own findings, with the law and the named prescribers and facilities. {D_('key')}"]
gp = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for g in b.gaps:
    gp.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. [G:{S(g['gap_id'])}]")
gp += ['', '## Conflicts between documents', '', f"- None recorded. DEA's own total lines differ from the sums of its state rows by at most {TV['U13'][1]} g, printed in report 01. {D_('arcos_totals')}"]
pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Each member's seal is the sha256 of its SHA256SUMS; recompute it from the member's folder and compare with the table in report 01 and the pins in this manifest. {D_('key')}",
      f"- Each member's totals equal the national release files they came from; the release's own grade is in {D_('nat_result')}, and DEA's in {D_('arcos_result')}.",
      f"- The roles by facility state: each member's totals equal its line of the spine release's table, and the national counts are counted from the release's 53 role files; the release's own grade is in {D_('spine_result')}.",
      '', '## Each finding and its records', '', f"- No findings in the roll-up; each state bundle carries its own packet. {D_('key')}"]
reports = {'report/00-synopsis.md': syn, 'report/01-record.md': rec, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gp, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {'key': os.path.basename(KEYP), 'pins': pins, 'supersedes': SEALS_BEFORE['US'], 'members': J,
                             'prescriber_spine_release': {'folder': f'pharmacy-lane/{SREL}/', 'SHA256SUMS_sha256': SP_PINS['SHA256SUMS']},
                             'national_release': {'folder': f'pharmacy-lane/{REL}/', 'SHA256SUMS_sha256': REL_PINS['SHA256SUMS']},
                             'dea_arcos_release': {'folder': f'pharmacy-lane/{AREL}/', 'SHA256SUMS_sha256': ARC_PINS['SHA256SUMS']},
                             'visibility_rule': 'public: every item is a count or a seal taken from public files and sealed bundles; nothing rests on a single piece of evidence',
                             'rollup_note': "Pins one sealed bundle per member (seal = sha256 of the member's SHA256SUMS), listed under pins. Carries national totals and what no bundle holds; "
                                            'no prescriber, citation or owner-role row; no findings.'})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (pharmacy lane)'
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
