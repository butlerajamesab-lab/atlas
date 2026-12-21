#!/usr/bin/env python3
"""Independent recount for WA_MENTAL_HEALTH_BUNDLE_KEY v0.26: which SAMHSA directory listings share a NAME AND AN ADDRESS
with a roster hospital, as the two government records list them. Written before builder 0.21.0.

Why: Alexander's link rule of 2026-12-21 (09:19 UTC; prism key explorer-link-visibility, v0.2 at prism 2480b13): a link
between two records is public on an official ID, on a name AND an address that both match, or on a name printed in the
entity's own record; a link on a name alone stays behind the admin gate. The sealed v20 carries 6 directory rows, every one
admin, each made by a street address key alone (house number, first street word, city). No name was ever compared.

This reads the raw files themselves, not the builder's records: the CMS Provider of Services file and the SAMHSA
FindTreatment read of 2026-12-18. The sealed v20 gives only the roster (slim index facility_entity_ids), today's directory
rows and the record ids. The tests are the ones key_recount_us_v0.14.py states (same norm, same classes); see there.

Usage: python3 -I key_recount_v26.py <POS csv> <WA SAMHSA read json> <sealed v20 bundle dir> <out.json>
"""
import collections, csv, hashlib, json, os, re, sys

POS_CSV, SAM_WA, B20, OUT = sys.argv[1:5]
SEAL20 = '779874160e9bd22978fe07e2ad47355864f2e036c7a9620769d81a98b65b138e'
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
assert fsha(os.path.join(B20, 'SHA256SUMS')) == SEAL20
norm = lambda s: re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).strip()
zip5 = lambda z: (re.sub(r'[^0-9]', '', z or ''))[:5]


def pobox(s):
    m = re.search(r'(?:^| )(?:P O|PO|POST OFFICE) BOX ([A-Z0-9]+)(?: |$)', norm(s))
    return m.group(1) if m else None


def test(name1, street1, zs, fac, st_adr, zc):
    ne = norm(name1) != '' and norm(name1) == norm(fac)
    ze = len(zip5(zs)) == 5 and zip5(zs) == zip5(zc)
    sz = norm(street1) != '' and norm(street1) == norm(st_adr) and ze
    pz = (not sz) and pobox(street1) is not None and pobox(street1) == pobox(st_adr) and ze
    shared = 'street_and_zip' if sz else ('po_box_and_zip' if pz else '')
    cls = ('public_name_and_address' if ne and shared else 'admin_name_only' if ne else 'admin_address_only' if shared else 'neither')
    return ne, shared, cls


CLASSES = ['public_name_and_address', 'admin_name_only', 'admin_address_only', 'neither']


# The street address key, as the key's own address_key text states it (v0.4 on): street line 1 and city, uppercased, every
# character other than A-Z and 0-9 a space; house number = the first token made only of digits; street core = the first later
# token that is not a direction word, FIRST to TWENTIETH written as 1ST to 20TH; city tokens with MT written MOUNT.
DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
ORDW = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH '
        'SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
SUF = lambda i: 'TH' if 11 <= i % 100 <= 13 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(i % 10, 'TH')
ORD = {w: f'{i}{SUF(i)}' for i, w in enumerate(ORDW, 1)}


def addr_key(line, city):
    t = norm(line).split()
    h = next((i for i, w in enumerate(t) if w.isdigit()), None)
    if h is None:
        return None
    core = next((ORD.get(w, w) for w in t[h + 1:] if w not in DIRS), None)
    if core is None:
        return None
    return '|'.join((t[h], core, ' '.join('MOUNT' if w == 'MT' else w for w in norm(city).split())))

pos = {}
with open(POS_CSV, encoding='latin-1', newline='') as f:
    for r in csv.DictReader(f):
        assert r['PRVDR_NUM'] not in pos
        pos[r['PRVDR_NUM']] = r
D = lambda n: json.load(open(os.path.join(B20, 'data', n + '.json'), encoding='utf-8'))
recs, spine, idx = D('records'), D('spine'), D('slim_index')
roster = sorted(idx['facility_entity_ids'])
assert len(roster) == len(set(roster)) == idx['facility_total'] and all(c in pos and pos[c]['STATE_CD'] == 'WA' for c in roster)
sealed = [r for r in recs if r['stream'] == 'samhsa_findtreatment_wa_mh']
raw = [x for x in json.load(open(SAM_WA, encoding='utf-8'))['rows'] if x['state'] == 'WA']
ident = lambda n1, n2, s1, c, z: (n1 or '', n2 or '', s1 or '', c or '', z or '')
raw_ident = collections.Counter(ident(x['name1'], x['name2'], x['street1'], x['city'], x['zip']) for x in raw)
sealed_ident = collections.Counter(ident(*(r['fields'][k] for k in ('name1', 'name2', 'street1', 'city', 'zip'))) for r in sealed)
assert raw_ident == sealed_ident and len(raw) == len(sealed), 'the sealed listings are not the raw read'
rec = {r['record_id']: r for r in sealed}
posrec = {}
for r in recs:
    if r['stream'] in ('cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital') and r['entity_id'] in set(roster):
        assert r['entity_id'] not in posrec and all(r['fields'][k] == pos[r['entity_id']][k] for k in ('FAC_NAME', 'ST_ADR', 'ZIP_CD', 'CITY_NAME'))
        posrec[r['entity_id']] = r['record_id']
assert sorted(posrec) == roster
drows = [x for x in spine if x['spine_id'] == 'directory']
assert all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' and x['key_system'] == 'ccn'
           and x['entity_id'] == x['key_value'] and x['name_as_listed'] == rec[x['record_id']]['fields']['name1'] for x in drows)
today = sorted((x['key_value'], x['record_id']) for x in drows)
pairs = set(today)
by = collections.defaultdict(list)
for c in roster:
    by[(norm(pos[c]['FAC_NAME']), zip5(pos[c]['ZIP_CD']))].append(c)
for r in sealed:
    f = r['fields']
    for c in by.get((norm(f['name1']), zip5(f['zip'])), []):
        if test(f['name1'], f['street1'], f['zip'], pos[c]['FAC_NAME'], pos[c]['ST_ADR'], pos[c]['ZIP_CD'])[2] == 'public_name_and_address':
            pairs.add((c, r['record_id']))
rows, cnt = [], collections.Counter()
for c, rid in sorted(pairs):
    f = rec[rid]['fields']; p = pos[c]
    ne, shared, cls = test(f['name1'], f['street1'], f['zip'], p['FAC_NAME'], p['ST_ADR'], p['ZIP_CD'])
    cnt[cls] += 1
    ks, kc = addr_key(f['street1'], f['city']), addr_key(p['ST_ADR'], p['CITY_NAME'])
    key_equal = ks is not None and ks == kc
    assert key_equal == ((c, rid) in set(today)), 'a v20 directory row is not an address key match, or a new pair is one'
    rows.append({'ccn': c, 'listing_record_id': rid, 'hospital_record_id': posrec[c], 'in_v20_directory_rows': (c, rid) in set(today),
                 'name_as_source_lists': f['name1'], 'name_as_cms_lists': p['FAC_NAME'], 'street_as_source_lists': f['street1'] or '', 'zip_as_source_lists': f['zip'] or '',
                 'street_as_cms_lists': p['ST_ADR'], 'zip_as_cms_lists': p['ZIP_CD'], 'city_as_source_lists': f['city'] or '', 'city_as_cms_lists': p['CITY_NAME'],
                 'name_equal': 'yes' if ne else 'no', 'also_shared': shared, 'address_key_equal': 'yes' if key_equal else 'no', 'class': cls})
nokey = sum(1 for r in sealed if addr_key(r['fields']['street1'], r['fields']['city']) is None)
# every address key match between a listing and a roster hospital is a v20 row: the old rule is reproduced from the raw files
rk = {c: addr_key(pos[c]['ST_ADR'], pos[c]['CITY_NAME']) for c in roster}
allkey = sorted((c, r['record_id']) for r in sealed for c in roster if addr_key(r['fields']['street1'], r['fields']['city']) is not None
                and addr_key(r['fields']['street1'], r['fields']['city']) == rk[c])
assert allkey == today, 'the address key matches are not exactly the v20 directory rows'
out = {'recount': 'wa mental health key v0.26: directory links by name and address', 'from_seal': SEAL20,
       'reads': {'pos': {'file': os.path.basename(POS_CSV), 'sha256': fsha(POS_CSV)}, 'samhsa_wa': {'file': os.path.basename(SAM_WA), 'sha256': fsha(SAM_WA)}},
       'rule': {'norm': 'uppercase; runs of characters other than A-Z and 0-9 to one space; trimmed; nothing else',
                'name': 'SAMHSA name1 against CMS FAC_NAME', 'street': 'SAMHSA street1 against CMS ST_ADR', 'zip': 'first 5 digits of SAMHSA zip against CMS ZIP_CD',
                'address_key': 'house number | first street word that is not a direction, ordinal words as numbers | city words, MT read as MOUNT (the key the v20 rows were made by)',
                'classes': CLASSES, 'pairs_kept': "today's directory pairs plus every public_name_and_address pair"},
       'roster_hospitals': len(roster), 'listings': len(sealed), 'v20_directory_rows': len(today), 'pairs': len(rows), 'pairs_not_in_v20_rows': len(pairs - set(today)),
       'by_class': {k: cnt[k] for k in CLASSES}, 'listings_in_a_pair': len({x['listing_record_id'] for x in rows}), 'hospitals_in_a_pair': len({x['ccn'] for x in rows}),
       'po_box_and_zip': sum(1 for x in rows if x['also_shared'] == 'po_box_and_zip'), 'listings_without_address_key': nokey, 'rows': rows}
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False, sort_keys=True)
print(json.dumps({k: v for k, v in out.items() if k not in ('rows', 'rule', 'reads')}))
