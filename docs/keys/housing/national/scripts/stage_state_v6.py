#!/usr/bin/env python3
"""Stage one state's pinned inputs for the version that key v0.11 names (city code layer, city code key v0.8; Ohio and Pennsylvania sixth, Michigan, Indiana, Kentucky and Missouri fifth): the fourth version's staged
inputs, unchanged, plus the city record files at tied places, HUD's own map layer for the tied addresses, the tie list cut to the
state, and the cities' own descriptions of their files. city_ties_<st>.json in the manifest switches the layer on.

Usage: python3 -I stage_state_v6.py <ST> <v4_inputs_dir> <out_inputs_dir> <city pull folder (CV_DIR)> <city code key v0.8.json>
Stops unless the pull folder is the one the key was counted from: its rows recount must have the sha256 the key names, and every
raw file the sha256 that recount names. Los Angeles and Austin files hold the whole city; they are cut here to the lines at tied places.
"""
import csv, hashlib, importlib.util, json, os, shutil, sys

ST, V4, OUT, CV, KEY = sys.argv[1].upper(), *sys.argv[2:6]
HERE = os.path.dirname(os.path.abspath(__file__))
def load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
sys.path.insert(0, os.path.join(HERE, '../../../../../export-format/tools'))
CITY = load('housing_city_code', os.path.join(HERE, '../../../../../export-format/tools/housing_city_code.py'))
os.environ['CV_DIR'] = CV
MT = load('match', os.path.join(HERE, '../../city-code/match.py'))   # the matcher itself, to hold the builder module's own abbreviation list to it
assert CITY._SHORT == {a: b for a, b in {**MT.OR, **MT.SF, **MT.D}.items() if a != b} and CITY._UNIT == set(MT.UN), 'the builder module and the matcher abbreviate streets differently'

sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
st, cs, day = ST.lower(), CITY.cities_of(ST), '2026-12-23'
if not cs:
    raise SystemExit(f'{ST} has no city in this layer')
K, RC = json.load(open(KEY, encoding='utf-8')), os.path.join(CV, 'city_code_rows_recount.json')
assert sha(RC) == K['inputs']['rows_recount']['sha256'], 'not the pull the key was counted from'
R = json.load(open(RC, encoding='utf-8'))
assert sha(os.path.join(CV, 'city_ties.json')) == R['ties_sha256'] and R['pulled'] == day
raw = lambda f: os.path.join(CV, 'raw', f)
def rows(f):
    assert sha(raw(f)) == R['inputs'][f], f + ' is not the file the key was counted from'
    return csv.DictReader(open(raw(f), encoding='utf-8', newline=''))

T = {c: t for c, t in json.load(open(os.path.join(CV, 'city_ties.json'), encoding='utf-8')).items() if c in cs}
tied = lambda c, *lists: {k for l in T[c].values() for e in l['ties'] for f in lists for k in e.get(f, [])}
m = json.load(open(os.path.join(V4, 'manifest-inputs.json'), encoding='utf-8'))
assert m['folder'].endswith('national-2026-12-v4/' + st) and not any(f.startswith('city_') for f in m['files'])
if os.path.exists(OUT):
    raise SystemExit(f'{OUT} exists')
shutil.copytree(V4, OUT, symlinks=True)
added = {}
def put(name, source, what, body=None, copy=None):
    p = os.path.join(OUT, name)
    if copy:
        shutil.copyfile(copy, p)
    else:
        with open(p, 'w', encoding='utf-8', newline='') as f:
            f.write(body)
    added[name] = {'bytes': os.path.getsize(p), 'retrieved': day, 'sha256': sha(p), 'source': source, 'what': what}
def cut(name, src_rows, keep, source, what):
    src_rows = [r for r in src_rows if keep(r)]
    p = os.path.join(OUT, name)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(src_rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(src_rows)
    added[name] = {'bytes': os.path.getsize(p), 'retrieved': day, 'sha256': sha(p), 'source': source, 'what': what}

SAME = {'nyc': ('rows_nyc.csv', 'data.cityofnewyork.us'), 'nycha': ('rows_nycha_rows.csv', 'data.cityofnewyork.us'), 'chi': ('rows_chi.csv', 'data.cityofchicago.org'),
        'sf': ('rows_sf.csv', 'data.sf.gov'), 'bos': ('rows_bos.csv', None), 'phl': ('rows_phl.csv', None), 'cin': ('rows_cin.csv', 'data.cincinnati-oh.gov'),
        **{c: (f'rows_{c}.csv', None) for c in ('cle', 'col', 'pit', 'det', 'ind', 'lou', 'stl')}}
WHERE = {c['city']: c['source'] for c in json.load(open(os.path.join(HERE, '../../city-code/second-group/US_HOUSING_CITY_CODE_KEY_v0.8-draft.json'), encoding='utf-8'))['cities']}
NEWW = 'one line per city record at the places tied to a HUD address, made by final8.py from the whole file (sha256 {}); no address text, unit, owner, inspector or notes'
WHOLE = 'every record at the city places tied to a HUD address, with the columns this layer reads (no apartment, no inspector or complainant words)'
D = json.load(open(raw('city_file_descriptions.json'), encoding='utf-8'))
for c in cs:
    near = tied(c, 'two_detail', 'address_only')
    for k, f, _, ds in CITY.CITIES[c]['files']:
        nm = CITY.CITIES[c]['name'] + ', ' + (D[ds]['name'] if ds in D else 'L&I violations')
        if k in SAME:
            src, host = SAME[k]
            rows(src)
            put(f, 'cut from ' + WHERE[CITY.CITIES[c]['name']], f"{nm} ({ds}): {NEWW.format(R['whole_files'][c]['sha256'])}", copy=raw(src)) if c in R['whole_files'] else \
              put(f, f'https://{host}/resource/{ds}.csv' if host else 'https://data.boston.gov/api/3/action/datastore_search?resource_id=' + ds if k == 'bos' else
                'https://phl.carto.com/api/v2/sql (table violations, OpenDataPhilly)', f'{nm} ({ds}): {WHOLE}', copy=raw(src))
        elif k in ('ladbs_open', 'ladbs_closed', 'lahd'):
            src = {'ladbs_open': 'la_open.csv', 'ladbs_closed': 'la_closed.csv', 'lahd': 'la_lahd.csv'}[k]
            cut(f, rows(src), lambda r: ('LAHD:' + r['address'] if k == 'lahd' else CITY.la_key(r)) in near, f'cut from https://data.lacity.org/resource/{ds}.csv (whole file sha256 {R["inputs"][src]})', f'{nm} ({ds}): {WHOLE}')
        else:
            more = {}
            for r in rows('rows_aus_more.csv' if k == 'aus_cases' else 'rows_aus_rop_more.csv'):
                more[(r['case_id'],) if k == 'aus_cases' else (r['violation_case_number'], r['registered_address'])] = r
            src = k + '.csv'
            def joined():
                for r in rows(src):
                    pk = 'CASES:' + r['address'] + '|' + r['parcelid'] if k == 'aus_cases' else 'ROP:' + r['registered_address']
                    if pk in near:
                        x = more[(r['case_id'],) if k == 'aus_cases' else (r['violation_case_number'], r['registered_address'])]
                        yield {**r, **{n: x[n] for n in (('closed_date',) if k == 'aus_cases' else ()) + ('latitude', 'longitude')}}
            cut(f, joined(), lambda r: True, f'cut from https://data.austintexas.gov/resource/{ds}.csv, read in two parts joined by the case number (sha256 {R["inputs"][src]} and '
                f'{R["inputs"]["rows_aus_more.csv" if k == "aus_cases" else "rows_aus_rop_more.csv"]})', f'{nm} ({ds}): {WHOLE}')
J = lambda o: json.dumps(o, indent=1, sort_keys=True, ensure_ascii=False) + '\n'
assert sha(raw('hud_geo.json')) == R['inputs']['hud_geo.json']
G = json.load(open(raw('hud_geo.json'), encoding='utf-8'))
hud = {}
for c in cs:
    for l, lay in (('assisted', 'MULTIFAMILY_PROPERTIES_ASSISTED'), ('public housing', 'Public_Housing_Buildings')):
        want, out = {e['unit'] for e in T[c][l]['ties']}, []
        for r in G[f'{c}|{lay}']:
            u = str(r['PROPERTY_ID']) if l == 'assisted' else (r['STD_ADDR'] or '').strip() + CITY.z5(r['STD_ZIP5'])
            if u in want:
                out.append({'unit': u, **{k: (v.strip() if isinstance(v, str) else v) for k, v in r.items()}})
        assert {r['unit'] for r in out} == want
        hud[f'{c}|{l}'] = out
put(f'hud_map_layer_{st}.json', 'https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/ (HUD: Multifamily Properties - Assisted; Public Housing Buildings)',
    "HUD's own map layers, the lines of the addresses tied to a city record: HUD's number, address and map point", J(hud))
put(CITY.ties_file(st), 'housing lane, atlas docs/keys/housing/city-code/ (match.py, final_rows.py), from the city and HUD files listed here',
    f'Every HUD address looked up in {" and ".join(CITY.CITIES[c]["name"] for c in cs)}: how many, how each came out, and the city places at the same address', J(T))
ds_ = {ds for c in cs for *_, ds in CITY.CITIES[c]['files']}
put(f'city_file_descriptions_{st}.json', "the dataset pages of the cities' open data sites (their public metadata)", "What each city says about its own file and columns", J({k: v for k, v in D.items() if k in ds_}))
VER = {'OH': ('v6', 'Sixth'), 'PA': ('v6', 'Sixth')}.get(ST, ('v5', 'Fifth'))
m['folder'] = f'housing-lane/national-2026-12-{VER[0]}/{st}'
m['note'] = m['note'].replace('slice v4', f'slice {VER[0]}') + f' {VER[1]} version: {len(added)} files added for city code records, read {day}; every other file is unchanged.'
m['files'].update(added)
json.dump(m, open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(os.path.join(OUT, 'manifest-inputs.json'), 'a').write('\n')
print(json.dumps({'state': ST, 'files': len(m['files']), 'added': {k: v['bytes'] for k, v in added.items()}}))
