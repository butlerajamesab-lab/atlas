"""Names contractors only where the State's own type says agency, tribe, county, school or government. Args: dir with fyYYYY.csv, key json, output csv. No amount is printed beside a placement agency or facility."""
import csv, json, sys, collections
K = json.load(open(sys.argv[2]))['types']; P = [x for x in K['2023'] if 'Child Specific' not in x]; PLACE = set(P[:5])
T = {'2023': P, '2024': P + [x for x in K['2024'] if x != 'the same list'], '2026': K['2026']}; w = csv.writer(open(sys.argv[3], 'w', newline='', encoding='utf-8'))
w.writerow('fiscal_year,name,states_type_for_the_contract,purpose_as_printed,contract_number,cost_of_contract_as_printed'.split(','))
for y, t in T.items():
    R = [r for r in csv.DictReader(open(f'{sys.argv[1]}/fy{y}.csv', encoding='utf-8')) if r['agency_number_agency_name'].startswith('307')]; S = [r for r in R if r['purpose_of_the_contract_1'].strip() in t]; seen = set()
    for r in sorted(S, key=lambda r: r['contractor_name_search_for'].strip()):
        d = r['purpose_of_the_contract_1'].strip(); x = (y, r['contractor_name_search_for'].strip(), d, r['purpose_of_the_contract']) + (('', 'left out') if d in PLACE else (r['agency_contract_amendment'], r['cost_of_contract']))
        if d in PLACE and x in seen: continue
        seen.add(x); w.writerow(x)
    print(y, 'rows named', len(S), 'of', len(R), 'names', len({r['contractor_name_search_for'].strip() for r in S}), dict(collections.Counter(r['purpose_of_the_contract_1'] for r in S)))
