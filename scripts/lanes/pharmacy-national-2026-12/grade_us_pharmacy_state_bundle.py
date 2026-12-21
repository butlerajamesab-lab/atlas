#!/usr/bin/env python3
"""Grade one state pharmacy bundle against US_PHARMACY_STATE_BUNDLES_KEY_v0.2 (and, for WA, against sealed WA v2).

Usage: python3 -I grade_us_pharmacy_state_bundle.py <key json> <st> <bundle dir> <out json> [<WA v2 bundle dir>]
Exit status: 0 when every check passes, 1 when any check fails (the result file is written either way).
"""
import json, re, sys
from decimal import Decimal

KEY, ST, B, OUTJ = sys.argv[1], sys.argv[2].upper(), sys.argv[3], sys.argv[4]
V2 = sys.argv[5] if len(sys.argv) > 5 else None
K = json.load(open(KEY, encoding='utf-8'))
E = K['expected']['per_state'][ST]
J = lambda d, f: json.load(open(f'{d}/data/{f}.json', encoding='utf-8'))
man = json.load(open(f'{B}/manifest.json', encoding='utf-8'))
T = {t['id']: t['value'] for t in man['totals']}
F = J(B, 'findings'); F = F if isinstance(F, list) else F['findings']
R = J(B, 'records'); R = R if isinstance(R, list) else R['records']
G = J(B, 'gaps'); G = G if isinstance(G, list) else G['gaps']
byid = {r['record_id']: r for r in R}
fdef = {f['definition_id']: f for f in F}
items = {}


def check(cid, ok, detail=''):
    items[cid] = {'pass': bool(ok), 'detail': detail}


pd, op, nh, ho = E['partd'], E['open_payments'], E['nursing_homes'], E['hospitals']
check('G01_T01_prescribers', T['T01'] == pd['prescribers'], f"{T['T01']} vs {pd['prescribers']}")
check('G01_T02_general_payments', T['T02'] == [op['general'][0], op['general'][1], op['general'][2], op['general'][3]], f"{T['T02']} vs {op['general'][:4]}")
check('G01_T03_values', T['T03'] == [pd['M1_shown'], pd['M2_value'], pd['M3_value']], f"{T['T03']}")
check('G01_T04_owner_roles', T['T04'] == E['owner_roles'], f"{T['T04']} vs {E['owner_roles']}")
check('G01_T05_nh', T['T05'] == [nh['citations'], nh['homes']], f"{T['T05']}")
check('G01_T06_nh_g_to_l', T['T06'] == nh['g_to_l'], f"{T['T06']} vs {nh['g_to_l']}")
check('G01_T08_hospitals', T['T08'] == [ho['citations'], ho['hospitals'], ho['survey_events']], f"{T['T08']}")
check('G01_T09_psych', T['T09'] == ho['psychiatric'], f"{T['T09']}")
med = E.get('medicaid')
check('G01_T10_medicaid', (T.get('T10') == med) if med else ('T10' not in T and any('Medicaid drug spending for' in g['required_item'] for g in G)), f"{T.get('T10')} vs {med}")
check('G03_T12_cms_text', T['T12'] == [nh['fsod_text_present'] - nh['name_screen_held'], nh['name_screen_held'], nh['fsod_truncated_mark']], f"{T['T12']}")
ar = E['arcos']
want13 = [[d, ar['2024'][d][4] if d in ar['2024'] else '', ar['2025'][d][4] if d in ar['2025'] else ''] for d in sorted(set(ar['2024']) | set(ar['2025']))]
got13 = T.get('T13', [])
check('G04_T13_arcos_equals_dea_report02', len(got13) == len(want13) and all(g[0] == w[0] and all((Decimal(a) == Decimal(b)) if a and b else a == b for a, b in zip(g[1:], w[1:])) for g, w in zip(got13, want13)), f'{len(got13)} drugs')
fk = E['findings']
cnt = lambda d: fdef[d]['count'] if d in fdef else 0
nrec = lambda d: len(fdef[d]['record_ids']) if d in fdef else 0
check('G02_F01', [cnt('pharmacy.nh_drug_citation_harm_level'), nrec('pharmacy.nh_drug_citation_harm_level')] == fk['F01_homes_citations'], f"{fk['F01_homes_citations']}")
check('G02_F02', [cnt('pharmacy.nh_psychotropic_no_actual_harm'), nrec('pharmacy.nh_psychotropic_no_actual_harm')] == fk['F02_homes_citations'], f"{fk['F02_homes_citations']}")
check('G02_F03', [cnt('pharmacy.hospital_drug_citation'), nrec('pharmacy.hospital_drug_citation')] == fk['F03_hospitals_citations'], f"{fk['F03_hospitals_citations']}")
check('G02_F04', cnt('pharmacy.owner_prescriber_with_general_payments') == fk['F04_prescribers'], f"{fk['F04_prescribers']}")
f5 = fdef.get('pharmacy.owner_prescriber_at_cited_facility')
f5_roles = sum(1 for r in (f5['record_ids'] if f5 else []) if byid[r]['stream'] == 'owner_role_official_id')
f5_fac = len({byid[r]['fields']['facility_ccn'] for r in (f5['record_ids'] if f5 else []) if byid[r]['stream'] == 'owner_role_official_id'})
check('G02_F05', [cnt('pharmacy.owner_prescriber_at_cited_facility'), f5_roles, f5_fac] == fk['F05_prescribers_roles_facilities'], f"{fk['F05_prescribers_roles_facilities']}")
f4set = {byid[r]['entity_id'] for r in (fdef['pharmacy.owner_prescriber_with_general_payments']['record_ids'] if 'pharmacy.owner_prescriber_with_general_payments' in fdef else []) if byid[r]['stream'] == 'partd_prescriber_2024'}
f5set = {byid[r]['entity_id'] for r in (f5['record_ids'] if f5 else []) if byid[r]['stream'] == 'partd_prescriber_2024'}
check('G02_both', len(f4set & f5set) == fk['both_F04_F05'], f"{len(f4set & f5set)} vs {fk['both_F04_F05']}")
# a finding exists only with records; its count equals distinct entities of its unit
ok = True
for f in F:
    if not f['record_ids']:
        ok = False
    ents = {byid[r]['entity_id'] for r in f['record_ids']}
    if f['count_unit'] in ('homes', 'hospitals') and f['count'] != len(ents):
        ok = False
check('G05_finding_counts_are_distinct_entities', ok)
# records: streams and ARCOS rows
streams = {}
for r in R:
    streams[r['stream']] = streams.get(r['stream'], 0) + 1
check('G06_partd_records', streams.get('partd_prescriber_2024', 0) == pd['prescribers'])
check('G06_nh_cms_records', streams.get('nh_cms_drug_citation', 0) == nh['citations'])
check('G06_hospital_records', streams.get('hospital_drug_citation', 0) == ho['citations'])
check('G06_owner_records', streams.get('owner_role_official_id', 0) == E['owner_roles'][0])
# traps
BAN = re.compile(r'score|confidence|grade|rank|risk|likelihood|probability|strength|weight|percentile|outlier|per_?100|avg|average|ratio', re.I)
cols = {k for r in R for k in r['fields']}
OK_COLS = {'CMS Scope Severity', 'Printed Scope Severity', 'Printed Scope Severity Matches CMS'}   # CMS's grade letters, its own column names
bad = sorted(c for c in cols if BAN.search(c) and c not in OK_COLS and not c.startswith(('Opioid_', 'Antpsyct_', 'Prscrbr_', 'opioid_prescribing_rate')))
check('T_no_banned_column_name', not bad, str(bad[:8]))
PAT = re.compile(r'patient_name|resident_name|beneficiary_name|bene_name', re.I)
check('T_no_patient_column', not any(PAT.search(c) for c in cols))
low = [r for r in R if r['stream'] == 'partd_prescriber_2024'
       for m in ('opioid_prescribing_rate_cms', 'opioid_claims_per_opioid_patient', 'antipsychotic_ge65_claims_per_patient')
       if (r['fields'].get(f'wa_specialty_prescribers_with_a_value_{m}') or r['fields'].get(f'state_specialty_prescribers_with_a_value_{m}') or '0') not in ('',)
       and int(r['fields'].get(f'wa_specialty_prescribers_with_a_value_{m}') or r['fields'].get(f'state_specialty_prescribers_with_a_value_{m}') or 0) < 11
       and (r['fields'].get(f'wa_specialty_median_{m}') or r['fields'].get(f'state_specialty_median_{m}'))]
check('T_no_median_under_11', not low, f'{len(low)} rows')
# synopsis: every fact line cites; numbers in it appear in the bundle
syn = open(f'{B}/report/00-synopsis.md', encoding='utf-8').read().split('\n')
facts = [ln for ln in syn if ln.startswith('- ') or ln.startswith(('Scope:', 'Sources:', 'Method:'))]
uncited = [ln for ln in facts if not re.search(r'\[[DFGRTQL]:', ln)]
check('S01_every_synopsis_fact_cited', not uncited, str(uncited[:2]))
pool = json.dumps(man['totals']) + json.dumps(F) + json.dumps(G) + json.dumps(E)
pool = re.sub(r'(?<=\d),(?=\d{3})', '', pool).replace(',', ' ')   # thousands commas out, other commas split
pool_n = set(re.findall(r'\d+(?:\.\d+)?', pool))
miss = []
for ln in facts:
    cited = re.findall(r'\[R:([0-9a-f]+)\]', ln)
    cf = re.findall(r'\[F:([0-9a-f]+)\]', ln)   # a line citing a finding may use the fields of that finding's records
    rids = {r['record_id'] for r in R if any(r['record_id'].startswith(c) for c in cited)} | {x for f in F if any(f['finding_id'].startswith(c) for c in cf) for x in f['record_ids']}
    extra = ' '.join(json.dumps(byid[x]['fields']) for x in rids) if rids else ''
    ln_ = re.sub(r'\[[A-Z]:[^\]]*\]', '', ln).replace(',', '')
    ln_ = re.sub(r'\b(19|20)\d\dQ\d\b', '', ln_)
    for x in re.findall(r'\d+(?:\.\d+)?', ln_):
        if x not in pool_n and x not in extra and x not in ('1', '10', '11', '42', '483', '485', '482', '2024', '2025', '2026', '2012', '53', '100000', '3', '5'):
            miss.append((x, ln[:80]))
check('S02_synopsis_numbers_in_bundle', not miss, str(miss[:4]))
# lists in ID order
rep2 = open(f'{B}/report/02-findings.md', encoding='utf-8').read().split('\n')
order_ok, cur = True, []
for ln in rep2 + ['']:
    if ln.startswith('| ') and not ln.startswith('| CCN') and not ln.startswith('|---'):
        c0 = ln.split('|')[1].strip()
        if re.fullmatch(r'[0-9A-Z]{6}', c0):
            cur.append(c0)
        continue
    if cur and cur != sorted(cur):
        order_ok = False
    cur = []
check('O01_homes_and_hospitals_in_CCN_order', order_ok)
# manifest
pins = {ln.split()[1]: ln.split()[0] for ln in open(__file__.rsplit('/', 1)[0] + '/national-release-pins.sha256')}
apins = {ln.split()[1]: ln.split()[0] for ln in open(__file__.rsplit('/', 1)[0] + '/dea-arcos-release-pins.sha256')}
check('M01_manifest_pins_releases', man['national_release']['SHA256SUMS_sha256'] == pins['SHA256SUMS'] and man['dea_arcos_release']['SHA256SUMS_sha256'] == apins['SHA256SUMS'])
check('M02_supersedes', man['supersedes'] == ('1a668c3fd292a55bc6b892d78beff494799b1b2d77b82872fc0d4f5360f499c6' if ST == 'WA' else None))
check('M03_key_named', man['key'] == 'US_PHARMACY_STATE_BUNDLES_KEY_v0.2.json')
spine = J(B, 'records_spine'); spine = spine if isinstance(spine, list) else spine.get('records', spine)
vis_ok = all(x['visibility'] == 'public' for x in spine if x['stream'] == 'nh_cms_drug_citation')
check('V01_cms_text_public', vis_ok)
if ST != 'WA':
    check('V02_no_admin_items_outside_wa', all(x['visibility'] == 'public' for x in spine))
    check('P01_pmp_gap', any('prescription monitoring program' in g['required_item'] for g in G) and not any('pmp' in f['definition_id'] for f in F))
if ST == 'WA' and V2:
    def ids(d, f, k):
        x = J(d, f); x = x if isinstance(x, list) else next(v for v in x.values() if isinstance(v, list))
        return {i[k]: i for i in x}
    for f_, k_ in (('documents', 'doc_id'), ('records', 'record_id'), ('findings', 'finding_id'), ('law', 'quote_id'), ('quotes', 'doc_id')):
        a, b = ids(V2, f_, k_), ids(B, f_, k_)
        check(f'W_{f_}_carried', all(k in b and b[k] == v for k, v in a.items()), f'{sum(1 for k in a if k not in b or b[k] != a[k])} of {len(a)} differ')
    a2 = {t['id']: t for t in json.load(open(f'{V2}/manifest.json'))['totals']}
    b2 = {t['id']: t for t in man['totals']}
    check('W_totals_carried', all(b2.get(k) == v for k, v in a2.items()))
    ga, gb = ids(V2, 'gaps', 'gap_id'), ids(B, 'gaps', 'gap_id')
    gone = [v['required_item'] for k, v in ga.items() if k not in gb]
    check('W_only_the_133_words_gap_replaced', gone == ['inspector words for 133 nursing-home drug citations'], str(gone))
    rs = {r['stream'] for r in R} - {r['stream'] for r in ids(V2, 'records', 'record_id').values()}
    check('W_added_streams_only_cms_text_and_arcos', rs == {'nh_cms_drug_citation', 'dea_arcos_zip3_grams', 'dea_arcos_buyer_type'}, str(sorted(rs)))
res = {'state': ST, 'bundle': man['bundle'], 'key': K['key_id'] + ' v' + K['key_version'], 'passed': sum(v['pass'] for v in items.values()), 'of': len(items),
       'failed': {k: v['detail'] for k, v in items.items() if not v['pass']}, 'items': items}
json.dump(res, open(OUTJ, 'w'), indent=1, sort_keys=True)
print(ST, res['passed'], '/', res['of'], res['failed'] or '')
sys.exit(0 if res['passed'] == res['of'] else 1)
