#!/usr/bin/env python3
"""Independent recount for the US mental health federal slice key v0.3: the public money spine in every slice.

Reads the raw files only (the POS hospital file and the CMS HCRIS FY2024 hospital cost report zip, form 2552-10),
never a bundle or the builder. For every jurisdiction of key v0.2 it writes what a slice must carry once the money
spine is added the way WA bundle v13 added it:
- one hcris_hosp_pharmacy_lines record per FY2024 cost report (RPT row) whose PRVDR_NUM is one of the jurisdiction's
  psychiatric hospital CCNs of any status, with the same seven fields as WA v13 (report header fields and Worksheet A
  column 7 of lines 15 and 73, NMRC rows A000000 / 01500 or 07300 / 00700; a blank stays blank);
- one public official_id money spine row per such record whose CCN is on the roster (active psychiatric hospitals and
  active hospitals with psychiatric unit beds), keyed by the CCN;
- one hcris_unit_hospital_cost_report_lines record per FY2024 cost report whose PRVDR_NUM is one of the jurisdiction's
  active general hospitals with psychiatric unit beds, labeled whole_hospital_not_psych_unit, with the same fields plus
  Worksheet A column 7 of line 40 (Subprovider - IPF), the way WA bundle v14 carries them; each is also a money row.
Record ids are computed as bundle_core computes them: sha256 of 'hcris_hosp_pharmacy_lines|' + the fields as JSON with
sorted keys, so the WA figures can be compared record by record with WA bundle v13.

Usage: python3 -I key_recount_us_v0.3.py <inputs.json> <HOSP10FY2024.ZIP> <out.json>
"""
import csv, collections, hashlib, io, json, sys, zipfile
csv.field_size_limit(10 ** 9)
P = json.load(open(sys.argv[1]))
PSY = {'04', '24', '25'}
STREAM = 'hcris_hosp_pharmacy_lines'
USTREAM = 'hcris_unit_hospital_cost_report_lines'
L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
def num(x):
    x = (x or '').strip()
    return int(x) if x.isdigit() else 0
def sha_list(xs):
    return hashlib.sha256('\n'.join(sorted(xs)).encode()).hexdigest()
def rid(fields, stream=STREAM):
    return hashlib.sha256((stream + '|' + json.dumps(fields, sort_keys=True, ensure_ascii=False)).encode('utf-8')).hexdigest()

psych, unit = {}, {}
with open(P['pos'], encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PRVDR_CTGRY_CD'] != '01':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
            psych[r['PRVDR_NUM']] = r
        elif r['PGM_TRMNTN_CD'] == '00' and num(r['PSYCH_UNIT_BED_CNT']) > 0:
            unit[r['PRVDR_NUM']] = r
active = {c for c, r in psych.items() if r['PGM_TRMNTN_CD'] == '00'}
J = sorted({psych[c]['STATE_CD'] for c in active} | {r['STATE_CD'] for r in unit.values()})

rpt, val, urpt = {}, collections.defaultdict(dict), {}
with zipfile.ZipFile(sys.argv[2]) as z:
    names = {n.split('_')[-1].split('.')[0]: n for n in z.namelist()}
    for row in csv.reader(io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')):
        if row[2] in psych:
            rpt[row[0]] = row
        elif row[2] in unit:
            urpt[row[0]] = row
    for row in csv.reader(io.TextIOWrapper(z.open(names['nmrc']), encoding='latin-1')):
        if row[0] in rpt and row[1] == 'A000000' and row[2] in ('01500', '07300') and row[3] == '00700':
            val[row[0]][row[2]] = row[4]
        elif row[0] in urpt and row[1] == 'A000000' and row[2] in ('01500', '07300', '04000') and row[3] == '00700':
            val[row[0]][row[2]] = row[4]
recs = []
for rn, row in rpt.items():
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         'Wkst A line 15 Pharmacy, col 7 net expenses for allocation': val[rn].get('01500', ''),
         'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation': val[rn].get('07300', '')}
    recs.append((row[2], rid(f), f))
urecs = []
for rn, row in urpt.items():
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         L15: val[rn].get('01500', ''), L73: val[rn].get('07300', ''), L40: val[rn].get('04000', '')}
    urecs.append((row[2], rid(f, USTREAM), f))

out = {'jurisdictions': J, 'per_jurisdiction': {}, 'national': {}}
for st in J:
    ps_all = {c for c, r in psych.items() if r['STATE_CD'] == st}
    un = {c for c, r in unit.items() if r['STATE_CD'] == st}
    roster = (ps_all & active) | un
    mine = [x for x in recs if x[0] in ps_all]
    umine = [x for x in urecs if x[0] in un]
    spine = [x for x in mine if x[0] in roster] + umine
    out['per_jurisdiction'][st] = {
        'N33_hcris_reports_psych_ccns_with_report': [len(mine), len({x[0] for x in mine})],
        'N34_psych_reports_with_line15_line73': [sum(1 for x in mine if x[2][L15]), sum(1 for x in mine if x[2][L73])],
        'N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40': [len(umine), len({x[0] for x in umine}), len(un),
            sum(1 for x in umine if x[2][L15]), sum(1 for x in umine if x[2][L73]), sum(1 for x in umine if x[2][L40])],
        'N36_money_spine_rows_hospitals_roster': [len(spine), len({x[0] for x in spine}), len(roster)],
        'hcris_record_ids_sha256': sha_list(x[1] for x in mine),
        'hcris_unit_record_ids_sha256': sha_list(x[1] for x in umine),
        'money_pairs_sha256': hashlib.sha256('\n'.join(sorted(f'{x[0]}|{x[0]}|{x[1]}' for x in spine)).encode()).hexdigest(),
        'money_ccns_sha256': sha_list({x[0] for x in spine}),
    }
allps = [x for x in recs if psych[x[0]]['STATE_CD'] in J]
alls = [x for x in allps if x[0] in active] + urecs
out['national'] = {
    'N37_hcris_reports_psych_ccns': [len(recs), len({x[0] for x in recs})],
    'N38_unit_reports_hospitals_with_report_unit_hospitals': [len(urecs), len({x[0] for x in urecs}), len(unit)],
    'N39_money_spine_rows_hospitals_roster': [len(alls), len({x[0] for x in alls}), len(active | set(unit))],
    'N40_reports_at_psych_ccns_outside_slices': len(recs) - len(allps),
    'hcris_file_rows_rpt': None,
}
with zipfile.ZipFile(sys.argv[2]) as z:
    out['national']['hcris_file_rows_rpt'] = sum(1 for _ in csv.reader(io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')))
out['national']['hcris_zip_sha256'] = hashlib.sha256(open(sys.argv[2], 'rb').read()).hexdigest()
json.dump(out, open(sys.argv[3], 'w'), indent=1, sort_keys=True)
print('jurisdictions', len(J))
print('WA', json.dumps(out['per_jurisdiction'].get('WA'), sort_keys=True))
print('national', json.dumps(out['national'], sort_keys=True))
