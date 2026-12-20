#!/usr/bin/env python3
"""Independent recount for WA_MENTAL_HEALTH_BUNDLE_KEY v0.24 (bundle v19: the hospital-by-hospital cross-vector view).

Alexander, 2026-12-20 18:31 UTC, about the WA elder-care v24 packet: "All lanes should be like this." The elder-care packet
seals a cross-vector view (data/cross_vector.json) that lays each facility's record types side by side, and counts the
facilities that two findings share. This recount computes the same view for the 33 WA roster hospitals (T29) from the
records sealed in mental health bundle v18 (seal 5c176382...). It reads only the v18 data files; it does not import or
call the bundle builder.

Cells, one row per roster hospital, in this order (a cell holds a value, the record ids it rests on, and a blank reason
when it cites no record):
  1 beds        POS BED_CNT (psychiatric hospital) or PSYCH_UNIT_BED_CNT (general hospital)
  2 citations   QCOR: citation rows (psychiatric hospital) or the whole-hospital count (general hospital)
  3 citations   QCOR restraint or seclusion citations, tags A0154 to A0214
  4 quality     rows in the CMS psychiatric quality file (IPFQR)
  5 ownership   organization owners in the CMS owner file (distinct owner PAC IDs); not carried at general hospitals
  6 ownership   individual owners in the CMS owner file (distinct owner PAC IDs); not carried at general hospitals
  7 prescribers prescribers linked by official ID (distinct NPIs); not built at general hospitals
  8 exclusions  linked prescribers on the federal exclusion list (distinct NPIs); not built at general hospitals
  9 money       FY2024 Medicare cost reports held (HCRIS)
 10 oversight   Disability Rights Washington reports that name the hospital by its exact CMS name
 11 provider numbers  NPPES organization provider numbers (T68) tied to the hospital through a CMS enrollment row

A known zero (the file was read and holds nothing for the CCN) is value 0 with a reason. A cell whose source this bundle
does not carry is value null with a reason and the gap that names it; it is never 0.

Finding overlap: for each pair of the bundle's findings, the CCNs in both findings' record sets (all records, not only
roster hospitals).

Usage: python3 -I key_recount_v24.py <v18 bundle dir> <out.json>
"""
import hashlib, itertools, json, os, re, sys
from collections import Counter

B18, OUT = sys.argv[1], sys.argv[2]
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
D = lambda n: json.load(open(os.path.join(B18, 'data', n + '.json')))

SEAL18 = '5c176382'
seal = hashlib.sha256(open(os.path.join(B18, 'SHA256SUMS'), 'rb').read()).hexdigest()
assert seal.startswith(SEAL18), seal

recs = D('records')
slim = D('slim_index')
findings = D('findings')
gaps = {g['gap_id'][:12]: g for g in D('gaps')}
GAP_OWNER, GAP_LINKS = '32f6d8941b5d', 'b0ff354ca2ed'
assert 'Owner rows for the 24 general hospitals' in gaps[GAP_OWNER]['required_item']
assert 'Official-ID links for the 24 general hospitals' in gaps[GAP_LINKS]['required_item']

roster = list(slim['facility_entity_ids'])
assert len(roster) == 33 == len(set(roster))
by_stream = {}
for r in recs:
    by_stream.setdefault(r['stream'], []).append(r)
one = lambda stream, ccn: [r for r in by_stream.get(stream, []) if r['entity_id'] == ccn]

psych = {r['entity_id']: r for r in by_stream['cms_pos_psych_hospital'] if r['entity_id'] in roster}
unit = {r['entity_id']: r for r in by_stream['cms_pos_psych_unit_hospital'] if r['entity_id'] in roster}
assert len(psych) == 9 and len(unit) == 24 and not set(psych) & set(unit) and set(psych) | set(unit) == set(roster)
for c, r in psych.items():
    assert r['fields']['PGM_TRMNTN_CD'] == '00', c
assert sum(int(r['fields']['BED_CNT']) for r in psych.values()) == 1022
assert sum(int(r['fields']['PSYCH_UNIT_BED_CNT']) for r in unit.values()) == 679

qn = lambda t: int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1
leie_npi = {}
for r in by_stream['oig_leie_exclusion_prescriber']:
    leie_npi.setdefault(r['fields']['NPI'], []).append(r['record_id'])
org_npi = {r['fields']['NPI'] if 'NPI' in r['fields'] else r['entity_id']: r['record_id'] for r in by_stream['nppes_org_wa_mh']}
assert len(org_npi) == 1448
links_by_ccn = {}
for r in by_stream['prescriber_official_id_link']:
    links_by_ccn.setdefault(r['fields']['facility_ccn'], []).append(r)
drw_by_ccn = {}
for r in by_stream['drw_report']:
    for c in re.findall(r'\b\d{6}\b', r['fields'].get('WA roster hospitals named by exact CMS POS name', '') or ''):
        drw_by_ccn.setdefault(c, []).append(r['record_id'])

CELLS = [
    ('beds', 'psychiatric beds listed in CMS POS (BED_CNT at a psychiatric hospital, PSYCH_UNIT_BED_CNT at a general hospital)'),
    ('citations', 'QCOR citations (psychiatric hospital: citation rows; general hospital: whole-hospital count)'),
    ('citations', 'QCOR restraint or seclusion citations (tags A0154 to A0214)'),
    ('quality', 'rows in the CMS psychiatric quality file (IPFQR)'),
    ('ownership', 'organization owners in the CMS owner file (distinct owner PAC IDs)'),
    ('ownership', 'individual owners in the CMS owner file (distinct owner PAC IDs)'),
    ('prescribers', 'prescribers linked by official ID (distinct NPIs)'),
    ('exclusions', 'linked prescribers on the federal exclusion list (distinct NPIs)'),
    ('money', 'FY2024 Medicare cost reports held (HCRIS)'),
    ('oversight reports', 'Disability Rights Washington reports that name the hospital by its exact CMS name'),
    ('provider numbers', 'NPPES organization provider numbers (T68) tied to the hospital through a CMS enrollment row'),
]
ZERO = {
    1: 'no citation row for this CCN in the WA QCOR extract',
    2: 'no restraint or seclusion citation (A0154 to A0214) for this CCN in the WA QCOR extract',
    3: 'no row for this CCN in the CMS psychiatric quality file',
    4: 'no organization owner row for this CCN in the CMS owner file',
    5: 'no individual owner row for this CCN in the CMS owner file',
    6: 'no official-ID link record lands on this CCN',
    7: 'no prescriber linked to this hospital is on the exclusion list (checked by NPI)',
    8: 'no FY2024 cost report for this CCN in the HCRIS file',
    9: 'no Disability Rights Washington report in the index names this hospital by its exact CMS name',
    10: 'no CMS enrollment row for this CCN carries an NPI that is in the NPPES mental health population (T68)',
}
NOT_CARRIED = {
    4: (GAP_OWNER, 'not carried: owner rows for the 24 general hospitals with psychiatric unit beds are not in this bundle'),
    5: (GAP_OWNER, 'not carried: owner rows for the 24 general hospitals with psychiatric unit beds are not in this bundle'),
    6: (GAP_LINKS, 'not built: official-ID prescriber links for the 24 general hospitals with psychiatric unit beds'),
    7: (GAP_LINKS, 'not built: official-ID prescriber links for the 24 general hospitals with psychiatric unit beds'),
}


def cell(i, value, rids):
    vec, field = CELLS[i]
    rids = sorted(set(rids))
    c = {'vector': vec, 'field': field, 'value': value, 'record_ids': rids, 'blank_reason': None}
    if not rids:
        assert value == 0, (i, value)
        c['blank_reason'] = ZERO[i]
    return c


def not_carried(i):
    vec, field = CELLS[i]
    g, why = NOT_CARRIED[i]
    return {'vector': vec, 'field': field, 'value': None, 'record_ids': [], 'blank_reason': why, 'gap_id_prefix': g}


rec_ccns = {r['record_id']: r['entity_id'] for r in recs}
fin_ccns = {}
for f in findings:
    fin_ccns[f['definition_id']] = sorted({rec_ccns[x] for x in f.get('record_ids', [])})

rows = []
for c in sorted(roster):
    is_p = c in psych
    cells = []
    pos = psych[c] if is_p else unit[c]
    cells.append(cell(0, int(pos['fields']['BED_CNT' if is_p else 'PSYCH_UNIT_BED_CNT']), [pos['record_id']]))
    if is_p:
        q = one('qcor_psych_citation', c)
        assert all(r['fields']['CCN'] == c for r in q)
        rs = [r for r in q if 154 <= qn(r['fields']['Deficiency Tag']) <= 214]
        cells.append(cell(1, len(q), [r['record_id'] for r in q]))
        cells.append(cell(2, len(rs), [r['record_id'] for r in rs]))
    else:
        q = one('qcor_unit_hospital_counts', c)
        assert len(q) == 1, c
        cells.append(cell(1, int(q[0]['fields']['Citations, whole hospital']), [q[0]['record_id']]))
        cells.append(cell(2, int(q[0]['fields']['Restraint or seclusion citations (A0154 to A0214)']), [q[0]['record_id']]))
    ipf = one('cms_ipf_quality_facility', c)
    cells.append(cell(3, len(ipf), [r['record_id'] for r in ipf]))
    if is_p:
        oo, oi = one('cms_hospital_owner_org', c), one('cms_hospital_owner_individual', c)
        cells.append(cell(4, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oo}), [r['record_id'] for r in oo]))
        cells.append(cell(5, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oi}), [r['record_id'] for r in oi]))
        lk = links_by_ccn.get(c, [])
        npis = {r['fields']['prescriber_npi'] for r in lk}
        cells.append(cell(6, len(npis), [r['record_id'] for r in lk]))
        ex = sorted(npis & set(leie_npi))
        cells.append(cell(7, len(ex), [x for n in ex for x in leie_npi[n]]))
    else:
        assert not one('cms_hospital_owner_org', c) and not one('cms_hospital_owner_individual', c), c
        assert c not in links_by_ccn, c
        for i in (4, 5, 6, 7):
            cells.append(not_carried(i))
    hc = one('hcris_hosp_pharmacy_lines' if is_p else 'hcris_unit_hospital_cost_report_lines', c)
    assert all(r['fields']['CCN'] == c for r in hc)
    cells.append(cell(8, len(hc), [r['record_id'] for r in hc]))
    cells.append(cell(9, len(drw_by_ccn.get(c, [])), drw_by_ccn.get(c, [])))
    enr = one('cms_hospital_enrollment' if is_p else 'cms_unit_hospital_enrollment', c)
    tie = [r for r in enr if r['fields']['NPI'] in org_npi]
    tnpi = sorted({r['fields']['NPI'] for r in tie})
    cells.append(cell(10, len(tnpi), [r['record_id'] for r in tie] + [org_npi[n] for n in tnpi]))
    inf = sorted(k for k, v in fin_ccns.items() if c in v)
    rows.append({'entity_id': c, 'kind': 'psychiatric hospital' if is_p else 'general hospital with psychiatric unit beds',
                 'name_as_listed': pos['fields']['FAC_NAME'], 'in_findings': inf, 'cells': cells})

pairs = []
for a, b in itertools.combinations(sorted(fin_ccns), 2):
    both = sorted(set(fin_ccns[a]) & set(fin_ccns[b]))
    pairs.append({'findings': [a, b], 'ccns': both, 'hospitals_in_both': len(both)})

n = len(CELLS)
t78 = [sum(1 for r in rows if r['cells'][i]['value'] not in (None, 0)) for i in range(n)]
t79 = [sum(1 for r in rows if r['cells'][i]['value'] is None) for i in range(n)]
multi = [r['entity_id'] for r in rows if len(r['in_findings']) > 1]
t80 = [len(rows), len(rows) * n, len(pairs), sum(1 for p in pairs if p['hospitals_in_both']), len(multi)]

out = {
    'from_bundle': 'wa-mental-health-facilities-cms-2026q3-v18', 'from_seal': seal,
    'data_sha256': {k: sha_f(os.path.join(B18, 'data', k + '.json')) for k in ('records', 'findings', 'slim_index', 'gaps')},
    'cells': [{'n': i + 1, 'vector': v, 'field': f} for i, (v, f) in enumerate(CELLS)],
    'zero_reasons': {str(i + 1): z for i, z in ZERO.items()},
    'not_carried': {str(i + 1): {'gap_id_prefix': g, 'reason': w} for i, (g, w) in NOT_CARRIED.items()},
    'rows': rows,
    'finding_ccns': fin_ccns,
    'pairs': pairs,
    'T78': t78, 'T79': t79, 'T80': t80,
    'hospitals_in_more_than_one_finding': multi,
    'cell_values_by_ccn': {r['entity_id']: [c_['value'] for c_ in r['cells']] for r in rows},
    'cell_record_counts_by_ccn': {r['entity_id']: [len(c_['record_ids']) for c_ in r['cells']] for r in rows},
    'value_sums': [sum(r['cells'][i]['value'] or 0 for r in rows) for i in range(n)],
}
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
print(json.dumps({k: out[k] for k in ('from_seal', 'T78', 'T79', 'T80', 'value_sums', 'hospitals_in_more_than_one_finding')}, indent=1))
print(Counter(len(r['in_findings']) for r in rows))
for p in pairs:
    print(p['findings'], p['hospitals_in_both'])
for r in rows:
    print(r['entity_id'], r['kind'][:5], r['name_as_listed'][:34].ljust(34), [c_['value'] for c_ in r['cells']], r['in_findings'])
