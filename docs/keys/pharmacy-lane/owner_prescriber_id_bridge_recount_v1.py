#!/usr/bin/env python3
"""Independent recount for OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1 (pharmacy lane: the owner-to-prescriber ID bridge).

Written before the bridge builder. Alexander moved the bridge to the pharmacy lane on the mental health card
"Clean slice first" (2026-12-19 09:24 UTC): "The owner-to-doctor ID bridge moves to the pharmacy lane, so elder care
can use it too." Until then it lived inside the mental health bundle builder (0.6.0) and covered the hospital owner
file only. Here it covers every CMS "All Owners" file: hospital, skilled nursing facility, home health agency,
hospice, federally qualified health center and rural health clinic.

The join is official IDs only, the same rule mental health v6 used:
  owner-file individual (TYPE - OWNER = I) -> ASSOCIATE ID - OWNER (a CMS PAC ID)
  = PECOS_ASCT_CNTL_ID in the Medicare FFS Public Provider Enrollment extract -> NPI
  -> WA Part D 2024 prescriber (Prscrbr_NPI) when the NPI is one.
A shared name is never treated as the same person. Name matches are counted here, sorted by what the IDs show,
and never written as rows.

Two references the result must reproduce (separate code from the files they came from):
  R01: restricted to psychiatric hospitals, mental health key_recount_v6.py's committed output (T58, T59 and both
       pair fingerprints), atlas docs/keys/mental-health/key_recount_v6_output.json;
  R02: restricted to the 193 WA homes in CMS's November 2026 nursing home provider file, the elder-care key's
       T65 (WA_ELDER_CARE_BUNDLE_KEY_v0.22, value [2997, 922, 184, 321, 109, 129, 172]).

Usage: python3 -I owner_prescriber_id_bridge_recount_v1.py <inputs_dir> <out.json>
<inputs_dir> holds the files named in FILES, ENROLL, PPEF, POS, NH and PD below, byte for byte as pinned.
"""
import collections, csv, hashlib, json, os, sys

csv.field_size_limit(1 << 30)
IN, OUT = sys.argv[1:3]
ORDER = ['hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc']
FILES = {'hospital': 'Hospital_Owners_2026.11.12.csv', 'snf': 'SNF_All_Owners_2026.11.12.csv',
         'hha': 'HHA_All_Owners_2026.09.29.csv', 'hospice': 'Hospice_All_Owners_2026.09.29.csv',
         'fqhc': 'FQHC_All_Owners_2026.09.29.csv', 'rhc': 'RHC_All_Owners_2026.09.29.csv'}
ENROLL = {'hospital': 'hospital_enrollments_2026.11.12.csv', 'snf': 'SNF_Enrollments_2026.11.12.csv',
          'hha': 'HHA_Enrollments_2026.09.29.csv', 'hospice': 'Hospice_Enrollments_2026.09.29.csv',
          'fqhc': 'FQHC_Enrollments_2026.09.29.csv', 'rhc': 'RHC_Enrollments_2026.09.29.csv'}
RELEASE = {'hospital': '2026-11-12', 'snf': '2026-11-12', 'hha': '2026-09-29', 'hospice': '2026-09-29',
           'fqhc': '2026-09-29', 'rhc': '2026-09-29'}
PPEF = 'PPEF_Enrollment_Extract_2026.09.29.csv'
POS = 'pos_qies_hospital_and_other_Q3_2026.csv'
NH = 'NH_ProviderInfo_Nov2026.csv'
PD = 'wa-prescribers-partd-2024.csv'
# CMS publishes the November hospital and SNF files as UTF-8 and the September files, the enrollment extract and
# the POS file as Windows-1252 (0x96 dash, 0xA0 no-break space, 0xBF where CMS itself lost a character).
# Every file is read strictly in its own encoding: a byte that does not decode stops the run.
ENC = {FILES['hospital']: 'utf-8', FILES['snf']: 'utf-8', ENROLL['hospital']: 'utf-8', ENROLL['snf']: 'utf-8',
       NH: 'utf-8-sig', PD: 'utf-8'}


def rows(name):
    with open(os.path.join(IN, name), encoding=ENC.get(name, 'cp1252'), errors='strict', newline='') as fh:
        return list(csv.DictReader(fh))


def sha_file(name):
    h = hashlib.sha256()
    with open(os.path.join(IN, name), 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
nm = lambda f, l: ' '.join((f + ' ' + l).upper().split())
canon = lambda recs: sha('\n'.join(sorted('\t'.join(r) for r in recs)))

inputs = sorted(list(FILES.values()) + list(ENROLL.values()) + [PPEF, POS, NH, PD])
input_sha = {n: sha_file(n) for n in inputs}

own = {k: rows(v) for k, v in FILES.items()}
enr = {k: {r['ENROLLMENT ID']: r for r in rows(v)} for k, v in ENROLL.items()}
pd = rows(PD)
pd_by_npi = {r['Prscrbr_NPI']: r for r in pd}
ind = {k: [r for r in own[k] if r['TYPE - OWNER'] == 'I'] for k in ORDER}
all_pacs = set().union(*({r['ASSOCIATE ID - OWNER'] for r in ind[k]} for k in ORDER))

ppef_rows = rows(PPEF)
pac_npi = collections.defaultdict(set)
pac_types = collections.defaultdict(set)
pac_states = collections.defaultdict(set)
for r in ppef_rows:
    p = r['PECOS_ASCT_CNTL_ID']
    if p in all_pacs and r['NPI']:
        pac_npi[p].add(r['NPI'])
        pac_types[p].add(r['PROVIDER_TYPE_DESC'])
        pac_states[p].add(r['STATE_CD'])

# E01 per owner file
E01 = {}
for k in ORDER:
    pacs = {r['ASSOCIATE ID - OWNER'] for r in ind[k]}
    E01[k] = {'release': RELEASE[k], 'rows': len(own[k]), 'individual_rows': len(ind[k]),
              'organization_rows': sum(1 for r in own[k] if r['TYPE - OWNER'] == 'O'),
              'individual_pac_ids': len(pacs), 'individual_pac_ids_with_npi': sum(1 for p in pacs if p in pac_npi),
              'rows_whose_enrollment_is_missing_from_the_enrollment_file': sum(1 for r in own[k] if r['ENROLLMENT ID'] not in enr[k]),
              'duplicate_enrollment_owner_role_keys': len(ind[k]) - len({(r['ENROLLMENT ID'], r['ASSOCIATE ID - OWNER'], r['ROLE CODE - OWNER']) for r in ind[k]})}

# E02 bridge, national (file 1)
files_of = collections.defaultdict(set)
role_rows = collections.Counter()
for k in ORDER:
    for r in ind[k]:
        files_of[r['ASSOCIATE ID - OWNER']].add(k)
        role_rows[r['ASSOCIATE ID - OWNER']] += 1
bridge = []
for p in sorted(pac_npi):
    for n in sorted(pac_npi[p]):
        bridge.append([p, n, '; '.join(sorted(pac_types[p])), ';'.join(sorted(pac_states[p])),
                       ';'.join(k for k in ORDER if k in files_of[p]), str(role_rows[p]), 'yes' if n in pd_by_npi else 'no'])
npi_from_pacs = collections.Counter(n for p in pac_npi for n in pac_npi[p])
E02 = {'individual_pac_ids_all_files': len(all_pacs), 'rows': len(bridge), 'pac_ids': len(pac_npi),
       'pac_ids_with_more_than_one_npi': sum(1 for v in pac_npi.values() if len(v) > 1),
       'npis_reached_from_more_than_one_pac_id': sum(1 for v in npi_from_pacs.values() if v > 1),
       'rows_whose_npi_is_a_wa_partd_2024_prescriber': sum(1 for b in bridge if b[6] == 'yes'),
       'pac_ids_in_more_than_one_owner_file': sum(1 for p in pac_npi if len(files_of[p]) > 1),
       'canonical_sha256': canon(bridge)}

# E03 WA prescriber roles by official ID (file 2)
links = []
for k in ORDER:
    for r in ind[k]:
        for n in sorted(pac_npi.get(r['ASSOCIATE ID - OWNER'], ())):
            if n not in pd_by_npi:
                continue
            q = pd_by_npi[n]; e = enr[k][r['ENROLLMENT ID']]
            oname = ' '.join(x for x in (r['FIRST NAME - OWNER'].strip(), r['MIDDLE NAME - OWNER'].strip(), r['LAST NAME - OWNER'].strip()) if x)
            links.append((n, ORDER.index(k), r['ENROLLMENT ID'], r['ROLE CODE - OWNER'], [
                n, f"{q['Prscrbr_First_Name']} {q['Prscrbr_Last_Org_Name']}", q['Prscrbr_Type'], r['ASSOCIATE ID - OWNER'], oname,
                'yes' if nm(r['FIRST NAME - OWNER'], r['LAST NAME - OWNER']) == nm(q['Prscrbr_First_Name'], q['Prscrbr_Last_Org_Name']) else 'no',
                k, RELEASE[k], r['ENROLLMENT ID'], e['CCN'], r['ORGANIZATION NAME'], e['CITY'], e['ENROLLMENT STATE'],
                r['ROLE CODE - OWNER'], r['ROLE TEXT - OWNER'], r['TITLE - OWNER'], r['ASSOCIATION DATE - OWNER'],
                r['PERCENTAGE OWNERSHIP'], 'official_id_pac_npi', 'public']))
links.sort(key=lambda t: t[:4])
recs = [t[4] for t in links]
E03 = {'rows': len(recs), 'prescribers': len({r[0] for r in recs}), 'owner_pac_ids': len({r[3] for r in recs}),
       'facilities_by_enrollment': len({(r[6], r[8]) for r in recs}),
       'facility_states': dict(sorted(collections.Counter(r[12] for r in recs).items())),
       'by_file_rows_prescribers': {k: [sum(1 for r in recs if r[6] == k), len({r[0] for r in recs if r[6] == k})] for k in ORDER},
       'wa_facility_rows_prescribers': [sum(1 for r in recs if r[12] == 'WA'), len({r[0] for r in recs if r[12] == 'WA'})],
       'rows_names_agree_no': sum(1 for r in recs if r[5] == 'no'),
       'prescribers_with_a_row_whose_names_do_not_agree': len({r[0] for r in recs if r[5] == 'no'}),
       'roles': dict(sorted(collections.Counter(r[14] for r in recs).items())),
       'canonical_sha256': canon(recs), 'order_sha256': sha('\n'.join('\t'.join(r) for r in recs))}

# E04 people CMS lists for WA-enrolled facilities, per file (ENROLLMENT STATE = WA): counts only
E04 = {}
for k in ORDER:
    w = [r for r in ind[k] if enr[k][r['ENROLLMENT ID']]['ENROLLMENT STATE'] == 'WA']
    people = {r['ASSOCIATE ID - OWNER'] for r in w}
    E04[k] = {'rows': len(w), 'people': len(people), 'enrollments': len({r['ENROLLMENT ID'] for r in w}),
              'people_with_npi': sum(1 for p in people if p in pac_npi),
              'people_who_are_wa_partd_2024_prescribers': sum(1 for p in people if pac_npi.get(p, set()) & pd_by_npi.keys())}


# E05 exact-name check, counted once per prescriber, never written as rows (same rule as mental health v6)
def name_check(owner_rows):
    by_name = collections.defaultdict(list)
    for q in pd:
        by_name[nm(q['Prscrbr_First_Name'], q['Prscrbr_Last_Org_Name'])].append(q['Prscrbr_NPI'])
    cat = collections.defaultdict(set); lead_pairs = set()
    for r in owner_rows:
        for n in by_name.get(nm(r['FIRST NAME - OWNER'], r['LAST NAME - OWNER']), []):
            ids = pac_npi.get(r['ASSOCIATE ID - OWNER'], set())
            c = 'id_same' if n in ids else ('id_other' if ids else 'no_id')
            cat[c].add(n)
            if c == 'no_id':
                lead_pairs.add((n, r['ASSOCIATE ID - OWNER']))
    allm = set().union(*cat.values()) if cat else set()
    same = cat['id_same']; lead = cat['no_id'] - same; ruled = cat['id_other'] - same - cat['no_id']
    assert len(same) + len(lead) + len(ruled) == len(allm)
    lead_pairs = {(n, p) for n, p in lead_pairs if n in lead}
    return [len(allm), len(same), len(ruled), len(lead), len(lead_pairs)], lead_pairs


all_ind = [r for k in ORDER for r in ind[k]]
E05_vals, _ = name_check(all_ind)
E05 = {'wa_prescribers_sharing_a_name / id_confirmed / ruled_out_by_id / no_id_bridge / no_id_pairs': E05_vals}

# R01 psychiatric hospitals only = mental health v6 recount
pos = {r['PRVDR_NUM'] for r in rows(POS) if r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] in ('04', '24', '25')}
psy_eids = {eid for eid, e in enr['hospital'].items() if e['CCN'] in pos}
psy = [r for r in ind['hospital'] if r['ENROLLMENT ID'] in psy_eids]
psy_pacs = {r['ASSOCIATE ID - OWNER'] for r in psy}
psy_id_rows = [(n, r) for r in psy for n in sorted(pac_npi.get(r['ASSOCIATE ID - OWNER'], ())) if n in pd_by_npi]
T58 = [len(psy_pacs), sum(1 for p in psy_pacs if p in pac_npi), len({n for n, _ in psy_id_rows}), len(psy_id_rows)]
T59, psy_leads = name_check(psy)
R01 = {'T58': T58, 'T59': T59,
       'id_link_pairs_sha256': sha('\n'.join(sorted(f"{n}|{r['ASSOCIATE ID - OWNER']}|{r['ENROLLMENT ID']}|{r['ROLE CODE - OWNER']}" for n, r in psy_id_rows))),
       'lead_pairs_sha256': sha('\n'.join(sorted(f'{n}|{p}' for n, p in psy_leads)))}

# R02 WA homes in the November 2026 nursing home provider file = elder-care T65
wa_homes = {r['CMS Certification Number (CCN)'] for r in rows(NH) if r['State'] == 'WA'}
h = [r for r in ind['snf'] if enr['snf'][r['ENROLLMENT ID']]['CCN'] in wa_homes]
hccn = lambda r: enr['snf'][r['ENROLLMENT ID']]['CCN']
interest = [r for r in h if r['ROLE CODE - OWNER'] in ('34', '35', '85', '86')]
R02 = {'T65': [len(h), len({r['ASSOCIATE ID - OWNER'] for r in h}), len({hccn(r) for r in h}), len(interest),
               len({r['ASSOCIATE ID - OWNER'] for r in interest}), len({hccn(r) for r in interest}),
               sum(1 for r in h if not r['FIRST NAME - OWNER'].strip() and not r['LAST NAME - OWNER'].strip())],
       'wa_homes_in_provider_file': len(wa_homes),
       'people_with_npi': sum(1 for p in {r['ASSOCIATE ID - OWNER'] for r in h} if p in pac_npi),
       'people_who_are_wa_partd_2024_prescribers': sum(1 for p in {r['ASSOCIATE ID - OWNER'] for r in h} if pac_npi.get(p, set()) & pd_by_npi.keys())}

res = {'input_sha256': input_sha, 'ppef_rows': len(ppef_rows), 'wa_partd_2024_prescribers': len(pd),
       'E01_owner_files': E01, 'E02_bridge_national': E02, 'E03_wa_prescriber_roles': E03,
       'E04_wa_enrolled_facility_people': E04, 'E05_name_check_counted_only': E05, 'R01_psych_hospitals': R01,
       'R02_wa_homes': R02}
json.dump(res, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in res.items() if k != 'input_sha256'}, indent=1, sort_keys=True))
