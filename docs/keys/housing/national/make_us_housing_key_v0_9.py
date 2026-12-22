#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json from v0.8 and the corrected national recounts (../none_listed_v0_9.py says what was wrong).
Usage: python3 -I make_us_housing_key_v0_9.py <out.json> [<Washington v7 seal> <builder proof.json>]
First written with no Washington seal, before any build. Written again with it once Washington's seventh version is sealed; only
scope.washington.seal and builder_proof_v0_9 differ between the two. The fourth-version slices and the fifth roll-up built against v0.8 were
never placed, so the corrected ones keep those folder names."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import none_listed_v0_9 as N
J = lambda p: json.load(open(os.path.join(HERE, p), encoding='utf-8'))
sha = lambda p: hashlib.sha256(open(os.path.join(HERE, p), 'rb').read()).hexdigest()
OUT, SEAL, PROOF = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None), (sys.argv[3] if len(sys.argv) > 3 else None)
V8 = 'US_HOUSING_FEDERAL_SLICE_KEY_v0.8.json'
K, B, WK = J(V8), J(V8), J('../WA_HOUSING_BUNDLE_KEY_v0.9.json')
o, n = J('housing_key_recount_us_v2_output.json')['per_state'], J('housing_key_recount_us_v3_output.json')['per_state']
xo, xn = J('housing_key_recount_crossvector_v1_us_output.json')['per_state'], J('housing_key_recount_crossvector_v2_us_output.json')['per_state']
val = lambda r: {t: r[t]['value'] for t in ('T04', 'T05')}
moved, none = {}, {}
for st, j in K['per_jurisdiction'].items():
    t = xn[st]['T24']; none[st] = [t['properties'] - t['with_owner_participant_id'], t['properties'] - t['with_agent_participant_id']]
    ch = []
    N.apply(j['expected_totals'], j['expected_findings'], j['expected_cross_vector'], j['expected_entity_tables']['tables'] if 'tables' in j['expected_entity_tables'] else j['expected_entity_tables'],
            val(o[st]), val(n[st]), xo[st], xn[st], none[st], ch)
    j['none_listed_v0_9'] = {'owner': none[st][0], 'management_agent': none[st][1],
                             'explorer_rows_by_official_id': {'ownership': t['with_owner_participant_id'], 'management_agent': t['with_agent_participant_id']}}
    if ch:
        moved[st] = ch
wa = WK['none_listed_v0_9']['properties_hud_lists_none_for']
assert val(n['WA']) == {t['id']: t['value'] for t in WK['expected_totals'] if t['id'] in ('T04', 'T05')}, 'the national recount and the Washington key disagree'
TR = [{'id': f'NX{43 + i}', 'trap': a, 'check': c} for i, (a, c) in enumerate(N.TRAPS)]
K['traps_must_not_appear'] += TR
own, agt = {s: v[0] for s, v in none.items() if v[0]}, {s: v[1] for s, v in none.items() if v[1]}
K['none_listed_v0_9'] = {'rule': N.RULE, 'in_the_51_slices': {'owner_properties': sum(own.values()), 'owner_jurisdictions': len(own), 'agent_properties': sum(agt.values()), 'agent_jurisdictions': len(agt)},
                         'washington': wa, 'not_in_any_slice': 'rows of the file with no state code also carry ID 0 (16 owner, 14 agent); no slice holds them'}
w = K['scope']['washington']
w.update({'folder': 'wa-housing-2026-12-v7', 'seal': SEAL, 'supersedes': WK['edition_v0_9']['supersedes'],
          'graded_by': f"{WK['key_id']} v0.9 (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.9.json, sha256 {sha('../WA_HOUSING_BUNDLE_KEY_v0.9.json')})"})
if SEAL is None:
    w['seal_note'] = "not built when this key was first written; recorded here once sealed, with nothing else in the key changed"
K['rollup']['pins'] = K['rollup']['pins'].replace('wa-housing-2026-12-v6', 'wa-housing-2026-12-v7')
K['rollup']['checks_v0_9'] = ["Washington is pinned by its seventh version's seal", 'every v0.8 sum over the members and every outside count is unchanged',
                              'no roll-up line counts participant ID 0 as an owner or an agent']
K['restated_from_v0_8'] = [{'id': 'PARTICIPANT_ID_0', 'on': '2026-12-22', 'found': 'by the Prism lane, on three Washington properties; measured nationally by this lane',
                            'why': N.__doc__.split('The fault. ')[1].replace('\n', ' '), 'values_by_jurisdiction': moved},
                           {'id': 'WASHINGTON_PIN', 'on': '2026-12-22', 'why': "Washington's corrected edition is its seventh version", 'v0_8': B['scope']['washington'], 'v0_9': 'scope.washington'},
                           {'id': 'FOLDERS_KEPT', 'on': '2026-12-22', 'why': 'the fourth-version slices and fifth roll-up built against v0.8 were never placed; the corrected ones take the same folder names and supersede the same editions'}]
K['added_in_v0_9'] = [{'id': x['id'], 'on': '2026-12-22', 'why': 'as WA key v0.9 trap ' + y['id']} for x, y in zip(TR, WK['traps_must_not_appear'][-3:])]
K['recount_v0_9'] = [{'script': s, 'script_sha256': sha(s), 'output': u, 'output_sha256': sha(u)} for s, u in (
    ('housing_key_recount_us_v3.py', 'housing_key_recount_us_v3_output.json'), ('../housing_key_recount_crossvector_v2.py', 'housing_key_recount_crossvector_v2_us_output.json'))]
if PROOF:
    K['builder_proof_v0_9'] = {'file': os.path.relpath(os.path.abspath(PROOF), os.path.join(HERE, '../../../..')), 'file_sha256': hashlib.sha256(open(PROOF, 'rb').read()).hexdigest()}
K['key_version'], K['written'], K['written_before_run'] = '0.9', '2026-12-22', True
K['status'] = (f"Ninth version of the national housing key, written and committed before the corrected slices are built. Participant ID 0 is no longer counted as an owner or an agent: "
               f"values move in {len(moved)} of the 51 slices (restated_from_v0_8); three traps are added. Every other line of v0.8 is carried unchanged.")
K['expected_end_condition'] += ' v0.9 adds: the values of restated_from_v0_8, properties_none_listed on T04 and T05, and traps NX43 to NX45; every v0.8 item still passes.'
MOV = {'per_jurisdiction', 'traps_must_not_appear', 'scope', 'rollup', 'key_version', 'written', 'status', 'expected_end_condition'}
assert all(K[k] == B[k] for k in B if k not in MOV) and K['traps_must_not_appear'][:-3] == B['traps_must_not_appear']
assert {a: b for a, b in K['scope'].items() if a != 'washington'} == {a: b for a, b in B['scope'].items() if a != 'washington'}
assert all(K['rollup'][a] == b for a, b in B['rollup'].items() if a != 'pins')
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); open(OUT, 'a').write('\n')
print('moved', len(moved), 'slices;', K['none_listed_v0_9']['in_the_51_slices'], 'WA', wa, '| values', sum(map(len, moved.values())))
