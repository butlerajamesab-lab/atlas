#!/usr/bin/env python3
"""Independent recount of the core elder-care totals for every state, straight from the frozen CMS files.

Written for the national answer key, before any national build. Shares no code with build_wa_bundle.py.
Usage: python3 -I recount_core.py <cms_dir> <out.json>
Rules (as the WA key states them): rows are counted once (exact duplicate rows dropped);
T05 G..L, T07 J..L, T08 sum of Fine Amount where Penalty Type=Fine, T09 Penalty Type=Payment Denial,
T10 tag 0600, T11 tag 0600 graded A..F, T12/T13 PBJ CY2026Q2 rows/homes, T15/T16 provider Chain ID homes/chains.
"""
import csv, collections, json, sys
D, OUT = sys.argv[1], sys.argv[2]
def rows(fn, enc='utf-8-sig'):
    seen = set()
    for r in csv.DictReader(open(f'{D}/{fn}', newline='', encoding=enc)):
        k = tuple(sorted(r.items()))
        if k in seen: continue
        seen.add(k); yield r
S = collections.defaultdict(lambda: collections.defaultdict(int)); sets = collections.defaultdict(lambda: collections.defaultdict(set))
for r in rows('NH_ProviderInfo_Nov2026.csv'):
    s = r['State']; S[s]['T01'] += 1
    if r.get('Chain ID', '').strip(): S[s]['T15'] += 1; sets[s]['chains'].add(r['Chain ID'].strip())
for r in rows('NH_HealthCitations_Nov2026.csv'):
    s = r['State']; g = r['Scope Severity Code']; S[s]['T02'] += 1
    if g in 'GHIJKL' and g: S[s]['T05'] += 1; sets[s]['g'].add(r['CMS Certification Number (CCN)'])
    if g in ('J', 'K', 'L'): S[s]['T07'] += 1
    if r['Deficiency Tag Number'] == '0600':
        S[s]['T10'] += 1
        if g in ('A', 'B', 'C', 'D', 'E', 'F'): S[s]['T11'] += 1
for r in rows('NH_FireSafetyCitations_Nov2026.csv'): S[r['State']]['T03'] += 1
for r in rows('NH_Penalties_Nov2026.csv'):
    s = r['State']; S[s]['T04'] += 1
    if r['Penalty Type'] == 'Fine': S[s]['T08'] += int(float(r['Fine Amount'] or 0))
    if r['Penalty Type'] == 'Payment Denial': S[s]['T09'] += 1
for r in rows('PBJ_dailynursestaffing_CY2026Q2.csv', 'latin-1'):
    s = r['STATE']; S[s]['T12'] += 1; sets[s]['pbj'].add(r['PROVNUM'])
out = {}
for s in sorted(S):
    v = dict(S[s]); v['T06'] = len(sets[s]['g']); v['T13'] = len(sets[s]['pbj']); v['T16'] = len(sets[s]['chains'])
    out[s] = {k: v.get(k, 0) for k in ('T01', 'T02', 'T03', 'T04', 'T05', 'T06', 'T07', 'T08', 'T09', 'T10', 'T11', 'T12', 'T13', 'T15', 'T16')}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(len(out), 'states/territories;', 'WA', out.get('WA'))
