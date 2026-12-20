#!/usr/bin/env python3
"""Recount for WA mental health key v0.17 (written before bundle v15): the SAMHSA FindTreatment listings become their
own population (explorer key explorer-directory-listings 0.1, prism 5186521), beside the CCN roster, never added to it.

Reads the raw files only: the FindTreatment read of 2026-12-18 (the file v3 to v14 sealed) and the POS hospital file.
Each WA listing's record id is computed as bundle_core computes it from the fields the builder keeps (v3 rule). The
roster is the 33 CCNs: active WA psychiatric hospitals and active WA general hospitals with psychiatric unit beds.
An address match is the pharmacy lane's street address key (house number | first street word that is not a
direction, ordinals as numbers | city words, MT read as MOUNT), copied from build_prescriber_lane_v2.py; it is a
shared detail, not identity, and counts toward no total.

Usage: python3 -I key_recount_v17.py <findtreatment WA json> <POS csv> <WA v14 bundle dir> <out.json>
The v14 bundle is read only to compare: its SAMHSA records must equal the ones computed here.
"""
import csv, collections, hashlib, json, re, sys
csv.field_size_limit(10 ** 9)
SAMF, POSF, V14, OUT = sys.argv[1:5]
STREAM = 'samhsa_findtreatment_wa_mh'
PSY = {'04', '24', '25'}
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_l = lambda xs: sha('\n'.join(sorted(xs)))
num = lambda x: int(x) if (x or '').strip().isdigit() else 0

# address key, as the pharmacy lane defines it
DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDINALS = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH '
            'FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
def ordinal(i):
    return f'{i}{"TH" if 11 <= i % 100 <= 13 else {1: "ST", 2: "ND", 3: "RD"}.get(i % 10, "TH")}'
ORD = {w: ordinal(i) for i, w in enumerate(ORDINALS, 1)}
def words(s):
    return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()
def address_key(line, city):
    t = words(line)
    house = next((i for i, w in enumerate(t) if w.isdigit()), None)
    if house is None:
        return None
    core = next((ORD.get(w, w) for w in t[house + 1:] if w not in DIRS), None)
    if core is None:
        return None
    return '|'.join((t[house], core, ' '.join('MOUNT' if w == 'MT' else w for w in words(city))))

# the roster (33 CCNs) and their POS addresses
roster = {}
with open(POSF, encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PRVDR_CTGRY_CD'] != '01' or r['STATE_CD'] != 'WA' or r['PGM_TRMNTN_CD'] != '00':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in PSY or num(r['PSYCH_UNIT_BED_CNT']) > 0:
            roster[r['PRVDR_NUM']] = (r['ST_ADR'], r['CITY_NAME'])
assert len(roster) == 33
r_key = {c: address_key(a, ci) for c, (a, ci) in roster.items()}

# the listings, as the builder keeps them (v3)
sm = json.load(open(SAMF))
SVC = {'FT': 'Facility Type', 'SET': 'Service Setting', 'TC': 'Type of Care', 'FOP': 'Facility Operation', 'LCA': 'License/Certification/Accreditation'}
def svc(x, code):
    return [t.strip() for s_ in x['services'] if s_['f2'] == code for t in s_['f3'].split(';') if t.strip()]
lst, other_state = [], [x for x in sm['rows'] if x['state'] != 'WA']
for x in sm['rows']:
    if x['state'] != 'WA':
        continue
    f = {'locator row (as returned)': x['_irow'], 'name1': x['name1'], 'name2': x['name2'] or '', 'street1': x['street1'], 'city': x['city'], 'state': x['state'], 'zip': x['zip']}
    for code, label in SVC.items():
        f[label] = '; '.join(svc(x, code))
    rid = sha(STREAM + '|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
    ent = f"samhsa: {x['name1']} | {x['name2'] or ''} | {x['street1']} | {x['city']}"
    lst.append({'record_id': rid, 'entity_id': ent, 'key': address_key(x['street1'], x['city'])})
assert len({x['record_id'] for x in lst}) == len(lst)

pairs = sorted((c, x['record_id']) for x in lst if x['key'] for c, k in r_key.items() if k == x['key'])
per_listing = collections.Counter(rid for _, rid in pairs)

v14 = [r for r in json.load(open(V14 + '/data/records.json')) if r['stream'] == STREAM]
out = {
    'stream': STREAM, 'samhsa_file_sha256': hashlib.sha256(open(SAMF, 'rb').read()).hexdigest(),
    'rows_in_file': len(sm['rows']), 'rows_listing_another_state': len(other_state),
    'listings': len(lst), 'distinct_name_address_entities': len({x['entity_id'] for x in lst}),
    'population_ids_sha256': sha_l('samhsa:' + x['record_id'] for x in lst),
    'population_ids_rule': "'samhsa:' + sealed record_id per listing; sha256 of the sorted ids joined by newline",
    'record_ids_sha256': sha_l(x['record_id'] for x in lst),
    'v14_records_equal': sorted(r['record_id'] for r in v14) == sorted(x['record_id'] for x in lst)
                         and {r['record_id']: r['entity_id'] for r in v14} == {x['record_id']: x['entity_id'] for x in lst},
    'roster': len(roster), 'roster_with_address_key': sum(1 for k in r_key.values() if k),
    'listings_with_address_key': sum(1 for x in lst if x['key']),
    'address_match_rows': len(pairs), 'listings_matched': len(per_listing), 'roster_ccns_matched': len({c for c, _ in pairs}),
    'max_matches_per_listing': max(per_listing.values()) if per_listing else 0,
    'matched_ccns': sorted({c for c, _ in pairs}),
    'address_pairs_sha256': sha('\n'.join(f'{c}|{c}|{rid}' for c, rid in pairs)),
    'address_pairs_rule': "sorted lines key_value|entity_id|record_id (key_value = entity_id = the roster CCN) joined by newline",
}
json.dump(out, open(OUT, 'w'), indent=1)
print(json.dumps(out, indent=1))
