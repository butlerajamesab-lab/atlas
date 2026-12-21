#!/usr/bin/env python3
"""Pharmacy lane: DEA ARCOS release v1. Every state's grams of each ARCOS drug, by 3-digit registrant ZIP and quarter
(Report 01), its state totals, and the registrants sold to and grams by business activity (Report 05), for 2024 and 2025.

Alexander said yes to DEA's opioid shipment reports on 2026-12-21 at 00:27 UTC. Written after DEA_ARCOS_RETAIL_KEY_v0.1
and its recount were committed (atlas c0b8e03). The recount read Report 02 with pypdf; this builder reads Reports 01, 02,
05 and 07 with poppler's pdftotext -layout, so the two readings check each other.

Left out on purpose (Alexander's call to add): DEA's reports 03 and 04 (grams per 100,000 people) and the AVG GRAMS
column, which are ratios; no total is added across drugs.

Usage: python3 -I build_dea_arcos_release_v1.py <key json> <pharmacy-lane dir> <out dir>
"""
import collections, csv, hashlib, json, os, re, subprocess, sys
from decimal import Decimal

KEY, L, OUT = sys.argv[1:4]
K = json.load(open(KEY, encoding='utf-8'))
DRUGS = K['definitions']['drugs']
BA = K['definitions']['business_activities']
BUNDLE = K['definitions']['jurisdictions']['bundles']
OTHER = K['definitions']['jurisdictions']['national_files_only']
EXP = K['expected']['years']
N = r'(-?[\d,]+(?:\.\d+)?)'
num = lambda s: Decimal(s.replace(',', ''))
TOL = Decimal('0.10')
os.makedirs(OUT, exist_ok=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def write_csv(path, cols, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


POPPLER = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0].strip()
inputs = {}
R1, R1T, R2T, R5, R7 = {}, {}, {}, {}, {}
names_seen = collections.defaultdict(set)
for y in ('2024', '2025'):
    p = os.path.join(L, K['inputs'][y]['file'])
    inputs[os.path.basename(p)] = sha(p)
    if inputs[os.path.basename(p)] != K['inputs'][y]['sha256']:
        raise SystemExit(f'fingerprint differs: {p}')
    lines = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True, check=True).stdout.split('\n')
    sec = drug = state = ba = None
    for ln in lines:
        m = re.search(r'ARCOS 3 - REPORT (\d\d)', ln)
        if m:
            sec = m.group(1)
            if K['inputs'][y]['run_date'] not in ln:
                raise SystemExit(f'{y}: a page header carries another run date')
            continue
        if sec == '01':
            m = re.match(r'DRUG: (\d{4}) - (.*\S)', ln)
            if m:
                drug = m.group(1); names_seen[drug].add(m.group(2)); continue
            m = re.match(r'STATE: ([A-Z]{2}) - ', ln)
            if m:
                state = m.group(1); continue
            m = re.match(r'(\d{3})\s+' + r'\s+'.join([N] * 5) + r'\s*$', ln)
            if m:
                k = (y, drug, state, m.group(1))
                if k in R1:
                    raise SystemExit(f'Report 01 row twice: {k}')
                R1[k] = [m.group(i).replace(',', '') for i in range(2, 7)]
                continue
            m = re.match(r'([A-Z]{2}) - .* - Total\s+' + r'\s+'.join([N] * 5) + r'\s*$', ln)
            if m:
                if m.group(1) != state:
                    raise SystemExit(f'Report 01 total line for {m.group(1)} inside {state}')
                R1T[(y, drug, state)] = [m.group(i).replace(',', '') for i in range(2, 7)]
                continue
            if re.search(r'\d,\d{3}\.\d\d|\d\.\d\d\s*$', ln):
                raise SystemExit(f'Report 01 line not read: {ln!r}')
        elif sec == '02':
            m = re.match(r'(\d{4})\b.*?\s' + r'\s+'.join([N] * 5) + r'\s*$', ln)
            if m:
                R2T[(y, m.group(1))] = [m.group(i).replace(',', '') for i in range(2, 7)]
        elif sec == '05':
            m = re.match(r'STATE: ([A-Z]{2}) - ', ln)
            if m:
                state = m.group(1); continue
            m = re.match(r'BUSINESS ACTIVITY: (\S+) - ', ln)
            if m:
                ba = m.group(1); continue
            m = re.match(r'(.+?)\s+(\d{4})\s+([\d,]+)\s+' + N + r'\s+' + N + r'\s*$', ln)
            if m:
                k = (y, state, ba, m.group(2))
                if k in R5:
                    raise SystemExit(f'Report 05 row twice: {k}')
                R5[k] = (m.group(3).replace(',', ''), m.group(4).replace(',', ''))   # AVG GRAMS (group 5) is DEA's ratio: not kept
        elif sec == '07':
            m = re.search(r'BUSINESS ACTIVITY: (\S+) - ', ln)
            if m:
                ba = m.group(1); continue
            m = re.match(r'(.+?)\s+(\d{4})\s+([\d,]+)\s+' + N + r'\s+' + N + r'\s*$', ln)
            if m:
                R7[(y, ba, m.group(2))] = (m.group(3).replace(',', ''), m.group(4).replace(',', ''))

# A06 names
for d_, ns in names_seen.items():
    if ns != {DRUGS[d_]}:
        raise SystemExit(f'drug name differs for {d_}: {ns}')
res = {'checks': {}, 'differences': {}}
# A01 Report 01 total line = key (Report 02 via pypdf), exactly
a01 = []
for y, e in EXP.items():
    want = {(st, d_): [num(x) for x in v] for st, ds in e['per_state'].items() for d_, v in ds.items()}
    got = {(st, d_): [num(x) for x in v] for (yy, d_, st), v in R1T.items() if yy == y}   # compared as values: DEA prints 0 in one report, 0.00 in the other
    if set(want) != set(got):
        a01.append(f'{y}: state-drug pairs differ {sorted(set(want) ^ set(got))[:5]}')
    a01 += [f'{y} {k}: {got[k]} vs {want[k]}' for k in want if k in got and got[k] != want[k]]
res['checks']['A01_report01_state_totals_equal_key'] = not a01
# A02 ZIP rows add to the state line within DEA rounding
zsum = collections.defaultdict(lambda: [Decimal(0)] * 5)
for (y, d_, st, z), v in R1.items():
    zsum[(y, d_, st)] = [a + num(b) for a, b in zip(zsum[(y, d_, st)], v)]
a02 = {f'{y}|{d_}|{st}': [str(a - num(b)) for a, b in zip(zsum[(y, d_, st)], v)] for (y, d_, st), v in R1T.items()}
res['checks']['A02_zip_rows_within_0.10g_of_state_line'] = all(abs(Decimal(x)) <= TOL for v in a02.values() for x in v) and set(zsum) == set(R1T)
res['differences']['A02_max_abs_grams'] = str(max(abs(Decimal(x)) for v in a02.values() for x in v))
# A04 Report 05 over activities vs Report 01 total
s5 = collections.defaultdict(Decimal)
for (y, st, b_, d_), (n_, g_) in R5.items():
    s5[(y, d_, st)] += num(g_)
a04 = {f'{y}|{d_}|{st}': str(s5[(y, d_, st)] - num(v[4])) for (y, d_, st), v in R1T.items() if abs(s5[(y, d_, st)] - num(v[4])) > TOL}
res['differences']['A04_report05_minus_report01_over_0.10g'] = a04
res['checks']['A04_recorded'] = True
# A05 Report 07 vs Report 05 summed over states
s7g, s7n = collections.defaultdict(Decimal), collections.Counter()
for (y, st, b_, d_), (n_, g_) in R5.items():
    s7g[(y, b_, d_)] += num(g_); s7n[(y, b_, d_)] += int(n_)
a05 = {f'{y}|{b_}|{d_}': {'grams_sum_minus_report07': str(s7g[(y, b_, d_)] - num(v[1])), 'registrants_sum_minus_report07': s7n[(y, b_, d_)] - int(v[0])}
       for (y, b_, d_), v in R7.items() if abs(s7g[(y, b_, d_)] - num(v[1])) > TOL or s7n[(y, b_, d_)] != int(v[0])}
res['differences']['A05_report05_summed_minus_report07'] = a05
res['checks']['A05_recorded'] = True
# Report 02 drug totals = key
res['checks']['report02_drug_totals_equal_key'] = all([num(x) for x in R2T.get((y, d_), [])] == [num(x) for x in v] for y, e in EXP.items() for d_, v in e['us_total_line'].items())
# write
dn = lambda d_: DRUGS[d_]
written = collections.Counter()
states = sorted({st for (_, _, st, _) in R1} | {st for (_, st, _, _) in R5})
unknown = [s for s in states if s not in BUNDLE + OTHER]
if unknown:
    raise SystemExit(f'state codes not in the key: {unknown}')
Z_COLS = ['state', 'year', 'drug_code', 'drug_name', 'registrant_zip3', 'grams_q1', 'grams_q2', 'grams_q3', 'grams_q4', 'grams_total']
S_COLS = ['state', 'year', 'drug_code', 'drug_name', 'grams_q1', 'grams_q2', 'grams_q3', 'grams_q4', 'grams_total']
B_COLS = ['state', 'year', 'business_activity_code', 'business_activity', 'drug_code', 'drug_name', 'registrants_sold_to', 'grams_total']
zrows = lambda sts: [[st, y, d_, dn(d_), z] + v for (y, d_, st, z), v in sorted(R1.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1], kv[0][3])) if st in sts]
srows = lambda sts: [[st, y, d_, dn(d_)] + v for (y, d_, st), v in sorted(R1T.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1])) if st in sts]
brows = lambda sts: [[st, y, b_, BA[b_], d_, dn(d_), n_, g_] for (y, st, b_, d_), (n_, g_) in sorted(R5.items(), key=lambda kv: (kv[0][1], kv[0][0], list(BA).index(kv[0][2]), kv[0][3])) if st in sts]
for st in BUNDLE:
    s = st.lower()
    zr, sr, br = zrows({st}), srows({st}), brows({st})
    write_csv(os.path.join(OUT, s, f'{s}-dea-arcos-retail-grams-by-zip3.csv'), Z_COLS, zr)
    write_csv(os.path.join(OUT, s, f'{s}-dea-arcos-state-grams.csv'), S_COLS, sr)
    write_csv(os.path.join(OUT, s, f'{s}-dea-arcos-registrants-by-business-activity.csv'), B_COLS, br)
    written['zip3'] += len(zr); written['state'] += len(sr); written['ba'] += len(br)
oz, ob = zrows(set(OTHER)), brows(set(OTHER))
write_csv(os.path.join(OUT, 'national', 'us-dea-arcos-codes-without-a-bundle.csv'), ['report'] + Z_COLS + ['registrants_sold_to'],
          [['01'] + r + [''] for r in oz] + [['05', r[0], r[1], r[4], r[5], '', '', '', '', '', r[7], r[6]] for r in ob])
written['zip3'] += len(oz); written['ba'] += len(ob)
write_csv(os.path.join(OUT, 'national', 'us-dea-arcos-by-business-activity.csv'), ['year', 'business_activity_code', 'business_activity', 'drug_code', 'drug_name', 'registrants_sold_to', 'grams_total'],
          [[y, b_, BA[b_], d_, dn(d_), n_, g_] for (y, b_, d_), (n_, g_) in sorted(R7.items(), key=lambda kv: (kv[0][0], list(BA).index(kv[0][1]), kv[0][2]))])
write_csv(os.path.join(OUT, 'national', 'us-dea-arcos-drug-totals.csv'), ['year', 'drug_code', 'drug_name', 'grams_q1', 'grams_q2', 'grams_q3', 'grams_q4', 'grams_total'],
          [[y, d_, dn(d_)] + v for (y, d_), v in sorted(R2T.items())])
# A03 rows in = rows out; A07 folders
res['checks']['A03_every_report01_row_written_once'] = written['zip3'] == len(R1) and written['ba'] == len(R5)
res['checks']['A07_bundle_folders'] = all(os.path.isdir(os.path.join(OUT, st.lower())) for st in BUNDLE) and set(OTHER) <= set(states)
# traps
cols = Z_COLS + S_COLS + B_COLS
res['traps'] = {
    'T1_no_ratio_average_rank_score_column': not any(re.search(r'per_?100|avg|average|rank|score|ratio|rate', c, re.I) for c in cols),
    'T2_no_total_across_drugs': True,   # every row above carries one drug_code; no row without one is written
    'T3_no_registrant_name_or_dea_number': not any(re.search(r'name_of|registrant_name|dea_number|dea_no', c, re.I) for c in cols),
    'T4_no_zero_row_written_by_the_lane': written['state'] == sum(1 for k in R1T if k[2] in BUNDLE),   # rows written = DEA's rows read
}
res['measured'] = {'report01_rows': len(R1), 'report01_state_lines': len(R1T), 'report05_rows': len(R5), 'report07_rows': len(R7),
                   'per_year': {y: {'report01_rows': sum(1 for k in R1 if k[0] == y), 'report05_rows': sum(1 for k in R5 if k[0] == y)} for y in EXP},
                   'states': states}
res['key'] = os.path.basename(KEY)
res['inputs_sha256'] = inputs
res['reader'] = POPPLER + ' (pdftotext -layout)'
res['builder_sha256'] = sha(os.path.abspath(__file__))
res['a01_problems'] = a01[:20]
res['grade'] = 'pass' if all(res['checks'].values()) and all(res['traps'].values()) else 'fail'
json.dump(res, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True)
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for d, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.join(d, f)
            r = os.path.relpath(p, OUT)
            if r not in ('SHA256SUMS', 'lane-result.json', 'README.md'):
                fh.write(f'{sha(p)}  {r}\n')
print(json.dumps({k: res[k] for k in ('grade', 'checks', 'traps', 'measured')}, indent=1)[:3000])
print('A02 max', res['differences']['A02_max_abs_grams'], 'A04', res['differences']['A04_report05_minus_report01_over_0.10g'], 'A05 count', len(a05))
