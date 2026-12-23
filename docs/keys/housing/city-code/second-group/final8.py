"""Row-level recount of one city of the second group. Usage (from the pull folder, with raw/ in it): final8.py <city> <out folder>
Writes <out>/raw/rows_<city>.csv (one line per city record at a tied place) and <out>/part_<city>.json (the ties and the counts for the key).

One record, one line: Columbus prints a case once for each parcel it touches, Indianapolis prints some cases twice, and Pittsburgh prints a case on many rows
(each inspection, violation and court step). Each is one record here, at each address it is printed for.
A city place is the address by match.py's own reading (number, direction, street, type, ZIP) WITHOUT its apartment or unit, so no unit number is saved.
Its map point is the mean of its records' points. Times the city's server keeps in milliseconds are written as the date in Eastern time, where all four such cities are."""
import collections, csv, datetime, importlib.util, json, math, os, re, sys, zoneinfo
HERE = os.path.dirname(os.path.abspath(__file__)); c, OUT = sys.argv[1:3]; csv.field_size_limit(10 ** 9)
sp = importlib.util.spec_from_file_location('m', os.path.join(HERE, '..', 'match.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
C = collections.Counter; ET = zoneinfo.ZoneInfo('America/New_York')
PLACE = {'cle': ('CLEVELAND', 'Cleveland city'), 'col': ('COLUMBUS', 'Columbus city'), 'det': ('DETROIT', 'Detroit city'), 'ind': ('INDIANAPOLIS', 'Indianapolis city (balance)'),
         'lou': ('LOUISVILLE', 'Louisville/Jefferson County metro govern'), 'pit': ('PITTSBURGH', 'Pittsburgh city'), 'stl': ('ST LOUIS', 'St. Louis city')}
def incity(r):
    p = re.sub(r'\s*\(part\)\s*$', '', (r['PLACE_NM2KX'] or '').strip())
    return p == PLACE[c][1] if p else re.sub(r'^SAINT ', 'ST ', (r['STD_CITY'] or '').strip().upper().replace('.', '')) == PLACE[c][0]
zp = lambda a: (re.findall(r'\b(\d{5})(?:-\d{0,4})?\s*$', a.strip()) or [''])[-1]
ms = lambda v: datetime.datetime.fromtimestamp(int(v) / 1000, ET).strftime('%Y-%m-%d') if v else ''
STL = {'Violation Letter', 'Notice to Secure', 'Certificate Denial Letter - Major Violations', 'Certificate Issued w/Minor Violations', 'Non-Compliance - Re-Send', 'Abandoned'}
def read(r):
    """(address, ZIP, lat, lon, record ID, columns kept)"""
    if c == 'cle': return r['ADDRESS'].split(',')[0], zp(r['ADDRESS']), r['LAT'], r['LON'], r['V_PERMIT_ID'], {**{k: r[k] for k in ('RECORD_STATUS', 'ACTIVE_VIOLATION', 'TYPE_OF_VIOLATION', 'PARCEL_NUMBER')}, 'FILE_DATE': ms(r['FILE_DATE']), 'ISSUE_DATE': ms(r['ISSUE_DATE'])}
    if c == 'col': return r['SITE_ADDRESS'], '', r['LAT'], r['LON'], r['B1_ALT_ID'], {**{k: r[k] for k in ('B1_PER_TYPE', 'B1_PER_SUB_TYPE', 'B1_PER_CATEGORY', 'B1_APPL_STATUS', 'INSP_LAST_RESULT')}, 'B1_FILE_DD': ms(r['B1_FILE_DD']), 'INSP_LAST_DATE': ms(r['INSP_LAST_DATE'])}
    if c == 'det': return ' '.join([r['street_number'], r['street_prefix'], r['street_name'], r['street_type']]) if r['street_type'].strip() else r['address'], m.z5(r['zip_code']), r['latitude'], r['longitude'], r['ticket_id'], {k: r[k] for k in ('ordinance_law', 'disposition', 'agency_name', 'ticket_issued_date', 'judgment_date', 'amt_judgment', 'payment_status', 'parcel_id')}
    if c == 'pit': return r['address'].split(',')[0], zp(r['address'].rstrip('- ')), r['latitude'], r['longitude'], r['casefile_number'], {k: r[k] for k in ('status', 'case_file_type', 'parcel_id')}
    if c == 'lou': return r['FullAddress'].split(',')[0], zp(r['FullAddress']), r['Latitude'], r['Longitude'], r['ObjectId'], {**{k: r[k] for k in ('B1_ALT_ID', 'G6A_G6_STATUS', 'OccupancyStatus', 'VIOLATION_CODE', 'GUIDE_ITEM_STATUS', 'PARCEL_ID')}, 'G6A_G6_COMPL_DD': ms(r['G6A_G6_COMPL_DD'])}
    if c == 'stl': return r['ProjectAddress'].split(',')[0], m.z5(r['ProjectZipCode']), r['LAT'], r['LON'], r['InspectionID'], {k: r[k] for k in ('InspectionType', 'CreatedDate', 'CurrentResult', 'CurrentResultDate')}
    return r['streetaddress'], m.z5(r['zip']), '', '', r['casenumber'], {**{k: r[k] for k in ('casetype', 'casestatus')}, 'opendate': ms(r['opendate'])}
def kind(x):
    if c == 'cle': return 'violation notice'
    if c == 'col': return 'code enforcement case'
    if c == 'det':
        d = x['disposition']
        return 'blight ticket with a finding of responsible' if d.startswith('Responsible') and 'Dismissal' not in d else 'blight ticket dismissed or found not responsible' if 'Dismissal' in d or d.startswith('Not responsible') else 'blight ticket with no decision shown'
    if c == 'pit': return 'case file with a violation found' if x['violation_found'] == 'yes' else 'case file with no violation-found outcome'
    if c == 'lou': return {'': 'site visit line with no violation listed', 'No Entry': 'site visit where the inspector could not get in'}.get(x['GUIDE_ITEM_STATUS'], 'violation line on a site visit')
    if c == 'stl':
        v = x['CurrentResult']
        return 'inspection with a violation result' if v in STL or 'ondemn' in v or v.startswith('CFO') else 'inspection with another result or none yet'
    if x['casetype'].startswith('Enforcement/Violation/'): return 'violation case the city voided or closed with no violation' if x['casestatus'] in ('Void', 'Closed, No Violation') else 'violation case'
    return 'investigation, citation or other case'
VIOL = {'violation notice', 'blight ticket with a finding of responsible', 'case file with a violation found', 'violation line on a site visit', 'inspection with a violation result', 'violation case'}
TITLE = {'cle': 'TYPE_OF_VIOLATION', 'col': 'B1_PER_TYPE', 'pit': 'case_file_type', 'stl': 'InspectionType', 'ind': 'casetype'}
isopen = {'cle': lambda x: x['ACTIVE_VIOLATION'] == 'Yes', 'pit': lambda x: x['status'] in ('In Violation', 'In Court'), 'col': lambda x: x['B1_APPL_STATUS'] in ('Active', 'Court', 'PACE - Active')}.get(c)

REC, KEYS, n = collections.defaultdict(dict), set(), 0
for r in csv.DictReader(open(f'raw/{c}.csv', encoding='utf-8')):
    n += 1; a, z, la, lo, i, keep = read(r); x, y, s = m.split(a)
    if not x: continue
    k = f"{int(x)}{'-' + y if y else ''} {s}|{z}"
    if k not in KEYS: KEYS.add(k); m.add(c, int(x), int(y) if y else None, s, z, k)
    e = REC[k].get(i)
    if e is None: e = REC[k][i] = dict(keep=keep, pts=[], rows=0, d=[], vf=False, clash=set())
    elif e['keep'] != keep:
        e['clash'] |= {q for q in keep if keep[q] != e['keep'][q]}
        if c == 'col' and keep['INSP_LAST_DATE'] > e['keep']['INSP_LAST_DATE']: e['keep'] = keep   # the case's latest inspection
    e['rows'] += 1
    if la and lo and abs(float(la)) > 1: e['pts'].append((float(la), float(lo)))
    if c == 'pit':
        e['vf'] |= r['investigation_outcome'] == 'Violation Found'
        if r['investigation_date']: e['d'].append(r['investigation_date'])
G = json.load(open('raw/hud_geo.json')); MF = {r['id'] for r in csv.DictReader(open('raw/hud_mf.csv'))}
mean = lambda P: tuple(sum(v) / len(P) for v in zip(*P))
pt = {}
def point(k):
    if k not in pt:
        P = [mean(e['pts']) for e in REC[k].values() if e['pts']]; pt[k] = mean(P) if P else None
    return pt[k]
dist = lambda h, p: math.hypot((h['LAT'] - p[0]) * 111320, (h['LON'] - p[1]) * 111320 * math.cos(math.radians(h['LAT'])))
T, CNT, need = {}, {}, set()
for lay, l in (('MULTIFAMILY_PROPERTIES_ASSISTED', 'assisted'), ('Public_Housing_Buildings', 'public housing')):
    W, seen, ties = C(), {}, []
    dev = collections.defaultdict(set)
    for r in G[f'{c}|{lay}']:
        pid, z, addr = str(r.get('PROPERTY_ID') or r.get('NATIONAL_BLDG_ID')), m.z5(r['STD_ZIP5']), (r['STD_ADDR'] or '').strip()
        if l != 'assisted': dev[addr + z].add(r['DEVELOPMENT_CODE'])
        if l == 'assisted' and pid not in MF: W['not in the July contracts file'] += 1; continue
        if not incity(r): W['outside city'] += 1; continue
        u = pid if l == 'assisted' else addr + z
        if u in seen: continue
        w, ks = m.find(c, addr, z); W[w] += 1; seen[u] = 1
        if ks:
            near = [k for k in ks if r['LAT'] and point(k) and dist(r, point(k)) <= 250]
            hd = m.held(c, addr, z, ks) if w.startswith('same address') and 'direction' not in w else []
            ties.append(dict(unit=u, hud_id=pid, hud_address=addr, how=w, two_detail=near, address_only=[k for k in ks if k not in near], held_ranges=len(hd), metres={k: round(dist(r, point(k))) for k in near}, held_places=hd))
    for e in ties:
        if l != 'assisted': e['development_codes'] = sorted(dev[e['unit']])
    held = {k for e in ties for k in e.pop('held_places')}
    ties.sort(key=lambda e: e['unit']); T[l] = dict(tested=len(seen), ways=dict(W), ties=ties)
    A = {k for e in ties for k in e['two_detail']}; B = {k for e in ties for k in e['address_only']} - A; need |= A | B
    for k in A | B:
        for e in REC[k].values():
            if c == 'pit': e['keep'].update(violation_found='yes' if e['vf'] else 'no', first_investigation_date=min(e['d'], default=''), last_investigation_date=max(e['d'], default=''))
    def tally(K):
        R = [e['keep'] for k in K for e in REC[k].values()]; v = [x for x in R if kind(x) in VIOL]
        o = dict(records=len(R), violations='not known' if c == 'col' else len(v), by_kind=dict(C(map(kind, R))))
        if c in TITLE: o['by_type'] = dict(C(x[TITLE[c]] for x in R))
        if c in ('cle', 'pit'): o['open_violations'] = sum(map(isopen, v)); o['open_by_type'] = dict(C(x[TITLE[c]] for x in v if isopen(x)))
        if c == 'col': o['open_cases'] = sum(map(isopen, R))
        return o
    own = lambda e: [e['unit']] if l == 'assisted' else e['development_codes']
    have = lambda f: len({d for e in ties if any(f(x['keep']) for k in e['two_detail'] for x in REC[k].values()) for d in own(e)})
    U = dict(owners_unit='HUD properties' if l == 'assisted' else 'public housing developments', with_a_record=len({d for e in ties if e['two_detail'] for d in own(e)}),
             with_a_violation='not known' if c == 'col' else have(lambda x: kind(x) in VIOL), address_only=len({d for e in ties if e['address_only'] and not e['two_detail'] for d in own(e)}))
    if c in ('cle', 'pit'): U['with_an_open_violation'] = have(lambda x: kind(x) in VIOL and isopen(x))
    if c == 'col': U['with_an_open_case'] = have(isopen)
    if c == 'cle': U['with_an_open_violation_other_than_elevator'] = have(lambda x: isopen(x) and x['TYPE_OF_VIOLATION'] != 'Elevator')
    CNT[l] = dict(tested=len(seen), how_each_was_tested=dict(W), held_ranges=dict(city_places=len(held), hud_units=sum(bool(e['held_ranges']) for e in ties)), places_of=U, units_two_details=sum(bool(e['two_detail']) for e in ties),
                  units_address_only=sum(bool(e['address_only']) and not e['two_detail'] for e in ties), city_places=len(A), two_detail=tally(A), address_only=tally(B))
    print(c, l, json.dumps({k: v for k, v in CNT[l].items() if k != 'how_each_was_tested'}))
clash = C(q for k in need for e in REC[k].values() for q in e['clash']); more = C(i for k in need for i in REC[k])
os.makedirs(OUT + '/raw', exist_ok=True); first = True
with open(f'{OUT}/raw/rows_{c}.csv', 'w', encoding='utf-8', newline='') as f:
    for k in sorted(need):
        for i, e in sorted(REC[k].items()):
            p = mean(e['pts']) if e['pts'] else ('', '')
            row = {'place': k, 'record_id': i, **e['keep'], 'rows_in_the_city_file': e['rows'], 'latitude': repr(p[0]) if p[0] else '', 'longitude': repr(p[1]) if p[1] else ''}
            if first: w = csv.DictWriter(f, fieldnames=list(row), lineterminator='\n'); w.writeheader(); first = False
            w.writerow(row)
json.dump(dict(rows_in_file=n, places_in_file=len(REC), ties=T, counts=CNT, differs_between_rows_of_one_record=dict(clash), records_at_two_tied_places=sum(v > 1 for v in more.values())), open(f'{OUT}/part_{c}.json', 'w'), indent=1, sort_keys=True, ensure_ascii=False)
print(c, 'rows', n, 'clash', dict(clash), 'records at two tied places', sum(v > 1 for v in more.values()))
