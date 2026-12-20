#!/usr/bin/env python3
"""Independent recount for US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.12: which psychiatric hospitals have an empty bed count on the
CMS POS record, and how each sealed v8 slice prints them. Written before builder 0.9.0 and before anything is built under v0.12.

Why: Alexander's standing rule, unknown is never zero. Each v8 slice's report 01 table of psychiatric hospitals (every status) has a
"Beds listed" column that prints the POS field BED_CNT. Where the POS record leaves BED_CNT empty, v8 prints 0. The
hospital-by-hospital view (data/cross_vector.json, key v0.11) already holds those cells as blank on the record; only the table
printed a 0.

This reads the raw POS file itself (not the builder's records): every row with PRVDR_CTGRY_CD 01 and subtype 04, 24 or 25, any
status, in each of the 52 jurisdictions of key v0.11. A bed count is empty when BED_CNT is not a whole number. Then it reads each
sealed v8 slice's report 01 table and checks that the table holds exactly the same CCNs and what it printed for the empty ones.

Usage: python3 -I key_recount_us_v0.12.py <POS csv> <key v0.11 json> <parent folder of the sealed v8 slices> <out.json>
"""
import csv, hashlib, json, os, sys

POS, KEY, V8, OUT = sys.argv[1:5]
K = json.load(open(KEY, encoding='utf-8'))
assert K['version'] == '0.11'
JUR = sorted(K['per_jurisdiction'])
assert len(JUR) == 52
PSY = {'04', '24', '25'}
HEADER = '| CCN | Name as listed | City | Subtype | Status | Beds listed | Psychiatric quality row | QCOR citations 2010 to 2026 | Owner rows | Records |'
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

rows = {st: {} for st in JUR}
with open(POS, newline='', encoding='latin-1') as f:
    for r in csv.DictReader(f):
        if r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] in PSY and r['STATE_CD'] in rows:
            assert r['PRVDR_NUM'] not in rows[r['STATE_CD']], r['PRVDR_NUM']
            rows[r['STATE_CD']][r['PRVDR_NUM']] = (r['BED_CNT'] or '').strip()

out = {'key_from': 'v0.11', 'from_version': 'v8', 'pos_file': os.path.basename(POS), 'pos_sha256': fsha(POS),
       'rule': ('psychiatric hospital rows of the POS file (PRVDR_CTGRY_CD 01, subtype 04, 24 or 25, any status); a bed count is empty '
                'when BED_CNT is not a whole number'),
       'per_jurisdiction': {}}
total_rows = total_blank = 0
for st in JUR:
    name = K['per_jurisdiction'][st]['bundle_name']
    assert name.endswith('-v8'), name
    b = os.path.join(V8, name, 'bundle')
    rep = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    i = rep.index(HEADER)
    assert rep.count(HEADER) == 1 and rep[i + 1].startswith('|---')
    table = []
    for line in rep[i + 2:]:
        if not line.startswith('| '):
            break
        table.append(line)
    cells = {}
    for line in table:
        parts = line.split(' | ')
        ccn = parts[0][2:]
        cells[ccn] = parts[5]
    blank = sorted(c for c, v in rows[st].items() if not v.isdigit())
    assert sorted(cells) == sorted(rows[st]), (st, len(cells), len(rows[st]))
    for c, v in rows[st].items():
        if v.isdigit():
            assert cells[c] == f'{int(v):,}' or cells[c] == str(int(v)), (st, c, v, cells[c])
    out['per_jurisdiction'][st] = {
        'bundle_v8': name, 'table_rows': len(table),
        'blank_bed_ccns': blank,
        'v8_printed_for_blank': {c: cells[c] for c in blank},
        'table_first_row_index_in_report_01': i + 2, 'table_last_row_index_in_report_01': i + 1 + len(table)}
    total_rows += len(table)
    total_blank += len(blank)
out['psychiatric_hospital_rows_in_the_52_tables'] = total_rows
out['empty_bed_counts'] = total_blank
out['empty_bed_counts_by_jurisdiction'] = {st: v['blank_bed_ccns'] for st, v in out['per_jurisdiction'].items() if v['blank_bed_ccns']}
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('rows', total_rows, 'empty', total_blank, out['empty_bed_counts_by_jurisdiction'],
      'v8 printed', {st: v['v8_printed_for_blank'] for st, v in out['per_jurisdiction'].items() if v['blank_bed_ccns']})
