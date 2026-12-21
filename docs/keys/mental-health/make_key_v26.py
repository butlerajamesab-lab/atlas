#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.26 from key v0.25, recount v26 and the sealed v20 bundle. No name, no address and no
count is typed by hand: the pairs and what each shares come from key_recount_v26.py's output (read from the raw POS file and
the raw SAMHSA read) and everything else from the sealed v20 bundle's own files.

v21 changes one thing: the directory spine follows Alexander's link rule of 2026-12-21 (09:19 UTC; Prism key
explorer-link-visibility v0.2, prism 2480b13). A link between a SAMHSA listing and a roster hospital is public when the
listed name AND the street address with ZIP are both equal in the two records, as each prints them. A link on a name alone,
on an address alone, or on the old street address key alone stays behind the admin gate. So:
- each of the 6 pairs sealed in v20 gets one derived match record (stream samhsa_listing_hospital_match) that prints both
  names, both street lines, both cities and both ZIP codes, and says what is equal;
- the directory spine holds two rows per pair, one to the match record and one to the SAMHSA listing, with the same key,
  name, label and visibility; the one name-and-address pair is public, labeled name_and_address_as_listed (never
  official_id); the other five stay admin, labeled shared_detail_not_identity, with the reason name_only, address_only or
  address_key_only;
- total T67 is restated by pair, total T81 counts the pairs by what they share, report 01's directory section says so, and
  the synopsis has one line;
- the slim index and the manifest say so, name key v0.26 and supersede v20.
The 328 SAMHSA listing records and every hospital record stay byte-identical. The comparison is not loosened: SAINT is not
ST. Nothing public in v20 becomes admin.

Everything else is pinned to the sealed v20 (X132, which replaces X129).
Usage: python3 -I make_key_v26.py <key v0.25> <recount v26 output> <v20 bundle dir> <out.json> [<dry dir>]
"""
import copy, hashlib, json, os, re, shutil, sys
K = json.load(open(sys.argv[1], encoding='utf-8')); R = json.load(open(sys.argv[2], encoding='utf-8')); B20 = sys.argv[3]; OUT = sys.argv[4]
assert K['key_version'] == '0.25'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
LJ = lambda v: sha(json.dumps(v, sort_keys=True, ensure_ascii=False))
S12 = lambda h: h[:12]
SEAL20 = '779874160e9bd22978fe07e2ad47355864f2e036c7a9620769d81a98b65b138e'
NAME20 = 'wa-mental-health-facilities-cms-2026q3-v20'
L_STREAM = 'samhsa_findtreatment_wa_mh'
H_STREAMS = ['cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital']
M_STREAM = 'samhsa_listing_hospital_match'
M_RELEASE = 'SAMHSA read 2026-12-18; POS Q3 2026'
M_FIELDS = ['ccn', 'listing_record_id', 'hospital_record_id', 'name_as_source_lists', 'name_as_cms_lists', 'street_as_source_lists', 'city_as_source_lists',
            'zip_as_source_lists', 'street_as_cms_lists', 'city_as_cms_lists', 'zip_as_cms_lists', 'name_equal', 'also_shared', 'address_key_equal', 'match_basis', 'label']
PUBLIC_LABEL, ADMIN_LABEL = 'name_and_address_as_listed', 'shared_detail_not_identity'
CLASSES = {   # recount class -> what the row carries
    'public_name_and_address': {'short': 'name_and_address', 'label': PUBLIC_LABEL, 'visibility': 'public', 'visibility_reason': None,
                                'match_basis': 'the listed name and the street address with ZIP are equal in both records, as each prints them; a name and address match, not an official ID'},
    'admin_name_only': {'short': 'name_only', 'label': ADMIN_LABEL, 'visibility': 'admin', 'visibility_reason': 'name_only',
                        'match_basis': 'the listed name is equal in both records; the street address with ZIP is not'},
    'admin_address_only': {'short': 'address_only', 'label': ADMIN_LABEL, 'visibility': 'admin', 'visibility_reason': 'address_only',
                           'match_basis': 'the street address with ZIP is equal in both records; the listed names are not'},
    'neither': {'short': 'address_key_only', 'label': ADMIN_LABEL, 'visibility': 'admin', 'visibility_reason': 'address_key_only',
                'match_basis': 'only the street address key (house number, first street word, city) is equal; the listed names are not, and the street address with ZIP is not'},
}
ORDER = ['public_name_and_address', 'admin_name_only', 'admin_address_only', 'neither']
assert sha_f(os.path.join(B20, 'SHA256SUMS')) == SEAL20 == R['from_seal'] and R['rule']['classes'] == ORDER
sums = {}
for line in open(os.path.join(B20, 'SHA256SUMS'), encoding='utf-8'):
    if line.strip():
        h, p = line.rstrip('\n').split('  ', 1)
        sums[p] = h
        assert sha_f(os.path.join(B20, p)) == h, p
D20 = lambda n: json.load(open(os.path.join(B20, 'data', n + '.json'), encoding='utf-8'))
man = json.load(open(os.path.join(B20, 'manifest.json'), encoding='utf-8'))
idx = D20('slim_index'); recs = D20('records'); rsp = D20('records_spine'); spine = D20('spine')
rep = {r: open(os.path.join(B20, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B20, 'report')))}


def spine_row_id(row):
    return sha('spine|' + json.dumps({k: v for k, v in row.items() if k != 'spine_row_id'}, sort_keys=True, ensure_ascii=False))


by20 = {r['record_id']: r for r in recs}
assert [r['record_id'] for r in recs] == sorted(by20) and [r['record_id'] for r in rsp] == sorted(r['record_id'] for r in rsp)
order = []
for x in spine:
    if x['spine_id'] not in order:
        order.append(x['spine_id'])
skey = lambda x: (order.index(x['spine_id']), x['key_value'], x['entity_id'], x['record_id'])
assert spine == sorted(spine, key=skey) and all(x['spine_row_id'] == spine_row_id(x) for x in spine)
DS = K['slice']['spines']['directory']
d20 = [x for x in spine if x['spine_id'] == 'directory']
assert len(d20) == DS['rows'] == 6 == R['v20_directory_rows'] == R['pairs'] and R['pairs_not_in_v20_rows'] == 0
assert sorted((x['key_value'], x['record_id']) for x in d20) == [(x['ccn'], x['listing_record_id']) for x in R['rows']]
assert R['listings'] == DS['population_total'] and R['listings_without_address_key'] == DS['listings_without_address_key'] and R['po_box_and_zip'] == 0
roster = set(K['slice']['facility_entity_ids'])

# the 6 pairs: the match record, the two spine rows and the records_spine rows of each
rows = []
for x in R['rows']:
    L = by20[x['listing_record_id']]; H = by20[x['hospital_record_id']]; c = CLASSES[x['class']]
    assert L['stream'] == L_STREAM and H['stream'] in H_STREAMS and H['entity_id'] == x['ccn'] and x['ccn'] in roster and x['address_key_equal'] == 'yes'
    # the strings the recount read from the raw files are the strings the sealed records carry
    assert (L['fields']['name1'], L['fields']['street1'], L['fields']['city'], L['fields']['zip']) == (x['name_as_source_lists'], x['street_as_source_lists'], x['city_as_source_lists'], x['zip_as_source_lists'])
    assert (H['fields']['FAC_NAME'], H['fields']['ST_ADR'], H['fields']['CITY_NAME'], H['fields']['ZIP_CD']) == (x['name_as_cms_lists'], x['street_as_cms_lists'], x['city_as_cms_lists'], x['zip_as_cms_lists'])
    assert (x['class'] == 'public_name_and_address') == (x['name_equal'] == 'yes' and x['also_shared'] != '')
    f = {k: x[k] for k in M_FIELDS if k not in ('match_basis', 'label')} | {'match_basis': c['match_basis'], 'label': c['label']}
    assert sorted(f) == sorted(M_FIELDS)
    rid = sha(M_STREAM + '|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
    mrec = {'record_id': rid, 'stream': M_STREAM, 'release': M_RELEASE, 'entity_id': x['ccn'], 'fields': f, 'doc_id': L['doc_id'], 'layer': 'L1', 'label': c['label']}
    srows = []
    for r_ in (mrec, L):
        y = {'spine_id': 'directory', 'key_system': 'ccn', 'key_value': x['ccn'], 'entity_id': x['ccn'], 'doc_id': r_['doc_id'], 'record_id': r_['record_id'],
             'name_as_listed': L['fields']['name1'], 'label': c['label'], 'visibility': c['visibility'], 'visibility_reason': c['visibility_reason']}
        y['spine_row_id'] = spine_row_id(y)
        srows.append(y)
    rows.append({'ccn': x['ccn'], 'class': c['short'], 'listing_record_id': L['record_id'], 'hospital_record_id': H['record_id'], 'match_record_id': rid,
                 'label': c['label'], 'visibility': c['visibility'], 'visibility_reason': c['visibility_reason'], 'match_record': mrec, 'spine_rows': srows})
assert len({x['match_record_id'] for x in rows}) == 6 and not ({x['match_record_id'] for x in rows} & set(by20))
cnt = [sum(1 for x in rows if x['class'] == CLASSES[k]['short']) for k in ORDER]
assert cnt == [R['by_class'][k] for k in ORDER] == [1, 1, 3, 1]
pub = [x for x in rows if x['visibility'] == 'public']

recs21 = sorted(recs + [x['match_record'] for x in rows], key=lambda r: r['record_id'])
vis_of = {x['listing_record_id']: x for x in rows}
rsp21 = []
for r in rsp:
    if r['record_id'] in vis_of:
        assert r['visibility'] == 'admin' and r['visibility_reason'] == 'name_only'
        r = r | {'visibility': vis_of[r['record_id']]['visibility'], 'visibility_reason': vis_of[r['record_id']]['visibility_reason']}
    rsp21.append(r)
for x in rows:
    m = x['match_record']
    rsp21.append({'record_id': m['record_id'], 'doc_id': m['doc_id'], 'entity_id': m['entity_id'], 'stream': m['stream'], 'release': m['release'], 'fields': m['fields'],
                  'visibility': x['visibility'], 'visibility_reason': x['visibility_reason']})
rsp21.sort(key=lambda r: r['record_id'])
spine21 = sorted([x for x in spine if x['spine_id'] != 'directory'] + [y for x in rows for y in x['spine_rows']], key=skey)
assert len({x['spine_row_id'] for x in spine21}) == len(spine21) == len(spine) + 6 and len(rsp21) == len(rsp) + 6
cntv = lambda rr: {'public': sum(1 for x in rr if x['visibility'] == 'public'), 'admin': sum(1 for x in rr if x['visibility'] == 'admin')}

# totals: T67 restated by pair, T81 added after T80
tot = {t['id']: t for t in man['totals']}
assert [t['id'] for t in man['totals']][-1] == 'T80' and tot['T67']['value'] == [6, 6, 6] and idx['totals'] == man['totals']
T67 = dict(tot['T67'],
           what=("Explorer files (directory spine): pairs of a listing and a roster hospital kept as link rows (same street address key, or the same listed name with the "
                 "same street address and ZIP; each pair shown as its T81 class says; counted in no other total): pairs / listings / hospitals (CCN)"),
           value=[len(rows), len({x['listing_record_id'] for x in rows}), len({x['ccn'] for x in rows})], count_unit='pairs; listings; hospitals (CCN)',
           rule=("a pair is kept when the address key (Street line 1 and city) of a listing equals a roster hospital's POS ST_ADR and CITY_NAME key, or when the listing's "
                 "name and its street line with ZIP equal the hospital's as T81 compares them; a link row, never a join; each pair has two spine rows, one to its match "
                 "record and one to the listing"))
T81 = {'id': 'T81',
       'what': ("Directory pairs (T67) by what the listing and the hospital record share, each compared as printed: the same name and the same street address with ZIP "
                "(public; a name and address match, not an official ID) / the same name only (admin) / the same street address with ZIP only (admin) / the same "
                "street address key only (admin)"),
       'value': cnt, 'count_unit': 'pairs per class',
       'rule': ("name against name (SAMHSA name1, CMS FAC_NAME) and street line against street line (street1, ST_ADR), each uppercased with every run of characters other "
                "than A-Z and 0-9 read as one space and nothing else changed; ZIP by its first 5 digits; a PO box number with the same ZIP stands for the street address; "
                "a pair is public only when the name and the address are both equal, and a shared detail, not identity, in every other class"),
       'doc_ids': tot['T67']['doc_ids']}
totals21 = [T67 if t['id'] == 'T67' else t for t in man['totals']] + [T81]
fmtv = lambda v: ' / '.join(f'{x:,}' if isinstance(x, int) else str(x) for x in (v if isinstance(v, list) else [v]))
tline = lambda t: f"- {t['id']}. {t['what']}: {fmtv(t['value'])} {t['count_unit']}. Rule: {t['rule']}. " + ' '.join(f'[D:{S12(d)}]' for d in t['doc_ids'])
r01 = rep['01-record.md'].split('\n')
assert tline(tot['T67']) in r01 and tline(tot['T80']) in r01, 'the total line format does not reproduce the sealed lines'

# report 01: the T67 line, the T81 line, and the directory section's last line replaced by four
SAM, POS = (f'[D:{S12(d)}]' for d in tot['T67']['doc_ids'])
OLD_SEC = (f"- 6 listings share the street address key used in the prescriber section with 6 roster hospitals (T67). That is a shared detail, not identity: those rows are "
           f"shown only in the admin edition and count toward no total. {DS['listings_without_address_key']} listings have no street number to key on. {SAM} {POS}")
assert r01.count(OLD_SEC) == 1
SEC = [
    (f"- {T67['value'][0]} pairs of a listing and a roster hospital are kept as link rows in the explorer files (T67): {T67['value'][1]} listings and {T67['value'][2]} hospitals. "
     f"A pair is kept when the listing shares the street address key used in the prescriber section with the hospital, or when the listed name and the street address "
     f"with ZIP are the same in both records. {DS['listings_without_address_key']} listings have no street number to key on. {SAM} {POS}"),
    (f"- Pairs that print the same name and the same street address with ZIP in both records: {cnt[0]} (T81). Such a pair is a name and address match, not an official ID, "
     f"and it is shown in the public edition. Its match record prints both names, both street lines and both ZIP codes. "
     + ' '.join(f"[R:{S12(x['match_record_id'])}]" for x in pub) + f" {SAM} {POS}"),
    (f"- The other pairs are a shared detail, not identity, and are shown only in the admin edition (T81): {cnt[1]} with the same name and a different street address, "
     f"{cnt[2]} with the same street address and ZIP and a different name, {cnt[3]} with only the street address key in common. {SAM} {POS}"),
    (f"- Names and street lines are compared as printed: uppercased, with punctuation read as a space and nothing else changed, so SAINT is not ST, and a street line "
     f"with a building name added is not the same line. Every pair has a match record that prints both names, both street lines, both cities and both ZIP codes, so "
     f"each comparison can be checked from the record alone. No pair counts toward any other total. {SAM} {POS}"),
]
i67, i80, isec = r01.index(tline(tot['T67'])), r01.index(tline(tot['T80'])), r01.index(OLD_SEC)
assert i67 < i80 < isec
r01_21 = r01[:i67] + [tline(T67)] + r01[i67 + 1:i80 + 1] + [tline(T81)] + r01[i80 + 1:isec] + SEC + r01[isec + 1:]
assert len(r01_21) == len(r01) + 4

# synopsis: one line after the listings line of section 5
r00 = rep['00-synopsis.md'].split('\n')
li = [i for i, l in enumerate(r00) if l.startswith(f"- {DS['population_total']} listings in SAMHSA's treatment directory")]
assert len(li) == 1 and SAM in r00[li[0]]
SYN = (f"- {T67['value'][0]} pairs of a listing and a hospital are kept as link rows. Pairs that print the same name and the same street address with ZIP in both records: "
       f"{cnt[0]}. That is a name and address match, not an official ID, and it is shown in the public edition. The other pairs share less and are shown only in the "
       f"admin edition. {SAM} {POS}")
r00_21 = r00[:li[0] + 1] + [SYN] + r00[li[0] + 1:]

# slim index and manifest
SUP = f'{NAME20}, seal {SEAL20}'
VRULE20 = ("public unless the item rests on a single piece of evidence (Alexander's call); admin reasons: single_record, name_only, ocr_only; "
           "official records shown as published stay public. No build or decision date is written here: sealed files carry none.")
assert idx['visibility']['rule'] == VRULE20
VRULE = ("public unless the item rests on a single piece of evidence (Alexander's call); admin reasons: single_record, name_only, ocr_only, and for a directory link also "
         "address_only and address_key_only; a directory link is public only when the listed name and the street address with ZIP are both equal in the two records "
         "(a name and address match, not an official ID); official records shown as published stay public. No build or decision date is written here: sealed files carry none.")
drows = [y for x in rows for y in x['spine_rows']]
SD20 = idx['spines']['directory']
assert SD20['rows'] == 6 and SD20['official_id_rows'] == 0 and SD20['name_only_rows'] == 6 and SD20['visibility'] == {'public': 0, 'admin': 6}
SD = SD20 | {
    'rows': len(drows), 'official_id_rows': 0, 'visibility': cntv(drows),
    'name_only_rows': sum(1 for y in drows if y['visibility_reason'] == 'name_only'),
    'pairs': len(rows), 'rows_per_pair': 2, 'pairs_visibility': cntv(rows),
    'pairs_by_what_is_shared': {CLASSES[k]['short']: n for k, n in zip(ORDER, cnt)},
    'rows_by_label': {PUBLIC_LABEL: sum(1 for y in drows if y['label'] == PUBLIC_LABEL), ADMIN_LABEL: sum(1 for y in drows if y['label'] == ADMIN_LABEL)},
    'match_stream': M_STREAM,
    'row_rule': ("two rows per pair of a listing and a roster hospital, keyed by the hospital's CCN and named as SAMHSA lists the listing: one row to the pair's match "
                 "record and one to the listing record, with the same label and visibility. A pair is public, labeled name_and_address_as_listed, only when the listed "
                 "name and the street address with ZIP are both equal in the two records; that is not an official ID, so official_id_rows stays 0. Every other pair is "
                 "admin, labeled shared_detail_not_identity, with the reason name_only, address_only or address_key_only; name_only_rows counts the rows whose reason "
                 "is name_only. Count pairs, not rows."),
}
idx21 = idx | {'supersedes': SUP, 'totals': totals21, 'spines': idx['spines'] | {'directory': SD},
               'records_spine': idx['records_spine'] | {'rows': len(rsp21), 'visibility': cntv(rsp21)}, 'visibility': idx['visibility'] | {'rule': VRULE}}
assert idx['records_spine'] == {'file': 'data/records_spine.json', 'rows': len(rsp), 'visibility': cntv(rsp)}
cols = dict(man['record_columns_kept']); assert M_STREAM not in cols
M_COLS = M_FIELDS + ['(derived in this bundle: one record per directory pair, comparing the SAMHSA listing and the CMS hospital record as each prints its name and '
                     'address; the two source records are carried unchanged)']
SNOTE = man['slice_note'] + (' The directory spine (v15; its rows follow the link rule from v21) is its own population, the SAMHSA listings (T66), never added to the roster. '
                             'It holds two rows per pair of a listing and a roster hospital (T67), keyed by CCN: one to the pair\'s match record (stream '
                             'samhsa_listing_hospital_match) and one to the listing. A pair is public only when the listed name and the street address with ZIP are both '
                             'equal in the two records (T81); such a row is labeled name_and_address_as_listed, never official_id. Every other pair is admin, a shared '
                             'detail, not identity.')
MAN_MOVES = ['builder', 'scope', 'supersedes', 'record_columns_kept', 'totals', 'slice_note']
man21 = man | {'supersedes': SUP, 'totals': totals21, 'slice_note': SNOTE, 'record_columns_kept': cols | {M_STREAM: M_COLS},
               'scope': man['scope'] | {'answer_key': 'export.key.wa-mental-health-facilities-cms-2026q3 v0.26 (dry reading only; the builder writes this field)'}}

# ---------------------------------------------------------------- the key
K['key_version'] = '0.26'
K['written'] = '2026-12-21, before any v21 builder change'
K['status'] = ('Answer key v0.26 for the WA mental-health facilities bundle, written before any v21 builder change. v21 changes one thing: the directory spine follows '
               'the link rule of 2026-12-21. Each of the 6 listing and hospital pairs gets a derived match record that prints both names, both street lines, both '
               'cities and both ZIP codes; the spine holds two rows per pair; the one pair whose name and street address with ZIP are both equal is public, labeled '
               'name_and_address_as_listed; the other five stay admin (1 name only, 3 address only, 1 street address key only). T67 is restated by pair and T81 is '
               'added. The 328 listing records and every other v20 record, quote, finding, gap, law row, document, entity and report line stay as sealed.')
for t in K['expected_totals']:
    if t['id'] == 'T67':
        t.update({k: T67[k] for k in ('what', 'value', 'count_unit')})
K['expected_totals'].append({k: T81[k] for k in ('id', 'what', 'value', 'count_unit')})
SL = K['slice']
SL['records']['record_count'] = len(recs21)
SL['records']['added_after_v6'].append(M_STREAM)
SL['records']['rule'] += f'; from key v0.26 also the {len(rows)} records of {M_STREAM} (v21), derived in the bundle and not v6 records either'
SL['records_spine_rows'] = len(rsp21)
SL['visibility_expected']['spine'] = cntv(spine21)
SL['visibility_expected']['records_spine'] = cntv(rsp21)
SL['visibility_expected']['per_spine']['directory'] = cntv(drows)
pairs_sha = sha('\n'.join(sorted(f"{y['key_value']}|{y['entity_id']}|{y['record_id']}" for y in drows)))
DS['before_v26'] = {k: DS[k] for k in ('rows', 'official_id_rows', 'name_only_rows', 'pairs_sha256', 'spine_row')}
DS.update({'rows': len(drows), 'official_id_rows': 0, 'name_only_rows': SD['name_only_rows'], 'pairs': len(rows), 'rows_per_pair': 2, 'pairs_sha256': pairs_sha,
           'match_stream': M_STREAM,
           'spine_row': ('from key v0.26: two rows per pair (link_rule_v26.rows[].spine_rows), key_system ccn, key_value = entity_id = the roster CCN, one row with '
                         'record_id = the pair\'s match record and one with record_id = the listing; name_as_listed = the listing\'s name1; label, visibility and '
                         'visibility_reason by the pair\'s class (link_rule_v26.classes)'),
           'slim_index': {k: SD[k] for k in ('rows', 'official_id_rows', 'name_only_rows', 'visibility', 'pairs', 'rows_per_pair', 'pairs_visibility',
                                             'pairs_by_what_is_shared', 'rows_by_label', 'match_stream', 'row_rule')}})
DS['never'] += ['a public directory row labeled official_id', 'a pair shown in public on a name alone, an address alone or the street address key alone',
                'a comparison loosened so that near-equal names or street lines pass']
DS['section_must'] += [['name and address match, not an official ID', 'public edition'], ['SAINT is not ST'], ['match record', 'checked from the record alone']]
K['synopsis']['section_must']['## 5. Beyond the hospitals'].append(['name and address match, not an official ID', 'admin edition'])
K['link_rule_v26'] = {
    'basis': ("Alexander, 2026-12-21 09:19 UTC: a link made by a name and an address is shown in public; a link made by a name only stays behind the admin gate. "
              "The Prism lane's key explorer-link-visibility v0.2 (prism 2480b13) states it: V02 name equal AND address equal is public and the record keeps both "
              "address strings and also_shared; V04 and V09 keep name only, address only and address key only admin."),
    'compare': {
        'norm': 'uppercase; every run of characters other than A-Z and 0-9 becomes one space; trimmed; nothing else (no abbreviation is expanded, no word dropped)',
        'name_equal': "norm(listing name1) equals norm(hospital FAC_NAME), and is not empty: 'yes' or 'no'",
        'street_and_zip': 'norm(listing street1) equals norm(hospital ST_ADR), not empty, and the first 5 digits of the listing zip equal the first 5 digits of ZIP_CD (5 digits each)',
        'po_box_and_zip': ('when street_and_zip does not hold: both street lines print a PO box (P O BOX, PO BOX or POST OFFICE BOX and a number, after norm), the box '
                           'numbers are equal, and the ZIPs are equal as above'),
        'also_shared': "'street_and_zip', else 'po_box_and_zip', else ''",
        'address_key_equal': "the key's address_key (house number | street core | city) of street1 and city equals that of ST_ADR and CITY_NAME: 'yes' or 'no'",
        'city_alone': 'a city, a state or a ZIP alone is never an address match',
    },
    'pairs_kept': ('every pair of a listing and a roster hospital whose address_key_equal is yes (the v20 rows), and every pair whose name_equal is yes and whose '
                   'also_shared is not empty; nothing else. A name-only pair that the address key does not reach is not kept: it would be a new name-only lead.'),
    'classes': {c['short']: {'when': w, 'label': c['label'], 'visibility': c['visibility'], 'visibility_reason': c['visibility_reason'], 'match_basis': c['match_basis']}
                for c, w in zip((CLASSES[k] for k in ORDER), ("name_equal is yes and also_shared is not empty", "name_equal is yes and also_shared is empty",
                                                              "name_equal is no and also_shared is not empty", "name_equal is no and also_shared is empty"))},
    'class_order': [CLASSES[k]['short'] for k in ORDER],
    'pairs_by_class': dict(zip([CLASSES[k]['short'] for k in ORDER], cnt)),
    'match_record': {
        'stream': M_STREAM, 'release': M_RELEASE, 'layer': 'L1', 'fields': M_FIELDS,
        'entity_id': 'the roster CCN (an entity the bundle already holds; no entity is added)',
        'doc_id': "the SAMHSA read's document, as the listing's",
        'label': 'the class label, also the top-level label of the record',
        'field_rule': ('ccn, listing_record_id and hospital_record_id name the pair; the four *_as_source_lists strings are the listing record\'s name1, street1, city '
                       'and zip, and the four *_as_cms_lists strings are the hospital record\'s FAC_NAME, ST_ADR, CITY_NAME and ZIP_CD, each exactly as the sealed '
                       'record carries it; name_equal, also_shared and address_key_equal by compare; match_basis and label by the class'),
        'id_rule': "record_id = sha256 of 'samhsa_listing_hospital_match|' + the fields as JSON with sorted keys (the bundle core's rule)",
        'listing_stream': L_STREAM, 'hospital_streams': H_STREAMS,
        'source_records': 'the 328 listing records and the hospital records are byte-identical to v20; the match record is the only new record',
    },
    'rows': [{k: v for k, v in x.items()} for x in rows],
    'spine': {'rows': len(drows), 'rows_per_pair': 2, 'public_rows': cntv(drows)['public'], 'admin_rows': cntv(drows)['admin'],
              'row_rule': ('each pair has exactly two directory rows, its spine_rows: same key_system ccn, key_value = entity_id = ccn, same name_as_listed (the '
                           "listing's name1), same label, visibility and visibility_reason; one points to the match record, one to the listing"),
              'records_spine_rule': ('records_spine.json holds each match record and each paired listing once, with the pair\'s visibility and visibility_reason; '
                                     'the listing keeps its own entity_id and fields')},
    'report_01': {'t67_line': tline(T67), 't81_line': tline(T81), 'section_lines': SEC,
                  'rule': ("the T67 line is t67_line; t81_line follows the T80 line; in the section 'Treatment directory listings (SAMHSA), their own population "
                           "(T66, T67)' the last line of v20 is replaced by section_lines, in order; nothing else moves")},
    'synopsis_line': SYN,
    'synopsis_rule': "in '## 5. Beyond the hospitals', synopsis_line follows the line that begins with the listings count; nothing else moves",
    'slim_index': {'spines_directory_without_population_ids': {k: v for k, v in SD.items() if k != 'population_ids'}, 'records_spine': idx21['records_spine'],
                   'visibility_rule': VRULE, 'population_ids_note': 'the population ids are as X95 checks them; they are v20\'s'},
    'recount': ('key_recount_v26.py (reads the raw POS file and the raw SAMHSA read of 2026-12-18; reproduces the v20 rows from the address key and finds no '
                f"name-and-address pair outside them): {R['pairs']} pairs, by class {cnt}; {R['po_box_and_zip']} PO box matches"),
    'same_rule_as': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.14 (every state; key_recount_us_v0.14.py states the same tests)',
    'prism_counts': 'explorer-link-visibility v0.2, V11: 6 pairs = 1 public (CCN 500026) + 1 name-only + 3 address-only + 1 address-key-only',
}
K['slice']['checker_note_v26'] = ("the shared checker's check 3 allowed only the admin reasons single_record, name_only and ocr_only; from 2026-12-21 it also allows "
                                  "address_only and address_key_only (Prism key explorer-link-visibility v0.2, row_format); nothing else in it changes")

K['retired_traps'] += [{'id': 'X129', 'replaced_by': 'X132',
                        'why': ('X129 checked v20 against v19 with spine, records_spine, the slim index, the totals and reports 00 and 01 pinned; v21 moves each of '
                                'them by design (the directory link rule). X132 checks v21 against v20: each moved file must hold exactly the keyed content, and '
                                'everything else must equal v20. v20 passed X129 under v0.25 (269 of 269 and its own grade file).')}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] != 'X129']
n_ = 0
for t in K['traps_must_not_appear']:
    if t['id'] == 'X97':
        t['trap'] = 'A listing joined to a hospital, or a directory row shown against the link rule (D03, D04; link rule V02, V04, V09)'
        t['check'] += (' [v0.26: spine.json has exactly 12 directory rows, two per pair, equal to link_rule_v26.rows[].spine_rows (pair set pairs_sha256): one to the '
                       "match record and one to the listing, each key_system ccn, key_value = entity_id = a roster CCN, name_as_listed = the listing's name1; the "
                       'label, visibility and reason are the class\'s: 2 public rows labeled name_and_address_as_listed with no reason, 10 admin rows labeled '
                       'shared_detail_not_identity with reason name_only, address_only or address_key_only; slim_index spines.directory equals '
                       'link_rule_v26.slim_index.spines_directory_without_population_ids (the population ids stay as X95 checks them); records_spine carries the 6 match records and the 6 listings with their pair\'s visibility; '
                       'T67 as restated; every listing keeps label self_reported_to_samhsa_not_joined]'); n_ += 1
    if t['id'] == 'X21':
        t['check'] += (' [v0.26: the SAMHSA records are the listing records (stream samhsa_findtreatment_wa_mh); the derived match records of link_rule_v26 are '
                       'keyed to the CCN of their pair by design, and no finding cites a listing or a match record]'); n_ += 1
    if t['id'] in ('X70', 'X71'):
        t['check'] += (' [v0.26: an admin directory row, and its records_spine rows, may carry the reason address_only or address_key_only as well as name_only; '
                       'the counts are slice.visibility_expected and slice.records_spine_rows]'); n_ += 1
    if t['id'] == 'X98':
        t['check'] += ' [v0.26: section_must also holds the name-and-address line, the SAINT is not ST line and the match record line]'; n_ += 1
assert n_ == 5
K['traps_must_not_appear'] += [
    {'id': 'X132', 'trap': 'Anything besides the directory link rule moving in v21',
     'check': ('SHA256SUMS lists exactly the files v20 lists; contradictions, cross_vector, documents, entities, findings, gaps, law, quotes and routing are '
               "byte-identical to v20's; records, records_spine and spine hold exactly the keyed content (unchanged_v26.content_sha256), and every v20 record is in "
               "records.json unchanged; the slim index equals v20's apart from supersedes, totals, spines.directory, records_spine and visibility.rule, each as keyed; "
               "reports 02, 03 and 04 are byte-identical and reports 00 and 01 are the keyed text; the manifest's totals are v20's with T67 restated and T81 added, "
               "the manifest without manifest_moves equals v20's, its scope without answer_key equals v20's, its record_columns_kept without the match stream equals "
               "v20's, and its match stream entry, slice_note and supersedes are as keyed")},
    {'id': 'X133', 'trap': 'A match record that does not say what the two records print, or a pair shown in public without both a name and an address match',
     'check': ('stream samhsa_listing_hospital_match holds exactly the 6 keyed records; each follows the id rule, has entity_id = its ccn, carries exactly the match '
               'fields, and its eight *_as_*_lists strings equal the fields of the listing record and the hospital record it names, both in this bundle; name_equal, '
               'also_shared and address_key_equal equal what this grader computes from those strings by link_rule_v26.compare; label and match_basis are the '
               "class's. A directory row is public if and only if its pair's record says name_equal yes and also_shared not empty; no directory row is labeled "
               'official_id; T81 equals the pairs counted by class from the records')},
    {'id': 'X134', 'trap': 'A pair left out, or a pair kept that the rule does not keep',
     'check': ('comparing every listing record with every roster hospital record in this bundle by link_rule_v26.compare: the pairs whose address key is equal, '
               'together with the pairs whose name and address are both equal, are exactly the 6 keyed pairs; every pair whose name and address are both equal is '
               'public; no pair equal on a name alone, an address alone or the address key alone is public')}]

K['unchanged_v26'] = {
    'from_bundle': NAME20, 'from_seal': SEAL20,
    'files_in_sha256sums': sorted(sums),
    'data_file_sha256': {n: sums[f'data/{n}.json'] for n in ('contradictions', 'cross_vector', 'documents', 'entities', 'findings', 'gaps', 'law', 'quotes', 'routing')},
    'content_sha256': {'records': LJ(recs21), 'records_spine': LJ(rsp21), 'spine': LJ(spine21)},
    'content_rule': "sha256 of the file's parsed JSON written again with sorted keys and no ASCII escaping (the list order is part of it)",
    'v20_records': len(recs), 'v20_records_content_sha256': LJ(recs),
    'v20_records_rule': 'records.json without the match stream is the v20 records list: same count, same content hash',
    'v20_file_sha256_of_moved': {p: sums[p] for p in ('data/records.json', 'data/records_spine.json', 'data/spine.json', 'data/slim_index.json', 'manifest.json',
                                                     'report/00-synopsis.md', 'report/01-record.md')},
    'slim_index_moves': ['supersedes', 'totals', 'spines', 'records_spine', 'visibility'],
    'slim_index_rest_sha256': LJ({k: v for k, v in idx.items() if k not in ('supersedes', 'totals', 'spines', 'records_spine', 'visibility')}),
    'slim_index_other_spines_sha256': LJ({k: v for k, v in idx['spines'].items() if k != 'directory'}),
    'slim_index_visibility_without_rule_sha256': LJ({k: v for k, v in idx['visibility'].items() if k != 'rule'}),
    'slim_index_content_sha256': LJ(idx21),
    'supersedes': SUP,
    'report_sha256': {r: sha(t) for r, t in rep.items() if r not in ('00-synopsis.md', '01-record.md')} | {'00-synopsis.md': sha('\n'.join(r00_21)), '01-record.md': sha('\n'.join(r01_21))},
    'report_rules': {'02': 'byte-identical', '03': 'byte-identical', '04': 'byte-identical',
                     '00': "v20's text with link_rule_v26.synopsis_line added after the listings line of section 5; nothing else",
                     '01': "v20's text with the T67 line restated, the T81 line added after T80, and the directory section's last line replaced by link_rule_v26.report_01.section_lines; nothing else"},
    'totals_sha256': LJ(totals21),
    'totals_rule': "v20's totals with T67 restated (what, value, count_unit, rule) and T81 added last; every other total as sealed",
    'totals_without_T67_T81_sha256': LJ([t for t in man['totals'] if t['id'] != 'T67']),
    'manifest_moves': MAN_MOVES,
    'manifest_rest_sha256': LJ({k: v for k, v in man.items() if k not in MAN_MOVES}),
    'manifest_scope_rest_sha256': LJ({k: v for k, v in man['scope'].items() if k != 'answer_key'}),
    'manifest_record_columns_rest_sha256': LJ(cols),
    'manifest_match_columns': M_COLS,
    'manifest_slice_note': SNOTE,
    'manifest_answer_key_must_name': 'v0.26',
    'rule': ('v21 = v20 with the one change: the directory spine follows the link rule. records.json holds v20\'s records and the 6 match records; '
             'records_spine.json holds v20\'s rows with the 6 paired listings given their pair\'s visibility, and the 6 match records; spine.json holds v20\'s rows '
             'of the other spines and the 12 keyed directory rows, in the builder\'s order'),
}
K['decision_v26'] = {
    'basis': ("Alexander's link rule (2026-12-21 09:19 UTC): a link made by a name and an address is shown in public; a link made by a name only stays behind the "
              "admin gate. Prism key explorer-link-visibility v0.2 (prism 2480b13) sets the row format and carries this lane's counts (V11)."),
    'one_change': ('the directory spine: a match record per pair, two rows per pair, the one name-and-address pair public and the other five admin with a reason '
                   'that says what they share; T67 restated by pair, T81 added; the section lines and one synopsis line'),
    'not_changed': ('every v20 record (the 328 listings and the hospital records byte-identical), quote, finding, gap, law row, document and entity; the facility '
                    'roster; the other six spines; nothing public in v20 becomes admin; the comparison is not loosened'),
    'moves_admin_to_public': '1 pair (CCN 500026: the listed name, street line and ZIP are equal in both records)',
    'stays_admin': '5 pairs: 1 name only (500015), 3 address only (500024, 500041, 500054), 1 street address key only (504002)',
    'reasons_note': ('v20 gave every directory row the reason name_only, the shared vocabulary\'s only reason for a link on a listed detail; v21 names the detail: '
                     'name_only, address_only, address_key_only'),
}
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('written v0.26: pairs', len(rows), 'by class', cnt, 'traps', len(K['traps_must_not_appear']), 'records', len(recs21), 'spine', len(spine21), cntv(spine21),
      'records_spine', len(rsp21), cntv(rsp21))
if len(sys.argv) > 5:   # scratch aid only: v20 with the expected moved files laid over it, for a dry reading of this key by the grader before any build
    d = sys.argv[5]
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(B20, d)
    for n, v in (('records', recs21), ('records_spine', rsp21), ('spine', spine21), ('slim_index', idx21)):
        json.dump(v, open(os.path.join(d, 'data', n + '.json'), 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
    json.dump(man21, open(os.path.join(d, 'manifest.json'), 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
    open(os.path.join(d, 'report', '01-record.md'), 'w', encoding='utf-8').write('\n'.join(r01_21))
    open(os.path.join(d, 'report', '00-synopsis.md'), 'w', encoding='utf-8').write('\n'.join(r00_21))
