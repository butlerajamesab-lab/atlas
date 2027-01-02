#!/usr/bin/env python3
"""Rows up: reads EPA's files line by line, no SQL. Usage: ... <folder of EPA csv files> <out json>"""
import csv, json, sys, os
from datetime import date
from multiprocessing import Pool
D, OUT = sys.argv[1:3]
def rows(f, s=0, e=None):
    with open(f'{D}/{f}', 'rb') as h:
        head = next(csv.reader([h.readline().decode('utf-8', 'replace')]))
        if s: h.seek(s); h.readline()
        def it():
            while e is None or h.tell() <= e:
                l = h.readline()
                if not l: return
                yield l.decode('utf-8', 'replace')
        for r in csv.reader(it()): yield head, r
def dt(s):
    try: m, d, y = s.split('/'); return date(int(y), int(m), int(d))
    except ValueError: return None
def viol(a):
    s, e = a; out = {}; ix = None
    for h, r in rows('SDWA_VIOLATIONS_ENFORCEMENT.csv', s, e):
        if ix is None: ix = [h.index(c) for c in ('PWSID', 'VIOLATION_ID', 'IS_HEALTH_BASED_IND', 'VIOLATION_STATUS', 'NON_COMPL_PER_BEGIN_DATE')]
        if len(r) == len(h) and r[ix[2]] == 'Y': out[(r[ix[0]], r[ix[1]])] = (r[ix[3]], r[ix[4]][-4:])
    return out
def systems(_):
    S = {}
    for h, r in rows('SDWA_PUB_WATER_SYSTEMS.csv'): x = dict(zip(h, r)); S[x['PWSID']] = (x['PWS_ACTIVITY_CODE'], x['PWS_TYPE_CODE'], x['PRIMACY_AGENCY_CODE'])
    return S
def visits(_):
    V = {}
    for h, r in rows('SDWA_SITE_VISITS.csv'):
        if r[5] == 'SNSV':
            d = dt(r[3])
            if d and (r[1] not in V or d > V[r[1]]): V[r[1]] = d
    return V
def permits(_):
    P = {}
    for h, r in rows('ICIS_PERMITS.csv'):
        x = dict(zip(h, r))
        if x['PERMIT_TYPE_CODE'] == 'NPD' and x['VERSION_NMBR'] == '0':  # 0 is the current version, key v0.3
            P.setdefault(x['EXTERNAL_PERMIT_NMBR'], []).append((int(x['VERSION_NMBR'] or 0), x['PERMIT_STATUS_CODE'], x['MAJOR_MINOR_STATUS_FLAG'], x['AGENCY_TYPE_CODE'], x['EXPIRATION_DATE']))
    return P
def insp(_):
    L = {}
    for h, r in rows('NPDES_INSPECTIONS.csv'):
        d = None if r[5].strip().endswith('(IU)') else dt(r[8])  # key v0.4
        if d and (r[1] not in L or d > L[r[1]]): L[r[1]] = d
    return L
if __name__ == '__main__':
    n = os.path.getsize(f'{D}/SDWA_VIOLATIONS_ENFORCEMENT.csv'); k = 16; c = [(i*n//k, (i+1)*n//k) for i in range(k)]
    with Pool(4) as p:
        a = [p.apply_async(f, (0,)) for f in (systems, visits, permits, insp)]; vs = {}
        for o in p.imap_unordered(viol, c): vs.update(o)
        S, SV, P, I = [x.get() for x in a]
    act = {s for s, x in S.items() if x[0] == 'A'}; R = {}
    for m, st in (('R035', 'Unaddressed'), ('R037', 'Addressed'), ('R038', 'Archived')): R[m] = [f'{a}|{b}' for (a, b), (q, y) in vs.items() if q == st and a in act]
    R['R036'] = [s for s, x in S.items() if x[2].isdigit()]; R['R036_active'] = [s for s in R['R036'] if s in act]
    R['R039'] = [s for s in act if S[s][1] == 'CWS' and not S[s][2].isdigit() and SV.get(s, date(1900, 1, 1)) < date(2021, 6, 30)]
    cont = [(p, v) for p, vv in P.items() for v in vv if v[1] == 'ADC']; R['R041'] = [p for p, v in cont]
    R['R042'] = [p for p, v in cont if dt(v[4]) and dt(v[4]) <= date(2021, 12, 20)]; R['R043'] = [p for p, v in cont if v[3].startswith('EP')]
    R['R044'] = [p for p, vv in P.items() for v in vv if v[1] == 'EXP']
    mj = [p for p, vv in P.items() for v in vv if v[1] in ('EFF', 'ADC') and v[2] == 'M']; R['R045_base'] = mj; R['R045'] = [p for p in mj if I.get(p, date(1900, 1, 1)) < date(2025, 12, 20)]
    json.dump({k: sorted(v) for k, v in R.items()}, open(OUT, 'w')); print({k: (len(v), len({x.split('|')[0] for x in v})) for k, v in R.items()})
