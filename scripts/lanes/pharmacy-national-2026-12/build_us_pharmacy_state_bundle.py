#!/usr/bin/env python3
"""Sealed pharmacy bundle for one state or territory (export format 0.1-DRAFT), built with the shared bundle core.

Alexander asked (2026-12-20 23:32 UTC) whether the pharmacy lane is statewide or nationwide. Under his every-state
rule (WA is the proof set: whatever WA gets, every state gets) each of the 53 state codes in CMS's nursing-home list
gets a bundle in the WA v2 shape (his 18:31 UTC word on the elder-care v24 packet: "All lanes should be like this").
Key: US_PHARMACY_STATE_BUNDLES_KEY_v0.1.json, committed before this builder (atlas e0103a6); v0.2 (atlas ad15c26) adds DEA ARCOS.
0.1.1: wording only, found reading the first all-state run: the District of Columbia's name inside a sentence, a count of 1 in
the findings tables, "1 facility that has", "none graded", a capital after a full stop. WA's carried text is unchanged.

What every state gets: its Part D prescribers, named, each with their own opioid and antipsychotic numbers beside the
state median for their specialty; drug and device company payments joined by NPI; owner and control roles by
official ID; nursing-home drug citations with CMS's own statement text; hospital drug citations with the QCOR
statements; Medicaid drug spending.

WA (v3, supersedes v2): every v2 document and record is carried unchanged (the WA release files the national release
was proven equal to), and the one thing added is CMS's own statement text for each nursing-home drug citation.
WA also keeps what only WA has: the DSHS copies of the reports and the state's PMP dispensing data.

0.2.0 (2026-12-22), the prescriber spine. Alexander, 2026-12-21 06:13 UTC: "roaming doctors ... We need to make sure that all
of these files are able to be cross-correlated across every state line." Key US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json (atlas
6613692), written first, under the Prism lane's key explorer-prescriber-spine v0.3. The one thing added: the facilities enrolled
in this state in CMS's six Enrollments files, and the owner-file roles Part D prescribers hold at them whatever the
prescriber's Part D state, with the explorer files that carry them (data/slim_index.json, data/spine.json, the role records in
data/records_spine.json, and two compressed copies for the Prism reader). Every document, record, finding, gap, total and
report line of the superseded bundle is carried unchanged: the new records are made after all earlier ones, and nothing earlier
is reworded. Each state's bundle is its next version (WA v4, every other state v2) and names the seal it supersedes.

Usage: python3 -I build_us_pharmacy_state_bundle.py <st> <pharmacy-lane dir> <export-format tools dir> <out_dir>
"""
import csv, collections, gzip, hashlib, io, json, os, sys, zipfile
from decimal import Decimal

ST, L, TOOLS, OUT = sys.argv[1].upper(), sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402

BUILDER_VERSION = '0.2.0'
REL = 'national-2026-12-v1'
KEYF = 'US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json'
AREL = 'dea-arcos-2026-12-v1'
SREL = 'prescriber-spine-2026-12-v1'
WA = ST == 'WA'
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'wa-pharmacy-lane-2026-12-v4' if WA else f'{ST.lower()}-pharmacy-lane-2026-12-v2'
# the seal of the placed bundle this one supersedes (WA v3, every other state v1), from the placement record of 2026-12-21
SUPERSEDES = dict(reversed(line.split()) for line in open(os.path.join(HERE, 'superseded-bundle-seals.sha256'), encoding='utf-8') if line.strip())[ST]
STATE_NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
               'DC': 'the District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa',
               'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts',
               'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana',
               'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico',
               'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico',
               'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia',
               'VT': 'Vermont', 'WA': 'Washington', 'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
NM = STATE_NAMES[ST]
Title = NM[0].upper() + NM[1:]
ADJ = NM[4:] if NM.startswith('the ') else NM  # 'District of Columbia prescribers', never 'The District of Columbia prescribers'
UNIT1 = {'homes': 'home', 'hospitals': 'hospital', 'prescribers': 'prescriber', 'facilities': 'facility', 'citations': 'citation'}
unit = lambda c, u: UNIT1.get(u, u) if c == 1 else u
P = lambda *a: os.path.join(L, *a)
b = bc.Bundle(NAME, os.path.abspath(__file__), 'pharmacy.state_lane_bundle', BUILDER_VERSION,
              {'state': ST, 'domain': 'pharmacy', 'what': 'drug records: prescribers, drug-company payments, prescriber owner roles, nursing-home and hospital drug citations, Medicaid drug spending'
               + (', state controlled-substance dispensing' if WA else '')})
S = bc.S
n = lambda v: int(v) if v not in ('', None) else 0
dec = lambda v: Decimal(v) if v not in ('', None) else Decimal(0)
f0 = lambda v: f'{v:,}'
money = lambda v: f'${Decimal(v):,.2f}'
pl = lambda v, one, many: f'{f0(v)} {one if v == 1 else many}'
csv.field_size_limit(1 << 30)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 22), b''):
            h.update(x)
    return h.hexdigest()


# the national release: every file must match its SHA256SUMS, and SHA256SUMS must match the pin
REL_DIR = P(REL)
# pins of the national release's own list, grade and README (written once the release was built and checked)
REL_PINS = dict(reversed(line.split()) for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'national-release-pins.sha256'), encoding='utf-8') if line.strip())
for f_, h_ in REL_PINS.items():
    if sha(os.path.join(REL_DIR, f_)) != h_:
        raise SystemExit(f'national release {f_} differs from its pin')
REL_SUMS_SHA = REL_PINS['SHA256SUMS']
RSUM = {}
for line in open(os.path.join(REL_DIR, 'SHA256SUMS'), encoding='utf-8'):
    h, f = line.rstrip('\n').split('  ', 1)
    RSUM[f] = h
rp = lambda f: (os.path.join(REL, f), RSUM[f])
# the DEA ARCOS release, pinned the same way
ARC_PINS = dict(reversed(line.split()) for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dea-arcos-release-pins.sha256'), encoding='utf-8') if line.strip())
for f_, h_ in ARC_PINS.items():
    if sha(os.path.join(P(AREL), f_)) != h_:
        raise SystemExit(f'DEA ARCOS release {f_} differs from its pin')
ASUM = {}
for line in open(os.path.join(P(AREL), 'SHA256SUMS'), encoding='utf-8'):
    h, f = line.rstrip('\n').split('  ', 1)
    ASUM[f] = h
ap = lambda f: (os.path.join(AREL, f), ASUM[f])
st_ = ST.lower()

# documents ------------------------------------------------------------------
LUM = 'Luminari pharmacy lane'
REL_URL = f'pharmacy-lane/{REL}/{st_}/'
if WA:
    DOCS = [
        ('payments', 'wa-2026-12-v1/industry-payments/wa-prescriber-industry-payments-2024.csv', 'f42280c40b2634f47c99d9ef2fccd00f059123e2299f5824c4aab462f0540918',
         'pharmacy lane release file (built from CMS Part D Prescribers by Provider 2024 and CMS Open Payments PY2024)', f'{LUM}, industry-payments v1', 'pharmacy-lane/wa-2026-12-v1/industry-payments/', '2026-12-18'),
        ('general', 'wa-2026-12-v1/industry-payments/wa-prescriber-general-payments-2024.csv', 'bb65b6c720d7dd85178a015f6a268bf5e212b78d8c0714bed4f2d54d3c47c0ec',
         'pharmacy lane release file (CMS Open Payments PY2024 general payments to WA Part D prescribers, by NPI)', f'{LUM}, industry-payments v1', 'pharmacy-lane/wa-2026-12-v1/industry-payments/', '2026-12-18'),
        ('owners', 'wa-2026-12-v1/owner-id-bridge/wa-prescriber-owner-roles-official-id.csv', '776e984b0f6165050991816f97420219f742528979d7cd92067fde8dda36c210',
         'pharmacy lane release file (CMS owner files of six facility types, owner PAC ID to NPI through the Medicare enrollment extract)', f'{LUM}, owner-id-bridge v1', 'pharmacy-lane/wa-2026-12-v1/owner-id-bridge/', '2026-12-19'),
        ('nh_dshs', 'wa-2026-12-v2/nursing-homes/wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl', '4a61e81cc94f72badaaf30f075d5bbf77c519b72afaa26ed4266735ea8c71213',
         'pharmacy lane release file (CMS Nursing Home Health Citations Nov 2026, tags F605 and F755-F761, with inspector words read from WA DSHS copies of the CMS-2567)', f'{LUM}, nursing-homes v2', 'pharmacy-lane/wa-2026-12-v2/nursing-homes/', '2026-12-19'),
        ('hosp', 'wa-2026-12-v1/hospitals/wa-hospital-drug-citations.csv', 'c49828bd0c3b66327e4f3e26725cad4f3d33ac127308cf7e14beb75b894196d4',
         'pharmacy lane release file (CMS QCOR hospital CMS-2567 statements 2010-2026, drug provisions)', f'{LUM}, hospitals v1', 'pharmacy-lane/wa-2026-12-v1/hospitals/', '2026-12-18'),
        ('sdud_ndc', 'wa-2026-12-v1/medicaid-sdud/wa-medicaid-sdud-2024-by-ndc.csv', '5e7f0d8d4c84906531d2e5be7a798306112b14ad3b8ddfa7cda0bc311c402599',
         'pharmacy lane release file (WA Medicaid 2024 by NDC and quarter, with FDA NDC Directory fields)', f'{LUM}, medicaid-sdud v1', 'pharmacy-lane/wa-2026-12-v1/medicaid-sdud/', '2026-12-18'),
        ('pmp_class', 'wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv', '1aa359f0b77c99c841723adb4bc282bfae519f004cce7654e3c2804a5f8c691a',
         'pharmacy lane release file (WA DOH Prescription Monitoring Program public use data, data.wa.gov 8y5c-ekcc, human records by DOH class and quarter)', f'{LUM}, wa-pmp v1', 'pharmacy-lane/wa-2026-12-v1/wa-pmp/', '2026-12-20'),
        ('pmp_ndc', 'wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-ndc-quarter.csv', '2fb95e376a14993827f4ed399d315dca1f7d3d3705186d5ff1ab281156902b12',
         'pharmacy lane release file (WA DOH PMP public use data, human records by NDC and quarter)', f'{LUM}, wa-pmp v1', 'pharmacy-lane/wa-2026-12-v1/wa-pmp/', '2026-12-20'),
    ]
else:
    DOCS = [
        ('payments', *rp(f'{st_}/{st_}-prescriber-industry-payments-2024.csv'),
         f'pharmacy lane national release file ({ST} individuals in CMS Part D Prescribers by Provider 2024, with CMS Open Payments PY2024 by NPI and the {ST} median for each specialty)', f'{LUM}, national release v1', REL_URL, '2026-12-21'),
        ('general', *rp('national/us-open-payments-totals-by-prescriber-state-2024.csv'),
         'pharmacy lane national release file (CMS Open Payments PY2024 general, research and ownership records, totals by the prescriber Part D state)', f'{LUM}, national release v1', f'pharmacy-lane/{REL}/national/', '2026-12-21'),
        ('owners', *rp(f'{st_}/{st_}-prescriber-owner-roles-official-id.csv'),
         'pharmacy lane national release file (CMS owner files of six facility types, owner PAC ID to NPI through the published national bridge)', f'{LUM}, national release v1', REL_URL, '2026-12-21'),
        ('hosp', *rp(f'{st_}/{st_}-hospital-drug-citations.csv'),
         'pharmacy lane national release file (CMS QCOR hospital CMS-2567 statements 2010-2026, drug provisions)', f'{LUM}, national release v1', REL_URL, '2026-12-21'),
    ]
DOCS += [
    ('nh', *rp(f'{st_}/{st_}-nursing-home-drug-citations.jsonl'),
     f"pharmacy lane national release file (CMS Nursing Home Health Citations Nov 2026, tags F605 and F755-F761, {ST}, with CMS's own statement text from the Full Statement of Deficiencies Nov 2026)", f'{LUM}, national release v1', REL_URL, '2026-12-21'),
    ('sdud_totals', 'wa-2026-12-v1/medicaid-sdud/medicaid-sdud-2024-state-totals.csv', 'cfced68fd2b3931a59b3896c6fc1a812d313b9bc8e62a7e0b7793eff72c76913',
     'pharmacy lane release file (CMS Medicaid State Drug Utilization Data 2024, totals for every state)', f'{LUM}, medicaid-sdud v1', 'pharmacy-lane/wa-2026-12-v1/medicaid-sdud/', '2026-12-18'),
    ('nh_provider', 'raw-inputs/2026-12/cms-nursing-homes/NH_ProviderInfo_Nov2026.csv', '7f7cbd6fb5a100d56e51bfd771c6ad8282aaebfb4e750c2d415239a64c12a69d',
     'CMS Nursing Home Provider Information (used here for facility names only)', 'CMS', 'https://data.cms.gov/provider-data/dataset/4pq5-n9py', '2026-11-01'),
    ('raw_manifest', 'raw-inputs/2026-12/manifest-sha256.txt', None,
     "the lane's fingerprint list of every raw input it holds (CMS, FDA, WA DOH files)", f'{LUM}, raw inputs', 'pharmacy-lane/raw-inputs/2026-12/', '2026-12-20'),
    ('raw_manifest_national', 'raw-inputs/2026-12-national/manifest-sha256.txt', None,
     "the lane's fingerprint list of the raw inputs added for the national build (CMS Full Statement of Deficiencies, Nov 2026)", f'{LUM}, raw inputs', 'pharmacy-lane/raw-inputs/2026-12-national/', '2026-12-21'),
    ('rel_result', os.path.join(REL, 'lane-result.json'), REL_PINS['lane-result.json'],
     'national release grade against the key, with the WA proof (the WA files equal the published WA releases)', f'{LUM}, national release v1', f'pharmacy-lane/{REL}/', '2026-12-21'),
]
V2_DOCS = ({'payments', 'general', 'owners', 'nh_dshs', 'hosp', 'sdud_ndc', 'pmp_class', 'pmp_ndc', 'sdud_totals', 'nh_provider', 'raw_manifest'}
           if WA else set())   # WA v3 carries v2's documents unchanged, read date included
for key, rel, pin, dtype, party, url, release in DOCS:
    b.doc(key, P(rel), dtype, party, url, release, '2026-12-20' if key in V2_DOCS else '2026-12-21', expect_sha=pin)
if WA:
    for d_ in ('industry-payments', 'owner-id-bridge', 'medicaid-sdud', 'wa-pmp', 'hospitals'):
        b.doc('readme_' + d_, P('wa-2026-12-v1', d_, 'README.md'), 'pharmacy lane release README (method, limits, key and grade)', LUM, f'pharmacy-lane/wa-2026-12-v1/{d_}/', '2026-12', '2026-12-20')
    b.doc('readme_nursing-homes', P('wa-2026-12-v2', 'nursing-homes', 'README.md'), 'pharmacy lane release README (method, limits, key and grade)', LUM, 'pharmacy-lane/wa-2026-12-v2/nursing-homes/', '2026-12', '2026-12-20')
ARC_PARTY, ARC_URL = f'{LUM}, DEA ARCOS release v1', f'pharmacy-lane/{AREL}/'
for key, f_, dtype in (('arcos_zip3', f'{st_}/{st_}-dea-arcos-retail-grams-by-zip3.csv', f'pharmacy lane DEA ARCOS release file (DEA ARCOS Retail Drug Summary 2024 and 2025, Report 01: grams of each drug by 3-digit registrant ZIP and quarter, {ST})'),
                       ('arcos_state', f'{st_}/{st_}-dea-arcos-state-grams.csv', f"pharmacy lane DEA ARCOS release file (DEA's {ST} total line for each drug, 2024 and 2025, Report 01)"),
                       ('arcos_ba', f'{st_}/{st_}-dea-arcos-registrants-by-business-activity.csv', f'pharmacy lane DEA ARCOS release file (registrants sold to and grams by type of buyer and drug, {ST}, 2024 and 2025, Report 05)')):
    rel_, pin_ = ap(f_)
    b.doc(key, P(rel_), dtype, ARC_PARTY, ARC_URL + st_ + '/', '2026-12-21', '2026-12-21', expect_sha=pin_)
b.doc('arcos_result', P(AREL, 'lane-result.json'), 'DEA ARCOS release grade against its key (checks A01-A07, traps T1-T4, the differences inside DEA\'s own reports)', ARC_PARTY, ARC_URL, '2026-12-21', '2026-12-21', expect_sha=ARC_PINS['lane-result.json'])
b.doc('readme_arcos', P(AREL, 'README.md'), 'pharmacy lane DEA ARCOS release README (method, limits, key and grade)', LUM, ARC_URL, '2026-12-21', '2026-12-21', expect_sha=ARC_PINS['README.md'])
b.doc('readme_national', P(REL, 'README.md'), 'pharmacy lane national release README (method, limits, key and grade)', LUM, f'pharmacy-lane/{REL}/', '2026-12', '2026-12-21', expect_sha=REL_PINS['README.md'])
# the prescriber spine release (0.2.0), pinned the same way
SP_PINS = dict(reversed(line.split()) for line in open(os.path.join(HERE, 'prescriber-spine-release-pins.sha256'), encoding='utf-8') if line.strip())
for f_, h_ in SP_PINS.items():
    if sha(os.path.join(P(SREL), f_)) != h_:
        raise SystemExit(f'prescriber spine release {f_} differs from its pin')
SSUM = {}
for line in open(os.path.join(P(SREL), 'SHA256SUMS'), encoding='utf-8'):
    h, f = line.rstrip('\n').split('  ', 1)
    SSUM[f] = h
SP_PARTY, SP_URL = f'{LUM}, prescriber spine release v1', f'pharmacy-lane/{SREL}/'
for key, f_, dtype in (('spine_roles', f'{st_}/{st_}-prescriber-owner-roles-by-facility-state.csv',
                        f"pharmacy lane prescriber spine release file (CMS owner files of six facility types: the roles Part D prescribers hold at facilities enrolled in {ST}, by official ID, with the prescriber's Part D state beside the facility's)"),
                       ('spine_pop', f'{st_}/{st_}-facility-enrollments-six-files.csv',
                        f"pharmacy lane prescriber spine release file (every {ST} enrollment in CMS's hospital, skilled nursing, home health, hospice, FQHC and rural health clinic Enrollments files)")):
    b.doc(key, P(SREL, f_), dtype, SP_PARTY, SP_URL + st_ + '/', '2026-12-22', '2026-12-22', expect_sha=SSUM[f_])
b.doc('spine_result', P(SREL, 'lane-result.json'), 'prescriber spine release grade against its key (checks S01-S09)', SP_PARTY, SP_URL, '2026-12-22', '2026-12-22', expect_sha=SP_PINS['lane-result.json'])
b.doc('readme_spine', P(SREL, 'README.md'), 'pharmacy lane prescriber spine release README (method, limits, key and grade)', LUM, SP_URL, '2026-12-22', '2026-12-22', expect_sha=SP_PINS['README.md'])
ECFR = {'483.45': ('raw-inputs/2026-12/ecfr/ecfr-title-42-2026-12-07-483.45.xml', 'e24254de6db6c6aec75f9d19203a075a335f075621cccf72062b16dc515aca43'),
        '483.10': ('raw-inputs/2026-12/ecfr/ecfr-title-42-2026-12-07-483.10.xml', 'ae696e16c7d807363526d496288a766b1e88883121a8b9e4b363c51c71a9487e'),
        '482.25': ('wa-2026-12-v1/hospitals/reference/ecfr-title-42-2026-12-07-482.25.xml', '329466efe4880cf9e5b53ca4bb6e4cfc30c57d9aae4af5dc4a3df8cef17fc5cd'),
        '482.23': ('wa-2026-12-v1/hospitals/reference/ecfr-title-42-2026-12-07-482.23.xml', 'bd3f0305c08af887ca9af90788d27189d5d695aff6c6031815d1a05796565194'),
        '485.635': ('wa-2026-12-v1/hospitals/reference/ecfr-title-42-2026-12-07-485.635.xml', '8f31e77e80f2864bcba80ebbbb50b78766f6239163359945e8631022ba4be10b')}
TXT = {}
for sec, (rel, pin) in ECFR.items():
    b.doc('ecfr_' + sec, P(rel), 'eCFR title 42 section, versioner API point-in-time 2026-12-07', 'Office of the Federal Register (eCFR)',
          f'https://www.ecfr.gov/api/versioner/v1/full/2026-12-07/title-42.xml?section={sec}', '2026-12-07', '2026-12-20', expect_sha=pin)
    TXT[sec] = bc.markup_text(P(rel))
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
RULE = 'whitespace-collapsed text of the eCFR XML with tags removed must contain the quote exactly'
LAW = {
    '42 CFR 483.45(f)(2)': ('483.45', '(f)(2)', '(2) Residents are free of any significant medication errors.'),
    '42 CFR 483.45(e)': ('483.45', '(e)', '(e) Psychotropic drugs. Based on a comprehensive assessment of a resident, the facility must ensure that'),
    '42 CFR 483.45(e)(2)': ('483.45', '(e)(2)', '(2) Residents who use psychotropic drugs receive gradual dose reductions, and behavioral interventions, unless clinically contraindicated, in an effort to discontinue these drugs;'),
    '42 CFR 483.10(e)(1)': ('483.10', '(e)(1)', "(1) The right to be free from any physical or chemical restraints imposed for purposes of discipline or convenience, and not required to treat the resident's medical symptoms, consistent with § 483.12(a)(2)."),
    '42 CFR 482.25': ('482.25', 'introductory text', 'The hospital must have pharmaceutical services that meet the needs of the patients.'),
}
for cite, (sec, loc, text) in LAW.items():
    b.law_row(cite, 'ecfr_' + sec, loc, text, TXT[sec], '2026-12-20', RULE)
Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'

# records --------------------------------------------------------------------
rows = lambda k, enc='utf-8': list(csv.DictReader(open(b.doc_paths[k], encoding=enc, newline='')))
prov = {r['CMS Certification Number (CCN)']: r for r in rows('nh_provider', 'utf-8-sig') if r['State'] == ST}
pay = rows('payments')
MP = 'wa_specialty' if WA else 'state_specialty'
PRES = {}
for r in pay:
    nm = ' '.join(x for x in (r['Prscrbr_First_Name'], r['Prscrbr_Last_Org_Name']) if x)
    PRES[r['Prscrbr_NPI']] = b.record('partd_prescriber_2024', 'CMS Part D 2024 + Open Payments PY2024', r['Prscrbr_NPI'], 'npi', nm, dict(r), 'payments')
P_ROW = {r['Prscrbr_NPI']: r for r in pay}
own = rows('owners')
OWN = collections.defaultdict(list)
for r in own:
    rid = b.record('owner_role_official_id', 'CMS owner files 2026-09-29 / 2026-11-12', r['prescriber_npi'], 'npi', r['prescriber_name'], dict(r), 'owners')
    OWN[r['prescriber_npi']].append((rid, r))
spine = []
NH2 = collections.defaultdict(list)
if WA:   # v2's nursing-home records, carried unchanged (WA DSHS copies of the CMS-2567)
    nh2 = [json.loads(x) for x in open(b.doc_paths['nh_dshs'], encoding='utf-8')]
    for r in nh2:
        pv = prov.get(r['ccn'], {})
        words = r.get('deficiency_text') or '' if not r['status'].startswith('held') else ''
        fields = {'CCN': r['ccn'], 'Facility Name': pv.get('Provider Name', ''), 'City': pv.get('City/Town', ''), 'Survey Date': r['survey_date'],
                  'Deficiency Tag': r['tag'], 'CMS Scope Severity': r['cms_scope_severity'], 'Read Status': r['status'], 'Copy Source': r.get('source', ''), 'Begins Mid Citation': 'yes' if r.get('begins_mid_citation') else '',
                  'Copy pdf_sha256': r.get('pdf_sha256') or '', 'Copy Pages': str(r.get('pages') or ''),
                  'Printed Scope Severity': r.get('printed_scope_severity') or '', 'Printed Scope Severity Matches CMS': str(r.get('printed_grade_matches_cms') or ''),
                  'Statement of Deficiency Text (as carried by the lane)': words}
        rid = b.record('nh_drug_citation', 'CMS NH Health Citations Nov 2026 + WA DSHS CMS-2567 copies', r['ccn'], 'ccn', pv.get('Provider Name', ''), fields, 'nh_dshs')
        NH2[r['ccn']].append((rid, fields))
        ocr = r['status'].startswith('OCR') or r['status'].startswith('mixed')
        rec = b.rec_by_id[rid]
        spine.append({'record_id': rid, 'doc_id': rec['doc_id'], 'entity_id': rec['entity_id'], 'stream': rec['stream'], 'release': rec['release'],
                      'fields': fields, 'visibility': 'admin' if ocr else 'public', **({'visibility_reason': 'ocr_only'} if ocr else {})})
nh = [json.loads(x) for x in open(b.doc_paths['nh'], encoding='utf-8')]
NH = collections.defaultdict(list)
CMS_TEXT = 'Statement of Deficiency Text (CMS Full Statement of Deficiencies)'
for r in nh:
    fields = {'CCN': r['ccn'], 'Facility Name': r['facility_name'], 'City': r['facility_city'], 'Survey Date': r['survey_date'], 'Deficiency Tag': r['tag'],
              'CMS Scope Severity': r['cms_scope_severity'], 'CMS Deficiency Description': r['deficiency_description'], 'Survey Type': r['survey_type'],
              'Standard Deficiency': r['standard_deficiency'], 'Complaint Deficiency': r['complaint_deficiency'], 'Infection Control Inspection Deficiency': r['infection_control_deficiency'],
              'Citation under IDR': r['citation_under_idr'], 'Citation under IIDR': r['citation_under_iidr'], 'Deficiency Corrected': r['deficiency_corrected'],
              'Correction Date': r['correction_date'], 'CMS Event ID': r['fsod_eventid'], 'CMS Statement Status': r['cms_statement_status'],
              'CMS Statement Carries CMS Truncated Mark': r['cms_statement_has_truncated_mark'], CMS_TEXT: r['cms_statement_text']}
    rid = b.record('nh_cms_drug_citation', 'CMS NH Health Citations Nov 2026 + CMS Full Statement of Deficiencies Nov 2026', r['ccn'], 'ccn', r['facility_name'], fields, 'nh')
    NH[r['ccn']].append((rid, fields))
    rec = b.rec_by_id[rid]
    spine.append({'record_id': rid, 'doc_id': rec['doc_id'], 'entity_id': rec['entity_id'], 'stream': rec['stream'], 'release': rec['release'],
                  'fields': fields, 'visibility': 'public'})
hosp = rows('hosp')
HO = collections.defaultdict(list)
for r in hosp:
    fields = {'CCN': r['ccn'], 'Facility Name': r['facility_name'], 'Hospital Subtype': r['hospital_subtype'], 'City': r['city'],
              'Survey Event ID': r['survey_event_id'], 'Survey Date': r['survey_date'], 'Survey Type': r['survey_type'],
              'Deficiency Tag': r['deficiency_tag'], 'Deficiency Description': r['cms_deficiency_description'], 'Tag Type': r['deficiency_tag_type'],
              'Provision': r['provision'], 'Release Status': r['status'],
              'Statement of Deficiency Text (QCOR)': r['statement_text'] if r['status'] == 'published' else ''}
    rid = b.record('hospital_drug_citation', 'CMS QCOR hospital CMS-2567 2010-2026', r['ccn'], 'ccn', r['facility_name'], fields, 'hosp')
    HO[r['ccn']].append((rid, fields))
ARC_REL = {'2024': 'DEA ARCOS Retail Drug Summary 2024 (run 06/26/2025)', '2025': 'DEA ARCOS Retail Drug Summary 2025 (run 06/30/2026)'}
arz = rows('arcos_zip3')
for r in arz:
    b.record('dea_arcos_zip3_grams', ARC_REL[r['year']], 'zip3:' + r['registrant_zip3'], 'zip3', 'ZIP ' + r['registrant_zip3'] + 'xx', dict(r), 'arcos_zip3')
arb = rows('arcos_ba')
for r in arb:
    b.record('dea_arcos_buyer_type', ARC_REL[r['year']], f'state:{ST}', 'state', ADJ, dict(r), 'arcos_ba')
ars = rows('arcos_state')
ARG = {(r['year'], r['drug_code']): r['grams_total'] for r in ars}
ARD = {r['drug_code']: r['drug_name'] for r in ars}
grams = lambda v: f'{Decimal(v):,}' if v not in ('', None) else v   # DEA's digits, with thousands commas for reading
tot = [r for r in rows('sdud_totals') if r['state'] == ST and r['drug_group'] == 'all_drugs']
for r in tot:
    b.record('medicaid_state_total', 'CMS SDUD 2024', f'state:{ST}', 'state', ADJ, dict(r), 'sdud_totals')
if WA:
    pc = rows('pmp_class')
    PQ = collections.defaultdict(list)
    for r in pc:
        rid = b.record('pmp_class_quarter', 'data.wa.gov 8y5c-ekcc rowsUpdatedAt 2026-10-23', 'quarter:' + r['yearqtr'], 'quarter', r['yearqtr'], dict(r), 'pmp_class')
        PQ[r['yearqtr']].append((rid, r))
    pmp_pairs = {(r['ndc'], r['yearqtr']) for r in rows('pmp_ndc')}
    MQ = collections.defaultdict(list)
    for r in rows('sdud_ndc'):
        if r['Suppression Used'] == 'false' and r['Number of Prescriptions'] != '' and r['fda_dea_schedule'] in ('CII', 'CIII', 'CIV', 'CV'):
            q = f"{r['Year']}Q{r['Quarter']}"
            if (r['NDC'], q) not in pmp_pairs:
                rid = b.record('medicaid_ndc_quarter_controlled_no_pmp', 'CMS SDUD 2024 + FDA NDC Directory 2026-12-18', f"ndc-quarter:{r['NDC']}|{q}", 'ndc_quarter', r['Product Name'].strip(), dict(r), 'sdud_ndc')
                MQ[(r['NDC'], q)].append((rid, r))

# the prescriber spine (0.2.0): the facilities enrolled in this state in CMS's six Enrollments files, then the roles Part D prescribers
# hold at them, whatever the prescriber's Part D state. Made after every earlier record, so no earlier entity or record changes.
OWNER_FILES = ('hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc')
popf = rows('spine_pop')
POP = {}
for r in popf:
    nm_ = r['doing_business_as_name_as_published'].strip() or r['organization_name_as_published'].strip()
    rid = b.record('cms_facility_enrollment', 'CMS Enrollments files 2026-09-29 / 2026-11-12', r['facility_entity_id'],
                   'ccn' if r['facility_id_system'] == 'cms_ccn' else r['facility_id_system'], nm_, dict(r), 'spine_pop')
    if r['facility_entity_id'] in POP:
        raise SystemExit('a facility repeats in the population: ' + r['facility_entity_id'])
    POP[r['facility_entity_id']] = (rid, r)
srole = rows('spine_roles')
SROLE = []
for r in srole:
    if r['facility_entity_id'] not in POP or r['facility_enrollment_state'] != ST:
        raise SystemExit('a role sits at a facility outside this state\'s population: ' + r['enrollment_id'])
    rid = b.record('prescriber_owner_role_by_facility_state', 'CMS owner files 2026-09-29 / 2026-11-12 + CMS Part D Prescribers by Provider 2024', r['facility_entity_id'],
                   'ccn' if r['facility_id_system'] == 'cms_ccn' else r['facility_id_system'], b.entities[r['facility_entity_id']]['name_as_listed'], dict(r), 'spine_roles')
    SROLE.append((rid, r))
if len({rid for rid, _ in SROLE}) != len(srole):
    raise SystemExit('a role row repeats')
pdst = lambda r: r['prescriber_part_d_state_2024']
sp_same = [r for r in srole if pdst(r) == ST]
sp_other = [r for r in srole if pdst(r) != ST and pdst(r) in STATE_NAMES]
sp_nob = [r for r in srole if pdst(r) not in STATE_NAMES]
sp_out = sorted({r['prescriber_npi'] for r in srole if pdst(r) != ST})
sp_npi = {r['prescriber_npi'] for r in srole}
sp_fac = {r['facility_entity_id'] for r in srole}

# totals ---------------------------------------------------------------------
if WA:
    gen = rows('general')
    gen_usd = sum(dec(r['Total_Amount_of_Payment_USDollars']) for r in gen)
    gen_co = len({r['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID'] for r in gen})
    gen_np = len({r['Covered_Recipient_NPI'] for r in gen})
    gen_n = len(gen)
    T02_RULE = 'rows, distinct Covered_Recipient_NPI, sum of Total_Amount_of_Payment_USDollars, distinct paying company IDs'
else:
    g_ = [r for r in rows('general') if r['state'] == ST][0]
    gen_n, gen_np, gen_usd, gen_co = n(g_['general_payment_records']), n(g_['prescribers_with_a_general_record']), dec(g_['general_total_usd']), n(g_['general_paying_companies'])
    T02_RULE = f"the {ST} row of the national totals file (records, prescribers with a record, sum of Total_Amount_of_Payment_USDollars, distinct paying company IDs)"
MEAS = [('opioid_prescribing_rate_cms', "CMS's opioid prescribing rate"), ('opioid_claims_per_opioid_patient', 'opioid claims per opioid patient'),
        ('antipsychotic_ge65_claims_per_patient', 'antipsychotic claims per patient aged 65 and over')]
with_val = {m: sum(1 for r in pay if r[m] != '') for m, _ in MEAS}
GL, AF = set('GHIJKL'), set('ABCDEF')
nh_gl = [r for r in nh if r['cms_scope_severity'] in GL]
psy = [r for r in hosp if r['hospital_subtype'] == 'Psychiatric']
medq = [r for r in tot if r['utilization_type'] in ('FFSU', 'MCOU') and r['quarter'] in ('1', '2', '3', '4')]
med_rx, med_usd = sum(n(r['prescriptions']) for r in medq), sum(dec(r['total_amount_reimbursed']) for r in medq)
cms_pub = sum(1 for r in nh if r['cms_statement_status'] == 'published')
cms_held = [r for r in nh if r['cms_statement_status'] != 'published']
cms_trunc = sum(1 for r in nh if r['cms_statement_has_truncated_mark'] == 'yes')
hosp_held = [r for r in hosp if r['status'] != 'published']
T = {}


def total(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys)
    T[tid] = value


total('T01', f'{ST} prescribers with 2024 Medicare Part D claims', len(pay), 'prescribers (NPI)', 'rows of the per-prescriber file, one per NPI', ['payments'])
total('T02', 'Open Payments PY2024 general payment records to those prescribers', [gen_n, gen_np, str(gen_usd), gen_co], 'records / prescribers / US dollars / paying companies', T02_RULE, ['general'])
total('T03', 'Prescribers with a value for each measure', [with_val[m] for m, _ in MEAS], 'prescribers: opioid rate / opioid claims per opioid patient / antipsychotic claims per patient 65+', 'non-blank values; CMS leaves counts of 1 to 10 blank', ['payments'])
total('T04', f'Owner or control roles held by {ST} prescribers, by official ID', [len(own), len(OWN), len({r['facility_ccn'] for r in own})], 'roles / prescribers / facility CCNs', 'rows of the owner-roles file (every row official_id_pac_npi)', ['owners'])
total('T05', 'Nursing-home drug citations (F605, F755-F761)', [len(nh), len(NH)], 'citations / homes', 'rows of the nursing-home release', ['nh_dshs'] if WA else ['nh'])   # WA cites v2's file, as v2 did (the national file was proven equal)
total('T06', 'Nursing-home drug citations CMS graded G to L', [len(nh_gl), len({r['ccn'] for r in nh_gl})], 'citations / homes', "CMS scope and severity letter G, H, I, J, K or L", ['nh_dshs'] if WA else ['nh'])   # WA cites v2's file, as v2 did (the national file was proven equal)
if WA:
    stat = collections.Counter(('held' if r['status'].startswith('held') else r['status']) for r in nh2)
    total('T07', 'Nursing-home citations by how the inspectors\' words were read', [stat['text layer'], stat['mixed (text layer + OCR)'], stat['OCR (scanned pages)'], stat['held']], 'citations: text layer / mixed / OCR only / held', 'Read Status as the release records it', ['nh_dshs'])
total('T08', 'Hospital drug citations', [len(hosp), len(HO), len({r['survey_event_id'] for r in hosp})], 'citations / hospitals / survey events', 'rows of the hospital release', ['hosp'])
total('T09', 'Hospital drug citations at psychiatric hospitals', [len(psy), len({r['ccn'] for r in psy})], 'citations / hospitals', "QCOR hospital subtype 'Psychiatric'", ['hosp'])
if tot:
    total('T10', f'{ST} Medicaid prescriptions and amount reimbursed, 2024', [med_rx, str(med_usd)], 'prescriptions / US dollars before rebates', 'sum of the four quarters of FFSU and MCOU, all drugs', ['sdud_totals'])
if WA:
    quarters = sorted(PQ)
    pmp_total = sum(n(r['records']) for r in pc)
    total('T11', 'WA PMP human dispensing records', [pmp_total, len(quarters), quarters[0], quarters[-1]], 'records / quarters / first / last', 'sum of records in the class-quarter file', ['pmp_class'])
total('T12', "Nursing-home drug citations by CMS's own statement text", [cms_pub, len(cms_held), cms_trunc], "citations: text published / text held by the lane's name screen / text carrying CMS's own [TRUNCATED] mark",
      'CMS Statement Status and the truncated-mark field as the national release records them', ['nh'])
total('T13', f'DEA ARCOS grams of each drug sold to {ST} registrants, 2024 and 2025', [[d_, ARG.get(('2024', d_), ''), ARG.get(('2025', d_), '')] for d_ in sorted(ARD)],
      'per drug: DEA drug code / grams 2024 / grams 2025 (blank: DEA lists no row)', "DEA's state total line in Report 01, equal to the state's Report 02 row", ['arcos_state'])
total('T20', f"Owner or control roles Part D prescribers hold at facilities enrolled in {ST}, by official ID, whatever the prescriber's Part D state", [len(srole), len(sp_npi), len(sp_fac)],
      'roles / prescribers / facilities with a role', 'rows of the roles-by-facility-state file (every row official_id_pac_npi)', ['spine_roles'])
total('T21', f"Facilities enrolled in {ST} in CMS's six Enrollments files (the population the roles are set against)", [len(popf)] + [sum(1 for r in popf if r['enrollments_file'] == k) for k in OWNER_FILES],
      'enrollments: all / hospital / skilled nursing / home health / hospice / FQHC / rural health clinic', 'rows of the facility-enrollments file, one per CMS enrollment', ['spine_pop'])
total('T22', "Those roles by the prescriber's Part D 2024 state", [len(sp_same), len(sp_other), len(sp_nob), len(sp_out)],
      f'roles: Part D state {ST} / another state with a bundle / a Part D code with no bundle; then prescribers whose Part D state is not {ST}',
      'prescriber_part_d_state_2024 beside facility_enrollment_state, each as its own file prints it', ['spine_roles'])
total('T23', 'Explorer files: prescriber spine rows / facilities in the population / facilities named in the index / records in data/records_spine.json / of them role records',
      [len(SROLE), len(POP), len(POP), len(spine) + len(SROLE), len(SROLE)], 'rows / facilities / facilities / records / records', 'counted from the explorer files this bundle seals', ['spine_roles', 'spine_pop'])
total('T24', 'Compact record file for the Explorer (data/records_spine.json.gz)', [len(SROLE)], 'records', 'the role records the spine rows point to, and no other record', ['spine_roles'])

# findings -------------------------------------------------------------------
FID = {}
TAGW = {'F605': 'chemical restraints', 'F755': 'pharmacy services and records', 'F756': 'drug regimen review', 'F757': 'unnecessary drugs',
        'F758': 'psychotropic drugs', 'F759': 'a medication error rate of 5% or more', 'F760': 'significant medication errors', 'F761': 'drug labeling and storage'}
NHF = NH2 if WA else NH   # WA v3 keeps v2's findings on v2's records; CMS's text for the same citations sits beside them
f01_r = [rid for c, xs in NHF.items() for rid, f in xs if f['CMS Scope Severity'] in GL]
f01_h = sorted({b.rec_by_id[r]['entity_id'] for r in f01_r})
if WA:   # v2's F01, word for word
    FID['F01'] = b.finding('pharmacy.nh_drug_citation_harm_level', '1', 'found', ['documented_contradiction'], ['elder_care', 'pharmacy'],
        f'In WA, {len(f01_h)} homes hold {len(f01_r)} drug citations that CMS graded actual harm or worse (G to L): '
        f"{sum(1 for r in nh_gl if r['tag'] == 'F760')} for significant medication errors (F760, of them {sum(1 for r in nh_gl if r['tag'] == 'F760' and r['cms_scope_severity'] == 'J')} immediate jeopardy) and "
        f"{sum(1 for r in nh_gl if r['tag'] == 'F758')} for psychotropic drugs (F758).",
        [b.law_qid('42 CFR 483.45(f)(2)'), b.law_qid('42 CFR 483.45(e)')], f01_r, len(f01_h), 'homes',
        ['the grade is CMS\'s own; which resident and what drug are in the inspectors\' words, where a copy is held',
         'inspector words read by OCR are held from the public edition'])
elif f01_r:
    parts_ = []
    for tg in sorted({r['tag'] for r in nh_gl}):
        k_ = sum(1 for r in nh_gl if r['tag'] == tg)
        j_ = sum(1 for r in nh_gl if r['tag'] == tg and r['cms_scope_severity'] in 'JKL')
        parts_.append(f"{k_} for {TAGW[tg]} ({tg}{', of them ' + f0(j_) + ' immediate jeopardy' if j_ else ''})")
    FID['F01'] = b.finding('pharmacy.nh_drug_citation_harm_level', '1', 'found', ['documented_contradiction'], ['elder_care', 'pharmacy'],
        f"In {ST}, {len(f01_h)} {'home holds' if len(f01_h) == 1 else 'homes hold'} {pl(len(f01_r), 'drug citation', 'drug citations')} that CMS graded actual harm or worse (G to L): " + '; '.join(parts_) + '.',
        [b.law_qid('42 CFR 483.45(f)(2)'), b.law_qid('42 CFR 483.45(e)')], f01_r, len(f01_h), 'homes',
        ["the grade is CMS's own; which resident and what drug are in the inspectors' words",
         "CMS's statement text is printed as CMS publishes it, with CMS's own bracketed edits"])
f02_r = [rid for c, xs in NHF.items() for rid, f in xs if f['Deficiency Tag'] in ('F605', 'F758') and f['CMS Scope Severity'] in AF]
f02_h = sorted({b.rec_by_id[r]['entity_id'] for r in f02_r})
if WA:   # v2's F02, word for word
    FID['F02'] = b.finding('pharmacy.nh_psychotropic_no_actual_harm', '1', 'found', ['documented_anomaly'], ['elder_care', 'mental_health', 'pharmacy'],
        f'In WA, {len(f02_h)} homes hold {len(f02_r)} citations for chemical restraints (F605) or psychotropic drugs (F758) that CMS graded no actual harm (A to F), '
        f"of {sum(1 for r in nh if r['tag'] in ('F605', 'F758'))} such citations in all.",
        [b.law_qid('42 CFR 483.10(e)(1)'), b.law_qid('42 CFR 483.45(e)'), b.law_qid('42 CFR 483.45(e)(2)')], f02_r, len(f02_h), 'homes',
        ["the grade is CMS's own; 'no actual harm' is CMS's category, and these files say nothing more about the residents",
         'whether a drug was given as a restraint is in the inspectors\' words, where a copy is held'])
elif f02_r:
    FID['F02'] = b.finding('pharmacy.nh_psychotropic_no_actual_harm', '1', 'found', ['documented_anomaly'], ['elder_care', 'mental_health', 'pharmacy'],
        f"In {ST}, {len(f02_h)} {'home holds' if len(f02_h) == 1 else 'homes hold'} {pl(len(f02_r), 'citation', 'citations')} for chemical restraints (F605) or psychotropic drugs (F758) that CMS graded no actual harm (A to F), "
        f"of {sum(1 for r in nh if r['tag'] in ('F605', 'F758'))} such citations in all.",
        [b.law_qid('42 CFR 483.10(e)(1)'), b.law_qid('42 CFR 483.45(e)'), b.law_qid('42 CFR 483.45(e)(2)')], f02_r, len(f02_h), 'homes',
        ["the grade is CMS's own; 'no actual harm' is CMS's category, and these files say nothing more about the residents",
         "whether a drug was given as a restraint is in the inspectors' words"])
f03_r = [rid for xs in HO.values() for rid, _ in xs]
if f03_r:
    psy_part = (f"{len(psy)} of them are at {pl(len({r['ccn'] for r in psy}), 'psychiatric hospital', 'psychiatric hospitals')}" if psy else 'none at a psychiatric hospital')
    FID['F03'] = b.finding('pharmacy.hospital_drug_citation', '1', 'found', ['documented_contradiction'], ['hospitals', 'mental_health', 'pharmacy'],
        f"{len(HO)} {ST} {'hospital holds' if len(HO) == 1 else 'hospitals hold'} {pl(len(hosp), 'citation', 'citations')} under the federal drug rules for hospitals and critical access hospitals ({pl(len({r['survey_event_id'] for r in hosp}), 'survey', 'surveys')}, "
        f"{min(r['survey_date'] for r in hosp)} to {max(r['survey_date'] for r in hosp)}); {psy_part}.",
        [b.law_qid('42 CFR 482.25')], f03_r, len(HO), 'hospitals',
        ["each citation quotes its own regulation (the 'CFR(s):' line in the inspectors' statement)",
         ("one statement is held by the hospital release's name screen and carries no text here" if WA else   # v2's words
          f"{pl(len(hosp_held), 'statement is held', 'statements are held')} by the lane's name screen and {'carries' if len(hosp_held) == 1 else 'carry'} no text here" if hosp_held
          else "no statement here is held by the lane's name screen")])
paid = {k for k, r in P_ROW.items() if n(r['general_payment_records']) > 0}
f04_n = sorted(set(OWN) & paid)
f04_r = [PRES[k] for k in f04_n] + [rid for k in f04_n for rid, _ in OWN[k]]
if f04_n:
    FID['F04'] = b.finding('pharmacy.owner_prescriber_with_general_payments', '1', 'found', ['documented_anomaly'], ['pharmacy', 'money'],
        f'{len(f04_n)} of the {len(OWN)} {ST} prescribers who hold an owner or control role (by official ID) also received drug or device company general payments in 2024: '
        f"{f0(sum(n(P_ROW[k]['general_payment_records']) for k in f04_n))} records, {money(sum(dec(P_ROW[k]['general_payment_total_usd']) for k in f04_n))}.",
        [], f04_r, len(f04_n), 'prescribers',
        ['a payment is not proof of influence; Open Payments shows that money moved, not what it changed',
         'a CMS owner-file role shows a listed position, not day-to-day conduct'])
cited = set(NH) | set(HO)
f05_n = sorted({k for k, xs in OWN.items() if any(r['facility_ccn'] in cited for _, r in xs)})
f05_roles = [(rid, r) for k in f05_n for rid, r in OWN[k] if r['facility_ccn'] in cited]
f05_fac = sorted({r['facility_ccn'] for _, r in f05_roles})
f05_r = [PRES[k] for k in f05_n] + [rid for rid, _ in f05_roles]
if f05_n:
    FID['F05'] = b.finding('pharmacy.owner_prescriber_at_cited_facility', '1', 'found', ['documented_anomaly'], ['pharmacy', 'elder_care', 'hospitals'],
        f"{len(f05_n)} {ST} {'prescriber holds' if len(f05_n) == 1 else 'prescribers hold'} {pl(len(f05_roles), 'owner or control role', 'owner or control roles')} (by official ID) at {pl(len(f05_fac), 'facility', 'facilities')} {'that has' if len(f05_fac) == 1 else 'that have'} a drug citation in this bundle "
        f"({pl(len([c for c in f05_fac if c in NH]), 'nursing home', 'nursing homes')}, {pl(len([c for c in f05_fac if c in HO and c not in NH]), 'hospital', 'hospitals')}).",
        [], f05_r, len(f05_n), 'prescribers',
        ['a role is a position CMS lists; it does not show that the prescriber was involved in the cited events',
         'citations and roles are set side by side; the role dates and survey dates are both printed'])
if WA:
    an = sorted(PQ)
    f07_r = [rid for q in an for rid, r in PQ[q] if r['drugclass'] == 'Anabolic Stimulant']
    anq = collections.Counter()
    for q in an:
        for _, r in PQ[q]:
            if r['drugclass'] == 'Anabolic Stimulant':
                anq[q] += n(r['records'])
    yr = {y: sum(v for q, v in anq.items() if q.startswith(y)) for y in sorted({q[:4] for q in anq})}
    pre = {y: v for y, v in yr.items() if y < '2026'}
    FID['F07'] = b.finding('pharmacy.pmp_anabolic_stimulant_by_quarter', '1', 'found', ['documented_anomaly'], ['pharmacy'],
        f"DOH's class 'Anabolic Stimulant' holds {f0(anq['2026Q2'])} records in 2026Q2 and {f0(anq['2026Q1'])} in 2026Q1, beside {f0(min(pre.values()))} to {f0(max(pre.values()))} a year from 2012 to 2025.",
        [], f07_r, len({b.rec_by_id[r]['entity_id'] for r in f07_r}), 'quarters',
        ["DOH's file and its notes give no reason for the change", 'a record is one dispensation, not one person'])
    f08_r = [rid for xs in MQ.values() for rid, _ in xs]
    f08_rx = sum(int(Decimal(r['Number of Prescriptions'])) for xs in MQ.values() for _, r in xs)
    F08_MISSING = ('the PMP leaves out drugs administered in a hospital or clinic, given for 24 hours or less, or dispensed by DOC, opioid treatment programs and some federal pharmacies, '
                   'and Medicaid counts include some of these, so a missing PMP record is a lead, not a reporting failure')
    FID['F08'] = b.finding('pharmacy.medicaid_controlled_ndc_no_pmp_record', '1', 'candidate', ['documented_anomaly'], ['pharmacy', 'medicaid'],
        f'{len(MQ)} WA Medicaid NDC-quarters in 2024 ({f0(f08_rx)} prescriptions) are for drugs FDA lists as Schedule II to V and have no PMP record for that NDC and quarter (candidate: {F08_MISSING}).',
        [], f08_r, len(MQ), 'NDC-quarters', [F08_MISSING, 'the FDA schedule comes from FDA\'s NDC Directory as of 2026-12-18'])
F = lambda k: f'[F:{S(FID[k])}]' if k in FID else ''
FN = lambda k: f'[F:{S(FID[k])}]' if k in FID else D('nh')   # a line about a finding with no records cites the file it was counted from

# gaps -----------------------------------------------------------------------
G = {}
if WA:
    expect_q = [f'{y}Q{q}' for y in range(2012, 2027) for q in range(1, 5) if (y, q) <= (2026, 2)]
    absent = [q for q in expect_q if q not in PQ]
    G['pmp_q'] = b.gap('not_in_files', f"PMP records for {', '.join(absent)}", "DOH states the dataset's period as 2012Q1 to 2026Q2",
        f"any quarter-by-quarter reading across {', '.join(absent)}; DOH's file gives no reason for the absence", 'WA DOH (data.wa.gov 8y5c-ekcc)', flag='pmp_quarter_absent')
    G['nh_copy'] = b.gap('not_in_files', f"WA DSHS copies of the CMS-2567 for {stat['held']} nursing-home drug citations", 'the DSHS copy carries the report as the state holds it, before CMS\'s confidentiality edits',
        f"reading those {stat['held']} citations in the state's copy; CMS's own text for every one of them is printed in this bundle", 'WA DSHS RCS locator; records request')
    G['ocr'] = b.gap('not_checkable', f"{stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} nursing-home passages read wholly or partly by OCR",   # v2's words
        'OCR text cannot be checked word for word against its source', 'printing those passages in the public edition (they print, labeled, in the admin and agency edition)', 'a copy of the report with a text layer')
    G['pmp_who'] = b.gap('confidential_by_law', 'patient, prescriber, pharmacy and place in the PMP', 'DOH removes them before publishing (RCW 70.225.040, WAC 246-470-080)',
        'any PMP reading by prescriber, pharmacy or county', 'not public')
else:
    G['pmp_none'] = b.gap('not_public', f"{Title}'s prescription monitoring program (PMP) dispensing data", 'state PMP data show what pharmacies dispense, by drug and quarter',
        f"any reading of {NM}'s controlled-substance dispensing; of the 53 state codes, only Washington publishes PMP data openly (data.wa.gov)", f"{Title}'s PMP agency (records request or its published reports)")
if WA:   # v2's words, which name the one held row; stop if the row set ever differs
    if [(r['ccn'], r['deficiency_tag']) for r in hosp_held] != [('501303', 'C0276')]:
        raise SystemExit('WA held hospital rows differ from v2')
    G['hosp_held'] = b.gap('held', 'one hospital statement (CCN 501303, tag C0276)', "the hospital release's name screen found a possible personal name",
        'printing that statement anywhere in this bundle', 'a reading by a person to clear the screen hit', flag='hospital_statement_held')
elif hosp_held:
    G['hosp_held'] = b.gap('held', pl(len(hosp_held), 'hospital statement', 'hospital statements') + ' (' + ', '.join(f"CCN {r['ccn']}, tag {r['deficiency_tag']}" for r in sorted(hosp_held, key=lambda r: (r['ccn'], r['survey_date'], r['deficiency_tag']))[:10]) + (', and more' if len(hosp_held) > 10 else '') + ')',
        "the lane's name screen found a possible personal name", 'printing those statements anywhere in this bundle', 'a reading by a person to clear the screen hit', flag='hospital_statement_held')
if cms_held:
    G['cms_held'] = b.gap('held', pl(len(cms_held), "nursing-home statement in CMS's text", "nursing-home statements in CMS's text") + ' (' + ', '.join(f"CCN {r['ccn']}, {r['survey_date']}, {r['tag']}" for r in sorted(cms_held, key=lambda r: (r['ccn'], r['survey_date'], r['tag']))[:10]) + (', and more' if len(cms_held) > 10 else '') + ')',
        "the lane's name screen found a possible personal name (CMS edits names out, but the screen is kept as a second check)", 'printing those statements anywhere in this bundle; the citation facts still print', 'a reading by a person to clear the screen hit', flag='nh_statement_held')
if cms_trunc:
    G['cms_trunc'] = b.gap('not_in_files', f"the rest of {pl(cms_trunc, 'CMS statement', 'CMS statements')} that CMS marks [TRUNCATED]", "CMS's file cuts a statement at the spreadsheet cell limit and says so",
        'reading those statements in full', 'the CMS-2567 itself (state survey agency or a records request)')
if not tot:
    G['medicaid'] = b.gap('not_in_files', f"Medicaid drug spending for {NM}", 'the State Drug Utilization Data hold no rows for this state code',
        'any Medicaid drug total for this bundle', 'CMS / the territory Medicaid agency')
G['ward'] = b.gap('not_public', 'drugs given on a hospital ward or in a clinic', 'Part D' + (' and the PMP count' if WA else ' counts') + ' outpatient dispensing only',
    'any reading of inpatient or administered drug use', 'hospital records; not published')
G['payer'] = b.gap('not_public', 'Medicaid and private-insurance prescribing by prescriber', 'prescriber-level files are Medicare Part D only; Medicaid is published by state',
    'any prescriber-level view beyond Medicare', 'WA HCA (records request); not published' if WA else f'{ADJ} Medicaid agency (records request); not published')
G['small'] = b.gap('suppressed', 'counts from 1 to 10 in Part D and Medicaid drug files', 'CMS leaves them blank to protect patients',
    f"per-patient figures for prescribers with small counts ({f0(len(pay) - with_val['opioid_claims_per_opioid_patient'])} prescribers have no opioid claims-per-patient value)", 'not published')
G['influence'] = b.gap('not_in_files', 'what a drug-company payment changed', 'Open Payments records that money moved, not why or what followed',
    'any claim of influence from a payment', 'none in public files')
for fl in list(b.flags):
    if fl.startswith('duplicate_source_row:'):
        b.gap('not_in_files', f"a second, identical row in the {fl.split(':', 1)[1]} source", 'the source file repeats a row exactly', 'nothing; the row is kept once', 'the source file', flag=fl)
G['arcos_ratio'] = b.gap('held', "DEA's grams per 100,000 people (ARCOS Reports 03 and 04) and DEA's average grams per buyer", "they are ratios, and the lane prints no ratio without Alexander's word",
    'any per-person or per-buyer reading of the ARCOS figures', "DEA's ARCOS PDFs, held in the lane's raw inputs")
G['spine_ties'] = b.gap('not_in_files', "a prescriber's ties to a facility other than a listed owner, officer, director or managing role",
    "CMS's owner files list roles of ownership and control; billing reassignment, employment and contracts are in other files or in none",
    'reading a facility with no role here as having no prescriber tied to it, and reading a role as care given there', 'CMS reassignment and enrollment files (not joined in this bundle); facility records')
G['spine_time'] = b.gap('not_in_files', "the state of a prescriber's Part D record in any year but 2024", 'the lane holds one year of Part D, so each prescriber has one Part D state',
    'any reading of a change of state over time: the two states on a role line come from two files of two dates', 'earlier and later CMS Part D Prescribers by Provider files')
Gt = lambda k: f'[G:{S(G[k])}]'

# reports --------------------------------------------------------------------
def rtok(rids, k=3):
    rids = sorted(set(rids))
    return ' '.join(f'[R:{S(r)}]' for r in rids[:k])


def pres_line(k):
    r = P_ROW[k]
    name = ' '.join(x for x in (r['Prscrbr_First_Name'], r['Prscrbr_Last_Org_Name']) if x) + (f", {r['Prscrbr_Crdntls']}" if r['Prscrbr_Crdntls'] else '')
    vals = []
    for m, label in MEAS:
        v, med = r[m], r[f'{MP}_median_' + m]
        if v != '' or med != '':
            vals.append(f"{label} {v if v != '' else 'blank (count under 11 or none)'} beside the {ST} {r['Prscrbr_Type']} median {med if med != '' else 'blank'}")
    pay_ = (f"{pl(n(r['general_payment_records']), 'general payment record', 'general payment records')}, {money(dec(r['general_payment_total_usd']))} from {pl(n(r['general_paying_companies']), 'company', 'companies')}"
            if n(r['general_payment_records']) else 'no general payment record')
    return name, pay_, vals


def roles_by_facility(rr_, with_state):
    by = collections.defaultdict(list)
    for r in rr_:
        by[r['facility_ccn']].append(r)
    grp = {}
    for c in sorted(by):
        rr = sorted(by[c], key=lambda r: (r['role_code'], r['role_text']))
        roles = tuple(dict.fromkeys(r['role_text'] for r in rr))
        grp.setdefault((rr[0]['facility_name_as_published'], rr[0]['facility_enrollment_state'], roles), []).append(c)
    out = []
    for (fn, stt, roles), ccns in sorted(grp.items(), key=lambda x: x[1][0]):
        rt = roles[0] if len(roles) == 1 else ', '.join(roles[:-1]) + ' and ' + roles[-1]
        cc = ('CCN ' if len(ccns) == 1 else 'CCNs ') + ', '.join(ccns)
        out.append(f"{rt} at {fn} ({stt + ', ' if with_state else ''}{cc})")
    return '; '.join(out)


src_line = (f"Sources: CMS, DEA, FDA and Washington Department of Health files from 2024 to 2026, each fingerprinted in the lane's raw-input lists. {D('raw_manifest')} {D('raw_manifest_national')}" if WA else
            f"Sources: CMS and DEA files from 2024 to 2026, each fingerprinted in the lane's raw-input lists. {D('raw_manifest')} {D('raw_manifest_national')}")
synopsis = [
    f'# {ADJ} pharmacy lane, what public records show', '',
    f"Scope: {NM}'s drug records: who prescribes, what drug companies pay prescribers, which prescribers also own or run care facilities, the drug citations at nursing homes and hospitals, "
    + ("what Medicaid pays for, and what pharmacies dispense" if WA else 'and what Medicaid pays for') + f". {D('payments')} {D('nh')} {D('hosp')}",
    src_line,
    f"Method: official records laid side by side on official IDs only (NPI for prescribers, CCN for facilities, NDC for drugs, the CMS PAC ID for owners); facts only, every list in ID order, never by size; prescribers named, patients never. {D('owners')}", '',
    '## At a glance', '',
    f"- {f0(T['T01'])} {ADJ} prescribers wrote Medicare Part D prescriptions in 2024; each is named with their own opioid and antipsychotic numbers beside the {ADJ} median for their specialty. {D('payments')}",
    f"- {f0(gen_np)} of them received {money(gen_usd)} from {pl(gen_co, 'drug and device company', 'drug and device companies')} in {pl(gen_n, 'published general payment record', 'published general payment records')}. {D('general')}",
    f"- {pl(len(OWN), 'prescriber holds', 'prescribers hold')} {pl(len(own), 'owner or control role', 'owner or control roles')} at {pl(T['T04'][2], 'Medicare-enrolled facility', 'Medicare-enrolled facilities')}, each matched by official ID, never by name. {D('owners')}",
    f"- {pl(len(nh), 'drug citation', 'drug citations')} at {pl(len(NH), 'of ' + NM + chr(39) + 's nursing homes', 'of ' + NM + chr(39) + 's nursing homes')}; {len(nh_gl) if nh_gl else 'none'} graded actual harm or worse" + (f", at {pl(len(f01_h), 'home', 'homes')}." if nh_gl else '.') + f" {D('nh')} {F('F01')}".rstrip(),
    f"- CMS's own statement text is printed for {f0(cms_pub)} of them" + (f"; {len(cms_held)} {'is' if len(cms_held) == 1 else 'are'} held by the lane's name screen" if cms_held else '') + f". {D('nh')}",
    f"- {pl(len(hosp), 'drug citation', 'drug citations')} at {pl(len(HO), 'hospital', 'hospitals')}" + (f", {len(psy)} of them at {pl(len({r['ccn'] for r in psy}), 'psychiatric hospital', 'psychiatric hospitals')}." if psy else '.') + f" {FN('F03') if hosp else D('hosp')}",
    (f"- {ADJ} Medicaid paid for {f0(med_rx)} prescriptions in 2024, {money(med_usd)} before manufacturer rebates. {D('sdud_totals')}" if tot else f"- The Medicaid drug file holds no rows for {NM}. {Gt('medicaid')}"),
]
if WA:
    synopsis.append(f"- Washington pharmacies dispensed {f0(pmp_total)} controlled-substance prescriptions from {quarters[0]} to {quarters[-1]}. {D('pmp_class')}")
BUYERS = [x.lower() for c_, x in (('A', 'pharmacies'), ('B', 'hospitals'), ('C', 'practitioners'), ('D', 'teaching institutions'), ('M', 'mid-level practitioners'), ('NTP', 'narcotic treatment programs')) if any(r['business_activity_code'] == c_ for r in arb)]
buyers_ = (', '.join(BUYERS[:-1]) + ' and ' + BUYERS[-1]) if len(BUYERS) > 1 else (BUYERS[0] if BUYERS else 'registrants')
synopsis.append(f"- DEA's ARCOS records the grams of {pl(len(ARD), 'controlled drug', 'controlled drugs')} sold to {buyers_} in {NM} in 2024 and 2025, by 3-digit ZIP and by type of buyer. {D('arcos_state')} {D('arcos_zip3')} {D('arcos_ba')}"
                if ARD else f"- DEA's ARCOS lists no drug sold to registrants in {NM}. {D('readme_arcos')}")
synopsis += ['', '## 1. Nursing homes and hospitals', '']
synopsis.append(f"- Harm from drugs: {len(f01_h)} {'home holds' if len(f01_h) == 1 else 'homes hold'} {pl(len(f01_r), 'drug citation', 'drug citations')} graded actual harm or worse{', almost all for significant medication errors' if WA else ''}. {F('F01')}" if f01_r else
                f"- Harm from drugs: no drug citation in these files is graded actual harm or worse (G to L). {D('nh')}")
synopsis.append(f"- Chemical restraints and psychotropic drugs graded \"no actual harm\": {pl(len(f02_r), 'citation', 'citations')} at {pl(len(f02_h), 'home', 'homes')}. {F('F02')}" if f02_r else
                f"- Chemical restraints and psychotropic drugs graded \"no actual harm\": none in these files. {D('nh')}")
synopsis.append(f"- Hospitals: {pl(len(HO), 'hospital', 'hospitals')} cited under the federal drug rules, with the inspectors' full statements. {F('F03')}" if f03_r else
                f"- Hospitals: no hospital drug citation in CMS's QCOR file. {D('hosp')}")
synopsis += ['', '## 2. Prescribers who also own or run facilities', '']
synopsis.append(f"- {pl(len(f04_n), 'prescriber', 'prescribers')} with an owner or control role also received drug-company payments in 2024. {F('F04')}" if f04_n else
                f"- No prescriber with an owner or control role has a general payment record in 2024. {D('owners')} {D('payments')}")
synopsis.append(f"- {pl(len(f05_n), 'prescriber holds', 'prescribers hold')} roles at {pl(len(f05_fac), 'facility', 'facilities')} {'that has' if len(f05_fac) == 1 else 'that have'} a drug citation in this record. {F('F05')}" if f05_n else
                f"- No prescriber holds a role at a facility with a drug citation in this record. {D('owners')}")
synopsis += ['', '## Prescribers in more than one record', '']
both = sorted(set(f04_n) & set(f05_n))
SYN_MAX = 50
if both and len(both) <= SYN_MAX:
    synopsis.append(f"- {pl(len(both), 'prescriber is', 'prescribers are')} in both: an owner or control role at a facility with a drug citation, and drug-company payments. Their names follow as CMS lists them, in NPI order; being in both is a fact about the record, not a judgment of the person. {F('F04')} {F('F05')}")
    for k in both:
        name, pay_, vals = pres_line(k)
        rs = roles_by_facility([r for _, r in OWN[k] if r['facility_ccn'] in cited], with_state=False)
        synopsis.append(f"- {name} ({P_ROW[k]['Prscrbr_Type']}, {P_ROW[k]['Prscrbr_City']}, NPI {k}): {rs}; {pay_}. [R:{S(PRES[k])}] {F('F04')} {F('F05')}")
elif both:
    synopsis.append(f"- {f0(len(both))} prescribers are in both: an owner or control role at a facility with a drug citation, and drug-company payments. There are more than {SYN_MAX}, so their names are in report 02, in NPI order, in the section \"Prescribers in both\"; being in both is a fact about the record, not a judgment of the person. {F('F04')} {F('F05')}")
else:
    synopsis.append(f"- No prescriber is in both: an owner or control role at a facility with a drug citation, and drug-company payments. {D('owners')}")
synopsis += ['', '## 3. Medicaid' + (' and state dispensing' if WA else ''), '']
if WA:
    synopsis += [
        f"- DOH's \"Anabolic Stimulant\" class jumps to {f0(anq['2026Q2'])} records in 2026Q2, beside {f0(min(pre.values()))} to {f0(max(pre.values()))} a year before 2026; DOH's file gives no reason. {F('F07')}",
        f"- {len(MQ)} Medicaid NDC-quarters for Schedule II to V drugs have no PMP record (candidate: the PMP leaves out drugs administered in a hospital or clinic, so a missing record is a lead, not a reporting failure). {F('F08')}",
        f"- 2025Q3 is absent from DOH's dispensing file, and DOH gives no reason. {Gt('pmp_q')}"]
else:
    synopsis += [(f"- {ADJ} Medicaid paid for {f0(med_rx)} prescriptions in 2024, {money(med_usd)} before manufacturer rebates; the drug-by-drug rows are in the lane's Medicaid release. {D('sdud_totals')}" if tot else
                  f"- The Medicaid drug file holds no rows for {NM}. {Gt('medicaid')}"),
                 f"- {Title} doesn't publish its prescription monitoring data openly, so this record has no state dispensing figures. {Gt('pmp_none')}"]
if ARD:
    synopsis += ['', '## 4. Drug shipments (DEA ARCOS)', '']
    for grp, codes in (('Opioids', [c for c in sorted(ARD) if c.startswith('9')]), ('Stimulants', [c for c in sorted(ARD) if c.startswith('1')])):
        if codes:
            synopsis.append(f"- {grp}, grams sold to registrants in {NM} in 2024 and 2025: " + '; '.join(
                f"{ARD[c].split(';')[0].split(' (')[0].lower()} {grams(ARG.get(('2024', c))) or 'no row'} and {grams(ARG.get(('2025', c))) or 'no row'}" for c in codes) + f". {D('arcos_state')}")
    synopsis.append(f"- Each figure is DEA's, as registrants reported it; grams sold are not doses given, and no figure is added across drugs. {D('readme_arcos')}")
synopsis += ['', f"## {5 if ARD else 4}. Roles at {ADJ} facilities, whatever the prescriber's state", '']
if srole:
    synopsis.append(f"- {pl(len(sp_npi), 'Part D prescriber holds', 'Part D prescribers hold')} {pl(len(srole), 'owner or control role', 'owner or control roles')} at {pl(len(sp_fac), 'facility', 'facilities')} enrolled in {NM}, "
                    f"of {pl(len(popf), 'facility', 'facilities')} enrolled there in CMS's six Enrollments files; each role is matched by official ID, never by name. {D('spine_roles')} {D('spine_pop')}")
    if sp_out:
        codes_ = sorted({pdst(r) for r in sp_nob})
        # each count printed is a total of this bundle (T22); the two are never added
        synopsis.append(f"- {pl(len(sp_out), 'of those prescribers has', 'of those prescribers have')} a Part D record under another state"
                        + (f": {pl(len(sp_other), 'role', 'roles')}" if not sp_nob else
                           f" or code: {pl(len(sp_other), 'role', 'roles')} under another state and {len(sp_nob)} under a Part D code that is no state ({', '.join(codes_)}), printed as the file prints it")
                        + f". Each line sets two states side by side, the Part D file's for the prescriber (2024) and the Enrollments file's for the facility (2026); neither file says why they differ. {D('spine_roles')}")
    else:
        synopsis.append(f"- Every one of those roles is held by a prescriber whose Part D record is under {ST}. {D('spine_roles')}")
    synopsis.append(f"- These are the same CMS roles this record also files under the prescriber's own state; a role is one role, whichever way it is filed. {D('readme_spine')}")
else:
    synopsis.append(f"- No Part D prescriber holds an owner or control role, by official ID, at any of the {pl(len(popf), 'facility', 'facilities')} enrolled in {NM} in CMS's six Enrollments files. {D('spine_roles')} {D('spine_pop')}")
synopsis += ['', "## What public files can't show", '',
    f"- Drugs given on a hospital ward or in a clinic are in neither Part D{' nor the PMP' if WA else ''}. {Gt('ward')}",
    f"- Prescriber-level numbers are Medicare only; Medicaid is published by state. {Gt('payer')}",
    f"- CMS hides every count from 1 to 10; a blank is hidden, never zero. {Gt('small')}",
    f"- A payment is not proof of influence. {Gt('influence')}",
    f"- DEA's per-person ARCOS figures and its average grams per buyer are ratios, so they are left out. {Gt('arcos_ratio')}"]
if WA:
    synopsis += [f"- The state's dispensing data names no patient, prescriber, pharmacy or place. {Gt('pmp_who')}",
                 f"- {stat['held']} citations have no DSHS copy held, and {stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} DSHS-copy passages were read by OCR and print only in the admin edition; CMS's own text prints for every citation. {Gt('nh_copy')} {Gt('ocr')}"]
if cms_held:
    synopsis.append(f"- {pl(len(cms_held), 'CMS statement is', 'CMS statements are')} held by the lane's name screen until a person reads {'it' if len(cms_held) == 1 else 'them'}. {Gt('cms_held')}")
if cms_trunc:
    synopsis.append(f"- {pl(cms_trunc, 'CMS statement is', 'CMS statements are')} cut short in CMS's own file, which marks {'it' if cms_trunc == 1 else 'them'} [TRUNCATED]. {Gt('cms_trunc')}")
synopsis += [f"- A role is a listed position of ownership or control; it doesn't show care given at the facility, and a facility with no role here may have other ties. {Gt('spine_ties')}",
             f"- One year of Part D is held, so nothing here shows a change of state over time. {Gt('spine_time')}"]
synopsis += ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Count | Unit | Source (named on each row; raw inputs in {D('raw_manifest')}) |", '|---|---|---|---|']
for t in b.totals:
    v_ = ('; '.join(' / '.join(x) for x in t['value']) if t['id'] == 'T13' else bc.fmtv(t['value']))
    rec.append(f"| {t['what']} | {v_} | {t['count_unit']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'])} |")
if ARD:
    rec += ['', '## DEA ARCOS: grams of each drug sold to registrants, by year', '', f"| DEA drug code | Drug (as DEA names it) | Grams 2024 | Grams 2025 | 3-digit ZIP rows | Source {D('arcos_state')} |", '|---|---|---|---|---|---|']
    for c in sorted(ARD):
        rec.append(f"| {c} | {ARD[c]} | {grams(ARG.get(('2024', c), ''))} | {grams(ARG.get(('2025', c), ''))} | {sum(1 for r in arz if r['drug_code'] == c)} | {D('arcos_zip3')} |")
    rec += ['', '## DEA ARCOS: registrants sold to, by type of buyer and year', '', f"| Year | Type of buyer | Drugs with a DEA row | Source (registrants sold to and grams, per drug, are in the records) {D('arcos_ba')} |", '|---|---|---|---|']
    for y in ('2024', '2025'):
        for code in ('A', 'B', 'C', 'D', 'M', 'NTP'):
            xs = [r for r in arb if r['year'] == y and r['business_activity_code'] == code]
            if xs:
                rec.append(f"| {y} | {xs[0]['business_activity']} | {len(xs)} | {D('arcos_ba')} |")
rec += ['', '## Nursing-home drug citations by tag', '', f"| Tag | Citations | Homes | Source {D('nh')} |", '|---|---|---|---|']
for tg in sorted({r['tag'] for r in nh}):
    rec.append(f"| {tg} | {sum(1 for r in nh if r['tag'] == tg)} | {len({r['ccn'] for r in nh if r['tag'] == tg})} | {D('nh')} |")
rec += ['', '## Owner or control roles by facility type (CMS owner file)', '', f"| Owner file | Roles | Prescribers | Source {D('owners')} |", '|---|---|---|---|']
for fl in sorted({r['owner_file'] for r in own}):
    rec.append(f"| {fl} | {sum(1 for r in own if r['owner_file'] == fl)} | {len({r['prescriber_npi'] for r in own if r['owner_file'] == fl})} | {D('owners')} |")
rec += ['', f"## Roles at facilities enrolled in {ST}, by CMS owner file", '', f"| Owner file | Facilities enrolled | Facilities with a role | Roles | Prescribers | Source {D('spine_roles')} |", '|---|---|---|---|---|---|']
for fl in OWNER_FILES:
    rr_ = [r for r in srole if r['owner_file'] == fl]
    rec.append(f"| {fl} | {f0(sum(1 for r in popf if r['enrollments_file'] == fl))} | {f0(len({r['facility_entity_id'] for r in rr_}))} | {f0(len(rr_))} | {f0(len({r['prescriber_npi'] for r in rr_}))} | {D('spine_roles')} {D('spine_pop')} |")
rec += ['', "## Those roles by the prescriber's Part D 2024 state, in state code order", '', f"| Part D state (as the file prints it) | Roles | Prescribers | Source {D('spine_roles')} |", '|---|---|---|---|']
for cd in sorted({pdst(r) for r in srole}):
    rr_ = [r for r in srole if pdst(r) == cd]
    rec.append(f"| {cd}{'' if cd in STATE_NAMES else ' (no bundle for this code)'} | {f0(len(rr_))} | {f0(len({r['prescriber_npi'] for r in rr_}))} | {D('spine_roles')} |")
if not srole:
    rec.append(f"| none | 0 | 0 | {D('spine_roles')} |")
if WA:
    rec += ['', '## State dispensing (PMP) by year, every DOH class together', '', f"| Year | Records | Source {D('pmp_class')} |", '|---|---|---|']
    for y in sorted({q[:4] for q in quarters}):
        rec.append(f"| {y} | {f0(sum(n(r['records']) for q in quarters if q.startswith(y) for _, r in PQ[q]))} | {D('pmp_class')} |")
rec += ['', '## Which edition prints what', '']
if WA:
    rec.append(f"- {stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} WA DSHS-copy passages were read wholly or partly by OCR "
               f"({stat['mixed (text layer + OCR)']} mixed, {stat['OCR (scanned pages)']} OCR only). Each rests on one scanned page, so it prints only in the admin edition; "
               f"the public edition says it is held there. CMS's own text for the same citations prints in both editions. {Gt('ocr')}")
else:
    rec.append(f"- Every item in this bundle prints in the public edition: CMS publishes the statement text itself, and no item rests on a single piece of evidence. Statements held by the lane's name screen print in no edition. {D('nh')}")
rec += ['', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; release {d_['release']}; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")

FT = [('F01', 'Drug citations graded actual harm or worse (G to L)'), ('F02', 'Chemical-restraint and psychotropic citations graded "no actual harm"'),
      ('F03', 'Hospitals cited under the federal drug rules'), ('F04', 'Prescribers with an owner or control role who also received drug-company payments'),
      ('F05', 'Prescribers with an owner or control role at a facility with a drug citation'), ('F07', "DOH's anabolic-stimulant class, quarter by quarter"),
      ('F08', 'Medicaid controlled-drug NDC-quarters with no PMP record')]
FT = [(k, t) for k, t in FT if k in FID]
fx = {f['finding_id']: f for f in b.findings}
KN = {'documented_anomaly': 'Documented anomaly', 'documented_contradiction': 'Record contradicts a stated rule'}
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Source (the finding row, {D('raw_manifest')} for inputs) |", '|---|---|---|---|---|']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"| {title} | {f0(f['count'])} {unit(f['count'], f['count_unit'])} | {f['status']} | {', '.join(KN[x] for x in f['kinds'])} | {F(k)} |")
if not FT:
    fin.append(f"| No finding: none of the finding definitions has a record in this state | 0 | none | none | {D('nh')} |")
fin += ['', '## How each label is given', '']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"- {title}: kind, {f['label_rule']['kind']}; status {f['status']}, {f['label_rule']['status']}. {F(k)}")
LAWS = {'F01': ['42 CFR 483.45(f)(2)', '42 CFR 483.45(e)'], 'F02': ['42 CFR 483.10(e)(1)', '42 CFR 483.45(e)', '42 CFR 483.45(e)(2)'], 'F03': ['42 CFR 482.25']}


def finding_head(k, title):
    f = fx[FID[k]]
    out = ['', f'## {title}', '', f"{'Present in the bundle: computed from the files and checked' if f['status'] == 'found' else 'Candidate: computed, but a field the law or the comparison needs is not in the files'}; {', '.join(KN[x] for x in f['kinds'])}. {F(k)}",
           '', f"{f['statement']} {F(k)}"]
    if k in LAWS:
        out += ['', '### What the regulation says', '']
        for c in LAWS[k]:
            out.append(f"- \"{LAW[c][2]}\" {c}, eCFR point-in-time 2026-12-07, read 2026-12-20 {Q(c)} [L:{c}]")
    out += ['', "### What these files can't show", ''] + [f'- {x} {F(k)}' for x in f['not_shown']]
    return out


CMSK = {(fl['CCN'], fl['Survey Date'], fl['Deficiency Tag']): (rid, fl) for xs in NH.values() for rid, fl in xs}


def words_cell(fl, rid):
    """Words and record cells of a homes-table row. In WA the row is v2's DSHS-copy record; CMS's record for the same
    citation (same CCN, survey date and tag) is named beside it."""
    if WA:
        crid, cf = CMSK[(fl['CCN'], fl['Survey Date'], fl['Deficiency Tag'])]
        s_ = fl['Read Status']
        d_ = 'DSHS copy: ' + ('none held' if s_.startswith('held') else ('OCR, admin edition' if s_.startswith(('OCR', 'mixed')) else 'Appendix A2'))
        c_ = 'CMS text: ' + ('held by the name screen' if cf['CMS Statement Status'] != 'published' else 'Appendix A')
        return f'{d_}; {c_}', f'[R:{S(rid)}] [R:{S(crid)}]'
    return ('held by the name screen' if fl['CMS Statement Status'] != 'published' else 'CMS text, Appendix A'), f'[R:{S(rid)}]'


for k, title in [x for x in FT if x[0] in ('F01', 'F02')]:
    fin += finding_head(k, title)
    ids = set(fx[FID[k]]['record_ids'])
    rows_ = [(c, rid, fl) for c, xs in sorted(NHF.items()) for rid, fl in xs if rid in ids]
    rows_.sort(key=lambda x: (x[0], x[2]['Survey Date'], x[2]['Deficiency Tag']))
    fin += ['', '### The homes, in CCN order', '', '| CCN | Home (as CMS lists it) | City | Survey date | Tag | CMS grade letter | Words | Record |', '|---|---|---|---|---|---|---|---|']
    for c, rid, fl in rows_:
        wc_, rc_ = words_cell(fl, rid)
        fin.append(f"| {c} | {fl['Facility Name']} | {fl['City']} | {fl['Survey Date']} | {fl['Deficiency Tag']} | {fl['CMS Scope Severity']} | {wc_} | {rc_} |")
if 'F03' in FID:
    fin += finding_head('F03', 'Hospitals cited under the federal drug rules')
    fin += ['', '### The hospitals, in CCN order', '', '| CCN | Hospital (as QCOR lists it) | Type | City | Citations | Psychiatric-hospital citations | Records |', '|---|---|---|---|---|---|---|']
    for c, xs in sorted(HO.items()):
        fl = xs[0][1]
        fin.append(f"| {c} | {fl['Facility Name']} | {fl['Hospital Subtype']} | {fl['City']} | {len(xs)} | {sum(1 for _, x in xs if x['Hospital Subtype'] == 'Psychiatric')} | {rtok([r for r, _ in xs], 2)} |")
for k, ids in (('F04', f04_n), ('F05', f05_n)):
    if k not in FID:
        continue
    fin += finding_head(k, dict(FT)[k])
    fin += ['', f'### The prescribers, in NPI order, with their own numbers beside the {ST} median for their specialty', '',
            f"_Roles are grouped by facility, each facility once. The date each role began, and every role in full, are in the readable view's Appendix C and in the owner-role records. {D('owners')}_", '']
    for npi in ids:
        name, pay_, vals = pres_line(npi)
        xs = OWN[npi] if k == 'F04' else [(rid, r) for rid, r in OWN[npi] if r['facility_ccn'] in cited]
        rs = roles_by_facility([r for _, r in xs], with_state=True)
        cit = ''
        if k == 'F05':
            ccns = sorted({r['facility_ccn'] for _, r in xs})
            cit = ' Drug citations there: ' + '; '.join(f"CCN {c}: {len(NH.get(c, [])) + len(HO.get(c, []))}" for c in ccns) + '.'
        fin.append(f"- {name} ({P_ROW[npi]['Prscrbr_Type']}, {P_ROW[npi]['Prscrbr_City']}, NPI {npi}): {rs}. {pay_[0].upper() + pay_[1:]}. {'; '.join(vals) or 'No measure value'}.{cit} [R:{S(PRES[npi])}] {rtok([r for r, _ in xs], 2)} {F(k)}")
if len(both) > SYN_MAX:
    fin += ['', '## Prescribers in both', '', f"These {f0(len(both))} prescribers are in both findings above, in NPI order. Being in both is a fact about the record, not a judgment of the person. {F('F04')} {F('F05')}", '']
    for k in both:
        name, pay_, _ = pres_line(k)
        fin.append(f"- {name} ({P_ROW[k]['Prscrbr_Type']}, {P_ROW[k]['Prscrbr_City']}, NPI {k}); {pay_}. [R:{S(PRES[k])}] {F('F04')} {F('F05')}")
if WA:
    fin += finding_head('F07', dict(FT)['F07'])
    fin += ['', '### Anabolic Stimulant records by quarter', '', f"| Quarter | Records | Record {D('pmp_class')} |", '|---|---|---|']
    for q in an:
        rr = [(rid, r) for rid, r in PQ[q] if r['drugclass'] == 'Anabolic Stimulant']
        if rr:
            fin.append(f"| {q} | {f0(sum(n(r['records']) for _, r in rr))} | {rtok([x for x, _ in rr], 2)} |")
    fin += finding_head('F08', dict(FT)['F08'])
    fin += ['', '### The NDC-quarters, in NDC and quarter order', '', f"| NDC | Quarter | Product (as Medicaid lists it) | FDA substance | FDA schedule | Medicaid prescriptions | Records {D('sdud_ndc')} |", '|---|---|---|---|---|---|---|']
    for (ndc, q), xs in sorted(MQ.items()):
        r = xs[0][1]
        fin.append(f"| {ndc} | {q} | {r['Product Name'].strip()} | {r['fda_substance_name']} | {r['fda_dea_schedule']} | {f0(sum(int(Decimal(x['Number of Prescriptions'])) for _, x in xs))} | {rtok([x for x, _ in xs], 2)} |")

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for g in b.gaps:
    gap.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {g['blocks']}. Usually from: {g['where_it_usually_comes_from']}." + (f" Flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
gap += ['', '## Conflicts between documents', '', f"- None recorded: this bundle sets records side by side and records no conflict between two documents. {D('raw_manifest')}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every record names its source file by doc_id; each source file is listed with its sha256 in report 01, and the lane's raw inputs are fingerprinted in {D('raw_manifest')} and {D('raw_manifest_national')}",
      f"- The national release's method, its grade against the key, and the proof that its WA files equal the published WA releases are in {D('readme_national')} and {D('rel_result')}"]
if WA:
    pk += [f"- Each WA release folder carries its own README, answer key, grade and SHA256SUMS; the method for the prescriber and payment files is in {D('readme_industry-payments')}",
           f"- The owner-role links (owner PAC ID to NPI) and why names alone are never used are in {D('readme_owner-id-bridge')}",
           f"- How the DSHS copies' words were read, and why some are held, is in {D('readme_nursing-homes')}",
           f"- The hospital drug provisions and the name screen are in {D('readme_hospitals')}",
           f"- The Medicaid totals and FDA drug classes are in {D('readme_medicaid-sdud')}",
           f"- The PMP pull, its exclusions and what was found as published are in {D('readme_wa-pmp')}"]
pk += [f"- How the roles are filed by the facility's state, the limits of that filing and its grade against the key are in {D('readme_spine')} and {D('spine_result')}",
       f"- The explorer files (data/slim_index.json, data/spine.json, data/records_spine.json and two compressed copies) are listed in SHA256SUMS like every other file; each spine row names its record. {D('spine_roles')}"]
pk += ['', '## Each finding and its records', '']
for k, title in FT:
    f = fx[FID[k]]
    pk.append(f"- {title}: {f0(f['count'])} {unit(f['count'], f['count_unit'])}, {pl(len(f['record_ids']), 'record', 'records')}. {F(k)}")
if not FT:
    pk.append(f"- No finding has a record in this state. {D('nh')}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec, 'report/02-findings.md': fin,
           'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}
vis = ("public by default; admin where an item rests on a single piece of evidence (here: WA DSHS-copy passages read wholly or partly by OCR, reason ocr_only); CMS's own statement text is public. Alexander, 2026-12-19 09:21 UTC." if WA else
       "public by default; admin where an item rests on a single piece of evidence (none here: CMS publishes the statement text itself). Statements held by the lane's name screen print in no edition. Alexander, 2026-12-19 09:21 UTC.")

# explorer files (0.2.0): written here, in the shared slice shapes, so findings.json is not touched -------------------------
sha_s = lambda t: hashlib.sha256(t.encode('utf-8')).hexdigest()
role_spine, role_recs = [], []
for rid, r in SROLE:
    rc = b.rec_by_id[rid]
    row = {'spine_id': 'prescriber', 'key_system': 'npi', 'key_value': r['prescriber_npi'], 'entity_id': r['facility_entity_id'], 'doc_id': rc['doc_id'], 'record_id': rid,
           'name_as_listed': r['prescriber_name'], 'label': 'official_id', 'visibility': 'public', 'visibility_reason': None}
    row['spine_row_id'] = sha_s('spine|' + json.dumps(row, sort_keys=True, ensure_ascii=False))
    role_spine.append(row)
    role_recs.append({'record_id': rid, 'doc_id': rc['doc_id'], 'entity_id': rc['entity_id'], 'stream': rc['stream'], 'release': rc['release'], 'fields': rc['fields'],
                      'visibility': 'public', 'visibility_reason': None})
role_spine.sort(key=lambda x: (x['key_value'], x['entity_id'], x['record_id']))
role_recs.sort(key=lambda x: x['record_id'])
records_spine = sorted(spine + role_recs, key=lambda x: x['record_id'])
POP_IDS = sorted(POP)
POP_UNIT = "enrollments in CMS's hospital, skilled nursing, home health, hospice, FQHC and rural health clinic Enrollments files"
cnt = lambda xs: {'public': sum(1 for x in xs if x['visibility'] == 'public'), 'admin': sum(1 for x in xs if x['visibility'] == 'admin')}
ix_findings = [{k: f[k] for k in ('finding_id', 'definition_id', 'status', 'kinds', 'count', 'count_unit', 'statement', 'not_shown')}
               | {'record_count': len(f['record_ids']), 'visibility': 'admin' if len(f['record_ids']) == 1 else 'public', 'visibility_reason': 'single_record' if len(f['record_ids']) == 1 else None}
               for f in sorted(b.findings, key=lambda f: f['finding_id'])]
single = [f for f in ix_findings if f['visibility'] == 'admin']
slim = {'bundle': NAME, 'domain': 'pharmacy', 'jurisdiction': ST, 'facility_total': len(POP_IDS), 'facility_unit': POP_UNIT, 'facility_entity_ids': POP_IDS,
        'note': 'The prescriber spine of this bundle, for viewers. Every value is copied from this same sealed bundle. The facilities are the population the roles are set against: every '
                "enrollment in CMS's six Enrollments files for this state. A facility with no row has no Part D prescriber in CMS's six owner files; other ties are not in these files. "
                'Records the spine points to are in data/records_spine.json (and, alone, in data/records_spine.json.gz); any other record is fetched by doc_id + record_id from data/records.json.',
        'entities': [{'entity_id': i, 'id_system': POP[i][1]['facility_id_system'], 'name_as_listed': b.entities[i]['name_as_listed']} for i in POP_IDS],
        'findings': ix_findings,
        'spines': {'prescriber': {'spine_id': 'prescriber', 'file': 'data/spine.json', 'rows': len(role_spine), 'official_id_rows': len(role_spine), 'name_only_rows': 0, 'visibility': cnt(role_spine),
                                  'population_total': len(POP_IDS), 'population_unit': POP_UNIT, 'population_ids': POP_IDS,
                                  'prescribers': len(sp_npi), 'facilities_with_a_role': len(sp_fac), 'link_kind': 'owner_file_role',
                                  'key_system': 'npi', 'entity_id_system': 'cms_ccn', 'entity_id_system_exceptions': {i: POP[i][1]['facility_id_system'] for i in POP_IDS if POP[i][1]['facility_id_system'] != 'cms_ccn'}}},
        'records_spine': {'file': 'data/records_spine.json', 'rows': len(records_spine), 'visibility': cnt(records_spine), 'role_records': len(role_recs),
                          'compact_file': 'data/records_spine.json.gz', 'compact_file_rows': len(role_recs), 'compact_file_holds': 'the role records only'},
        'visibility': {'findings': cnt(ix_findings),
                       'rule': "public unless the item rests on a single piece of evidence (Alexander's call); admin reasons: single_record, name_only, ocr_only; official records shown as published stay public. "
                               'Every spine row is an official-ID link and is public. No build or decision date is written here: sealed files carry none.'}}
vis += (' Explorer index (added in this version): a finding that rests on one record is marked admin there, reason single_record, as the shared slice rule does'
        + (f" (here: {pl(len(single), 'finding', 'findings')}; this bundle's reports print {'it' if len(single) == 1 else 'them'} as the superseded version sealed {'it' if len(single) == 1 else 'them'}, a known difference left for Alexander's call)." if single else ' (none here).'))
res = b.write(OUT, reports, {'supersedes': SUPERSEDES, 'key': KEYF, 'visibility_rule': vis, 'national_release': {'folder': f'pharmacy-lane/{REL}/', 'SHA256SUMS_sha256': REL_SUMS_SHA},
                             'dea_arcos_release': {'folder': f'pharmacy-lane/{AREL}/', 'SHA256SUMS_sha256': ARC_PINS['SHA256SUMS']},
                             'prescriber_spine_release': {'folder': f'pharmacy-lane/{SREL}/', 'SHA256SUMS_sha256': SP_PINS['SHA256SUMS']},
                             'explorer_cut': {'rule': 'prism docs/keys/explorer-prescriber-spine.key.v0.3.json (P14 to P20)', 'domain': 'pharmacy', 'jurisdiction': ST,
                                              'files': ['data/slim_index.json', 'data/spine.json', 'data/records_spine.json', 'data/explorer_index.json.gz', 'data/records_spine.json.gz'],
                                              'compact_record_file': 'role records only, on the Prism lane\'s ask of 2026-12-22'}},
              extra_files={'data/records_spine.json': records_spine, 'data/spine.json': role_spine, 'data/slim_index.json': slim})


# the two compressed copies for the Prism reader. The shared core writes text files only, so they are added here and the
# list of fingerprints, the seal and the zip are written again, the same way the core writes them.
def gzb(txt):   # deterministic: no file name, mtime 0
    bio = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=bio, mtime=0) as g_:
        g_.write(txt.encode('utf-8'))
    return bio.getvalue()


xi = {'facility_total': slim['facility_total'], 'facility_unit': slim['facility_unit'], 'facility_entity_ids': slim['facility_entity_ids'], 'spines': slim['spines'],
      'entities': [[e['entity_id'], e['name_as_listed']] for e in slim['entities']],
      'rows': [[x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['name_as_listed'], x['record_id']] for x in role_spine],
      'domain': slim['domain'], 'jurisdiction': slim['jurisdiction']}
GZ = {'data/explorer_index.json.gz': gzb(json.dumps(xi, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n'),
      'data/records_spine.json.gz': gzb(bc.canon(role_recs))}
for p_, by in GZ.items():
    open(os.path.join(OUT, p_), 'wb').write(by)
sums_p = os.path.join(OUT, 'SHA256SUMS')
listed = dict(reversed(line.rstrip('\n').split('  ', 1)) for line in open(sums_p, encoding='utf-8') if line.strip())
listed.update({p_: hashlib.sha256(by).hexdigest() for p_, by in GZ.items()})
sums = ''.join(f'{listed[p_]}  {p_}\n' for p_ in sorted(listed))
open(sums_p, 'w', encoding='utf-8', newline='\n').write(sums)
res['seal'] = sha_s(sums)
zp = OUT.rstrip('/') + '.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p_ in sorted(list(listed) + ['SHA256SUMS']):
        zi = zipfile.ZipInfo(p_, date_time=(1980, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        zi.create_system = 3
        z.writestr(zi, open(os.path.join(OUT, p_), 'rb').read(), compresslevel=9)
res['zip_sha256'], res['files'] = sha(zp), len(listed) + 1
res['explorer'] = {'spine_rows': len(role_spine), 'population': len(POP_IDS), 'role_records': len(role_recs), 'records_spine_json': len(records_spine),
                   'bytes': {p_: os.path.getsize(os.path.join(OUT, p_)) for p_ in ('data/slim_index.json', 'data/spine.json', 'data/records_spine.json', 'data/explorer_index.json.gz', 'data/records_spine.json.gz')},
                   'single_record_findings_marked_admin_in_index': len(single)}
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['seal'] = res['seal']
meta['built_by'] = 'Claude (pharmacy lane)'
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
