#!/usr/bin/env python3
"""Pharmacy lane, owner-to-prescriber ID bridge v1: every individual in the six CMS All Owners files joined to an
NPI by official ID, and every WA Part D 2024 prescriber who holds an owner-file role in any state.

Written after OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1 was committed (atlas c77f8a8). Alexander moved the bridge here on
the mental health card "Clean slice first" (2026-12-19 09:24 UTC) so elder care can use it too.

The join is the key's, and official IDs only: owner row (TYPE - OWNER = I) -> ASSOCIATE ID - OWNER (PAC ID)
= PECOS_ASCT_CNTL_ID in the 2026-09-29 Medicare FFS Public Provider Enrollment extract -> NPI. A shared name never
makes a row; the name check is counted in lane-result.json only. Organization owners are never written. No owner
address, ZIP or phone. No rank, score or verdict word.

How this differs from the key's recount, on purpose: it streams the enrollment extract with csv.reader and column
positions (the recount uses DictReader on the whole file), keeps owner rows as tuples, writes both files, then takes
every graded value from the files it wrote, read back from disk, and re-verifies every roles row against the
extract on a second pass.
Usage: python3 -I build_owner_prescriber_id_bridge_v1.py <key_v0.1> <inputs_dir> <reference_dir> <out_dir> [<replay_of_dir>]
"""
import collections, csv, hashlib, json, os, re, shutil, sys

csv.field_size_limit(1 << 30)
KEY, IN, REF, OUT = sys.argv[1:5]
REPLAY = sys.argv[5] if len(sys.argv) > 5 else None
K = json.load(open(KEY, encoding='utf-8'))
E = K['expected']
ORDER = K['definitions']['file_order']
OWN = {k: v['file'] for k, v in K['inputs']['owner_files'].items()}
REL = {k: v['release'] for k, v in K['inputs']['owner_files'].items()}
ENR = {k: (v['file'] if isinstance(v, dict) else v.split(' ')[0]) for k, v in K['inputs']['enrollment_files'].items()}
PPEF = K['inputs']['ppef']['file']
POS, NH, PD = 'pos_qies_hospital_and_other_Q3_2026.csv', 'NH_ProviderInfo_Nov2026.csv', 'wa-prescribers-partd-2024.csv'
UTF8 = {OWN['hospital'], OWN['snf'], ENR['hospital'], ENR['snf'], PD}
BRIDGE_F, ROLES_F = 'owner-individual-pac-npi-bridge-national.csv', 'wa-prescriber-owner-roles-official-id.csv'
BRIDGE_H = ['owner_pac_id', 'npi', 'ppef_provider_types', 'ppef_states', 'owner_files', 'owner_role_rows', 'wa_partd_prescriber_2024']
ROLES_H = ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'owner_pac_id', 'owner_name_as_published', 'names_agree',
           'owner_file', 'owner_file_release', 'enrollment_id', 'facility_ccn', 'facility_name_as_published', 'facility_city',
           'facility_enrollment_state', 'role_code', 'role_text', 'title_as_published', 'association_date',
           'percentage_ownership', 'link', 'visibility']
os.makedirs(OUT, exist_ok=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def opened(name):
    enc = 'utf-8-sig' if name == NH else ('utf-8' if name in UTF8 else 'cp1252')
    return open(os.path.join(IN, name), encoding=enc, errors='strict', newline='')


def table(name):
    with opened(name) as fh:
        rd = csv.reader(fh)
        head = next(rd)
        return head, [tuple(r) for r in rd]


# G01: every input is the pinned file
in_sha = {f: sha(os.path.join(IN, f)) for f in K['inputs']['input_sha256']}
g01 = in_sha == K['inputs']['input_sha256']
if not g01:
    raise SystemExit('an input fingerprint differs from the key: ' + ', '.join(f for f in in_sha if in_sha[f] != K['inputs']['input_sha256'][f]))

# 1. owner and enrollment files as tuples with column positions
own, oc, enr = {}, {}, {}
for k in ORDER:
    h, rs = table(OWN[k])
    oc[k] = {c: i for i, c in enumerate(h)}
    own[k] = rs
    eh, ers = table(ENR[k])
    ei = {c: i for i, c in enumerate(eh)}
    enr[k] = {r[ei['ENROLLMENT ID']]: (r[ei['CCN']], r[ei['CITY']], r[ei['ENROLLMENT STATE']]) for r in ers}
col = lambda k, r, c: r[oc[k][c]]
ind = {k: [r for r in own[k] if col(k, r, 'TYPE - OWNER') == 'I'] for k in ORDER}
pacs = {col(k, r, 'ASSOCIATE ID - OWNER') for k in ORDER for r in ind[k]}

# 2. enrollment extract, streamed
pac_npi, pac_types, pac_states = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
ppef_rows = 0
with opened(PPEF) as fh:
    rd = csv.reader(fh)
    ph = {c: i for i, c in enumerate(next(rd))}
    iN, iP, iT, iS = ph['NPI'], ph['PECOS_ASCT_CNTL_ID'], ph['PROVIDER_TYPE_DESC'], ph['STATE_CD']
    for r in rd:
        ppef_rows += 1
        if r[iP] in pacs and r[iN]:
            pac_npi[r[iP]].add(r[iN]); pac_types[r[iP]].add(r[iT]); pac_states[r[iP]].add(r[iS])

ph_, pdr = table(PD)
pi = {c: i for i, c in enumerate(ph_)}
pd = {r[pi['Prscrbr_NPI']]: r for r in pdr}
norm = lambda f, l: ' '.join((f + ' ' + l).upper().split())

# 3. national bridge file
files_of, nrows = collections.defaultdict(list), collections.Counter()
for k in ORDER:
    for r in ind[k]:
        p = col(k, r, 'ASSOCIATE ID - OWNER')
        if k not in files_of[p]:
            files_of[p].append(k)
        nrows[p] += 1
with open(os.path.join(OUT, BRIDGE_F), 'w', encoding='utf-8', newline='') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(BRIDGE_H)
    for p in sorted(pac_npi):
        for n in sorted(pac_npi[p]):
            w.writerow([p, n, '; '.join(sorted(pac_types[p])), ';'.join(sorted(pac_states[p])), ';'.join(files_of[p]),
                        nrows[p], 'yes' if n in pd else 'no'])

# 4. WA prescriber roles file
out = []
for fi, k in enumerate(ORDER):
    for r in ind[k]:
        p = col(k, r, 'ASSOCIATE ID - OWNER')
        for n in pac_npi.get(p, ()):
            if n not in pd:
                continue
            q = pd[n]
            ccn, city, st = enr[k][col(k, r, 'ENROLLMENT ID')]
            first, mid, last = (col(k, r, c).strip() for c in ('FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER'))
            agree = norm(col(k, r, 'FIRST NAME - OWNER'), col(k, r, 'LAST NAME - OWNER')) == norm(q[pi['Prscrbr_First_Name']], q[pi['Prscrbr_Last_Org_Name']])
            out.append(((n, fi, col(k, r, 'ENROLLMENT ID'), col(k, r, 'ROLE CODE - OWNER')), [
                n, q[pi['Prscrbr_First_Name']] + ' ' + q[pi['Prscrbr_Last_Org_Name']], q[pi['Prscrbr_Type']], p,
                ' '.join(x for x in (first, mid, last) if x), 'yes' if agree else 'no', k, REL[k], col(k, r, 'ENROLLMENT ID'),
                ccn, col(k, r, 'ORGANIZATION NAME'), city, st, col(k, r, 'ROLE CODE - OWNER'), col(k, r, 'ROLE TEXT - OWNER'),
                col(k, r, 'TITLE - OWNER'), col(k, r, 'ASSOCIATION DATE - OWNER'), col(k, r, 'PERCENTAGE OWNERSHIP'),
                'official_id_pac_npi', 'public']))
out.sort(key=lambda t: t[0])
with open(os.path.join(OUT, ROLES_F), 'w', encoding='utf-8', newline='') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(ROLES_H)
    w.writerows(r for _, r in out)


# 5. read both files back and measure from them
def back(name):
    with open(os.path.join(OUT, name), encoding='utf-8', newline='') as fh:
        rd = csv.reader(fh)
        return next(rd), [r for r in rd]


bh, B = back(BRIDGE_F)
rh, R = back(ROLES_F)
canon = lambda rows: hashlib.sha256('\n'.join(sorted('\t'.join(r) for r in rows)).encode()).hexdigest()
ix = {c: i for i, c in enumerate(rh)}
g = lambda r, c: r[ix[c]]
b_npi = collections.Counter(r[1] for r in B)
measured = {}
measured['P01_owner_files'] = {k: {
    'release': REL[k], 'rows': len(own[k]), 'individual_rows': len(ind[k]),
    'organization_rows': sum(1 for r in own[k] if col(k, r, 'TYPE - OWNER') == 'O'),
    'individual_pac_ids': len({col(k, r, 'ASSOCIATE ID - OWNER') for r in ind[k]}),
    'individual_pac_ids_with_npi': len({r[0] for r in B if k in r[4].split(';')}),
    'rows_whose_enrollment_is_missing_from_the_enrollment_file': sum(1 for r in own[k] if col(k, r, 'ENROLLMENT ID') not in enr[k]),
    'duplicate_enrollment_owner_role_keys': len(ind[k]) - len({(col(k, r, 'ENROLLMENT ID'), col(k, r, 'ASSOCIATE ID - OWNER'), col(k, r, 'ROLE CODE - OWNER')) for r in ind[k]}),
} for k in ORDER}
measured['P02_bridge_national'] = {
    'individual_pac_ids_all_files': len(pacs), 'rows': len(B), 'pac_ids': len({r[0] for r in B}),
    'pac_ids_with_more_than_one_npi': sum(1 for v in collections.Counter(r[0] for r in B).values() if v > 1),
    'npis_reached_from_more_than_one_pac_id': sum(1 for v in b_npi.values() if v > 1),
    'rows_whose_npi_is_a_wa_partd_2024_prescriber': sum(1 for r in B if r[6] == 'yes'),
    'pac_ids_in_more_than_one_owner_file': sum(1 for r in B if ';' in r[4]),
    'canonical_sha256': canon(B)}
measured['P03_wa_prescriber_roles'] = {
    'rows': len(R), 'prescribers': len({g(r, 'prescriber_npi') for r in R}), 'owner_pac_ids': len({g(r, 'owner_pac_id') for r in R}),
    'facilities_by_enrollment': len({(g(r, 'owner_file'), g(r, 'enrollment_id')) for r in R}),
    'facility_states': dict(sorted(collections.Counter(g(r, 'facility_enrollment_state') for r in R).items())),
    'by_file_rows_prescribers': {k: [sum(1 for r in R if g(r, 'owner_file') == k), len({g(r, 'prescriber_npi') for r in R if g(r, 'owner_file') == k})] for k in ORDER},
    'wa_facility_rows_prescribers': [sum(1 for r in R if g(r, 'facility_enrollment_state') == 'WA'),
                                     len({g(r, 'prescriber_npi') for r in R if g(r, 'facility_enrollment_state') == 'WA'})],
    'rows_names_agree_no': sum(1 for r in R if g(r, 'names_agree') == 'no'),
    'prescribers_with_a_row_whose_names_do_not_agree': len({g(r, 'prescriber_npi') for r in R if g(r, 'names_agree') == 'no'}),
    'roles': dict(sorted(collections.Counter(g(r, 'role_text') for r in R).items())),
    'canonical_sha256': canon(R), 'order_sha256': hashlib.sha256('\n'.join('\t'.join(r) for r in R).encode()).hexdigest()}
bridge_pac_npi = {r[0]: r[1] for r in B}
wa_pd_pacs = {r[0] for r in B if r[6] == 'yes'}
measured['P04_wa_enrolled_facility_people'] = {}
for k in ORDER:
    w_ = [r for r in ind[k] if enr[k][col(k, r, 'ENROLLMENT ID')][2] == 'WA']
    people = {col(k, r, 'ASSOCIATE ID - OWNER') for r in w_}
    measured['P04_wa_enrolled_facility_people'][k] = {
        'rows': len(w_), 'people': len(people), 'enrollments': len({col(k, r, 'ENROLLMENT ID') for r in w_}),
        'people_with_npi': len(people & bridge_pac_npi.keys()), 'people_who_are_wa_partd_2024_prescribers': len(people & wa_pd_pacs)}


def name_check(rows_by_file):
    """Counted once per prescriber, in the key's order; never written as rows."""
    names = collections.defaultdict(list)
    for n, q in pd.items():
        names[norm(q[pi['Prscrbr_First_Name']], q[pi['Prscrbr_Last_Org_Name']])].append(n)
    same, nobr, other, pairs = set(), set(), set(), set()
    for k, rows_ in rows_by_file:
        for r in rows_:
            p = col(k, r, 'ASSOCIATE ID - OWNER')
            for n in names.get(norm(col(k, r, 'FIRST NAME - OWNER'), col(k, r, 'LAST NAME - OWNER')), ()):
                linked = bridge_pac_npi.get(p)
                if linked == n:
                    same.add(n)
                elif linked is None:
                    nobr.add(n); pairs.add((n, p))
                else:
                    other.add(n)
    lead = nobr - same
    ruled = other - same - nobr
    return [len(same | nobr | other), len(same), len(ruled), len(lead), len({x for x in pairs if x[0] in lead})], {x for x in pairs if x[0] in lead}


measured['P05_name_check_counted_only'] = {
    'wa_prescribers_sharing_a_name / id_confirmed / ruled_out_by_id / no_id_bridge / no_id_pairs': name_check([(k, ind[k]) for k in ORDER])[0]}

# R01 psychiatric hospitals = mental health v6
_, pos_rows = table(POS)
posh = table(POS)[0]
pc = {c: i for i, c in enumerate(posh)}
psy_ccn = {r[pc['PRVDR_NUM']] for r in pos_rows if r[pc['PRVDR_CTGRY_CD']] == '01' and r[pc['PRVDR_CTGRY_SBTYP_CD']] in ('04', '24', '25')}
psy = [r for r in ind['hospital'] if enr['hospital'][col('hospital', r, 'ENROLLMENT ID')][0] in psy_ccn]
psy_pacs = {col('hospital', r, 'ASSOCIATE ID - OWNER') for r in psy}
psy_links = [r for r in R if g(r, 'owner_file') == 'hospital' and g(r, 'facility_ccn') in psy_ccn]
t59, psy_leads = name_check([('hospital', psy)])
measured['R01_psych_hospitals_equal_mental_health_v6'] = {
    'T58': [len(psy_pacs), len(psy_pacs & bridge_pac_npi.keys()), len({g(r, 'prescriber_npi') for r in psy_links}), len(psy_links)],
    'T59': t59,
    'id_link_pairs_sha256': hashlib.sha256('\n'.join(sorted(f"{g(r, 'prescriber_npi')}|{g(r, 'owner_pac_id')}|{g(r, 'enrollment_id')}|{g(r, 'role_code')}" for r in psy_links)).encode()).hexdigest(),
    'lead_pairs_sha256': hashlib.sha256('\n'.join(sorted(f'{n}|{p}' for n, p in psy_leads)).encode()).hexdigest(),
    'reference': E['R01_psych_hospitals_equal_mental_health_v6']['reference']}

# R02 WA homes = elder-care T65
nhh, nhr = table(NH)
ni = {c: i for i, c in enumerate(nhh)}
homes = {r[ni['CMS Certification Number (CCN)']] for r in nhr if r[ni['State']] == 'WA'}
hr = [r for r in ind['snf'] if enr['snf'][col('snf', r, 'ENROLLMENT ID')][0] in homes]
hc = lambda r: enr['snf'][col('snf', r, 'ENROLLMENT ID')][0]
it = [r for r in hr if col('snf', r, 'ROLE CODE - OWNER') in ('34', '35', '85', '86')]
hp = {col('snf', r, 'ASSOCIATE ID - OWNER') for r in hr}
measured['R02_wa_homes_equal_elder_care_T65'] = {
    'T65': [len(hr), len(hp), len({hc(r) for r in hr}), len(it), len({col('snf', r, 'ASSOCIATE ID - OWNER') for r in it}),
            len({hc(r) for r in it}), sum(1 for r in hr if not (col('snf', r, 'FIRST NAME - OWNER').strip() or col('snf', r, 'LAST NAME - OWNER').strip()))],
    'wa_homes_in_provider_file': len(homes), 'people_with_npi': len(hp & bridge_pac_npi.keys()),
    'people_who_are_wa_partd_2024_prescribers': len(hp & wa_pd_pacs),
    'reference': E['R02_wa_homes_equal_elder_care_T65']['reference']}
grade = {k: measured[k] == E[k] for k in E if not k.startswith('G0')}
grade['G01_input_sha256'] = g01

# 6. traps
recheck = collections.defaultdict(set)
want = {(g(r, 'owner_pac_id'), g(r, 'prescriber_npi')) for r in R}
want_p = {p for p, _ in want}
with opened(PPEF) as fh:
    rd = csv.reader(fh); next(rd)
    for r in rd:
        if r[iP] in want_p:
            recheck[r[iP]].add(r[iN])
org_pacs = {col(k, r, 'ASSOCIATE ID - OWNER') for k in ORDER for r in own[k] if col(k, r, 'TYPE - OWNER') == 'O'}
ind_pacs = pacs
BAD = re.compile(r'address|zip|street|phone|rank|score|risk|flag|verdict|suspicious', re.I)
traps = {
    'every roles row re-verifies against the enrollment extract': all(n in recheck[p] for p, n in want),
    'every (owner_pac_id, npi) in the roles file is a row of the national bridge file': want <= {(r[0], r[1]) for r in B},
    'no organization owner in either file: every PAC ID written is an owner-file individual': {r[0] for r in B} <= ind_pacs and want_p <= ind_pacs,
    'no row joined by name: every roles row carries the official-ID label and its PAC ID links to its NPI': all(
        g(r, 'link') == 'official_id_pac_npi' and bridge_pac_npi.get(g(r, 'owner_pac_id')) == g(r, 'prescriber_npi') for r in R),
    'no column name with address, zip, street, phone, rank, score, risk, flag, verdict or suspicious': not any(BAD.search(c) for c in bh + rh),
    'files sorted as defined': [(r[0], r[1]) for r in B] == sorted((r[0], r[1]) for r in B)
                               and [(g(r, 'prescriber_npi'), ORDER.index(g(r, 'owner_file')), g(r, 'enrollment_id'), g(r, 'role_code')) for r in R]
                               == sorted((g(r, 'prescriber_npi'), ORDER.index(g(r, 'owner_file')), g(r, 'enrollment_id'), g(r, 'role_code')) for r in R),
}
# the bridge file's columns hold only IDs, CMS provider-type text, state codes, file names, counts and yes/no
traps['no names in the national bridge file'] = bh == BRIDGE_H and all(
    re.fullmatch(r'\d{10}', r[0]) and re.fullmatch(r'\d{10}', r[1]) and re.fullmatch(r'[A-Z]{2}(;[A-Z]{2})*', r[3] or 'XX')
    and set(r[4].split(';')) <= set(ORDER) and r[5].isdigit() and r[6] in ('yes', 'no') for r in B)
traps['organization PAC IDs that also appear as individuals (counted, not an error)'] = len(org_pacs & ind_pacs)

result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'graded': grade, 'passed': sum(grade.values()),
          'of': len(grade), 'traps_checked': traps, 'measured': measured, 'ppef_rows': ppef_rows,
          'inputs_sha256': in_sha}

# 7. tools and reference
os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
for p in (os.path.abspath(__file__), os.path.join(os.path.dirname(KEY), 'owner_prescriber_id_bridge_recount_v1.py')):
    shutil.copyfile(p, os.path.join(OUT, 'tools', os.path.basename(p)))
os.makedirs(os.path.join(OUT, 'reference'), exist_ok=True)
shutil.copyfile(KEY, os.path.join(OUT, 'reference', os.path.basename(KEY)))
for f in sorted(os.listdir(REF)):
    shutil.copyfile(os.path.join(REF, f), os.path.join(OUT, 'reference', f))

# 8. replay: every file but lane-result.json byte for byte against an earlier build
if REPLAY:
    mine = sorted(os.path.relpath(os.path.join(d, f), OUT) for d, _, fs in os.walk(OUT) for f in fs if f not in ('lane-result.json', 'SHA256SUMS', 'README.md'))
    theirs = sorted(os.path.relpath(os.path.join(d, f), REPLAY) for d, _, fs in os.walk(REPLAY) for f in fs if f not in ('lane-result.json', 'SHA256SUMS', 'README.md'))
    same = mine == theirs and all(sha(os.path.join(OUT, f)) == sha(os.path.join(REPLAY, f)) for f in mine)
    prev = json.load(open(os.path.join(REPLAY, 'lane-result.json'), encoding='utf-8'))
    same = same and {k: v for k, v in prev.items() if k != 'replay_compared_with'} == json.loads(json.dumps({k: v for k, v in result.items()}, ensure_ascii=False))
    result['replay_compared_with'] = os.path.basename(os.path.normpath(REPLAY))
    result['graded']['G02_replay'] = same
    result['passed'] = sum(result['graded'].values()); result['of'] = len(result['graded'])
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
print(json.dumps({'passed': result['passed'], 'of': result['of'], 'failed': [k for k, v in result['graded'].items() if not v], 'traps': traps}, indent=1))
