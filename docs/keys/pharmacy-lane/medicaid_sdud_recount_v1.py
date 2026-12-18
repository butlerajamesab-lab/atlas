#!/usr/bin/env python3
"""Independent recount for MEDICAID_SDUD_KEY_v0.1 (pharmacy lane step 8: Medicaid drug spending, WA beside every state).

Written before the SDUD builder, on the plan Alexander gave the go on (card, 2026-12-18 19:49 UTC: "Go, hold every
raw file"); he allowed the FDA NDC directory host (www.accessdata.fda.gov) on the environment card at about
22:40 UTC so drugs could get a class by NDC.

Two paths, so the key does not rest on one reader:
  1. the data.medicaid.gov datastore's own server-side counts and sums for SDUD 2024 (dataset 61729e5a), grouped
     by state, utilization type and quarter: rows, suppressed rows, prescriptions and the three dollar fields;
  2. this script's own read of the 53 held per-state CSV exports, which must agree with path 1 exactly.
Drug groups come only from FDA's NDC Directory record for each NDC (official ID): the Established Pharmacologic
Class (EPC) terms FDA prints in PHARM_CLASSES. Nothing is assigned by drug name. Product-name prefixes are used
once, only to measure what the rule may miss (counted, never assigned).
Usage: python3 -I medicaid_sdud_recount_v1.py <sdud_dir> <ndctext.zip> <ndc_excluded.zip> <partd_geo.csv> <out.json>
"""
import collections, csv, functools, hashlib, io, json, os, re, sys, urllib.request, zipfile
from decimal import Decimal

SDUD, NDCZ, EXCZ, GEO, OUT = sys.argv[1:6]
DATASET = '61729e5a-7aa8-448c-8903-ba3e0cd0ea3c'
GROUPS = {
    'fda_epc_opioid_agonist': ['Opioid Agonist [EPC]', 'Partial Opioid Agonist [EPC]', 'Opioid Agonist/Antagonist [EPC]',
                               'Partial Opioid Agonist/Antagonist [EPC]', 'mu-Opioid Receptor Agonist [EPC]'],
    'fda_epc_opioid_antagonist': ['Opioid Antagonist [EPC]'],
    'fda_epc_antipsychotic': ['Atypical Antipsychotic [EPC]', 'Typical Antipsychotic [EPC]'],
}
MONEY = ['Total Amount Reimbursed', 'Medicaid Amount Reimbursed', 'Non Medicaid Amount Reimbursed']
csv.field_size_limit(1 << 30)


def api(body):
    req = urllib.request.Request(f'https://data.medicaid.gov/api/1/datastore/query/{DATASET}/0', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': 'public-data-fetch/1.0'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)['results']


def ten_to_eleven(code):
    """FDA package code (4-4-2, 5-3-2 or 5-4-1, hyphenated, 10 digits) to the 11-digit 5-4-2 NDC SDUD uses."""
    m = re.fullmatch(r'(\d{4,5})-(\d{3,4})-(\d{1,2})', code)
    if not m or sum(len(g) for g in m.groups()) != 10:
        return None
    return m.group(1).zfill(5) + m.group(2).zfill(4) + m.group(3).zfill(2)


def tsv(z, name, enc):
    with zipfile.ZipFile(z) as zz:
        return list(csv.DictReader(io.TextIOWrapper(zz.open(name), encoding=enc, newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))


# 1. server side: counts and sums by state x type, and WA by quarter x type
agg = lambda extra=None, groups=('state', 'utilization_type'): api({
    'properties': list(groups) + [{'expression': {'operator': 'count', 'operands': ['ndc']}, 'alias': 'rows'}] +
                  [{'expression': {'operator': 'sum', 'operands': [f]}, 'alias': f} for f in
                   ('number_of_prescriptions', 'total_amount_reimbursed', 'medicaid_amount_reimbursed', 'non_medicaid_amount_reimbursed')],
    'groupings': list(groups), 'conditions': extra or [], 'limit': 500, 'count': False, 'schema': False})
srv = {f"{r['state']}|{r['utilization_type']}": r for r in agg()}
srv_sup = {f"{r['state']}|{r['utilization_type']}": r['rows'] for r in agg([{'property': 'suppression_used', 'value': 'true', 'operator': '='}])}
srv_wa_q = {f"{r['quarter']}|{r['utilization_type']}": r for r in agg([{'property': 'state', 'value': 'WA', 'operator': '='}], ('quarter', 'utilization_type'))}
dec = lambda v: str(Decimal(v or '0').quantize(Decimal('0.01')))
S02 = {k: [int(srv[k]['rows']), int(srv_sup.get(k, 0)), int(Decimal(srv[k]['number_of_prescriptions'] or '0')),
           dec(srv[k]['total_amount_reimbursed']), dec(srv[k]['medicaid_amount_reimbursed']), dec(srv[k]['non_medicaid_amount_reimbursed'])]
       for k in sorted(srv)}
S03 = {k: [int(v['rows']), int(Decimal(v['number_of_prescriptions'] or '0')), dec(v['total_amount_reimbursed'])] for k, v in sorted(srv_wa_q.items())}

# 3. FDA NDC map: listed packages first, then excluded; first record of an NDC wins
fda = {}
fstat = collections.Counter()
for pz, pkg, prd, penc, tag in ((NDCZ, 'package.txt', 'product.txt', 'latin-1', 'listed'),
                                (EXCZ, 'Packages_excluded.txt', 'Products_excluded.txt', 'latin-1', 'excluded')):
    P = {r['PRODUCTID']: r for r in tsv(pz, prd, penc)}
    for r in tsv(pz, pkg, 'utf-8'):
        n = ten_to_eleven(r['NDCPACKAGECODE'])
        if n is None:
            fstat[f'{tag}_package_code_not_10_digit_ndc'] += 1
            continue
        if n in fda:
            fstat[f'{tag}_ndc_already_mapped'] += 1
            continue
        p = P.get(r['PRODUCTID'], {})
        classes = [c.strip() for c in (p.get('PHARM_CLASSES') or '').split(',') if c.strip()]
        fda[n] = {'record': tag, 'substance': p.get('SUBSTANCENAME', ''), 'classes': classes}
        fstat[f'{tag}_ndc_mapped'] += 1


@functools.lru_cache(maxsize=None)
def groups_of(ndc):
    """Every lane group whose EPC term FDA prints for this NDC (an NDC can be in two, e.g. buprenorphine with naloxone)."""
    v = fda.get(ndc)
    return tuple(g for g, terms in GROUPS.items() if v and set(terms) & set(v['classes']))


rx = lambda r, I: int(r[I['Number of Prescriptions']] or 0)


def tally(rows, I):
    t = collections.defaultdict(lambda: [set(), 0, 0, 0, Decimal(0)])
    for r in rows:
      for g in groups_of(r[I['NDC']]):
        a = t[g]
        a[0].add(r[I['NDC']]); a[1] += 1; a[2] += r[I['Suppression Used']] == 'true'; a[3] += rx(r, I); a[4] += Decimal(r[I['Total Amount Reimbursed']] or '0')
    return {g: [len(a[0]), a[1], a[2], a[3], str(a[4].quantize(Decimal('0.01')))] for g, a in sorted(t.items())}


# 2. own read of the held files, one state at a time (only WA's rows are kept)
files = sorted(f for f in os.listdir(SDUD) if re.fullmatch(r'sdud-2024-[A-Z]{2}\.csv', f))
mine = collections.defaultdict(lambda: [0, 0, 0, Decimal(0), Decimal(0), Decimal(0)])
rows_by_state = {}
min_rx_unsuppressed = {}
G03 = {}
wa = None
all_ndcs = set()
for f in files:
    st = f[10:12]
    with open(os.path.join(SDUD, f), encoding='utf-8', newline='') as fh:
        rd = csv.reader(fh)
        head = next(rd)
        H = {h: i for i, h in enumerate(head)}
        body = list(rd)
    rows_by_state[st] = len(body)
    all_ndcs.update(r[H['NDC']] for r in body)
    for r in body:
        a = mine[f"{st}|{r[H['Utilization Type']]}"]
        a[0] += 1
        a[1] += r[H['Suppression Used']] == 'true'
        a[2] += int(r[H['Number of Prescriptions']] or 0)
        for j, c in enumerate(MONEY):
            a[3 + j] += Decimal(r[H[c]] or '0')
        if r[H['Suppression Used']] == 'false' and r[H['Number of Prescriptions']]:
            min_rx_unsuppressed[st] = min(min_rx_unsuppressed.get(st, 10 ** 12), int(r[H['Number of Prescriptions']]))
    for g, v in tally(body, H).items():
        G03[f'{st}|{g}'] = v[1:]
    if st == 'WA':
        wa, W = body, H
    del body
mine_s = {k: [v[0], v[1], v[2]] + [str(x.quantize(Decimal('0.01'))) for x in v[3:]] for k, v in sorted(mine.items())}
files_agree_with_server = mine_s == S02

# 4. WA coverage and groups
wa_ndcs = {r[W['NDC']] for r in wa}
cover = collections.defaultdict(lambda: [0, 0])
for n in wa_ndcs:
    k = 'no FDA record' if n not in fda else (fda[n]['record'] + (' record, no class' if not fda[n]['classes'] else ' record, class printed'))
    cover[k][0] += 1
for r in wa:
    n = r[W['NDC']]
    k = 'no FDA record' if n not in fda else (fda[n]['record'] + (' record, no class' if not fda[n]['classes'] else ' record, class printed'))
    cover[k][1] += rx(r, W)
multi = {'|'.join(k): v for k, v in sorted(collections.Counter(groups_of(n) for n in fda if len(groups_of(n)) > 1).items())}


G02 = tally(wa, W)
G03 = dict(sorted(G03.items()))
G04 = collections.defaultdict(collections.Counter)
for r in wa:
    for g in groups_of(r[W['NDC']]):
        G04[g][fda[r[W['NDC']]]['substance']] += rx(r, W)
G04 = {g: dict(sorted(c.items())) for g, c in sorted(G04.items())}

# 5. limits, measured
by_sub = lambda pat: sum(rx(r, W) for r in wa if r[W['NDC']] in fda and re.search(pat, fda[r[W['NDC']]]['substance']))
L01 = {
    'opioid_agonist_class_includes_loperamide_rx': sum(v for s, v in G04.get('fda_epc_opioid_agonist', {}).items() if 'LOPERAMIDE' in s),
    'opioid_agonist_class_includes_eluxadoline_rx': sum(v for s, v in G04.get('fda_epc_opioid_agonist', {}).items() if 'ELUXADOLINE' in s),
    'outside_antipsychotic_class_phenothiazine_or_unclassed_rx': {s: by_sub(s) for s in ('CHLORPROMAZINE', 'FLUPHENAZINE', 'PERPHENAZINE', 'THIORIDAZINE', 'TRIFLUOPERAZINE', 'LOXAPINE', 'XANOMELINE')},
}
PREFIX = r'^(OXYCOD|HYDROCO|MORPH|FENTAN|METHAD|BUPREN|TRAMAD|CODEIN|HYDROMO|TAPENT|QUETIA|OLANZ|RISPER|ARIPIP|HALOPE|ZIPRAS|LURAS|PALIPE|CLOZAP|FLUPHE|PERPHE|LOXAP|CHLORP)'
L02 = sum(rx(r, W) for r in wa if not (r[W['NDC']] in fda and fda[r[W['NDC']]]['classes']) and re.search(PREFIX, r[W['Product Name']]))

# 6. reference: CMS Part D 2024 flags at the first-word level (a check on the rule, never a join)
first = lambda s: (re.findall(r'[a-z]+', (s or '').lower()) or [''])[0]
with open(GEO, encoding='utf-8-sig', newline='') as fh:
    nat = [g for g in csv.DictReader(fh) if g['Prscrbr_Geo_Lvl'] == 'National']
cms = {'opioid': {first(g['Gnrc_Name']) for g in nat if g['Opioid_Drug_Flag'] == 'Y'},
       'antipsychotic': {first(g['Gnrc_Name']) for g in nat if g['Antpsyct_Drug_Flag'] == 'Y'}}
fda_first = {'opioid': {first(v['substance']) for n, v in fda.items() if 'fda_epc_opioid_agonist' in groups_of(n)},
             'antipsychotic': {first(v['substance']) for n, v in fda.items() if 'fda_epc_antipsychotic' in groups_of(n)}}
C01 = {k: {'both': sorted(cms[k] & fda_first[k]), 'cms_only': sorted(cms[k] - fda_first[k]), 'fda_only': sorted(fda_first[k] - cms[k])} for k in cms}

sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
out = {
    'S01_state_files_and_rows': dict(sorted(rows_by_state.items())),
    'S02_server_by_state_type_rows_suppressed_rx_total_medicaid_nonmedicaid': S02,
    'S02_files_agree_with_server': files_agree_with_server,
    'S03_server_wa_by_quarter_type_rows_rx_total': S03,
    'S04_wa_distinct_ndcs': len(wa_ndcs),
    'S05_min_prescriptions_on_unsuppressed_rows_by_state': dict(sorted(min_rx_unsuppressed.items())),
    'F01_fda_map': dict(sorted(fstat.items())),
    'F02_wa_ndcs_and_rx_by_fda_record': {k: v for k, v in sorted(cover.items())},
    'F03_fda_ndcs_in_more_than_one_group_by_combination': multi,
    'F04_wa_rx_by_group_combination': {'|'.join(k): sum(rx(r, W) for r in wa if groups_of(r[W['NDC']]) == k) for k in sorted({groups_of(r[W['NDC']]) for r in wa if len(groups_of(r[W['NDC']])) > 1})},
    'N01_ndcs_in_any_2024_file_and_in_a_group': [len(all_ndcs), sum(1 for n in all_ndcs if groups_of(n)), {g: sum(1 for n in all_ndcs if g in groups_of(n)) for g in GROUPS}],
    'G02_wa_by_group_ndcs_rows_suppressed_rx_total': G02,
    'G03_state_by_group_rows_suppressed_rx_total': G03,
    'G04_wa_rx_by_group_and_fda_substance': G04,
    'L01_rule_edges_wa_rx': L01,
    'L02_wa_rx_no_class_but_product_name_prefix_looks_opioid_or_antipsychotic': L02,
    'C01_cms_partd_flags_vs_fda_groups_first_word': C01,
    'input_sha256': {**{f: sha(os.path.join(SDUD, f)) for f in files}, os.path.basename(NDCZ): sha(NDCZ), os.path.basename(EXCZ): sha(EXCZ), os.path.basename(GEO): sha(GEO)},
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: out[k] for k in ('S02_files_agree_with_server', 'S04_wa_distinct_ndcs', 'F01_fda_map', 'F02_wa_ndcs_and_rx_by_fda_record', 'F03_fda_ndcs_in_more_than_one_group_by_combination', 'F04_wa_rx_by_group_combination', 'G02_wa_by_group_ndcs_rows_suppressed_rx_total', 'L01_rule_edges_wa_rx', 'L02_wa_rx_no_class_but_product_name_prefix_looks_opioid_or_antipsychotic', 'C01_cms_partd_flags_vs_fda_groups_first_word')}, indent=1))
