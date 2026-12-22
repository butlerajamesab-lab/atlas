#!/usr/bin/env python3
"""Write WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json: key v0.4 carried item for item, with one addition.

The one addition: the Washington rows of BIA's own listing of designated ICWA agents (the "Find Agent" map application that
bia.gov links, data last edited 2026-10-28), each as BIA prints it. It is the only text source for who the agents are now:
the Federal Register list in force (91 FR 30665) prints its entries as page images.

Run:  python3 -I make_key_v0_5.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.4.json <bia_download_dir> WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json

The rows below are read from the layer's Esri JSON copy (agents_layer0_all.json).
The separate recount (tribal_icwa_key_recount_v5_bia_agents.py) reads the GeoJSON copy and BIA's companion table instead, with its own code.
Written before any builder code reads the listing.
"""
import copy
import csv
import datetime
import hashlib
import json
import os
import sys

old = json.load(open(sys.argv[1], encoding='utf-8'))
D = sys.argv[2]
K = copy.deepcopy(old)
K['key_version'] = '0.5'
K['status'] = ("answer key for the Washington proof set; v0.5 adds the Washington rows of BIA's own current listing of designated ICWA agents, as BIA prints them. "
               'Written before any builder code reads the listing.')
K['supersedes'] = 'WA_TRIBAL_HEALTH_ICWA_KEY v0.4 (every v0.4 item is carried unchanged except the ones named in changed_from_v0_4)'
K['decided'] = old['decided'] + [
    {'when': '2026-12-21T11:58Z', 'who': 'Alexander (approval cards)',
     'what': "Allowed www.arcgis.com and services1.arcgis.com so that BIA's public listing of designated ICWA agents could be read."}]

load = lambda n: json.load(open(os.path.join(D, n), encoding='utf-8'))
norm = lambda v: '' if v is None else ' '.join(str(v).split())
meta, layer, count = load('agents_layer0_meta.json'), load('agents_layer0_all.json'), load('agents_layer0_count.json')
attrs = [f['attributes'] for f in layer['features']]
edited = datetime.datetime.fromtimestamp(meta['editingInfo']['dataLastEditDate'] / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
PRINTED = ['Name', 'ICWA_Designated_Agent', 'ICWA_Contact_Title', 'ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax', 'ICWA_Email_1', 'ICWA_Email_2',
           'ICWA_Street_1', 'ICWA_Street_2', 'ICWA_City', 'ICWA_State', 'ICWA_Zip_Code', 'Tribe_Affiliations']
wa = sorted((a for a in attrs if norm(a['ICWA_State']) == 'WA'), key=lambda a: a['OBJECTID'])
listed = [{'objectid': a['OBJECTID']} | {f: norm(a[f]) for f in PRINTED} for a in wa]
fingerprint = hashlib.sha256(json.dumps(listed, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
fill = {f: sum(1 for r in listed if r[f]) for f in PRINTED}
receipt = list(csv.DictReader(open(os.path.join(D, 'RECEIPT.tsv'), encoding='utf-8'), delimiter='\t'))
exp_item, layer_item = load('exp_item.json'), load('layer_item.json')
page, exp_data, webmap = (open(os.path.join(D, n), encoding='utf-8', errors='replace').read() for n in ('bia_icwa_page.html', 'exp_data.json', 'webmap_data.json'))
APP, MAP, ORG = '3381f279c3fa4b43bc2495eaddfee786', '129c9d43bd914ab4bf60a944dda64490', 'UxqqIfhng71wUT9x'

# what was typed from reading the rows (the asserts stop this script if the files say otherwise)
assert len(attrs) == 585 == count['count'] and not layer.get('exceededTransferLimit') and len({a['OBJECTID'] for a in attrs}) == 585
assert edited == '2026-10-28T15:53Z'
assert len(listed) == 29 and len({r['Name'] for r in listed}) == 29
assert {norm(a['State_Full']) for a in wa} == {'Washington'} and {norm(a['Primary_Region']) for a in wa} == {'Northwest'}
assert not [a for a in attrs if norm(a['State_Full']) == 'Washington' and norm(a['ICWA_State']) != 'WA']
assert sum(1 for a in attrs if norm(a['Primary_Region']) == 'Northwest') == 45
assert fill['ICWA_Designated_Agent'] == 29 and fill['ICWA_Fax'] == 26 and fill['ICWA_Email_1'] == 29, fill
assert APP in page and MAP in exp_data and f'{ORG}/arcgis/rest/services/ICWA_Designated_Agents/FeatureServer/0' in webmap
assert exp_item['access'] == layer_item['access'] == 'public' and exp_item['orgId'] == layer_item['orgId'] == ORG
assert all(r['http'] == '200' and hashlib.sha256(open(os.path.join(D, r['file']), 'rb').read()).hexdigest() == r['sha256'] for r in receipt) and len(receipt) == 15

K['expected_totals']['T19_bia_agent_listing_wa'] = {
    'source': "Bureau of Indian Affairs, \"ICWA Designated Agents\" (the layer behind the \"Find Agent\" map application that bia.gov/bia/ois/dhs/icwa links)",
    'source_file': 'agents_layer0_all.json (Esri JSON copy), sha256 ' + hashlib.sha256(open(os.path.join(D, 'agents_layer0_all.json'), 'rb').read()).hexdigest(),
    'fetched': '2026-12-21',
    'data_last_edited': edited,
    'what_the_2026_notice_says_of_it': 'the ICWA Designated Agent List will also be available on the Indian Affairs.gov website at https://www.bia.gov/bia/ois/dhs/icwa and will be updated every three months (91 FR 30665)',
    'rows': 585,
    'northwest_region_rows': 45,
    'washington_rows': 29,
    'washington_rule': "a row whose address state (ICWA_State), as BIA prints it, is WA; nothing else decides it. BIA's own State_Full field says Washington on the same 29 rows and on no other row",
    'row_unit': "a row of the listing (BIA's OBJECTID): one tribe, with its agent, title, two phones, fax, two e-mail addresses and mailing address",
    'printed_fields': PRINTED,
    'print_rule': 'each field is printed as BIA prints it: spelling and wording untouched; only leading and trailing spaces and line breaks inside a value are removed; an empty field is shown as empty',
    'field_fill': fill,
    'listed_rows': listed,
    'rows_fingerprint_sha256': fingerprint,
    'rows_fingerprint_of': 'the 29 rows in OBJECTID order, the 14 printed fields plus OBJECTID, values under the print rule, as compact sorted-key JSON in UTF-8',
    'provenance': {
        'bia_page_links_application': APP, 'application_title': exp_item['title'], 'application_owner': exp_item['owner'], 'application_access': exp_item['access'],
        'application_names_web_map': MAP, 'web_map_names_layer': [ORG, 'ICWA_Designated_Agents'], 'layer_owner': layer_item['owner'], 'layer_access': layer_item['access'],
        'receipt_rows': len(receipt),
        'must_hold': ['the page on www.bia.gov links the application', 'the application names the web map', 'the web map names the layer',
                      'the layer is in the same ArcGIS organization as the application', 'the count endpoint, the JSON copy and the GeoJSON copy agree on the row count',
                      "BIA's companion table holds the same 29 Washington rows, field for field", 'every receipt hash matches the stored file'],
    },
}

K['expected_findings'].append({
    'id': 'F11',
    'title': "Washington rows in BIA's own current listing of designated ICWA agents",
    'duty_holder': 'none (record fact)',
    'edition': 'public',
    'facts': {'rows': 585, 'washington_rows': 29, 'data_last_edited': edited, 'rows_with_a_fax': fill['ICWA_Fax'], 'rows_with_a_second_email': fill['ICWA_Email_2']},
    'join': "BIA's row number (OBJECTID) only; no row is matched by tribe name or address to the 2025 Federal Register list or to any other file",
    'must_say': [
        "this is BIA's own listing, the one bia.gov links as \"Find Agent\"; its data was last edited on 2026-10-28 and it was read on 2026-12-21",
        'it is a live view edited in place: the saved copy is the reference, and the listing may have changed since',
        "Washington's law sends notice to the tribal agent as published by BIA in the Federal Register (RCW 13.38.070); the Federal Register list in force (91 FR 30665) prints its entries as page images and is not read here, so nothing here says this listing and that list agree",
        'each row is printed as BIA prints it; the agent and the title are two fields in BIA\'s listing and are printed as two',
        'the listing is a directory: it is not a finding about any tribe, tribal program or person',
        'the 2025 Federal Register list is shown after it as a separate table; the two are not matched row to row, and no change between them is stated',
    ],
})

G = {g['id']: g for g in K['expected_gaps_must_name']}
g12_was = G['G12']['gap']
K['expected_gaps_must_name'] = [g for g in K['expected_gaps_must_name'] if g['id'] != 'G12']
K['closed_gaps'] = old['closed_gaps'] + [{'id': 'G12', 'was': g12_was, 'closed': '2026-12-21: fetched from the cloud workspace with certificate checking on, after Alexander allowed the two hosts; 15 files with a receipt, every hash rechecked after the copy into the project'}]
G['G11']['gap'] = ("Each tribe's designated ICWA agent under the Federal Register list in force (91 FR 30665) is not carried: that list is page images. BIA's own current listing is carried instead. "
                   'Blocks any statement that a row of the listing is what the Federal Register list in force prints.')
K['expected_gaps_must_name'].append({
    'id': 'G13',
    'gap': "BIA publishes no dated release of its listing: it is a view edited in place (last edit 2026-10-28). Blocks any statement about when a row changed, and any statement of change between the 2025 list and the listing."})

K['privacy_rules'][3] = ("A tribal leader's or designated agent's name is printed only as a government document prints it. v0.5 prints the agent and title fields of BIA's own listing, and the agent cell of the 2025 Federal Register list, "
                         'for the Washington rows only, each labeled with its source and date.')
X = {t['id']: t for t in K['traps_must_not_appear']}
X['X25']['trap'] = "a row of BIA's listing or an entry of the 2025 list matched by tribe name or address to each other, to a row of IHS's list, a DCYF figure, a Lighthouse record or any other record"
K['traps_must_not_appear'] += [
    {'id': 'X28', 'trap': "a row of BIA's listing presented as what the Federal Register list in force prints, or printed without its last-edit date and the date it was read"},
    {'id': 'X29', 'trap': "a statement that an agent changed, stayed, left or was replaced, drawn from comparing the 2025 list with BIA's listing"},
    {'id': 'X30', 'trap': "a row of BIA's listing whose address state is not WA, or any field of a row that differs from BIA's print under the print rule"},
]
K['changed_from_v0_4'] = {
    'expected_totals': ['T19_bia_agent_listing_wa (new)'],
    'expected_findings': ['F11 (new, public, a directory)'],
    'gaps': ['G12 closed (the listing is fetched)', 'G11 reworded', 'G13 new (no dated release of the listing)'],
    'privacy_rules': ['rule 4 reworded'],
    'traps': ['X25 reworded (it now names the listing too)', 'X28, X29, X30 new'],
    'decided': ['one entry added: the two hosts allowed'],
    'replaced_text': {'G11': next(g['gap'] for g in old['expected_gaps_must_name'] if g['id'] == 'G11'), 'privacy rule 4': old['privacy_rules'][3],
                      'X25': next(t['trap'] for t in old['traps_must_not_appear'] if t['id'] == 'X25')},
}
K['carried_unchanged_from_v0_4'] = ('every expected_totals group, T18 included; F01 to F10; every law row; scope; gaps G02 to G10; privacy rules 1 to 3 and 5 to 7; '
                                    'traps X01 to X24, X26 and X27; cover_page; seal_checks; expected_end_condition')

# carry check: everything in v0.4 not named above is the same
same = lambda p, q: json.dumps(p, sort_keys=True) == json.dumps(q, sort_keys=True)
assert all(same(v, K['expected_totals'][k]) for k, v in old['expected_totals'].items()) and len(K['expected_totals']) == len(old['expected_totals']) + 1
F = {f['id']: f for f in K['expected_findings']}
assert all(same(f, F[f['id']]) for f in old['expected_findings']) and len(F) == len(old['expected_findings']) + 1
G2 = {g['id']: g for g in K['expected_gaps_must_name']}
assert all(same(g, G2[g['id']]) for g in old['expected_gaps_must_name'] if g['id'] not in ('G11', 'G12')) and 'G12' not in G2
assert all(same(t, X[t['id']]) for t in old['traps_must_not_appear'] if t['id'] != 'X25')
assert [old['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)] == [K['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)]
for k in ('expected_law', 'scope', 'seal_checks', 'expected_end_condition', 'cover_page', 'changed_from_v0_2', 'carried_unchanged_from_v0_2', 'changed_from_v0_3', 'carried_unchanged_from_v0_3',
          'key_id', 'written', 'written_before_run'):
    assert same(old.get(k), K.get(k)), k
assert same(old['decided'], K['decided'][:-1]) and same(old['closed_gaps'], K['closed_gaps'][:-1])

json.dump(K, open(sys.argv[3], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('key v0.5 written;', len(listed), 'Washington rows; fingerprint', fingerprint, '; fill', fill)
