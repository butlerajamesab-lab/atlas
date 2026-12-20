#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.17 from key v0.16, recount v17 and the sealed v14 bundle (read for the
unchanged-file fingerprints only). No count is typed by hand: they come from key_recount_v17_output.json.
Usage: python3 -I make_key_v17.py <key v0.16> <recount v17 output> <v14 bundle dir> <out.json>
"""
import hashlib, json, os, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); B14 = sys.argv[3]
assert K['key_version'] == '0.16'
assert R['v14_records_equal'] and R['listings'] == 328 and R['roster'] == 33 and R['max_matches_per_listing'] == 1
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
STREAM = R['stream']
man14 = json.load(open(os.path.join(B14, 'manifest.json')))
meta14 = json.load(open(os.path.join(B14, 'export_meta.json')))
UNIT = 'listings (self-reported to SAMHSA)'
BASIS = "this bundle's record id; SAMHSA publishes no facility ID"
ENT_UNIT = 'distinct name+address entities (listed name, second name, street and city)'
HEAD = '## Treatment directory listings (SAMHSA), their own population (T66, T67)'
K['key_version'] = '0.17'
K['written'] = '2026-12-20, before any v15 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.17 for the WA mental-health facilities bundle, written before any v15 builder change. v15 changes one thing: '
               f"the {R['listings']} SAMHSA FindTreatment listings already sealed since v3 become their own population in a new explorer spine, 'directory', "
               'beside the 33-hospital CCN roster and never added to it (prism key explorer-directory-listings 0.1, 5186521; Alexander\'s wider-roster '
               'direction, 2026-12-20 03:17 UTC, and his rule that WA is the proof set, 03:23 UTC). SAMHSA publishes no facility ID, so no listing is joined '
               f"to a hospital; the only directory spine rows are {R['address_match_rows']} address matches to roster hospitals, admin, shared_detail_not_identity, "
               'counted in no listing or hospital total. Records, quotes, gaps, findings, law and totals T01 to T65 are v14\'s, unchanged.')
SL = K['slice']
SL['spine_order'] = SL['spine_order'] + ['directory']
SL['records_spine_rows'] += R['listings_matched']
VE = SL['visibility_expected']
VE['spine'] = {'public': VE['spine']['public'], 'admin': VE['spine']['admin'] + R['address_match_rows']}
VE['records_spine'] = {'public': VE['records_spine']['public'], 'admin': VE['records_spine']['admin'] + R['listings_matched']}
VE['per_spine']['directory'] = {'public': 0, 'admin': R['address_match_rows']}
SL['spines']['directory'] = {
    'spine_id': 'directory', 'stream': STREAM, 'record_label': 'self_reported_to_samhsa_not_joined',
    'population_total': R['listings'], 'population_unit': UNIT, 'population_id_basis': BASIS,
    'population_ids_sha256': R['population_ids_sha256'], 'population_ids_rule': R['population_ids_rule'],
    'population_entities': R['distinct_name_address_entities'], 'population_entities_unit': ENT_UNIT,
    'key_system': 'ccn', 'rows': R['address_match_rows'], 'official_id_rows': 0, 'name_only_rows': R['address_match_rows'],
    'listings_matched': R['listings_matched'], 'ccns_matched': R['matched_ccns'],
    'pairs_sha256': R['address_pairs_sha256'], 'pairs_rule': R['address_pairs_rule'],
    'spine_row': "key_system ccn, key_value = entity_id = the roster CCN whose POS street address key equals the listing's, record_id = the listing, "
                 "name_as_listed = the listing's name1, label shared_detail_not_identity, visibility admin, visibility_reason name_only "
                 "(the shared vocabulary's reason for a link made on a listed detail alone; the shared checker allows only single_record, name_only, ocr_only)",
    'address_rule': "the pharmacy lane's street address key (build_prescriber_lane_v2.py): house number | first street word that is not a direction, "
                    "ordinal words as numbers | city words, MT read as MOUNT; POS ST_ADR and CITY_NAME for the hospital, street1 and city for the listing",
    'listings_without_address_key': R['listings'] - R['listings_with_address_key'],
    'never': ['a listing in facility_entity_ids or facility_total', 'a listing joined to a CCN by name or address as identity',
              "SAMHSA's row position (_irow) used as an id", 'two listings with the same name and address shown as one',
              'one number adding listings and hospitals'],
    'prism_key': 'explorer-directory-listings 0.1 (prism 5186521): D01 to D07, DT01 to DT03',
    'recount': 'key_recount_v17.py (reads the FindTreatment read of 2026-12-18 and the POS CSV directly)',
    'section_heading': HEAD,
    'section_must': [['their own population', 'never added together'], ['SAMHSA publishes no facility ID', 'no listing is joined to a hospital'],
                     ['distinct name and address'], ['shared detail, not identity', 'admin edition']],
    'section_ban_numbers': [str(R['listings'] + 33), f"{R['listings'] + 33:,}"]}
K['expected_totals'] += [
    {'id': 'T66', 'what': f'SAMHSA FindTreatment WA listings, their own population (never added to the roster): listings, counted by record / {ENT_UNIT}',
     'value': [R['listings'], R['distinct_name_address_entities']], 'count_unit': 'listings; entities'},
    {'id': 'T67', 'what': 'Explorer files (directory spine): address matches between a listing and a roster hospital (street address key; shared detail, not identity; admin; counted in no other total): rows / listings / hospitals (CCN)',
     'value': [R['address_match_rows'], R['listings_matched'], R['roster_ccns_matched']], 'count_unit': 'rows; listings; hospitals (CCN)'}]
K['retired_traps'] += [{'id': 'X93', 'replaced_by': 'X99', 'why': 'X93 checked v14 against v13 (totals other than T64 and T65 equal); v15 adds T66 and T67. X99 checks v15 against v14.'}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] != 'X93']
K['traps_must_not_appear'] += [
    {'id': 'X94', 'trap': 'A listing counted as a hospital, or added to the roster total (DT01, D01)',
     'check': "facility_total 33 and facility_entity_ids equal key v0.16's; no samhsa entity or population id among them; slim_index spines.directory population_total "
              f"{R['listings']} with population_unit '{UNIT}', separate from facility_total; T29 unchanged; the T66 and T67 lines hold no section_ban_numbers value."},
    {'id': 'X95', 'trap': "SAMHSA's row position used as an id, or ids that do not name the sealed listings (DT02)",
     'check': f"spines.directory population_ids are exactly 'samhsa:' + record_id of the {R['listings']} {STREAM} records, sorted, hashing to population_ids_sha256; "
              f"population_id_basis is \"{BASIS}\"; no population id contains the locator row number alone."},
    {'id': 'X96', 'trap': 'Two listings with the same name and address shown as one (DT03, D02)',
     'check': f"population_total counts listings by record ({R['listings']}); population_entities {R['distinct_name_address_entities']} with its own unit; T66 is "
              f"{R['listings']} / {R['distinct_name_address_entities']}; the directory section names both figures, each labeled."},
    {'id': 'X97', 'trap': 'A listing joined to a hospital, or an address match shown in public (D03, D04)',
     'check': f"spine.json has exactly {R['address_match_rows']} directory rows, pair set pairs_sha256, each key_system ccn, key_value = entity_id = a roster CCN, record_id a {STREAM} record, "
              "name_as_listed = that listing's name1, label shared_detail_not_identity, visibility admin, reason name_only; 0 public directory rows; slim_index spines.directory "
              f"rows {R['address_match_rows']}, official_id_rows 0, name_only_rows {R['address_match_rows']}, visibility 0/{R['address_match_rows']}; T67 as expected; every listing keeps label self_reported_to_samhsa_not_joined."},
    {'id': 'X98', 'trap': 'The directory section without the plain limits, or with one combined number',
     'check': f"report 01 has the section '{HEAD}' and each group of section_must appears in one of its lines; none of its lines holds a section_ban_numbers value."},
    {'id': 'X99', 'trap': 'Anything besides the directory population moving in v15',
     'check': 'records, quotes, gaps, contradictions, documents, entities, findings, law and routing are byte-identical to v14; totals T01 to T65 equal v14\'s; '
              'the other four spines\' rows are v14\'s.'}]
K['unchanged_v17'] = {
    'from_seal': meta14['seal'],
    'data_file_sha256': {n: sha_f(os.path.join(B14, 'data', n + '.json')) for n in ('records', 'quotes', 'gaps', 'contradictions', 'documents', 'entities', 'findings', 'law', 'routing')},
    'totals_T01_T65_sha256': hashlib.sha256(json.dumps(man14['totals'], sort_keys=True).encode()).hexdigest(),
    'other_spines_rows_sha256': hashlib.sha256(json.dumps(json.load(open(os.path.join(B14, 'data', 'spine.json'))), sort_keys=True).encode()).hexdigest(),
    'rule': 'v15 = v14 plus the directory spine (6 admin rows in spine.json, 6 records_spine rows, the slim index declaration), T66, T67 and one report section'}
assert [t['id'] for t in man14['totals']][-1] == 'T65'
K['decision_v17'] = {
    'basis': "Alexander 2026-12-20 03:17 UTC: widen the WA roster past the 33 CMS hospitals, one layer per version, starting with SAMHSA's records moved up into the roster; "
             "03:23 UTC: WA is the proof set and every layer goes to every state. The Prism lane's key explorer-directory-listings 0.1 (5186521, written before any slice carries it) "
             'sets the format: the listings get their own population and the CCN roster does not change.',
    'one_change': 'the 328 sealed SAMHSA listings declared as the directory population, with address matches as admin shared-detail rows',
    'no_id': "SAMHSA's locator rows carry no facility ID; _irow is a row position (the WA read of 2026-12-20 returned the same 331 rows, 61 at other positions). The population id is this bundle's own record id.",
    'not_changed': 'every v14 record, quote, gap, finding, law row and total T01 to T65; the facility roster; the other four spines',
    'standing_rule': 'Alexander 2026-12-20 03:23 UTC: the national slices get the directory population as WA v15 has it, under their own key (the WA slice from the same 2026-12-18 file).'}
json.dump(K, open(sys.argv[4], 'w'), indent=1, ensure_ascii=False)
print('written v0.17', K['expected_totals'][-2:], SL['records_spine_rows'], VE)
