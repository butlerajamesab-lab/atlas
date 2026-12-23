#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.10.json: v0.9 with the city code layer for the seven states of eight cities.
Usage: python3 -I make_us_housing_key_v0_10.py <city_ties.json> <out.json>
Every number is read from the city code key v0.6 and the tie list its recount pinned; none is read from a bundle. The seven states' fifth versions are graded
in two parts: everything outside the city layer against the v0.9 lines carried here unchanged, and the city layer against `city_code_v0_10`.
The other 44 slices and Washington are not rebuilt, and v0.9 still grades them."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda p: json.load(open(p, encoding='utf-8'))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
TIES, OUT = sys.argv[1:3]
CK, RC = os.path.join(HERE, '../city-code/US_HOUSING_CITY_CODE_KEY_v0.6.json'), os.path.join(HERE, '../city-code/city_code_rows_recount_v6.json')
K, B, C, R = J(os.path.join(HERE, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json')), J(os.path.join(HERE, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json')), J(CK), J(RC)
assert sha(RC) == C['inputs']['rows_recount']['sha256'] and sha(TIES) == R['ties_sha256']
T = J(TIES)
P = 'export.housing.city_code_'
for ST, cities in C['expected'].items():
    st, j = ST.lower(), K['per_jurisdiction'][ST]
    seal = open(os.path.join(HERE, 'v4-seals.txt'), encoding='utf-8').read().split(f'{st} ')[1].split()[0]
    j['folder'], j['supersedes'] = f'{st}-housing-federal-2026-12-v5', f'{st}-housing-federal-2026-12-v4 (seal {seal})'
    tot, fin = [], {}
    for c in ('nyc', 'chi', 'la', 'sf', 'bos', 'phl', 'aus', 'cin'):
        if c not in cities:
            continue
        for l in ('assisted', 'public housing'):
            x = cities[c][l]
            assert not x['tested'] or x['two_detail'] == R['counts'][f'{c}|{l}']['two_detail']
            for g, y in (('main', x), ('nycha', x.get('nycha_file'))):
                if y is None or not x['tested']:
                    continue
                if c in ('cin', 'la'):   # their files do not say which records are violations: unknown, never 0 (restated before any final build)
                    y['two_detail']['violations'] = 'not known'
                tot.append({'city': c, 'list': l, 'file': g, 'value': [x['tested'], y['units_two_details'], y['two_detail']['records'], y['two_detail']['violations']], 'split': y['two_detail'],
                            'how_each_was_tested': x['how_each_was_tested'], 'held_ranges_hud_units': x['held_ranges']['hud_units'],
                            'address_only': {'value': [y['units_address_only'], y['address_only']['records']], 'visibility': 'admin'}})
        a, p = cities[c]['assisted']['places_of'], cities[c]['public housing'].get('places_of', {})
        if a['with_a_record']:
            fin[f'{P}records_at_properties_{c}'] = a['with_a_record']
        if a.get('with_an_open_violation'):
            fin[f'{P}open_violations_{c}'] = a['with_an_open_violation']
        if a.get('with_an_open_class_C'):
            fin[f'{P}open_class_c_violations_{c}'] = a['with_an_open_class_C']
        dev = cities[c]['public housing'].get('nycha_file', {}).get('places_of', {}).get('with_a_record_in_either_file', p.get('with_a_record', 0))
        if dev:
            fin[f'{P}records_at_public_housing_{c}'] = dev
        # an address with a city place by its text only and none on two details in either file, from the pinned tie list
        far = [[d for e in T[c][l]['ties'] if (e['address_only'] or e.get('nycha_address_only')) and not (e['two_detail'] or e.get('nycha_two_detail'))
                for d in ([e['unit']] if l == 'assisted' else e['development_codes'])] for l in ('assisted', 'public housing')]
        if any(far):
            fin[f'{P}address_text_only_{c}'] = [len(set(far[0])), len(set(far[1]))]
    j['city_code_v0_10'] = {'totals': tot, 'findings': fin}
K['city_code_v0_10'] = {
    'city_key': {'key_id': C['key_id'], 'key_version': C['key_version'], 'file': 'docs/keys/housing/city-code/US_HOUSING_CITY_CODE_KEY_v0.6.json', 'sha256': sha(CK)},
    'ties_sha256': R['ties_sha256'], 'states': sorted(C['expected']), 'grader': ['../city-code/split_city_layer.py', '../city-code/grade_city_layer.py', 'grade_housing_national.py'],
    'rule': 'the split takes out only the declared city items; what is left must equal the fourth version line for line, apart from the title, the lineage, the key name, the builder and the inputs list, '
            'and is graded by the unchanged national grader on the fifth version\'s own reports and editions',
    'labels': {'two_details': 'address and map location match, not an official ID, public', 'address_only': 'shared_detail_not_identity, admin, reason address_only'},
    'must_appear': C['must_appear'], 'must_not_appear': C['must_not_appear'], 'privacy': C['privacy']}
K['key_version'], K['written'] = '0.10', '2026-12-23'
K['status'] = ('Tenth version of the national housing key: the city code layer for CA, IL, MA, NY, OH, PA and TX. Written after draft builds of the fifth versions had been read and before the final ones; every city '
               'number comes from the city code key v0.6, committed before any builder code. Every other line of v0.9 is carried unchanged.')
K['restated_from_v0_9'] = [{'id': 'NOT_KNOWN', 'why': 'the city key v0.6 prints 0 violations for Cincinnati and Los Angeles, but their files do not say which records are violations; the bundle says not known, never 0', 'states': ['CA', 'OH']},
                           {'id': 'SEVEN_FOLDERS', 'why': 'fifth versions supersede the fourth in seven states', 'states': sorted(C['expected'])}]
MOV = {'per_jurisdiction', 'key_version', 'written', 'status'}
assert all(K[k] == B[k] for k in B if k not in MOV)
for s, j in K['per_jurisdiction'].items():
    assert {a: b for a, b in j.items() if a not in ('folder', 'supersedes', 'city_code_v0_10')} == {a: b for a, b in B['per_jurisdiction'][s].items() if a not in ('folder', 'supersedes')}
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); open(OUT, 'a').write('\n')
print({s: K['per_jurisdiction'][s]['city_code_v0_10']['findings'] for s in C['expected']})
