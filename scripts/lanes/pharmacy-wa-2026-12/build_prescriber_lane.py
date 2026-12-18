#!/usr/bin/env python3
"""Prescriber lane v1 (shared pharmacy spine): WA prescribers from the 2024 Part D file, named per
Alexander's decision (2026-12-18 04:49 UTC), and their official-ID links to WA nursing homes and WA
psychiatric hospitals through the CMS reassignment file (same PAC ID). Written after
PRESCRIBER_LANE_KEY_v0.1 was committed (atlas 04e40e6). Patients never appear: only CMS's own
published aggregate counts per prescriber are carried; Bene_Avg_Risk_Scre and the beneficiary
demographic columns are left out.
Usage: python3 -I build_prescriber_lane.py <key> <partd.csv> <reassign.csv> <snf_enr.csv> <hosp_enr.csv> <out_dir>
"""
import csv, collections, hashlib, json, os, sys

KEY, PD, RA, SNF, HOS, OUT = sys.argv[1:7]
os.makedirs(OUT, exist_ok=True)
K = json.load(open(KEY))
PSY_CCNS = set(K['expected']['R06_psych_hospital_ccns_linked']) | {'504003', '504010', '504011', '504013'}
KEEP = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'Prscrbr_Zip5',
        'Tot_Clms', 'Tot_Benes', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes', 'Opioid_LA_Tot_Clms', 'Antpsyct_GE65_Sprsn_Flag',
        'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Bene_Suprsn_Flag', 'Antpsyct_GE65_Tot_Benes']


def num(v):
    try:
        return float(v)
    except ValueError:
        return None


pres = {}
with open(PD, encoding='utf-8-sig') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_Ent_Cd'] == 'I' and r['Prscrbr_State_Abrvtn'] == 'WA':
            pres[r['Prscrbr_NPI']] = {k: r[k] for k in KEEP}
with open(os.path.join(OUT, 'wa-prescribers-partd-2024.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, KEEP); w.writeheader()
    for n in sorted(pres):
        w.writerow(pres[n])

fac = {}   # PAC ID -> [(ccn, name, kind)]
for path, kind, keep in ((SNF, 'nursing home', lambda r: r['STATE'] == 'WA'), (HOS, 'psychiatric hospital', lambda r: r['CCN'] in PSY_CCNS)):
    with open(path, encoding='utf-8-sig') as fh:
        for r in csv.DictReader(fh):
            if keep(r):
                fac.setdefault(r['ASSOCIATE ID'], []).append((r['CCN'], r['DOING BUSINESS AS NAME'] or r['ORGANIZATION NAME'], kind))
links, with_any = {}, set()
with open(RA, encoding='utf-8-sig') as fh:
    for r in csv.DictReader(fh):
        n = r['Individual NPI']
        if n not in pres:
            continue
        with_any.add(n)
        for ccn, name, kind in fac.get(r['Group PAC ID'], []):
            v = links.setdefault((n, ccn), (r['Group PAC ID'], r['Group Enrollment ID'], r['Group Legal Business Name'], name, kind, set()))
            v[5].add(r['Record Type'])
cols = ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'group_pac_id', 'group_enrollment_id', 'group_legal_business_name',
        'facility_ccn', 'facility_name_as_listed', 'facility_kind', 'cms_record_type', 'link']
# Record Type meanings are quoted from the CMS data dictionary for this file:
# 'Reassignment' = provider reassigning benefits; 'Physician Assistant' = employment.
LINK = {'Reassignment': 'reassigns Medicare benefits to the organization that holds this facility enrollment (same CMS PAC ID)',
        'Physician Assistant': 'listed by CMS as employed by the organization that holds this facility enrollment (same CMS PAC ID)'}
TAIL = '; does not show where the prescriber works or which patients they treat'
with open(os.path.join(OUT, 'wa-prescriber-facility-links.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(cols)
    for (n, ccn), (pac, enr, grp, name, kind, rts) in sorted(links.items()):
        p = pres[n]
        rt = sorted(rts)
        w.writerow([n, f"{p['Prscrbr_First_Name']} {p['Prscrbr_Last_Org_Name']}".strip(), p['Prscrbr_Type'], pac, enr, grp, ccn, name, kind,
                    ' | '.join(rt), ' and '.join(LINK[x] for x in rt) + TAIL])

op = [p for p in pres.values() if (num(p['Opioid_Tot_Clms']) or 0) > 0]
an = [p for p in pres.values() if (num(p['Antpsyct_GE65_Tot_Clms']) or 0) > 0]
sl = {k: v for k, v in links.items() if v[4] == 'nursing home'}; hl = {k: v for k, v in links.items() if v[4] == 'psychiatric hospital'}
got = {'R01_wa_individual_prescribers': len(pres),
       'R02_with_opioid_claims': [len(op), int(sum(num(p['Opioid_Tot_Clms']) for p in op))],
       'R03_with_antipsychotic_65plus_claims': [len(an), int(sum(num(p['Antpsyct_GE65_Tot_Clms']) for p in an))],
       'R04_wa_prescribers_with_any_reassignment': len(with_any),
       'R05_snf_links': [len(sl), len({n for n, _ in sl}), len({c for _, c in sl})],
       'R06_psych_hospital_links': [len(hl), len({n for n, _ in hl}), len({c for _, c in hl})],
       'R06_psych_hospital_ccns_linked': sorted({c for _, c in hl})}
graded = {k: got[k] == v for k, v in K['expected'].items()}
per_fac = collections.Counter((v[3], c, v[4]) for (n, c), v in links.items())
rtc = collections.Counter(' | '.join(sorted(v[5])) for v in links.values())
summary = {'record_types_behind_links': dict(sorted(rtc.items())), 'key': K['key_id'], 'key_version': K['key_version'], 'passed': sum(graded.values()), 'of': len(graded), 'graded': graded, 'values': got,
           'linked_facilities_in_ccn_order': [{'ccn': c, 'name': nm, 'kind': kd, 'prescribers_linked': cnt} for (nm, c, kd), cnt in sorted(per_fac.items(), key=lambda x: x[0][1])]}
json.dump(summary, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1)
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for n in sorted(os.listdir(OUT)):
        if n != 'SHA256SUMS':
            fh.write(hashlib.sha256(open(os.path.join(OUT, n), 'rb').read()).hexdigest() + '  ' + n + '\n')
print(json.dumps({k: summary[k] for k in ('passed', 'of', 'graded')}, indent=1)); print(json.dumps(summary['linked_facilities_in_ccn_order'], indent=0)[:1500])
