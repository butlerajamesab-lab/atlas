#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.6.json from v0.5 (carried unchanged) and the King County recount.

Usage: python3 -I make_wa_housing_key_v0_6.py <v0.5.json> <king-county/king_county_recount_v1_output.json> <out v0.6.json>

Written 2026-12-21 before builder 0.7.0 or any county module, renderer or grader change. The new items come from
king-county/key_items_king_county.py; every value comes from the recount output (king-county/recount_king_county_v1.py,
which reads only the raw county zips and the HUD, tax-credit, Seattle and Attorney General files the bundle already pins).
"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'king-county'))
import key_items_king_county as X

K = json.load(open(sys.argv[1], encoding='utf-8'))
O = json.load(open(sys.argv[2], encoding='utf-8'))
OUT = sys.argv[3]
assert K['key_version'] == '0.5' and O['recount'] == 'king_county_recount_v1' and O['county_fips'] == X.FIPS
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
f = lambda n: f'{n:,}'
R = O['rules']

K['key_version'] = '0.6'
K['written'] = '2026-12-21'
K['written_before_run'] = True
K['status'] = ("Sixth version of the answer key for the Washington housing bundle, written and committed before the fifth edition (v5) is built. Every item of v0.5 is "
               "carried unchanged. v0.6 adds the first county of the land-and-owners spine, King County: the assessor's apartment complexes and mobile home park "
               "parcels, their tax accounts, their sale records with the organizations named on them, the latest deed record of each parcel, and, as shared detail "
               "in the admin edition only, repeated buyer names, shared tax mailing addresses and address or name matches to the HUD, tax-credit, Seattle and "
               "Attorney General records the bundle already holds. Twelve totals (T31 to T42), nine findings (f14 to f22), eight law rows, seven gaps, privacy "
               "rules and fourteen traps (X32 to X45), all from recount king_county_recount_v1 over pinned raw files. v0.1 to v0.5 stay as written and are still "
               "graded. Not frozen: freezing keys is Alexander's call.")
D = dict(X.DECIDED)
D['decided_by_the_builder_his_to_reverse'] = [s.replace('{under5}', f(O['T31']['complexes_under_5_units'])) for s in D['decided_by_the_builder_his_to_reverse']]
K['decided_king_county'] = D
K['scope']['held_now'] += [
    "King County Assessor bulk files (server date 2026-12-19): apartment complexes, parcels, real property tax accounts (the file without names), real property "
    "sales and the lookup table, with the county's record descriptions and its download page",
    "Law: RCW 84.36.560, 35.82.210, 82.45.010, 82.45.060, 82.45.150, 84.40.020, 42.56.070 and WAC 458-61A-211 (as served 2026-12-21)"]
K['scope']['area_status']['spine_land_and_owners'] += (
    " v0.6: King County (FIPS 53033) is held from the assessor's files: apartment complexes and mobile home park parcels, their tax accounts and their sale "
    "records, keyed county + parcel number. The other 38 counties are not held. No official ID ties a parcel to a HUD property; that tie is address text only.")
K['scope']['area_status']['A_market_rate_owners_and_sales'] += (
    " v0.6: King County is held (see the spine line). 'King denied by choice' recorded an accidental tap, not a decision (Alexander, 2026-12-21 05:35 UTC); the "
    "county's sites were allowed at 05:36 UTC.")
K['scope']['area_status']['B_manufactured_home_communities'] += (
    " v0.6: King County's parcels whose present use is Mobile Home Park are held; a park name equal to a complaint's business name is shared detail only.")
K['scope']['count_unit_rule'] += (f" New units in v0.6: parcels (county {X.FIPS} + parcel number), tax account rows, sale records (excise tax number + parcel), "
                                  "sales (excise tax number), organization names (exact-name rule), address groups (named by lowest parcel number), addresses (street text + ZIP).")
K['ids_v0_6'] = X.IDS
K['streams_v0_6'] = {'streams': X.STREAMS, 'expected_counts': X.stream_counts(O), 'fields_kept': X.FIELDS_KEPT,
                     'every_record': f"carries county_fips '{X.FIPS}'; no field name holds a score-like word (shared check 8)"}
K['rules_v0_6'] = {
    'roster': R['roster'], 'parcel': R['parcel'], 'sale': R['sale'], 'latest_deed_record': R['latest_deed_record'], 'buyer_name_group': R['buyer_name_group'],
    'tax_mail_group': R['tax_mail_group'], 'address_zip': R['address_zip'], 'exact_name': R['exact_name'],
    'deed_party_organization_rule': X.ORG_RULE.format(forms=' '.join(R['organization_rule']['legal_forms']), business=' '.join(R['organization_rule']['business_words']),
                                                      phrases='; '.join(R['organization_rule']['phrases']), left_out=R['organization_rule']['left_out_on_purpose']),
    'money': "appraised and taxable values and sale prices are the county's whole-dollar figures, printed as recorded; no tax amount, rate or per-unit figure is computed"}
T = X.totals(O)
K['expected_totals'] += T
F = X.findings(O)
K['expected_findings'] += F
K['expected_law'] = K['expected_law'] + [c for c in X.LAW if c not in K['expected_law']]
K['expected_law_text_v0_6'] = {'passages': X.LAW_TEXT, 'note': X.LAW_NOTE, 'county_definitions_quoted': X.DEFINITION_QUOTES}
K['expected_gaps_must_name'] += X.GAPS
K['gap_keywords_v0_6'] = {'rule': "the grader's reading of the seven new gaps, fixed here before any build: each list of lower-case words must all appear in one gap's item, "
                                  "reason or blocks text", 'keywords': X.GAP_KEYWORDS}
K['privacy_rules']['never_carried'] += X.PRIVACY_NEVER
K['privacy_rules']['admin_only_v0_6'] = X.PRIVACY_ADMIN
K['privacy_rules']['on_record_v0_6'] = ("Organizations named as buyer or seller on a King County sale record, as the county recorded them (cut at 50 characters by the file); "
                                        "complex names for complexes of 5 or more units and mobile home park property names, as the assessor lists them.")
fmt = dict(naive=f(O['T34']['naive_price_sum_over_rows']), aside=f(O['T37']['rows_set_aside']), subs=f(O['f14']['assessor_class_apartment_subsidized']['complexes']),
           fips=X.FIPS, mail_parcels=f(O['T39']['parcels']), multi=f(O['T39']['parcels_in_more_than_one_group']), acct_rows=f(O['T33']['value']),
           acct_nbrs=f(O['T33']['distinct_account_numbers']), acct_parcels=f(O['T33']['parcels_with_account']))
for i, (trap, check) in enumerate(X.TRAPS):
    K['traps_must_not_appear'].append({'id': f'X{32 + i}', 'trap': trap, 'check': check.format(**fmt)})
K['synopsis']['v0_6'] = X.SYNOPSIS
tabs, rules = X.entity_tables(O)
K['expected_entity_tables']['tables_v0_6'] = tabs
K['expected_entity_tables']['rules_v0_6'] = rules
K['packet_format']['v0_6'] = {'finding_titles': X.TITLES, 'order_note': 'the new finding pages follow the v0.5 pages, in the order f14 to f22; P06 applies to each',
                              'coverage_table_add': X.CROSS_VECTOR['coverage_line_add']}
pm = O['T40']['hud']['parcels_by_hud_property']
K['expected_cross_vector']['v0_6'] = {
    'property_cells_add': X.CROSS_VECTOR['property_cells_add'], 'findings_touching_no_property_add': X.NOPROP,
    'properties_with_king_county_parcel_same_address': O['T40']['hud']['hud_properties_matched'],
    'spot_rows_add': {'lowest_property_id_scored_30_or_less': {'property_id': '800213376', 'king_county_parcels_same_address': pm.get('800213376', [])},
                      'lowest_property_id_held_by_a_multi_property_owner': {'property_id': '800022334', 'king_county_parcels_same_address': pm.get('800022334', [])}},
    'rule': "a property with no parcel at its address carries a blank reason in that cell, never 0 and never 'none'"}
K['restated_from_v0_5'] = [
    {'id': 'GAP_COUNTY_PARCELS', 'on': '2026-12-21',
     'why': "v0.5's first gap says King County's files are on a site not allowed by choice. That recorded an accidental tap (Alexander, 2026-12-21 05:35 UTC); the sites "
            "were allowed at 05:36 UTC and King County is held from v0.6. The gap stays, restated for the other 38 counties; the same gap line meets the v0.5 item "
            "(it still names county assessor parcels) and the first v0.6 gap.",
     'v0_5': K['expected_gaps_must_name'][0], 'v0_6': X.GAPS[0]},
    {'id': 'GAP_EXCISE_TAX_SALES', 'on': '2026-12-21',
     'why': "Still true that no statewide real estate excise tax sale file is published. The gap line now also says King County's own sale file is held.",
     'v0_5': K['expected_gaps_must_name'][1],
     'v0_6': "No statewide real estate excise tax sale file (deeded sales affidavits go to county treasurers); King County's sale file is held, the other 38 counties' are not"},
    {'id': 'COUNTY_RECORDS_NOT_REACHED_WORDING', 'on': '2026-12-21',
     'why': "The fourth edition says, in the synopsis, in report 01 and on the owner-portfolio finding, that county land records were not reached. From the fifth edition "
            "that is true only of the other 38 counties. Trap X45 checks the wording; no number of v0.1 to v0.5 changes.",
     'v0_5': "County land records would show that; they were not reached.",
     'v0_6': "County land records would show that. King County's are now read (see 'King County land and owners'); the other 38 counties' were not reached. No official ID "
             "ties a HUD owner to a county parcel, so holdings of the same owners outside HUD programs are still not shown."}]
K['expected_end_condition'] += (" v0.6 adds: T31 to T42 met; f14 to f22 with their law rows, gaps, entity tables and stream counts; every county ID written with the county's "
                                "FIPS code; no deed party the organization rule refuses, no attention line and no mailing address text in any sealed file or edition; "
                                "traps X32 to X45; the public edition holds back f18 to f22; every total and finding of v0.1 to v0.5 unchanged; and a build without the "
                                "King County inputs gives the fourth edition's data and reports byte for byte.")
K['added_in_v0_6'] = [{'id': x, 'on': '2026-12-21', 'why': 'King County land and owners (Vector A of his 2026-12-20 00:15 UTC directive; sites allowed 2026-12-21 05:36 UTC)'}
                      for x in ['T31-T42', 'findings f14-f22', 'law rows', 'gaps', 'privacy rules', 'X32-X45', 'synopsis section', 'entity tables', 'cross-vector cell', 'stream counts']]
K['recount_v0_6'] = {'script': 'king-county/recount_king_county_v1.py', 'output': 'king-county/king_county_recount_v1_output.json',
                     'output_sha256': sha(sys.argv[2]), 'script_sha256': sha(os.path.join(HERE, 'king-county', 'recount_king_county_v1.py')),
                     'sources': X.SOURCES,
                     'defect_found_by_the_recount': "the first run named a tax-mail group by its lowest parcel number alone; a parcel with accounts at two addresses sits in two "
                                                    "groups, so 16 groups shared a name. Fixed in the rule before this key was written (see rules_v0_6.tax_mail_group).",
                     'inputs_also_read': 'the HUD property file, the tax-credit file, the two Seattle files and the Attorney General file pinned by the fourth edition, for the address and name checks'}
K['every_state_note_v0_6'] = ("Washington is the proof set (Alexander, 2026-12-20 03:23 UTC). County land records are per-county work: King County is the first; every other "
                              "county in Washington and in every other state is a named gap until its own files are pulled, recounted and keyed. The stream names, ID forms "
                              "and rules here are written for any county.")
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')
print('written', OUT, 'totals', [t['id'] for t in T], 'findings', [x['definition_id'].split('.')[-1] for x in F], 'traps', K['traps_must_not_appear'][-1]['id'])
