#!/usr/bin/env python3
"""Recount for the WA pharmacy-lane sealed bundle key v0.1.

Separate code from the bundle builder: it reads the published lane release files directly and prints the
values the key expects. It does not import the builder or the shared bundle core.

Usage: python3 -I pharmacy_bundle_recount_v1.py <pharmacy-lane dir> > recount.json
"""
import csv, collections, hashlib, json, os, sys
from decimal import Decimal

L = sys.argv[1]
P = lambda *a: os.path.join(L, *a)
PIN = {
    'payments': ('wa-2026-12-v1/industry-payments/wa-prescriber-industry-payments-2024.csv', 'f42280c40b2634f47c99d9ef2fccd00f059123e2299f5824c4aab462f0540918'),
    'general': ('wa-2026-12-v1/industry-payments/wa-prescriber-general-payments-2024.csv', 'bb65b6c720d7dd85178a015f6a268bf5e212b78d8c0714bed4f2d54d3c47c0ec'),
    'owners': ('wa-2026-12-v1/owner-id-bridge/wa-prescriber-owner-roles-official-id.csv', '776e984b0f6165050991816f97420219f742528979d7cd92067fde8dda36c210'),
    'nh': ('wa-2026-12-v2/nursing-homes/wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl', '4a61e81cc94f72badaaf30f075d5bbf77c519b72afaa26ed4266735ea8c71213'),
    'hosp': ('wa-2026-12-v1/hospitals/wa-hospital-drug-citations.csv', 'c49828bd0c3b66327e4f3e26725cad4f3d33ac127308cf7e14beb75b894196d4'),
    'sdud_totals': ('wa-2026-12-v1/medicaid-sdud/medicaid-sdud-2024-state-totals.csv', 'cfced68fd2b3931a59b3896c6fc1a812d313b9bc8e62a7e0b7793eff72c76913'),
    'sdud_ndc': ('wa-2026-12-v1/medicaid-sdud/wa-medicaid-sdud-2024-by-ndc.csv', '5e7f0d8d4c84906531d2e5be7a798306112b14ad3b8ddfa7cda0bc311c402599'),
    'pmp_class': ('wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv', '1aa359f0b77c99c841723adb4bc282bfae519f004cce7654e3c2804a5f8c691a'),
    'pmp_ndc': ('wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-ndc-quarter.csv', '2fb95e376a14993827f4ed399d315dca1f7d3d3705186d5ff1ab281156902b12'),
}
for k, (p, h) in PIN.items():
    got = hashlib.sha256(open(P(p), 'rb').read()).hexdigest()
    if got != h:
        sys.exit(f'pin mismatch {k}: {got}')

rows = lambda k: list(csv.DictReader(open(P(PIN[k][0]), encoding='utf-8', newline='')))
out = {}

# prescribers and payments
pay = rows('payments')
n = lambda v: int(v) if v not in ('', None) else 0
d = lambda v: Decimal(v) if v not in ('', None) else Decimal(0)
paid = [r for r in pay if n(r['general_payment_records']) > 0]
gen = rows('general')
out['T01_prescribers'] = len({r['Prscrbr_NPI'] for r in pay})
out['T02_general_payments_records_prescribers_usd_companies'] = [
    len(gen), len({r['Covered_Recipient_NPI'] for r in gen}), str(sum(d(r['Total_Amount_of_Payment_USDollars']) for r in gen)),
    len({r['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID'] for r in gen})]
out['T02b_per_prescriber_file_agrees'] = [len(paid), sum(n(r['general_payment_records']) for r in paid), str(sum(d(r['general_payment_total_usd']) for r in paid))]
measures = ['opioid_prescribing_rate_cms', 'opioid_claims_per_opioid_patient', 'antipsychotic_ge65_claims_per_patient']
out['T03_prescribers_with_a_value_by_measure'] = {m: sum(1 for r in pay if r[m] != '') for m in measures}

# owner roles
own = rows('owners')
out['T04_owner_roles_prescribers_facilities'] = [len(own), len({r['prescriber_npi'] for r in own}), len({r['facility_ccn'] for r in own})]
out['T04b_owner_roles_by_file'] = dict(sorted(collections.Counter(r['owner_file'] for r in own).items()))

# nursing homes
nh = [json.loads(l) for l in open(P(PIN['nh'][0]), encoding='utf-8')]
GL = set('GHIJKL')
out['T05_nh_citations_homes'] = [len(nh), len({r['ccn'] for r in nh})]
out['T05b_nh_by_tag_citations_homes'] = {t: [sum(1 for r in nh if r['tag'] == t), len({r['ccn'] for r in nh if r['tag'] == t})] for t in sorted({r['tag'] for r in nh})}
out['T05c_nh_by_read_status'] = dict(sorted(collections.Counter(
    ('held' if r['status'].startswith('held') else r['status']) for r in nh).items()))
nh_gl = [r for r in nh if r['cms_scope_severity'] in GL]
out['T05d_nh_harm_level_citations_homes'] = [len(nh_gl), len({r['ccn'] for r in nh_gl})]

# hospitals
hosp = rows('hosp')
out['T06_hosp_citations_hospitals_surveys'] = [len(hosp), len({r['ccn'] for r in hosp}), len({r['survey_event_id'] for r in hosp})]
ps = [r for r in hosp if r['hospital_subtype'] == 'Psychiatric']
out['T06b_psych_citations_hospitals'] = [len(ps), len({r['ccn'] for r in ps})]
out['T06c_statements_published_held'] = [sum(1 for r in hosp if r['status'] == 'published'), sum(1 for r in hosp if r['status'] != 'published')]

# Medicaid (state totals file, WA, all drugs)
tot = [r for r in rows('sdud_totals') if r['state'] == 'WA' and r['drug_group'] == 'all_drugs' and r['utilization_type'] in ('FFSU', 'MCOU') and r['quarter'] in ('1', '2', '3', '4')]
out['T07_wa_medicaid_prescriptions_usd'] = [sum(n(r['prescriptions']) for r in tot), str(sum(d(r['total_amount_reimbursed']) for r in tot))]

# PMP
pc = rows('pmp_class')
quarters = sorted({r['yearqtr'] for r in pc})
out['T08_pmp_records_quarters_first_last'] = [sum(n(r['records']) for r in pc), len(quarters), quarters[0], quarters[-1]]

# findings ----------------------------------------------------------------
F = {}
F['F01_nh_harm_level_drug_citation'] = sorted({r['ccn'] for r in nh_gl})
F['F02_nh_psychotropic_no_actual_harm'] = sorted({r['ccn'] for r in nh if r['tag'] in ('F605', 'F758') and r['cms_scope_severity'] in set('ABCDEF')})
out['F02b_citations'] = sum(1 for r in nh if r['tag'] in ('F605', 'F758') and r['cms_scope_severity'] in set('ABCDEF'))
out['F02c_psychotropic_citations_all_grades'] = sum(1 for r in nh if r['tag'] in ('F605', 'F758'))
F['F03_hospitals_with_drug_citation'] = sorted({r['ccn'] for r in hosp})
onpi = {r['prescriber_npi'] for r in own}
paid_npi = {r['Prscrbr_NPI'] for r in paid}
F['F04_owner_prescribers_with_general_payments'] = sorted(onpi & paid_npi)
out['F04b_their_records_usd'] = [sum(n(r['general_payment_records']) for r in paid if r['Prscrbr_NPI'] in onpi),
                                 str(sum(d(r['general_payment_total_usd']) for r in paid if r['Prscrbr_NPI'] in onpi))]
cited = {r['ccn'] for r in nh} | {r['ccn'] for r in hosp}
oc = [r for r in own if r['facility_ccn'] in cited]
F['F05_owner_prescribers_at_cited_facility'] = sorted({r['prescriber_npi'] for r in oc})
out['F05b_roles_facilities'] = [len(oc), len({r['facility_ccn'] for r in oc})]
out['S01_prescribers_in_F04_and_F05'] = sorted(set(F['F04_owner_prescribers_with_general_payments']) & set(F['F05_owner_prescribers_at_cited_facility']))
expect_q = [f'{y}Q{q}' for y in range(2012, 2027) for q in range(1, 5) if (y, q) <= (2026, 2)]
F['F06_pmp_quarter_absent'] = [q for q in expect_q if q not in set(quarters)]
an = [r for r in pc if r['drugclass'] == 'Anabolic Stimulant']
anq = collections.Counter()
for r in an:
    anq[r['yearqtr']] += n(r['records'])
F['F07_pmp_anabolic_stimulant_quarters'] = sorted(anq)
out['F07b_anabolic_by_year'] = {y: sum(v for q, v in anq.items() if q.startswith(y)) for y in sorted({q[:4] for q in anq})}
out['F07c_2026Q1_2026Q2'] = [anq.get('2026Q1', 0), anq.get('2026Q2', 0)]

# Medicaid NDC-quarters with an unsuppressed count, FDA schedule CII-CV, and no human PMP record that quarter
pn = {(r['ndc'], r['yearqtr']) for r in csv.DictReader(open(P(PIN['pmp_ndc'][0]), encoding='utf-8', newline=''))}
mq = collections.defaultdict(int)
for r in csv.DictReader(open(P(PIN['sdud_ndc'][0]), encoding='utf-8', newline='')):
    if r['Suppression Used'] == 'false' and r['Number of Prescriptions'] != '' and r['fda_dea_schedule'] in ('CII', 'CIII', 'CIV', 'CV'):
        mq[(r['NDC'], f"{r['Year']}Q{r['Quarter']}")] += int(Decimal(r['Number of Prescriptions']))
miss = {k: v for k, v in mq.items() if k not in pn}
F['F08_medicaid_controlled_no_pmp_record'] = sorted(f'{a}|{b}' for a, b in miss)
out['F08b_of_ndc_quarters_prescriptions'] = [len(mq), sum(miss.values())]
out['findings'] = {k: {'count': len(v), 'entities': v} for k, v in F.items()}
print(json.dumps(out, indent=1, sort_keys=True))
