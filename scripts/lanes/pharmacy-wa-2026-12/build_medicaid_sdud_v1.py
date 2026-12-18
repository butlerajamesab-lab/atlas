#!/usr/bin/env python3
"""Pharmacy lane, Medicaid drug spending v1: CMS State Drug Utilization Data 2024, every WA row with the FDA NDC
Directory's record for its NDC, and every state's totals beside WA's, for all drugs and three drug groups.

Written after MEDICAID_SDUD_KEY_v0.1 was committed (atlas e896358), as step 8 of the pharmacy lane plan Alexander
gave the go on (card, 2026-12-18 19:49 UTC). He allowed the FDA host on the environment card (about 22:40 UTC).

The drug-class rule is the key's: FDA's Established Pharmacologic Class terms printed on the NDC's FDA record,
never a drug name. An NDC can sit in two groups (buprenorphine with naloxone), so group totals overlap.
Suppressed SDUD rows are counted as rows and add nothing to prescriptions or dollars. XX is CMS's national rows,
as printed. State level only: no prescriber, pharmacy, facility or patient. No rank, ratio or verdict word.

How this differs from the key's recount, on purpose: it reads the FDA files by splitting lines on tabs (the
recount uses the csv module), reads SDUD with DictReader, writes the three files, and takes every graded value
from the files it wrote, read back from disk. The recount's state totals came from data.medicaid.gov's own sums.
Usage: python3 -I build_medicaid_sdud_v1.py <key_v0.1> <sdud_dir> <ndctext.zip> <ndc_excluded.zip> <reference_dir> <out_dir>
"""
import collections, csv, hashlib, io, json, os, re, shutil, sys, zipfile
from decimal import Decimal

KEY, SDUD, NDCZ, EXCZ, REF, OUT = sys.argv[1:7]
K = json.load(open(KEY, encoding='utf-8'))
E = K['expected']
GROUPS = K['definitions']['groups']
GNAMES = list(GROUPS)
TYPES, QUARTERS = ['FFSU', 'MCOU', 'both'], ['1', '2', '3', '4', 'year']
MONEY = ['Total Amount Reimbursed', 'Medicaid Amount Reimbursed', 'Non Medicaid Amount Reimbursed']
FDA_COLS = ['fda_record', 'fda_proprietary_name', 'fda_nonproprietary_name', 'fda_substance_name', 'fda_pharm_classes', 'fda_dea_schedule', 'lane_groups']
TOT_COLS = ['state', 'drug_group', 'utilization_type', 'quarter', 'rows', 'suppressed_rows', 'prescriptions',
            'total_amount_reimbursed', 'medicaid_amount_reimbursed', 'non_medicaid_amount_reimbursed']
NDC_COLS = ['ndc'] + FDA_COLS
C2 = Decimal('0.01')
csv.field_size_limit(1 << 30)
os.makedirs(OUT, exist_ok=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


for f, want in K['inputs']['input_sha256'].items():
    p = {os.path.basename(NDCZ): NDCZ, os.path.basename(EXCZ): EXCZ}.get(f, os.path.join(SDUD, f))
    if f.endswith('_Geo.csv'):
        continue  # the Part D file serves only the key's reference comparison
    if sha(p) != want:
        raise SystemExit(f'{f}: fingerprint differs from the key')


def lines(z, member, enc):
    with zipfile.ZipFile(z) as zz:
        text = zz.read(member).decode(enc)
    rows = [ln.split('\t') for ln in text.split('\r\n') if ln != '']
    head = rows[0]
    return [dict(zip(head, r)) for r in rows[1:]]


# 1. FDA NDC map (listed first, then excluded; first record of an NDC wins)
fda, f01 = {}, collections.Counter()
for z, pkg, prd, penc, tag in ((NDCZ, 'package.txt', 'product.txt', 'latin-1', 'listed'),
                               (EXCZ, 'Packages_excluded.txt', 'Products_excluded.txt', 'latin-1', 'excluded')):
    prods = {p['PRODUCTID']: p for p in lines(z, prd, penc)}
    for r in lines(z, pkg, 'utf-8'):
        parts = r['NDCPACKAGECODE'].split('-')
        if len(parts) != 3 or not all(x.isdigit() for x in parts) or [len(x) for x in parts] not in ([4, 4, 2], [5, 3, 2], [5, 4, 1]):
            f01[f'{tag}_package_code_not_10_digit_ndc'] += 1
            continue
        ndc = parts[0].rjust(5, '0') + parts[1].rjust(4, '0') + parts[2].rjust(2, '0')
        if ndc in fda:
            f01[f'{tag}_ndc_already_mapped'] += 1
            continue
        p = prods.get(r['PRODUCTID'], {})
        pc = p.get('PHARM_CLASSES', '')
        terms = {t.strip() for t in pc.split(',')}
        fda[ndc] = {'fda_record': tag, 'fda_proprietary_name': ' '.join(x for x in (p.get('PROPRIETARYNAME', ''), p.get('PROPRIETARYNAMESUFFIX', '')) if x),
                    'fda_nonproprietary_name': p.get('NONPROPRIETARYNAME', ''), 'fda_substance_name': p.get('SUBSTANCENAME', ''),
                    'fda_pharm_classes': pc, 'fda_dea_schedule': p.get('DEASCHEDULE', ''),
                    'lane_groups': '|'.join(g for g in GNAMES if terms & set(GROUPS[g]))}
        f01[f'{tag}_ndc_mapped'] += 1
NONE = {c: '' for c in FDA_COLS} | {'fda_record': 'none'}

# 2. SDUD, one state at a time: totals for every state; WA rows kept
tot = collections.defaultdict(lambda: [0, 0, 0, Decimal(0), Decimal(0), Decimal(0)])
min_rx, all_ndcs, wa_rows, sdud_head = {}, set(), [], None
for f in sorted(x for x in os.listdir(SDUD) if re.fullmatch(r'sdud-2024-[A-Z]{2}\.csv', x)):
    st = f[10:12]
    with open(os.path.join(SDUD, f), encoding='utf-8', newline='') as fh:
        rd = csv.DictReader(fh)
        sdud_head = sdud_head or rd.fieldnames
        for r in rd:
            all_ndcs.add(r['NDC'])
            sup = r['Suppression Used'] == 'true'
            n = int(r['Number of Prescriptions']) if r['Number of Prescriptions'] else 0
            money = [Decimal(r[c]) if r[c] else Decimal(0) for c in MONEY]
            if not sup and r['Number of Prescriptions']:
                min_rx[st] = min(min_rx.get(st, n), n)
            groups = ['all_drugs'] + [g for g in fda.get(r['NDC'], NONE)['lane_groups'].split('|') if g]
            for g in groups:
                for t in (r['Utilization Type'], 'both'):
                    for q in (r['Quarter'], 'year'):
                        a = tot[(st, g, t, q)]
                        a[0] += 1; a[1] += sup; a[2] += n
                        for j in range(3):
                            a[3 + j] += money[j]
            if st == 'WA':
                wa_rows.append(r)

# 3. write the three files
def write(name, cols, rows):
    with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


wa_rows.sort(key=lambda r: (r['NDC'], r['Utilization Type'], int(r['Quarter'])))
write('wa-medicaid-sdud-2024-by-ndc.csv', sdud_head + FDA_COLS,
      [[r[c] for c in sdud_head] + [fda.get(r['NDC'], NONE)[c] for c in FDA_COLS] for r in wa_rows])
states = sorted({k[0] for k in tot})
write('medicaid-sdud-2024-state-totals.csv', TOT_COLS,
      [[st, g, t, q] + (lambda a: [a[0], a[1], a[2]] + [str(x.quantize(C2)) for x in a[3:]])(tot.get((st, g, t, q), [0, 0, 0, Decimal(0), Decimal(0), Decimal(0)]))
       for st in states for g in ['all_drugs'] + GNAMES for t in TYPES for q in QUARTERS])
write('medicaid-sdud-2024-ndc-groups.csv', NDC_COLS,
      [[n] + [fda[n][c] for c in FDA_COLS] for n in sorted(all_ndcs) if n in fda and fda[n]['lane_groups']])

# 4. read the files back and measure
def back(name):
    with open(os.path.join(OUT, name), newline='', encoding='utf-8') as fh:
        rd = csv.DictReader(fh)
        return rd.fieldnames, list(rd)


wh, W = back('wa-medicaid-sdud-2024-by-ndc.csv')
th, T = back('medicaid-sdud-2024-state-totals.csv')
nh, N = back('medicaid-sdud-2024-ndc-groups.csv')
TT = {(r['state'], r['drug_group'], r['utilization_type'], r['quarter']): r for r in T}
rxw = lambda r: int(r['Number of Prescriptions'] or 0)
grp = lambda r: [g for g in r['lane_groups'].split('|') if g]


def cov(r):
    if r['fda_record'] == 'none':
        return 'no FDA record'
    return r['fda_record'] + (' record, class printed' if r['fda_pharm_classes'] else ' record, no class')


f02 = collections.defaultdict(lambda: [set(), 0])
for r in W:
    f02[cov(r)][0].add(r['NDC']); f02[cov(r)][1] += rxw(r)
g02 = collections.defaultdict(lambda: [set(), 0, 0, 0, Decimal(0)])
g04 = collections.defaultdict(collections.Counter)
f04 = collections.Counter()
for r in W:
    for g in grp(r):
        a = g02[g]
        a[0].add(r['NDC']); a[1] += 1; a[2] += r['Suppression Used'] == 'true'; a[3] += rxw(r); a[4] += Decimal(r['Total Amount Reimbursed'] or '0')
        g04[g][r['fda_substance_name']] += rxw(r)
    if len(grp(r)) > 1:
        f04[r['lane_groups']] += rxw(r)
row = lambda st, g, t, q: TT[(st, g, t, q)]
measured = {
    'S01_state_files_and_rows': {st: int(row(st, 'all_drugs', 'both', 'year')['rows']) for st in states},
    'S02_server_by_state_type_rows_suppressed_rx_total_medicaid_nonmedicaid': {
        f'{st}|{t}': [int(x['rows']), int(x['suppressed_rows']), int(x['prescriptions']), x['total_amount_reimbursed'], x['medicaid_amount_reimbursed'], x['non_medicaid_amount_reimbursed']]
        for st in states for t in TYPES[:2] for x in [row(st, 'all_drugs', t, 'year')] if int(x['rows'])},
    'S03_server_wa_by_quarter_type_rows_rx_total': {f'{q}|{t}': [int(x['rows']), int(x['prescriptions']), x['total_amount_reimbursed']]
                                                    for q in QUARTERS[:4] for t in TYPES[:2] for x in [row('WA', 'all_drugs', t, q)] if int(x['rows'])},
    'S04_wa_distinct_ndcs': len({r['NDC'] for r in W}),
    'S05_min_prescriptions_on_unsuppressed_rows_by_state': dict(sorted(min_rx.items())),
    'F01_fda_map': dict(sorted(f01.items())),
    'F02_wa_ndcs_and_rx_by_fda_record': {k: [len(v[0]), v[1]] for k, v in sorted(f02.items())},
    'F03_fda_ndcs_in_more_than_one_group_by_combination': dict(sorted(collections.Counter(v['lane_groups'] for v in fda.values() if '|' in v['lane_groups']).items())),
    'F04_wa_rx_by_group_combination': dict(sorted(f04.items())),
    'N01_ndcs_in_any_2024_file_and_in_a_group': [len(all_ndcs), len(N), {g: sum(1 for r in N if g in grp(r)) for g in GNAMES}],
    'G02_wa_by_group_ndcs_rows_suppressed_rx_total': {g: [len(a[0]), a[1], a[2], a[3], str(a[4].quantize(C2))] for g, a in sorted(g02.items())},
    'G03_state_by_group_rows_suppressed_rx_total': {f'{st}|{g}': [int(x['rows']), int(x['suppressed_rows']), int(x['prescriptions']), x['total_amount_reimbursed']]
                                                    for st in states for g in sorted(GNAMES) for x in [row(st, g, 'both', 'year')] if int(x['rows'])},
    'G04_wa_rx_by_group_and_fda_substance': {g: dict(sorted(c.items())) for g, c in sorted(g04.items())},
}
grade = {k: measured[k] == E[k] for k in E}

# 5. traps
with open(os.path.join(SDUD, 'sdud-2024-WA.csv'), encoding='utf-8', newline='') as fh:
    raw = sorted((tuple(r) for r in list(csv.reader(fh))[1:]), key=lambda r: (r[2], r[0], int(r[7])))
FLAG = re.compile(r'rank|score|percent|ratio|per_capita|per_enrollee|outlier|excess|abnormal|suspicious|worst|\btop\b', re.I)
sup_rows = [r for r in W if r['Suppression Used'] == 'true']
traps = {
    'no group from a drug name: lane_groups follows from fda_pharm_classes': all(
        r['lane_groups'] == '|'.join(g for g in GNAMES if {t.strip() for t in r['fda_pharm_classes'].split(',')} & set(GROUPS[g])) for r in W + N),
    'suppressed rows add nothing': all(not r['Number of Prescriptions'] and not any(r[c] for c in MONEY) for r in sup_rows)
                                   and int(row('WA', 'all_drugs', 'both', 'year')['prescriptions']) == sum(rxw(r) for r in W),
    'XX rows are CMS national rows as printed': int(row('XX', 'all_drugs', 'both', 'year')['prescriptions'])
                                                != sum(int(row(st, 'all_drugs', 'both', 'year')['prescriptions']) for st in states if st != 'XX'),
    'no prescriber, pharmacy, facility or patient column': not any(re.search(r'npi|prescriber|pharmacy|facility|ccn|patient|beneficiar', c, re.I) for c in wh + th + nh),
    'no rank, score, ratio column; no flag word in a column name': not any(FLAG.search(c) for c in wh + th + nh),
    'WA SDUD columns equal the held export, row for row': [tuple(r[c] for c in sdud_head) for r in W] == raw,
    'files sorted as defined': [r['ndc'] for r in N] == sorted(r['ndc'] for r in N)
                               and [(r['state'], ['all_drugs', *GNAMES].index(r['drug_group']), TYPES.index(r['utilization_type']), QUARTERS.index(r['quarter'])) for r in T]
                               == sorted((r['state'], ['all_drugs', *GNAMES].index(r['drug_group']), TYPES.index(r['utilization_type']), QUARTERS.index(r['quarter'])) for r in T)
                               and len(T) == len(states) * 4 * 3 * 5,
}
result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'graded': grade, 'passed': sum(grade.values()),
          'of': len(grade), 'traps_checked': traps, 'measured': measured,
          'inputs_sha256': {os.path.basename(NDCZ): sha(NDCZ), os.path.basename(EXCZ): sha(EXCZ), 'sdud_files': len(states)}}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True, ensure_ascii=False)

# 6. tools and reference
os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
for p in (os.path.abspath(__file__), os.path.join(os.path.dirname(KEY), 'medicaid_sdud_recount_v1.py')):
    shutil.copyfile(p, os.path.join(OUT, 'tools', os.path.basename(p)))
os.makedirs(os.path.join(OUT, 'reference'), exist_ok=True)
shutil.copyfile(KEY, os.path.join(OUT, 'reference', os.path.basename(KEY)))
for f in sorted(os.listdir(REF)):
    shutil.copyfile(os.path.join(REF, f), os.path.join(OUT, 'reference', f))
print(json.dumps({k: result[k] for k in ('passed', 'of', 'graded', 'traps_checked')}, indent=1, sort_keys=True))
if result['passed'] != result['of'] or not all(traps.values()):
    raise SystemExit('key or trap check failed')
