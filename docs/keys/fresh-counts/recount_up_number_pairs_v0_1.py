#!/usr/bin/env python3
"""Up run. Usage: recount_up_number_pairs_v0_1.py <medicare folder> <x folder> <housing inputs> <audits folder> <out json>"""
import csv, json, sys, glob, io, zipfile, hashlib, itertools, openpyxl
from collections import defaultdict
M, X, I, A, OUT = sys.argv[1:6]; csv.field_size_limit(10**8); L = defaultdict(set)
def rows(p):
    for e in ('utf-8-sig', 'cp1252'):
        try: open(p, encoding=e).read(); break
        except UnicodeDecodeError: pass
    return csv.DictReader(open(p, encoding=e, newline=''))
def npi(l, v):
    if v and v != '0000000000': L['npi', l].add(v)
for n, l in (('snf', 'V-0a'), ('hospital', 'V-07'), ('hha', 'V-25'), ('hospice', 'V-25'), ('fqhc', 'V-10'), ('rhc', 'V-10')):
    for x in rows(f'{M}/{n}_e.csv'):
        npi(l, x['NPI'])
        if n == 'hospital' and 'Y' in (x['SUBGROUP - PSYCHIATRIC'], x['SUBGROUP - PSYCHIATRIC UNIT']): npi('V-0b', x['NPI'])
for x in rows(f'{M}/ppef.csv'):
    t = x['PROVIDER_TYPE_DESC']
    for ok, l in (('CLINIC/GROUP' in t, 'V-10'), (t.startswith('PRACTITIONER'), 'V-20'), ('OPIOID' in t, 'V-28'), (t.endswith('PHARMACY'), 'S-0')):
        if ok: npi(l, x['NPI'])
for f, c, l in (('optout', 'NPI', 'V-20'), ('otp', 'NPI', 'V-28'), ('partd', 'Prscrbr_NPI', 'S-0'), ('leie', 'NPI', 'S-8'), ('revoked', 'NPI', 'S-8')):
    for x in rows(f'{X}/{f}.csv'): npi(l, x[c])
def ein(v):
    v = str(v or '').strip().replace('-', ''); v = v.zfill(9) if v.isdigit() else ''
    return v if len(v) == 9 and len(set(v)) > 1 else ''
OUTN = {'V-02': ['ST VINCENT CHARITY'], 'V-07': ['UCARE MINNESOTA', 'MEMORIALCARE SELECT', 'CARESOURCE KENTUCKY', 'KAISER FOUNDATION HEALTH PLAN OF WASH', 'WOODLAND POND', 'INDIANA MASONIC HOME'], 'V-10': ['HEALTH INSURANCE PLAN OF GREATER', 'DELTA DENTAL PLAN OF MICHIGAN'], 'V-25': ['DELTA DENTAL OF KANSAS'], 'S-2': ['ENBRIDGE EMPLOYEE', 'EMPLOYMENT SERVICES']}
def te(l, v, n):
    v = ein(v)
    if v and not n.upper().startswith(tuple(OUTN.get(l, ['\0']))): L['ein', l].add(v)
CAT = {c: l for l, s in {'V-0a': 'E91', 'V-0b': 'F30 F31 F32 F33', 'V-02': 'P30 P31 P32 P33', 'V-07': 'E20 E21 E22 E24', 'V-10': 'E30 E32', 'V-12': 'W80', 'V-21': 'B29', 'V-25': 'E92 P74', 'V-28': 'F20 F21 F22'}.items() for c in s.split()}
irs = set()
for p in glob.glob(f'{I}/eo?.csv'):
    for x in csv.DictReader(open(p, encoding='latin-1')):
        irs.add(ein(x['EIN'])); l = CAT.get(x['NTEE_CD'][:3])
        if l: te(l, x['EIN'], x['NAME'])
Z = lambda z, n: csv.DictReader(io.TextIOWrapper(z.open(n), 'utf-8-sig', errors='replace'))
with zipfile.ZipFile(f'{I}/f5500_2024.zip') as z:
    for x in Z(z, 'f_5500_2024_latest.csv'):
        b = x['BUSINESS_CODE']; e = x['SPONS_DFE_EIN']
        for k, l in (('622', 'V-07'), ('2211', 'V-12'), ('2212', 'V-12'), ('2213', 'V-12'), ('237', 'V-13'), ('3116', 'V-14'), ('4411', 'V-16'), ('4412', 'V-16'), ('6216', 'V-25'), ('5613', 'S-2')):
            if b.startswith(k) and not (l in ('S-2', 'V-16') and ein(e) in irs): te(l, e, x['SPONSOR_DFE_NAME'])
ue = lambda l, u: L['uei', l].add(u) if u and len(u) == 12 and u.isalnum() else None
with zipfile.ZipFile(f'{I}/hd2024.zip') as z:
    for x in Z(z, 'HD2024.csv'):
        if x['CONTROL'].strip() == '3':
            te('V-11', x['EIN'], x['INSTNM'])
            for u in x['UEIS'].upper().replace('|', ' ').split(): ue('V-11', u)
with zipfile.ZipFile(f'{I}/mlr2024.zip') as z:
    for x in Z(z, 'MR_Submission_Template_Header.csv'): te('V-09', x['federal_ein'], x['company_name'])
for p in glob.glob(f'{I}/br/*.zip'):
    with zipfile.ZipFile(p) as z:
        for x in Z(z, [n for n in z.namelist() if n.lower().endswith('.csv')][0]): te('V-09', x['TIN'], '')
for i, x in enumerate(openpyxl.load_workbook(f'{I}/pbgc.xlsx', read_only=True).worksheets[0].iter_rows(values_only=True)):
    if i: te('V-24', x[3], str(x[1]))
for l, v in json.load(open(f'{I}/usa_recipients.json')).items():
    if not l.startswith('V-01'):
        for x in v: ue(l, x['uei'])
for p in glob.glob(f'{A}/fac_*.json'):
    for x in json.load(open(p)):
        for k, v in x.items():
            if k.endswith('_ein'): te('S-6', v, '')
            if k.endswith('_uei'): ue('S-6', (v or '').strip().upper())
for x in rows(f'{X}/sam.csv'):  # key v0.2
    npi('S-8', x['NPI'].strip()); ue('S-8', x['Unique Entity ID'].strip().upper())
for x in rows(f'{X}/ebsa.csv'): te('V-06', x['EIN'], x['PLAN_ADMIN'])
for t in ('ein', 'uei'): L[t, 'S-9'] = set(L[t, 'S-6'])
P = {}
for (t, a), (s, b) in itertools.combinations(sorted(L), 2):
    if t == s: z = L[t, a] & L[s, b]; P[f'{t}|{a}|{b}'] = [len(z), hashlib.sha256('\n'.join(sorted(z)).encode()).hexdigest()]
json.dump({'lanes': {'|'.join(k): len(v) for k, v in L.items()}, 'pairs': P}, open(OUT, 'w')); print({'|'.join(k): len(v) for k, v in L.items()}, len(P))
