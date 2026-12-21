#!/usr/bin/env python3
"""Write WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json: key v0.2 carried item for item, with one change.

The one change: every active Washington row of IHS's facility list is listed in the public edition as IHS prints it,
tribally run clinics included, with the contact name, phone and e-mail IHS prints for the row.

Run:  python3 -I make_key_v0_3.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json <ihs_download_dir> WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json

The Washington rows below are read from the layer's Esri JSON copy (ITU_Health_Facilities_View_layer0_all.json).
The separate recount (tribal_icwa_key_recount_v3_ihs.py) reads the GeoJSON copy instead, with its own code.
Written before any builder code prints a tribally marked row or a contact field.
"""
import collections
import copy
import hashlib
import json
import os
import sys

old = json.load(open(sys.argv[1], encoding='utf-8'))
IHS_DIR = sys.argv[2]
K = copy.deepcopy(old)
K['key_version'] = '0.3'
K['status'] = ("answer key for the Washington proof set; v0.3 lists every Washington row of IHS's facility list in the public edition, with the contact IHS prints. "
               'Written before any builder code prints a tribally marked row or a contact field.')
K['supersedes'] = 'WA_TRIBAL_HEALTH_ICWA_KEY v0.2 (every v0.2 item is carried unchanged except the ones named in changed_from_v0_2)'
K['decided'] += [
    {'when': '2026-12-21T08:59Z', 'who': 'Alexander (project chat)',
     'what': 'The tribal cards inside Route to Recognition / Recognition Atlas "are to be pulled directly from each of the unrepresented tribal homepages. As a stand in for the Tribe\'s own words, '
             'gated for tribal council approval and/or adjustment. The rest of the tribal stuff should remain public view because it\'s to help people who are in that lane."'},
    {'when': '2026-12-21T09:13Z', 'who': 'Alexander (elder-care thread, applies to every lane)',
     'what': '"in order to be able to correctly connect the integration of across the vectors, we have to have all the involved people, i.e. the owners, the board members. In order to see the full picture, '
             'you have to have all the names. We\'re not hiding the people\'s names who are already called out in the government documentation."'},
    {'when': '2026-12-21T09:55Z', 'who': 'Alexander (decision card)',
     'what': 'Chose "List clinics; findings ask first": the packet lists all 68 IHS rows in the public edition, tribal clinics included. A finding about a tribe\'s own program still comes to him first. '
             'The three items already readable in the public Atlas repository stay as they are.'},
]
K['decided'][0] = dict(K['decided'][0], narrowed='2026-12-21T09:55Z: the hold now covers findings about a tribal government\'s own program only; the clinic list is public.')

# ---- the Washington rows, read from the Esri JSON copy
PRINTED = ['ASUFAC', 'FACILITY_NAME', 'FACILITY_ALIAS', 'FHC_Facility_Type', 'SERVICE_TYPE', 'PHYSICAL_STREET', 'CITY', 'ZIP', 'COUNTY', 'SERVICE_UNIT', 'TRIBAL_ENTITY',
           'ITU_CODE', 'OPERATED_BY', 'LOCATION_TYPE', 'PHONE', 'FAX', 'HOURS', 'POC_NAME', 'POC_EMAIL', 'WEBSITE_URL']
norm = lambda v: '' if v is None else ' '.join(str(v).split())
ITU = {'I': 'IHS', 'T': 'Tribal', 'U': 'Urban', 'N': 'Non-IHS'}
GOV = {'IHS': 'IHS', 'Title 5 Tribal 638': 'Tribal', 'Title 1 Tribal': 'Tribal', 'Self-Governance': 'Tribal', 'Urban': 'Urban', 'Non-IHS': 'Non-IHS'}
attrs = [f['attributes'] for f in json.load(open(os.path.join(IHS_DIR, 'ITU_Health_Facilities_View_layer0_all.json'), encoding='utf-8'))['features']]
wa = sorted((a for a in attrs if norm(a['STATE']) == 'WA'), key=lambda a: (a['ASUFAC'], a['OBJECTID_1']))


def run_by(a):
    three = {ITU.get(a['ITU_CODE']), norm(a['OPERATED_BY']) or None, GOV.get(a['LOCATION_TYPE'])}
    return three.pop() if len(three) == 1 else 'fields disagree'


canon = [{f: norm(a[f]) for f in PRINTED} | {'OBJECTID_1': a['OBJECTID_1']} for a in wa]
fingerprint = hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
listed = [{'objectid': a['OBJECTID_1'], 'asufac': a['ASUFAC'], 'name_as_ihs_prints': norm(a['FACILITY_NAME']), 'alias_as_ihs_prints': norm(a['FACILITY_ALIAS']),
           'facility_type': norm(a['FHC_Facility_Type']), 'city': norm(a['CITY']), 'itu_code': a['ITU_CODE'], 'operated_by': norm(a['OPERATED_BY']), 'governance_type': a['LOCATION_TYPE'],
           'run_by': run_by(a), 'tribal_entity_as_ihs_prints': norm(a['TRIBAL_ENTITY']), 'contact_name_as_ihs_prints': norm(a['POC_NAME']),
           'contact_email_field_as_ihs_prints': norm(a['POC_EMAIL'])} for a in wa]
rb = collections.Counter(x['run_by'] for x in listed)
urban_orgs = sorted({x['tribal_entity_as_ihs_prints'] for x in listed if x['run_by'] == 'Urban'})

# what was typed from reading the rows (the asserts stop this script if the file says otherwise)
assert len(listed) == 68 and len({x['asufac'] for x in listed}) == 55 and len({x['objectid'] for x in listed}) == 68
assert dict(rb) == {'IHS': 3, 'Tribal': 57, 'Urban': 4, 'fields disagree': 4}
assert urban_orgs == ['Seattle Indian Health Board', 'The Native Project']
assert sum(1 for x in listed if x['contact_name_as_ihs_prints']) == 33 and sum(1 for x in listed if x['contact_email_field_as_ihs_prints']) == 35
DISAGREE = [(663, '757532'), (517, '757630'), (291, '757830'), (1047, '758161')]
assert sorted((x['objectid'], x['asufac']) for x in listed if x['run_by'] == 'fields disagree') == sorted(DISAGREE)

T15 = K['expected_totals']['T15_ihs_wa']
T15_old = copy.deepcopy(T15)
T15.update({
    'listing_rule': "every active Washington row of IHS's facility list is listed in the public edition as IHS prints it, whoever runs the site (Alexander, 2026-12-21 09:55 UTC)",
    'row_unit': 'a row of the list (IHS OBJECTID_1); 68 rows are 55 distinct facility IDs (ASUFAC), so a row is a site or service line, not always a separate facility',
    'printed_fields': PRINTED,
    'print_rule': 'each field is printed as IHS prints it: spelling and wording untouched; only leading and trailing spaces and line breaks inside a value are removed; an empty field is shown as empty',
    'run_by_rule': "'run by' is what ITU_CODE, OPERATED_BY and LOCATION_TYPE all say for that row; where they do not all say the same, the row says 'fields disagree' and all three are printed",
    'run_by': dict(sorted(rb.items())),
    'listed_rows': listed,
    'rows_fingerprint_sha256': fingerprint,
    'rows_fingerprint_of': 'the 68 rows in (ASUFAC, OBJECTID_1) order, the 20 printed fields plus OBJECTID_1, values under the print rule, as compact sorted-key JSON in UTF-8',
    'field_fill': {f: sum(1 for c in canon if c[f]) for f in PRINTED},
    'rows_where_fields_disagree': [{'objectid': x['objectid'], 'asufac': x['asufac'], 'itu_code': x['itu_code'], 'operated_by': x['operated_by'], 'governance_type': x['governance_type']}
                                   for x in listed if x['run_by'] == 'fields disagree'],
    'contact': {'rows_with_a_contact_name': 33, 'distinct_contact_names': len({x['contact_name_as_ihs_prints'] for x in listed if x['contact_name_as_ihs_prints']}),
                'rows_with_a_value_in_the_email_field': 35,
                'email_field_values_that_are_not_an_email_address': sum(1 for x in listed if x['contact_email_field_as_ihs_prints'] and '@' not in x['contact_email_field_as_ihs_prints']),
                'note': 'a contact is printed as IHS prints it, including where the name field holds a role (for example a desk or team) and where the e-mail field holds a phone number'},
    'urban_indian_organizations': urban_orgs,
    'urban_rows': 4,
})

F = {f['id']: f for f in K['expected_findings']}
F06_old, F08_old, F09_old = copy.deepcopy(F['F06']), copy.deepcopy(F['F08']), copy.deepcopy(F['F09'])
F['F06']['admin_only'] = {
    'hca_operator_types_by_colour': ("visual read, single source. Beside IHS's list, by place name only (not a join; admin, reason name_only): of the 4 labels read as IHS-operated, Nespelem stands beside "
                                     "ASUFAC 707110 and Yakama beside 707610, rows that all three operator fields mark IHS; Omak stands beside 707180 and 757130, and Wellpinit beside the two rows of "
                                     "758150, rows that all three fields mark tribal. Status stays candidate: nothing is concluded about who runs any site."),
    'not_read_in_this_version': "the labels HCA's map colours as tribe-operated clinics were not read; only the eight labels of T07 are carried",
}
F['F08'].update({
    'title': "Washington sites in IHS's own facility list",
    'facts': {'wa_rows': 68, 'wa_distinct_asufac': 55, 'listed_rows': 68, 'run_by': dict(sorted(rb.items())), 'counted_not_listed': 0, 'wa_hospitals': 0,
              'rows_with_a_contact_name': 33, 'urban_indian_organizations': 2},
    'join': 'IHS facility ID (ASUFAC) and row number only; no name or address match to any other file',
    'must_say': ["every active Washington row of IHS's list is listed, as IHS prints it, whoever runs the site (decided 2026-12-21 09:55 UTC)",
                 '68 rows are 55 distinct facility IDs: a row is a site or service line, not always a separate facility',
                 "'run by' is what all three of IHS's operator fields say; where they differ the row says so and prints all three",
                 'the contact name, phone and e-mail are printed as IHS prints them, as contacts named in a government list',
                 'the list is a directory: it is not a finding about any tribe, tribal program or clinic',
                 'no public file links ASUFAC to a CCN or NPI, so no join to a CMS file is made',
                 'the list is a live view edited in place (last edit 2026-12-18); the pinned copy is the reference'],
})
F['F09'].update({
    'facts': dict(F09_old['facts'], wa_rows_listed=[{'objectid': o, 'asufac': a} for o, a in sorted(DISAGREE, key=lambda t: (t[1], t[0]))]),
    'must_say': ['the 4 Washington rows are shown with the three fields exactly as IHS prints them', 'shown as IHS prints it; nothing is corrected',
                 "a fact about IHS's record, not a claim about who runs any site and not a finding about any tribe's program"],
})

G = {g['id']: g for g in K['expected_gaps_must_name']}
G07_old = copy.deepcopy(G['G07'])
G['G07']['gap'] = ("No finding about a tribal government's own program is made in this packet. Any such finding goes to Alexander first (decided 2026-12-21 09:55 UTC). "
                   'The clinic list itself is public.')
K['expected_gaps_must_name'] += [
    {'id': 'G10', 'gap': 'Officers and board members of the two urban Indian organizations (Seattle Indian Health Board, The Native Project): not pulled. Sources are IRS Form 990 Part VII '
                         "(the Atlas lane's pull, by EIN) and Washington Secretary of State filings. IHS's list carries no EIN, so a link from an IHS row to a filing rests on name and address: "
                         'public only where both match, admin where the name alone matches.'},
    {'id': 'G11', 'gap': "Each tribe's designated ICWA agent by name: the 2025 Federal Register list is text and names them, the 2026 list is page images (G06). Neither is carried row by row in this "
                         'version, so no agent name is printed.'},
]
P_old = list(K['privacy_rules'])
K['privacy_rules'] = P_old[:3] + [
    "A tribal leader's or designated agent's name is printed only as a government document prints it. This version carries none (G11).",
    P_old[4],
    "A contact name, phone or e-mail from IHS's facility list is printed exactly as IHS prints it, for the Washington rows only, as a contact named in a government list (Alexander, 2026-12-21 09:13 UTC).",
    "A finding about a tribal government's own program is not made public without Alexander's word (2026-12-21 09:55 UTC). The clinic list is a directory, not such a finding.",
]
X = {t['id']: t for t in K['traps_must_not_appear']}
X_old = {i: X[i]['trap'] for i in ('X11', 'X17', 'X18', 'X21')}
X['X11']['trap'] = "a tribal leader's or designated agent's personal name taken from anything other than a government document's own text (this version carries none)"
X['X17']['trap'] = ("a finding, an adverse statement or a count of failures whose subject is a tribal government, a tribal program or a tribally run clinic, in either edition; "
                    'or a Washington row of IHS\'s list left out of the public edition')
X['X18']['trap'] = ("a contact name, phone, fax or e-mail that differs from what IHS's list prints for that row, stands on another row, or comes from a row outside Washington")
X['X21']['trap'] = '68 rows called 68 facilities (they are 55 distinct facility IDs), or the listed rows counted as anything other than 68 rows'
K['traps_must_not_appear'].append({'id': 'X22', 'trap': "a site's operator stated from anything other than IHS's three operator fields for that row (for example from the facility name, "
                                                        'the tribal entity field or the contact\'s e-mail address)'})
K['cover_page']['must_show'] = ["the decisions of 2026-12-21: the clinic list is public, a finding about a tribe's own program comes to Alexander first"] + \
    [x.replace('G02-G09 and the closed G01', 'G02-G11 and the closed G01') for x in K['cover_page']['must_show'][1:]]
K['seal_checks'] = K['seal_checks'][:3] + ['the IHS recount output equals this key on T14-T17, row for row on the 68 Washington rows', 'both editions pass X17-X22',
                                           "the public edition prints all 68 rows and the rows' fingerprint equals the key's"]
K['expected_end_condition'] = ("A builder run on the same pinned inputs reproduces every T value (T01-T17), prints F01-F04, F06, F08 and F09 in the public edition with their law or source, "
                               "prints all 68 Washington rows of IHS's list in the public edition with the fields and contacts as IHS prints them, holds F05 and the admin items behind the admin edition, "
                               'names G02-G11 and shows G01 as closed, and shows none of X01-X22.')
K['closed_gaps'] = old['closed_gaps']
K.pop('changed_from_v0_1', None)
K.pop('carried_unchanged_from_v0_1', None)
K['changed_from_v0_2'] = {
    'expected_totals': ['T15_ihs_wa (listing_rule replaced; listed_rows now all 68; row_unit, printed_fields, print_rule, run_by_rule, run_by, rows_fingerprint_sha256, field_fill, '
                        'rows_where_fields_disagree, contact, urban_indian_organizations, urban_rows added; every count carried)'],
    'expected_findings': ['F06 (admin_only rewritten; facts and must_say carried)', 'F08 (title, facts, join, must_say: all 68 rows listed)', 'F09 (the 4 Washington rows are shown)'],
    'gaps': ['G07 (reworded: findings ask first)', 'G10 (new)', 'G11 (new)'],
    'privacy_rules': ['rule 4 reworded', 'rules 6 and 7 replaced'],
    'traps': ['X11, X17, X18, X21 reworded', 'X22 (new)'],
    'cover_page': ['decision line', 'gap range'], 'seal_checks': ['IHS lines'], 'expected_end_condition': ['rewritten'], 'decided': ['three entries added; the first one marked as narrowed'],
    'replaced_text': {'T15 listing_rule': T15_old['listing_rule'], 'T15 listed_rows': T15_old['listed_rows'], 'F06 admin_only': F06_old['admin_only'], 'F08': F08_old, 'F09 must_say': F09_old['must_say'],
                      'G07': G07_old['gap'], 'privacy rules 4, 6, 7': [P_old[3], P_old[5], P_old[6]], 'traps': X_old, 'cover_page must_show': old['cover_page']['must_show'],
                      'seal_checks': old['seal_checks'], 'expected_end_condition': old['expected_end_condition']},
}

# carry check: everything in v0.2 not named above is the same
same = lambda a, b: json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
carried = []
for k, v in old['expected_totals'].items():
    if k != 'T15_ihs_wa':
        assert same(v, K['expected_totals'][k]), k
        carried.append(k)
for k, v in T15_old.items():
    if k not in ('listing_rule', 'listed_rows'):
        assert same(v, T15[k]), k
carried.append('T15 counts (rows, distinct_asufac, ihs_area, by_itu_code, three_fields_agree, three_fields_disagree, any_field_tribal, hospitals, oregon_rows, idaho_rows)')
for x in T15_old['listed_rows']:   # the 7 rows v0.2 listed are still listed, with the same values
    m = [y for y in listed if y['asufac'] == x['asufac']]
    assert len(m) == 1 and (m[0]['name_as_ihs_prints'], m[0]['facility_type'], m[0]['city'], m[0]['run_by']) == (x['name_as_ihs_prints'], x['facility_type'], x['city'], x['operator']), x
carried.append('the 7 rows listed in v0.2 (same ID, name, type, city, operator)')
for f in old['expected_findings']:
    if f['id'] not in ('F06', 'F08', 'F09'):
        assert same(f, F[f['id']]), f['id']
        carried.append(f['id'])
assert same(F06_old['facts'], F['F06']['facts']) and F06_old['must_say'] == F['F06']['must_say']
carried.append('F06 facts and must_say')
assert all(F09_old['facts'][k] == F['F09']['facts'][k] for k in F09_old['facts'])
carried.append('F09 counts')
assert same(old['expected_law'], K['expected_law']) and same(old['scope'], K['scope'])
carried += ['expected_law', 'scope']
for g in old['expected_gaps_must_name']:
    if g['id'] != 'G07':
        assert same(g, G[g['id']]), g['id']
        carried.append(g['id'])
for t in old['traps_must_not_appear']:
    if t['id'] not in X_old:
        assert same(t, X[t['id']]), t['id']
        carried.append(t['id'])
assert [P_old[i] for i in (0, 1, 2, 4)] == [K['privacy_rules'][i] for i in (0, 1, 2, 4)]
carried.append('privacy rules 1, 2, 3, 5')
K['carried_unchanged_from_v0_2'] = carried
json.dump(K, open(sys.argv[3], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f'{len(carried)} v0.2 items carried unchanged; 68 rows, fingerprint {fingerprint}; written {sys.argv[3]}')
