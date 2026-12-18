#!/usr/bin/env python3
"""Prescriber lane v3 (shared pharmacy lane): each named WA prescriber's own opioid and antipsychotic rates,
beside the median for the same CMS specialty in WA.

Written after PRESCRIBER_LANE_KEY_v0.3 was committed (atlas ec46135), on Alexander's direction of 2026-12-18
19:41 UTC (a prescriber far from the usual rate per patient "shouldn't be unknown", owner or not) and his go
on the lane plan at 19:49 UTC.

What a row shows, for every WA individual in CMS "Medicare Part D Prescribers - by Provider", 2024:
  - opioid_prescribing_rate_cms: CMS's own Opioid_Prscrbr_Rate, copied as printed
  - opioid_claims_per_opioid_patient: Opioid_Tot_Clms / Opioid_Tot_Benes
  - antipsychotic_ge65_claims_per_patient: Antpsyct_GE65_Tot_Clms / Antpsyct_GE65_Tot_Benes
  - beside each: the WA median for the same Prscrbr_Type and how many prescribers it is drawn from
A blank in CMS stays blank. A median is printed only when 11 or more prescribers have a value. Two numbers
side by side only: no rank, no difference, no ratio to the median, no flag word. Patients never appear: only
CMS's own aggregate counts per prescriber are used, and CMS blanks every count from 1 to 10.

The v2 release's four files are carried unchanged and checked byte for byte (R09).
Usage: python3 -I build_prescriber_lane_v3.py <key_v0.3> <partd_by_provider.csv> <v2_dir> <reference_dir> <out_dir>
"""
import csv, hashlib, json, os, re, shutil, sys
from decimal import Decimal, ROUND_HALF_UP, getcontext

getcontext().prec = 60
KEY, PD, V2, REF, OUT = sys.argv[1:6]
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(KEY))
E = K['expected']
MIN_N = 11
os.makedirs(OUT, exist_ok=True)
CENT = Decimal('0.01')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def cents(d):
    return str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def mid(values):
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2


# 1. read the WA individuals
rows = []
with open(PD, encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_Ent_Cd'] == 'I' and r['Prscrbr_State_Abrvtn'] == 'WA':
            rows.append(r)
rows.sort(key=lambda r: r['Prscrbr_NPI'])
if len({r['Prscrbr_NPI'] for r in rows}) != len(rows):
    raise SystemExit('NPI repeated')

# 2. per-prescriber values (Decimal, kept exact enough for the median; printed at 2 places)
MEASURES = (('opioid_prescribing_rate_cms', 'M1'), ('opioid_claims_per_opioid_patient', 'M2'),
            ('antipsychotic_ge65_claims_per_patient', 'M3'))
val = {m: {} for _, m in MEASURES}
printed = {}
tally = {'M1_shown': 0, 'M1_blank': 0, 'M2_value': 0, 'M2_claims_above_zero': 0, 'M2_patients_blanked': 0,
         'M3_value': 0, 'M3_claims_above_zero': 0, 'M3_patients_blanked': 0}
for r in rows:
    npi = r['Prscrbr_NPI']
    p = printed[npi] = {}
    if r['Opioid_Prscrbr_Rate'] == '':
        tally['M1_blank'] += 1
        p['M1'] = ''
    else:
        tally['M1_shown'] += 1
        val['M1'][npi] = Decimal(r['Opioid_Prscrbr_Rate'])
        p['M1'] = r['Opioid_Prscrbr_Rate']
    for m, clm, ben in (('M2', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes'), ('M3', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Tot_Benes')):
        p[m] = ''
        if r[clm] == '' or Decimal(r[clm]) <= 0:
            continue
        tally[m + '_claims_above_zero'] += 1
        if r[ben] == '':
            tally[m + '_patients_blanked'] += 1
            continue
        if Decimal(r[ben]) > 0:
            tally[m + '_value'] += 1
            val[m][npi] = Decimal(r[clm]) / Decimal(r[ben])
            p[m] = cents(val[m][npi])

# 3. WA medians by specialty
spec = {r['Prscrbr_NPI']: r['Prscrbr_Type'] for r in rows}
med = {}
for _, m in MEASURES:
    groups = {}
    for npi, v in val[m].items():
        groups.setdefault(spec[npi], []).append(v)
    med[m] = {s: {'n': len(v), 'median': cents(mid(v)) if len(v) >= MIN_N else ''} for s, v in sorted(groups.items())}

# 4. write the rates file and the specialty table
NAME_COLS = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City']
cols = list(NAME_COLS)
for name, _ in MEASURES:
    cols += [name, f'wa_specialty_median_{name}', f'wa_specialty_prescribers_with_a_value_{name}']
RATES = os.path.join(OUT, 'wa-prescriber-rates-2024.csv')
with open(RATES, 'w', newline='') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(cols)
    for r in rows:
        npi = r['Prscrbr_NPI']
        line = [r[c] for c in NAME_COLS]
        for _, m in MEASURES:
            g = med[m].get(spec[npi], {'n': 0, 'median': ''})
            line += [printed[npi][m], g['median'], g['n']]
        w.writerow(line)
SPEC = os.path.join(OUT, 'wa-specialty-medians-2024.csv')
with open(SPEC, 'w', newline='') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['Prscrbr_Type', 'measure', 'prescribers_with_a_value', 'wa_specialty_median'])
    for name, m in MEASURES:
        for s, g in med[m].items():
            w.writerow([s, name, g['n'], g['median']])

# 5. carry v2 unchanged
carried = {}
for f, want in E['R09_v2_files_carried_byte_identical'].items():
    shutil.copyfile(os.path.join(V2, f), os.path.join(OUT, f))
    carried[f] = sha(os.path.join(OUT, f)) == want

# 6. grade against the key and check the traps
grade = {
    'R01_population_rows': len(rows) == E['R01_population_rows'],
    'R02_M1_shown_blank': [tally['M1_shown'], tally['M1_blank']] == E['R02_M1_shown_blank'],
    'R03_M2_value_claims_above_zero_patients_blanked': [tally['M2_value'], tally['M2_claims_above_zero'], tally['M2_patients_blanked']] == E['R03_M2_value_claims_above_zero_patients_blanked'],
    'R04_M3_value_claims_above_zero_patients_blanked': [tally['M3_value'], tally['M3_claims_above_zero'], tally['M3_patients_blanked']] == E['R04_M3_value_claims_above_zero_patients_blanked'],
    'R05_groups': all(
        E['R05_groups'][m] == {'specialties_with_a_value': len(med[m]),
                               'specialties_with_11_or_more': sum(1 for g in med[m].values() if g['n'] >= MIN_N),
                               'prescribers_in_those_specialties': sum(g['n'] for g in med[m].values() if g['n'] >= MIN_N)}
        for _, m in MEASURES),
    'R06_specialty_medians': all(med[m] == E['R06_specialty_medians'][m] for _, m in MEASURES),
    'R07_spot_rows': all(printed[n] == {k: v for k, v in s.items() if k != 'specialty'} and spec[n] == s['specialty']
                         for n, s in E['R07_spot_rows'].items()),
    'R08_specialties': len(set(spec.values())) == E['R08_specialties'],
    'R09_v2_files_carried_byte_identical': all(carried.values()),
}
BAD_WORDS = re.compile(r'outlier|abnormal|excessive|overprescrib|high prescriber|top prescriber|suspicious|\brank|percentile|times the median', re.I)
# Names are CMS's own and are left out of the word check (surnames such as Rankin would match "rank").
data_text = '\n'.join(','.join(v for c, v in zip(cols, line) if c not in NAME_COLS)
                      for line in csv.reader(open(RATES))) + open(SPEC).read()
src_blank = {r['Prscrbr_NPI']: r['Opioid_Prscrbr_Rate'] == '' for r in rows}
traps = {
    'no rank, difference or ratio-to-median column': not any(re.search(r'rank|percentile|diff|ratio|times', c, re.I) for c in cols),
    'no flag or verdict word in the data files': not BAD_WORDS.search(data_text),
    'CMS blanks stay blank': all((printed[n]['M1'] == '') == b for n, b in src_blank.items()),
    'no median under 11 values': all((g['median'] == '') == (g['n'] < MIN_N) for _, m in MEASURES for g in med[m].values()),
    'rows sorted by NPI, one per NPI': [r['Prscrbr_NPI'] for r in rows] == sorted({r['Prscrbr_NPI'] for r in rows}),
    'no beneficiary demographic or risk-score column': not any(c.startswith('Bene_') for c in cols),
    'no owner role or owner-file column': not any('owner' in c.lower() for c in cols),
}
inputs = {os.path.basename(PD): sha(PD)}
result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'graded': grade,
          'passed': sum(grade.values()), 'of': len(grade), 'traps_checked': traps, 'counts': tally,
          'inputs_sha256': inputs}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1)

# 7. tools, reference, fingerprints
os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
for src in (os.path.abspath(__file__), KEY, os.path.join(os.path.dirname(KEY), 'prescriber_rates_recount_v3.py')):
    shutil.copyfile(src, os.path.join(OUT, 'tools', os.path.basename(src)))
os.makedirs(os.path.join(OUT, 'reference'), exist_ok=True)
for f in sorted(os.listdir(REF)):
    shutil.copyfile(os.path.join(REF, f), os.path.join(OUT, 'reference', f))
print(json.dumps(result, indent=1))
if result['passed'] != result['of'] or not all(traps.values()):
    raise SystemExit('key or trap check failed')
