"""Second recount of the records, sharing no code with final8.py or match.py: own address reader (second8.py's), great-circle distance, own reading of each city's columns.
Usage (from the pull folder): second_rows8.py <city> <part_<city>.json>. For every HUD address the first recount tied, it collects the distinct city records at the same
address from the whole raw file and compares records, violations and open counts, list by list. It also lists ties it finds that the first did not, and the reverse."""
import collections, csv, importlib.util, json, os, re, sys, math
csv.field_size_limit(10 ** 9); k, PART = sys.argv[1:3]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'second8.py'), encoding='utf-8').read().split("G=json.load")[0]
exec(compile(src, 'second8 reader', 'exec'))
P = json.load(open(PART)); G = json.load(open('raw/hud_geo.json'))
def km(a, b, c, d):
    p = math.radians; h = math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2; return 12742 * math.asin(math.sqrt(h))
ID = dict(cle='V_PERMIT_ID', col='B1_ALT_ID', det='ticket_id', pit='casefile_number', lou='ObjectId', stl='InspectionID', ind='casenumber')[k]
BADSTL = re.compile(r'violation letter|notice to secure|major violations|minor violations|non-compliance|^abandoned$|condemn|^cfo', re.I)
def flag(r):   # (violation, open)
    if k == 'cle': return True, r['ACTIVE_VIOLATION'][:1] == 'Y'
    if k == 'col': return None, bool(re.fullmatch(r'Active|Court|PACE - Active', r['B1_APPL_STATUS']))
    if k == 'det': return bool(re.match(r'Responsible(?!.*Dismissal)', r['disposition'])), None
    if k == 'pit': return r['investigation_outcome'] == 'Violation Found', r['status'].startswith('In ')
    if k == 'lou': return bool(r['GUIDE_ITEM_STATUS'].strip()) and r['GUIDE_ITEM_STATUS'] != 'No Entry', None
    if k == 'stl': return bool(BADSTL.search(r['CurrentResult'])), None
    return r['casetype'].split('/')[1] == 'Violation' and r['casestatus'] not in ('Void', 'Closed, No Violation'), None
want = collections.defaultdict(list)
for lay, n in (('MULTIFAMILY_PROPERTIES_ASSISTED', 'assisted'), ('Public_Housing_Buildings', 'public housing')):
    for r in G[f'{k}|{lay}']:
        x = norm(r['STD_ADDR'] or ''); u = str(r['PROPERTY_ID']) if n == 'assisted' else (r['STD_ADDR'] or '').strip() + (r['STD_ZIP5'] or '')[:5]
        if x: want[x[0], x[2], x[3]].append((n, u, (r['STD_ZIP5'] or '')[:5], r['LAT'], r['LON']))
at = collections.defaultdict(dict); near = collections.defaultdict(bool)
for r in csv.DictReader(open(f'raw/{k}.csv', encoding='utf-8')):
    a, z, lo, la = A(k, r); x = norm(a)
    for n, u, hz, hla, hlo in want.get((x[0], x[2], x[3]), ()) if x else ():
        if z and z != hz: continue
        v, o = flag(r); p = at[n, u].get(r[ID], (False, False)); at[n, u][r[ID]] = (v if v is None else p[0] or v, p[1] or bool(o))
        if lo and la and hla and float(la) and km(hla, hlo, float(la), float(lo)) <= .25: near[n, u] = True
bad = 0
for n in ('assisted', 'public housing'):
    T = P['ties'][n]['ties']; c = P['counts'][n]
    for name, field in (('two_detail', 'two_detail'), ('address_only', 'address_only')):
        U = [e['unit'] for e in T if e[field]]; miss = [u for u in U if (n, u) not in at]
        R = {i: v for u in U for i, v in at.get((n, u), {}).items()}
        mine = (len(R), sum(bool(v) for v, _ in R.values()), sum(o and v is not False for v, o in R.values()))
        y = c[name]; theirs = (y['records'], y['violations'], y.get('open_violations', y.get('open_cases', 0)))
        ok = mine[0] == theirs[0] and (theirs[1] == 'not known' or mine[1] == theirs[1]) and mine[2] == theirs[2]
        bad += not ok and not miss
        print(k, n, name, 'second', mine, 'first', theirs, 'SAME' if ok else 'DIFFERS', f'| ties the second reader does not attempt: {len(miss)}' if miss else '')
    two = {e['unit'] for e in T if e['two_detail']}
    print('   ', n, 'near in both', len({u for u in two if near[n, u]}), 'of', len(two))
sys.exit(bad > 0)
