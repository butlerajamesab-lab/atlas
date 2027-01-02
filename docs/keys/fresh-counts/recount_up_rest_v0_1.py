#!/usr/bin/env python3
"""Up run for key v0.3's added measures. Plain Python, row by row.
Usage: recount_up_rest_v0_1.py <nov csv folder> <pbj csv> <owners csv> <enrollments csv> <cost report folder> <tag list text> <out json>"""
import csv, sys, json, re, datetime as dt
from collections import defaultdict
N, PBJ, OWN, ENR, HC, TAGS, OUT = sys.argv[1:8]; I = 'CMS Certification Number (CCN)'; res = {}
rd = lambda p, e='utf-8-sig': csv.DictReader(open(p, encoding=e, newline=''))
homes = {x[I]: x for x in rd(f'{N}/NH_ProviderInfo_Nov2026.csv')}
res['R015'] = sorted(c for c, x in homes.items() if x['Reported Total Nurse Staffing Hours per Resident per Day'] and x['Case-Mix Total Nurse Staffing Hours per Resident per Day'] and float(x['Reported Total Nurse Staffing Hours per Resident per Day']) < float(x['Case-Mix Total Nurse Staffing Hours per Resident per Day']))
std = defaultdict(list)
for x in rd(f'{N}/NH_SurveyDates_Nov2026.csv'):
    if x['Type of Survey'] == 'Health Standard': std[x[I]].append(x['Survey Date'])
for v in std.values(): v.sort(reverse=True)
g = defaultdict(list)
for c, v in std.items():
    if len(v) > 1 and v[1] >= '2022-01-01': g[homes[c]['State']].append((dt.date.fromisoformat(v[0]) - dt.date.fromisoformat(v[1])).days)
res['R008'] = sorted(s for s, v in g.items() if sum(v) / len(v) > 365.25)
red = set(re.findall(r'F(\d{3})\s+\*(?!\*)', open(TAGS).read())) | {'684'}
bad = defaultdict(set)
for x in rd(f'{N}/NH_HealthCitations_Nov2026.csv'):
    if x['Standard Deficiency'] == 'Y' and x['Deficiency Tag Number'].lstrip('0') in red and x['Scope Severity Code'] in 'FHIJKL': bad[x[I]].add(x['Survey Date'])
res['R010'] = sorted(c for c, v in std.items() if len(v) > 2 and all(d in bad[c] for d in v[:3]))
H = 'Hrs_RNDON Hrs_RNadmin Hrs_RN Hrs_LPNadmin Hrs_LPN Hrs_CNA Hrs_NAtrn Hrs_MedAide'.split(); low = []; S = defaultdict(lambda: [0, 0, 0, 0])
def staffing(path):
    low, S = [], defaultdict(lambda: [0, 0, 0, 0]); wk = {}
    for x in rd(path, 'cp1252'):
        x = {k.upper().replace('_', '').replace('RNDONADMIN', 'RNDON'): v for k, v in x.items()}; n = float(x['MDSCENSUS'] or 0)
        if n <= 0: continue
        h = [round(float(x[k.upper().replace('_', '')] or 0) * 100) for k in H]; d = x['WORKDATE']
        if d not in wk: wk[d] = dt.date(int(d[:4]), int(d[4:6]), int(d[6:])).weekday() > 4
        if sum(h[:3]) < 800: low.append((x['PROVNUM'], d, sum(h[:3]), wk[d]))
        s = S[x['PROVNUM']]; w = 0 if wk[d] else 2; s[w] += sum(h); s[w + 1] += n
    return low, sorted(c for c, (a, b, e, f) in S.items() if b and f and a * f < e * b), len(S)
if __name__ == '__main__':
    low, res['R016'], res['pbj_homes'] = staffing(PBJ); res['R009'] = sorted({x[0] for x in low}); res['R009_days'] = [len(low), sum(x[2] == 0 for x in low), sum(x[3] for x in low)]
    enr = {x['ENROLLMENT ID']: (x['CCN'] or '')[:6] for x in rd(ENR, 'cp1252')}; pe, rt, np_, names = set(), set(), set(), defaultdict(set); nz = lambda s: re.sub(r'[^A-Z0-9]+', ' ', s.upper()).strip()
    for x in rd(OWN, 'cp1252'):
        c = enr.get(x['ENROLLMENT ID'])
        if c not in homes: continue
        if x['PRIVATE EQUITY COMPANY - OWNER'] == 'Y': pe.add(c)
        if x['REIT - OWNER'] == 'Y': rt.add(c)
        if x['ROLE CODE - OWNER'] == '43' and x['TYPE - OWNER'] == 'O' and x['NON PROFIT - OWNER'] != 'Y' and homes[c]['Ownership Type'].startswith('Non profit'): np_.add(c)
        f, m, l = x['FIRST NAME - OWNER'], x['MIDDLE NAME - OWNER'], x['LAST NAME - OWNER']
        names[c] |= {nz(x['ORGANIZATION NAME - OWNER']), nz(f'{f} {l}'), nz(f'{f} {m} {l}')} - {''}
    res['R014'], res['R019a'], res['R019b'] = sorted(np_), sorted(pe), sorted(rt)
    LL = {'LESSOR', 'LANDLORD', 'LEASE', 'REAL ESTATE', 'REAL ESTATE HOLDING', 'PROPERTY COMPANY', 'BUILDING LESSOR', 'BUILDING OWNER', 'BUILDING OWNER/LESSOR', 'BUILDING OWNER / LESSOR'}
    rpt = {x[0]: x[2] for x in csv.reader(open(f'{HC}/SNF10_2024_rpt.csv', encoding='cp1252'))}; rows = defaultdict(dict)
    for x in csv.reader(open(f'{HC}/SNF10_2024_alpha.csv', encoding='cp1252')):
        if x[1] == 'A810002' and rpt.get(x[0]) in homes: rows[x[0], x[2]][x[3]] = x[4].strip()
    a, b, w = set(), set(), set()
    for (r, _), v in rows.items():
        t = v.get('00600', '').upper(); c = rpt[r]
        if re.search('REAL ?EST|REALTY|LANDLORD|LESSOR|LEASE|PROPERT|RENT|BUILDING', t): w.add(c)
        if t in LL:
            a.add(c)
            if {nz(v.get('00200', '')), nz(v.get('00400', ''))} & names[c]: b.add(c)
    res['R018a'], res['R018b'], res['R018w'] = sorted(a), sorted(b), sorted(w)
    json.dump(res, open(OUT, 'w')); print({k: len(v) if isinstance(v, list) and len(v) != 3 else v for k, v in res.items()})
