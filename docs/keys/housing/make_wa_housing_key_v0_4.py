#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.4.json from v0.3 (carried unchanged) and the cross-vector recount.

Usage: python3 -I make_wa_housing_key_v0_4.py <v0.3.json> <housing_key_recount_crossvector_v1 wa output> <out v0.4.json>

Written 2026-12-20 before builder 0.5.0 or any renderer change, after Alexander's word on the elder-care v24 packet
("All lanes should be like this. Look this output this is amazing", 18:31 UTC, pharmacy thread).
Every value below the packet rules comes from the recount output; nothing is typed in by hand.
"""
import json, sys

K = json.load(open(sys.argv[1], encoding='utf-8'))
CV = json.load(open(sys.argv[2], encoding='utf-8'))
W = CV['per_state']['WA']
OUT = sys.argv[3]
assert K['key_version'] == '0.3'

K['key_version'] = '0.4'
K['written'] = '2026-12-20'
K['written_before_run'] = True
K['status'] = ("Fourth version of the answer key for the Washington housing bundle, written and committed before the third edition (v3) is built. "
               "Every expected total, finding, law row, gap, trap, privacy rule, synopsis rule and seal check of v0.3 is carried unchanged, except the one "
               "synopsis rule restated below. v0.4 adds the packet format of the elder-care v24 readable edition, which Alexander asked every lane to match "
               "(2026-12-20 18:31 UTC): one page per finding with its law and named entities, a cross-finding section (the vectors side by side), the record in "
               "numbers, sources with fingerprints and how to check, in a public and an admin edition. It adds one total (T24) and the cross-vector values, all "
               "from recount housing_key_recount_crossvector_v1 over the same pinned raw files. v0.1 to v0.3 stay as written and are still graded. "
               "Not frozen: freezing keys is Alexander's call.")
K['decided_packet_format'] = {
    'by': "Alexander, 2026-12-20 18:31 UTC, about the WA elder-care v24 readable edition: \"All lanes should be like this. Look this output this is amazing\"",
    'relayed_as': "cover, cited synopsis, one page per finding with its law and named entities, a cross-finding section, sources with fingerprints and how to check, public and admin editions; key first"}

# ---------------------------------------------------------------- T24 (coverage of the cross-vector view)
t24_what = ("HUD Section 8 properties, and how many carry each linked record: contract rows; an inspection row; an owner participant ID; a management agent "
            "participant ID; an award record found by contract number; a tax-credit project at the same address text (shared detail, not identity); "
            "a Seattle LandLord/Tenant code record at the same address text (shared detail, not identity)")
K['expected_totals'].append({
    'id': 'T24', 'what': t24_what, 'value': W['T24'], 'count_unit': 'properties (HUD property_id)',
    'rule': ("each property on HUD's Section 8 property file counted once per kind of linked record; contract rows and inspection rows by property_id; "
             "owner and agent by participant ID on the property row; award records whose Award ID begins with one of the property's contract numbers followed "
             "by '-'; address matches by the exact-address rule. A property with none of a kind is counted out of that kind, never as 0 of a value.")})

# ---------------------------------------------------------------- cross-vector view (data/cross_vector.json, sealed)
K['expected_cross_vector'] = {
    'file': 'data/cross_vector.json',
    'sealed': True,
    'why_sealed': "The readable editions print only sealed facts. The vectors view is built into the bundle like the elder-care v24 bundle's, so the PDF never computes a fact the seal does not hold.",
    'views_required': ['not_shown', 'property', 'finding_overlap'],
    'property_view': {
        'rows': W['T24']['properties'], 'one_row_per': "HUD Section 8 property (property_id on HUD's property file)",
        'order': 'property_id in number order; never by HUD\'s published score or by any count',
        'cells_required': [
            'contracts: contract numbers on HUD\'s contract file, with the contract rows as source',
            'contracts: assisted units summed over its contracts',
            "inspection: HUD's published score with its protocol and date, with the inspection row as source, or a blank reason",
            'ownership: owner participant ID and name as HUD lists them',
            'management: management agent participant ID and name as HUD lists them',
            'money: award records found by its contract numbers (Award IDs), with the award records as source, or a blank reason',
            'money: award amounts as USAspending lists them, summed over those award records, called an obligation',
            'shared detail (address, not identity), admin only: tax-credit projects at the same address text',
            'shared detail (address, not identity), admin only: Seattle LandLord/Tenant code records at the same address text'],
        'cell_rule': 'every cell has source record IDs or a blank reason; a blank is never written as 0',
        'in_findings': 'the findings that hold the property, listed by name; never a count of findings per property',
        'spot_rows': W['spot_rows']},
    'finding_property_sets': {k: v['properties'] for k, v in W['finding_property_sets'].items()},
    'finding_property_set_rule': ("the HUD property IDs a finding's records point to: f1 the inspection row's property; f2 and f3 the property on each owner or agent "
                                  "row; f4 the property whose contract number begins each misplaced Award ID; f5 multifamily property IDs only (public housing "
                                  "developments have no property_id and stay out of the grid); f7 the property IDs at each matched address"),
    'overlap': [{'findings': x['findings'], 'properties_in_both': x['properties_in_both']} for x in W['overlap']],
    'overlap_rule': "distinct HUD property_id in both findings' property sets; every pair is listed, zeros included; a pair with an admin-only finding is admin-only",
    'admin_only_findings': ['export.housing.seattle_landlord_tenant_records_at_hud_addresses'],
    'findings_touching_no_property': W['findings_touching_no_property'],
    'not_shown_must_name': [
        'cause: two records side by side do not show that one led to the other',
        'overlap: findings share properties, so the boxes of the grid are not independent of each other',
        'shared detail: an address or name match is not proof that two records are the same property or the same owner',
        'outside HUD: properties outside HUD programs, and parcels, are not in this view',
        'no property: the manufactured-home complaints and the mortgage counts carry no HUD property ID, so they sit outside the grid']}

# ---------------------------------------------------------------- per-finding entity tables
K['expected_entity_tables'] = {
    'rule': ("Each finding's page names the entities its records point to, as the source lists them, with the source rows. Owners and agents by HUD participant "
             "ID with the properties each holds or runs; properties by HUD property ID; public housing developments by DEVELOPMENT_ID; Award IDs under their "
             "property. Rows in ID order. Complaint-unit findings (Attorney General, CFPB, HMDA) print summary counts by year and by source, never a row per "
             "complaint, complainant or applicant; the businesses and companies stay named in the sealed records."),
    'tables': W['entity_tables']}

# ---------------------------------------------------------------- packet format (readable editions)
K['packet_format'] = {
    'rule': 'Both readable editions follow the elder-care v24 layout, in this order. Every item is checked on both editions unless it says otherwise.',
    'order': ['cover', 'synopsis (cited)', 'Summary: what this record shows', 'How to read this', 'The record in numbers', 'The findings at a glance',
              'How each label is given', 'one page per finding', 'The vectors side by side', 'What is missing, and what it holds back', 'Sources',
              'How to check this yourself'],
    'items': [
        {'id': 'P01', 'item': 'cover', 'check': "The cover carries the cover table (scope, data as of, edition, seal, status), 'What this is' (v0.3 cover rule, carried) and 'In short'."},
        {'id': 'P02', 'item': 'cited synopsis', 'check': ("The sealed report/00-synopsis.md is printed right after the cover, before 'Summary: what this record shows', with every citation "
                                                          "shown as a small grey code; every bullet line of the sealed synopsis is printed; the public edition prints no code of an admin-only item.")},
        {'id': 'P03', 'item': 'How to read this', 'check': "Explains 'Present in the bundle' (status found) and 'Candidate', the kinds, the grey codes, and says no score, rating, rank or confidence number appears; HUD's published score is named as HUD's, never ours."},
        {'id': 'P04', 'item': 'The record in numbers', 'check': 'One row per manifest total, in manifest order, each with its count unit and a D: source code.'},
        {'id': 'P05', 'item': 'The findings at a glance and How each label is given', 'check': ("One row per finding the edition prints, with count, unit, status and kind; then each one's kind rule and status rule. "
                                                                                              "The public edition says how many findings it holds back and why.")},
        {'id': 'P06', 'item': 'one page per finding', 'check': ("Each finding the edition prints has its own page: title, status and kind, the statement with its F: code, 'What the law says' with every quoted law "
                                                                 "passage and its Q: code (or, where the finding quotes none, a sentence saying it sets records side by side and states no rule), "
                                                                 "'What these files can't show' with every item, and the entity table whose row count equals expected_entity_tables.")},
        {'id': 'P07', 'item': 'The vectors side by side', 'check': ("Prints the view's not_shown list; a coverage table equal to T24; the overlap grid, each box equal to expected_cross_vector.overlap and each diagonal "
                                                                     "box equal to the finding's property-set size; and the property-by-property table, one row per property in property_id order. "
                                                                     "The public edition leaves out admin-only findings, pairs and address cells and says so.")},
        {'id': 'P08', 'item': 'named as HUD lists them', 'check': 'Owners and management agents are named exactly as HUD lists them, beside their participant IDs, in the f2 and f3 pages and in the property table.'},
        {'id': 'P09', 'item': 'What is missing, and what it holds back', 'check': "Every gap's required item is printed with what it holds back."},
        {'id': 'P10', 'item': 'Sources', 'check': 'One row per document in data/documents.json with its full 64-character sha256 (the doc_id).'},
        {'id': 'P11', 'item': 'How to check this yourself', 'check': 'Names the number of source files, says a rebuild must give the same seal, and that the twelve end checks must pass.'},
        {'id': 'P12', 'item': 'two editions', 'check': ("A public edition and an admin edition. The public one names, with counts, what it holds back (admin-only records and findings, which rest on "
                                                       "address or name text alone); the admin one prints them, labeled shared detail, not identity.")}]}

# ---------------------------------------------------------------- synopsis rule restated (the only v0.3 rule changed)
old_front = K['synopsis']['readable_front']
K['synopsis']['readable_front'] = ("In both readable editions the sealed synopsis comes right after the cover page and before 'Summary: what this record shows', "
                                   "with its citation codes shown as small grey codes, as the elder-care v24 edition prints them.")
K['restated_from_v0_3'] = [{
    'id': 'SYN_FRONT', 'on': '2026-12-20',
    'why': ("v0.3 printed the synopsis without citation codes and placed it before report 01. Alexander asked every lane to match the elder-care v24 edition "
            "(18:31 UTC), which prints the sealed synopsis with its codes as small grey codes and replaces the printed markdown reports with the structured "
            "sections in packet_format. The sealed report/00-synopsis.md itself is unchanged in shape; only how the readable edition prints it changes."),
    'v0_3': old_front, 'v0_4': K['synopsis']['readable_front']}]

# ---------------------------------------------------------------- new traps
K['traps_must_not_appear'] += [
    {'id': 'X17', 'trap': 'A score by another name in the cross-finding section',
     'check': "The vectors section computes no coefficient, correlation, composite, index, rating or rank, and gives no count of findings per property; a property's findings are listed by name."},
    {'id': 'X18', 'trap': 'Comparative or causal wording beside side-by-side records',
     'check': "The vectors section text uses none of: higher, lower, worse, better, associated, linked, caused, because, due to, drives, explains."},
    {'id': 'X19', 'trap': 'Property table ordered by score',
     'check': "The property-by-property table is in property_id number order; its inspection column says HUD's published score."},
    {'id': 'X20', 'trap': 'Admin-only item printed in the public edition',
     'check': 'No R: or F: code of an admin-only record or finding appears anywhere in the public edition, and no address-match cell or admin finding page is printed there.'}]

K['added_in_v0_4'] = [
    {'id': 'T24', 'on': '2026-12-20', 'why': 'coverage of the cross-vector view, from recount housing_key_recount_crossvector_v1'},
    {'id': 'expected_cross_vector', 'on': '2026-12-20', 'why': 'the cross-finding section Alexander asked for (v24 packet format)'},
    {'id': 'expected_entity_tables', 'on': '2026-12-20', 'why': 'one page per finding with its named entities'},
    {'id': 'packet_format', 'on': '2026-12-20', 'why': 'P01-P12, the v24 layout'},
    {'id': 'X17-X20', 'on': '2026-12-20', 'why': 'the elder-care key carries the same traps for its vectors view (X34, X35, X51) and its public edition'}]
K['expected_end_condition'] += (" v0.4 adds: data/cross_vector.json sealed with the values in expected_cross_vector and T24; both readable editions in the "
                                "packet_format order with P01-P12 met; traps X17-X20 absent.")
K['recount_v0_4'] = {'script': 'housing_key_recount_crossvector_v1.py (mode wa)', 'output': 'housing_key_recount_crossvector_v1_wa_output.json',
                     'inputs_sha256': CV['inputs']}
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(K, f, indent=1, ensure_ascii=False)
    f.write('\n')
print(OUT, len(K['expected_totals']), 'totals,', len(K['traps_must_not_appear']), 'traps,', len(K['packet_format']['items']), 'packet items')
