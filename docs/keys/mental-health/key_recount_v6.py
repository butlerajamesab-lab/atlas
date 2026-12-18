#!/usr/bin/env python3
"""Recount for key v0.6 (owners named as CMS lists them, linked to prescribers by official ID),
written before any v6 builder code. Separate code from the bundle builder.

Usage: python3 -I key_recount_v6.py <pos_hospital_csv> <hospital_enrollments_csv> <hospital_owners_csv>
                                    <ppef_csv> <wa_partd_prescribers_csv> <out.json>

Definitions (fixed here, before the build):
- psychiatric hospital: POS hospital file, PRVDR_CTGRY_CD 01, PRVDR_CTGRY_SBTYP_CD 04, 24 or 25 (all statuses);
  its enrollments are hospital-enrollment rows whose CCN is one of them.
- owner-file individual: a hospital-owner row of such an enrollment with TYPE - OWNER = I; the person is the
  ASSOCIATE ID - OWNER (a CMS PAC ID).
- official-ID link: the owner's PAC ID equals PECOS_ASCT_CNTL_ID in the Medicare FFS Public Provider Enrollment
  file and that row's NPI is a WA Part D 2024 prescriber.
- name match: owner FIRST NAME + LAST NAME equals the prescriber's Prscrbr_First_Name + Prscrbr_Last_Org_Name,
  uppercased, whitespace collapsed. A name match is ID-confirmed when the official-ID link holds, ruled out by ID
  when the owner's PAC ID maps to other NPIs only, and a same-name lead (no ID bridge) when the PAC ID is not in
  the enrollment file.
"""
import collections, csv, hashlib, json, sys

csv.field_size_limit(10 ** 9)
pos_p, enr_p, own_p, ppef_p, pd_p, out = sys.argv[1:7]


def rows(p):
    with open(p, encoding='utf-8-sig', errors='replace', newline='') as fh:
        return list(csv.DictReader(fh))


pos = {r['PRVDR_NUM']: r for r in rows(pos_p) if r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] in ('04', '24', '25')}
eid2ccn = {r['ENROLLMENT ID']: r['CCN'] for r in rows(enr_p) if r['CCN'] in pos}
own = [r for r in rows(own_p) if r['ENROLLMENT ID'] in eid2ccn]
ind = [r for r in own if r['TYPE - OWNER'] == 'I']
pacs = {r['ASSOCIATE ID - OWNER'] for r in ind}
pac2npi = collections.defaultdict(set)
for r in rows(ppef_p):
    if r['PECOS_ASCT_CNTL_ID'] in pacs and r['NPI']:
        pac2npi[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
pd = rows(pd_p)
pd_npi = {r['Prscrbr_NPI'] for r in pd}
nm = lambda f, l: ' '.join((f + ' ' + l).upper().split())

# T57: individual owner rows of active WA psychiatric hospitals
active_wa = {c for c, v in pos.items() if v['STATE_CD'] == 'WA' and v['PGM_TRMNTN_CD'] == '00'}
wa_ind = [r for r in ind if eid2ccn[r['ENROLLMENT ID']] in active_wa]
T57 = [len(wa_ind), len({r['ASSOCIATE ID - OWNER'] for r in wa_ind}), len({eid2ccn[r['ENROLLMENT ID']] for r in wa_ind})]

# T58: official-ID links
id_rows = [(n, r) for r in ind for n in sorted(pac2npi.get(r['ASSOCIATE ID - OWNER'], ())) if n in pd_npi]
T58 = [len(pacs), len(pac2npi), len({n for n, _ in id_rows}), len(id_rows)]

# T59: exact-name matches, sorted by what the IDs show
by_name = collections.defaultdict(list)
for r in pd:
    by_name[nm(r['Prscrbr_First_Name'], r['Prscrbr_Last_Org_Name'])].append(r['Prscrbr_NPI'])
cat_npis = collections.defaultdict(set); lead_pairs = set()
for r in ind:
    for n in by_name.get(nm(r['FIRST NAME - OWNER'], r['LAST NAME - OWNER']), []):
        ids = pac2npi.get(r['ASSOCIATE ID - OWNER'], set())
        c = 'id_same' if n in ids else ('id_other' if ids else 'no_id')
        cat_npis[c].add(n)
        if c == 'no_id':
            lead_pairs.add((n, r['ASSOCIATE ID - OWNER']))
all_match = set().union(*cat_npis.values())
# each prescriber counted once, in this order: ID-confirmed, then same-name lead (some same-name owner has no ID bridge),
# then ruled out by ID (every same-name owner's PAC ID leads to other NPIs)
same = cat_npis['id_same']; lead = cat_npis['no_id'] - same; ruled = cat_npis['id_other'] - same - cat_npis['no_id']
assert len(same) + len(lead) + len(ruled) == len(all_match)
lead_pairs = {(n, p) for n, p in lead_pairs if n in lead}
T59 = [len(all_match), len(same), len(ruled), len(lead), len(lead_pairs)]

sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
res = {'T57': T57, 'T58': T58, 'T59': T59,
       'id_link_pairs_sha256': sha('\n'.join(sorted(f"{n}|{r['ASSOCIATE ID - OWNER']}|{r['ENROLLMENT ID']}|{r['ROLE CODE - OWNER']}" for n, r in id_rows))),
       'lead_pairs_sha256': sha('\n'.join(sorted(f'{n}|{p}' for n, p in lead_pairs))),
       'wa_owner_rows_sha256': sha('\n'.join(sorted(f"{r['ENROLLMENT ID']}|{r['ASSOCIATE ID - OWNER']}|{r['ROLE CODE - OWNER']}|{r['ASSOCIATION DATE - OWNER']}" for r in wa_ind))),
       'wa_owner_roles': dict(collections.Counter(r['ROLE TEXT - OWNER'] for r in wa_ind).most_common())}
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps(res, indent=1))
