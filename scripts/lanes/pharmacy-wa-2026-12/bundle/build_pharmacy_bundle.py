#!/usr/bin/env python3
"""Sealed bundle of the WA pharmacy lane (export format 0.1-DRAFT), built with the shared bundle core.

Alexander, 2026-12-20 18:31 UTC, with the elder-care v24 public PDF: "All lanes should be like this."
The bundle reads only the published, pinned lane release files (each built and graded on its own key)
plus the CMS provider list for facility names and eCFR text for the law. Key:
WA_PHARMACY_BUNDLE_KEY_v0.2.json, written before this version (v0.1 before v1).
v2 (0.2.0): count words agree with their number; each prescriber's roles grouped by facility, start dates in
Appendix C of the readable view; every input pin enforced, the eCFR sections included. Same records as v1.

Usage: python3 -I build_pharmacy_bundle.py <pharmacy-lane dir> <export-format tools dir> <out_dir>
"""
import csv, collections, json, os, re, sys
from decimal import Decimal

L, TOOLS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402

BUILDER_VERSION = '0.2.0'
NAME = 'wa-pharmacy-lane-2026-12-v2'
SUPERSEDES = 'e0472b183690bdcb398b7e98c515b818fec81905d1cd9c632532885c4a405498'  # v1 seal
P = lambda *a: os.path.join(L, *a)
b = bc.Bundle(NAME, os.path.abspath(__file__), 'pharmacy.wa_lane_bundle', BUILDER_VERSION,
              {'state': 'WA', 'domain': 'pharmacy', 'what': 'drug records: prescribers, drug-company payments, prescriber owner roles, nursing-home and hospital drug citations, Medicaid drug spending, state controlled-substance dispensing'})
S = bc.S
n = lambda v: int(v) if v not in ('', None) else 0
dec = lambda v: Decimal(v) if v not in ('', None) else Decimal(0)
f0 = lambda v: f'{v:,}'
money = lambda v: f'${Decimal(v):,.2f}'
pl = lambda v, one, many: f'{f0(v)} {one if v == 1 else many}'

# documents ------------------------------------------------------------------
DOCS = [
    ('payments', 'wa-2026-12-v1/industry-payments/wa-prescriber-industry-payments-2024.csv', 'f42280c40b2634f47c99d9ef2fccd00f059123e2299f5824c4aab462f0540918',
     'pharmacy lane release file (built from CMS Part D Prescribers by Provider 2024 and CMS Open Payments PY2024)', 'Luminari pharmacy lane, industry-payments v1', 'pharmacy-lane/wa-2026-12-v1/industry-payments/', '2026-12-18'),
    ('general', 'wa-2026-12-v1/industry-payments/wa-prescriber-general-payments-2024.csv', 'bb65b6c720d7dd85178a015f6a268bf5e212b78d8c0714bed4f2d54d3c47c0ec',
     'pharmacy lane release file (CMS Open Payments PY2024 general payments to WA Part D prescribers, by NPI)', 'Luminari pharmacy lane, industry-payments v1', 'pharmacy-lane/wa-2026-12-v1/industry-payments/', '2026-12-18'),
    ('owners', 'wa-2026-12-v1/owner-id-bridge/wa-prescriber-owner-roles-official-id.csv', '776e984b0f6165050991816f97420219f742528979d7cd92067fde8dda36c210',
     'pharmacy lane release file (CMS owner files of six facility types, owner PAC ID to NPI through the Medicare enrollment extract)', 'Luminari pharmacy lane, owner-id-bridge v1', 'pharmacy-lane/wa-2026-12-v1/owner-id-bridge/', '2026-12-19'),
    ('nh', 'wa-2026-12-v2/nursing-homes/wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl', '4a61e81cc94f72badaaf30f075d5bbf77c519b72afaa26ed4266735ea8c71213',
     'pharmacy lane release file (CMS Nursing Home Health Citations Nov 2026, tags F605 and F755-F761, with inspector words read from WA DSHS copies of the CMS-2567)', 'Luminari pharmacy lane, nursing-homes v2', 'pharmacy-lane/wa-2026-12-v2/nursing-homes/', '2026-12-19'),
    ('hosp', 'wa-2026-12-v1/hospitals/wa-hospital-drug-citations.csv', 'c49828bd0c3b66327e4f3e26725cad4f3d33ac127308cf7e14beb75b894196d4',
     'pharmacy lane release file (CMS QCOR hospital CMS-2567 statements 2010-2026, drug provisions)', 'Luminari pharmacy lane, hospitals v1', 'pharmacy-lane/wa-2026-12-v1/hospitals/', '2026-12-18'),
    ('sdud_totals', 'wa-2026-12-v1/medicaid-sdud/medicaid-sdud-2024-state-totals.csv', 'cfced68fd2b3931a59b3896c6fc1a812d313b9bc8e62a7e0b7793eff72c76913',
     'pharmacy lane release file (CMS Medicaid State Drug Utilization Data 2024, totals for every state)', 'Luminari pharmacy lane, medicaid-sdud v1', 'pharmacy-lane/wa-2026-12-v1/medicaid-sdud/', '2026-12-18'),
    ('sdud_ndc', 'wa-2026-12-v1/medicaid-sdud/wa-medicaid-sdud-2024-by-ndc.csv', '5e7f0d8d4c84906531d2e5be7a798306112b14ad3b8ddfa7cda0bc311c402599',
     'pharmacy lane release file (WA Medicaid 2024 by NDC and quarter, with FDA NDC Directory fields)', 'Luminari pharmacy lane, medicaid-sdud v1', 'pharmacy-lane/wa-2026-12-v1/medicaid-sdud/', '2026-12-18'),
    ('pmp_class', 'wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv', '1aa359f0b77c99c841723adb4bc282bfae519f004cce7654e3c2804a5f8c691a',
     'pharmacy lane release file (WA DOH Prescription Monitoring Program public use data, data.wa.gov 8y5c-ekcc, human records by DOH class and quarter)', 'Luminari pharmacy lane, wa-pmp v1', 'pharmacy-lane/wa-2026-12-v1/wa-pmp/', '2026-12-20'),
    ('pmp_ndc', 'wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-ndc-quarter.csv', '2fb95e376a14993827f4ed399d315dca1f7d3d3705186d5ff1ab281156902b12',
     'pharmacy lane release file (WA DOH PMP public use data, human records by NDC and quarter)', 'Luminari pharmacy lane, wa-pmp v1', 'pharmacy-lane/wa-2026-12-v1/wa-pmp/', '2026-12-20'),
    ('nh_provider', 'raw-inputs/2026-12/cms-nursing-homes/NH_ProviderInfo_Nov2026.csv', '7f7cbd6fb5a100d56e51bfd771c6ad8282aaebfb4e750c2d415239a64c12a69d',
     'CMS Nursing Home Provider Information (used here for facility names only)', 'CMS', 'https://data.cms.gov/provider-data/dataset/4pq5-n9py', '2026-11-01'),
    ('raw_manifest', 'raw-inputs/2026-12/manifest-sha256.txt', None,
     "the lane's fingerprint list of every raw input it holds (CMS, FDA, WA DOH files)", 'Luminari pharmacy lane, raw inputs', 'pharmacy-lane/raw-inputs/2026-12/', '2026-12-20'),
]
for key, rel, pin, dtype, party, url, release in DOCS:
    b.doc(key, P(rel), dtype, party, url, release, '2026-12-20', expect_sha=pin)
for d_ in ('industry-payments', 'owner-id-bridge', 'medicaid-sdud', 'wa-pmp', 'hospitals'):
    b.doc('readme_' + d_, P('wa-2026-12-v1', d_, 'README.md'), 'pharmacy lane release README (method, limits, key and grade)', 'Luminari pharmacy lane', f'pharmacy-lane/wa-2026-12-v1/{d_}/', '2026-12', '2026-12-20')
b.doc('readme_nursing-homes', P('wa-2026-12-v2', 'nursing-homes', 'README.md'), 'pharmacy lane release README (method, limits, key and grade)', 'Luminari pharmacy lane', 'pharmacy-lane/wa-2026-12-v2/nursing-homes/', '2026-12', '2026-12-20')
ECFR = {'483.45': ('raw-inputs/2026-12/ecfr/ecfr-title-42-2026-12-07-483.45.xml', 'e24254de6db6c6aec75f9d19203a075a335f075621cccf72062b16dc515aca43'),
        '483.10': ('raw-inputs/2026-12/ecfr/ecfr-title-42-2026-12-07-483.10.xml', 'ae696e16c7d807363526d496288a766b1e88883121a8b9e4b363c51c71a9487e'),
        '482.25': ('wa-2026-12-v1/hospitals/reference/ecfr-title-42-2026-12-07-482.25.xml', '329466efe4880cf9e5b53ca4bb6e4cfc30c57d9aae4af5dc4a3df8cef17fc5cd'),
        # v2: the other two hospital drug provisions the key pins (482.23(c) nursing drug administration, 485.635 critical access hospitals); sources for finding F03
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
prov = {r['CMS Certification Number (CCN)']: r for r in rows('nh_provider', 'utf-8-sig') if r['State'] == 'WA'}
pay = rows('payments')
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
nh = [json.loads(l) for l in open(b.doc_paths['nh'], encoding='utf-8')]
NH = collections.defaultdict(list)
spine = []
for r in nh:
    pv = prov.get(r['ccn'], {})
    words = r.get('deficiency_text') or '' if not r['status'].startswith('held') else ''
    fields = {'CCN': r['ccn'], 'Facility Name': pv.get('Provider Name', ''), 'City': pv.get('City/Town', ''), 'Survey Date': r['survey_date'],
              'Deficiency Tag': r['tag'], 'CMS Scope Severity': r['cms_scope_severity'], 'Read Status': r['status'], 'Copy Source': r.get('source', ''), 'Begins Mid Citation': 'yes' if r.get('begins_mid_citation') else '',
              'Copy pdf_sha256': r.get('pdf_sha256') or '', 'Copy Pages': str(r.get('pages') or ''),
              'Printed Scope Severity': r.get('printed_scope_severity') or '', 'Printed Scope Severity Matches CMS': str(r.get('printed_grade_matches_cms') or ''),
              'Statement of Deficiency Text (as carried by the lane)': words}
    rid = b.record('nh_drug_citation', 'CMS NH Health Citations Nov 2026 + WA DSHS CMS-2567 copies', r['ccn'], 'ccn', pv.get('Provider Name', ''), fields, 'nh')
    NH[r['ccn']].append((rid, fields))
    ocr = r['status'].startswith('OCR') or r['status'].startswith('mixed')
    rec = b.rec_by_id[rid]
    spine.append({'record_id': rid, 'doc_id': rec['doc_id'], 'entity_id': rec['entity_id'], 'stream': rec['stream'], 'release': rec['release'],
                  'fields': fields, 'visibility': 'admin' if ocr else 'public', **({'visibility_reason': 'ocr_only'} if ocr else {})})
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
pc = rows('pmp_class')
PQ = collections.defaultdict(list)
for r in pc:
    rid = b.record('pmp_class_quarter', 'data.wa.gov 8y5c-ekcc rowsUpdatedAt 2026-10-23', 'quarter:' + r['yearqtr'], 'quarter', r['yearqtr'], dict(r), 'pmp_class')
    PQ[r['yearqtr']].append((rid, r))
tot = [r for r in rows('sdud_totals') if r['state'] == 'WA' and r['drug_group'] == 'all_drugs']
TOTR = {}
for r in tot:
    TOTR[(r['utilization_type'], r['quarter'])] = b.record('medicaid_state_total', 'CMS SDUD 2024', 'state:WA', 'state', 'Washington', dict(r), 'sdud_totals')
pmp_pairs = {(r['ndc'], r['yearqtr']) for r in rows('pmp_ndc')}
MQ = collections.defaultdict(list)
for r in rows('sdud_ndc'):
    if r['Suppression Used'] == 'false' and r['Number of Prescriptions'] != '' and r['fda_dea_schedule'] in ('CII', 'CIII', 'CIV', 'CV'):
        q = f"{r['Year']}Q{r['Quarter']}"
        if (r['NDC'], q) not in pmp_pairs:
            rid = b.record('medicaid_ndc_quarter_controlled_no_pmp', 'CMS SDUD 2024 + FDA NDC Directory 2026-12-18', f"ndc-quarter:{r['NDC']}|{q}", 'ndc_quarter', r['Product Name'].strip(), dict(r), 'sdud_ndc')
            MQ[(r['NDC'], q)].append((rid, r))

# totals ---------------------------------------------------------------------
gen = rows('general')
gen_usd = sum(dec(r['Total_Amount_of_Payment_USDollars']) for r in gen)
gen_co = len({r['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID'] for r in gen})
gen_np = len({r['Covered_Recipient_NPI'] for r in gen})
MEAS = [('opioid_prescribing_rate_cms', "CMS's opioid prescribing rate"), ('opioid_claims_per_opioid_patient', 'opioid claims per opioid patient'),
        ('antipsychotic_ge65_claims_per_patient', 'antipsychotic claims per patient aged 65 and over')]
with_val = {m: sum(1 for r in pay if r[m] != '') for m, _ in MEAS}
GL, AF = set('GHIJKL'), set('ABCDEF')
nh_gl = [r for r in nh if r['cms_scope_severity'] in GL]
stat = collections.Counter(('held' if r['status'].startswith('held') else r['status']) for r in nh)
psy = [r for r in hosp if r['hospital_subtype'] == 'Psychiatric']
medq = [r for r in tot if r['utilization_type'] in ('FFSU', 'MCOU') and r['quarter'] in ('1', '2', '3', '4')]
med_rx, med_usd = sum(n(r['prescriptions']) for r in medq), sum(dec(r['total_amount_reimbursed']) for r in medq)
quarters = sorted(PQ)
pmp_total = sum(n(r['records']) for r in pc)
T = {}
def total(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys); T[tid] = value
total('T01', 'WA prescribers with 2024 Medicare Part D claims', len(pay), 'prescribers (NPI)', 'rows of the per-prescriber file, one per NPI', ['payments'])
total('T02', 'Open Payments PY2024 general payment records to those prescribers', [len(gen), gen_np, str(gen_usd), gen_co], 'records / prescribers / US dollars / paying companies', 'rows, distinct Covered_Recipient_NPI, sum of Total_Amount_of_Payment_USDollars, distinct paying company IDs', ['general'])
total('T03', 'Prescribers with a value for each measure', [with_val[m] for m, _ in MEAS], 'prescribers: opioid rate / opioid claims per opioid patient / antipsychotic claims per patient 65+', 'non-blank values; CMS leaves counts of 1 to 10 blank', ['payments'])
total('T04', 'Owner or control roles held by WA prescribers, by official ID', [len(own), len(OWN), len({r['facility_ccn'] for r in own})], 'roles / prescribers / facility CCNs', 'rows of the owner-roles file (every row official_id_pac_npi)', ['owners'])
total('T05', 'Nursing-home drug citations (F605, F755-F761)', [len(nh), len(NH)], 'citations / homes', 'rows of the nursing-home release', ['nh'])
total('T06', 'Nursing-home drug citations CMS graded G to L', [len(nh_gl), len({r['ccn'] for r in nh_gl})], 'citations / homes', "CMS scope and severity letter G, H, I, J, K or L", ['nh'])
total('T07', 'Nursing-home citations by how the inspectors\' words were read', [stat['text layer'], stat['mixed (text layer + OCR)'], stat['OCR (scanned pages)'], stat['held']], 'citations: text layer / mixed / OCR only / held', 'Read Status as the release records it', ['nh'])
total('T08', 'Hospital drug citations', [len(hosp), len(HO), len({r['survey_event_id'] for r in hosp})], 'citations / hospitals / survey events', 'rows of the hospital release', ['hosp'])
total('T09', 'Hospital drug citations at psychiatric hospitals', [len(psy), len({r['ccn'] for r in psy})], 'citations / hospitals', "QCOR hospital subtype 'Psychiatric'", ['hosp'])
total('T10', 'WA Medicaid prescriptions and amount reimbursed, 2024', [med_rx, str(med_usd)], 'prescriptions / US dollars before rebates', 'sum of the four quarters of FFSU and MCOU, all drugs', ['sdud_totals'])
total('T11', 'WA PMP human dispensing records', [pmp_total, len(quarters), quarters[0], quarters[-1]], 'records / quarters / first / last', 'sum of records in the class-quarter file', ['pmp_class'])

# findings -------------------------------------------------------------------
FID = {}
def nhname(c):
    return prov.get(c, {}).get('Provider Name', '') or '(name not on the CMS list)'
f01_r = [rid for c, xs in NH.items() for rid, f in xs if f['CMS Scope Severity'] in GL]
f01_h = sorted({b.rec_by_id[r]['entity_id'] for r in f01_r})
FID['F01'] = b.finding('pharmacy.nh_drug_citation_harm_level', '1', 'found', ['documented_contradiction'], ['elder_care', 'pharmacy'],
    f'In WA, {len(f01_h)} homes hold {len(f01_r)} drug citations that CMS graded actual harm or worse (G to L): '
    f"{sum(1 for r in nh_gl if r['tag'] == 'F760')} for significant medication errors (F760, of them {sum(1 for r in nh_gl if r['tag'] == 'F760' and r['cms_scope_severity'] == 'J')} immediate jeopardy) and "
    f"{sum(1 for r in nh_gl if r['tag'] == 'F758')} for psychotropic drugs (F758).",
    [b.law_qid('42 CFR 483.45(f)(2)'), b.law_qid('42 CFR 483.45(e)')], f01_r, len(f01_h), 'homes',
    ['the grade is CMS\'s own; which resident and what drug are in the inspectors\' words, where a copy is held',
     'inspector words read by OCR are held from the public edition'])
f02_r = [rid for c, xs in NH.items() for rid, f in xs if f['Deficiency Tag'] in ('F605', 'F758') and f['CMS Scope Severity'] in AF]
f02_h = sorted({b.rec_by_id[r]['entity_id'] for r in f02_r})
FID['F02'] = b.finding('pharmacy.nh_psychotropic_no_actual_harm', '1', 'found', ['documented_anomaly'], ['elder_care', 'mental_health', 'pharmacy'],
    f'In WA, {len(f02_h)} homes hold {len(f02_r)} citations for chemical restraints (F605) or psychotropic drugs (F758) that CMS graded no actual harm (A to F), '
    f"of {sum(1 for r in nh if r['tag'] in ('F605', 'F758'))} such citations in all.",
    [b.law_qid('42 CFR 483.10(e)(1)'), b.law_qid('42 CFR 483.45(e)'), b.law_qid('42 CFR 483.45(e)(2)')], f02_r, len(f02_h), 'homes',
    ["the grade is CMS's own; 'no actual harm' is CMS's category, and these files say nothing more about the residents",
     'whether a drug was given as a restraint is in the inspectors\' words, where a copy is held'])
f03_r = [rid for xs in HO.values() for rid, _ in xs]
FID['F03'] = b.finding('pharmacy.hospital_drug_citation', '1', 'found', ['documented_contradiction'], ['hospitals', 'mental_health', 'pharmacy'],
    f'{len(HO)} WA hospitals hold {len(hosp)} citations under the federal drug rules for hospitals and critical access hospitals ({len({r["survey_event_id"] for r in hosp})} surveys, '
    f'{min(r["survey_date"] for r in hosp)} to {max(r["survey_date"] for r in hosp)}); {len(psy)} of them are at {len({r["ccn"] for r in psy})} psychiatric hospitals.',
    [b.law_qid('42 CFR 482.25')], f03_r, len(HO), 'hospitals',
    ["each citation quotes its own regulation (the 'CFR(s):' line in the inspectors' statement)",
     "one statement is held by the hospital release's name screen and carries no text here"])
paid = {k for k, r in P_ROW.items() if n(r['general_payment_records']) > 0}
f04_n = sorted(set(OWN) & paid)
f04_r = [PRES[k] for k in f04_n] + [rid for k in f04_n for rid, _ in OWN[k]]
FID['F04'] = b.finding('pharmacy.owner_prescriber_with_general_payments', '1', 'found', ['documented_anomaly'], ['pharmacy', 'money'],
    f'{len(f04_n)} of the {len(OWN)} WA prescribers who hold an owner or control role (by official ID) also received drug or device company general payments in 2024: '
    f"{f0(sum(n(P_ROW[k]['general_payment_records']) for k in f04_n))} records, {money(sum(dec(P_ROW[k]['general_payment_total_usd']) for k in f04_n))}.",
    [], f04_r, len(f04_n), 'prescribers',
    ['a payment is not proof of influence; Open Payments shows that money moved, not what it changed',
     'a CMS owner-file role shows a listed position, not day-to-day conduct'])
cited = set(NH) | set(HO)
f05_n = sorted({k for k, xs in OWN.items() if any(r['facility_ccn'] in cited for _, r in xs)})
f05_roles = [(rid, r) for k in f05_n for rid, r in OWN[k] if r['facility_ccn'] in cited]
f05_fac = sorted({r['facility_ccn'] for _, r in f05_roles})
f05_r = [PRES[k] for k in f05_n] + [rid for rid, _ in f05_roles]
FID['F05'] = b.finding('pharmacy.owner_prescriber_at_cited_facility', '1', 'found', ['documented_anomaly'], ['pharmacy', 'elder_care', 'hospitals'],
    f'{len(f05_n)} WA prescribers hold {len(f05_roles)} owner or control roles (by official ID) at {len(f05_fac)} facilities that have a drug citation in this bundle '
    f'({len([c for c in f05_fac if c in NH])} nursing homes, {len([c for c in f05_fac if c in HO and c not in NH])} hospitals).',
    [], f05_r, len(f05_n), 'prescribers',
    ['a role is a position CMS lists; it does not show that the prescriber was involved in the cited events',
     'citations and roles are set side by side; the role dates and survey dates are both printed'])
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
F = lambda k: f'[F:{S(FID[k])}]'

# gaps -----------------------------------------------------------------------
G = {}
expect_q = [f'{y}Q{q}' for y in range(2012, 2027) for q in range(1, 5) if (y, q) <= (2026, 2)]
absent = [q for q in expect_q if q not in PQ]
G['pmp_q'] = b.gap('not_in_files', f"PMP records for {', '.join(absent)}", "DOH states the dataset's period as 2012Q1 to 2026Q2",
    f"any quarter-by-quarter reading across {', '.join(absent)}; DOH's file gives no reason for the absence", 'WA DOH (data.wa.gov 8y5c-ekcc)', flag='pmp_quarter_absent')
G['nh_words'] = b.gap('not_in_files', f"inspector words for {stat['held']} nursing-home drug citations", 'what the inspectors saw is in the CMS-2567 text, not in the citation row',
    'the inspectors\' words for those citations (128 have no copy of the report held)', 'WA DSHS RCS locator copies of the CMS-2567; records request', flag='nh_words_missing')
G['ocr'] = b.gap('not_checkable', f"{stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} nursing-home passages read wholly or partly by OCR",
    'OCR text cannot be checked word for word against its source', 'printing those passages in the public edition (they print, labeled, in the admin and agency edition)', 'a copy of the report with a text layer')
G['hosp_held'] = b.gap('held', 'one hospital statement (CCN 501303, tag C0276)', "the hospital release's name screen found a possible personal name",
    'printing that statement anywhere in this bundle', 'a reading by a person to clear the screen hit', flag='hospital_statement_held')
G['ward'] = b.gap('not_public', 'drugs given on a hospital ward or in a clinic', 'Part D and the PMP count outpatient dispensing only',
    'any reading of inpatient or administered drug use', 'hospital records; not published')
G['payer'] = b.gap('not_public', 'Medicaid and private-insurance prescribing by prescriber', 'prescriber-level files are Medicare Part D only; Medicaid is published by state',
    'any prescriber-level view beyond Medicare', 'WA HCA (records request); not published')
G['small'] = b.gap('suppressed', 'counts from 1 to 10 in Part D and Medicaid drug files', 'CMS leaves them blank to protect patients',
    f"per-patient figures for prescribers with small counts ({f0(len(pay) - with_val['opioid_claims_per_opioid_patient'])} prescribers have no opioid claims-per-patient value)", 'not published')
G['pmp_who'] = b.gap('confidential_by_law', 'patient, prescriber, pharmacy and place in the PMP', 'DOH removes them before publishing (RCW 70.225.040, WAC 246-470-080)',
    'any PMP reading by prescriber, pharmacy or county', 'not public')
G['influence'] = b.gap('not_in_files', 'what a drug-company payment changed', 'Open Payments records that money moved, not why or what followed',
    'any claim of influence from a payment', 'none in public files')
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
        v, med = r[m], r['wa_specialty_median_' + m]
        if v != '' or med != '':
            vals.append(f"{label} {v if v != '' else 'blank (count under 11 or none)'} beside the WA {r['Prscrbr_Type']} median {med if med != '' else 'blank'}")
    pay_ = (f"{pl(n(r['general_payment_records']), 'general payment record', 'general payment records')}, {money(dec(r['general_payment_total_usd']))} from {pl(n(r['general_paying_companies']), 'company', 'companies')}"
            if n(r['general_payment_records']) else 'no general payment record')
    return name, pay_, vals
def roles_by_facility(rows, with_state):
    """Each facility once, in CCN order, with every role CMS lists there (role code order). Start dates are in Appendix C."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r['facility_ccn']].append(r)
    grp = {}   # facilities with the same published name, state and roles share one phrase, CCNs listed in order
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
synopsis = [
    '# Washington pharmacy lane, what public records show', '',
    f"Scope: Washington's drug records: who prescribes, what drug companies pay prescribers, which prescribers also own or run care facilities, the drug citations at nursing homes and hospitals, what Medicaid pays for, and what pharmacies dispense. {D('payments')} {D('nh')} {D('hosp')}",
    f"Sources: CMS, FDA and Washington Department of Health files from 2024 to 2026, each fingerprinted in the lane's raw-input list. {D('raw_manifest')}",
    f"Method: official records laid side by side on official IDs only (NPI for prescribers, CCN for facilities, NDC for drugs, the CMS PAC ID for owners); facts only, every list in ID order, never by size; prescribers named, patients never. {D('owners')}", '',
    '## At a glance', '',
    f"- {f0(T['T01'])} Washington prescribers wrote Medicare Part D prescriptions in 2024; each is named with their own opioid and antipsychotic numbers beside the Washington median for their specialty. {D('payments')}",
    f"- {f0(gen_np)} of them received {money(gen_usd)} from {gen_co} drug and device companies in {f0(len(gen))} published general payment records. {D('general')}",
    f"- {len(OWN)} prescribers hold {len(own)} owner or control roles at {T['T04'][2]} Medicare-enrolled facilities, each matched by official ID, never by name. {D('owners')}",
    f"- {f0(len(nh))} drug citations at {len(NH)} of Washington's nursing homes; {len(nh_gl)} graded actual harm or worse, at {len(f01_h)} homes. {D('nh')} {F('F01')}",
    f"- {len(hosp)} drug citations at {len(HO)} hospitals, {len(psy)} of them at {len({r['ccn'] for r in psy})} psychiatric hospitals. {F('F03')}",
    f"- Washington Medicaid paid for {f0(med_rx)} prescriptions in 2024, {money(med_usd)} before manufacturer rebates. {D('sdud_totals')}",
    f"- Washington pharmacies dispensed {f0(pmp_total)} controlled-substance prescriptions from {quarters[0]} to {quarters[-1]}. {D('pmp_class')}", '',
    '## 1. Nursing homes and hospitals', '',
    f"- Harm from drugs: {len(f01_h)} homes hold {len(f01_r)} drug citations graded actual harm or worse, almost all for significant medication errors. {F('F01')}",
    f"- Chemical restraints and psychotropic drugs graded \"no actual harm\": {len(f02_r)} citations at {len(f02_h)} homes. {F('F02')}",
    f"- Hospitals: {len(HO)} hospitals cited under the federal drug rules, with the inspectors' full statements. {F('F03')}", '',
    '## 2. Prescribers who also own or run facilities', '',
    f"- {len(f04_n)} prescribers with an owner or control role also received drug-company payments in 2024. {F('F04')}",
    f"- {len(f05_n)} prescribers hold roles at {len(f05_fac)} facilities that have a drug citation in this record. {F('F05')}", '',
    '## Prescribers in more than one record', '']
both = sorted(set(f04_n) & set(f05_n))
synopsis.append(f"- {len(both)} prescribers are in both: an owner or control role at a facility with a drug citation, and drug-company payments. Their names follow as CMS lists them, in NPI order; being in both is a fact about the record, not a judgment of the person. {F('F04')} {F('F05')}")
for k in both:
    name, pay_, vals = pres_line(k)
    rs = roles_by_facility([r for _, r in OWN[k] if r['facility_ccn'] in cited], with_state=False)
    synopsis.append(f"- {name} ({P_ROW[k]['Prscrbr_Type']}, {P_ROW[k]['Prscrbr_City']}, NPI {k}): {rs}; {pay_}. [R:{S(PRES[k])}] {F('F04')} {F('F05')}")
synopsis += ['', '## 3. Medicaid and state dispensing', '',
    f"- DOH's \"Anabolic Stimulant\" class jumps to {f0(anq['2026Q2'])} records in 2026Q2, beside {f0(min(pre.values()))} to {f0(max(pre.values()))} a year before 2026; DOH's file gives no reason. {F('F07')}",
    f"- {len(MQ)} Medicaid NDC-quarters for Schedule II to V drugs have no PMP record (candidate: the PMP leaves out drugs administered in a hospital or clinic, so a missing record is a lead, not a reporting failure). {F('F08')}",
    f"- 2025Q3 is absent from DOH's dispensing file, and DOH gives no reason. {Gt('pmp_q')}", '',
    "## What public files can't show", '',
    f"- Drugs given on a hospital ward or in a clinic are in neither Part D nor the PMP. {Gt('ward')}",
    f"- Prescriber-level numbers are Medicare only; Medicaid is published by state. {Gt('payer')}",
    f"- CMS hides every count from 1 to 10; a blank is hidden, never zero. {Gt('small')}",
    f"- A payment is not proof of influence. {Gt('influence')}",
    f"- The state's dispensing data names no patient, prescriber, pharmacy or place. {Gt('pmp_who')}",
    f"- {stat['held']} nursing-home citations have no inspector words held, and {stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} passages were read by OCR and print only in the admin edition. {Gt('nh_words')} {Gt('ocr')}", '',
    '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Count | Unit | Source (named on each row; raw inputs in {D('raw_manifest')}) |", '|---|---|---|---|']
for t in b.totals:
    rec.append(f"| {t['what']} | {bc.fmtv(t['value'])} | {t['count_unit']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'])} |")
rec += ['', '## Nursing-home drug citations by tag', '', f"| Tag | Citations | Homes | Source {D('nh')} |", '|---|---|---|---|']
for tg in sorted({r['tag'] for r in nh}):
    rec.append(f"| {tg} | {sum(1 for r in nh if r['tag'] == tg)} | {len({r['ccn'] for r in nh if r['tag'] == tg})} | {D('nh')} |")
rec += ['', '## Owner or control roles by facility type (CMS owner file)', '', f"| Owner file | Roles | Prescribers | Source {D('owners')} |", '|---|---|---|---|']
for fl in sorted({r['owner_file'] for r in own}):
    rec.append(f"| {fl} | {sum(1 for r in own if r['owner_file'] == fl)} | {len({r['prescriber_npi'] for r in own if r['owner_file'] == fl})} | {D('owners')} |")
rec += ['', '## State dispensing (PMP) by year, every DOH class together', '', f"| Year | Records | Source {D('pmp_class')} |", '|---|---|---|']
for y in sorted({q[:4] for q in quarters}):
    rec.append(f"| {y} | {f0(sum(n(r['records']) for q in quarters if q.startswith(y) for _, r in PQ[q]))} | {D('pmp_class')} |")
rec += ['', '## Which edition prints what', '',
    f"- {stat['OCR (scanned pages)'] + stat['mixed (text layer + OCR)']} nursing-home passages were read wholly or partly by OCR "
    f"({stat['mixed (text layer + OCR)']} mixed, {stat['OCR (scanned pages)']} OCR only). Each rests on one scanned page, so it prints only in the admin edition; "
    f"the public edition says it is held there. {Gt('ocr')}"]
rec += ['', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; release {d_['release']}; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")

FT = [('F01', 'Drug citations graded actual harm or worse (G to L)'), ('F02', 'Chemical-restraint and psychotropic citations graded "no actual harm"'),
      ('F03', 'Hospitals cited under the federal drug rules'), ('F04', 'Prescribers with an owner or control role who also received drug-company payments'),
      ('F05', 'Prescribers with an owner or control role at a facility with a drug citation'), ('F07', "DOH's anabolic-stimulant class, quarter by quarter"),
      ('F08', 'Medicaid controlled-drug NDC-quarters with no PMP record')]
fx = {f['finding_id']: f for f in b.findings}
KN = {'documented_anomaly': 'Documented anomaly', 'documented_contradiction': 'Record contradicts a stated rule'}
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Source (the finding row, {D('raw_manifest')} for inputs) |", '|---|---|---|---|---|']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"| {title} | {f0(f['count'])} {f['count_unit']} | {f['status']} | {', '.join(KN[x] for x in f['kinds'])} | {F(k)} |")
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
for k, title in FT[:2]:
    fin += finding_head(k, title)
    rows_ = [(c, rid, fl) for c, xs in sorted(NH.items()) for rid, fl in xs if rid in set(fx[FID[k]]['record_ids'])]
    fin += ['', '### The homes, in CCN order', '', '| CCN | Home (as CMS lists it) | City | Survey date | Tag | CMS grade letter | Words | Record |', '|---|---|---|---|---|---|---|---|']
    for c, rid, fl in rows_:
        w = 'held (no copy)' if fl['Read Status'].startswith('held') else ('OCR, admin edition' if fl['Read Status'].startswith(('OCR', 'mixed')) else 'printed in the appendix')
        fin.append(f"| {c} | {fl['Facility Name']} | {fl['City']} | {fl['Survey Date']} | {fl['Deficiency Tag']} | {fl['CMS Scope Severity']} | {w} | [R:{S(rid)}] |")
fin += finding_head('F03', FT[2][1])
fin += ['', '### The hospitals, in CCN order', '', '| CCN | Hospital (as QCOR lists it) | Type | City | Citations | Psychiatric-hospital citations | Records |', '|---|---|---|---|---|---|---|']
for c, xs in sorted(HO.items()):
    fl = xs[0][1]
    fin.append(f"| {c} | {fl['Facility Name']} | {fl['Hospital Subtype']} | {fl['City']} | {len(xs)} | {sum(1 for _, x in xs if x['Hospital Subtype'] == 'Psychiatric')} | {rtok([r for r, _ in xs], 2)} |")
for k, ids in (('F04', f04_n), ('F05', f05_n)):
    fin += finding_head(k, FT[3 if k == 'F04' else 4][1])
    fin += ['', '### The prescribers, in NPI order, with their own numbers beside the WA median for their specialty', '',
            f"_Roles are grouped by facility, each facility once. The date each role began, and every role in full, are in the readable view's Appendix C and in the owner-role records. {D('owners')}_", '']
    for npi in ids:
        name, pay_, vals = pres_line(npi)
        xs = OWN[npi] if k == 'F04' else [(rid, r) for rid, r in OWN[npi] if r['facility_ccn'] in cited]
        rs = roles_by_facility([r for _, r in xs], with_state=True)
        cit = ''
        if k == 'F05':
            ccns = sorted({r['facility_ccn'] for _, r in xs})
            cit = ' Drug citations there: ' + '; '.join(f"CCN {c}: {len(NH.get(c, [])) + len(HO.get(c, []))}" for c in ccns) + '.'
        fin.append(f"- {name} ({P_ROW[npi]['Prscrbr_Type']}, {P_ROW[npi]['Prscrbr_City']}, NPI {npi}): {rs}. {pay_}. {'; '.join(vals) or 'no measure value'}.{cit} [R:{S(PRES[npi])}] {rtok([r for r, _ in xs], 2)} {F(k)}")
fin += finding_head('F07', FT[5][1])
fin += ['', '### Anabolic Stimulant records by quarter', '', f"| Quarter | Records | Record {D('pmp_class')} |", '|---|---|---|']
for q in an:
    rr = [(rid, r) for rid, r in PQ[q] if r['drugclass'] == 'Anabolic Stimulant']
    if rr:
        fin.append(f"| {q} | {f0(sum(n(r['records']) for _, r in rr))} | {rtok([x for x, _ in rr], 2)} |")
fin += finding_head('F08', FT[6][1])
fin += ['', '### The NDC-quarters, in NDC and quarter order', '', f"| NDC | Quarter | Product (as Medicaid lists it) | FDA substance | FDA schedule | Medicaid prescriptions | Records {D('sdud_ndc')} |", '|---|---|---|---|---|---|---|']
for (ndc, q), xs in sorted(MQ.items()):
    r = xs[0][1]
    fin.append(f"| {ndc} | {q} | {r['Product Name'].strip()} | {r['fda_substance_name']} | {r['fda_dea_schedule']} | {f0(sum(int(Decimal(x['Number of Prescriptions'])) for _, x in xs))} | {rtok([x for x, _ in xs], 2)} |")

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for g in b.gaps:
    gap.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {g['blocks']}. Usually from: {g['where_it_usually_comes_from']}." + (f" Flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
gap += ['', '## Conflicts between documents', '', f"- None recorded: this bundle sets records side by side and records no conflict between two documents. {D('raw_manifest')}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every record names its source file by doc_id; each source file is listed with its sha256 in report 01, and the lane's raw inputs are fingerprinted in {D('raw_manifest')}",
      f"- Each release folder carries its own README, answer key, grade and SHA256SUMS; the method for the prescriber and payment files is in {D('readme_industry-payments')}",
      f"- The owner-role links (owner PAC ID to NPI) and why names alone are never used are in {D('readme_owner-id-bridge')}",
      f"- How the inspectors' words were read, and why some are held, is in {D('readme_nursing-homes')}",
      f"- The hospital drug provisions and the name screen are in {D('readme_hospitals')}",
      f"- The Medicaid totals and FDA drug classes are in {D('readme_medicaid-sdud')}",
      f"- The PMP pull, its exclusions and what was found as published are in {D('readme_wa-pmp')}",
      '', '## Each finding and its records', '']
for k, title in FT:
    f = fx[FID[k]]
    pk.append(f"- {title}: {f0(f['count'])} {f['count_unit']}, {len(f['record_ids'])} records. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec, 'report/02-findings.md': fin,
           'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {'supersedes': SUPERSEDES, 'key': 'WA_PHARMACY_BUNDLE_KEY_v0.2.json',
                             'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (here: nursing-home passages read wholly or partly by OCR, reason ocr_only). Alexander, 2026-12-19 09:21 UTC."},
              extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (pharmacy lane)'
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
