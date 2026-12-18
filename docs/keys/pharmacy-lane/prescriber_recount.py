#!/usr/bin/env python3
"""Independent recount for PRESCRIBER_LANE_KEY_v0.1 (written before the prescriber lane builder).
Usage: python3 -I prescriber_recount.py <partd_by_provider.csv> <reassignment.csv> <snf_enrollments.csv> <hospital_enrollments.csv> <out.json>
"""
import csv, json, sys
PD, RA, SNF, HOS, OUT = sys.argv[1:6]
PSY = {'504002', '504003', '504004', '504008', '504009', '504010', '504011', '504012', '504013', '504014', '504015', '504016'}


def pos(v):
    try:
        return float(v) > 0
    except ValueError:
        return False


wa = {}
for r in csv.DictReader(open(PD, encoding='utf-8-sig')):
    if r['Prscrbr_State_Abrvtn'] == 'WA' and r['Prscrbr_Ent_Cd'] == 'I':
        wa[r['Prscrbr_NPI']] = r
o = [r for r in wa.values() if pos(r['Opioid_Tot_Clms'])]
a = [r for r in wa.values() if pos(r['Antpsyct_GE65_Tot_Clms'])]
out = {'R01_wa_individual_prescribers': len(wa),
       'R02_with_opioid_claims': [len(o), int(sum(float(r['Opioid_Tot_Clms']) for r in o))],
       'R03_with_antipsychotic_65plus_claims': [len(a), int(sum(float(r['Antpsyct_GE65_Tot_Clms']) for r in a))]}
snf_pac = {}
for r in csv.DictReader(open(SNF, encoding='utf-8-sig')):
    if r['STATE'] == 'WA':
        snf_pac.setdefault(r['ASSOCIATE ID'], set()).add(r['CCN'])
hos_pac = {}
for r in csv.DictReader(open(HOS, encoding='utf-8-sig')):
    if r['CCN'] in PSY:
        hos_pac.setdefault(r['ASSOCIATE ID'], set()).add(r['CCN'])
any_npi, snf_links, hos_links = set(), set(), set()
for r in csv.DictReader(open(RA, encoding='utf-8-sig')):
    n = r['Individual NPI']
    if n not in wa:
        continue
    any_npi.add(n)
    for c in snf_pac.get(r['Group PAC ID'], ()):
        snf_links.add((n, c))
    for c in hos_pac.get(r['Group PAC ID'], ()):
        hos_links.add((n, c))
out['R04_wa_prescribers_with_any_reassignment'] = len(any_npi)
out['R05_snf_links'] = [len(snf_links), len({n for n, _ in snf_links}), len({c for _, c in snf_links})]
out['R06_psych_hospital_links'] = [len(hos_links), len({n for n, _ in hos_links}), len({c for _, c in hos_links})]
out['R06_psych_hospital_ccns_linked'] = sorted({c for _, c in hos_links})
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
