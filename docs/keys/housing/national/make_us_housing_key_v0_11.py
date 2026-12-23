#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json: v0.10 with seven more cities in six states, and the seventh roll-up.
Usage: python3 -I make_us_housing_key_v0_11.py <city_ties.json> <out.json>
Every number is read from the city code key v0.8 and the tie list its recount pinned; none is read from a bundle. Fields keep the name city_code_v0_10, the version whose
rule they follow. California, Illinois, Massachusetts, New York, Texas, the 40 slices without a city, and Washington are not rebuilt."""
import copy, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); J = lambda p: json.load(open(p, encoding='utf-8')); sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
TIES, OUT = sys.argv[1:3]; CK = os.path.join(HERE, '../city-code/US_HOUSING_CITY_CODE_KEY_v0.8.json')
B, C, R = J(os.path.join(HERE, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.10.json')), J(CK), J(os.path.join(HERE, '../city-code/city_code_rows_recount_v8.json'))
K, T = copy.deepcopy(B), J(TIES); assert sha(TIES) == R['ties_sha256'] and sha(os.path.join(HERE, '../city-code/city_code_rows_recount_v8.json')) == C['inputs']['rows_recount']['sha256']
SEAL = {l.split()[0]: l.split()[1:] for l in open(os.path.join(HERE, 'seals-before-v0_11.txt'))}
FULL = {'aus': 'Austin', 'bos': 'Boston', 'chi': 'Chicago', 'cin': 'Cincinnati', 'cle': 'Cleveland', 'col': 'Columbus', 'det': 'Detroit', 'ind': 'Indianapolis', 'la': 'Los Angeles', 'lou': 'Louisville',
        'nyc': 'New York City', 'phl': 'Philadelphia', 'pit': 'Pittsburgh', 'sf': 'San Francisco', 'stl': 'St. Louis'}
ADD = {'OH': ['cle', 'col'], 'PA': ['pit'], 'MI': ['det'], 'IN': ['ind'], 'KY': ['lou'], 'MO': ['stl']}; P = 'export.housing.city_code_'
for ST, cs in ADD.items():
    st, j = ST.lower(), K['per_jurisdiction'][ST]; v, seal = SEAL[st]; nv = 'v6' if v == 'v5' else 'v5'
    j['folder'], j['supersedes'] = f'{st}-housing-federal-2026-12-{nv}', f'{st}-housing-federal-2026-12-{v} (seal {seal})'
    L = j.setdefault('city_code_v0_10', {'totals': [], 'findings': {}})
    for c in cs:
        for l in ('assisted', 'public housing'):
            x = C['expected'][ST][c][l]; y = x['two_detail']
            assert c == 'ind' or y == R['counts'][f'{c}|{l}']['two_detail']
            L['totals'].append({'city': c, 'list': l, 'file': 'main', 'value': [x['tested'], x['units_two_details'], y['records'], y['violations']], 'split': y, 'how_each_was_tested': x['how_each_was_tested'],
                                'held_ranges_hud_units': x['held_ranges']['hud_units'], 'address_only': {'value': [x['units_address_only'], x['address_only']['records']], 'visibility': 'admin'}})
        a, p = (C['expected'][ST][c][l]['places_of'] for l in ('assisted', 'public housing')); F = L['findings']
        if c != 'ind':
            F[f'{P}records_at_properties_{c}'] = a['with_a_record']; F[f'{P}records_at_public_housing_{c}'] = p['with_a_record']
        if a.get('with_an_open_violation'): F[f'{P}open_violations_{c}'] = a['with_an_open_violation']
        if a.get('with_an_open_case'): F[f'{P}open_cases_{c}'] = a['with_an_open_case']
        far = [len({d for e in T[c][l]['ties'] if e['address_only'] and not e['two_detail'] for d in ([e['unit']] if l == 'assisted' else e['development_codes'])}) for l in ('assisted', 'public housing')]
        if any(far): F[f'{P}address_text_only_{c}'] = far
K['cleveland_types_v0_11'] = {'open_other_than_elevator': C['expected']['OH']['cle']['assisted']['places_of']['with_an_open_violation_other_than_elevator'], 'of_open': C['expected']['OH']['cle']['assisted']['places_of']['with_an_open_violation'],
                              'elevator_records': C['expected']['OH']['cle']['assisted']['two_detail']['by_type']['Elevator'], 'must_say': 'the synopsis and the finding say how many of the records are elevator violations'}
K['city_code_v0_10'].update({'city_key': {'key_id': C['key_id'], 'key_version': '0.8', 'file': 'docs/keys/housing/city-code/US_HOUSING_CITY_CODE_KEY_v0.8.json', 'sha256': sha(CK)}, 'ties_sha256': R['ties_sha256'],
    'states': sorted(C['expected']), 'must_appear': C['must_appear'], 'must_not_appear': C['must_not_appear'], 'privacy': C['privacy'],
    'members_built_on_v0_10': ['CA', 'IL', 'MA', 'NY', 'TX'], 'members_built_on_v0_11': sorted(ADD)})
def by_city(l):
    out = dict(B['rollup']['city_code_v0_10'][{'assisted': 'U14', 'public housing': 'U15'}[l]]['by_city'])
    for ST, cs in ADD.items():
        for c in cs:
            x = C['expected'][ST][c][l]; o = {'looked_up': x['tested'], 'with_a_city_record': x['units_two_details']}
            if c != 'ind' and x['units_two_details']:
                y = x['two_detail']; o.update(city_records=y['records'], rows_the_city_calls_a_violation=y['violations'])
                if 'open_violations' in y: o['still_open'] = y['open_violations']
                if 'open_cases' in y: o['cases_still_open'] = y['open_cases']
            out[FULL[c]] = o
    return dict(sorted(out.items()))
RB = K['rollup']; V = RB['city_code_v0_10']; S2 = lambda d: [sum(x['looked_up'] for x in d.values()), sum(x['with_a_city_record'] for x in d.values() if x['with_a_city_record'] != 'not known')]
for u, l in (('U14', 'assisted'), ('U15', 'public housing')): d = by_city(l); V[u] = {'value': S2(d), 'by_city': d}
names = [FULL[c] for c in sorted(FULL, key=FULL.get)]
V['gaps_must_name'] = ['City code records at HUD addresses are held for sixteen cities only: ' + ', '.join(names[:-1]) + ' and ' + names[-1] + ", and Seattle in Washington's own bundle", 'No official ID ties a city code record to a HUD property']
V['periods'] = {'Louisville': 'last 30 days', 'St. Louis': 'past 90 days', 'must_say': 'their lines in the roll-up state the period'}
V['must_not_say'] = V['must_not_say'] + ['nine cities only', 'eight cities', 'seven other members', 'in seven bundles']
V['carried'] = "U01 to U13 equal the sixth roll-up, whole; the first eight cities' lines in U14 and U15 equal the sixth roll-up's"
RB['folder'], RB['supersedes'] = 'us-housing-federal-2026-12-v7', 'us-housing-federal-2026-12-v6 (seal fee50b815a6e02adc82a338db166f354f2205004c21c7920dce9bc71cdaab4bb)'
RB['pins'] = 'seal of OH v6 and PA v6, the 9 v5 slices, the 40 v4 slices and wa-housing-2026-12-v7'
K['key_version'], K['written'] = '0.11', '2026-12-23'
K['status'] = 'Eleventh version of the national housing key: seven more cities in OH, PA, MI, IN, KY and MO, and the seventh roll-up. Written and committed before any builder code or build for them. Alexander chose "Build all seven" on 2026-12-23 05:59 UTC. Every other line of v0.10 is carried unchanged.'
K['restated_from_v0_10'] = [{'id': 'SIX_FOLDERS', 'why': 'OH and PA sixth versions, MI, IN, KY and MO fifth versions', 'states': sorted(ADD)}]
MOV = {'per_jurisdiction', 'key_version', 'written', 'status', 'rollup', 'city_code_v0_10'}
assert all(K[k] == B[k] for k in B if k not in MOV) and all(RB[k] == B['rollup'][k] for k in B['rollup'] if k not in ('folder', 'supersedes', 'pins', 'city_code_v0_10'))
for s, j in K['per_jurisdiction'].items():
    b = B['per_jurisdiction'][s]
    if s not in ADD: assert j == b
    else:
        assert {a: x for a, x in j.items() if a not in ('folder', 'supersedes', 'city_code_v0_10')} == {a: x for a, x in b.items() if a not in ('folder', 'supersedes', 'city_code_v0_10')}
        if 'city_code_v0_10' in b: n = len(b['city_code_v0_10']['totals']); assert j['city_code_v0_10']['totals'][:n] == b['city_code_v0_10']['totals'] and all(j['city_code_v0_10']['findings'][k] == v for k, v in b['city_code_v0_10']['findings'].items())
for u in ('U14', 'U15'): assert all(V[u]['by_city'][c] == x for c, x in B['rollup']['city_code_v0_10'][u]['by_city'].items())
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); open(OUT, 'a').write('\n')
print({s: K['per_jurisdiction'][s]['city_code_v0_10']['findings'] for s in ADD}, V['U14']['value'], V['U15']['value'], sorted(C['expected']))
