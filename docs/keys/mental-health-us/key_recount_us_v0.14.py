#!/usr/bin/env python3
"""Independent recount for US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.14: which SAMHSA directory listings share a NAME AND AN
ADDRESS with a roster hospital, as the two government records list them. Written before builder 0.11.0 and before anything
is built under v0.14.

Why: Alexander's link rule of 2026-12-21 (09:19 UTC; prism key explorer-link-visibility 0.1): a link between two records is
public on an official ID, on a name AND an address that both match, or on a name printed in the entity's own record; a link
on a name alone stays behind the admin gate. The v10 slices carry 626 directory rows, every one admin, each made by a street
address key alone (house number, first street word, city). No name was ever compared.

This reads the raw files themselves, not the builder's records: the CMS Provider of Services file and each state's SAMHSA
FindTreatment read. The sealed v10 slices give only the roster (data/cross_vector.json), today's directory rows, and the
record ids. For every pair of one listing and one roster hospital of the same slice it tests, on the strings as listed:

  norm(s)        uppercase; every run of characters other than A-Z and 0-9 becomes one space; ends trimmed. Nothing else:
                 suffix words, unit words and abbreviations stay as written (SAINT is not ST, STREET is not ST).
  name_equal     norm(SAMHSA name1) = norm(CMS FAC_NAME), and not empty
  street_and_zip norm(SAMHSA street1) = norm(CMS ST_ADR), not empty, and the first 5 digits of both ZIP codes are equal
  po_box_and_zip both street lines hold a PO box number (P O BOX n, PO BOX n, POST OFFICE BOX n after norm), the numbers are
                 equal, and the ZIP5s are equal; read only when street_and_zip is false
  also_shared    street_and_zip, else po_box_and_zip, else empty

and sorts each pair into one class:
  public_name_and_address  name_equal and also_shared          (V02 of the prism key)
  admin_name_only          name_equal, also_shared empty       (V04)
  admin_address_only       also_shared, names differ
  neither                  today's address key matched, but neither test holds on the full strings

The pairs kept are today's directory pairs plus every pair of the slice that is public_name_and_address. A pair that only
shares a name, and was not a directory row in v10, is not added: this version changes visibility, it does not add leads.

Usage: python3 -I key_recount_us_v0.14.py <POS csv> <SAMHSA read folder> <WA SAMHSA read json> <key v0.13 json> <parent folder of the sealed v10 slices> <out.json>
"""
import collections, csv, hashlib, json, os, re, sys

POS_CSV, SAM_DIR, SAM_WA, KEY, V10, OUT = sys.argv[1:7]
K = json.load(open(KEY, encoding='utf-8'))
assert K['version'] == '0.13'
JUR = sorted(K['per_jurisdiction'])
assert len(JUR) == 52
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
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


# the raw CMS file: one row per CCN
pos = {}
with open(POS_CSV, encoding='latin-1', newline='') as f:
    for r in csv.DictReader(f):
        if r['PRVDR_NUM'] in pos:
            raise SystemExit('a CCN repeats in the POS file')
        pos[r['PRVDR_NUM']] = r
MAN = json.load(open(os.path.join(SAM_DIR, 'MANIFEST.json'), encoding='utf-8'))
CLASSES = ['public_name_and_address', 'admin_name_only', 'admin_address_only', 'neither']
out = {'recount': 'us mental health federal slices, key v0.14: directory links by name and address', 'reads': {
           'pos': {'file': os.path.basename(POS_CSV), 'sha256': fsha(POS_CSV)},
           'samhsa_manifest_sha256': fsha(os.path.join(SAM_DIR, 'MANIFEST.json')), 'samhsa_wa_sha256': fsha(SAM_WA),
           'key_read': {'version': K['version'], 'sha256': fsha(KEY)}},
       'rule': {'norm': 'uppercase; runs of characters other than A-Z and 0-9 to one space; trimmed; nothing else',
                'name': 'SAMHSA name1 against CMS FAC_NAME', 'street': 'SAMHSA street1 against CMS ST_ADR', 'zip': 'first 5 digits of SAMHSA zip against CMS ZIP_CD',
                'classes': CLASSES, 'pairs_kept': "today's directory pairs plus every public_name_and_address pair of the slice"},
       'per_jurisdiction': {}}
tot = collections.Counter()
for st in JUR:
    D = os.path.join(V10, f'{st.lower()}-mental-health-federal-cms-2026q3-v10', 'bundle')
    seal = fsha(os.path.join(D, 'SHA256SUMS'))
    recs = json.load(open(os.path.join(D, 'data', 'records.json'), encoding='utf-8'))
    spine = json.load(open(os.path.join(D, 'data', 'spine.json'), encoding='utf-8'))
    roster = sorted(r['entity_id'] for r in json.load(open(os.path.join(D, 'data', 'cross_vector.json'), encoding='utf-8')) if r['view'] == 'hospital')
    assert len(set(roster)) == len(roster) and all(c in pos and pos[c]['STATE_CD'] == st for c in roster), st
    stream = f'samhsa_findtreatment_{st.lower()}_mh'
    sealed = [r for r in recs if r['stream'] == stream]
    # the raw read(s) of this jurisdiction
    files = [(SAM_WA, fsha(SAM_WA))] if st == 'WA' else [(os.path.join(SAM_DIR, m['file']), m['sha256']) for m in MAN['files'] if m['state'] == st]
    raw = []
    for p, h in files:
        assert fsha(p) == h, (st, 'a SAMHSA read does not hash to its manifest value')
        raw += [x for x in json.load(open(p, encoding='utf-8'))['rows'] if x['state'] == st]
    ident = lambda n1, n2, s1, c, z: (n1 or '', n2 or '', s1 or '', c or '', z or '')
    by_ident = collections.defaultdict(list)
    for r in sealed:
        f = r['fields']
        by_ident[ident(f['name1'], f['name2'], f['street1'], f['city'], f['zip'])].append(r['record_id'])
    raw_ident = collections.Counter(ident(x['name1'], x['name2'], x['street1'], x['city'], x['zip']) for x in raw)
    assert len(raw) == len(sealed) and all(len(by_ident[k]) == n for k, n in raw_ident.items()), (st, 'the sealed listings are not the raw read')
    rec = {r['record_id']: r for r in sealed}
    posrec = {}
    for r in recs:
        if r['stream'] in ('cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital') and r['entity_id'] in set(roster):
            assert r['entity_id'] not in posrec
            posrec[r['entity_id']] = r['record_id']
            assert all(r['fields'][k] == pos[r['entity_id']][k] for k in ('FAC_NAME', 'ST_ADR', 'ZIP_CD', 'CITY_NAME')), (st, 'a sealed POS record differs from the raw file')
    assert sorted(posrec) == roster, (st, 'a roster hospital without exactly one POS record')
    today = sorted((x['key_value'], x['record_id']) for x in spine if x['spine_id'] == 'directory')
    assert all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' and x['key_system'] == 'ccn'
               and x['entity_id'] == x['key_value'] and x['record_id'] in rec and x['name_as_listed'] == rec[x['record_id']]['fields']['name1']
               for x in spine if x['spine_id'] == 'directory'), st
    pairs = set(today)
    # every pair of the slice that meets the rule, found without the address key
    idx = collections.defaultdict(list)
    for c in roster:
        idx[(norm(pos[c]['FAC_NAME']), zip5(pos[c]['ZIP_CD']))].append(c)
    found = set()
    for r in sealed:
        f = r['fields']
        for c in idx.get((norm(f['name1']), zip5(f['zip'])), []):
            if test(f['name1'], f['street1'], f['zip'], pos[c]['FAC_NAME'], pos[c]['ST_ADR'], pos[c]['ZIP_CD'])[2] == 'public_name_and_address':
                found.add((c, r['record_id']))
    pairs |= found
    rows, cnt = [], collections.Counter()
    for c, rid in sorted(pairs):
        f = rec[rid]['fields']; p = pos[c]
        ne, shared, cls = test(f['name1'], f['street1'], f['zip'], p['FAC_NAME'], p['ST_ADR'], p['ZIP_CD'])
        cnt[cls] += 1
        rows.append({'ccn': c, 'listing_record_id': rid, 'hospital_record_id': posrec[c], 'in_v10_directory_rows': (c, rid) in set(today),
                     'name_as_source_lists': f['name1'], 'name_as_cms_lists': p['FAC_NAME'], 'street_as_source_lists': f['street1'] or '', 'zip_as_source_lists': f['zip'] or '',
                     'street_as_cms_lists': p['ST_ADR'], 'zip_as_cms_lists': p['ZIP_CD'], 'name_equal': 'yes' if ne else 'no', 'also_shared': shared, 'class': cls})
    out['per_jurisdiction'][st] = {'v10_seal': seal, 'roster_hospitals': len(roster), 'listings': len(sealed), 'v10_directory_rows': len(today),
                                   'pairs': len(rows), 'pairs_not_in_v10_rows': len(pairs - set(today)),
                                   'by_class': {k: cnt[k] for k in CLASSES},
                                   'moved_admin_to_public': sum(1 for x in rows if x['class'] == 'public_name_and_address' and x['in_v10_directory_rows']),
                                   'new_public_pairs': sum(1 for x in rows if x['class'] == 'public_name_and_address' and not x['in_v10_directory_rows']),
                                   'stay_admin': sum(cnt[k] for k in CLASSES[1:]),
                                   'listings_in_a_pair': len({x['listing_record_id'] for x in rows}), 'hospitals_in_a_pair': len({x['ccn'] for x in rows}),
                                   'also_shared': dict(sorted(collections.Counter(x['also_shared'] for x in rows).items())), 'rows': rows}
    tot.update({'v10_directory_rows': len(today), 'pairs': len(rows), 'pairs_not_in_v10_rows': len(pairs - set(today)), 'listings': len(sealed), 'roster_hospitals': len(roster)})
    tot.update({k: cnt[k] for k in CLASSES})
    tot.update({'po_box_and_zip': sum(1 for x in rows if x['also_shared'] == 'po_box_and_zip')})
out['totals'] = dict(sorted(tot.items()))
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False, sort_keys=True)
print(json.dumps(out['totals']))
print('slice, public, name-only admin, address-only admin, neither')
for st in JUR:
    b = out['per_jurisdiction'][st]['by_class']; print(st, *[b[k] for k in CLASSES])
