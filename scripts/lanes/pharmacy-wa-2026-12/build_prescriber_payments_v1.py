#!/usr/bin/env python3
"""Pharmacy lane, industry payments v1: CMS Open Payments program year 2024, joined by NPI only to the named WA
Part D prescribers, beside each prescriber's Part D rates from prescriber lane v3.

Written after PRESCRIBER_PAYMENTS_KEY_v0.1 was committed (atlas 2c1bab3), on Alexander's direction of 2026-12-18
19:41 UTC (a prescriber who is not an owner "can still be taking big pharma money") and step 4 of the plan he gave
the go on at 19:49 UTC.

Open Payments is CMS's public record of payments and other transfers of value from drug and device makers (and
group purchasing organizations) to physicians, non-physician practitioners and teaching hospitals. The lane:
  - joins by NPI only (Covered_Recipient_NPI, Principal_Investigator_1..5_NPI, Physician_NPI); names never join;
  - names prescribers only from Part D, and carries no recipient address, no free-text context column, and no
    patient or beneficiary column;
  - writes 0 records and blank money for a prescriber with no published record (payments under CMS's reporting
    threshold are not published, so a missing record is not proof that no money changed hands);
  - puts official numbers side by side: no rank, no median of payments, no difference or ratio, no flag word.
Usage: python3 -I build_prescriber_payments_v1.py <key_v0.1> <partd_by_provider.csv> <PGYR2024_P06302026_06032026.zip>
                                                  <v3_rates.csv> <reference_dir> <out_dir>
"""
import csv, hashlib, io, json, os, re, shutil, sys, zipfile
from collections import defaultdict
from decimal import Decimal

KEY, PD, OPZ, V3, REF, OUT = sys.argv[1:7]
K = json.load(open(KEY))
E = K['expected']
STEM = 'PGYR2024_P06302026_06032026'
csv.field_size_limit(1 << 30)
os.makedirs(OUT, exist_ok=True)
ZERO, CENT = Decimal(0), Decimal('0.01')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def usd(s):
    return Decimal(s) if s.strip() else ZERO


def cents(d):
    return str(d.quantize(CENT))


def records(member):
    """Yield (header, row) pairs from one CSV inside the Open Payments zip, as dicts keyed by CMS column name."""
    with zipfile.ZipFile(OPZ) as z, z.open(member) as raw:
        rd = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        for row in rd:
            if None in row or any(v is None for v in row.values()):
                raise SystemExit(f'{member}: a row does not have the header width')
            yield row


def write(name, cols, rows):
    with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


# 1. The population: WA individuals in Part D by Provider, 2024 (names only from here)
PD_COLS = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City']
with open(PD, encoding='utf-8-sig', newline='') as fh:
    who = {r['Prscrbr_NPI']: [r[c] for c in PD_COLS] for r in csv.DictReader(fh)
           if r['Prscrbr_Ent_Cd'] == 'I' and r['Prscrbr_State_Abrvtn'] == 'WA'}

# 2. Prescriber lane v3's rate columns, carried by NPI
with open(V3, encoding='utf-8', newline='') as fh:
    rd = csv.reader(fh)
    v3_head = next(rd)
    v3 = {r[0]: r for r in rd}
RATE_COLS = v3_head[len(PD_COLS):]
assert v3_head[:len(PD_COLS)] == PD_COLS, 'v3 rates file layout changed'

# 3. General payments
PRODUCT = ['Covered_or_Noncovered_Indicator', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply',
           'Product_Category_or_Therapeutic_Area', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply',
           'Associated_Drug_or_Biological_NDC', 'Associated_Device_or_Medical_Supply_PDI']
GEN_COLS = (['Covered_Recipient_NPI', 'Record_ID', 'Change_Type', 'Covered_Recipient_Type',
             'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID',
             'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name',
             'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name',
             'Total_Amount_of_Payment_USDollars', 'Date_of_Payment', 'Number_of_Payments_Included_in_Total_Amount',
             'Form_of_Payment_or_Transfer_of_Value', 'Nature_of_Payment_or_Transfer_of_Value',
             'City_of_Travel', 'State_of_Travel', 'Country_of_Travel', 'Physician_Ownership_Indicator',
             'Third_Party_Payment_Recipient_Indicator',
             'Name_of_Third_Party_Entity_Receiving_Payment_or_Transfer_of_Value', 'Charity_Indicator',
             'Third_Party_Equals_Covered_Recipient_Indicator', 'Dispute_Status_for_Publication',
             'Related_Product_Indicator']
            + [f'{c}_{k}' for k in range(1, 6) for c in PRODUCT] + ['Program_Year', 'Payment_Publication_Date'])
gen_rows, tally = [], defaultdict(int)
nature = defaultdict(lambda: [0, ZERO])
kinds = {'recipient_type': defaultdict(int), 'change_type': defaultdict(int), 'third_party': defaultdict(int)}
not_linked_npis = set()
third_party_individual_names = 0
for r in records(f'OP_DTL_GNRL_{STEM}.csv'):
    tally['general_rows_in_file'] += 1
    npi = r['Covered_Recipient_NPI'].strip()
    if npi not in who:
        if r['Recipient_State'] == 'WA' and r['Covered_Recipient_Type'] in (
                'Covered Recipient Physician', 'Covered Recipient Non-Physician Practitioner'):
            tally['wa_address_not_linked_rows'] += 1
            if npi:
                not_linked_npis.add(npi)
            else:
                tally['wa_address_not_linked_rows_blank_npi'] += 1
        continue
    if r['Third_Party_Payment_Recipient_Indicator'] == 'Individual' and \
            r['Name_of_Third_Party_Entity_Receiving_Payment_or_Transfer_of_Value'].strip():
        third_party_individual_names += 1
    if r['Dispute_Status_for_Publication'] == 'Yes':
        tally['general_rows_disputed'] += 1
    if r['Recipient_State'] != 'WA':
        tally['general_rows_address_outside_wa'] += 1
    kinds['recipient_type'][r['Covered_Recipient_Type']] += 1
    kinds['change_type'][r['Change_Type']] += 1
    kinds['third_party'][r['Third_Party_Payment_Recipient_Indicator']] += 1
    n = nature[r['Nature_of_Payment_or_Transfer_of_Value']]
    n[0] += 1
    n[1] += usd(r['Total_Amount_of_Payment_USDollars'])
    gen_rows.append([npi if c == 'Covered_Recipient_NPI' else r[c] for c in GEN_COLS])
tally['wa_address_not_linked_npis'] = len(not_linked_npis)
gen_rows.sort(key=lambda x: (x[0], int(x[1])))
write('wa-prescriber-general-payments-2024.csv', GEN_COLS, gen_rows)

# 4. Research payments: one row per record and prescriber role
RES_COLS = (['Prscrbr_NPI', 'role', 'Record_ID', 'Change_Type', 'Covered_Recipient_Type', 'Covered_Recipient_NPI',
             'Noncovered_Recipient_Entity_Name', 'Teaching_Hospital_CCN', 'Teaching_Hospital_Name',
             'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID',
             'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name',
             'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name',
             'Total_Amount_of_Payment_USDollars', 'Date_of_Payment', 'Form_of_Payment_or_Transfer_of_Value']
            + [f'Expenditure_Category{k}' for k in range(1, 7)]
            + ['Preclinical_Research_Indicator', 'Name_of_Study', 'ClinicalTrials_Gov_Identifier',
               'Research_Information_Link', 'Dispute_Status_for_Publication', 'Related_Product_Indicator']
            + [f'{c}_{k}' for k in range(1, 6) for c in PRODUCT] + ['Program_Year', 'Payment_Publication_Date'])
res_rows = []
for r in records(f'OP_DTL_RSRCH_{STEM}.csv'):
    tally['research_rows_in_file'] += 1
    roles = []
    rec = r['Covered_Recipient_NPI'].strip()
    if rec in who:
        roles.append((rec, 'covered_recipient'))
    seen = set()
    for k in range(1, 6):
        pi = r[f'Principal_Investigator_{k}_NPI'].strip()
        if pi in who and pi not in seen:
            seen.add(pi)
            roles.append((pi, f'principal_investigator_{k}'))
    for npi, role in roles:
        res_rows.append([npi, role] + [r[c] for c in RES_COLS[2:]])
res_rows.sort(key=lambda x: (x[0], int(x[2]), x[1]))
write('wa-prescriber-research-payments-2024.csv', RES_COLS, res_rows)

# 5. Ownership and investment interests
OWN_COLS = ['Physician_NPI', 'Record_ID', 'Change_Type', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID',
            'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name',
            'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name', 'Total_Amount_Invested_USDollars',
            'Value_of_Interest', 'Terms_of_Interest', 'Interest_Held_by_Physician_or_an_Immediate_Family_Member',
            'Dispute_Status_for_Publication', 'Program_Year', 'Payment_Publication_Date']
own_rows = []
for r in records(f'OP_DTL_OWNRSHP_{STEM}.csv'):
    tally['ownership_rows_in_file'] += 1
    npi = r['Physician_NPI'].strip()
    if npi in who:
        own_rows.append([npi] + [r[c] for c in OWN_COLS[1:]])
own_rows.sort(key=lambda x: (x[0], int(x[1])))
write('wa-prescriber-ownership-interests-2024.csv', OWN_COLS, own_rows)

# Removed or deleted since the last publication: Record_ID only, no NPI, so counted and never linked
removed = defaultdict(int)
for r in records(f'OP_REMOVED_DELETED_{STEM}.csv'):
    removed[f"{r['Change_Type']}|{r['Payment_Type']}"] += 1

# 6. One row per prescriber, beside the v3 rates
gi = {c: i for i, c in enumerate(GEN_COLS)}
ri = {c: i for i, c in enumerate(RES_COLS)}
oi = {c: i for i, c in enumerate(OWN_COLS)}
per = defaultdict(lambda: {'g': 0, 'g_usd': ZERO, 'co': set(), 'drug': 0, 'r': 0, 'r_usd': ZERO, 'pi': 0,
                           'o': 0, 'o_inv': ZERO, 'o_val': ZERO})
for x in gen_rows:
    p = per[x[0]]
    p['g'] += 1
    p['g_usd'] += usd(x[gi['Total_Amount_of_Payment_USDollars']])
    p['co'].add(x[gi['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID']])
    if any(x[gi[f'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_{k}']] in ('Drug', 'Biological')
           for k in range(1, 6)):
        p['drug'] += 1
for x in res_rows:
    p = per[x[0]]
    if x[1] == 'covered_recipient':
        p['r'] += 1
        p['r_usd'] += usd(x[ri['Total_Amount_of_Payment_USDollars']])
    else:
        p['pi'] += 1
for x in own_rows:
    p = per[x[0]]
    p['o'] += 1
    p['o_inv'] += usd(x[oi['Total_Amount_Invested_USDollars']])
    p['o_val'] += usd(x[oi['Value_of_Interest']])

SUM_COLS = (PD_COLS + ['general_payment_records', 'general_payment_total_usd', 'general_paying_companies',
                       'general_records_naming_a_drug_or_biological', 'research_records_as_recipient',
                       'research_total_usd_as_recipient', 'research_records_named_as_investigator',
                       'ownership_records', 'ownership_total_invested_usd', 'ownership_value_of_interest_usd']
            + RATE_COLS)
summary = []
for npi in sorted(who):
    p = per.get(npi)
    g = p['g'] if p else 0
    r_ = p['r'] if p else 0
    o = p['o'] if p else 0
    summary.append(who[npi] + [
        str(g), cents(p['g_usd']) if g else '', str(len(p['co'])) if g else '', str(p['drug']) if g else '',
        str(r_), cents(p['r_usd']) if r_ else '', str(p['pi'] if p else 0),
        str(o), cents(p['o_inv']) if o else '', cents(p['o_val']) if o else ''] + v3[npi][len(PD_COLS):])
write('wa-prescriber-industry-payments-2024.csv', SUM_COLS, summary)

# 7. Grade against the key and check the traps
g_npis = {x[0] for x in gen_rows}
g_total = sum((usd(x[gi['Total_Amount_of_Payment_USDollars']]) for x in gen_rows), ZERO)
spot = {n: {'general_payment_records': per[n]['g'], 'general_payment_total_usd': cents(per[n]['g_usd'])}
        for n in E['G10_spot_prescribers'] if n in per}
res_rec = [x for x in res_rows if x[1] == 'covered_recipient']
res_pi = [x for x in res_rows if x[1] != 'covered_recipient']
held = defaultdict(int)
for x in own_rows:
    held[x[oi['Interest_Held_by_Physician_or_an_Immediate_Family_Member']]] += 1
grade = {
    'P01_population_rows': len(summary) == E['P01_population_rows'],
    'G01_general_file_rows_and_wrong_width': [tally['general_rows_in_file'], 0] == E['G01_general_file_rows_and_wrong_width'],
    'G02_linked_rows_prescribers_without': [len(gen_rows), len(g_npis), len(who) - len(g_npis)] == E['G02_linked_rows_prescribers_without'],
    'G03_linked_total_usd': cents(g_total) == E['G03_linked_total_usd']
                            and cents(sum((per[n]['g_usd'] for n in g_npis), ZERO)) == E['G03_linked_total_usd'],
    'G04_paying_companies': len({x[gi['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID']] for x in gen_rows}) == E['G04_paying_companies'],
    'G05_by_nature': {k: {'records': v[0], 'usd': cents(v[1])} for k, v in nature.items()} == E['G05_by_nature'],
    'G06_by_type_change_third_party': {k: dict(v) for k, v in kinds.items()} == E['G06_by_type_change_third_party'],
    'G07_rows_naming_a_drug_or_biological': sum(int(s[SUM_COLS.index('general_records_naming_a_drug_or_biological')] or 0)
                                                for s in summary) == E['G07_rows_naming_a_drug_or_biological'],
    'G08_rows_disputed_and_address_outside_wa': [tally['general_rows_disputed'], tally['general_rows_address_outside_wa']] == E['G08_rows_disputed_and_address_outside_wa'],
    'G09_not_linked_wa_address_rows_npis_blank': [tally['wa_address_not_linked_rows'], tally['wa_address_not_linked_npis'],
                                                  tally['wa_address_not_linked_rows_blank_npi']] == E['G09_not_linked_wa_address_rows_npis_blank'],
    'G10_spot_prescribers': spot == E['G10_spot_prescribers'],
    'R01_research': {
        'lane_rows': len(res_rows), 'rows_as_recipient': len(res_rec), 'prescribers_as_recipient': len({x[0] for x in res_rec}),
        'usd_as_recipient': cents(sum((usd(x[ri['Total_Amount_of_Payment_USDollars']]) for x in res_rec), ZERO)),
        'records_naming_investigator': len({x[2] for x in res_pi}), 'prescribers_named_as_investigator': len({x[0] for x in res_pi}),
        'file_rows_and_wrong_width': [tally['research_rows_in_file'], 0]} == E['R01_research'],
    'O01_ownership': {
        'rows': len(own_rows), 'prescribers': len({x[0] for x in own_rows}),
        'invested_usd': cents(sum((usd(x[oi['Total_Amount_Invested_USDollars']]) for x in own_rows), ZERO)),
        'value_of_interest_usd': cents(sum((usd(x[oi['Value_of_Interest']]) for x in own_rows), ZERO)),
        'interest_held_by': dict(held), 'file_rows_and_wrong_width': [tally['ownership_rows_in_file'], 0]} == E['O01_ownership'],
    'X01_removed_or_deleted_counted_not_linked': dict(removed) == E['X01_removed_or_deleted_counted_not_linked'],
    'V01_v3_rate_columns_equal_by_npi': set(v3) == set(who) and all(v3[n][:len(PD_COLS)] == who[n] for n in who),
}
ALL_COLS = SUM_COLS + GEN_COLS + RES_COLS + OWN_COLS
FLAG = re.compile(r'outlier|abnormal|excessive|overprescrib|\btop\b|high prescriber|suspicious|kickback|conflict|'
                  r'rank|percentile|median_payment|ratio|diff|times', re.I)
no_record = [s for s in summary if s[SUM_COLS.index('general_payment_records')] == '0']
traps = {
    'no rank, median of payments, difference or ratio column': not any(re.search(r'rank|percentile|ratio|diff|times', c, re.I)
                                                                     for c in SUM_COLS + GEN_COLS + RES_COLS + OWN_COLS)
                                                              and not any(c.startswith('wa_specialty_median') for c in SUM_COLS[:len(SUM_COLS) - len(RATE_COLS)]),
    'no flag or verdict word in any column name': not any(FLAG.search(c) for c in ALL_COLS if c not in RATE_COLS),
    'no row joined by name; names only from Part D': all(x[0] in who for x in gen_rows + res_rows + own_rows)
                                                     and all(s[:len(PD_COLS)] == who[s[0]] for s in summary),
    'no patient or beneficiary column': not any(re.search(r'bene|patient', c, re.I) for c in ALL_COLS if c not in RATE_COLS),
    'no recipient address or free-text context column': not any(re.search(r'Street_Address|Zip_Code|Contextual_Information|Context_of_Research', c)
                                                               for c in ALL_COLS),
    'no record means 0 records and blank money': all(s[SUM_COLS.index('general_payment_total_usd')] == ''
                                                     and s[SUM_COLS.index('general_paying_companies')] == '' for s in no_record),
    'third-party individual names stay blank': third_party_individual_names == 0,
    'files sorted as defined; summary one row per NPI': [s[0] for s in summary] == sorted(who)
                                                        and len({s[0] for s in summary}) == len(summary),
}
inputs = {os.path.basename(PD): sha(PD), os.path.basename(OPZ): sha(OPZ), os.path.basename(V3): sha(V3)}
result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'graded': grade,
          'passed': sum(grade.values()), 'of': len(grade), 'traps_checked': traps,
          'counts': {'general_linked_rows': len(gen_rows), 'general_linked_prescribers': len(g_npis),
                     'general_linked_total_usd': cents(g_total), 'research_lane_rows': len(res_rows),
                     'ownership_rows': len(own_rows), **{k: tally[k] for k in sorted(tally)}},
          'removed_or_deleted_counted_not_linked': dict(sorted(removed.items())),
          'inputs_sha256': inputs}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True)

# 8. tools and reference
os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
for src in (os.path.abspath(__file__), KEY, os.path.join(os.path.dirname(KEY), 'prescriber_payments_recount_v1.py')):
    shutil.copyfile(src, os.path.join(OUT, 'tools', os.path.basename(src)))
os.makedirs(os.path.join(OUT, 'reference'), exist_ok=True)
for f in sorted(os.listdir(REF)):
    shutil.copyfile(os.path.join(REF, f), os.path.join(OUT, 'reference', f))
print(json.dumps(result, indent=1, sort_keys=True))
if result['passed'] != result['of'] or not all(traps.values()):
    raise SystemExit('key or trap check failed')
