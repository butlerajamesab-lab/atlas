#!/usr/bin/env python3
"""Grades the pharmacy roll-up bundle against US_PHARMACY_STATE_BUNDLES_KEY v0.7: every check of v0.3 (expected.rollup,
definitions.rollup, traps), the prescriber spine totals (U20 to U22, recounted here from the members' own explorer files), and
what the roll-up carries forward from the sealed roll-up it supersedes (expected.carried_forward.rollup).
The key's numbers come from the independent recounts; this grader reads only the sealed roll-up, the member folders and the
superseded roll-up.

Usage: python3 -I grade_us_pharmacy_rollup.py <key v0.7 json> <rollup bundle dir> <member dir pattern with {st}> <out json> <superseded roll-up bundle dir>
Exit status: 0 when every check passes, 1 when any check fails (the result file is written either way).
"""
import gzip, hashlib, json, os, re, sys
from decimal import Decimal

KEYP, B, PATTERN, OUTJ, PREV = sys.argv[1:6]
K = json.load(open(KEYP, encoding='utf-8'))
E, Dn = K['expected']['rollup'], K['definitions']
J = Dn['jurisdictions']
Jd = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, finds = Jd('manifest.json'), Jd('data/records.json'), Jd('data/findings.json')
T = {t['id']: t for t in man['totals']}
V = {k: t['value'] for k, t in T.items()}
by = lambda s: [r for r in recs if r['stream'] == s]
dec = lambda v: Decimal(v) if v not in ('', None) else None
res = {}


def chk(name, ok, detail=''):
    res[name] = {'pass': bool(ok), 'detail': detail if not ok else ''}


# R01 members and pins
pins = man['pins']
seal_ok, bad = True, []
for p in pins:
    d = PATTERN.replace('{st}', p['jurisdiction'].lower())
    sums = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
    listed = dict(reversed(l.split('  ', 1)) for l in sums.decode().splitlines())
    if hashlib.sha256(sums).hexdigest() != p['seal'] or listed.get('manifest.json') != hashlib.sha256(open(os.path.join(d, 'manifest.json'), 'rb').read()).hexdigest():
        bad.append(p['jurisdiction'])
chk('R01_members_pinned', [p['jurisdiction'] for p in pins] == J and len(pins) == E['members'] and V['U01'] == E['members']
    and [p['bundle'] for p in pins] == [Dn['prescriber_spine']['bundles'][s] for s in J] and not bad, f'bad seals {bad}')
mem = {r['fields']['state']: r['fields'] for r in by('rollup_member')}
chk('R01b_member_records_carry_their_pins', sorted(mem) == J and all(mem[p['jurisdiction']]['seal'] == p['seal'] for p in pins))
# R02 prescribers
xr = {r['fields']['code']: r['fields'] for r in by('rollup_code_without_a_bundle')}
e = E['prescribers']
chk('R02_prescribers', V['U02'] == [e['national'], e['members_sum'], e['codes_without_a_bundle']]
    and {c: int(f['partd_prescribers_2024']) for c, f in xr.items()} == K['expected']['extra_codes_prescribers']
    and sum(int(f['partd_prescribers_2024']) for f in mem.values()) == e['members_sum'], f"{V['U02']} vs {e}")
# R03 payments
e = E['open_payments_general']
chk('R03_payments', [V['U03'][0], V['U05'][0], dec(V['U04'][0])] == [e['national'][0], e['national'][1], dec(e['national'][2])]
    and [V['U03'][1], V['U05'][1], dec(V['U04'][1])] == [e['members_sum'][0], e['members_sum'][1], dec(e['members_sum'][2])]
    and all([int(xr[c]['general_payment_records']), int(xr[c]['prescribers_with_a_general_record']), dec(xr[c]['general_total_usd'])] == [v[0], v[1], dec(v[2])]
            for c, v in e['codes_without_a_bundle'].items()), f"{V['U03']} {V['U04']} {V['U05']}")
# R04 roles
e = E['owner_roles']
chk('R04_owner_roles', [V['U06'][0], V['U07'][0]] == e['national'] and [V['U06'][1], V['U07'][1]] == e['members_sum']
    and all([int(xr[c]['owner_roles']), int(xr[c]['prescribers_with_a_role'])] == v for c, v in e['codes_without_a_bundle'].items()), f"{V['U06']} {V['U07']}")
# R05 nursing homes
e = E['nursing_homes']
chk('R05_nursing_homes', V['U08'] == [e['citations'], e['homes'], e['g_to_l_citations'], e['g_to_l_homes']]
    # U09 is published / held by the name screen / truncated mark; the key's fsod_text_present counts every citation with a CMS text (published + held)
    and [V['U09'][0] + V['U09'][1], V['U09'][1], V['U09'][2]] == [e['fsod_text_present'], e['name_screen_held'], e['fsod_truncated_mark']], f"{V['U08']} {V['U09']} vs {e}")
# R06 hospitals
e = E['hospitals']
hx = {r['fields']['code']: r['fields'] for r in by('rollup_hospitals_outside_the_53')}
chk('R06_hospitals', V['U10'] == [e['national_citations'], e['members_sum']['citations'], sum(v['citations'] for v in e['outside_the_53'].values())]
    and V['U11'][0] == e['members_sum']['hospitals']
    and {c: {'citations': int(f['hospital_drug_citations']), 'hospitals': int(f['hospitals_cited']), 'survey_events': int(f['survey_events'])} for c, f in hx.items()} == e['outside_the_53'],
    f"{V['U10']} {V['U11']}")
# R07 Medicaid
e = E['medicaid_members_with_rows']
chk('R07_medicaid', [V['U12'][0], V['U12'][1], dec(V['U12'][2])] == [e['members'], e['sum'][0], dec(e['sum'][1])], f"{V['U12']} vs {e}")
# R08 DEA national lines
e = E['dea_arcos']
al = {(r['fields']['year'], r['fields']['drug_code']): r['fields'] for r in by('rollup_dea_national_line')}
want = {(y, dc) for y in e for dc in e[y]}
okA = set(al) == want and all(
    dec(al[k]['dea_total_line_grams']) == dec(e[k[0]][k[1]]['dea_total_line']) and dec(al[k]['members_sum_grams']) == dec(e[k[0]][k[1]]['members_sum_total_grams'])
    and int(al[k]['members_with_a_row']) == e[k[0]][k[1]]['members_with_a_row']
    and dec(al[k]['as_grams']) == dec(e[k[0]][k[1]]['AS']) and dec(al[k]['vi_grams']) == dec(e[k[0]][k[1]]['VI'])
    and dec(al[k]['dea_total_line_minus_all_rows_grams']) == dec(e[k[0]][k[1]]['dea_total_line_minus_all_rows']) for k in want)
chk('R08_dea_national_lines', okA, 'differs from key')
# traps
streams = {r['stream'] for r in recs}
NEW_STREAMS = {'rollup_prescriber_spine_national', 'rollup_roles_with_no_slice'}
chk('T01_no_person_citation_or_role_rows_no_findings', streams == set(Dn['rollup']['streams']) | NEW_STREAMS and finds == []
    and not any(k in r['fields'] for r in recs for k in ('prescriber_npi', 'prescriber_name', 'facility_ccn', 'enrollment_id')), str(sorted(streams)))
txt = {p: open(os.path.join(B, 'report', p), encoding='utf-8').read() for p in sorted(os.listdir(os.path.join(B, 'report')))}
allt = '\n'.join(txt.values())
chk('T02_nothing_added_across_companies_facilities_or_drugs',
    not any(re.search(r'compan|facilit', t['what'], re.I) and 'not added' not in t['rule'] and t['id'] not in ('U06', 'U07', 'U20', 'U21', 'U22') for t in man['totals'])   # U20-U22: each facility is one enrollment in one state and each prescriber one NPI, counted once (checked by R20-R22)
    and all(r['fields'].get('drug_code') for r in recs if any('grams' in k for k in r['fields']))
    and [t['id'] for t in man['totals'] if 'gram' in t['count_unit']] == ['U13'])
rows = [l for l in txt['01-record.md'].splitlines() if re.match(r'\| [A-Z]{2} \| [a-z]{2}-pharmacy-lane', l)]
chk('T03_members_in_state_code_order', [l.split('|')[1].strip() for l in rows] == J)
BANW = re.compile(r'\b(rank\w*|score\w*|rating|percentile|outlier|worst|best|flagged|top \d+|ratio to)\b', re.I)
chk('T04_no_rank_or_score_words', not BANW.search(allt), str(BANW.findall(allt))[:200])
# synopsis
syn = txt['00-synopsis.md']
fact = [l for l in syn.splitlines() if l.strip() and not l.startswith('#') and not (l.startswith('_') and l.endswith('_'))]
chk('S01_every_synopsis_line_cited', all(re.search(r'\[(D|G|R|F):[0-9a-f]{12}\]', l) for l in fact))
pool = set()
for t in man['totals']:
    for v in (t['value'] if isinstance(t['value'], list) else [t['value']]):
        pool.add(str(v))
for r in recs:
    pool.update(str(v) for v in r['fields'].values())
pool.update({'50', '53', '2024', '2025', '2026', '0.10'})
nums = [n.replace(',', '').lstrip('$') for n in re.findall(r'\$?\d[\d,]*(?:\.\d+)?', re.sub(r'\[[A-Z]:[0-9a-f]+\]', '', syn))]
miss = [n for n in nums if n not in pool]
chk('S02_synopsis_numbers_in_the_bundle', not miss, str(miss[:10]))
PS, XN = Dn['prescriber_spine'], K['expected']['prescriber_spine']['national']
pman = json.load(open(os.path.join(PREV, 'manifest.json'), encoding='utf-8'))
prev_seal = hashlib.sha256(open(os.path.join(PREV, 'SHA256SUMS'), 'rb').read()).hexdigest()
chk('M01_manifest_names_key_and_releases', man['key'] == 'US_PHARMACY_STATE_BUNDLES_KEY_v0.7.json' and man['supersedes'] == PS['rollup']['supersedes'] == prev_seal and man['members'] == J
    and man['bundle'] == PS['rollup']['name'])
# ---- the prescriber spine, recounted from the members' own explorer files ----
rows_all, pop_n, fac, recs_all = [], 0, set(), []
for st in J:
    d = PATTERN.replace('{st}', st.lower())
    xi = json.loads(gzip.open(os.path.join(d, 'data', 'explorer_index.json.gz'), 'rt', encoding='utf-8').read())
    rows_all += [(st, x[2], x[3]) for x in xi['rows']]
    pop_n += xi['facility_total']
    recs_all += [r['fields'] for r in json.loads(gzip.open(os.path.join(d, 'data', 'records_spine.json.gz'), 'rt', encoding='utf-8').read())]
got20 = [len(rows_all), len({x[1] for x in rows_all}), len({(x[0], x[2]) for x in rows_all}), pop_n]
want20 = [XN['roles_in_the_53_bundles'], XN['prescribers_in_the_53_bundles'], XN['facilities_with_a_role_in_the_53_bundles'], XN['population_in_the_53_bundles']]
chk('R20_spine_national_counted_once', V.get('U20') == want20 == got20, f"{V.get('U20')} vs key {want20} vs members {got20}")
ns = {r['fields']['facility_state_code']: r['fields'] for r in by('rollup_roles_with_no_slice')}
xns = {c: v for c, v in K['expected']['prescriber_spine']['no_slice'].items() if v['roles']}
chk('R21_roles_with_no_bundle', V.get('U21') == [XN['roles_with_no_bundle'], XN['prescribers_with_a_role_with_no_bundle']]
    and {c: {'roles': int(f['roles']), 'prescribers': int(f['prescribers']), 'population': int(f['enrollments_in_the_six_files'])} for c, f in ns.items()} == xns, f"{V.get('U21')} {sorted(ns)}")
home, fst = {}, {}
for f in recs_all:
    if f['prescriber_part_d_state_2024'] in J:
        home.setdefault(f['prescriber_npi'], set()).add(f['prescriber_part_d_state_2024']); fst.setdefault(f['prescriber_npi'], set()).add(f['facility_enrollment_state'])
got22 = [sum(1 for k in home if any(x not in home[k] for x in fst[k])), sum(1 for k in home if len(fst[k]) >= 2), sum(1 for k in home if not (fst[k] & home[k]))]
O = XN['over_the_53_part_d_state_files']
want22 = [O['prescribers_with_a_facility_state_other_than_part_d_state'], O['prescribers_with_roles_in_two_or_more_facility_states'], O['prescribers_with_every_role_outside_part_d_state']]
chk('R22_across_state_lines', V.get('U22') == want22 == got22, f"{V.get('U22')} vs key {want22} vs members {got22}")
nat = [r['fields'] for r in by('rollup_prescriber_spine_national')]
chk('R23_national_record', len(nat) == 1 and [int(nat[0][k]) for k in ('roles_all_codes', 'prescribers_all_codes', 'facilities_with_a_role_all_codes', 'roles_where_the_part_d_code_is_not_the_facility_state',
                                                                      'roles_under_the_53_part_d_state_files', 'prescribers_under_the_53_part_d_state_files')]
    == [XN['roles_all'], XN['prescribers_all'], XN['facilities_with_a_role_all'], XN['rows_where_part_d_code_differs_from_facility_state'], O['roles'], O['prescribers']])
pair_sum = XN['never_a_national_count']['sum of the per-state prescriber counts']
chk('R24_no_national_count_is_a_sum_of_state_prescriber_counts', V['U20'][1] != pair_sum and str(pair_sum) not in re.sub(r'(?<=\d),(?=\d{3})', '', allt)
    and sum(len({x[1] for x in rows_all if x[0] == st}) for st in J) == pair_sum)
mt = {}
for st in J:
    m_ = json.load(open(os.path.join(PATTERN.replace('{st}', st.lower()), 'manifest.json'), encoding='utf-8'))
    mt[st] = ({t['id']: t['value'] for t in m_['totals']}, m_)
chk('R25_members_name_the_spine_release_and_supersede_the_pinned_seals', len({m_['prescriber_spine_release']['SHA256SUMS_sha256'] for _, m_ in mt.values()} | {man['prescriber_spine_release']['SHA256SUMS_sha256']}) == 1
    and all(m_['supersedes'] == PS['supersedes'][st] for st, (_, m_) in mt.items()) and {p['jurisdiction']: p['seal'] for p in pman['pins']} == PS['supersedes'])
# ---- carried forward from the superseded roll-up (key v0.7, expected.carried_forward.rollup; one gap is restated) ----
Pd = lambda p: json.load(open(os.path.join(PREV, p), encoding='utf-8'))
pt = {t['id']: t for t in pman['totals']}
same_t = lambda a, b_: all(a[k] == b_[k] for k in ('id', 'what', 'value', 'count_unit', 'rule')) and a.get('codes_without_a_bundle') == b_.get('codes_without_a_bundle')
chk('C01_totals_U01_to_U13_carried', sorted(pt) == [f'U{i:02d}' for i in range(1, 14)] and all(k in T and same_t(v, T[k]) for k, v in pt.items()) and sorted(set(T) - set(pt)) == ['U20', 'U21', 'U22'])
pg, ng = {g['gap_id']: g for g in Pd('data/gaps.json')}, {g['gap_id']: g for g in Jd('data/gaps.json')}
RGK = K['expected']['carried_forward']['rollup']['restated_gap']
old_g = [k for k, v in pg.items() if v['blocks'] == [RGK['superseded']['blocks']]]
new_g = [v for v in ng.values() if v['blocks'] == [RGK['restated']['blocks']] and v['required_item'] == RGK['restated']['item']]
chk('C02_gaps_carried_and_one_restated', len(old_g) == 1 and pg[old_g[0]]['required_item'].startswith(RGK['superseded']['item_begins']) and old_g[0] not in ng and len(new_g) == 1 and all(ng.get(k) == v for k, v in pg.items() if k != old_g[0])
    and len(ng) - len(pg) == 2 and not any('facilit' in v['blocks'][0] and 'count of' in v['blocks'][0] for v in ng.values()))
pr = {r['record_id']: r for r in Pd('data/records.json')}
nr = {r['record_id']: r for r in recs}
keep = [r for r in pr.values() if r['stream'] != 'rollup_member']
chk('C03_non_member_records_carried', all(r['record_id'] in nr and nr[r['record_id']]['fields'] == r['fields'] and nr[r['record_id']]['entity_id'] == r['entity_id'] for r in keep)
    and {r['stream'] for r in nr.values() if r['record_id'] not in pr} <= NEW_STREAMS | {'rollup_member'}, f"{sum(1 for r in keep if r['record_id'] not in nr)} of {len(keep)} missing")
pm = {r['fields']['state']: r['fields'] for r in pr.values() if r['stream'] == 'rollup_member'}
diff = {st: sorted(k for k in set(pm[st]) | set(mem[st]) if pm[st].get(k) != mem[st].get(k)) for st in J}
chk('C04_member_records_change_only_in_bundle_seal_and_supersedes', all(v == ['bundle', 'seal', 'supersedes'] for v in diff.values()) and all(mem[st]['supersedes'] == pm[st]['seal'] for st in J),
    str({k: v for k, v in diff.items() if v != ['bundle', 'seal', 'supersedes']})[:300])
pdoc, ndoc = {d['doc_id']: d for d in Pd('data/documents.json')}, {d['doc_id']: d for d in Jd('data/documents.json')}
rel_docs = [d for d in pdoc.values() if not d['doc_type'].startswith(('sealed bundle fingerprint list', 'answer key'))]
chk('C05_release_documents_carried', all(ndoc.get(d['doc_id']) == d for d in rel_docs) and len(rel_docs) == len(pdoc) - 54, f'{len(rel_docs)} release documents')
strip = lambda l: re.sub(r'\s*\[(?:D|R|G|F|Q|L):[0-9a-f]+\]', '', l)
by_nature = lambda l: bool(re.match(r'\| [A-Z]{2} \| [a-z]{2}-pharmacy-lane', l)) or l.startswith("- Washington's bundle (") or '; sha256 ' in l or l.startswith('_United States roll-up') \
    or strip(l) == '- ' + RGK['superseded']['synopsis_line'] or l.startswith('- ' + RGK['superseded']['item_begins'])
lost = {}
for rp_ in sorted(os.listdir(os.path.join(PREV, 'report'))):
    new_l = {strip(l) for l in txt[rp_].split('\n')}
    gone_ = [l for l in open(os.path.join(PREV, 'report', rp_), encoding='utf-8').read().split('\n') if not by_nature(l) and strip(l) not in new_l]
    if gone_:
        lost[rp_] = gone_[:2]
chk('C06_report_lines_carried', not lost, str(lost)[:400])
chk('C07_the_restated_gap_prints_once_and_the_old_wording_nowhere', sum(strip(l) == '- ' + RGK['restated']['synopsis_line'] for l in txt['00-synopsis.md'].split('\n')) == 1
    and RGK['superseded']['synopsis_line'] not in allt and RGK['superseded']['item_begins'] not in allt and RGK['superseded']['blocks'] not in allt)
new_lines = []
for rp_ in sorted(txt):
    old_s = {strip(l) for l in open(os.path.join(PREV, 'report', rp_), encoding='utf-8').read().split('\n')}
    new_lines += [l for l in txt[rp_].split('\n') if strip(l) not in old_s]
WORK = re.compile(r"\b(works? at|working at|work shifts|works shifts|prescrib\w+ at|treats? patients at|practic\w+ at)\b", re.I)
MOVE = re.compile(r"\b(moved|moves|moving|relocat\w+|roam\w*|fled|left the state)\b", re.I)
chk('X01_no_works_at_or_move_wording', not [l for l in new_lines if WORK.search(l) or MOVE.search(l)], str([l[:90] for l in new_lines if WORK.search(l) or MOVE.search(l)][:2]))
out = {'key': f"{K['key_id']} v{K['key_version']}", 'bundle': man['bundle'], 'passed': sum(v['pass'] for v in res.values()), 'of': len(res), 'checks': res}
json.dump(out, open(OUTJ, 'w'), indent=1)
print(f"grade rollup {out['passed']} / {out['of']}", '' if out['passed'] == out['of'] else [k for k, v in res.items() if not v['pass']])
sys.exit(0 if out['passed'] == out['of'] else 1)
