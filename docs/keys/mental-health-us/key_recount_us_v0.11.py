#!/usr/bin/env python3
"""Independent recount for US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.11 (slices v8: the hospital-by-hospital cross-vector view).

Why: WA mental health bundle v19 (WA key v0.24) seals the hospital-by-hospital view of the WA elder-care packet
(Alexander 2026-12-20 18:31 UTC: "All lanes should be like this"). His standing rule of 2026-12-20 03:23 UTC: what WA carries,
every state carries, with WA as the proof set. So each federal slice gets the same view over its own roster hospitals
(slim_index facility_entity_ids: the active psychiatric hospitals and the active general hospitals with psychiatric unit beds),
with the same 11 cells in the same order. Where a slice does not carry a cell's source, the cell is blank (value null) with a
reason and the gap that names it, never 0:
  cells 5 and 6 (owners) at general hospitals: the slice's gap "Owner rows for the general hospitals with psychiatric unit beds"
  cells 7 and 8 (prescribers linked by official ID, and those on the exclusion list): no slice builds the links; the key adds one
                gap per slice that says so (the WA bundle builds them for Washington's psychiatric hospitals)
  cell 10 (protection and advocacy reports): the slice's gap "Reports of <state>'s protection and advocacy system ... are not read"
A cell whose own record leaves the value empty (4 psychiatric hospitals whose CMS POS record has no bed count) is blank too,
citing that record, with the reason that says so; it is never 0.
The national slices state no findings, so no hospital is in a finding and there are no finding pairs.

This recount reads only the sealed v7 slices (data files and SHA256SUMS). It does not import or call any builder.
Usage: python3 -I key_recount_us_v0.11.py <parent folder of the sealed v7 slices> <out.json>
"""
import glob, hashlib, json, os, re, sys

V7, OUT = sys.argv[1], sys.argv[2]
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
qn = lambda t: int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1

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
    ('oversight reports', "reports of the state's protection and advocacy system that name the hospital by its exact CMS name"),
    ('provider numbers', "NPPES organization provider numbers in the slice's mental health population, tied to the hospital through a CMS enrollment row"),
]
ZERO = {
    1: 'no citation row for this CCN in the QCOR extract',
    2: 'no restraint or seclusion citation (A0154 to A0214) for this CCN in the QCOR extract',
    3: 'no row for this CCN in the CMS psychiatric quality file',
    4: 'no organization owner row for this CCN in the CMS owner file',
    5: 'no individual owner row for this CCN in the CMS owner file',
    8: 'no FY2024 cost report for this CCN in the HCRIS file',
    10: "no CMS enrollment row for this CCN carries an NPI that is in the slice's NPPES mental health population",
}
NC_OWN = 'not carried: owner rows for the general hospitals with psychiatric unit beds are not in this slice'
NC_LINK = 'not built: official-ID links between prescribers and these hospitals are not built in this slice'
NC_PA = "not read: the reports of the state's protection and advocacy system are not read for this slice"
NC_BLANK = 'blank on the record: the CMS POS record of this hospital leaves its bed count empty'
P_CARRIED = [0, 1, 2, 3, 4, 5, 8, 10]      # 0-based cells carried at a psychiatric hospital
U_CARRIED = [0, 1, 2, 3, 8, 10]            # 0-based cells carried at a general hospital with psychiatric unit beds
DOCS = {0: ['cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital'], 1: ['qcor_psych_citation', 'qcor_unit_hospital_counts'],
        2: ['qcor_psych_citation', 'qcor_unit_hospital_counts'], 3: ['cms_ipf_quality_facility'], 4: ['cms_hospital_owner_org'],
        5: ['cms_hospital_owner_individual'], 8: ['hcris_hosp_pharmacy_lines', 'hcris_unit_hospital_cost_report_lines'],
        10: ['NPPES', 'cms_hospital_enrollment', 'cms_unit_hospital_enrollment']}


def one_gap(gaps, prefix):
    g = [x for x in gaps if x['required_item'].startswith(prefix)]
    assert len(g) == 1, prefix
    return g[0]


out = {'from_version': 'v7', 'cells': [{'n': i + 1, 'vector': v, 'field': f} for i, (v, f) in enumerate(CELLS)],
       'zero_reasons': {str(i + 1): z for i, z in ZERO.items()},
       'not_carried_reasons': {'owners_at_general_hospitals': NC_OWN, 'prescriber_links': NC_LINK, 'protection_and_advocacy': NC_PA},
       'blank_on_record_reason': NC_BLANK,
       'psych_carried_cells': [i + 1 for i in P_CARRIED], 'unit_carried_cells': [i + 1 for i in U_CARRIED], 'per_jurisdiction': {}}
sums = {'N55': [0, 0, 0, 0, 0, 0], 'N53': [0] * len(P_CARRIED), 'N54': [0] * len(U_CARRIED)}
doc_ids = {}
for b in sorted(glob.glob(os.path.join(V7, '*-mental-health-federal-cms-2026q3-v7', 'bundle'))):
    st = b.split(os.sep)[-2][:2].upper()
    if st == 'US':
        continue
    seal = sha_f(os.path.join(b, 'SHA256SUMS'))
    D = lambda n: json.load(open(os.path.join(b, 'data', n + '.json'), encoding='utf-8'))
    recs, slim, gaps, findings = D('records'), D('slim_index'), D('gaps'), D('findings')
    assert findings == [] or findings == {'findings': []}, st
    roster = list(slim['facility_entity_ids'])
    assert len(roster) == len(set(roster)) == slim['facility_total'], st
    by = {}
    for r in recs:
        by.setdefault(r['stream'], []).append(r)
    for s, rs in by.items():
        k = 'NPPES' if re.fullmatch(r'nppes_org_[a-z]{2}_mh', s) else s
        for r in rs:
            doc_ids.setdefault(k, set()).add(r['doc_id'])
    one = lambda stream, ccn: [r for r in by.get(stream, []) if r['entity_id'] == ccn]
    psych = {r['entity_id']: r for r in by.get('cms_pos_psych_hospital', []) if r['entity_id'] in roster}
    unit = {r['entity_id']: r for r in by.get('cms_pos_psych_unit_hospital', []) if r['entity_id'] in roster}
    assert not set(psych) & set(unit) and set(psych) | set(unit) == set(roster), st
    assert all(r['fields']['PGM_TRMNTN_CD'] == '00' for r in psych.values()), st
    nppes = [s for s in by if re.fullmatch(r'nppes_org_[a-z]{2}_mh', s)]
    assert nppes == [f'nppes_org_{st.lower()}_mh'], (st, nppes)
    org_npi = {r['entity_id']: r['record_id'] for r in by[nppes[0]]}
    nm = [re.match(r"Reports of (.+)'s protection and advocacy system", g['required_item']) for g in gaps]
    nm = [m.group(1) for m in nm if m]
    assert len(nm) == 1, st
    G_OWN = one_gap(gaps, 'Owner rows for the general hospitals with psychiatric unit beds')['gap_id']
    G_PA = one_gap(gaps, f"Reports of {nm[0]}'s protection and advocacy system")['gap_id']
    G_QW = one_gap(gaps, 'QCOR citations at general hospitals with psychiatric unit beds are counted over the whole hospital')['gap_id']
    G_HW = one_gap(gaps, f"Amounts in the {nm[0]} general hospitals' cost reports cover the whole hospital")['gap_id']

    def cell(i, value, rids):
        vec, field = CELLS[i]
        rids = sorted(set(rids))
        c = {'vector': vec, 'field': field, 'value': value, 'record_ids': rids, 'blank_reason': None}
        if not rids:
            assert value == 0, (st, i, value)
            c['blank_reason'] = ZERO[i]
        return c

    def blank(i, why, gap):
        vec, field = CELLS[i]
        return {'vector': vec, 'field': field, 'value': None, 'record_ids': [], 'blank_reason': why, 'gap': gap}

    rows = []
    for c in sorted(roster):
        is_p = c in psych
        pos = psych[c] if is_p else unit[c]
        bv = pos['fields']['BED_CNT' if is_p else 'PSYCH_UNIT_BED_CNT']
        if str(bv).strip() == '':
            # the POS record itself leaves the bed count empty: blank, citing the record, never 0
            cells = [{'vector': CELLS[0][0], 'field': CELLS[0][1], 'value': None, 'record_ids': [pos['record_id']], 'blank_reason': NC_BLANK}]
        else:
            cells = [cell(0, int(bv), [pos['record_id']])]
        if is_p:
            q = one('qcor_psych_citation', c)
            assert all(r['fields']['CCN'] == c for r in q)
            rs = [r for r in q if 154 <= qn(r['fields']['Deficiency Tag']) <= 214]
            cells += [cell(1, len(q), [r['record_id'] for r in q]), cell(2, len(rs), [r['record_id'] for r in rs])]
        else:
            q = one('qcor_unit_hospital_counts', c)
            assert len(q) == 1, (st, c)
            cells += [cell(1, int(q[0]['fields']['Citations, whole hospital']), [q[0]['record_id']]),
                      cell(2, int(q[0]['fields']['Restraint or seclusion citations (A0154 to A0214)']), [q[0]['record_id']])]
        ipf = one('cms_ipf_quality_facility', c)
        cells.append(cell(3, len(ipf), [r['record_id'] for r in ipf]))
        if is_p:
            oo, oi = one('cms_hospital_owner_org', c), one('cms_hospital_owner_individual', c)
            cells.append(cell(4, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oo}), [r['record_id'] for r in oo]))
            cells.append(cell(5, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oi}), [r['record_id'] for r in oi]))
        else:
            assert not one('cms_hospital_owner_org', c) and not one('cms_hospital_owner_individual', c), (st, c)
            cells += [blank(4, NC_OWN, 'owners'), blank(5, NC_OWN, 'owners')]
        cells += [blank(6, NC_LINK, 'links'), blank(7, NC_LINK, 'links')]
        hc = one('hcris_hosp_pharmacy_lines' if is_p else 'hcris_unit_hospital_cost_report_lines', c)
        assert all(r['fields']['CCN'] == c for r in hc)
        cells.append(cell(8, len(hc), [r['record_id'] for r in hc]))
        cells.append(blank(9, NC_PA, 'pa'))
        enr = one('cms_hospital_enrollment' if is_p else 'cms_unit_hospital_enrollment', c)
        tie = [r for r in enr if r['fields']['NPI'] in org_npi]
        tnpi = sorted({r['fields']['NPI'] for r in tie})
        cells.append(cell(10, len(tnpi), [r['record_id'] for r in tie] + [org_npi[n] for n in tnpi]))
        rows.append({'entity_id': c, 'kind': 'psychiatric hospital' if is_p else 'general hospital with psychiatric unit beds',
                     'name_as_listed': pos['fields']['FAC_NAME'], 'cells': cells})
    P = [r for r in rows if r['kind'] == 'psychiatric hospital']
    U = [r for r in rows if r['kind'] != 'psychiatric hospital']
    n53 = [sum(1 for r in P if r['cells'][i]['value']) for i in P_CARRIED]
    n54 = [sum(1 for r in U if r['cells'][i]['value']) for i in U_CARRIED]
    blank_n = sum(1 for r in rows for x in r['cells'] if x['value'] is None and not x['record_ids'])
    blank_rec = sum(1 for r in rows for x in r['cells'] if x['value'] is None and x['record_ids'])
    n55 = [len(rows), len(P), len(U), len(rows) * len(CELLS), blank_n, blank_rec]
    assert blank_n == len(P) * 3 + len(U) * 5, st
    rid_lines = sorted(f"{r['entity_id']}|{n + 1}|{','.join(x['record_ids'])}" for r in rows for n, x in enumerate(r['cells']))
    for k, v in (('N53', n53), ('N54', n54), ('N55', n55)):
        sums[k] = [a + b_ for a, b_ in zip(sums[k], v)]
    out['per_jurisdiction'][st] = {
        'from_bundle': f'{st.lower()}-mental-health-federal-cms-2026q3-v7', 'from_seal': seal, 'state_name': nm[0],
        'records_sha256': sha_f(os.path.join(b, 'data', 'records.json')),
        'gaps': {'owners': G_OWN, 'pa': G_PA, 'qcor_whole_hospital': G_QW, 'cost_report_whole_hospital': G_HW},
        'roster': [r['entity_id'] for r in rows],
        'kinds': {r['entity_id']: r['kind'] for r in rows},
        'names_as_listed': {r['entity_id']: r['name_as_listed'] for r in rows},
        'pos_record_ids': {r['entity_id']: r['cells'][0]['record_ids'][0] for r in rows},
        'cell_values_by_ccn': {r['entity_id']: [x['value'] for x in r['cells']] for r in rows},
        'cell_record_counts_by_ccn': {r['entity_id']: [len(x['record_ids']) for x in r['cells']] for r in rows},
        'cell_record_ids_sha256': sha_s('\n'.join(rid_lines)),
        'N53': n53, 'N54': n54, 'N55': n55}
assert len(out['per_jurisdiction']) == 52, len(out['per_jurisdiction'])
for k, v in doc_ids.items():
    assert len(v) == 1 or k == 'cms_ipf_quality_area', (k, v)
out['doc_ids'] = {k: sorted(v)[0] for k, v in doc_ids.items() if k in {s for x in DOCS.values() for s in x}}
out['cell_doc_streams'] = {str(i + 1): v for i, v in DOCS.items()}
out['sums_over_slices'] = sums
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False, sort_keys=True)
print('slices', len(out['per_jurisdiction']), 'sums', sums)
print('WA', out['per_jurisdiction']['WA']['N53'], out['per_jurisdiction']['WA']['N54'], out['per_jurisdiction']['WA']['N55'])
print('HI', out['per_jurisdiction']['HI']['N53'], out['per_jurisdiction']['HI']['N54'], out['per_jurisdiction']['HI']['N55'])
