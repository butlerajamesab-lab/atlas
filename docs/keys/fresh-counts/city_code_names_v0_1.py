"""Every city record behind R059 to R061, with the HUD name it is tied to. Uses the ties the two counts already agreed on and makes no new ones.
Args: first pull dir, second pull dir, HUD props csv, public housing score csv, development names json, city-code scripts dir, output dir."""
import csv, sys, os, re, json, collections, io, contextlib
A, B, PROPS, PHS, DEV, S, O = sys.argv[1:8]; os.makedirs(O, exist_ok=True); csv.field_size_limit(10**9); os.environ['CV_DIR'] = A
CN = {'nyc': 'New York City', 'chi': 'Chicago', 'sf': 'San Francisco', 'phl': 'Philadelphia', 'bos': 'Boston', 'cin': 'Cincinnati', 'aus': 'Austin', 'cle': 'Cleveland', 'pit': 'Pittsburgh', 'det': 'Detroit', 'lou': 'Louisville', 'stl': 'St. Louis', 'col': 'Columbus', 'ind': 'Indianapolis'}
g = {'__file__': S + '/final_rows.py', '__name__': 'fr'}; src = open(S + '/final_rows.py').read(); cut = src.index("J=lambda o:json.dumps")
with contextlib.redirect_stdout(io.StringIO()): exec(compile(src[:cut], 'final_rows.py', 'exec'), g)
rd = lambda f: list(csv.DictReader(open(f, encoding='utf-8-sig', errors='replace', newline='')))
P = {r['property_id']: r for r in rd(PROPS)}; N = {r['DEVELOPMENT_ID']: (r['DEVELOPMENT_NAME'], r['PHA_NAME']) for r in rd(PHS)}
for r in json.load(open(DEV)):
    c = r['DEVELOPMENT_CODE']; n = ((r.get('PROJECT_NAME') or '').strip(), (r.get('FORMAL_PARTICIPANT_NAME') or '').strip()); N[c] = tuple(a or b for a, b in zip(n, N.get(c, ('', ''))))
on = 'owner_organization_name'; SKIP = {'latitude', 'longitude', 'location', 'opa_owner', 'place', 'record_id', 'rows_in_the_city_file'}
DATE = ('violationdate', 'inspectiondate', 'violation_date', 'date_filed', 'status_dttm', 'entered_date', 'opened_date', 'violation_case_date', 'insp_dt', 'FILE_DATE', 'B1_FILE_DD', 'ticket_issued_date', 'first_investigation_date', 'G6A_G6_COMPL_DD', 'CreatedDate', 'opendate')
STAT = ('violationstatus', 'violation_status', 'status', 'data_status_display', 'registration_status', 'ACTIVE_VIOLATION', 'B1_APPL_STATUS', 'disposition', 'G6A_G6_STATUS', 'CurrentResult', 'casestatus')
UNIT = lambda v: re.sub(r'(?i)[ ,]*(\b(apt|unit|ste|suite|bldg|rm|room)\b\.?|#)\s*#?[\w-]*', '', v)  # apartment and unit numbers are not carried
ADR = ('address', 'registered_address', 'full_address')
pick = lambda r, K: next((r[k] for k in K if r.get(k)), '')
def export(c, ties, get, keyname):
    f = open(f'{O}/{c}-records.csv', 'w', newline='', encoding='utf-8'); w = csv.writer(f); tot = {}
    w.writerow('city,program,hud_number,name,owner_or_housing_authority,hud_address,city_address_key,metres_apart,city_record_id,date,city_status_as_printed,everything_else_the_city_prints,how_tied'.split(','))
    for l in ('assisted', 'public housing'):
        ids, own, blank = set(), set(), 0
        for e in ties[l]['ties']:
            for k in dict.fromkeys(e['two_detail'] + e.get('nycha_two_detail', [])):
                for d in ([e['unit']] if l == 'assisted' else e['development_codes']):
                    nm, ow = (P.get(d, {}).get('property_name_text', '').strip(), P.get(d, {}).get(on, '').strip()) if l == 'assisted' else N.get(d, ('', ''))
                    for ds, rid, r in get(k, k in e['two_detail'], k in e.get('nycha_two_detail', [])):
                        w.writerow([CN[c], 'HUD-assisted' if l == 'assisted' else 'public housing', d, nm, ow, e['hud_address'].strip(), UNIT(k), e['metres'].get(k, ''), rid, pick(r, DATE)[:10], pick(r, STAT), '; '.join(f'{a}: {UNIT(b) if a in ADR else b}' for a, b in r.items() if b and a not in SKIP), 'same address and map points within 250 metres; not an official number'])
                        ids.add((ds, rid)); own.add(d); blank += not nm
        tot[l] = (len(own), len(ids), blank)
    return tot
new = json.load(open(A + '/city_code_rows_recount.json'))['counts']
for c in ('nyc', 'chi', 'sf', 'phl', 'bos', 'cin', 'aus'):
    ix = collections.defaultdict(list); nx = collections.defaultdict(list)
    for ds, k, rid, _, r in g['L'][c]: ix[k].append((ds, rid, r))
    for ds, k, rid, _, r in (g['nycha'] if c == 'nyc' else []): nx[k].append((ds, rid, r))
    t = export(c, g['T'][c], lambda k, a, b: (ix[k] if a else []) + (nx[k] if b else []), None)
    for l in t:
        n = new[f'{c}|{l}']; want = (n.get('nycha_file', {}).get('places_of', {}).get('with_a_record_in_either_file') or n['places_of']['with_a_record'], n['two_detail']['records']); print(c, l, 'listed (owners, records, rows with no name)', t[l], 'counted', want, {k: v.get('records') for k, v in n.get('nycha_file', {}).items() if isinstance(v, dict) and 'records' in v})
for c in ('cle', 'pit', 'det', 'lou', 'stl', 'col', 'ind'):
    d = json.load(open(f'{B}/out/part_{c}.json')); ix = collections.defaultdict(list)
    for r in rd(f'{B}/out/raw/rows_{c}.csv'): ix[r['place']].append(('', (r['place'], r['record_id']), r))
    t = export(c, d['ties'], lambda k, a, b: [(x, y[1], z) for x, y, z in ix[k]], None)
    for l in t: n = d['counts'][l]; print(c, l, 'listed', t[l], 'counted', (n['places_of']['with_a_record'], n['two_detail']['records']))
