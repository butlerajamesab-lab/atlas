#!/usr/bin/env python3
"""Checks what key v0.4 added (visits, formal actions, sanitary surveys): that v0.2 is kept whole, that parts add up, that the four new lists
agree with the counts, that EPA's notes are EPA's words, and that Washington equals its own key v0.6. The raw-file count is
epa_water_us_oversight_second_count_v1.py; the older items are check_us_epa_water_key_v1.py. Run both beside this one.

Run: python3 -I check_us_epa_water_key_oversight_v1.py <key v0.4.json> <key v0.2.json> <annex_dir> <pinned documents dir> <WA key v0.6.json>
"""
import collections, hashlib, html, json, os, re, sys

K, OLDK, ANNEX, DOCS, WAK = sys.argv[1:6]
k, old, wa = json.load(open(K)), json.load(open(OLDK)), json.load(open(WAK))
w = wa['expected_totals']; J, N = k['jurisdictions'], k['national']['oversight']
bad, n = [], 0


def ok(name, a, b=True):
    global n
    n += 1
    if a != b:
        bad.append(f'{name}: {str(a)[:200]} != {str(b)[:200]}')


# nothing from v0.2 is lost
for j, x in old['jurisdictions'].items():
    ok(j + ' keeps every v0.2 figure', {**J[j], 'expected': {c: J[j]['expected'].get(c) for c in x['expected']}} | {}, {**{c: J[j][c] for c in J[j] if c not in x}, **x})
ok('nation keeps every v0.2 figure', {c: k['national'].get(c) for c in old['national']}, old['national'])
for part in ('quotes', 'traps_must_not_appear', 'findings', 'different_from_washington', 'decided'):
    ok('keeps every one of the old ' + part, [y for y in old[part] if y not in k[part]], [])
ok('keeps the old gaps', [g['id'] for g in old['gaps_every_packet_names'] if g['id'] != 'G08' and g not in k['gaps_every_packet_names']], [])
ok('keeps the old lists', {a: k['annexes'].get(a) for a in old['annexes']}, old['annexes'])

GR, KIND = ('own_program', 'epa_listed', 'epa_tied'), ('CWS', 'NTNCWS', 'TNCWS')
A = lambda name: [r.rstrip('\n').split('\t') for r in list(open(os.path.join(ANNEX, f'US_EPA_WATER_annex_{name}_v0.4.tsv')))[1:]]
M, F, C, U = (A(x) for x in ('major_permit_visits', 'formal_actions_after_end_date', 'community_systems_without_a_survey_in_five_years', 'surveys_at_systems_with_an_unaddressed_violation'))
for a, m in k['annexes'].items():
    b = open(os.path.join(ANNEX, a), 'rb').read()
    ok('list ' + a, (hashlib.sha256(b).hexdigest(), b.count(b'\n') - 1), (m['sha256'], m['rows']))


def in_order(v):
    return v['visited_in_last_year'] <= v['visited_in_last_2_years'] <= v['visited_in_last_5_years'] <= v['permits'] - v['no_visit_recorded'] - v['only_visits_without_a_usable_date']


def rows_say(rs):
    d = [r[4] for r in rs]
    return (len(d), sum(x >= '2025-12-20' for x in d if x[:1] == '2'), sum(x >= '2024-12-20' for x in d if x[:1] == '2'), sum(x >= '2021-12-20' for x in d if x[:1] == '2'), d.count(''), d.count('no usable date'))


said = lambda v: tuple(v[c] for c in ('permits', 'visited_in_last_year', 'visited_in_last_2_years', 'visited_in_last_5_years', 'no_visit_recorded', 'only_visits_without_a_usable_date'))
for j, x in [*((j, x['expected']) for j, x in J.items()), ('US', {**N, 'permits': None})]:
    V, T, S = x['visits'], x['after_the_end_date'], x['formal_actions']
    here = lambda rs: [r for r in rs if j in ('US', r[0])]
    ok(j + ' windows', all(map(in_order, (V['majors'], V['not_majors'], V['majors_marked_expired']))))
    ok(j + ' leads', sum(V['by_lead'].values()), V['distinct_visits'])
    ok(j + ' majors by issuer', [sum(v[c] for v in V['majors_by_issuer_code'].values()) for c in V['majors']], list(V['majors'].values()))
    ok(j + ' majors in the list', rows_say([r for r in here(M) if r[2] != 'EXP']), said(V['majors']))
    ok(j + ' majors marked Expired in the list', rows_say([r for r in here(M) if r[2] == 'EXP']), said(V['majors_marked_expired']))
    ok(j + ' visits with industrial users', V['distinct_visits_with_industrial_user_visits'] >= V['distinct_visits'] and V['majors_visited_in_last_year_if_industrial_user_visits_were_counted'] >= V['majors']['visited_in_last_year'])
    for c, s in (('continued', 'ADC'), ('marked_expired', 'EXP')):
        t = T[c]; rs = [r for r in here(F) if r[2] == s]
        ok(f'{j} {c} parts', (t['visited_since_end_date'] + t['not_visited_since_end_date'], t['visited_since_end_date'] + t['with_a_formal_action_since_end_date'] - t['of_those_also_visited_since'] + t['with_neither'], sum(t['visited_since_by_issuer_code'].values())),
           (t['permits'], t['permits'], t['visited_since_end_date']))
        ok(f'{j} {c} actions in the list', (len(rs), len({r[3] for r in rs}), len({r[1] for r in rs})), (t['permit_and_action_pairs_since_end_date'], t['formal_actions_since_end_date'], t['with_a_formal_action_since_end_date']))
    ok(j + ' agencies', sum(S['by_agency'].values()), S['distinct_actions'])
    ok(j + ' types', sum(S['actions_naming_each_type'].values()) >= S['distinct_actions'] + S['actions_naming_more_than_one_type'])
    if j == 'US':
        continue
    p = x['permits']
    ok(j + ' permits agree with the older count', (V['majors']['permits'] + V['not_majors']['permits'], T['continued']['permits'], T['marked_expired']['permits'], V['majors_marked_expired']['permits']), (p['in_force'], p['continued'], p['marked_expired']['permits'], p['marked_expired']['majors']))
    for g in GR:
        y = x['sanitary_surveys'][g]
        ok(f'{j} {g} systems agree with the older count', {c: y[c]['systems'] for c in KIND if y[c]['systems']}, x[g]['active_by_type'])
        ok(f'{j} {g} survey parts', all(y[c]['in_five_years'] + y[c]['latest_is_older_than_five_years'] + y[c]['none_recorded'] + y[c]['only_surveys_without_a_date'] == y[c]['systems'] and y[c]['in_three_years'] <= y[c]['in_five_years'] for c in KIND))
        rs = [r[2:] for r in C if r[:2] == [j, g]]
        ok(f'{j} {g} community systems in the list', (len(rs), sum(r[1] == '' for r in rs), hashlib.sha256('\n'.join(sorted(r[0] for r in rs)).encode()).hexdigest()), (y['CWS']['systems'] - y['CWS']['in_five_years'], y['CWS']['none_recorded'], y['community_not_in_five_years_sha256']))
        rs = [r for r in U if r[:2] == [j, g]]
        ok(f'{j} {g} open violations in the list', (len(rs), sum(r[5] == 'yes' for r in rs)), (y['systems_with_an_unaddressed_violation'], y['of_those_surveyed_since_the_first_listed_violation_began']))
        ok(f'{j} {g} open violations agree with the older count', y['systems_with_an_unaddressed_violation'], x[g]['unaddressed']['systems'])
    ok(j + ' rules', (J[j]['yearly_visit_rule_applies_to'][:9], J[j]['survey_interval_rule_applies']), ({True: 'state-iss', False: 'no permit', None: 'not state'}[J[j]['state_permit_program_authorized']], j not in ('WY', 'DC')))

E = lambda f: sum(f(x['expected']) for x in J.values())
for a in ('majors', 'not_majors', 'majors_marked_expired'):
    ok('places add up, ' + a, [E(lambda e: e['visits'][a][c]) for c in N['visits'][a]], list(N['visits'][a].values()))
for a in ('continued', 'marked_expired'):
    ok('places add up, ' + a, [E(lambda e: e['after_the_end_date'][a][c]) for c in ('permits', 'visited_since_end_date', 'with_a_formal_action_since_end_date', 'with_neither')], [N['after_the_end_date'][a][c] for c in ('permits', 'visited_since_end_date', 'with_a_formal_action_since_end_date', 'with_neither')])
ok('actions in more than one place', E(lambda e: e['formal_actions']['distinct_actions']) - N['formal_actions']['distinct_actions'] >= len(N['actions_shown_in_more_than_one_place']) == 4)
for c in KIND:
    ok('surveys, nation against places, ' + c, N['sanitary_surveys']['all_active_systems'][c]['systems'] <= E(lambda e: sum(e['sanitary_surveys'][g][c]['systems'] for g in GR)))

# EPA's own notes on each place's data
t = open(os.path.join(DOCS, 'ref/echo-known-data-problems.html'), encoding='utf-8').read()
t = t[t.index('Clean Water Act (CWA) Alerts'):]; t = t[:t.index('Resource Conservation and Recovery Act (RCRA) Alerts')]
flat = lambda s: ' '.join(html.unescape(re.sub('<[^>]+>', ' ', s)).replace('\u200b', '').split()).replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
entry = {flat(c.split('</th>')[0].split('>', 1)[1]): flat(c) for c in re.split(r'<th\b', t)[1:]}
for j, x in J.items():
    y = x['epa_known_data_problems']
    ok(j + " EPA's note", (x['name'] in entry, all(s in entry.get(x['name'], '') for s in y['quotes']), bool(y['quotes']), bool(y['about'])), (y['entry'] != 'no entry', True, y['entry'] == 'bears on these counts', y['entry'] == 'about something else'))
    ok(j + ' no e-mail in the quotes', not any('@' in s for s in y['quotes']))

# Washington equals its own key
e = J['WA']['expected']; V, T, S, Y = e['visits'], e['after_the_end_date']['continued'], e['formal_actions'], e['sanitary_surveys']
P, Q, D = w['P11_inspections'], w['P12_formal_actions'], w['D13_sanitary_surveys']
cut = lambda d: {a: b for a, b in d.items() if a not in ('only_visits_without_a_usable_date', 'only_surveys_without_a_date')}
ok('WA visits', (V['distinct_visits_with_industrial_user_visits'], V['latest_visit'], cut(V['majors']), cut(V['not_majors']), {a: cut(b) for a, b in V['majors_by_issuer_code'].items()}), (P['distinct_visits'], P['latest_visit'], P['majors'], P['not_majors'], P['majors_by_issuer_code']))
ok('WA major list', [[r[1], r[3], r[4]] for r in M if r[0] == 'WA' and r[2] != 'EXP'], [[r[0], r[2], r[3]] for r in P['majors_latest_visit']])
ok('WA after the end date', (T['visited_since_end_date'], T['not_visited_and_under_one_year_past'], T['not_visited_and_five_years_or_more_past'], T['with_a_formal_action_since_end_date'], T['of_those_also_visited_since'], T['with_neither'], T['visited_since_by_issuer_code']),
   (P['continued']['visited_since_end_date'], P['continued']['not_visited_and_under_one_year_past'], len(P['continued']['not_visited_and_five_years_or_more_past']), Q['continued_with_an_action_since_end_date'], Q['of_those_also_visited_since'], Q['continued_with_neither'], P['continued']['visited_since_by_issuer_code']))
ok('WA action list', sorted([r[1], r[3], r[4], r[5], r[6], r[7], r[8]] for r in F if r[0] == 'WA' and r[2] == 'ADC'), sorted(Q['actions_since_end_date']))
ok('WA actions', [S[a] for a in ('distinct_actions', 'permits_with_an_action', 'permits_with_an_action_in_last_5_years', 'by_agency', 'actions_naming_each_type', 'federal_penalties_each_action_once', 'state_local_penalties_each_action_once')],
   [Q[a] for a in ('distinct_actions', 'permits_with_an_action', 'permits_with_an_action_in_last_5_years', 'by_agency', 'by_type', 'federal_penalties_each_action_once', 'state_local_penalties_each_action_once')])
for g, d in (('own_program', 'state_active'), ('epa_listed', 'region_10_active'), ('epa_tied', 'not_listed_as_serving_the_state_active')):
    ok('WA surveys, ' + g, {c: cut(Y[g][c]) for c in KIND}, D[d])
ok('WA community systems in the list', [[r[2], r[3]] for r in C if r[:2] == ['WA', 'own_program']], [[r[0], r[2]] for r in D['state_community_without_one_in_five_years']])

for b in bad[:30]:
    print('NOT MET', b)
print(f'{n - len(bad)} of {n} checks met')
sys.exit(1 if bad else 0)
