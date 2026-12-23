#!/usr/bin/env python3
"""Grade the city code layer of one slice against the city code key v0.8 and the national key v0.11 (the slices built on v0.7 and v0.10
were graded by the copy kept beside this file).

Usage: python3 -I grade_city_layer.py <national key v0.11> <bundle> --state OH --inputs <staged inputs> --ties <city_ties.json> [--replay <bundle>]
       [--public <html>] [--admin <html>] [--json <out>]
Written apart from the builder: it imports nothing from it, recounts from the sealed records, and reads the cities' raw files with its own column list.
Everything outside the layer is graded by split_city_layer.py and the unchanged national grader."""
import argparse, collections, csv, hashlib, html, json, os, re, sys, zipfile
A = argparse.ArgumentParser()
for a in ('key', 'bundle'): A.add_argument(a)
for a in ('--state', '--inputs', '--ties', '--replay', '--public', '--admin', '--json'): A.add_argument(a)
a = A.parse_args()
J = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
csv.field_size_limit(10 ** 9)
B, ST, st = a.bundle, a.state, a.state.lower()
KN = J(a.key); K = KN['per_jurisdiction'][ST]['city_code_v0_10']; KC = KN['city_code_v0_10']
CK = J(os.path.dirname(os.path.abspath(a.key)), '../city-code/US_HOUSING_CITY_CODE_KEY_v0.8.json')
D = {n: J(B, 'data', n + '.json') for n in ('records', 'findings', 'documents', 'quotes', 'gaps', 'cross_vector', 'entities', 'spine', 'slim_index')}
M = J(B, 'manifest.json'); T = J(a.ties)
TWO, ONE = 'address and map location match, not an official ID', 'shared_detail_not_identity'
NAME = {'nyc': 'New York City', 'chi': 'Chicago', 'la': 'Los Angeles', 'sf': 'San Francisco', 'bos': 'Boston', 'phl': 'Philadelphia', 'aus': 'Austin', 'cin': 'Cincinnati',
        'cle': 'Cleveland', 'col': 'Columbus', 'pit': 'Pittsburgh', 'det': 'Detroit', 'ind': 'Indianapolis', 'lou': 'Louisville', 'stl': 'St. Louis'}
LIST = {'assisted': 'HUD-assisted properties', 'public housing': 'public housing addresses'}
OPENW = {'nyc': ['Open'], 'chi': ['OPEN'], 'phl': ['OPEN'], 'sf': ['active'], 'pit': ['In Violation', 'In Court'], 'cle': None}   # Cleveland's own mark is a separate column
CASEW = ['Active', 'Court', 'PACE - Active']   # Columbus: cases, never open violations
NOTTOLD, NOPOINT, TYPED = ('cin', 'la', 'col'), ('la', 'ind'), ('cle', 'col', 'pit', 'stl')
PERIOD = {'lou': 'last 30 days', 'stl': 'past 90 days'}
isv = lambda k: k in ('violation', 'item in a notice of violation', 'repeat offender violation case', 'violation notice', 'blight ticket with a finding of responsible',
                      'case file with a violation found', 'violation line on a site visit', 'inspection with a violation result', 'violation case')
isopen = lambda c, x: x['notice_active'] == 'Yes' if c == 'cle' else x['status'] in OPENW[c]
# dataset -> (input file, the raw columns of the record ID, record date, status word, class); None = the city prints no such column that the layer may carry
RAW = {'wvxf-dwi5': ('city_nyc_violations.csv', ['violationid'], 'inspectiondate', 'violationstatus', 'class'), 'im9z-53hg': ('city_nyc_nycha_violations.csv', ['viol_seq_no'], 'insp_dt', None, 'hzrd_clas'),
       '22u3-xenr': ('city_chi_violations.csv', ['id'], 'violation_date', 'violation_status', None), 'u82d-eh7z': ('city_la_building_safety_open.csv', ['apno'], 'adddttm', 'stat', None),
       'rken-a55j': ('city_la_building_safety_closed.csv', ['apno'], 'adddttm', 'stat', None), 'cr8f-uc4j': ('city_la_housing_department.csv', ['criscase'], 'opendate', None, None),
       'nbtm-fbw5': ('city_sf_notices_of_violation.csv', ['primary_key'], 'date_filed', 'status', None),
       '800a2663-1d6a-46e7-9356-bedb70f5332c': ('city_bos_violations.csv', ['case_no', 'code'], 'status_dttm', 'status', None),
       'violations': ('city_phl_violations.csv', ['violationnumber'], 'violationdate', 'violationstatus', None), '6wtj-zbtb': ('city_aus_complaint_cases.csv', ['case_id'], 'opened_date', 'status', None),
       'cdze-ufp8': ('city_aus_repeat_offender_cases.csv', ['rop_registration_number', 'violation_case_number'], 'violation_case_date', None, None),
       'cncm-znd6': ('city_cin_code_enforcement.csv', ['number_key'], 'entered_date', 'data_status_display', None),
       'Complaint_Violation_Notices': ('city_cle_violation_notices.csv', ['record_id'], 'ISSUE_DATE', 'RECORD_STATUS', None), 'BuildingZoning/23': ('city_col_code_enforcement_cases.csv', ['record_id'], 'B1_FILE_DD', 'B1_APPL_STATUS', None),
       '70c06278-92c5-4040-ab28-17671866f81c': ('city_pit_case_files.csv', ['record_id'], 'first_investigation_date', 'status', None), 'blight_tickets': ('city_det_blight_tickets.csv', ['record_id'], 'ticket_issued_date', 'disposition', None),
       'OpenData_NonSpatial/1': ('city_ind_code_enforcement.csv', ['record_id'], 'opendate', 'casestatus', None), 'PM_SiteVisit_Violations': ('city_lou_site_visits.csv', ['record_id'], 'G6A_G6_COMPL_DD', 'GUIDE_ITEM_STATUS', None),
       'GetAllInspectionsReporting': ('city_stl_inspections.csv', ['record_id'], 'CreatedDate', 'CurrentResult', None)}
FIELDS = set('city dataset city_record_id kind record_date status status_date code title tie hud_property_ids hud_development_codes violation_class current_status notice_issued_date rent_impairing '
             'building_number parcel_number approved_date issued_in_error inspection_number inspection_category bureau case_type cited cleared complaint_number item_number division city_address_number '
             'case_number resolution registration_status subtype line_with_this_number notice_active filed_date category last_inspection_date last_inspection_result last_investigation_date '
             'rows_in_the_city_file agency judgment_amount payment_status visit_result'.split())
OUT = []
def item(i, what, bad, n=None):
    bad = list(bad); OUT.append({'item': i, 'what': what, 'result': 'FAIL' if bad else 'PASS', 'tested': n, 'found': len(bad), 'first': [str(x)[:260] for x in bad[:4]]})
R = collections.defaultdict(list)
for r in D['records']: R[r['stream']].append(r)
REC, TIE, FAR, COV = (R[s] for s in ('city_code_record', 'city_code_place_match', 'city_code_address_only', 'city_code_coverage'))
byid = {r['record_id']: r for r in D['records']}
cities = list(CK['expected'][ST]); F = lambda r: r['fields']
code = {v: k for k, v in NAME.items()}
def tally(c, rs, nycha=False):
    v = [F(r) for r in rs if isv(F(r)['kind'])]
    o = {'records': len(rs), 'violations': 'not known' if c in NOTTOLD else len(v), 'by_kind': dict(collections.Counter(F(r)['kind'] for r in rs))}
    if c in OPENW and not nycha: o['open_violations'] = sum(isopen(c, x) for x in v)
    if c == 'col': o['open_cases'] = sum(F(r)['status'] in CASEW for r in rs)
    if c in TYPED or c == 'ind': o['by_type'] = dict(collections.Counter(F(r)['title'] for r in rs))
    if c in ('cle', 'pit'): o['open_by_type'] = dict(collections.Counter(x['title'] for x in v if isopen(c, x)))
    if c == 'nyc':
        o['violations_by_class'] = dict(collections.Counter(x['violation_class'] for x in v))
        if not nycha: o['open_by_class'] = dict(collections.Counter(x['violation_class'] for x in v if x['status'] == 'Open'))
    return o
def norm(o):   # the recount prints an empty open_by_class for the NYCHA file; the bundle prints none
    return {k: v for k, v in o.items() if v != {} and k in ('records', 'violations', 'by_kind', 'open_violations', 'violations_by_class', 'open_by_class', 'open_cases', 'by_type', 'open_by_type')}
item('C01', 'the bundle pins the city key, the module and each city file by its fingerprint', [x for x in (
    M['city_code_layer']['answer_key'] != f"{CK['key_id']} v{CK['key_version']}", sha(a.ties) != KC['ties_sha256'],
    *(f for f, *_ in RAW.values() if a.inputs and os.path.exists(os.path.join(a.inputs, f)) and sha(os.path.join(a.inputs, f)) not in {x['doc_id'] for x in D['documents']})) if x])
item('C02', 'records carry only the allowed fields: no unit, no free text, no contact address, no present owner', [(F(r)['city'], sorted(set(F(r)) - FIELDS)) for r in REC if set(F(r)) - FIELDS], len(REC))
# places: every record belongs to one pinned place, and every pinned place has its records
pid = lambda c, k: hashlib.sha256(f'{c}|{k}'.encode()).hexdigest()[:20]
near, far = collections.defaultdict(set), collections.defaultdict(set); owners = collections.defaultdict(lambda: (set(), set(), set(), set()))
want = {}
for c in cities:
    for l in LIST:
        for e in T[c][l]['ties']:
            ids = [e['hud_id']] if l == 'assisted' else e['development_codes']; i = 0 if l == 'assisted' else 1
            for g, y, z in (('main', 'two_detail', 'address_only'), ('nycha', 'nycha_two_detail', 'nycha_address_only')):
                for k in e.get(y, []): near[c, l, g].add(pid(c, k)); owners[c, g, pid(c, k)][i].update(ids)
                for k in e.get(z, []): far[c, l, g].add(pid(c, k)); owners[c, g, pid(c, k)][2 + i].update(ids)
            for two, y in ((True, ('two_detail', 'nycha_two_detail')), (False, ('address_only', 'nycha_address_only'))):
                if any(e.get(k) for k in y):
                    for d in ids:
                        want[c, l, two, e['hud_address'], e['unit'][-5:] if l != 'assisted' else '', d] = [sorted(pid(c, k) for k in e.get(q, [])) for q in y]
P = collections.defaultdict(list)
for r in REC: P[code[F(r)['city']], 'nycha' if F(r)['dataset'] == 'im9z-53hg' else 'main', r['entity_id'].split(':')[2]].append(r)
item('C03', 'city places in the bundle are exactly the pinned ones', set(P) ^ set(owners), len(owners))
bad = []
for (c, g, p), rs in P.items():
    o = owners[c, g, p]; two = bool(o[0] or o[1]); u = o[:2] if two else o[2:]
    for r in rs:
        if (sorted(F(r)['hud_property_ids']), sorted(F(r)['hud_development_codes'])) != (sorted(u[0]), sorted(u[1])) or (r.get('visibility') == 'admin') == two or (r.get('label') == ONE) == two or (F(r)['tie'] == TWO) != two:
            bad.append((c, p, F(r)['city_record_id']))
item('C04', 'each record lists the HUD IDs at its place; two details public with its label, address only admin', bad, len(REC))
bad, got = [], {}
for two, S in ((True, TIE), (False, FAR)):
    for r in S:
        f = F(r); c = code[f['city']]; l = next(k for k, v in LIST.items() if v == f['hud_list'])
        ny = f.get('nycha_file', {}); got[c, l, two, f['address_text'], f['zip_text'] if l != 'assisted' else '', (f['hud_property_ids'] or [f['hud_development_code']])[0]] = [sorted(f['city_place_ids']), sorted(ny.get('city_place_ids', []))]
        for g, x in (('main', f), ('nycha', ny)):
            rs = [q for p in x.get('city_place_ids', []) for q in P[c, g, p]]
            if x and norm(tally(c, rs, g == 'nycha')) != norm(x): bad.append((c, g, r['record_id']))
            if x and x['city_places'] != len(set(x['city_place_ids'])): bad.append(('places', r['record_id']))
            d = sorted(F(q)['record_date'] for q in rs if '1900' <= F(q)['record_date'][:4] <= '2026')
            if x and x['record_dates'] != ([d[0], d[-1]] if d else []): bad.append(('dates', r['record_id']))
        if two and not (r.get('tie_label') == TWO and 0 <= f['metres_between_map_points'] <= 250 and r.get('visibility') != 'admin'): bad.append(('label', r['record_id']))
        if not two and not (r.get('label') == ONE and r.get('visibility') == 'admin' and r.get('visibility_reason') == 'address_only'): bad.append(('label', r['record_id']))
item('C05', 'one line per HUD address and ID, tied to exactly the pinned places', {k for k in set(want) | set(got) if want.get(k) != got.get(k)}, len(want))
item('C06', "each line's counts, dates, places and label recounted from the records at its places", bad, len(TIE) + len(FAR))
# totals
tot = {t['id']: t for t in M['totals']}; city_t = [t for t in M['totals'] if re.fullmatch(r'T[6-9]\d', t['id'])]; bad = []; used = set()
for x in K['totals']:
    c, l, g = x['city'], x['list'], x['file']
    src = 'separate file for public housing' if g == 'nycha' else 'code file'
    hit = [t for t in city_t if t['what'].startswith(f'{NAME[c]}, {LIST[l]}:') and src in t['what'] and ('address text only' not in t['what'])]
    hf = [t for t in city_t if t['what'].startswith(f'{NAME[c]}, {LIST[l]}:') and src in t['what'] and 'address text only' in t['what']]
    rs = [r for p in near[c, l, g] for r in P[c, g, p]]; m = norm(tally(c, rs, g == 'nycha')); fr = [r for p in far[c, l, g] - near[c, l, g] for r in P[c, g, p]]
    if len(hit) != 1 or hit[0]['value'] != x['value'] or (c not in NOPOINT and ([m['records'], m['violations']] != x['value'][2:] or m != norm(x['split']))) or (c == 'la' and m != norm(x['split'])) or (c == 'ind' and rs): bad.append((c, l, g, 'value', hit and hit[0]['value'], x['value'], m)); continue
    s = hit[0]['split']; used.add(hit[0]['id'])
    if c != 'ind' and norm({**s, 'records': m['records'], 'violations': m['violations'], 'by_kind': s['what_each_record_is']}) != m or (c == 'ind' and (s['what_each_record_is'] or s.get('by_type'))) or s['how_each_address_came_out'] != x['how_each_was_tested'] or s['addresses_with_a_neighbouring_range_held_back'] != x['held_ranges_hud_units']:
        bad.append((c, l, g, 'split'))
    v = x['address_only']['value']
    if v == [0, 0]:
        bad += [(c, l, g, 'an address-only line for none')] if hf else []
    elif len(hf) != 1 or hf[0]['value'] != v or len(fr) != v[1] or hf[0].get('visibility') != 'admin' or hf[0].get('label') != ONE: bad.append((c, l, g, 'far', [t['value'] for t in hf], v, len(fr)))
    used |= {t['id'] for t in hf}
item('C07', 'every total equals the key and the recount from the records; address-only totals are admin', bad + [('not in the key', t['id']) for t in city_t if t['id'] not in used], len(city_t))
cov = {(code[F(r)['city']], next(k for k, v in LIST.items() if v == F(r)['hud_list'])): F(r) for r in COV}
item('C08', 'every city and list has its looked-up line, with the reasons for no tie', [(c, l) for c in cities for l in LIST if cov.get((c, l), {}).get('addresses_looked_up') != T[c][l]['tested'] or cov[c, l]['by_how_each_was_looked_up'] != T[c][l]['ways']], len(COV))
# findings
CF = {f['definition_id']: f for f in D['findings'] if f['definition_id'].startswith('export.housing.city_code_')}; bad = [(x, 'finding set') for x in set(CF) ^ set(K['findings'])]
for d, n in K['findings'].items():
    f = CF.get(d)
    if not f: continue
    c = d.rsplit('_', 1)[1]; rs = [byid[x] for x in f['record_ids']]; fars = isinstance(n, list); ent = {r['entity_id'] for r in rs}
    exp = [r for r in (FAR if fars else TIE) if code[F(r)['city']] == c]
    if fars: exp = [r for r in exp if F(r)['also_tied_on_two_details'] == 'no']
    else: exp = [r for r in exp if (F(r)['hud_list'] == LIST['public housing']) == ('public_housing' in d)]
    if 'open_violations' in d: exp = [r for r in exp if F(r).get('open_violations')]
    if 'open_cases' in d: exp = [r for r in exp if F(r).get('open_cases')]
    if 'open_class_c' in d: exp = [r for r in exp if F(r)['open_by_class'].get('C')]
    if {r['record_id'] for r in exp} != set(f['record_ids']) or f['count'] != len(ent) or f['count'] != (sum(n) if fars else n) or (fars and f['split'] != n): bad.append((d, f['count'], n))
    if (f.get('label') == ONE) != fars or (f.get('visibility') == 'admin') != fars: bad.append((d, 'visibility', f.get('visibility')))
    lead = re.match(r'([\d,]+)', f['statement']).group(1).replace(',', '')
    if int(lead) not in ((n[0] or n[1],) if fars else (n,)): bad.append((d, 'sentence', lead))
item('C09', 'findings: the set, the counts, the records behind each one and the first number of each sentence', bad, len(CF))
# raw files
bad, nraw = [], 0
for ds in {F(r)['dataset'] for r in REC}:
    fn, idc, dc, sc, cc = RAW[ds]; need = collections.defaultdict(list)
    for r in REC:
        if F(r)['dataset'] == ds: need[F(r)['city_record_id']].append((F(r)['record_date'], F(r)['status'] if sc else '', F(r).get('violation_class', '') if cc else ''))
    have = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(a.inputs, fn), encoding='utf-8', newline='')):
        i = '|'.join(r[x] for x in idc)
        if i in need: have[i].append((r[dc][:10], r[sc] if sc else '', r[cc] if cc else ''))
    for i, v in need.items():
        nraw += len(v)
        if (ds in ('u82d-eh7z', 'rken-a55j', 'cr8f-uc4j') and collections.Counter(v) - collections.Counter(have[i])) or (ds not in ('u82d-eh7z', 'rken-a55j', 'cr8f-uc4j') and (len(v) != 1 or v[0] not in have[i])): bad.append((ds, i))
item('C10', "each record's ID, date, status word and class found in the city's own file; no record copied", bad, nraw)
bad = []
for r in REC:
    f = F(r); c = code[f['city']]
    if isv(f['kind']) and (c in NOTTOLD or f['dataset'] == '6wtj-zbtb' or (c == 'chi' and f['status'] == 'NO ENTRY') or (c == 'phl' and f['status'] == 'ERROR') or f.get('issued_in_error') == 'Y'
                           or (c == 'det' and not re.match(r'Responsible(?!.*Dismissal)', f['status'])) or (c == 'lou' and f['status'] in ('', 'No Entry')) or (c == 'ind' and f['status'] in ('Void', 'Closed, No Violation'))
                           or (c == 'stl' and re.search(r'No Violation|Approved|No Entry|Pending|Complied', f['status']))): bad.append((c, f['kind'], f['status']))
    if c == 'cin' and re.search(r'No Violation|Duplicate|Void', f['status']) and f['kind'] == 'code enforcement case': bad.append((c, f['status']))
item('C11', 'complaints, cases, no-entry inspections, issued-in-error and ERROR rows are never violations', bad, len(REC))
bad = []
for t in city_t:
    c = code[t['what'].split(',')[0]]
    if (c not in OPENW or 'separate file' in t['what']) and 'open_violations' in t.get('split', {}): bad.append(t['id'])
for r in TIE + FAR:
    if code[F(r)['city']] not in OPENW and 'open_violations' in F(r) or 'open_violations' in F(r).get('nycha_file', {}): bad.append(r['record_id'])
bad += [d for d in CF if 'open' in d and d.rsplit('_', 1)[1] not in OPENW and not d.endswith('open_cases_col')]
bad += [t['id'] for t in city_t if 'open_cases' in t.get('split', {}) and not t['what'].startswith('Columbus')]
item('C12', 'an open count only where the city prints a word for it; Columbus only as open cases', bad)
bad = [(r['record_id'][:12]) for r in TIE + FAR if code[F(r)['city']] in NOTTOLD and F(r)['violations'] != 'not known']
bad += [x['value'] for r in D['cross_vector'] for x in r.get('cells', []) if x['vector'] == 'city code records' and x['record_ids'] and re.search(r'\((Cincinnati|Columbus)\)', str(x['value'])) and 'does not say which are violations' not in x['value']]
bad += [t['id'] for t in city_t if t['what'].startswith(('Los Angeles', 'Indianapolis')) and 'address text only' not in t['what'] and t['value'][1:] != ['not known'] * 3]
bad += [k for k, x in cov.items() if k[0] in NOPOINT and x['with_a_city_record_on_two_details'] != 'not known']
item('C22', 'a count the file cannot give is "not known", never 0', bad)
# words
rep = {f: open(os.path.join(B, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(B, 'report')))}
txt = lambda p: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(style|script).*?</\1>', ' ', open(p, encoding='utf-8').read(), flags=re.S))))
pages = {**rep, **({'public': txt(a.public)} if a.public else {}), **({'admin': txt(a.admin)} if a.admin else {})}
cw = [*(f['statement'] for f in CF.values()), *(x for f in CF.values() for x in f['not_shown'])]
src = {**pages, 'findings': ' '.join(cw), 'grid': ' '.join(x.get('blank_reason') or '' for r in D['cross_vector'] for x in r.get('cells', [])), 'totals': ' '.join(t['rule'] for t in city_t)}
bad = [(n, m.group(0)) for n, s in src.items() for m in re.finditer(r'.{0,45}\b(clean|free of violations)\b.{0,10}', s) if not re.search(r"not shown to be free of violations", m.group(0))]
item('C13', 'an address with no city record is never read as free of violations, and the word clean is not used', bad)
bad = [(n, m.group(0)) for n, s in [*pages.items(), ('findings', ' '.join(cw))] for m in re.finditer(r'.{0,60}immediately hazardous.{0,60}', s) if not re.search(r'[Cc]ity (itself )?calls\s+immediately hazardous|class C \(immediately hazardous\)', m.group(0))]
item('C14', '"immediately hazardous" is always the city\'s own words', bad)
words = r'\b(worst|ranked|ranking|score[sd]?|slumlord|more than any other city|higher than (Chicago|New York|Boston|Philadelphia)|guilty|proven violation)\b'
item('C15', 'no score, rank, comparison or blame in the city sentences', [m.group(0) for s in cw + [t['what'] + t.get('rule', '') for t in city_t] for m in [re.search(words, s, re.I)] if m], len(cw))
GP = [g['required_item'] for g in D['gaps']]
need = ['No official ID ties a', "at a property's other buildings", 'left out on purpose', 'code records of every city but'] + {'NY': ['NYCHA file without an open or closed column'], 'CA': ['print no map point'], 'TX': ['Austin public housing'], 'OH': ['774,879 before, 627,696 after', 'Which Columbus code enforcement cases found a violation', 'What each Cleveland notice says was wrong'],
        'PA': ['Pittsburgh cases before June 2020'], 'IN': ['Indianapolis code records print no map point'], 'KY': ['before the last 30 days'], 'MO': ['before the past 90 days']}.get(ST, [])
item('C16', 'the layer\'s limits are named gaps', [x for x in need if not any(x in g for g in GP)], len(need))
qd = {q['quote_id']: q for q in D['quotes']}; desc = J(a.inputs, f'city_file_descriptions_{st}.json'); flat = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', json.dumps(desc, ensure_ascii=False)))
cq = [q for q in D['quotes'] if q['doc_id'] in {x['doc_id'] for x in D['documents'] if x.get('doc_type') == 'city_data_dictionary' or 'city_file_descriptions' in json.dumps(x)}]
item('C17', "every quoted sentence is in the city's own description", [q['quote_id'] for q in cq if re.sub(r'\s+', ' ', json.dumps(q['quote_text'], ensure_ascii=False)[1:-1]) not in flat] + ([] if cq or ST in ('MA', 'IN', 'MO') else ['no quote found']), len(cq))
# the wording each added city needs wherever its count stands: sentences, totals, report 00 and 01, and the grid
cells = [(str(x['value']), byid[i]['fields']['city']) for r in D['cross_vector'] for x in r.get('cells', []) if x['vector'] == 'city code records' for i in x['record_ids'][:1]]
by = lambda c: [f['statement'] for d, f in CF.items() if d.endswith('_' + c)]
bad = []
for c, w in PERIOD.items():
    if c in cities:
        bad += [s[:120] for s in by(c) if w not in s] + [t['id'] for t in city_t if t['what'].startswith(NAME[c]) and not re.search(r'last 30 days|(past|last) 90 days', t['what'] + t['rule'])]
        bad += [s[:120] for s in rep['00-synopsis.md'].split('\n') if re.search(r'\d[\d,]* (records|site)', s) and NAME[c] in s and not re.search(r'30 days|90 days', s) and 'looked up' not in s]
        bad += [v for v, n_ in cells if n_ == NAME[c] and not re.search(r'30 days|90 days', v)]
if 'cle' in cities:
    bad += [s[:120] for s in by('cle') if 'address by address' not in s and 'text only' not in s and 'levator' not in s] + [v for v, n_ in cells if n_ == 'Cleveland' and 'levator' not in v]
    bad += [s[:120] for s in rep['00-synopsis.md'].split('\n') if 'violation notices' in s and 'levator' not in s]
if 'col' in cities:
    bad += [m.group(0) for n_, s in [*pages.items(), ('findings', ' '.join(cw))] for m in re.finditer(r'Columbus[^.]{0,60}\d[\d,]* (open |city )?violations', s)]
if 'det' in cities: bad += [s[:120] for s in by('det') if 'dismissed or found not responsible' not in s and 'text only' not in s]
if 'ind' in cities:
    bad += [x['stream'] for x in TIE] + [d for d, f in CF.items() if f.get('visibility') != 'admin'] + (['public page: ' + m.group(0) for m in re.finditer(r'\b(59 HUD-assisted|333 records)\b.{0,40}', pages.get('public', ''))])
LIM = {'Cleveland': 'about elevators', 'Columbus': 'does not say which cases found a violation', 'Detroit': 'dismissed or found not responsible', 'Louisville': 'last 30 days', 'St. Louis': 'past 90 days'}
for e_ in ('public', 'admin'):   # the cover's In short lines
    if e_ in pages:
        for c in cities:
            m = re.search(r'of these properties in ' + re.escape(NAME[c]) + r' have city code records.{0,420}?\(T\d+\)', pages[e_])
            if (m is None) != (c in NOPOINT) or (m and LIM.get(NAME[c], '') not in m.group(0)): bad.append((e_, 'cover', c, m and m.group(0)))
item('C23', "each added city's counts carry their limits: Louisville and St. Louis the period, Cleveland the elevators, Columbus cases, Detroit's dismissed tickets apart, Indianapolis admin only", bad, len(cells))
# grid
cell = collections.defaultdict(list)
for r in D['cross_vector']:
    for x in r.get('cells', []):
        if x['vector'] == 'city code records': cell[r['entity_id']] += x['record_ids']
mine = collections.defaultdict(list)
for r in TIE:
    if F(r)['hud_property_ids']: mine[r['entity_id']].append(r['record_id'])
item('C18', 'the grid shows a city record for exactly the tied properties', [e for e in set(cell) | set(mine) if sorted(cell[e]) != sorted(mine[e])], len(cell))
sp = [x for x in D['spine'] if x['spine_id'] == 'city_code']
item('C19', "the explorer's city spine: only tied properties, public, never an official ID", {x['record_id'] for x in sp} ^ {r for v in mine.values() for r in v} | {x['record_id'] for x in sp if x['label'] != 'address_and_map_location_match' or x.get('visibility') == 'admin'}, len(sp))
# editions
bad = []
if a.public:
    s = pages['public']
    bad += [d for d, f in CF.items() if f.get('visibility') == 'admin' and re.sub(r'\s+', ' ', f['statement'])[:70] in s]
    bad += [d for d, f in CF.items() if f.get('visibility') != 'admin' and re.sub(r'\s+', ' ', f['statement'])[:70] not in s and f"{f['count']:,}" not in s]
    bad += [r['record_id'][:12] for r in FAR if r['record_id'] in s]
if a.admin: bad += [d for d, f in CF.items() if f.get('visibility') == 'admin' and re.sub(r'\s+', ' ', f['statement'])[:70] not in pages['admin']]
item('C20', 'address-only findings are out of the public edition and in the admin one', bad, len(CF) if a.public else 0)
sums = dict(reversed(x.split(None, 1)) for x in open(os.path.join(B, 'SHA256SUMS'), encoding='utf-8').read().splitlines())
bad = [f for f, h in sums.items() if sha(os.path.join(B, f)) != h]
if a.replay: bad += ['replay seal'] if sha(os.path.join(B, 'SHA256SUMS')) != sha(os.path.join(a.replay, 'SHA256SUMS')) else []
zp = B.rstrip('/') + '.zip'
if os.path.exists(zp):
    zi = zipfile.ZipFile(zp).infolist(); nm = [z.filename for z in zi]
    bad += ['zip'] if nm != sorted(nm) or any(z.date_time != (1980, 1, 1, 0, 0, 0) for z in zi) or len(nm) != len(sums) + 1 else []
else: bad += ['no zip beside the bundle']
item('C21', 'fingerprints hold, and a second build from another folder gives the same seal; the zip holds the same files', bad, len(sums))
n = sum(x['result'] == 'PASS' for x in OUT)
print(f'{ST} city layer {n}/{len(OUT)}')
for x in OUT:
    if x['result'] == 'FAIL': print(' ', x['item'], x['what'], x['found'], x['first'])
if a.json: json.dump({'state': ST, 'passed': n, 'items': len(OUT), 'bundle_seal': sha(os.path.join(B, 'SHA256SUMS')), 'results': OUT}, open(a.json, 'w'), indent=1, ensure_ascii=False)
sys.exit(n != len(OUT))
