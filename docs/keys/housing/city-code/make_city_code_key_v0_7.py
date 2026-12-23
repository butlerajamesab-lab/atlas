#!/usr/bin/env python3
"""Writes US_HOUSING_CITY_CODE_KEY_v0.7.json: v0.6 with the address reasons read from the recount v0.6 should have read. v0.6 stays as it is.

v0.6 took its counts from the v6 row recount, but still read "how each address was tested" from the v5 recount. One Los Angeles address
therefore stood under "street not in file" although v0.6 itself counted it among the 167 address-only ties (76 + 90 = 166).
Usage: make_city_code_key_v0_7.py (reads US_HOUSING_CITY_CODE_KEY_v0.6.json and city_code_recount_v6_output.json beside it)"""
import hashlib, json, os
H = os.path.dirname(os.path.abspath(__file__))
p = lambda f: os.path.join(H, f)
sha = lambda f: hashlib.sha256(open(p(f), 'rb').read()).hexdigest()
RECOUNT = 'city_code_recount_v6_output.json'
K, O = json.load(open(p('US_HOUSING_CITY_CODE_KEY_v0.6.json'))), json.load(open(p(RECOUNT)))
moved = []
for cities in K['expected'].values():
    for c, lists in cities.items():
        for l, x in lists.items():
            t = O['counts'][f'{c}|{l}']
            for mine, theirs in (('tested', 'hud_units_tested'), ('held_ranges', 'held_ranges')):
                assert x[mine] == t[theirs], (c, l, mine)
            for way in sorted(set(x['how_each_was_tested']) | set(t['match_ways'])):
                a, b = x['how_each_was_tested'].get(way), t['match_ways'].get(way)
                if a != b:
                    moved.append(f'{c} {l} how_each_was_tested {way}: {a} is now {b}')
            x['how_each_was_tested'] = t['match_ways']
            if c == 'la':   # no map point: every same-address tie is address only, so the reasons must add up to the ties
                ways = sum(v for w, v in x['how_each_was_tested'].items() if w.startswith('same address'))
                assert ways == x['units_address_only'], (l, ways, x['units_address_only'])
K['key_version'] = '0.7'
K['carries_forward'] = 'Every rule and number of v0.6 stands apart from restated_from_v0_6. v0.3 to v0.6 are kept unchanged.'
K['restated_from_v0_6'] = {
    'why': 'v0.6 read the address reasons from the v5 recount, not the v6 one, so one Los Angeles address stood under the wrong reason. Found when the city grader compared the California bundle with the key.',
    'where': 'Los Angeles reasons only; no tie, record or violation count moves', 'moved': moved}
K['inputs']['ties_recount'] = {'file': RECOUNT, 'sha256': sha(RECOUNT)}
open(p('US_HOUSING_CITY_CODE_KEY_v0.7.json'), 'w').write(json.dumps(K, indent=1, ensure_ascii=False) + '\n')
print('\n'.join(moved))
