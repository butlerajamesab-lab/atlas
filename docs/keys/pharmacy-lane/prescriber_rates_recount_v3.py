#!/usr/bin/env python3
"""Independent recount for PRESCRIBER_LANE_KEY_v0.3 (prescriber rates beside the WA specialty median).

Written before the v3 builder, on Alexander's direction of 2026-12-18 19:41 UTC: a prescriber whose rate
per patient is far from the usual one "shouldn't be unknown", owner or not. This code is separate from the
builder (it reads columns by position and does all arithmetic in exact fractions) so the key is not the
builder grading itself.

Definitions fixed here, before any build:
  population   CMS Medicare Part D Prescribers - by Provider, data year 2024 (mup_dpr_ry26_p04_v20_dy24_npi.csv),
               rows with Prscrbr_Ent_Cd = I and Prscrbr_State_Abrvtn = WA. Specialty = Prscrbr_Type as CMS prints it.
  M1           Opioid_Prscrbr_Rate exactly as CMS prints it (opioid claims / all claims x 100, CMS's own column).
               Blank when CMS blanks it.
  M2           Opioid_Tot_Clms / Opioid_Tot_Benes, only when the claims are above zero and the patient count is
               printed and above zero; otherwise blank. CMS blanks patient counts from 1 to 10.
  M3           Antpsyct_GE65_Tot_Clms / Antpsyct_GE65_Tot_Benes (antipsychotics, patients 65 and over: the only
               antipsychotic measure CMS publishes per prescriber), same rule as M2.
  median       over the WA prescribers of one specialty that have a value for that measure (M1 includes zero
               rates), exact; an even count takes the mean of the two middle values. Shown only when 11 or more
               prescribers have a value (the same line CMS uses for its own counts); otherwise blank.
  rounding     M2, M3 and every median: exact value, then 2 decimal places, half up. M1 is copied as printed.
Usage: python3 -I prescriber_rates_recount_v3.py <mup_dpr_ry26_p04_v20_dy24_npi.csv> <out.json>
"""
import csv, json, sys
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

SRC, OUT = sys.argv[1:3]
MIN_N = 11


def frac(s):
    return Fraction(Decimal(s))


def two(fr):
    return str((Decimal(fr.numerator) / Decimal(fr.denominator)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)) \
        if fr.denominator != 1 else str(Decimal(fr.numerator).quantize(Decimal('0.01')))


def median(vals):
    v = sorted(vals)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


with open(SRC, encoding='utf-8-sig', newline='') as fh:
    rd = csv.reader(fh)
    head = next(rd)
    ix = {h: i for i, h in enumerate(head)}
    rows = [r for r in rd if r[ix['Prscrbr_Ent_Cd']] == 'I' and r[ix['Prscrbr_State_Abrvtn']] == 'WA']

g = lambda r, c: r[ix[c]]
per = {'M1': {}, 'M2': {}, 'M3': {}}
counts = {'population': len(rows), 'M1_shown': 0, 'M1_blank': 0, 'M2_value': 0, 'M2_claims_above_zero': 0,
          'M2_patients_blanked': 0, 'M3_value': 0, 'M3_claims_above_zero': 0, 'M3_patients_blanked': 0}
spec_of = {}
for r in rows:
    npi = g(r, 'Prscrbr_NPI')
    spec_of[npi] = g(r, 'Prscrbr_Type')
    m1 = g(r, 'Opioid_Prscrbr_Rate')
    if m1 == '':
        counts['M1_blank'] += 1
    else:
        counts['M1_shown'] += 1
        per['M1'][npi] = frac(m1)
    for key, c, b in (('M2', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes'), ('M3', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Tot_Benes')):
        cl, be = g(r, c), g(r, b)
        if cl != '' and frac(cl) > 0:
            counts[key + '_claims_above_zero'] += 1
            if be == '':
                counts[key + '_patients_blanked'] += 1
            elif frac(be) > 0:
                counts[key + '_value'] += 1
                per[key][npi] = frac(cl) / frac(be)

assert len(spec_of) == len(rows), 'NPI repeated'
medians = {}
groups = {}
for key in ('M1', 'M2', 'M3'):
    by = {}
    for npi, v in per[key].items():
        by.setdefault(spec_of[npi], []).append(v)
    medians[key] = {s: {'n': len(v), 'median': two(median(v)) if len(v) >= MIN_N else ''} for s, v in sorted(by.items())}
    groups[key] = {'specialties_with_a_value': len(by),
                   'specialties_with_11_or_more': sum(1 for v in by.values() if len(v) >= MIN_N),
                   'prescribers_in_those_specialties': sum(len(v) for v in by.values() if len(v) >= MIN_N)}

spot = {}
for npi in sorted(spec_of)[:3] + sorted(per['M2'])[:2] + sorted(per['M3'])[:2]:
    spot[npi] = {'specialty': spec_of[npi],
                 'M1': next((g(r, 'Opioid_Prscrbr_Rate') for r in rows if g(r, 'Prscrbr_NPI') == npi), ''),
                 'M2': two(per['M2'][npi]) if npi in per['M2'] else '',
                 'M3': two(per['M3'][npi]) if npi in per['M3'] else ''}

json.dump({'source': SRC.split('/')[-1], 'counts': counts, 'specialties': len(set(spec_of.values())), 'groups': groups,
           'medians': medians, 'spot_rows': spot}, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({'counts': counts, 'groups': groups}, indent=1))
