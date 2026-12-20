#!/usr/bin/env python3
"""Independent recount for the US mental health federal slice key v0.2.

Changes from v0.1 (key_recount_us_v0.1.py, kept beside this file):
- N19 follows the key's own written rule, "one public official_id row per LEIE record and one per Part D record
  of the same NPIs": LEIE rows + distinct NPIs. v0.1 counted 2 x distinct NPIs, which differs wherever one NPI has
  more than one LEIE row (CA 58 rows for 57 NPIs, TX 31 for 29). The template slices showed the difference.
- slim_entities: the slim index lists only the roster CCNs and the entities a spine row points to (explorer lane's ask):
  roster CCNs + the distinct NPIs on the exclusion list (owner spine rows point to roster CCNs).

Reads the raw federal files only (no bundle, no builder) and writes, for every jurisdiction with
an active Medicare-certified inpatient psychiatric place (an active psychiatric hospital, or an
active general or critical access hospital with psychiatric unit beds), the values a state slice
built from those files must show. Also writes the national figures for the roll-up and the WA
figures that the template must reproduce from WA bundle v10.

Usage: python3 -I key_recount_us_v0.2.py <inputs.json> <out.json>
inputs.json maps: pos, iqies, ipf, ipfs, ipfn, enr, own, qcor_rows (jsonl: header line, then rows,
cut from the QCOR xlsx by qcor_us_extract.py), partd, leie.
"""
import csv, collections, hashlib, json, sys
csv.field_size_limit(10 ** 9)
P = json.load(open(sys.argv[1]))
PSY = {'04', '24', '25'}
def rd(path, enc):
    with open(path, encoding=enc, newline='') as fh:
        yield from csv.DictReader(fh)
def num(x):
    x = (x or '').strip()
    return int(x) if x.isdigit() else 0
def sha_list(xs):
    return hashlib.sha256('\n'.join(sorted(xs)).encode()).hexdigest()

# POS hospital file: psychiatric hospitals (all statuses) and active hospitals with psychiatric unit beds
psych, unit = {}, {}
for r in rd(P['pos'], 'latin-1'):
    if r['PRVDR_CTGRY_CD'] != '01':
        continue
    if r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
        psych[r['PRVDR_NUM']] = r
    elif r['PGM_TRMNTN_CD'] == '00' and num(r['PSYCH_UNIT_BED_CNT']) > 0:
        unit[r['PRVDR_NUM']] = r
active = {c: r for c, r in psych.items() if r['PGM_TRMNTN_CD'] == '00'}
J = sorted({r['STATE_CD'] for r in active.values()} | {r['STATE_CD'] for r in unit.values()})

# iQIES POS: psychiatric residential treatment facilities (provider type 4)
prtf = [r for r in rd(P['iqies'], 'latin-1') if r['prvdr_type_id'] == '4']

# IPF quality (facility rows, state rows, national row)
ipf = list(rd(P['ipf'], 'utf-8-sig'))
ipfs = {r['State']: r for r in rd(P['ipfs'], 'utf-8-sig')}

# enrollments and owners (active psychiatric hospitals only, as in the WA line)
enr = [r for r in rd(P['enr'], 'utf-8-sig') if r['CCN'] in psych]
eid2ccn = {r['ENROLLMENT ID']: r['CCN'] for r in enr}
own = [r for r in rd(P['own'], 'utf-8-sig') if r['ENROLLMENT ID'] in eid2ccn and eid2ccn[r['ENROLLMENT ID']] in active]

# QCOR rows at roster CCNs
with open(P['qcor_rows'], encoding='utf-8') as fh:
    QH = json.loads(fh.readline())['header']
    qrows = [dict(zip(QH, json.loads(l))) for l in fh]
qn = lambda t: int(t[1:]) if (t or '')[:1] == 'A' and t[1:].isdigit() else -1
FAM = [lambda t: 154 <= qn(t) <= 214, lambda t: 489 <= qn(t) <= 509, lambda t: t in ('A0405', 'A0406')]

# Part D prescribers by provider, data year 2024
pd = collections.defaultdict(list); pd_rows = 0; pd_npi = set(); pd_dupe = 0
with open(P['partd'], encoding='utf-8', newline='') as fh:
    rr = csv.reader(fh); h = next(rr); ix = {k: i for i, k in enumerate(h)}
    for r in rr:
        pd_rows += 1
        n = r[ix['Prscrbr_NPI']]
        if n in pd_npi: pd_dupe += 1
        pd_npi.add(n)
        pd[r[ix['Prscrbr_State_Abrvtn']]].append({k: r[ix[k]] for k in ('Prscrbr_NPI', 'Opioid_Tot_Clms', 'Antpsyct_GE65_Tot_Clms')})

# LEIE current list (UTF-8)
leie = list(rd(P['leie'], 'utf-8'))
leie_by_npi = collections.defaultdict(list)
for r in leie:
    if r['NPI'].strip('0'):
        leie_by_npi[r['NPI']].append(r)

def iso(d):
    return f'{d[:4]}-{d[4:6]}-{d[6:]}' if len(d) == 8 else d

out = {'jurisdictions': J, 'per_jurisdiction': {}, 'national': {}, 'notes': []}
for st in J:
    ps_all = {c for c, r in psych.items() if r['STATE_CD'] == st}
    ps_act = {c for c in ps_all if c in active}
    un = {c: num(r['PSYCH_UNIT_BED_CNT']) for c, r in unit.items() if r['STATE_CD'] == st}
    roster = ps_act | set(un)
    pr = [r for r in prtf if r['state_cd'] == st]
    ipf_st = [r for r in ipf if r['State'] == st]
    q_ps = [r for r in qrows if r['CCN'] in ps_all]
    q_ps_c = [r for r in q_ps if r['Deficiency Tag Type'] != 'Memo']
    q_un = [r for r in qrows if r['CCN'] in un]
    q_un_c = [r for r in q_un if r['Deficiency Tag Type'] != 'Memo']
    en = [r for r in enr if r['CCN'] in ps_act]
    ow = [r for r in own if eid2ccn[r['ENROLLMENT ID']] in ps_act]
    ow_o = [r for r in ow if r['TYPE - OWNER'] == 'O']
    ow_i = [r for r in ow if r['TYPE - OWNER'] == 'I']
    ctrl = [r for r in ow_o if r['ROLE CODE - OWNER'] in ('34', '35', '43')]
    pds = pd.get(st, [])
    npis = {x['Prscrbr_NPI'] for x in pds}
    lx = [r for n in sorted(npis) for r in leie_by_npi.get(n, [])]
    xd = sorted(r['EXCLDATE'] for r in lx)
    types = collections.Counter(r['EXCLTYPE'] for r in lx)
    v = {
        'N01_psych_hospital_ccns_all_statuses_active': [len(ps_all), len(ps_act)],
        'N02_beds_at_active_psych_hospitals': sum(num(psych[c]['BED_CNT']) for c in ps_act),
        'N03_unit_hospitals_beds_fewest_most': [len(un), sum(un.values()), min(un.values(), default=0), max(un.values(), default=0)],
        'N04_roster_psych_unit_together': [len(ps_act), len(un), len(roster)],
        'roster_ccns_sha256': sha_list(roster),
        'N05_prtf_rows_active': [len(pr), sum(1 for r in pr if r['pgm_trmntn_cd'].strip() == '00')],
        'N06_ipf_rows_psych_unit_other': [len(ipf_st), sum(1 for r in ipf_st if r['Facility ID'] in psych), sum(1 for r in ipf_st if r['Facility ID'] in un)],
        'ipf_state_row_present': st in ipfs,
        'N07_unit_hospitals_with_ipf_row_without': [sum(1 for c in un if c in {r['Facility ID'] for r in ipf}), sum(1 for c in un if c not in {r['Facility ID'] for r in ipf})],
        'N08_qcor_psych_rows_memo_citations_ccns_condition_events': [len(q_ps), len(q_ps) - len(q_ps_c), len(q_ps_c), len({r['CCN'] for r in q_ps_c}),
                                                                      sum(1 for r in q_ps_c if r['Deficiency Tag Type'] == 'Condition'), len({r['Survey Event ID'] for r in q_ps})],
        'N09_qcor_psych_families_citations_hospitals': [x for fn in FAM for x in (sum(1 for r in q_ps_c if fn(r['Deficiency Tag'])), len({r['CCN'] for r in q_ps_c if fn(r['Deficiency Tag'])}))],
        'N10_qcor_unit_hospitals_citations_whole_hospital': [len(un), len(q_un_c)],
        'N11_enrollment_rows_active_psych': len(en),
        'N12_owner_hospitals_orgs_individual_rows': [len({eid2ccn[r['ENROLLMENT ID']] for r in ctrl}), len(ps_act), len({r['ORGANIZATION NAME - OWNER'] for r in ctrl}), len(ow_i)],
        'N13_owner_individual_rows_people_hospitals': [len(ow_i), len({r['ASSOCIATE ID - OWNER'] for r in ow_i}), len({eid2ccn[r['ENROLLMENT ID']] for r in ow_i})],
        'N14_owner_org_rows': len(ow_o),
        'N15_ownership_spine_rows_owner_ids_hospitals': [len(ow_o) + len(ow_i), len({r['ASSOCIATE ID - OWNER'] for r in ow}), len({eid2ccn[r['ENROLLMENT ID']] for r in ow})],
        'N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank': [len(pds),
            sum(1 for x in pds if x['Opioid_Tot_Clms'] and float(x['Opioid_Tot_Clms']) > 0), sum(1 for x in pds if x['Opioid_Tot_Clms'] == ''),
            sum(1 for x in pds if x['Antpsyct_GE65_Tot_Clms'] and float(x['Antpsyct_GE65_Tot_Clms']) > 0), sum(1 for x in pds if x['Antpsyct_GE65_Tot_Clms'] == '')],
        'N17_leie_prescribers_checked_on_list_earliest_latest': [len(pds), len({r['NPI'] for r in lx}), iso(xd[0]) if xd else '', iso(xd[-1]) if xd else ''],
        'N18_leie_rows': len(lx),
        'leie_types': dict(sorted(types.items())),
        'leie_reinstated_or_waived_rows': sum(1 for r in lx if r['REINDATE'].strip('0') or r['WAIVERDATE'].strip('0')),
        'leie_npis_sha256': sha_list({r['NPI'] for r in lx}),
        'N19_exclusions_spine_rows_official_id': len(lx) + len({r['NPI'] for r in lx}),
        'slim_entities': len(roster) + len({r['NPI'] for r in lx}),
        'slim_entities_sha256': sha_list(set(roster) | {r['NPI'] for r in lx}),
        'partd_npis_sha256': sha_list(npis),
    }
    out['per_jurisdiction'][st] = v
roster_all = set(active) | set(unit)
out['national'] = {
    'N20_psych_ccns_all_active_jurisdictions_active': [len(psych), len(active), len({r['STATE_CD'] for r in active.values()})],
    'N21_unit_hospitals_beds_jurisdictions': [len(unit), sum(num(r['PSYCH_UNIT_BED_CNT']) for r in unit.values()), len({r['STATE_CD'] for r in unit.values()})],
    'N22_roster_ccns_jurisdictions': [len(roster_all), len(J)],
    'roster_ccns_sha256': sha_list(roster_all),
    'N23_prtf_rows_active_states_active': [len(prtf), sum(1 for r in prtf if r['pgm_trmntn_cd'].strip() == '00'),
                                           len({r['state_cd'] for r in prtf if r['pgm_trmntn_cd'].strip() == '00'})],
    'N24_ipf_facility_rows': len(ipf),
    'N25_qcor_rows_at_roster_or_any_psych_ccn': len(qrows),
    'N26_partd_rows_distinct_npis_jurisdictions_repeated_npis': [pd_rows, len(pd_npi), len(pd), pd_dupe],
    'N27_partd_prescribers_in_jurisdictions_without_a_slice': {k: len(v) for k, v in sorted(pd.items()) if k not in J},
    'N28_psych_ccns_all_statuses_in_jurisdictions_without_a_slice': dict(sorted(collections.Counter(r['STATE_CD'] for r in psych.values() if r['STATE_CD'] not in J).items())),
    'N29_leie_rows_with_npi_partd_npis_on_list': [sum(1 for r in leie if r['NPI'].strip('0')), len({n for n in pd_npi if n in leie_by_npi})],
    'N30_sum_of_slice_partd_prescribers': sum(len(pd.get(st, [])) for st in J),
}
outside = sorted(k for k in pd if k not in J)
o_pd = [x for k in outside for x in pd[k]]
o_npis = {x['Prscrbr_NPI'] for x in o_pd}
o_lx = [r for n in sorted(o_npis) for r in leie_by_npi.get(n, [])]
out['outside_slices'] = {'jurisdictions': outside, 'N31_partd_prescribers_leie_npis_leie_rows': [len(o_pd), len({r['NPI'] for r in o_lx}), len(o_lx)],
                         'partd_npis_sha256': sha_list(o_npis), 'leie_npis_sha256': sha_list({r['NPI'] for r in o_lx}),
                         'leie_types': dict(sorted(collections.Counter(r['EXCLTYPE'] for r in o_lx).items()))}
out['national']['N32_leie_npis_in_slices_plus_outside'] = sum(out['per_jurisdiction'][st]['N17_leie_prescribers_checked_on_list_earliest_latest'][1] for st in J) + len({r['NPI'] for r in o_lx})
out['national']['ipf_state_rows'] = sorted(ipfs)
json.dump(out, open(sys.argv[2], 'w'), indent=1, sort_keys=True)
print('jurisdictions', len(J))
print('WA', json.dumps(out['per_jurisdiction'].get('WA'), sort_keys=True))
print('national', json.dumps(out['national'], sort_keys=True))
