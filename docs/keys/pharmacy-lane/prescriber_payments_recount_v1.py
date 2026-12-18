#!/usr/bin/env python3
"""Independent recount for PRESCRIBER_PAYMENTS_KEY_v0.1 (CMS Open Payments, program year 2024, joined to the
named WA Part D prescribers by NPI only).

Written before the payments builder, on Alexander's direction of 2026-12-18 19:41 UTC: a prescriber who is not an
owner "can still be taking big pharma money", so every named WA prescriber's published drug and device company
payments sit beside their Part D record. This code is separate from the builder: it reads columns by position,
keeps money in exact decimals, and never writes a lane file.

Definitions fixed here, before any build:
  population   CMS Medicare Part D Prescribers - by Provider, data year 2024 (mup_dpr_ry26_p04_v20_dy24_npi.csv),
               rows with Prscrbr_Ent_Cd = I and Prscrbr_State_Abrvtn = WA (the same 33,339 as prescriber lane v3).
  source       CMS Open Payments program year 2024, publication of 2026-06-30 (PGYR2024_P06302026_06032026.zip):
               general payments, research payments, ownership and investment interests.
  join         NPI only. General and research: Covered_Recipient_NPI (CMS: the individual's NPI, never a group's).
               Research also: Principal_Investigator_1..5_NPI (named as investigator; the money is paid to the
               record's recipient, which may be an institution). Ownership: Physician_NPI. Names never join.
               A prescriber's Open Payments address may be outside WA; the NPI decides, not the address.
  money        Total_Amount_of_Payment_USDollars (general, research), Total_Amount_Invested_USDollars and
               Value_of_Interest (ownership), summed exactly as printed.
  drug rows    a general record names a drug when any Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_1..5
               is Drug or Biological.
  not linked   general records whose Recipient_State is WA, whose Covered_Recipient_Type is a physician or
               non-physician practitioner, and whose NPI is not in the population (no Part D record in WA, or blank).
               Counted only; never named by the lane.
Usage: python3 -I prescriber_payments_recount_v1.py <mup_dpr_ry26_p04_v20_dy24_npi.csv> <PGYR2024_P06302026_06032026.zip> <out.json>
"""
import csv, io, json, sys, zipfile
from collections import Counter, defaultdict
from decimal import Decimal

PARTD, ZIP, OUT = sys.argv[1:4]
STEM = 'PGYR2024_P06302026_06032026'
csv.field_size_limit(1 << 30)


def money(s):
    return Decimal(s) if s.strip() else Decimal(0)


def dollars(d):
    return str(d.quantize(Decimal('0.01')))


with open(PARTD, encoding='utf-8-sig', newline='') as fh:
    rd = csv.reader(fh)
    head = next(rd)
    p = {h: i for i, h in enumerate(head)}
    pop = {r[p['Prscrbr_NPI']] for r in rd if r[p['Prscrbr_Ent_Cd']] == 'I' and r[p['Prscrbr_State_Abrvtn']] == 'WA'}

z = zipfile.ZipFile(ZIP)


def rows(name):
    f = io.TextIOWrapper(z.open(name), encoding='utf-8', newline='')
    rd = csv.reader(f)
    h = next(rd)
    return {c: i for i, c in enumerate(h)}, len(h), rd


out = {'population': len(pop)}

# General payments
gx, gw, rd = rows(f'OP_DTL_GNRL_{STEM}.csv')
G = lambda r, c: r[gx[c]]
ind = [gx[f'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_{k}'] for k in range(1, 6)]
all_rows = bad = m_rows = drug_rows = dispute_yes = out_of_state = 0
m_usd = Decimal(0)
per_npi = defaultdict(lambda: [0, Decimal(0)])
companies = set()
by_type, by_change, by_third = Counter(), Counter(), Counter()
by_nature = defaultdict(lambda: [0, Decimal(0)])
nl_rows, nl_npis, nl_blank = 0, set(), 0
spot_ids = {}
for r in rd:
    all_rows += 1
    if len(r) != gw:
        bad += 1
        continue
    npi = G(r, 'Covered_Recipient_NPI').strip()
    if npi in pop:
        amt = money(G(r, 'Total_Amount_of_Payment_USDollars'))
        m_rows += 1
        m_usd += amt
        per_npi[npi][0] += 1
        per_npi[npi][1] += amt
        companies.add(G(r, 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID'))
        by_type[G(r, 'Covered_Recipient_Type')] += 1
        by_change[G(r, 'Change_Type')] += 1
        by_third[G(r, 'Third_Party_Payment_Recipient_Indicator')] += 1
        n = by_nature[G(r, 'Nature_of_Payment_or_Transfer_of_Value')]
        n[0] += 1
        n[1] += amt
        if G(r, 'Dispute_Status_for_Publication') == 'Yes':
            dispute_yes += 1
        if G(r, 'Recipient_State') != 'WA':
            out_of_state += 1
        if any(r[i] in ('Drug', 'Biological') for i in ind):
            drug_rows += 1
    elif G(r, 'Recipient_State') == 'WA' and G(r, 'Covered_Recipient_Type') in (
            'Covered Recipient Physician', 'Covered Recipient Non-Physician Practitioner'):
        nl_rows += 1
        if npi:
            nl_npis.add(npi)
        else:
            nl_blank += 1

npis_sorted = sorted(per_npi)
spot = {}
for pos in (0, len(npis_sorted) // 2, len(npis_sorted) - 1):
    n = npis_sorted[pos]
    spot[n] = {'general_payment_records': per_npi[n][0], 'general_payment_total_usd': dollars(per_npi[n][1])}
out['general'] = {
    'rows_in_file': all_rows, 'rows_wrong_width': bad,
    'linked_rows': m_rows, 'linked_prescribers': len(per_npi), 'prescribers_without_a_record': len(pop) - len(per_npi),
    'linked_total_usd': dollars(m_usd), 'paying_companies': len(companies),
    'linked_rows_naming_a_drug_or_biological': drug_rows, 'linked_rows_disputed': dispute_yes,
    'linked_rows_address_outside_wa': out_of_state,
    'by_recipient_type': dict(sorted(by_type.items())), 'by_change_type': dict(sorted(by_change.items())),
    'by_third_party_indicator': dict(sorted(by_third.items())),
    'by_nature': {k: {'records': v[0], 'usd': dollars(v[1])} for k, v in sorted(by_nature.items())},
    'wa_address_not_linked_rows': nl_rows, 'wa_address_not_linked_npis': len(nl_npis),
    'wa_address_not_linked_rows_blank_npi': nl_blank,
    'spot_prescribers': spot,
}

# Research payments
rx, rw, rd = rows(f'OP_DTL_RSRCH_{STEM}.csv')
R = lambda r, c: r[rx[c]]
pis = [rx[f'Principal_Investigator_{k}_NPI'] for k in range(1, 6)]
r_all = r_bad = rec_rows = pi_rows = pairs = 0
rec_usd = Decimal(0)
rec_npis, pi_npis = set(), set()
for r in rd:
    r_all += 1
    if len(r) != rw:
        r_bad += 1
        continue
    npi = R(r, 'Covered_Recipient_NPI').strip()
    if npi in pop:
        rec_rows += 1
        rec_usd += money(R(r, 'Total_Amount_of_Payment_USDollars'))
        rec_npis.add(npi)
        pairs += 1
    named = {r[i].strip() for i in pis} & pop
    if named:
        pi_rows += 1
        pi_npis |= named
        pairs += len(named)
out['research'] = {'rows_in_file': r_all, 'rows_wrong_width': r_bad,
                   'rows_with_prescriber_as_recipient': rec_rows, 'prescribers_as_recipient': len(rec_npis),
                   'total_usd_as_recipient': dollars(rec_usd),
                   'rows_naming_prescriber_as_investigator': pi_rows, 'prescribers_named_as_investigator': len(pi_npis),
                   'lane_rows_record_prescriber_role': pairs}

# Ownership and investment interests
ox, ow, rd = rows(f'OP_DTL_OWNRSHP_{STEM}.csv')
O = lambda r, c: r[ox[c]]
o_all = o_bad = o_rows = 0
o_inv = o_val = Decimal(0)
o_npis, held = set(), Counter()
for r in rd:
    o_all += 1
    if len(r) != ow:
        o_bad += 1
        continue
    npi = O(r, 'Physician_NPI').strip()
    if npi in pop:
        o_rows += 1
        o_npis.add(npi)
        o_inv += money(O(r, 'Total_Amount_Invested_USDollars'))
        o_val += money(O(r, 'Value_of_Interest'))
        held[O(r, 'Interest_Held_by_Physician_or_an_Immediate_Family_Member')] += 1
out['ownership'] = {'rows_in_file': o_all, 'rows_wrong_width': o_bad, 'linked_rows': o_rows,
                    'linked_prescribers': len(o_npis), 'total_invested_usd': dollars(o_inv),
                    'value_of_interest_usd': dollars(o_val), 'interest_held_by': dict(sorted(held.items()))}

# Removed and deleted records (Record_ID only, no NPI: counted, never linked)
dx, dw, rd = rows(f'OP_REMOVED_DELETED_{STEM}.csv')
out['removed_or_deleted'] = dict(sorted(Counter(f"{r[dx['Change_Type']]}|{r[dx['Payment_Type']]}"
                                                for r in rd).items()))

json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
