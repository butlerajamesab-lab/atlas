#!/usr/bin/env python3
"""Writes US_HOUSING_CITY_CODE_KEY_v0.8.json: v0.7 whole, plus seven cities (Cleveland, Columbus, Detroit, Indianapolis, Louisville, Pittsburgh, St. Louis).
Usage: make_city_code_key_v0_8.py (reads v0.7, the second group's draft and city_code_rows_recount_v8.json beside it). Alexander chose "Build all seven" on 2026-12-23 05:59 UTC."""
import copy, hashlib, json, os
H = os.path.dirname(os.path.abspath(__file__)); p = lambda f: os.path.join(H, f); J = lambda f: json.load(open(p(f), encoding='utf-8')); sha = lambda f: hashlib.sha256(open(p(f), 'rb').read()).hexdigest()
OLD, RC, DR = J('US_HOUSING_CITY_CODE_KEY_v0.7.json'), J('city_code_rows_recount_v8.json'), J('second-group/US_HOUSING_CITY_CODE_KEY_v0.8-draft.json')
K = copy.deepcopy(OLD); NEW = {'OH': ['cle', 'col'], 'PA': ['pit'], 'MI': ['det'], 'IN': ['ind'], 'KY': ['lou'], 'MO': ['stl']}
for ST, cs in NEW.items():
    for c in cs:
        K['expected'].setdefault(ST, {})[c] = {}
        for l in ('assisted', 'public housing'):
            x = copy.deepcopy(RC['counts'][f'{c}|{l}'])
            if c == 'ind':   # no map point: whether an address has a record on two details is unknown, never 0
                x['units_two_details'] = x['city_places'] = x['places_of']['with_a_record'] = x['places_of']['with_a_violation'] = 'not known'
                x['two_detail'] = dict(x['two_detail'], records='not known', violations='not known')
            K['expected'][ST][c][l] = x
D = {c['city']: c for c in DR['cities']}
S = lambda n, **k: {**{a: D[n][a] for a in ('source', 'which_rows_are_violations', 'open_rule', 'map_point')}, **k}
K['cities_added_v0_8'] = {
    'cle': S('Cleveland', record='one violation notice, by the city\'s own number (V_PERMIT_ID)', period='violation notices issued on or after January 1, 2015 (the city\'s words)', type='TYPE_OF_VIOLATION, shown on every record and counted by type'),
    'col': S('Columbus', record='one case, by the city\'s case number (B1_ALT_ID). The file prints a case once for each parcel it touches: it is one record here', period='cases filed 2019 to December 2026'),
    'det': S('Detroit', record='one blight ticket (ticket_id)', period='tickets through December 2026; an impossible date is shown as filed and left out of date ranges'),
    'pit': S('Pittsburgh', record='one case file (casefile_number). The file prints a case on many rows: it is one record here', period='June 2020 to December 2026'),
    'lou': S('Louisville', record='one line of a site visit (ObjectId); one violation can stand on more than one visit', period='site visits of 2026-11-23 to 2026-12-21. The city says its list covers "the last 30 days"'),
    'stl': S('St. Louis', record='one inspection (InspectionID)', period='past 90 days only: 2026-09-23 to 2026-12-22'),
    'ind': S('Indianapolis', record='one case (casenumber). The file prints some cases twice, identical but for a row number: each is one record here', period='2010 to December 2026', edition='admin edition only')}
K['kinds_added_v0_8'] = {'counted_as_violations': ['violation notice', 'blight ticket with a finding of responsible', 'case file with a violation found', 'violation line on a site visit', 'inspection with a violation result', 'violation case'],
    'never_violations': ['code enforcement case', 'blight ticket dismissed or found not responsible', 'blight ticket with no decision shown', 'case file with no violation-found outcome', 'site visit line with no violation listed',
                         'site visit where the inspector could not get in', 'inspection with another result or none yet', 'violation case the city voided or closed with no violation', 'investigation, citation or other case']}
K['link_rule']['in_city_v0_8'] = DR['rules']['in_city']
K['link_rule']['place_v0_8'] = "For the seven added cities a city place is the address as match.py reads it, without its apartment or unit, so records of one building's units are one place and no unit number is kept"
K['must_appear'] += ["Cleveland: the type of every violation, and how many of the open ones are elevator violations", 'Louisville: the 30 day period; St. Louis: the 90 day period, wherever their counts are stated',
    'Columbus: the word cases, never violations, and open cases never called open violations', "Detroit: dismissed and not responsible tickets counted apart from tickets with a finding of responsible"]
K['must_not_appear'] += ['Cleveland\'s total read as conditions inside apartments: 935 of the 1,011 notices at matched HUD-assisted properties are elevator violations', 'a dismissed, not responsible, pending or blank Detroit ticket counted as a violation',
    'a Pittsburgh row counted as a case', 'a Columbus case or an Indianapolis duplicate counted twice', 'Louisville or St. Louis counts stated without their period', 'an Indianapolis match in the public edition', 'Cleveland Heights or another suburb counted as the city']
K['privacy'] += ['owner names and addresses, inspector names, notes, findings and letter text of the seven added cities are not kept', "the city's address text is not kept for the seven added cities: some end in a unit number"]
K['gaps'] = [g for g in K['gaps'] if not g.startswith('cities with many HUD properties')] + [
    'Indianapolis prints no map point, so none of its matches has a second detail', 'Louisville and St. Louis publish only their latest 30 and 90 days', 'Columbus does not say which cases found a violation',
    'Cities with many HUD properties and no usable file in this set: Houston (its file ends in 2018), Baltimore (its server dropped every connection on 2026-12-23), and Denver, Milwaukee, San Antonio and Washington, DC (no official file found, which is not proof that none exists)']
K['restated_from_draft_v0_8'] = {'why': 'the draft counted file rows; this key counts records', 'moved': ['Columbus assisted: 899 rows are 893 cases, and 37 open rows are 32 open cases', 'Indianapolis assisted, address only: 349 rows are 333 cases, and 71 violation rows are 67',
    'Louisville: the draft said "2026 only"; the file holds 30 days', 'no count of HUD addresses or properties moved']}
K['second_recount_v0_8'] = {'script': 'second-group/second_rows8.py', 'result': 'every record, violation and open count at the tied addresses is the same, in both lists of all seven cities, apart from two Cleveland properties the second reader does not attempt (one inside a city range, one whose direction only the city prints)'}
K['totals'] = {**K['totals'], 'covers': 'the first eight cities; no total is added up over the 15'}
K['inputs'] = {'rows_recount': {'file': 'city_code_rows_recount_v8.json', 'sha256': sha('city_code_rows_recount_v8.json')}, 'first_eight_cities': OLD['inputs'], 'raw': 'project files housing-lane/city-code-2026-12-23/raw/ and housing-lane/city-code-2026-12-23-second-group/',
               'scripts': ['second-group/' + x for x in ('arc.py', 'ckan.py', 'stl.py', 'geo8.py', 'mf.py', 'descriptions.py', 'final8.py', 'second_rows8.py', 'merge8.py')]}
K['key_version'], K['written'] = '0.8', '2026-12-23'
K['status'] = 'Not frozen. Written and committed before any builder code for the seven cities. Alexander chose "Build all seven" on 2026-12-23 05:59 UTC: six cities public where address and map both match, Indianapolis admin only.'
K['carries_forward'] = 'Every rule and number of v0.7 stands unchanged. v0.3 to v0.7 are kept unchanged.'
for ST, cs in OLD['expected'].items():
    for c, x in cs.items(): assert K['expected'][ST][c] == x, c
open(p('US_HOUSING_CITY_CODE_KEY_v0.8.json'), 'w', encoding='utf-8').write(json.dumps(K, indent=1, ensure_ascii=False) + '\n')
print('v0.8', {s: list(c) for s, c in K['expected'].items()})
