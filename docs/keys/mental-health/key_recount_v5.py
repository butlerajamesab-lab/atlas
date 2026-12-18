#!/usr/bin/env python3
"""Recount for key v0.5 (every WA Part D prescriber inside the bundle), written before any v5 builder code.

Usage: python3 -I key_recount_v5.py <prescriber_lane_v2_dir> <blocked_names_file> <out.json>

Separate code from the bundle builder: it reads the prescriber lane v2 files as published in project
files and counts what key v0.5 expects. The blocked-names file is the owner-name screen (private, never
published); only counts derived from it are written.
"""
import csv, hashlib, json, re, sys

lane, blocked_path, out = sys.argv[1:4]


def rows(name):
    with open(f'{lane}/{name}', encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh))


def sha_file(name):
    return hashlib.sha256(open(f'{lane}/{name}', 'rb').read()).hexdigest()


pd = rows('wa-prescribers-partd-2024.csv')
fl = rows('wa-prescriber-facility-links.csv')
ad = rows('wa-prescriber-address-links.csv')
dr = rows('wa-linked-prescribers-flagged-drugs-2024.csv')

npis = [r['Prscrbr_NPI'] for r in pd]
assert len(npis) == len(set(npis)), 'NPI repeated in the Part D prescriber file'


def num(v):
    return float(v) if v not in ('', None) else 0.0


# a blank count is CMS suppression of a value from 1 to 10 (no value from 1 to 10 is ever shown); 0 is shown as 0
T53 = [len(pd), sum(1 for r in pd if num(r['Opioid_Tot_Clms']) > 0), sum(1 for r in pd if r['Opioid_Tot_Clms'] == ''),
       sum(1 for r in pd if num(r['Antpsyct_GE65_Tot_Clms']) > 0), sum(1 for r in pd if r['Antpsyct_GE65_Tot_Clms'] == '')]
T54 = [len(fl), len({r['prescriber_npi'] for r in fl}), len({r['facility_ccn'] for r in fl}),
       sum(1 for r in fl if r['cms_record_type'] == 'Reassignment'), sum(1 for r in fl if r['cms_record_type'] == 'Physician Assistant')]
T55 = [len(ad), len({r['prescriber_npi'] for r in ad}), len({r['facility_ccn'] for r in ad}),
       sum(1 for r in ad if r['link_basis'] == 'shared_detail')]
T56 = [len(dr), len({r['Prscrbr_NPI'] for r in dr}), sum(1 for r in dr if r['cms_drug_flag'] == 'antipsychotic'),
       sum(1 for r in dr if r['cms_drug_flag'] == 'opioid'), sum(1 for r in dr if r['GE65_Tot_Clms'] == '')]

# owner-name screen, whole names only (a name inside a longer name is not that person)
blocked = [l.strip().lower() for l in open(blocked_path) if l.strip() and not l.startswith('#')]
forms = {}
for r in pd:
    for f in (r['Prscrbr_First_Name'] + ' ' + r['Prscrbr_Last_Org_Name'], r['Prscrbr_Last_Org_Name'] + ' ' + r['Prscrbr_First_Name']):
        forms.setdefault(f.lower(), set()).add(r['Prscrbr_NPI'])
for r in fl:
    forms.setdefault(r['prescriber_name'].lower(), set()).add(r['prescriber_npi'])
for r in ad:
    forms.setdefault(r['name_in_nppes'].lower(), set()).add(r['prescriber_npi'])
hit_names, hit_npis = set(), set()
for n in blocked:
    pat = re.compile(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])')
    for f, s in forms.items():
        if pat.search(f):
            hit_names.add(n); hit_npis |= s
linked = {r['prescriber_npi'] for r in fl} | {r['prescriber_npi'] for r in ad}


def rowset_sha(rs):
    return hashlib.sha256('\n'.join(sorted(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rs)).encode()).hexdigest()


res = {
    'T53': T53, 'T54': T54, 'T55': T55, 'T56': T56,
    'npi_set_sha256': hashlib.sha256('\n'.join(sorted(npis)).encode()).hexdigest(),
    'row_set_sha256': {'partd': rowset_sha(pd), 'official_id_links': rowset_sha(fl), 'address_links': rowset_sha(ad), 'flagged_by_drug': rowset_sha(dr)},
    'lane_file_sha256': {n: sha_file(n) for n in ['wa-prescribers-partd-2024.csv', 'wa-prescriber-facility-links.csv',
                                                  'wa-prescriber-address-links.csv', 'wa-linked-prescribers-flagged-drugs-2024.csv']},
    'owner_screen': {'blocked_names_matched_whole': len(hit_names), 'prescriber_npis_carrying_them': len(hit_npis),
                     'of_them_linked_to_a_facility': len(hit_npis & linked)},
    'columns': {'partd': list(pd[0].keys()), 'official_id_links': list(fl[0].keys()), 'address_links': list(ad[0].keys()),
                'flagged_by_drug': list(dr[0].keys())},
}
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps({k: res[k] for k in ['T53', 'T54', 'T55', 'T56', 'owner_screen']}))
