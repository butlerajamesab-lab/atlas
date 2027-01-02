"""Old and new counts, and one line per open violation with the HUD property's name. Args: first pull dir, second pull dir, old findings json, HUD props csv, output dir, city-code scripts dir."""
import csv, sys, re, json, collections, importlib.util, os
A, B, OLD, PROPS, O, S = sys.argv[1:7]; csv.field_size_limit(10**9); os.makedirs(O, exist_ok=True); os.environ['CV_DIR'] = A
sp = importlib.util.spec_from_file_location('m', S + '/match.py'); m = importlib.util.module_from_spec(sp); sys.argv = ['m']; src = open(S + '/match.py').read(); st = re.search(r'^def st\(', src, re.M)
sp.loader.exec_module(m)
P = {r['property_id']: r for r in csv.DictReader(open(PROPS, encoding='utf-8', errors='replace'))}; J = lambda p: json.load(open(p)); R = lambda p: csv.DictReader(open(p, encoding='utf-8', newline=''))
CN = {'nyc': 'New York City', 'chi': 'Chicago', 'sf': 'San Francisco', 'phl': 'Philadelphia', 'cle': 'Cleveland', 'pit': 'Pittsburgh', 'bos': 'Boston', 'cin': 'Cincinnati', 'aus': 'Austin', 'det': 'Detroit', 'lou': 'Louisville', 'stl': 'St. Louis', 'col': 'Columbus'}
new = J(A + '/city_code_rows_recount.json')['counts']; ties = {c: v for c, v in J(A + '/city_ties.json').items()}
for c in ('cle', 'pit', 'det', 'lou', 'stl', 'col'):
    d = J(f'{B}/out/part_{c}.json'); ties[c] = d['ties']
    for l, v in d['counts'].items(): new[f'{c}|{l}'] = v
w = csv.writer(open(O + '/R059-R061-old-and-new.csv', 'w', newline='')); w.writerow('question,city,what,december_23,jan_2'.split(','))
tot = collections.defaultdict(lambda: [0, 0]); F = J(OLD)
for r in F:
    if r[1] not in (59, 60, 61): continue
    c = next(k for k, v in CN.items() if f' in {v} ' in r[2]); l = 'public housing' if 'public housing' in r[2] else 'assisted'; U = new[f'{c}|{l}']['places_of']
    f = 'with_an_open_class_C' if r[1] == 59 else 'with_an_open_violation' if r[1] == 60 else 'with_an_open_case' if 'case still open' in r[2] else 'with_a_record'
    now = new['nyc|public housing']['nycha_file']['places_of']['with_a_record_in_either_file'] if (c, l, f) == ('nyc', 'public housing', 'with_a_record') else U[f]
    w.writerow([f'R0{r[1]}', CN[c], f'{U["owners_unit"]} {f}'.replace('_', ' '), r[3], now]); tot[r[1]][0] += r[3]; tot[r[1]][1] += now
    if r[3] != now: print(r[1], CN[c], l, f, r[3], now)
print(dict(tot))
K = {c: collections.defaultdict(list) for c in ('nyc', 'chi', 'sf', 'phl')}
for r in R(A + '/raw/rows_nyc.csv'):
    if r['violationstatus'] == 'Open': K['nyc'][r['buildingid']].append((r['violationid'], r['inspectiondate'][:10], r['violationstatus'], 'class ' + r['class'], r['currentstatus']))
for r in R(A + '/raw/rows_chi.csv'):
    if r['violation_status'] == 'OPEN': K['chi'][r['address']].append((r['id'], r['violation_date'][:10], 'OPEN', r['violation_code'], r['violation_description']))
for r in R(A + '/raw/rows_phl.csv'):
    if r['violationstatus'] == 'OPEN': K['phl'][r['address'] + '|' + r['opa_account_num']].append((r['violationnumber'], r['violationdate'][:10], 'OPEN', r['violationcode'], r['violationcodetitle']))
sf = {}
for r in R(A + '/raw/rows_sf.csv'):
    if r['status'] == 'active': sf[r['primary_key']] = (r['street_number'] + ' ' + m.st(r['street_name'] + ' ' + r['street_suffix']) + '|' + r['block'] + '/' + r['lot'], (r['primary_key'], r['date_filed'][:10], 'active', '', r['nov_category_description']))
for k, v in sf.values(): K['sf'][k].append(v)
out = csv.writer(open(O + '/R059-R060-open-violations.csv', 'w', newline='')); out.writerow('city,hud_property_id,name,address,owner_name_in_hud_file,city_record_id,date,city_status,city_class_or_code,city_words,how_tied'.split(',')); n = collections.Counter(); props = collections.defaultdict(set)
on = next((k for k in next(iter(P.values())) if 'owner' in k and 'organization_name' in k), None)
for c in K:
    for t in ties[c]['assisted']['ties']:
        p = P.get(t['hud_id'], {})
        for k in t['two_detail']:
            for v in K[c][k]: out.writerow([CN[c], t['hud_id'], p.get('property_name_text', '').strip(), t['hud_address'], (p.get(on) or '').strip(), *v, 'address and map location match, not an official ID']); n[c] += 1; props[c].add(t['hud_id'])
for c in K: print(CN[c], 'listed', n[c], 'counted', new[f'{c}|assisted']['two_detail']['open_violations'], 'properties', len(props[c]), new[f'{c}|assisted']['places_of']['with_an_open_violation'])
