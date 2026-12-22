#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.7.json: v0.6 with one roll-up gap restated. Written before the roll-up builder
is changed for it. No expected count changes; every other v0.6 item is carried and the script stops if one differs.
The state bundles are built and graded under v0.5 and name it; the roll-up names this key.

Why: the superseded roll-up (v1) carried a gap that said facilities with a prescriber owner role are not counted
nationally, because by the prescriber's Part D state one facility sits in several state folders and a sum would count it
again. That was the reason behind the correction note of 2026-12-22 (a README line had summed them: 25,822). This version
files each role by the facility's own state, where an enrollment sits once, and this key has expected the count since
v0.4 (24,643 in the 53). v0.6 said every gap is carried with the same content. A first build of the roll-up under v0.6
showed the result: one synopsis said both "facilities are not counted nationally" and "24,643 facilities, each counted
once". A bundle must not carry a gap it has closed, so the gap is restated for what it still holds back.

Usage: python3 -I make_us_pharmacy_key_v0_7.py <key v0.6 json> <out json>"""
import copy, hashlib, json, sys

V6 = json.load(open(sys.argv[1], encoding='utf-8'))
assert V6['key_version'] == '0.6'
K = copy.deepcopy(V6)
K['key_version'] = '0.7'
K['written'] = '2026-12-22, after a first roll-up build under v0.6 (not placed) and before the roll-up builder is changed for this'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.6.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['expected.carried_forward.rollup.gaps and .reports: one gap of the superseded roll-up is restated, with the two report lines that print it',
                                'expected.carried_forward.rollup.restated_gap added: the old and the new wording',
                                'definitions.prescriber_spine.rollup.facility_counts added: why the national facility count does not break trap 11'],
               'unchanged': 'every other item of v0.6, checked by this script; no expected count changes; the state bundles are graded under v0.5'}
R = K['expected']['carried_forward']['rollup']
R['gaps'] = ('every gap of the superseded roll-up, same ID and content, except one: the gap on national counts of paying companies and of facilities with a prescriber owner role. '
             'This version counts the facilities with a role once each (U20), so that gap is restated for companies and grams only and the superseded gap is not carried')
R['reports'] = V6['expected']['carried_forward']['rollup']['reports'] + ('; and except the two lines that print the restated gap (the synopsis line on what is not counted nationally, '
                                                                        'and its line in report 03), which are restated with it')
R['restated_gap'] = {
    'superseded': {'item_begins': 'national counts of paying companies and of facilities with a prescriber owner role, and grams added across drugs',
                   'blocks': 'a single national count of companies or facilities, or a total of grams',
                   'synopsis_line': 'Companies and facilities are not counted nationally, and no grams are added across drugs.'},
    'restated': {'item': 'a national count of paying companies, and grams added across drugs',
                 'blocks': 'a single national count of companies, or a total of grams',
                 'synopsis_line': 'Companies are not counted nationally, and no grams are added across drugs.'},
    'why': "filed by the facility's own state an enrollment sits in one state, so the facilities with a role are counted once each (U20: 24643 in the 53); "
           'a company still pays in many states and grams of different drugs are still not one quantity'}
K['definitions']['prescriber_spine']['rollup']['facility_counts'] = (
    "U20's facility figures are distinct counts of CMS enrollment IDs read from the spine release's role and population files; an enrollment sits in one state, so no facility is "
    "counted twice and nothing is added across states to get them. Trap 11 stands as written for everything else: U06 (roles by the prescriber's Part D state) carries no facility count, "
    'companies are never counted nationally, and grams are never added across drugs')
K['decided'] = V6['decided'] + [
    'Mine, his to change: the roll-up restates the gap on national counts of companies and facilities as a gap on companies and grams only, because this version gives the national '
    'count of facilities with a role. Carrying the old gap would have the roll-up contradict itself.']
a, b = copy.deepcopy(V6), copy.deepcopy(K)
for d in (a, b):
    for k in ('key_version', 'written', 'amends', 'decided'):
        d.pop(k)
    for k in ('gaps', 'reports', 'restated_gap'):
        d['expected']['carried_forward']['rollup'].pop(k, None)
    d['definitions']['prescriber_spine']['rollup'].pop('facility_counts', None)
assert a == b, 'an item of v0.6 other than the named ones differs'
assert K['expected']['prescriber_spine']['national']['facilities_with_a_role_in_the_53_bundles'] == 24643
json.dump(K, open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False, sort_keys=False)
print('written', sys.argv[2], hashlib.sha256(open(sys.argv[2], 'rb').read()).hexdigest())
