#!/usr/bin/env python3
"""Grade one state pharmacy bundle against US_PHARMACY_STATE_BUNDLES_KEY_v0.5: every check of the earlier keys, the
prescriber spine and its explorer files, and the carry-forward from the sealed bundle this one supersedes (and, for
WA, from sealed WA v2 as before).

Usage: python3 -I grade_us_pharmacy_state_bundle.py <key json> <st> <bundle dir> <out json> <superseded bundle dir> [<WA v2 bundle dir>]
Exit status: 0 when every check passes, 1 when any check fails (the result file is written either way).
"""
import gzip, hashlib, json, re, sys
from decimal import Decimal

KEY, ST, B, OUTJ, PREV = sys.argv[1], sys.argv[2].upper(), sys.argv[3], sys.argv[4], sys.argv[5]
V2 = sys.argv[6] if len(sys.argv) > 6 else None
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
pool = json.dumps(man['totals']) + json.dumps(F) + json.dumps(G) + json.dumps(E) + json.dumps(K['expected']['prescriber_spine']['per_state'][ST])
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
PS = K['definitions']['prescriber_spine']
prev_seal = json.load(open(f'{PREV}/export_meta.json'))['seal']
check('M02_supersedes', man['supersedes'] == PS['supersedes'][ST] == prev_seal == hashlib.sha256(open(f'{PREV}/SHA256SUMS', 'rb').read()).hexdigest(), f"{man['supersedes'][:12]} vs key {PS['supersedes'][ST][:12]} vs placed {prev_seal[:12]}")
check('M03_key_named', man['key'] == 'US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json' and man['bundle'] == PS['bundles'][ST])
spins = {ln.split()[1]: ln.split()[0] for ln in open(__file__.rsplit('/', 1)[0] + '/prescriber-spine-release-pins.sha256')}
check('M04_manifest_pins_spine_release', man['prescriber_spine_release']['SHA256SUMS_sha256'] == spins['SHA256SUMS'])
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
    check('W_added_streams_only_cms_text_arcos_and_spine', rs == {'nh_cms_drug_citation', 'dea_arcos_zip3_grams', 'dea_arcos_buyer_type', 'cms_facility_enrollment', 'prescriber_owner_role_by_facility_state'}, str(sorted(rs)))

# ---- the prescriber spine (key v0.4 and v0.5) --------------------------------------------------------------------
XS = K['expected']['prescriber_spine']['per_state'][ST]
MEMBERS = set(K['definitions']['jurisdictions'])
ROLE_S, POP_S = 'prescriber_owner_role_by_facility_state', 'cms_facility_enrollment'
roles = [r for r in R if r['stream'] == ROLE_S]
popr = [r for r in R if r['stream'] == POP_S]
rf = [r['fields'] for r in roles]
OF = ('hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc')
check('P01_T20_roles_by_facility_state', T.get('T20') == XS['T20'] == [len(rf), len({f['prescriber_npi'] for f in rf}), len({f['facility_entity_id'] for f in rf})], f"{T.get('T20')} vs {XS['T20']}")
check('P02_T21_population', T.get('T21') == XS['T21'] == [len(popr)] + [sum(1 for r in popr if r['fields']['enrollments_file'] == k) for k in OF], f"{T.get('T21')} vs {XS['T21']}")
t22 = [sum(1 for f in rf if f['prescriber_part_d_state_2024'] == ST), sum(1 for f in rf if f['prescriber_part_d_state_2024'] != ST and f['prescriber_part_d_state_2024'] in MEMBERS),
       sum(1 for f in rf if f['prescriber_part_d_state_2024'] not in MEMBERS), len({f['prescriber_npi'] for f in rf if f['prescriber_part_d_state_2024'] != ST})]
check('P03_T22_two_states', T.get('T22') == XS['T22'] == t22, f"{T.get('T22')} vs {XS['T22']}")
nob = {}
for f in rf:
    if f['prescriber_part_d_state_2024'] not in MEMBERS:
        nob[f['prescriber_part_d_state_2024']] = nob.get(f['prescriber_part_d_state_2024'], 0) + 1
check('P04_rows_by_owner_file_names_and_codes', {k: sum(1 for f in rf if f['owner_file'] == k) for k in sorted(OF)} == XS['rows_by_owner_file'] and sum(1 for f in rf if f['names_agree'] != 'yes') == XS['rows_names_agree_no']
      and sum(1 for f in rf if not f['facility_ccn'].strip()) == XS['rows_blank_ccn'] and nob == XS['part_d_codes_without_a_bundle']
      and sum(1 for r in popr if not r['fields']['facility_ccn'].strip()) == XS['blank_ccn_enrollments_in_population'])
check('P05_every_role_at_a_facility_enrolled_here', all(f['facility_enrollment_state'] == ST and f['link'] == 'official_id_pac_npi' and f['link_kind'] == 'owner_file_role' and f['visibility'] == 'public'
                                                           and (f['part_d_code_has_a_bundle'] == 'yes') == (f['prescriber_part_d_state_2024'] in MEMBERS) for f in rf)
      and all(r['fields']['enrollment_state'] == ST for r in popr) and all(r['entity_id'] == r['fields']['facility_entity_id'] for r in roles + popr))
slim, sp_rows = J(B, 'slim_index'), J(B, 'spine')
rsp = J(B, 'records_spine')
gzj = lambda f: json.loads(gzip.open(f'{B}/data/{f}', 'rt', encoding='utf-8').read())
xi, gzr = gzj('explorer_index.json.gz'), gzj('records_spine.json.gz')
by_role = {r['record_id']: r for r in roles}
row_ok = all(x['spine_id'] == 'prescriber' and x['key_system'] == 'npi' and x['label'] == 'official_id' and x['visibility'] == 'public' and x['record_id'] in by_role
             and x['key_value'] == by_role[x['record_id']]['fields']['prescriber_npi'] and x['entity_id'] == by_role[x['record_id']]['fields']['facility_entity_id'] == by_role[x['record_id']]['entity_id']
             and x['name_as_listed'] == by_role[x['record_id']]['fields']['prescriber_name'] and x['doc_id'] == by_role[x['record_id']]['doc_id'] for x in sp_rows)
check('P06_spine_one_public_official_id_row_per_role', row_ok and sorted(x['record_id'] for x in sp_rows) == sorted(by_role) and len(sp_rows) == len(by_role))
check('P07_spine_in_npi_then_facility_order', [(x['key_value'], x['entity_id'], x['record_id']) for x in sp_rows] == sorted((x['key_value'], x['entity_id'], x['record_id']) for x in sp_rows))
pop_ids = sorted(r['entity_id'] for r in popr)
ents = {e['entity_id']: e for e in J(B, 'entities')}
want_sys = {r['entity_id']: ('cms_ccn' if r['fields']['facility_ccn'].strip() else 'cms_pecos_enrollment_id') for r in popr}
sx = slim['spines']['prescriber']
check('P08_population_is_every_enrollment', slim['facility_entity_ids'] == pop_ids == sx['population_ids'] and slim['facility_total'] == sx['population_total'] == len(pop_ids) == len(set(pop_ids))
      and slim['domain'] == 'pharmacy' and slim['jurisdiction'] == ST and sx['population_unit'] == PS['explorer_files']['population_unit'] == slim['facility_unit'])
check('P09_index_entities_are_the_population', [e['entity_id'] for e in slim['entities']] == pop_ids and all(e['name_as_listed'] == ents[e['entity_id']]['name_as_listed'] and e['id_system'] == want_sys[e['entity_id']] for e in slim['entities'])
      and all((ents[i]['id_system'] == 'ccn') == (want_sys[i] == 'cms_ccn') for i in pop_ids) and all(r['entity_id'] == (r['fields']['facility_ccn'].strip() or r['fields']['enrollment_id']) for r in popr))
check('P10_index_counts', sx['rows'] == len(sp_rows) and sx['prescribers'] == XS['T20'][1] and sx['facilities_with_a_role'] == XS['T20'][2] and slim['records_spine']['rows'] == len(rsp)
      and slim['records_spine']['role_records'] == len(roles) == slim['records_spine']['compact_file_rows'])
check('P11_T23_T24_explorer_counts', T.get('T23') == [len(sp_rows), len(slim['facility_entity_ids']), len(slim['entities']), len(rsp), sum(1 for r in rsp if r['stream'] == ROLE_S)] and T.get('T24') == [len(gzr)], f"{T.get('T23')} {T.get('T24')}")
check('P12_compact_index_equals_spine', xi['rows'] == [[x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['name_as_listed'], x['record_id']] for x in sp_rows]
      and xi['entities'] == [[e['entity_id'], e['name_as_listed']] for e in slim['entities']] and xi['facility_entity_ids'] == slim['facility_entity_ids'] and xi['spines'] == slim['spines']
      and xi['facility_total'] == slim['facility_total'] and xi['domain'] == 'pharmacy' and xi['jurisdiction'] == ST)
rsp_by = {r['record_id']: r for r in rsp}
check('P13_compact_records_are_the_role_records_only', [r['record_id'] for r in gzr] == sorted(x['record_id'] for x in sp_rows) and all(rsp_by.get(r['record_id']) == r for r in gzr)
      and all(r['stream'] == ROLE_S for r in gzr), f'{len(gzr)} records')
check('P14_role_records_public_and_equal_records_json', all(rsp_by[k]['visibility'] == 'public' and rsp_by[k]['fields'] == v['fields'] and rsp_by[k]['doc_id'] == v['doc_id'] for k, v in by_role.items())
      and {r['stream'] for r in rsp} <= {ROLE_S, 'nh_cms_drug_citation', 'nh_drug_citation'})
check('P15_no_finding_rests_on_the_spine', not any(byid[r]['stream'] in (ROLE_S, POP_S) for f in F for r in f['record_ids']) and [f['finding_id'] for f in slim['findings']] == sorted(f['finding_id'] for f in F))
want_single = len(K['expected']['single_record_findings']['by_state'].get(ST, []))
adm = [f for f in slim['findings'] if f['visibility'] == 'admin']
frc = {f['finding_id']: len(f['record_ids']) for f in F}
check('P16_index_finding_visibility_by_the_shared_rule', all((f['visibility'] == 'admin') == (frc[f['finding_id']] == 1) and f.get('visibility_reason') == ('single_record' if frc[f['finding_id']] == 1 else None)
                                                               and f['record_count'] == frc[f['finding_id']] for f in slim['findings']) and len(adm) == want_single, f'{len(adm)} admin vs {want_single}')
# ---- carried forward from the superseded bundle -----------------------------------------------------------------
def ids(d, f, k):
    x = J(d, f); x = x if isinstance(x, list) else next(v for v in x.values() if isinstance(v, list))
    return {i[k]: i for i in x}
for f_, k_ in (('documents', 'doc_id'), ('quotes', 'quote_id'), ('law', 'cite'), ('entities', 'entity_id'), ('records', 'record_id'), ('findings', 'finding_id'), ('gaps', 'gap_id'), ('records_spine', 'record_id')):
    a, b_ = ids(PREV, f_, k_), ids(B, f_, k_)
    check(f'C_{f_}_carried', all(k in b_ and b_[k] == v for k, v in a.items()), f'{sum(1 for k in a if k not in b_ or b_[k] != a[k])} of {len(a)} differ')
pman = json.load(open(f'{PREV}/manifest.json', encoding='utf-8'))
pt, nt = {t['id']: t for t in pman['totals']}, {t['id']: t for t in man['totals']}
check('C_totals_carried', all(nt.get(k) == v for k, v in pt.items()) and sorted(set(nt) - set(pt)) == ['T20', 'T21', 'T22', 'T23', 'T24'], str(sorted(set(nt) - set(pt))))
lost = {}
import os
for rp_ in sorted(os.listdir(f'{PREV}/report')):
    old_l = open(f'{PREV}/report/{rp_}', encoding='utf-8').read().split('\n')
    new_l = set(open(f'{B}/report/{rp_}', encoding='utf-8').read().split('\n'))
    gone_ = [l for l in old_l if l not in new_l]
    if gone_:
        lost[rp_] = gone_[:2]
check('C_every_report_line_carried', not lost and sorted(os.listdir(f'{PREV}/report')) == sorted(os.listdir(f'{B}/report')), str(lost)[:300])
pr_, nr_ = ids(PREV, 'records', 'record_id'), ids(B, 'records', 'record_id')
check('C_adds_the_two_spine_streams_only', {v['stream'] for k, v in nr_.items() if k not in pr_} <= {ROLE_S, POP_S} and len(nr_) - len(pr_) == len(roles) + len(popr), f'{len(nr_) - len(pr_)} added')
pg_, ng_ = ids(PREV, 'gaps', 'gap_id'), ids(B, 'gaps', 'gap_id')
check('C_adds_two_gaps_no_finding_no_flag', len(ng_) - len(pg_) == 2 and len(ids(B, 'findings', 'finding_id')) == len(ids(PREV, 'findings', 'finding_id')) and man['flags_raised'] == pman['flags_raised'])
pd_, nd_ = ids(PREV, 'documents', 'doc_id'), ids(B, 'documents', 'doc_id')
check('C_adds_the_four_spine_documents', len(nd_) - len(pd_) == 4 and all('prescriber spine release' in v['doc_type'] for k, v in nd_.items() if k not in pd_))
# ---- traps on the new report lines ---------------------------------------------------------------------------------
new_lines = []
for rp_ in sorted(os.listdir(f'{B}/report')):
    old_s = set(open(f'{PREV}/report/{rp_}', encoding='utf-8').read().split('\n'))
    new_lines += [l for l in open(f'{B}/report/{rp_}', encoding='utf-8').read().split('\n') if l not in old_s]
WORK = re.compile(r"\b(works? at|working at|work shifts|works shifts|prescrib\w+ at|treats? patients at|practic\w+ at)\b", re.I)
MOVE = re.compile(r"\b(moved|moves|moving|relocat\w+|roam\w*|fled|left the state)\b", re.I)
check('X01_no_works_at_wording', not [l for l in new_lines if WORK.search(l)], str([l[:90] for l in new_lines if WORK.search(l)][:2]))
check('X02_no_move_wording', not [l for l in new_lines if MOVE.search(l)], str([l[:90] for l in new_lines if MOVE.search(l)][:2]))
check('X03_no_rank_or_rate_in_the_spine', not any(BAN.search(k) for f in rf[:1] for k in f) and not any(BAN.search(k) for r in popr[:1] for k in r['fields'])
      and not any(k in x for x in sp_rows[:1] for k in ('rank', 'score', 'rate', 'count')))
# X04 (corrected 2026-12-22, the check and not the key): the first form looked for the sum as a run of digits anywhere in a line, so it
# matched inside document codes and file fingerprints (Guam: "7"; Maine: "707" inside a sha256). The sum is now looked for as a whole
# number, after citation codes, fingerprints and dates are taken out of the line.


def whole_numbers(line):
    line = re.sub(r'\[[A-Z]:[0-9a-f]+\]', ' ', line)
    line = re.sub(r'\b[0-9a-f]{12,64}\b', ' ', line)
    line = re.sub(r'\b\d{4}-\d{2}-\d{2}\b', ' ', line)
    return {int(n.replace(',', '')) for n in re.findall(r'(?<![\w.\-])\d[\d,]*(?![\w\-])', line)}


two_filings = T['T04'][0] + T['T20'][0]
added = [l for l in new_lines if two_filings in whole_numbers(l)] if T['T04'][0] and T['T20'][0] else []
check('X04_the_two_filings_are_never_added', not added, str([l[:90] for l in added][:2]))
res = {'state': ST, 'bundle': man['bundle'], 'key': K['key_id'] + ' v' + K['key_version'], 'passed': sum(v['pass'] for v in items.values()), 'of': len(items),
       'failed': {k: v['detail'] for k, v in items.items() if not v['pass']}, 'items': items}
json.dump(res, open(OUTJ, 'w'), indent=1, sort_keys=True)
print(ST, res['passed'], '/', res['of'], res['failed'] or '')
sys.exit(0 if res['passed'] == res['of'] else 1)
