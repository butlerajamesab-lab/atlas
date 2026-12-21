#!/usr/bin/env python3
"""Write WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json: key v0.1 carried item for item, plus the IHS facility list.

Run:  python3 -I make_key_v0_2.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json

The new values below were typed from reading the IHS files (the layer's JSON copy and the Excel file opened as a sheet).
The separate recount (tribal_icwa_key_recount_v2_ihs.py) reads the GeoJSON copy and the Excel file's raw XML instead.
"""
import copy
import json
import sys

old = json.load(open(sys.argv[1], encoding='utf-8'))
K = copy.deepcopy(old)
K['key_version'] = '0.2'
K['status'] = 'answer key for the Washington proof set; v0.2 adds the IHS facility list. Written before any builder code reads that list.'
K['supersedes'] = 'WA_TRIBAL_HEALTH_ICWA_KEY v0.1 (every v0.1 item is carried unchanged except the ones named in changed_from_v0_1)'
K['decided'].append({'when': '2026-12-21T05:39Z', 'who': 'Alexander (thread message)', 'what': '"Download anything that you need." The IHS files were then fetched on his computer, because the cloud proxy rejects www.ihs.gov\'s incomplete certificate chain.'})

T = K['expected_totals']
T['T14_ihs_layer'] = {
    'source': "IHS 'Find Health Care' facility layer (IHS_Health_Facilities_WEB), a view filtered to STATUS = 'Active', data last edited 2026-12-18, fetched 2026-12-21",
    'rows': 1150, 'distinct_asufac': 1076, 'states_and_territories': 37,
    'by_itu_code': {'I': 131, 'N': 18, 'T': 905, 'U': 96},
    'three_fields_agree': {'IHS': 127, 'Tribal': 881, 'Urban': 86, 'Non-IHS': 0}, 'three_fields_disagree': 56, 'any_field_tribal': 916,
    'hospitals_by_itu_code': {'I': 21, 'N': 7, 'T': 25},
    'rows_with_a_contact_name': 313, 'status_filter': "STATUS = 'Active'", 'data_last_edited': '2026-12-18',
    'three_fields': 'ITU_CODE (I, T, U, N), OPERATED_BY and LOCATION_TYPE (which IHS labels GOVERNANCE TYPE: IHS / Title 5 Tribal 638, Title 1 Tribal, Self-Governance / Urban / Non-IHS)',
}
T['T15_ihs_wa'] = {
    'rows': 68, 'distinct_asufac': 55, 'ihs_area': ['PORTLAND'], 'by_itu_code': {'I': 4, 'T': 60, 'U': 4},
    'three_fields_agree': {'IHS': 3, 'Tribal': 57, 'Urban': 4, 'Non-IHS': 0}, 'three_fields_disagree': 4, 'any_field_tribal': 61,
    'hospitals': 0, 'oregon_rows': 28, 'idaho_rows': 9,
    'listed_rows': [
        {'asufac': '707110', 'name_as_ihs_prints': 'Nespelem Clinic', 'facility_type': 'Health Center', 'city': 'Nespelem', 'operator': 'IHS'},
        {'asufac': '707538', 'name_as_ihs_prints': 'Muckleshoot Dental Clinic', 'facility_type': 'Dental Clinic', 'city': 'Auburn', 'operator': 'IHS'},
        {'asufac': '707610', 'name_as_ihs_prints': 'Yakama Indian Health Clinic', 'facility_type': 'Health Center', 'city': 'Toppenish', 'operator': 'IHS'},
        {'asufac': '778131', 'name_as_ihs_prints': 'The Native Project', 'facility_type': 'Health Center', 'city': 'Spokane', 'operator': 'Urban'},
        {'asufac': '797514', 'name_as_ihs_prints': 'Seattle Indian Health Board - International District Clinic', 'facility_type': 'Health Center', 'city': 'Seattle', 'operator': 'Urban'},
        {'asufac': '797520', 'name_as_ihs_prints': 'Seattle Indian Health Board - Lake City Clinic', 'facility_type': 'Health Center', 'city': 'Seattle', 'operator': 'Urban'},
        {'asufac': '797530', 'name_as_ihs_prints': 'Seattle Indian Health Board - Pioneer Square Clinic', 'facility_type': 'Health Center', 'city': 'Seattle', 'operator': 'Urban'},
    ],
    'listing_rule': 'a Washington row is listed only when ITU_CODE, OPERATED_BY and LOCATION_TYPE all say IHS, or all say Urban; the 61 rows that any of the three marks as tribal are counted and never listed',
}
T['T16_ihs_2023_file'] = {
    'source': 'ihs_facilities.xlsx linked from www.ihs.gov/locations/ (Last-Modified 2023-06-15)',
    'sheet': '06-08-2023', 'title_cell': 'IHS, Tribal, & Urban Indian Health Facilities List - Released June, 2023',
    'rows': 1008, 'distinct_asufac': 972, 'status': {'A': 1006, 'I': 2}, 'by_itu_code': {'I': 140, 'T': 792, 'U': 76},
    'wa_rows': 54, 'wa_by_itu_code': {'I': 8, 'T': 44, 'U': 2}, 'hospitals_by_itu_code': {'I': 21, 'T': 23}, 'wa_hospitals': 0,
    'note': 'two files with different dates and row rules; the difference between them is printed as two sets of counts and is not described as a change in who runs any facility',
}
T['T17_provenance'] = {
    'ihs_page_embeds_experience': '81d3f6caf10544569371078979cff522', 'experience_owner': 'basemaps_IHS', 'experience_title': 'IHS Find Health Care Map Application',
    'experience_org': 'VFLAJVozK0rtzQmT', 'experience_access': 'public', 'web_map_fetched': '8424d1b6e66645cf9ac6ec0e8679aed4', 'web_map_is_named_in_experience': True,
    'layer_named_in_web_map': [['VFLAJVozK0rtzQmT', 'ITU_Health_Facilities_View']], 'receipt_rows': 23,
    'must_hold': ['the page on www.ihs.gov embeds the app', 'the app names the web map', 'the web map names the layer', 'the layer is in the same ArcGIS organization as the app',
                  'the count endpoint, the JSON copy and the GeoJSON copy agree on the row count', 'every receipt hash matches the stored file'],
}

F = {f['id']: f for f in K['expected_findings']}
F['F06']['facts'].update({'ihs_layer_wa_hospitals': 0, 'ihs_2023_file_wa_hospitals': 0, 'ihs_layer_hospitals_national': 53})
F['F06']['must_say'].append("IHS's own facility list, read separately, also shows no hospital in Washington (0 of 68 rows; 0 of 54 in the 2023 file)")
F['F06']['admin_only']['hca_operator_types_by_colour'] = ("visual read, single source. Beside IHS's list, by name only (not a join; admin, reason name_only): 2 of the 4 labels read as IHS-operated carry the place name of a "
                                                         "Washington row that all three operator fields mark IHS (ASUFAC 707110 and 707610). The other 2 do not, and concern sites IHS's list marks tribal, "
                                                         "so nothing more is said about them. Status stays candidate.")
K['expected_findings'].append({
    'id': 'F08', 'title': "Washington sites in IHS's own facility list that IHS or an urban Indian organization runs", 'duty_holder': 'none (record fact)', 'edition': 'public',
    'facts': {'wa_rows': 68, 'wa_distinct_asufac': 55, 'listed_rows': 7, 'listed_ihs': 3, 'listed_urban': 4, 'counted_not_listed': 61, 'wa_hospitals': 0},
    'join': 'IHS facility ID (ASUFAC) only; no name or address match to any other file',
    'must_say': ['a row is listed only when ITU_CODE, OPERATED_BY and LOCATION_TYPE all say IHS or all say Urban',
                 '61 rows that any of those fields marks as tribal are counted, not listed (held by decision, 2026-12-21)',
                 '68 rows are 55 distinct facility IDs: a row is a site or service line, not always a separate facility',
                 'no public file links ASUFAC to a CCN or NPI, so no join to a CMS file is made',
                 'the list is a live view edited in place (last edit 2026-12-18); the pinned copy is the reference'],
})
K['expected_findings'].append({
    'id': 'F09', 'title': "Where IHS's facility list disagrees with itself about who runs a site", 'duty_holder': 'Indian Health Service (as author of the record)', 'edition': 'public',
    'facts': {'national_rows_where_three_fields_disagree': 56, 'national_rows': 1150, 'wa_rows_where_three_fields_disagree': 4, 'wa_rows': 68},
    'must_say': ['counts only: no row is listed, because the Washington rows concern sites that a field marks as tribal', 'shown as IHS prints it; nothing is corrected',
                 'a record fact, not a claim that any site is run by someone other than IHS says'],
})
K['closed_gaps'] = [{'id': 'G01', 'was': next(g['gap'] for g in K['expected_gaps_must_name'] if g['id'] == 'G01'),
                     'closed': "2026-12-21: fetched on Alexander's computer with certificate checking on; 23 files with a receipt, every hash rechecked after the copy into the project"}]
K['expected_gaps_must_name'] = [g for g in K['expected_gaps_must_name'] if g['id'] != 'G01'] + [
    {'id': 'G08', 'gap': 'No public crosswalk from the IHS facility ID (ASUFAC) to a CMS certification number (CCN) or an NPI. Blocks any join of an IHS, tribal or urban site to CMS or NPPES files by official ID.'},
    {'id': 'G09', 'gap': "IHS publishes no dated release of the live facility list: it is a view edited in place. The 2023 Excel file is the last dated list. Blocks any statement about when a row changed."},
]
K['privacy_rules'].append("No contact name, e-mail address or phone number from the IHS facility list is carried anywhere (the layer holds a contact name on 313 rows).")
K['privacy_rules'].append("No row of the IHS facility list that any operator field marks as tribal is carried in the bundle or printed in either edition: counts only.")
K['traps_must_not_appear'] += [
    {'id': 'X17', 'trap': "any name, facility ID, city or address of a Washington row that an operator field marks as tribal (61 rows), in the bundle's records or either edition"},
    {'id': 'X18', 'trap': 'any contact name, e-mail or phone from the IHS list'},
    {'id': 'X19', 'trap': 'an IHS row joined to a CMS, NPPES or HCA entry by name or address. One name-only comparison is allowed, in the admin edition only and labeled name only: the HCA map labels beside the IHS rows (F06 admin part)'},
    {'id': 'X20', 'trap': 'the 2023 file and the 2026 layer described as a change, transfer or trend in who runs a facility'},
    {'id': 'X21', 'trap': '68 rows called 68 facilities (they are 55 distinct facility IDs), or 7 listed rows counted in any other unit than their 7 distinct IDs'},
]
K['cover_page']['must_show'] = [x.replace('G01-G07', 'G02-G09 and the closed G01') for x in K['cover_page']['must_show']]
K['seal_checks'] = K['seal_checks'] + ['the IHS recount output equals this key on T14-T17', 'both editions pass X17-X21']
K['expected_end_condition'] = ("A builder run on the same pinned inputs reproduces every T value (T01-T17), prints F01-F04, F06, F08 and F09 in the public edition with their law or source, "
                               "holds F05 and the admin items behind the admin edition, names G02-G09 and shows G01 as closed, and shows none of X01-X21.")
changed = {'expected_totals': ['T14_ihs_layer', 'T15_ihs_wa', 'T16_ihs_2023_file', 'T17_provenance'], 'expected_findings': ['F06 (facts, must_say, admin_only: additions)', 'F08 (new)', 'F09 (new)'],
           'gaps': ['G01 closed', 'G08 (new)', 'G09 (new)'], 'traps': ['X17-X21 (new)'], 'privacy_rules': ['two added'], 'cover_page': ['gap range'], 'seal_checks': ['two added'], 'expected_end_condition': ['rewritten']}
K['changed_from_v0_1'] = changed

# carry check: everything in v0.1 not named above is byte-for-byte the same
same = lambda a, b: json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
carried = []
for k, v in old['expected_totals'].items():
    assert same(v, K['expected_totals'][k]), k; carried.append(k)
for f in old['expected_findings']:
    if f['id'] != 'F06':
        assert same(f, F[f['id']]), f['id']; carried.append(f['id'])
for k in old['expected_findings'][5]['facts']:
    assert old['expected_findings'][5]['facts'][k] == F['F06']['facts'][k]
assert old['expected_findings'][5]['must_say'] == F['F06']['must_say'][:2]
assert same(old['expected_law'], K['expected_law']) and same(old['scope'], K['scope']); carried += ['expected_law', 'scope']
assert old['privacy_rules'] == K['privacy_rules'][:len(old['privacy_rules'])] and old['traps_must_not_appear'] == K['traps_must_not_appear'][:16]; carried += ['privacy rules 1-5', 'X01-X16']
assert [g for g in old['expected_gaps_must_name'] if g['id'] != 'G01'] == K['expected_gaps_must_name'][:6]; carried.append('G02-G07')
K['carried_unchanged_from_v0_1'] = carried
json.dump(K, open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f'{len(carried)} v0.1 items carried unchanged; written {sys.argv[2]}')
