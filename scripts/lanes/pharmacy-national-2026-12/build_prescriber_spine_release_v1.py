#!/usr/bin/env python3
"""Prescriber spine release: the owner-file roles of Part D prescribers, filed by the FACILITY's enrollment state.

Why: Alexander, 2026-12-21 06:13 UTC: "roaming doctors ... We need to make sure that all of these files are able to be
cross-correlated across every state line." The national release (national-2026-12-v1) files each role under the
prescriber's Part D state. This release files the same roles under the state where the facility is enrolled, and lists
every facility enrolled there in CMS's six Enrollments files, so a state's bundle can show who holds a role at its
facilities, whatever state the prescriber's Part D record sits in.

Key: US_PHARMACY_STATE_BUNDLES_KEY_v0.4.json (atlas 2a0b768), committed before this builder. Rule owner: the Prism lane's
key explorer-prescriber-spine v0.3, items P14 to P20.

Nothing is joined by name. The role rows are read from the pinned national release; this builder adds the prescriber's
Part D code as its own column, and never changes one of the national release's twenty columns.

Usage: python3 -I build_prescriber_spine_release_v1.py <pharmacy-lane dir> <hospital enrollments csv> <key v0.4 json> <out dir>
Undo: delete the out dir. No other folder is written.
"""
import collections, csv, gzip, hashlib, json, os, sys

L, HENR, KEYP, OUT = sys.argv[1:5]
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(L, 'raw-inputs', '2026-12')
REL = os.path.join(L, 'national-2026-12-v1')
KEY = json.load(open(KEYP, encoding='utf-8'))
assert KEY['key_version'] == '0.4'
DEF, EXP = KEY['definitions']['prescriber_spine'], KEY['expected']['prescriber_spine']
J = KEY['definitions']['jurisdictions']
M = set(J)
csv.field_size_limit(1 << 30)
BRIDGE_KEY = json.load(open(os.path.join(HERE, '..', '..', '..', 'docs', 'keys', 'pharmacy-lane', 'OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1.json'), encoding='utf-8'))
ENR_PINS = BRIDGE_KEY['inputs']['input_sha256']
ENR_REL = {k: v['release'] for k, v in BRIDGE_KEY['inputs']['owner_files'].items()}
ORDER = ['hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc']
ENRF = {'hospital': (HENR, 'utf-8'), 'snf': (os.path.join(RAW, 'cms-enrollment', 'SNF_Enrollments_2026.11.12.csv'), 'utf-8'),
        'hha': (os.path.join(RAW, 'cms-owners', 'HHA_Enrollments_2026.09.29.csv'), 'cp1252'),
        'hospice': (os.path.join(RAW, 'cms-owners', 'Hospice_Enrollments_2026.09.29.csv'), 'cp1252'),
        'fqhc': (os.path.join(RAW, 'cms-owners', 'FQHC_Enrollments_2026.09.29.csv'), 'cp1252'),
        'rhc': (os.path.join(RAW, 'cms-owners', 'RHC_Enrollments_2026.09.29.csv'), 'cp1252')}
PARTD = os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz')
PARTD_PIN = '57f3d5dcb4e5e3a335399d01e064f47f527127c9b56ca4985158413780ba04a8'
ROLE_COLS = DEF['release']['state_files']['<st>/<st>-prescriber-owner-roles-by-facility-state.csv']
POP_COLS = DEF['release']['state_files']['<st>/<st>-facility-enrollments-six-files.csv']
NAT20 = ROLE_COLS[:20]


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 22), b''):
            h.update(x)
    return h.hexdigest()


def write_csv(path, cols, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


def read_csv(path, enc='utf-8'):
    with open(path, newline='', encoding=enc) as fh:
        rd = csv.reader(fh)
        return next(rd), list(rd)


# 0. inputs match their pins ------------------------------------------------------------------------------------------
REL_PINS = dict(reversed(line.split()) for line in open(os.path.join(HERE, 'national-release-pins.sha256'), encoding='utf-8') if line.strip())
if sha(os.path.join(REL, 'SHA256SUMS')) != REL_PINS['SHA256SUMS']:
    raise SystemExit('national release SHA256SUMS differs from its pin')
rel_sums = dict(reversed(line.rstrip('\n').split('  ', 1)) for line in open(os.path.join(REL, 'SHA256SUMS'), encoding='utf-8') if line.strip())
if sha(PARTD) != PARTD_PIN:
    raise SystemExit('Part D file differs from its pin')
for k in ORDER:
    if sha(ENRF[k][0]) != ENR_PINS[os.path.basename(ENRF[k][0])]:
        raise SystemExit('Enrollments file differs from its pin: ' + ENRF[k][0])

# 1. the role rows of the national release, each with the Part D code its file states ------------------------------------
roles = []   # (part d code, row of 20)
for st in J:
    rel_p = f'{st.lower()}/{st.lower()}-prescriber-owner-roles-official-id.csv'
    p = os.path.join(REL, rel_p)
    if sha(p) != rel_sums[rel_p]:
        raise SystemExit('national release file differs from its SHA256SUMS line: ' + rel_p)
    h, rr = read_csv(p)
    assert h == NAT20, h
    roles += [(st, r) for r in rr]
rel_p = 'national/us-prescriber-owner-roles-codes-without-a-bundle.csv'
if sha(os.path.join(REL, rel_p)) != rel_sums[rel_p]:
    raise SystemExit('national release file differs from its SHA256SUMS line: ' + rel_p)
h, nb = read_csv(os.path.join(REL, rel_p))
assert h == NAT20
need = {r[0] for r in nb}
code = {}
with gzip.open(PARTD, 'rt', encoding='utf-8-sig', newline='') as fh:   # the Part D code of the prescribers filed under codes without a bundle
    for r in csv.DictReader(fh):
        if r['Prscrbr_NPI'] in need and r['Prscrbr_Ent_Cd'] == 'I':
            code[r['Prscrbr_NPI']] = r['Prscrbr_State_Abrvtn']
assert set(code) == need and not (set(code.values()) & M), code
roles += [(code[r[0]], r) for r in nb]
c = {n: i for i, n in enumerate(NAT20)}

# 2. the population: every enrollment in the six Enrollments files -------------------------------------------------------
pop = collections.defaultdict(list)   # state -> rows
enr = {}
for k in ORDER:
    p, enc = ENRF[k]
    with open(p, encoding=enc, newline='') as fh:
        for r in csv.DictReader(fh):
            e, ccn, st = r['ENROLLMENT ID'], r['CCN'].strip(), r['ENROLLMENT STATE'].strip().upper()
            if e in enr:
                raise SystemExit('enrollment ID repeated: ' + e)
            ent, system = (ccn, 'cms_ccn') if ccn else (e, 'cms_pecos_enrollment_id')
            enr[e] = (k, ccn, st, ent, system)
            pop[st].append([ent, system, e, ccn, k, ENR_REL[k], r['ORGANIZATION NAME'], r['DOING BUSINESS AS NAME'], r['PROVIDER TYPE TEXT'], r['NPI'], r['CITY'], st])
for st, rr in pop.items():
    if len({r[0] for r in rr}) != len(rr):
        raise SystemExit('facility_entity_id repeats inside ' + st)

# 3. file each role by the facility's enrollment state -------------------------------------------------------------------
by_state = collections.defaultdict(list)
for pd_code, r in roles:
    k, ccn, st, ent, system = enr[r[c['enrollment_id']]]
    if (k, ccn, st) != (r[c['owner_file']], r[c['facility_ccn']].strip(), r[c['facility_enrollment_state']].strip().upper()):
        raise SystemExit('a role row disagrees with the Enrollments file: ' + r[c['enrollment_id']])
    by_state[st].append(((r[0], ORDER.index(k), r[c['enrollment_id']], r[c['role_code']]), r + [pd_code, 'yes' if pd_code in M else 'no', ent, system, 'owner_file_role']))
n_roles = collections.Counter()
for st, rr in by_state.items():
    rr.sort(key=lambda t: t[0])
    if len({t[0] for t in rr}) != len(rr):
        raise SystemExit('a role repeats in ' + st)
    for _, r in rr:
        n_roles[(st, r[c['enrollment_id']])] += 1

sdir = lambda st: os.path.join(OUT, st.lower())
tot_rows = []
for st in J:
    rr = [r for _, r in by_state.get(st, [])]
    write_csv(os.path.join(sdir(st), f'{st.lower()}-prescriber-owner-roles-by-facility-state.csv'), ROLE_COLS, rr)
    pp = sorted(pop[st], key=lambda r: r[0])
    write_csv(os.path.join(sdir(st), f'{st.lower()}-facility-enrollments-six-files.csv'), POP_COLS, [r + [n_roles[(st, r[2])]] for r in pp])
    tot_rows.append([st, len(rr), len({r[0] for r in rr}), len({r[c['enrollment_id']] for r in rr}), len(pp)] + [sum(1 for r in pp if r[4] == k) for k in ORDER]
                    + [sum(1 for r in rr if r[20] == st), sum(1 for r in rr if r[20] != st and r[20] in M), sum(1 for r in rr if r[20] not in M), len({r[0] for r in rr if r[20] != st})])
NOS = sorted(s for s in pop if s not in M)
write_csv(os.path.join(OUT, 'national', 'us-prescriber-owner-roles-at-facilities-with-no-bundle.csv'), ROLE_COLS, [r for s in NOS for _, r in by_state.get(s, [])])
write_csv(os.path.join(OUT, 'national', 'us-facility-enrollments-with-no-bundle.csv'), POP_COLS, [r + [n_roles[(s, r[2])]] for s in NOS for r in sorted(pop[s], key=lambda r: r[0])])
write_csv(os.path.join(OUT, 'national', 'us-prescriber-spine-by-facility-state.csv'),
          ['facility_enrollment_state', 'roles', 'prescribers', 'facilities_with_a_role', 'enrollments_in_the_six_files'] + ['enrollments_' + k for k in ORDER]
          + ['roles_part_d_code_same_state', 'roles_part_d_code_another_state_with_a_bundle', 'roles_part_d_code_without_a_bundle', 'prescribers_whose_part_d_code_is_not_this_state'], tot_rows)
assert set(by_state) <= set(pop)

# 4. grade the written files against the key (read back from disk) -------------------------------------------------------
checks = []


def chk(cid, what, got, want):
    checks.append({'id': cid, 'what': what, 'pass': got == want, 'measured': got, 'expected': want})


allrows = []
per_ok, per_bad = 0, []
for st in J:
    _, rr = read_csv(os.path.join(sdir(st), f'{st.lower()}-prescriber-owner-roles-by-facility-state.csv'))
    _, pp = read_csv(os.path.join(sdir(st), f'{st.lower()}-facility-enrollments-six-files.csv'))
    allrows += rr
    e = EXP['per_state'][st]
    got = {'T20': [len(rr), len({r[0] for r in rr}), len({r[c['enrollment_id']] for r in rr})],
           'T21': [len(pp)] + [sum(1 for r in pp if r[4] == k) for k in ORDER],
           'T22': [sum(1 for r in rr if r[20] == st), sum(1 for r in rr if r[20] != st and r[20] in M), sum(1 for r in rr if r[20] not in M), len({r[0] for r in rr if r[20] != st})],
           'rows_by_owner_file': {k: sum(1 for r in rr if r[c['owner_file']] == k) for k in sorted(ORDER)},
           'rows_names_agree_no': sum(1 for r in rr if r[c['names_agree']] != 'yes'), 'rows_blank_ccn': sum(1 for r in rr if not r[c['facility_ccn']].strip()),
           'blank_ccn_enrollments_in_population': sum(1 for r in pp if not r[3].strip()),
           'part_d_codes_without_a_bundle': dict(sorted(collections.Counter(r[20] for r in rr if r[20] not in M).items()))}
    ok = all(got[k] == e[k] for k in got) and all(r[c['facility_enrollment_state']] == st for r in rr) and all(r[11] == st for r in pp) \
        and sum(int(r[12]) for r in pp) == len(rr) and {r[22] for r in rr} <= {r[0] for r in pp} and [r[0] for r in pp] == sorted(r[0] for r in pp) \
        and all((r[23] == 'cms_ccn') == bool(r[c['facility_ccn']].strip()) and r[24] == 'owner_file_role' and (r[21] == 'yes') == (r[20] in M) for r in rr)
    per_ok += ok
    if not ok:
        per_bad.append(st)
chk('S01', 'each of the 53 state folders equals its key line (T20, T21, T22, rows by owner file, names_agree no, blank CCN) and is internally consistent', [per_ok, per_bad], [len(J), []])
_, no_r = read_csv(os.path.join(OUT, 'national', 'us-prescriber-owner-roles-at-facilities-with-no-bundle.csv'))
_, no_p = read_csv(os.path.join(OUT, 'national', 'us-facility-enrollments-with-no-bundle.csv'))
got_no = {s: {'roles': sum(1 for r in no_r if r[c['facility_enrollment_state']] == s), 'prescribers': len({r[0] for r in no_r if r[c['facility_enrollment_state']] == s}),
              'population': sum(1 for r in no_p if r[11] == s)} for s in NOS}
chk('S02', 'facility states with no bundle (AS, MP, VI): roles, prescribers, population', got_no, EXP['no_slice'])
N = EXP['national']
chk('S03', 'national, distinct in the whole record set: [roles in the 53, prescribers, facilities with a role, roles with no bundle, roles all, prescribers all, facilities all]',
    [len(allrows), len({r[0] for r in allrows}), len({r[c['enrollment_id']] for r in allrows}), len(no_r), len(allrows) + len(no_r),
     len({r[0] for r in allrows + no_r}), len({r[c['enrollment_id']] for r in allrows + no_r})],
    [N['roles_in_the_53_bundles'], N['prescribers_in_the_53_bundles'], N['facilities_with_a_role_in_the_53_bundles'], N['roles_with_no_bundle'], N['roles_all'], N['prescribers_all'], N['facilities_with_a_role_all']])
chk('S04', 'rows where the Part D code differs from the facility state, names_agree no, blank CCN',
    [sum(1 for r in allrows if r[20] != r[c['facility_enrollment_state']]), sum(1 for r in allrows if r[c['names_agree']] != 'yes'), sum(1 for r in allrows if not r[c['facility_ccn']].strip())],
    [N['rows_where_part_d_code_differs_from_facility_state'], N['rows_names_agree_no'], N['rows_blank_ccn']])
f53 = [r for r in allrows + no_r if r[20] in M]
home, fst = collections.defaultdict(set), collections.defaultdict(set)
for r in f53:
    home[r[0]].add(r[20]); fst[r[0]].add(r[c['facility_enrollment_state']])
O = N['over_the_53_part_d_state_files']
chk('S05', 'over the 53 Part D state files: [roles, prescribers, with a facility state outside their Part D state, with roles in two or more facility states, with every role outside]',
    [len(f53), len(home), sum(1 for n in home if any(s not in home[n] for s in fst[n])), sum(1 for n in home if len(fst[n]) >= 2), sum(1 for n in home if not (fst[n] & home[n]))],
    [O['roles'], O['prescribers'], O['prescribers_with_a_facility_state_other_than_part_d_state'], O['prescribers_with_roles_in_two_or_more_facility_states'], O['prescribers_with_every_role_outside_part_d_state']])
chk('S06', "trap: the first twenty columns of every row equal the national release's row for the same role (compared as whole rows, both ways)",
    sorted(tuple(r[:20]) for r in allrows + no_r) == sorted(tuple(r) for _, r in roles), True)
chk('S07', 'trap: every row is official_id_pac_npi and public; no role repeats', [sorted({r[c['link']] for r in allrows + no_r}), sorted({r[c['visibility']] for r in allrows + no_r}),
                                                                             len({(r[0], r[c['owner_file']], r[c['enrollment_id']], r[c['role_code']]) for r in allrows + no_r}) == len(allrows) + len(no_r)],
    [['official_id_pac_npi'], ['public'], True])
chk('S08', 'trap: no rank, score, rate or ratio column in any file', sorted(x for x in ROLE_COLS + POP_COLS if any(w in x.lower() for w in ('rank', 'score', 'rate', 'ratio', 'percentile', 'median'))), [])
chk('S09', 'population of the 53 and of all codes', [sum(t[4] for t in tot_rows), sum(t[4] for t in tot_rows) + len(no_p)], [N['population_in_the_53_bundles'], N['population_all_codes']])
result = {'release': 'prescriber-spine-2026-12-v1', 'key': os.path.basename(KEYP), 'key_sha256': sha(KEYP), 'builder_sha256': sha(os.path.abspath(__file__)),
          'national_release_SHA256SUMS': REL_PINS['SHA256SUMS'], 'inputs_sha256': {os.path.basename(ENRF[k][0]): ENR_PINS[os.path.basename(ENRF[k][0])] for k in ORDER} | {os.path.basename(PARTD): PARTD_PIN},
          'passed': sum(x['pass'] for x in checks), 'of': len(checks), 'checks': checks}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True)
files = sorted(os.path.relpath(os.path.join(dp, f), OUT) for dp, _, fs_ in os.walk(OUT) for f in fs_ if f not in ('SHA256SUMS', 'lane-result.json', 'README.md'))
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for f in files:
        fh.write(f'{sha(os.path.join(OUT, f))}  {f}\n')
print(json.dumps({'passed': result['passed'], 'of': result['of'], 'failed': [x['id'] for x in checks if not x['pass']], 'files': len(files),
                  'SHA256SUMS': sha(os.path.join(OUT, 'SHA256SUMS'))}))
sys.exit(0 if result['passed'] == result['of'] else 1)
