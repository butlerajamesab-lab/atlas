#!/usr/bin/env python3
"""Recount for WA mental health bundle key v0.14 (bundle v13: the public money spine).

Usage: python3 -I key_recount_v14.py <HOSP10FY2024.ZIP> <pos_hospital_csv> <v12_bundle_dir> <out.json>

Reads the HCRIS FY2024 hospital report index (HOSP10_2024_rpt.csv inside the CMS zip) on its own, the POS file for the
33-hospital roster (9 active psychiatric hospitals + 24 active general or critical access hospitals with psychiatric unit
beds), and sealed v12. Writes nothing but <out.json>. Prism key explorer-public-money-spine 0.1 (45e711f) expects M03:
9 of 33 roster hospitals with an FY2024 hospital cost report (10 reports), as sealed under T26.
"""
import csv, hashlib, io, json, os, sys, zipfile

zip_path, pos_csv, v12, out = sys.argv[1:5]

psych, unit, psych_all = set(), set(), set()
with open(pos_csv, encoding='latin-1', newline='') as f:
    for r in csv.DictReader(f):
        if r.get('STATE_CD') != 'WA' or r.get('PRVDR_CTGRY_CD') != '01':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in ('04', '24', '25'):
            psych_all.add(r['PRVDR_NUM'])
            if r['PGM_TRMNTN_CD'] == '00':
                psych.add(r['PRVDR_NUM'])
        elif r['PGM_TRMNTN_CD'] == '00' and int(r.get('PSYCH_UNIT_BED_CNT') or 0) > 0:
            unit.add(r['PRVDR_NUM'])
roster = psych | unit

rpt = []
with zipfile.ZipFile(zip_path) as z:
    with z.open('HOSP10_2024_rpt.csv') as fh:
        for row in csv.reader(io.TextIOWrapper(fh, encoding='latin-1', newline='')):
            # RPT layout: RPT_REC_NUM, PRVDR_CTRL_TYPE_CD, PRVDR_NUM, NPI, RPT_STUS_CD, FY_BGN_DT, FY_END_DT, ...
            rpt.append(row)
psych_reports = sorted((r[2], r[0], r[4], r[5], r[6]) for r in rpt if r[2] in psych_all)
unit_reports = sorted((r[2], r[0]) for r in rpt if r[2] in unit)

R = json.load(open(os.path.join(v12, 'data', 'records.json')))
hc = sorted((r['entity_id'], r['fields']['Report record number'], r['record_id']) for r in R if r['stream'] == 'hcris_hosp_pharmacy_lines')
man = json.load(open(os.path.join(v12, 'manifest.json')))
T = {t['id']: t['value'] for t in man['totals']}
rs = json.load(open(os.path.join(v12, 'data', 'records_spine.json')))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

res = {
    'recount': 'key_recount_v14.py',
    'roster': {'psychiatric_active': len(psych), 'unit_hospitals': len(unit), 'together': len(roster), 'T29_in_v12': T['T29']},
    'hcris_fy2024': {
        'reports_at_wa_psych_ccns_all_statuses': len(psych_reports),
        'ccns_with_report': sorted({x[0] for x in psych_reports}),
        'roster_ccns_with_report_carried': sorted({x[0] for x in psych_reports} & roster),
        'reports': [{'ccn': a, 'rpt_rec_num': b, 'status': c, 'fy_begin': d, 'fy_end': e} for a, b, c, d, e in psych_reports],
        'unit_hospital_reports_in_file_not_carried': len(unit_reports),
        'unit_hospital_ccns_with_report_in_file_not_carried': len({x[0] for x in unit_reports}),
        'T26_in_v12': T['T26'],
    },
    'v12_records': {'hcris_records': [{'ccn': a, 'rpt_rec_num': b, 'record_id': c} for a, b, c in hc],
                    'match_rpt_file': sorted((a, b) for a, b, _ in hc) == sorted((x[0], x[1]) for x in psych_reports)},
    'expected_money_spine': {
        'rows': len(hc), 'distinct_ccns': len({a for a, _, _ in hc}), 'population_total': len(roster),
        'pairs_sha256': hashlib.sha256('\n'.join(sorted(f'{a}|{a}|{c}' for a, _, c in hc)).encode()).hexdigest(),
        'pairs_rule': "sha256 of the sorted lines 'key_value|entity_id|record_id', joined by newline (the key's rule; the first version of this recount hashed JSON [ccn, record_id] pairs, found by review on PR 156)",
        'records_spine_rows_v12': len(rs), 'records_spine_rows_v13': len(rs) + len(hc),
        'visibility_v13': {'public': sum(1 for x in rs if x.get('visibility') == 'public') + len(hc),
                           'admin': sum(1 for x in rs if x.get('visibility') == 'admin')},
    },
    'v12': {'seal': json.load(open(os.path.join(v12, 'export_meta.json')))['seal'],
            'unchanged_file_sha256': {n: sha(os.path.join(v12, 'data', n + '.json')) for n in
                                      ('records', 'entities', 'findings', 'contradictions', 'routing', 'documents', 'quotes', 'law')}},
}
json.dump(res, open(out, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: res[k] for k in ('roster', 'expected_money_spine')}, indent=1))
print('reports', res['hcris_fy2024']['reports_at_wa_psych_ccns_all_statuses'], res['hcris_fy2024']['ccns_with_report'],
      'match', res['v12_records']['match_rpt_file'], 'unit reports not carried', len(unit_reports), len({x[0] for x in unit_reports}))
