"""Independent recount for mental-health bundle key v0.3, written before any v3 builder code.

Different code paths from the builder: QCOR is read from the xlsx sheet XML as text with regex
(the builder reads the extracted WA rows file); the POS and IPF files are read with csv; the
SAMHSA and DOH files with json; the DSHS appendices with openpyxl and the report with pdftotext.

Usage: python3 -I key_recount_v3.py <inputs_dir> <private_dir> <out.json>
"""
import collections, csv, html, json, re, subprocess, sys, zipfile

IN, PRIV, OUT = sys.argv[1:4]
PSY_SUB = {'04', '24', '25'}
res = {}

# POS: WA hospitals
pos = list(csv.DictReader(open(f'{IN}/cms/pos_qies_hospital_and_other_Q3_2026.csv', encoding='latin-1', newline='')))
wa_hosp = [r for r in pos if r['STATE_CD'] == 'WA' and r['PRVDR_CTGRY_CD'] == '01']
psych_all = sorted(r['PRVDR_NUM'] for r in wa_hosp if r['PRVDR_CTGRY_SBTYP_CD'] in PSY_SUB)
psych_act = sorted(r['PRVDR_NUM'] for r in wa_hosp if r['PRVDR_CTGRY_SBTYP_CD'] in PSY_SUB and r['PGM_TRMNTN_CD'] == '00')
def beds(r):
    try:
        return int(r['PSYCH_UNIT_BED_CNT'] or 0)
    except ValueError:
        return 0
units = {r['PRVDR_NUM']: r for r in wa_hosp if r['PRVDR_CTGRY_SBTYP_CD'] not in PSY_SUB and r['PGM_TRMNTN_CD'] == '00' and beds(r) > 0}
ipf_ids = {r['Facility ID'] for r in csv.DictReader(open(f'{IN}/pdc/ipf_quality_by_facility__q9vs-r7wp__2026-10-19.csv', encoding='utf-8-sig', newline=''))}
res['units'] = {'ccns': sorted(units), 'count': len(units), 'beds': sum(beds(r) for r in units.values()),
                'with_ipf': sorted(c for c in units if c in ipf_ids), 'without_ipf': sorted(c for c in units if c not in ipf_ids),
                'subtypes': dict(collections.Counter(r['PRVDR_CTGRY_SBTYP_CD'] for r in units.values())),
                'min_max_beds': [min(beds(r) for r in units.values()), max(beds(r) for r in units.values())]}
res['psych_active'] = psych_act
res['places_with_medicare_psych_beds'] = [len(psych_act), len(units), len(psych_act) + len(units)]
res['wa_active_short_term_and_cah'] = [sum(1 for r in wa_hosp if r['PGM_TRMNTN_CD'] == '00' and r['PRVDR_CTGRY_SBTYP_CD'] == s) for s in ('01', '11')]

# QCOR: sheet XML as text
want = set(psych_all) | set(units)
z = zipfile.ZipFile(f'{IN}/qcor/Hospital_2567s_2010_to_2026YTD.xlsx')
f = z.open('xl/worksheets/sheet1.xml')
ROW = re.compile(r'<row\b[^>]*>(.*?)</row>', re.S)
CELL = re.compile(r'<c\b[^>]*?r="([A-Z]+)\d+"[^>]*>(.*?)</c>', re.S)
T = re.compile(r'<t[^>]*>(.*?)</t>', re.S)
buf, header, rows = '', None, []
while True:
    chunk = f.read(1 << 24)
    if not chunk:
        break
    buf += chunk.decode('utf-8')
    last = buf.rfind('</row>')
    if last < 0:
        continue
    part, buf = buf[:last + 6], buf[last + 6:]
    for m in ROW.finditer(part):
        d = {ref: html.unescape(''.join(T.findall(inner))) for ref, inner in CELL.findall(m.group(1))}
        if header is None:
            header = {v: k for k, v in d.items()}
            continue
        if d.get(header['CCN'], '') in want:
            rows.append(d)
g = lambda d, k: d.get(header[k], '')
num = lambda t: int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1
FAM = {'restraint_seclusion': lambda t: 154 <= num(t) <= 214, 'pharmaceutical_services': lambda t: 489 <= num(t) <= 509,
       'drug_administration': lambda t: t in ('A0405', 'A0406')}
def block(ccns):
    rs = [d for d in rows if g(d, 'CCN') in ccns]
    cit = [d for d in rs if g(d, 'Deficiency Tag Type') != 'Memo']
    return {'rows': len(rs), 'citations': len(cit), 'ccns_with_citation': len({g(d, 'CCN') for d in cit}),
            'condition_level': sum(1 for d in cit if g(d, 'Deficiency Tag Type') == 'Condition'),
            'surveys': len({(g(d, 'CCN'), g(d, 'Survey Event ID')) for d in rs}),
            'families': {k: [sum(1 for d in cit if fn(g(d, 'Deficiency Tag'))), len({g(d, 'CCN') for d in cit if fn(g(d, 'Deficiency Tag'))})] for k, fn in FAM.items()},
            'per_ccn_citations': {c: sum(1 for d in cit if g(d, 'CCN') == c) for c in sorted(ccns)},
            'date_range': [min((g(d, 'Survey Date') for d in rs), default=''), max((g(d, 'Survey Date') for d in rs), default='')]}
res['qcor_psych'] = block(set(psych_all))
res['qcor_units'] = block(set(units))

# SAMHSA locator, WA mental health
sm = json.load(open(f'{IN}/samhsa/findtreatment_exportsAsJson_v2_WA_mh_2026-12-18.json'))
wa = [x for x in sm['rows'] if x['state'] == 'WA']
def svc(x, code):
    return [t.strip() for s in x['services'] if s['f2'] == code for t in s['f3'].split(';')]
res['samhsa'] = {'recordCount': sm['recordCount'], 'rows': len(sm['rows']), 'wa_rows': len(wa),
                 'facility_type': dict(collections.Counter(t for x in wa for t in svc(x, 'FT'))),
                 'no_facility_type': sum(1 for x in wa if not svc(x, 'FT')),
                 'setting': dict(collections.Counter(t for x in wa for t in svc(x, 'SET')))}

# DOH open data, facility credential types (rows hold applicants' names: counted, never carried)
doh = json.load(open(f'{PRIV}/doh_facility_credentials_qxh8-f4bd.json'))
res['doh'] = {f'{k[0]}|{k[1]}': v for k, v in sorted(collections.Counter((x['credentialtype'], x['status']) for x in doh).items())}
res['doh_rows'] = len(doh)
res['doh_rows_with_a_name_other_than_placeholder'] = sum(1 for x in doh if (x.get('lastname'), x.get('firstname')) != ('DOH', 'Paper Application'))

# DSHS Trueblood November 2026 report
import openpyxl
def sheet_rows(path, title):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return [list(r) for r in wb[title].iter_rows(values_only=True)]
j = sheet_rows(f'{PRIV}/Trueblood-Report-2026-11-App-J.xlsx', 'Oct2026 In-Jail Fines Summary')
i = sheet_rows(f'{PRIV}/Trueblood-Report-2026-11-App-I.xlsx', 'Inpatient Oct2026 Fines Summary')
pick = lambda rs, name: [c for c in next(r for r in rs if name in r)[next(r for r in rs if name in r).index(name) + 1:] if c is not None]
res['trueblood_jail_fines_oct2026'] = {h: pick(j, h) for h in ('WESTERN STATE HOSPITAL', 'EASTERN STATE HOSPITAL', 'STATE HOSPITAL TOTAL')}
res['trueblood_case_note_says_person_days'] = any('person-days' in str(c) for r in j for c in r)
res['trueblood_inpatient_fines_oct2026'] = {h: pick(i, h) for h in ('WESTERN STATE HOSPITAL', 'EASTERN STATE HOSPITAL', 'STATE HOSPITAL TOTAL')}
txt = subprocess.run(['pdftotext', '-layout', f'{IN}/state/Trueblood-Report-2026-11.pdf', '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
p7 = ' '.join(txt.split('\f')[6].split())
m = re.search(r'Average monthly jail-based evalua.?.?on orders signed for July 2022-September 2026 o WSH: ([\d.]+) o ESH: ([\d.]+) o Both hospitals: ([\d.]+)', p7)
res['trueblood_avg_jail_eval_orders'] = [m.group(1), m.group(2), m.group(3)] if m else None
m2 = re.search(r'Average monthly restora.?.?on orders signed for July 2022-September 2026 o WSH: ([\d.]+) o ESH: ([\d.]+) o Both hospitals: ([\d.]+)', p7)
res['trueblood_avg_restoration_orders'] = [m2.group(1), m2.group(2), m2.group(3)] if m2 else None
json.dump(res, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
