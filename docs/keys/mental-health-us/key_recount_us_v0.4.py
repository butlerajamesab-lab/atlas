#!/usr/bin/env python3
"""Recount for US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.4 (written before builder 0.4.0): the SAMHSA FindTreatment
listings become each slice's own 'directory' population, as WA v15 has it (WA key v0.17; prism key
explorer-directory-listings 0.1, 5186521). Reads the raw files only: the POS hospital file (rosters) and the
FindTreatment reads (WA: the 2026-12-18 file WA v3 to v15 sealed; every other state and DC: the 2026-12-20 read,
one state search per state ID of SAMHSA's guide). Puerto Rico has no state ID there and is not read.

Per jurisdiction: listings = rows whose own state is the jurisdiction (rows listing another state are counted, not
kept); record ids as bundle_core computes them, stream samhsa_findtreatment_<st>_mh, the fields WA keeps; population
ids 'samhsa:' + record_id; distinct name+address entities; address matches to roster CCNs by the pharmacy lane's
street address key (shared detail, not identity). Rows whose own state differs from the state searched are
recounted for the roll-up: record ids (stream samhsa_findtreatment_listing_another_state, the same fields plus
'state searched') and whether the listed state's own search returned the same listing.

Usage: python3 -I key_recount_us_v0.4.py <POS csv> <WA 2026-12-18 json> <read-2026-12-20 dir> <key v0.3> <out.json>
"""
import csv, collections, glob, hashlib, json, os, re, sys
csv.field_size_limit(10 ** 9)
POSF, WAF, RD, KEY3, OUT = sys.argv[1:6]
PSY = {'04', '24', '25'}
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_l = lambda xs: sha('\n'.join(sorted(xs)))
num = lambda x: int(x) if (x or '').strip().isdigit() else 0
DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDW = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH '
        'FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
ORD = {w: f'{i}{"TH" if 11 <= i % 100 <= 13 else {1: "ST", 2: "ND", 3: "RD"}.get(i % 10, "TH")}' for i, w in enumerate(ORDW, 1)}
def words(s):
    return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()
def address_key(line, city):
    t = words(line)
    h = next((i for i, w in enumerate(t) if w.isdigit()), None)
    if h is None:
        return None
    c = next((ORD.get(w, w) for w in t[h + 1:] if w not in DIRS), None)
    if c is None:
        return None
    return '|'.join((t[h], c, ' '.join('MOUNT' if w == 'MT' else w for w in words(city))))

K3 = json.load(open(KEY3))
roster = collections.defaultdict(dict)
with open(POSF, encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PRVDR_CTGRY_CD'] != '01' or r['PGM_TRMNTN_CD'] != '00':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in PSY or num(r['PSYCH_UNIT_BED_CNT']) > 0:
            roster[r['STATE_CD']][r['PRVDR_NUM']] = address_key(r['ST_ADR'], r['CITY_NAME'])
SVC = {'FT': 'Facility Type', 'SET': 'Service Setting', 'TC': 'Type of Care', 'FOP': 'Facility Operation', 'LCA': 'License/Certification/Accreditation'}
def svc(x, code):
    return [t.strip() for s_ in x['services'] if s_['f2'] == code for t in s_['f3'].split(';') if t.strip()]
files = {}
for f in sorted(glob.glob(os.path.join(RD, 'raw', '*_mh_p*_2026-12-20.json'))):
    files.setdefault(f.split('_v2_')[1][:2], []).append(f)
man = json.load(open(os.path.join(RD, 'MANIFEST.json')))
out, other_rows = {'per_jurisdiction': {}}, []
for st in sorted(K3['per_jurisdiction']):
    J = {'roster': len(roster[st])}
    assert J['roster'] == K3['per_jurisdiction'][st]['N04_roster_psych_unit_together'][2], st
    if st == 'PR':
        J.update({'read': None, 'listings': 0, 'gap': 'no SAMHSA state ID for Puerto Rico in the FindTreatment guide table; not read'})
        out['per_jurisdiction'][st] = J
        continue
    if st == 'WA':
        srcs, release = [WAF], 'read 2026-12-18'
    else:
        srcs, release = files[st], 'read 2026-12-20'
    stream = f'samhsa_findtreatment_{st.lower()}_mh'
    rows_ = [x for p in srcs for x in json.load(open(p))['rows']]
    own = [x for x in rows_ if x['state'] == st]
    for x in rows_:
        if x['state'] != st:
            other_rows.append((st, release, srcs, x))
    recs = []
    for x in own:
        f = {'locator row (as returned)': x['_irow'], 'name1': x['name1'], 'name2': x['name2'] or '', 'street1': x['street1'], 'city': x['city'], 'state': x['state'], 'zip': x['zip']}
        for code, label in SVC.items():
            f[label] = '; '.join(svc(x, code))
        rid = sha(stream + '|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
        ent = f"samhsa: {x['name1']} | {x['name2'] or ''} | {x['street1']} | {x['city']}"   # as WA v15 sealed it (a missing street prints as None)
        recs.append((rid, ent, address_key(x['street1'], x['city'])))
    assert len({r[0] for r in recs}) == len(recs), st
    pairs = sorted((c, rid) for rid, _, k in recs if k for c, kk in roster[st].items() if kk == k)
    per = collections.Counter(rid for _, rid in pairs)
    J.update({'read': release, 'stream': stream, 'source_files': [os.path.basename(p) for p in srcs],
              'source_sha256': [hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in srcs],
              'rows_returned': len(rows_), 'rows_listing_another_state': len(rows_) - len(own),
              'listings': len(recs), 'distinct_name_address_entities': len({r[1] for r in recs}),
              'population_ids_sha256': sha_l('samhsa:' + r[0] for r in recs), 'record_ids_sha256': sha_l(r[0] for r in recs),
              'listings_without_address_key': sum(1 for r in recs if r[2] is None),
              'address_match_rows': len(pairs), 'listings_matched': len(per), 'ccns_matched': sorted({c for c, _ in pairs}),
              'listings_matching_more_than_one_ccn': sum(1 for v in per.values() if v > 1),
              'address_pairs_sha256': sha('\n'.join(f'{c}|{c}|{rid}' for c, rid in pairs))})
    out['per_jurisdiction'][st] = J
P = out['per_jurisdiction']
# rows whose own state differs from the state searched: carried in the roll-up only (stream below), never in a slice.
# 'also returned by its listed state's search' = the same name1, name2, street1, city and zip among that state's own rows.
own_keys = collections.defaultdict(set)
for st in P:
    if P[st].get('read'):
        srcs = [WAF] if st == 'WA' else files[st]
        for p in srcs:
            for x in json.load(open(p))['rows']:
                if x['state'] == st:
                    own_keys[st].add((x['name1'], x['name2'] or '', x['street1'], x['city'], x['zip']))
RU_STREAM = 'samhsa_findtreatment_listing_another_state'
ru = []
for st, release, srcs, x in sorted(other_rows, key=lambda t: (t[0], t[3]['_irow'])):
    f = {'state searched': st, 'locator row (as returned)': x['_irow'], 'name1': x['name1'], 'name2': x['name2'] or '', 'street1': x['street1'], 'city': x['city'], 'state': x['state'], 'zip': x['zip']}
    for code, label in SVC.items():
        f[label] = '; '.join(svc(x, code))
    rid = sha(RU_STREAM + '|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
    also = (x['name1'], x['name2'] or '', x['street1'], x['city'], x['zip']) in own_keys.get(x['state'], set())
    ru.append({'record_id': rid, 'state_searched': st, 'listed_state': x['state'], 'name1': x['name1'], 'city': x['city'], 'release': release,
               'source_file': os.path.basename(srcs[0]) if len(srcs) == 1 else None, 'also_returned_by_listed_state_search': also})
out['rollup'] = {'stream': RU_STREAM, 'rows': len(ru), 'also_returned_by_listed_state_search': sum(1 for r in ru if r['also_returned_by_listed_state_search']),
                 'record_ids_sha256': sha_l(r['record_id'] for r in ru), 'detail': ru}
out['national'] = {'jurisdictions_read': sum(1 for j in P.values() if j['read']), 'listings': sum(j['listings'] for j in P.values()),
                   'distinct_name_address_entities_summed': sum(j.get('distinct_name_address_entities', 0) for j in P.values()),
                   'address_match_rows': sum(j.get('address_match_rows', 0) for j in P.values()),
                   'listings_matched': sum(j.get('listings_matched', 0) for j in P.values()),
                   'ccns_matched': sum(len(j.get('ccns_matched', [])) for j in P.values()),
                   'listings_matching_more_than_one_ccn': sum(j.get('listings_matching_more_than_one_ccn', 0) for j in P.values()),
                   'rows_listing_another_state': len(other_rows),
                   'read_2026_12_20_manifest_sha256': hashlib.sha256(open(os.path.join(RD, 'MANIFEST.json'), 'rb').read()).hexdigest()}
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
print(json.dumps(out['national'], indent=1))
print('rollup', {k: v for k, v in out['rollup'].items() if k != 'detail'})
print('WA', {k: P['WA'][k] for k in ('listings', 'distinct_name_address_entities', 'address_match_rows', 'population_ids_sha256')})
