"""Second recount for the city code layer, written apart from match.py, final.py and the builder: it imports none of them. It reads only the saved raw files, parses
addresses into (number, suffix, direction, street words) with its own parser, goes from the city's places to HUD's addresses through a plain dictionary of
(number, street, suffix), measures distance on the sphere, and compares every count with the key. Usage: python3 -I second_recount.py <raw dir> <key.json> <out.json>"""
import collections, csv, json, math, re, sys
csv.field_size_limit(10 ** 9)
RAW, KEY, OUTF = sys.argv[1:4]
FULL = {'ST': 'STREET SAINT', 'AVE': 'AVENUE AV', 'BLVD': 'BOULEVARD', 'RD': 'ROAD', 'DR': 'DRIVE', 'PL': 'PLACE', 'CT': 'COURT', 'LN': 'LANE', 'PKWY': 'PARKWAY PKY PWKY', 'TER': 'TERRACE TERR',
        'CIR': 'CIRCLE', 'SQ': 'SQUARE', 'HWY': 'HIGHWAY HW', 'PLZ': 'PLAZA', 'EXPY': 'EXPRESSWAY', 'TRL': 'TRAIL', 'ALY': 'ALLEY', 'HTS': 'HEIGHTS', 'EXT': 'EXTENSION', 'TPKE': 'TURNPIKE', 'CV': 'COVE',
        'PT': 'POINT', 'XING': 'CROSSING', 'FT': 'FORT', 'MT': 'MOUNT', 'N': 'NORTH', 'S': 'SOUTH', 'E': 'EAST', 'W': 'WEST', 'NE': 'NORTHEAST', 'NW': 'NORTHWEST', 'SE': 'SOUTHEAST', 'SW': 'SOUTHWEST'}
SHORT = {long: s for s, ls in FULL.items() for long in ls.split()}
SHORT.update(zip('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH'.split(), map(str, range(1, 11))))
UNIT = re.compile(r'(?:^|\s)(?:APT|UNIT|STE|SUITE|BLDG|FL|RM|OFC|OFFICE|LOWR|UPPR|LBBY|#\S*)(?:\s.*)?$')


def street(text):
    t = ' '.join(re.sub(r'[^A-Z0-9#/]+', ' ', text.upper().replace('.', '').replace("'", '').replace('’', '')).split())
    out = []
    for w in UNIT.sub('', t).split():
        w = SHORT.get(w, w)
        d = re.match(r'0*([0-9]+)(?:ST|ND|RD|TH)?$', w)
        out.append(d.group(1) if d else w)
    return tuple(out)


def house(text):
    m = re.match(r'\s*0*([0-9]+)\s*([A-Z]|1/2)?\s*$', (text or '').upper())
    return (int(m.group(1)), m.group(2) or '') if m else None


def line(text):
    """'10-20A N MAIN ST' -> (10, 20 or None, 'A', street words)"""
    t = ' '.join(text.upper().split())
    m = re.match(r'([0-9]+)(?: ?- ?([0-9]+))?([A-Z]| 1/2)? (.+)$', t)
    return (int(m.group(1)), int(m.group(2)) if m.group(2) else None, (m.group(3) or '').strip(), street(m.group(4))) if m else None


def zip5(v):
    m = re.match(r'\s*([0-9]{5})', str(v or ''))
    return m.group(1) if m else ''


def read(name):
    with open(f'{RAW}/{name}.csv', encoding='utf-8', errors='replace', newline='') as f:
        yield from csv.DictReader(f)


# ── the cities' places: {city: {place: [(low, high or None, suffix, street, zip)]}} and their records ─────────────────────
places = collections.defaultdict(lambda: collections.defaultdict(set))
recs = collections.defaultdict(lambda: collections.defaultdict(dict))   # (city, file) -> place -> {record id: (kind, open?, class)}
pts = collections.defaultdict(lambda: collections.defaultdict(list))


def place(c, key, lo, hi, sfx, st, z):
    if st and lo is not None:
        places[c][key].add((lo, hi if hi is not None and lo < hi < lo + 400 else None, sfx, st, z))


def point(c, key, la, lo):
    if la and lo and float(la) != 0:
        pts[c][key].append((float(la), float(lo)))


for r in read('nyc_buildings'):
    st, z = street(r['streetname']), zip5(r['zip'])
    one = house(r['housenumber'].replace('-', ''))
    lo, hi = house(r['lowhousenumber'].replace('-', '')), house(r['highhousenumber'].replace('-', ''))
    if one:
        place('nyc', r['buildingid'], one[0], None, one[1], st, z)
    if lo and hi and not lo[1] and not hi[1] and hi[0] > lo[0]:
        if hi[0] - lo[0] < 400:
            place('nyc', r['buildingid'], lo[0], hi[0], '', st, z)
        else:
            place('nyc', r['buildingid'], lo[0], None, '', st, z)
for r in read('rows_nyc'):
    recs['nyc', 'main'][r['buildingid']][r['violationid']] = ('violation', r['violationstatus'] == 'Open', r['class'])
    point('nyc', r['buildingid'], r['latitude'], r['longitude'])
for r in read('rows_nycha_rows'):
    recs['nyc', 'nycha'][r['bldg_id']][r['viol_seq_no']] = ('violation the city marks as issued in error' if r['issued_in_err'] == 'Y' else 'violation', False, r['hzrd_clas'])
    point('nycha', r['bldg_id'], r['latitude'], r['longitude'])
for r in read('chi'):
    a = line(r['address'])
    if a:
        place('chi', r['address'], *a, '')
for r in read('rows_chi'):
    recs['chi', 'main'][r['address']][r['id']] = ('inspection where the inspector could not get in' if r['violation_status'] == 'NO ENTRY' else 'violation', r['violation_status'] == 'OPEN', '')
    point('chi', r['address'], r['latitude'], r['longitude'])
n = 0
for f in ('la_open', 'la_closed'):
    for r in read(f):
        n += 1
        st, h, z = street(f"{r['predir']} {r['stname']} {r['suffix']} {r['postdir']}"), house(r['stno']), zip5(r['zip'])
        k = ('B', r['stno'], r['stsub'], st, z)
        if h:
            place('la', k, h[0], None, r['stsub'] or h[1], st, z)
        recs['la', 'main'][k][n] = ('building and safety case', False, '')
for r in read('la_lahd'):
    n += 1
    a = line(r['address'].split(',')[0])
    if a:
        place('la', ('H', r['address']), *a, zip5(r['address'].split()[-1]))
    recs['la', 'main'][('H', r['address'])][n] = ('violation type listed on a housing department case', False, '')
sfkey = lambda r: (r['street_number'], street(r['street_name'] + ' ' + r['street_suffix']), r['block'], r['lot'])
for r in read('sf'):
    h = house(r['street_number'])
    if h:
        place('sf', sfkey(r), h[0], None, h[1], sfkey(r)[1], zip5(r['zipcode']))
for r in read('rows_sf'):
    recs['sf', 'main'][sfkey(r)][r['primary_key']] = ('item in a notice of violation', r['status'] == 'active', '')
    g = sorted((float(x) for x in re.findall(r'-?\d+\.\d+', r['location'] or '')), reverse=True)
    if len(g) == 2:
        point('sf', sfkey(r), *g)
for r in read('phl'):
    a = line(r['address'])
    if a:
        lo, hi, sx, st = a
        if hi is not None and hi < lo:
            hi = lo - lo % 100 + hi if hi < 100 and len(re.match(r'\s*\d+ ?- ?(\d+)', r['address']).group(1)) <= 2 else None
        place('phl', (r['address'], r['opa_account_num']), lo, hi, sx, st, zip5(r['zip']))
for r in read('rows_phl'):
    k = (r['address'], r['opa_account_num'])
    recs['phl', 'main'][k][r['violationnumber']] = ('violation with the city status ERROR' if r['violationstatus'] == 'ERROR' else 'violation', r['violationstatus'] == 'OPEN', '')
    point('phl', k, r['latitude'], r['longitude'])
for r in read('aus_cases'):
    a = line(r['address'])
    if a:
        place('aus', ('C', r['address'], r['parcelid']), *a, zip5(r['zip_code']))
    recs['aus', 'main'][('C', r['address'], r['parcelid'])][r['case_id']] = ('complaint case', False, '')
for r in read('aus_rop'):
    a = line(r['registered_address'])
    if a:
        place('aus', ('R', r['registered_address']), *a, zip5(r['zip_code']))
    recs['aus', 'main'][('R', r['registered_address'])][r['rop_registration_number'] + '/' + r['violation_case_number']] = ('repeat offender violation case', False, '')
by_case = {i: k for k, v in recs['aus', 'main'].items() for i in v if k[0] == 'C'}
for r in read('rows_aus_more'):
    if r['case_id'] in by_case:
        point('aus', by_case[r['case_id']], r['latitude'], r['longitude'])
for r in read('rows_aus_rop_more'):
    point('aus', ('R', r['registered_address']), r['latitude'], r['longitude'])
for r in read('cin'):
    a = line(r['full_address'])
    if a and '(' not in r['comp_type_desc']:
        place('cin', r['full_address'], *a, '')
CIN = {'Closed - No Violation': 'case the city closed with no violation', 'Closed - No Violations Found': 'case the city closed with no violation', 'Duplicate Case': 'case the city calls a duplicate',
       'Closed - Duplicate Complaint': 'case the city calls a duplicate', 'Case Voided': 'case the city voided'}
for r in read('rows_cin'):
    recs['cin', 'main'][r['full_address']][r['number_key']] = (CIN.get(r['data_status_display'].strip(), 'code enforcement case'), False, '')
    point('cin', r['full_address'], r['latitude'], r['longitude'])
for r in json.load(open(f'{RAW}/bos.json'))['result']['records']:
    st = street(f"{r['violation_street'] or ''} {r['violation_suffix'] or ''}")
    k = (r['violation_stno'] or '', st, r['sam_id'] or '')
    h, hh = house(re.sub(r'\s*-.*', '', r['violation_stno'] or '')), house(r['violation_sthigh'])
    if h:
        place('bos', k, h[0], hh[0] if hh and not hh[1] else None, h[1], st, zip5(r['violation_zip']))
for r in read('rows_bos'):
    k = (r['violation_stno'], street(f"{r['violation_street']} {r['violation_suffix']}"), r['sam_id'])
    recs['bos', 'main'][k][r['case_no'] + '/' + r['code']] = ('violation', False, '')
    point('bos', k, r['latitude'], r['longitude'])

# ── every number a city place covers, as a plain dictionary ───────────────────────────────────────────────────────────
exact, starts, inside = (collections.defaultdict(lambda: collections.defaultdict(set)) for _ in range(3))
for c, ps in places.items():
    for k, es in ps.items():
        for lo, hi, sx, st, z in es:
            if hi is None:
                exact[c][lo, sx, st].add((k, z))
            else:
                starts[c][lo, sx, st].add((k, z))
                for h in range(lo, hi + 1, 2):
                    inside[c][h, sx, st].add((k, z))


def tie(c, h, sx, st, z):
    ok = lambda s: {k for k, pz in s if pz in ('', z)}
    e = ok(exact[c][h, sx, st])
    if e:
        return e | ok(starts[c][h, sx, st])
    i = ok(inside[c][h, sx, st])
    if i:
        return i
    if st[0] in ('N', 'S', 'E', 'W'):
        return set()
    fit = {d: (ok(exact[c][h, sx, (d,) + st]), ok(inside[c][h, sx, (d,) + st])) for d in 'NSEW'}
    fit = {d: v for d, v in fit.items() if v[0] or v[1]}
    return next(iter(fit.values()))[0] if len(fit) == 1 else set()


def metres(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    x = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(x))


mid = {c: {k: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)) for k, v in d.items()} for c, d in pts.items()}
TOWN = {'chi': 'CHICAGO', 'sf': 'SAN FRANCISCO', 'phl': 'PHILADELPHIA', 'aus': 'AUSTIN', 'cin': 'CINCINNATI'}
STATE = {'nyc': 'NY', 'chi': 'IL', 'la': 'CA', 'sf': 'CA', 'bos': 'MA', 'phl': 'PA', 'aus': 'TX', 'cin': 'OH'}
OPENS = ('nyc', 'chi', 'phl', 'sf')
COUNTED = ('violation', 'item in a notice of violation', 'repeat offender violation case')
geo, july = json.load(open(f'{RAW}/hud_geo.json')), {r['id'] for r in read('hud_mf')}
key = json.load(open(KEY))['expected']
bad, out, checks = [], {}, 0


def cmp(where, mine, theirs):
    global checks
    checks += 1
    if mine != theirs:
        bad.append(f'{where}: second recount {mine}, key {theirs}')


def count(c, file, ks):
    R = {(k, i): v for k in ks for i, v in recs[c, file].get(k, {}).items()}
    viol = [v for v in R.values() if v[0] in COUNTED]
    return dict(records=len(R), violations=len(viol), by_kind=dict(collections.Counter(v[0] for v in R.values())), open_violations=sum(v[1] for v in viol),
                classes=dict(collections.Counter(v[2] for v in viol)), open_classes=dict(collections.Counter(v[2] for v in viol if v[1])))


for c, stt in STATE.items():
    for layer, name in (('MULTIFAMILY_PROPERTIES_ASSISTED', 'assisted'), ('Public_Housing_Buildings', 'public housing')):
        K = key[stt][c][name]
        zips = {z for es in places[c].values() for *_, z in es if z}
        units = {}
        devs = collections.defaultdict(set)
        for r in geo[f'{c}|{layer}']:
            z, town, adr = zip5(r['STD_ZIP5']), (r['STD_CITY'] or '').strip().upper(), (r['STD_ADDR'] or '').strip()
            if name == 'assisted' and str(r['PROPERTY_ID']) not in july or c in TOWN and town != TOWN[c] or c in ('la', 'bos') and z not in zips:
                continue
            u = str(r['PROPERTY_ID']) if name == 'assisted' else (adr, z)
            devs[u].add(u if name == 'assisted' else r['DEVELOPMENT_CODE'])
            units.setdefault(u, (adr, z, (r['LAT'], r['LON'])))
        if name != 'assisted':   # a development is named by every building row at the address, inside the city or not
            for r in geo[f'{c}|{layer}']:
                u = ((r['STD_ADDR'] or '').strip(), zip5(r['STD_ZIP5']))
                if u in units:
                    devs[u].add(r['DEVELOPMENT_CODE'])
        cmp(f'{c} {name} tested', len(units), K['tested'])
        for file in ('main', 'nycha') if c == 'nyc' and name != 'assisted' else ('main',):
            KK = K if file == 'main' else K['nycha_file']
            near, far, hud_near, hud_far = set(), set(), {}, {}
            for u, (adr, z, xy) in units.items():
                if c == 'nyc':
                    adr = re.sub(r'^(\d+)-(\d\d[A-Za-z]?) ', r'\1\2 ', ' '.join(adr.split()))
                a = line(adr)
                if not a:
                    continue
                ks = [k for k in tie(c, a[0], a[2], a[3], z) if recs[c, file].get(k)]
                pt = mid.get('nycha' if file == 'nycha' else c, {})
                two = {k for k in ks if k in pt and xy[0] and metres(xy, pt[k]) <= 250}
                near |= two
                far |= set(ks) - two
                if two:
                    hud_near[u] = two
                elif ks:
                    hud_far[u] = set(ks)
            T, A = count(c, file, near), count(c, file, far - near)
            for lab, got, exp in (('two details', T, KK['two_detail']), ('address only', A, KK['address_only'])):
                w = f'{c} {name} {file} {lab}'
                for f in ('records', 'violations', 'by_kind'):
                    cmp(f'{w} {f}', got[f], exp[f])
                if c in OPENS and file == 'main':
                    cmp(f'{w} open', got['open_violations'], exp['open_violations'])
                if c == 'nyc':
                    cmp(f'{w} classes', got['classes'], exp['violations_by_class'])
                    if file == 'main':
                        cmp(f'{w} open classes', got['open_classes'], exp['open_by_class'])
            cmp(f'{c} {name} {file} addresses at two details', len(hud_near), KK['units_two_details'])
            cmp(f'{c} {name} {file} addresses at address only', len(hud_far), KK['units_address_only'])
            own = lambda test: len({d for u, ks in hud_near.items() for d in devs[u] if any(test(v) for k in ks for v in recs[c, file][k].values())})
            P = KK['places_of']
            cmp(f'{c} {name} {file} with a record', own(lambda v: True), P['with_a_record'])
            if 'with_a_violation' in P:
                cmp(f'{c} {name} {file} with a violation', own(lambda v: v[0] in COUNTED), P['with_a_violation'])
            if 'with_an_open_violation' in P:
                cmp(f'{c} {name} {file} with an open violation', own(lambda v: v[1] and v[0] in COUNTED), P['with_an_open_violation'])
            if 'with_an_open_class_C' in P:
                cmp(f'{c} {name} {file} with an open class C', own(lambda v: v[1] and v[2] == 'C'), P['with_an_open_class_C'])
            out[f'{c}|{name}|{file}'] = dict(tested=len(units), two_details=len(hud_near), address_only=len(hud_far), at_two_details=T, at_address_only=A)
json.dump(dict(what='second recount, written apart from match.py, final.py and the builder', key_version=json.load(open(KEY))['key_version'], comparisons=checks, different=bad, counts=out), open(OUTF, 'w'), indent=1, sort_keys=True)
print(f'{checks} comparisons, {len(bad)} different')
print('\n'.join(bad[:60]))
