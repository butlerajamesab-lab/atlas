#!/usr/bin/env python3
"""Independent recount for the prescriber spine of the pharmacy bundles (key US_PHARMACY_STATE_BUNDLES_KEY v0.4).

Why: Alexander, 2026-12-21 06:13 UTC: "roaming doctors ... We need to make sure that all of these files are able to be
cross-correlated across every state line." Prism's key explorer-prescriber-spine v0.3 (items P14-P20) places each
owner-file role in the pharmacy slice of the FACILITY's enrollment state, against that state's own population: every
enrollment in CMS's six Enrollments files.

This script reads only CMS's raw files (never a release file or a bundle) and counts, per facility enrollment state:
the roles, the prescribers, the facilities holding a role, and the population. It also counts the national figures as
distinct entities in the whole record set, never as sums of per-state distinct counts.

A role = one row of a CMS owner file with TYPE - OWNER = I whose ASSOCIATE ID - OWNER (the owner's PAC ID) is the
PECOS_ASCT_CNTL_ID of a row in CMS's enrollment extract that carries an NPI, where that NPI is an individual prescriber
in Part D 2024. Names alone never make a role.

Usage: python3 -I prescriber_spine_recount_v1.py <pharmacy-lane dir> <hospital enrollments csv> <state key json> <out json>
"""
import collections, csv, datetime, gzip, hashlib, json, os, sys

L, HENR, KEYP, OUT = sys.argv[1:5]
RAW = os.path.join(L, 'raw-inputs', '2026-12')
csv.field_size_limit(1 << 30)
HERE = os.path.dirname(os.path.abspath(__file__))
OWNER_PINS = json.load(open(os.path.join(HERE, 'OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1.json'), encoding='utf-8'))['inputs']['input_sha256']
PARTD = os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz')
PPEF = os.path.join(RAW, 'cms-owners', 'PPEF_Enrollment_Extract_2026.09.29.csv')
PINS = {PARTD: '57f3d5dcb4e5e3a335399d01e064f47f527127c9b56ca4985158413780ba04a8',
        PPEF: 'c80bda03a8328b838d001aa696d0a26d9113de305fad236fb9eaa182d756ee30',
        HENR: 'd7ce302f73195b3ce6018291f3ee82af0ec026e51a3145bb9af41be8fbaa194e'}
FILES = ['hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc']
OWNERS = {'hospital': ('Hospital_Owners_2026.11.12.csv', 'utf-8'), 'snf': ('SNF_All_Owners_2026.11.12.csv', 'utf-8'),
          'hha': ('HHA_All_Owners_2026.09.29.csv', 'cp1252'), 'hospice': ('Hospice_All_Owners_2026.09.29.csv', 'cp1252'),
          'fqhc': ('FQHC_All_Owners_2026.09.29.csv', 'cp1252'), 'rhc': ('RHC_All_Owners_2026.09.29.csv', 'cp1252')}
ENRS = {'hospital': (HENR, 'utf-8'), 'snf': (os.path.join(RAW, 'cms-enrollment', 'SNF_Enrollments_2026.11.12.csv'), 'utf-8'),
        'hha': (os.path.join(RAW, 'cms-owners', 'HHA_Enrollments_2026.09.29.csv'), 'cp1252'),
        'hospice': (os.path.join(RAW, 'cms-owners', 'Hospice_Enrollments_2026.09.29.csv'), 'cp1252'),
        'fqhc': (os.path.join(RAW, 'cms-owners', 'FQHC_Enrollments_2026.09.29.csv'), 'cp1252'),
        'rhc': (os.path.join(RAW, 'cms-owners', 'RHC_Enrollments_2026.09.29.csv'), 'cp1252')}
MEMBERS = json.load(open(KEYP, encoding='utf-8'))['definitions']['jurisdictions']


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def log(*a):
    print(datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime('%H:%M:%S'), *a, flush=True)


inputs = {}
for p, want in PINS.items():
    if sha(p) != want:
        raise SystemExit(f'fingerprint differs: {p}')
    inputs[os.path.basename(p)] = want
for k in FILES:
    for p in (os.path.join(RAW, 'cms-owners', OWNERS[k][0]), ENRS[k][0]):
        want = OWNER_PINS[os.path.basename(p)]
        if sha(p) != want:
            raise SystemExit(f'fingerprint differs: {p}')
        inputs[os.path.basename(p)] = want
log('inputs match their pins')

# Part D 2024: individual prescribers, one state code each, name as printed
pd = {}
with gzip.open(PARTD, 'rt', encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_Ent_Cd'] != 'I':
            continue
        if r['Prscrbr_NPI'] in pd:
            raise SystemExit('NPI repeated in Part D')
        pd[r['Prscrbr_NPI']] = (r['Prscrbr_State_Abrvtn'], r['Prscrbr_First_Name'], r['Prscrbr_Last_Org_Name'])
log('part d read', len(pd))

# the population: every enrollment in the six Enrollments files
enr = {}
pop = collections.defaultdict(lambda: {k: 0 for k in FILES})
blank_ccn = collections.defaultdict(int)
ccn_seen = collections.defaultdict(set)
for k in FILES:
    p, enc = ENRS[k]
    with open(p, encoding=enc, newline='') as fh:
        for r in csv.DictReader(fh):
            e, c, s = r['ENROLLMENT ID'], r['CCN'].strip(), r['ENROLLMENT STATE'].strip().upper()
            if e in enr:
                raise SystemExit('enrollment ID repeated across the Enrollments files: ' + e)
            enr[e] = (k, c, s)
            pop[s][k] += 1
            if c:
                if c in ccn_seen[s]:
                    raise SystemExit(f'CCN repeated inside one state: {s} {c}')
                ccn_seen[s].add(c)
            else:
                blank_ccn[s] += 1
log('enrollments read', len(enr))

# owner rows of individuals, and the PAC ID to NPI link from CMS's enrollment extract
ind = {}
pacs = set()
for k in FILES:
    f, enc = OWNERS[k]
    with open(os.path.join(RAW, 'cms-owners', f), encoding=enc, newline='') as fh:
        ind[k] = [r for r in csv.DictReader(fh) if r['TYPE - OWNER'] == 'I']
    pacs |= {r['ASSOCIATE ID - OWNER'] for r in ind[k]}
pac_npi = collections.defaultdict(set)
with open(PPEF, encoding='cp1252', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PECOS_ASCT_CNTL_ID'] in pacs and r['NPI']:
            pac_npi[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
log('enrollment extract read', len(pac_npi))
norm = lambda a, b: ' '.join((a + ' ' + b).upper().split())
roles = []   # (npi, part d code, owner file, enrollment id, ccn, facility state, role code, names agree)
for k in FILES:
    for r in ind[k]:
        for npi in pac_npi.get(r['ASSOCIATE ID - OWNER'], ()):
            if npi not in pd:
                continue
            code, first, last = pd[npi]
            _, ccn, fst = enr[r['ENROLLMENT ID']]
            roles.append((npi, code, k, r['ENROLLMENT ID'], ccn, fst, r['ROLE CODE - OWNER'],
                          norm(r['FIRST NAME - OWNER'], r['LAST NAME - OWNER']) == norm(first, last)))
log('roles', len(roles))
if len({(x[0], x[2], x[3], x[6]) for x in roles}) != len(roles):
    raise SystemExit('a role repeats (same NPI, owner file, enrollment and role code)')

M = set(MEMBERS)
per, no_slice = {}, {}
for s in sorted(set(pop) | {x[5] for x in roles}):
    rr = [x for x in roles if x[5] == s]
    other_codes = collections.Counter(x[1] for x in rr if x[1] not in M)
    d = {'rows': len(rr), 'prescribers': len({x[0] for x in rr}), 'facilities_with_a_role': len({x[3] for x in rr}),
         'rows_by_owner_file': {k: sum(1 for x in rr if x[2] == k) for k in FILES},
         'rows_part_d_state_same': sum(1 for x in rr if x[1] == s),
         'rows_part_d_state_other_member': sum(1 for x in rr if x[1] != s and x[1] in M),
         'rows_part_d_code_without_a_bundle': sum(other_codes.values()), 'part_d_codes_without_a_bundle': dict(sorted(other_codes.items())),
         'prescribers_part_d_state_same': len({x[0] for x in rr if x[1] == s}),
         'prescribers_part_d_state_other': len({x[0] for x in rr if x[1] != s}),
         'rows_names_agree_no': sum(1 for x in rr if not x[7]), 'rows_blank_ccn': sum(1 for x in rr if not x[4]),
         'population': {'enrollments': sum(pop[s].values()), 'by_file': dict(pop[s]), 'blank_ccn_enrollments': blank_ccn[s]}}
    (per if s in M else no_slice)[s] = d

in_slices = [x for x in roles if x[5] in M]
filed_53 = [x for x in roles if x[1] in M]            # the rows of the 53 state files of the national release
home, fst = collections.defaultdict(set), collections.defaultdict(set)
for x in filed_53:
    home[x[0]].add(x[1]); fst[x[0]].add(x[5])
out = {
    'what': 'prescriber spine recount from raw CMS files: owner-file roles of Part D 2024 prescribers, filed by the facility enrollment state',
    'inputs_sha256': dict(sorted(inputs.items())), 'members': MEMBERS,
    'per_facility_state': per, 'facility_states_with_no_bundle': no_slice,
    'national': {
        'roles_all': len(roles), 'prescribers_all': len({x[0] for x in roles}), 'facility_enrollments_all': len({x[3] for x in roles}),
        'roles_in_slices': len(in_slices), 'prescribers_in_slices': len({x[0] for x in in_slices}),
        'facility_enrollments_in_slices': len({x[3] for x in in_slices}),
        'roles_with_no_slice': len(roles) - len(in_slices), 'prescribers_with_a_role_with_no_slice': len({x[0] for x in roles if x[5] not in M}),
        'population_in_slices': sum(v['population']['enrollments'] for v in per.values()),
        'population_all_codes': len(enr), 'population_with_no_slice': {s: v['population']['enrollments'] for s, v in no_slice.items()},
        'rows_names_agree_no_in_slices': sum(1 for x in in_slices if not x[7]),
        'rows_blank_ccn_in_slices': sum(1 for x in in_slices if not x[4]),
        'rows_by_owner_file_in_slices': {k: sum(1 for x in in_slices if x[2] == k) for k in FILES},
        'rows_part_d_code_differs_from_facility_state_in_slices': sum(1 for x in in_slices if x[1] != x[5]),
        'sum_of_per_slice_prescribers_is_state_and_prescriber_pairs': sum(v['prescribers'] for v in per.values()),
        'filed_in_the_53_part_d_state_files': {
            'roles': len(filed_53), 'prescribers': len(home), 'facility_enrollments': len({x[3] for x in filed_53}),
            'rows_facility_state_differs': sum(1 for x in filed_53 if x[1] != x[5]),
            'prescribers_with_a_facility_state_other_than_part_d_state': sum(1 for n in home if any(s not in home[n] for s in fst[n])),
            'prescribers_with_roles_in_two_or_more_facility_states': sum(1 for n in home if len(fst[n]) >= 2),
            'prescribers_with_every_role_outside_part_d_state': sum(1 for n in home if not (fst[n] & home[n])),
            'most_facility_states_for_one_prescriber': max(len(v) for v in fst.values())},
        'filed_under_part_d_codes_without_a_bundle': {
            'roles': len(roles) - len(filed_53), 'prescribers': len({x[0] for x in roles if x[1] not in M}),
            'by_part_d_code_and_facility_state': dict(sorted(collections.Counter(f'{x[1]}>{x[5]}' for x in roles if x[1] not in M).items()))}},
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
n = out['national']
print(json.dumps({k: n[k] for k in n if not isinstance(n[k], dict)}, indent=1))
print(json.dumps(n['filed_in_the_53_part_d_state_files'], indent=1)); print(json.dumps(n['filed_under_part_d_codes_without_a_bundle'], indent=1))
print('no slice:', json.dumps({s: [v['rows'], v['prescribers'], v['population']['enrollments']] for s, v in no_slice.items()}))
