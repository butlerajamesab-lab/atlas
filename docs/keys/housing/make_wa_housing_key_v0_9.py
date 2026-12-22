#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.9.json from the frozen v0.8 and the corrected recounts (none_listed_v0_9.py says what was wrong).
Usage: python3 -I make_wa_housing_key_v0_9.py <out.json>. v0.8 is read, never changed."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import none_listed_v0_9 as N
J = lambda p: json.load(open(os.path.join(HERE, p), encoding='utf-8'))
sha = lambda p: hashlib.sha256(open(os.path.join(HERE, p), 'rb').read()).hexdigest()
V8 = 'WA_HOUSING_BUNDLE_KEY_v0.8.json'
assert sha(V8).startswith('dccf64ea73a0'), 'v0.8 is frozen'
K, B = J(V8), J(V8)
o, n = J('housing_key_recount_v2_output.json'), J('housing_key_recount_v3_output.json')
xo, xn = J('housing_key_recount_crossvector_v1_wa_output.json')['per_state']['WA'], J('housing_key_recount_crossvector_v2_wa_output.json')['per_state']['WA']
A, W = 'T06_management_agents_by_participant_id', 'T05_owners_by_participant_id'
val = lambda r: {'T04': [r[W]['value'], r[W]['owners_with_2plus_wa_properties'], r[W]['properties_held_by_those_owners']],
                 'T05': [r[A]['value'], r[A]['agents_with_2plus_wa_properties'], r[A]['properties_run_by_those_agents']]}
t = xn['T24']; none = [t['properties'] - t['with_owner_participant_id'], t['properties'] - t['with_agent_participant_id']]
ch = []
N.apply(K['expected_totals'], K['expected_findings'], K['expected_cross_vector'], K['expected_entity_tables']['tables'], val(o), val(n), xo, xn, none, ch)
TR = [{'id': f'X{57 + i}', 'trap': a, 'check': c} for i, (a, c) in enumerate(N.TRAPS)]
K['traps_must_not_appear'] += TR
x55 = next(x for x in K['traps_must_not_appear'] if x['id'] == 'X55'); x55_old = x55['check']
x55['check'] += (' From key v0.9 the comparison reads T05, T24 and the management agent finding as this key restates them (restated_from_v0_8): the fifth version counted participant ID 0 too.')
K['none_listed_v0_9'] = {'rule': N.RULE, 'properties_hud_lists_none_for': {'owner': none[0], 'management_agent': none[1]},
                         'explorer_rows_by_official_id': {'ownership': t['with_owner_participant_id'], 'management_agent': t['with_agent_participant_id']}}
K['edition_v0_9'] = {'folder': 'wa-housing-2026-12-v7',
                     'supersedes': 'wa-housing-2026-12-v6 (seal a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693)'}
K['restated_from_v0_8'] = [{'id': 'PARTICIPANT_ID_0', 'on': '2026-12-22', 'found': 'by the Prism lane, on three Washington properties', 'why': N.__doc__.split('The fault. ')[1].replace('\n', ' '), 'values': ch},
    {'id': 'X55', 'on': '2026-12-22', 'found': 'while the grader was being written, before any rebuild', 'why': 'X55 compares with key v0.6, which carries the same fault', 'v0_8': x55_old, 'v0_9': x55['check']}]
K['added_in_v0_9'] = [{'id': x['id'], 'on': '2026-12-22', 'why': y} for x, y in zip(TR, ('see restated_from_v0_8', "the Prism lane's request: the same compact cut the elder-care slices ship",
                      'explorer link visibility key, item V09; reported by the Prism lane'))]
K['recount_v0_9'] = [{'script': s, 'script_sha256': sha(s), 'output': u, 'output_sha256': sha(u)} for s, u in (
    ('housing_key_recount_v3.py', 'housing_key_recount_v3_output.json'), ('housing_key_recount_crossvector_v2.py', 'housing_key_recount_crossvector_v2_wa_output.json'))]
K['key_version'], K['written'], K['written_before_run'] = '0.9', '2026-12-22', True
K['status'] = ("Ninth version of the answer key for the Washington housing bundle, written and committed before the seventh edition (v7) is built. It corrects one fault of every "
               f"earlier version: participant ID 0 was counted as a management agent. {len(ch)} values move, all listed in restated_from_v0_8; three traps are added. Every other line of v0.8 is carried unchanged.")
K['expected_end_condition'] += (' v0.9 adds: the values of restated_from_v0_8, properties_none_listed on T04 and T05, and traps X57 to X59; every v0.8 item still passes.')
NEW = {'none_listed_v0_9', 'edition_v0_9', 'restated_from_v0_8', 'added_in_v0_9', 'recount_v0_9'}
MOVED = {'expected_totals', 'expected_findings', 'expected_cross_vector', 'expected_entity_tables', 'traps_must_not_appear', 'key_version', 'written', 'status', 'expected_end_condition'}
assert set(K) - set(B) == NEW and all(K[k] == B[k] for k in B if k not in MOVED)
assert [t for t in K['traps_must_not_appear'][:-3] if t['id'] != 'X55'] == [t for t in B['traps_must_not_appear'] if t['id'] != 'X55']
assert [x for x, y in zip(K['expected_totals'], B['expected_totals']) if x != y] == [x for x in K['expected_totals'] if x['id'] in ('T04', 'T05', 'T24')]
json.dump(K, open(sys.argv[1], 'w', encoding='utf-8'), indent=1, ensure_ascii=False); open(sys.argv[1], 'a').write('\n')
print(len(ch), 'values moved'); [print(' ', c['where'], c['v0_8'] if not isinstance(c['v0_8'], dict) else '', '->', c['v0_9'] if not isinstance(c['v0_9'], dict) else '') for c in ch]
