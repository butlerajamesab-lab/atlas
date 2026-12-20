#!/usr/bin/env python3
"""Recount for WA mental health key v0.16 (written before bundle v14): the FY2024 cost reports of the 24 WA general
hospitals with psychiatric unit beds join the money spine as whole-hospital records.

Reads the raw files only: the POS hospital file (roster) and HOSP10FY2024.ZIP (RPT and NMRC), and the cost report
form PDF for the line 40 meaning. Never the bundle or the builder.
For each RPT row whose PRVDR_NUM is an active WA general or critical access hospital with PSYCH_UNIT_BED_CNT above 0:
one record of stream hcris_unit_hospital_cost_report_lines with the report header fields and Worksheet A column 7 of
lines 15 (Pharmacy), 73 (Drugs Charged to Patients) and 40 (Subprovider - IPF), NMRC rows A000000 / 01500, 07300,
04000 / 00700; a blank stays blank. Record ids are computed as bundle_core computes them.

Usage: python3 -I key_recount_v16.py <POS csv> <HOSP10FY2024.ZIP> <R25P240f.pdf> <WA v13 bundle dir> <out.json>
The v13 bundle is read only to compare: its psychiatric hospital cost report records must be untouched.
"""
import csv, collections, hashlib, io, json, re, subprocess, sys, zipfile
csv.field_size_limit(10 ** 9)
POSF, ZIPF, FORM, V13, OUT = sys.argv[1:6]
STREAM = 'hcris_unit_hospital_cost_report_lines'
PSY = {'04', '24', '25'}
L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
num = lambda x: int(x) if (x or '').strip().isdigit() else 0
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
unit, psych_act = {}, set()
with open(POSF, encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PRVDR_CTGRY_CD'] != '01' or r['STATE_CD'] != 'WA' or r['PGM_TRMNTN_CD'] != '00':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
            psych_act.add(r['PRVDR_NUM'])
        elif num(r['PSYCH_UNIT_BED_CNT']) > 0:
            unit[r['PRVDR_NUM']] = r
rpt, val = {}, collections.defaultdict(dict)
with zipfile.ZipFile(ZIPF) as z:
    names = {n.split('_')[-1].split('.')[0]: n for n in z.namelist()}
    for row in csv.reader(io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')):
        if row[2] in unit:
            rpt[row[0]] = row
    for row in csv.reader(io.TextIOWrapper(z.open(names['nmrc']), encoding='latin-1')):
        if row[0] in rpt and row[1] == 'A000000' and row[2] in ('01500', '07300', '04000') and row[3] == '00700':
            val[row[0]][row[2]] = row[4]
recs = []
for rn, row in sorted(rpt.items(), key=lambda x: (x[1][2], x[1][5])):
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         L15: val[rn].get('01500', ''), L73: val[rn].get('07300', ''), L40: val[rn].get('04000', '')}
    recs.append({'ccn': row[2], 'record_id': sha(STREAM + '|' + json.dumps(f, sort_keys=True, ensure_ascii=False)), 'fields': f})
form = re.sub(r'\s+', ' ', subprocess.run(['pdftotext', '-layout', FORM, '-'], capture_output=True, text=True).stdout)
v13 = json.load(open(V13 + '/data/records.json'))
v13_hc = sorted(r['record_id'] for r in v13 if r['stream'] == 'hcris_hosp_pharmacy_lines')
v13_sp = [x for x in json.load(open(V13 + '/data/spine.json')) if x['spine_id'] == 'money']
roster = sorted(psych_act | set(unit))
money_pairs = sorted([f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in v13_sp] + [f"{r['ccn']}|{r['ccn']}|{r['record_id']}" for r in recs])
out = {
    'unit_hospitals': len(unit), 'unit_ccns': sorted(unit), 'roster': len(roster), 'roster_sha256': sha('\n'.join(roster)),
    'unit_reports': len(recs), 'unit_ccns_with_report': len({r['ccn'] for r in recs}),
    'unit_reports_with_line15_line73_line40': [sum(1 for r in recs if r['fields'][L15]), sum(1 for r in recs if r['fields'][L73]), sum(1 for r in recs if r['fields'][L40])],
    'unit_record_ids_sha256': sha('\n'.join(sorted(r['record_id'] for r in recs))),
    'unit_records_fields_sha256': sha('\n'.join(json.dumps(r['fields'], sort_keys=True) for r in sorted(recs, key=lambda r: r['record_id']))),
    'form_line40_quote_present': '40 04000 Subprovider - IPF' in form,
    'v13_psych_hcris_records': len(v13_hc), 'v13_psych_hcris_record_ids_sha256': sha('\n'.join(v13_hc)),
    'v13_money_rows': len(v13_sp),
    'money_rows_after': len(v13_sp) + len(recs), 'money_ccns_after': len({x['key_value'] for x in v13_sp} | {r['ccn'] for r in recs}),
    'money_entities_after': sorted({x['key_value'] for x in v13_sp} | {r['ccn'] for r in recs}),
    'money_pairs_sha256_after': sha('\n'.join(money_pairs)),
    'reports': [{'ccn': r['ccn'], 'record_id': r['record_id'], **{k: r['fields'][k] for k in ('Report record number', 'Fiscal year begin', 'Fiscal year end', 'Report status code')},
                 'line15': r['fields'][L15], 'line73': r['fields'][L73], 'line40': r['fields'][L40]} for r in recs],
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in out.items() if k not in ('reports', 'unit_ccns', 'money_entities_after')}, indent=1))
