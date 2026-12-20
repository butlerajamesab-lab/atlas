#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.16 from key v0.15, recount v16 and the sealed v13 bundle (read for the
unchanged-file fingerprints only). No count is typed by hand: they come from key_recount_v16_output.json.
Usage: python3 -I make_key_v16.py <key v0.15> <recount v16 output> <v13 bundle dir> <out.json>
"""
import hashlib, json, os, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); B13 = sys.argv[3]
assert K['key_version'] == '0.15'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha_l = lambda xs: hashlib.sha256('\n'.join(sorted(xs)).encode()).hexdigest()
STREAM = 'hcris_unit_hospital_cost_report_lines'
L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
assert R['unit_reports'] == 24 and R['unit_ccns_with_report'] == 24 and R['form_line40_quote_present'] and R['roster'] == 33
assert R['v13_psych_hcris_record_ids_sha256'] == 'ee61805675b34cea623a58a866bbf06994b10708700de564ce5ad574c3fb4fac'
recs13 = json.load(open(os.path.join(B13, 'data', 'records.json')))
gaps13 = json.load(open(os.path.join(B13, 'data', 'gaps.json')))
man13 = json.load(open(os.path.join(B13, 'manifest.json')))
q13 = json.load(open(os.path.join(B13, 'data', 'quotes.json')))
unithcris = [g['gap_id'] for g in gaps13 if 'cost reports of the 24 general hospitals' in g['required_item'] and 'not carried' in g['required_item']]
assert len(unithcris) == 1
l40n = R['unit_reports_with_line15_line73_line40'][2]
K['key_version'] = '0.16'
K['written'] = '2026-12-20, before any v14 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.16 for the WA mental-health facilities bundle, written before any v14 builder change. v14 changes one thing: '
               'the FY2024 cost reports of the 24 WA general hospitals with psychiatric unit beds join the public money spine as their own records, '
               'labeled as covering the whole hospital, not the psychiatric unit alone (Alexander, 2026-12-20 03:44 UTC, "Yes both", relayed by the Prism lane). '
               'The money spine goes from 9 to 33 of the 33 roster hospitals (Prism M03 restated). The gap that said those reports were not carried closes, and '
               'one gap says the amounts are whole-hospital. Every v13 record, finding, law row and total T01 to T63 is kept.')
SL = K['slice']
SL['records']['added_after_v6'] = [STREAM]
SL['records']['record_count'] = len(recs13) + R['unit_reports']
SL['records']['rule'] += f"; from key v0.16 also the {R['unit_reports']} records of {STREAM} (v14), which are not v6 records either"
SL['records_spine_rows'] = SL['records_spine_rows'] + R['unit_reports']
VE = SL['visibility_expected']
VE['quotes'] = {'public': VE['quotes']['public'] + 1, 'admin': 0}
VE['spine'] = {'public': VE['spine']['public'] + R['unit_reports'], 'admin': VE['spine']['admin']}
VE['records_spine'] = {'public': VE['records_spine']['public'] + R['unit_reports'], 'admin': VE['records_spine']['admin']}
VE['per_spine']['money'] = {'public': R['money_rows_after'], 'admin': 0}
MS = SL['spines']['money']
MS['streams'] = ['hcris_hosp_pharmacy_lines', STREAM]
MS['source']['rule'] = ('PRVDR_NUM equal to a WA psychiatric hospital CCN (hcris_hosp_pharmacy_lines, carried since v2, unchanged) or to an active WA '
                        f'general hospital with psychiatric unit beds ({STREAM}, new in v14, whole-hospital amounts)')
MS['rows'] = MS['official_id_rows'] = R['money_rows_after']
MS['distinct_key_values'] = R['money_ccns_after']
MS['entities'] = R['money_entities_after']
MS['reports_per_entity'].update({c: 1 for c in R['unit_ccns']})
MS['roster_entities_without_rows'] = []
MS['pairs_sha256'] = R['money_pairs_sha256_after']
MS.pop('unit_hospital_reports_in_file_not_carried', None)
MS['unit_hospital_records'] = {
    'stream': STREAM, 'records': R['unit_reports'], 'ccns': R['unit_ccns'], 'release': 'HCRIS FY2024 (2552-10)', 'label': 'whole_hospital_not_psych_unit',
    'fields': ['CCN', 'Report record number', 'Fiscal year begin', 'Fiscal year end', 'Report status code', L15, L73, L40],
    'record_ids_sha256': R['unit_record_ids_sha256'], 'fields_sha256': R['unit_records_fields_sha256'],
    'fields_rule': 'sha256 of json.dumps(fields, sort_keys=True) per record, ordered by record_id, joined by newline',
    'nmrc_rule': 'NMRC rows A000000, lines 01500, 07300 and 04000, column 00700; a blank stays blank (no amount on that line, not zero)',
    'with_line15_line73_line40': R['unit_reports_with_line15_line73_line40'],
    'line40_quote': {'doc': 'form2552', 'quote_text': '40 04000 Subprovider - IPF', 'kind': 'code_meaning'},
    'doc': 'the hcris document already held (no new document)'}
MS['prism_key'] = MS['prism_key'].replace('M03 9 of 33', 'M03 restated 33 of 33 on Alexander\'s "Yes both" (2026-12-20 03:44 UTC)')
MS['recount'] = 'key_recount_v14.py (psychiatric hospitals) and key_recount_v16.py (the 24 unit hospitals; reads the RPT and NMRC files, the POS CSV and the form PDF directly)'
for t in K['expected_totals']:
    if t['id'] == 'T64':
        t['value'] = [R['money_rows_after'], R['money_ccns_after'], R['roster']]
K['expected_totals'].append({'id': 'T65', 'what': 'FY2024 hospital cost reports (form 2552-10) of WA general hospitals with psychiatric unit beds, whole hospital: reports / hospitals with a report / unit hospitals (T28) / reports with a value on Worksheet A column 7 line 15 / line 73 / line 40 Subprovider - IPF',
                             'value': [R['unit_reports'], R['unit_ccns_with_report'], R['unit_hospitals']] + R['unit_reports_with_line15_line73_line40'], 'count_unit': 'reports'})
K['expected_gaps_must_name'].append(f"Amounts in the {R['unit_reports']} general hospitals' cost reports cover the whole hospital: the psychiatric unit's share is not split out on lines 15 and 73")
K['retired_gaps'].append({'id': 'unithcris', 'gap_id': unithcris[0], 'replaced_by': 'X89, X92',
                          'why': 'The gap said the 24 unit hospitals\' FY2024 cost reports were in the CMS file and not carried. v14 carries them, so it closes. Keys v0.15 and earlier that name it fail that one item on v14 on purpose.'})
K['retired_traps'] += [
    {'id': 'X87', 'replaced_by': 'X92', 'why': 'X87 required T64 10 / 9 / 33 and the not-carried gap; v14 carries the 24 reports.'},
    {'id': 'X88', 'replaced_by': 'X93', 'why': 'X88 checked that nothing but the money spine moved from v12 to v13; v14 adds records and one quote. X93 checks v14 against v13.'}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] not in ('X87', 'X88')]
for t in K['traps_must_not_appear']:
    if t['id'] == 'X84':
        t['check'] = (f"spine.json has exactly {R['money_rows_after']} money rows, one per record of the money streams (hcris_hosp_pharmacy_lines and {STREAM}), pair set pairs_sha256; "
                      "each row key_system ccn, key_value = entity_id = the record's entity_id = its CCN field, label official_id, visibility public with no reason, name_as_listed ''; "
                      f"{R['money_ccns_after']} distinct CCNs, every one in the roster; money rows ordered by key_value then record_id.")
    if t['id'] == 'X85':
        t['check'] = (f"slim_index spines.money: rows {R['money_rows_after']}, official_id_rows {R['money_rows_after']}, name_only_rows 0, visibility {R['money_rows_after']}/0, "
                      "population_total 33 with the T29 unit; every money record is in records_spine.json with release 'HCRIS FY2024 (2552-10)'.")
K['traps_must_not_appear'] += [
    {'id': 'X89', 'trap': 'Unit hospital cost reports carried without the whole-hospital label, at the wrong hospitals, or with fields the key does not name',
     'check': f"exactly {R['unit_reports']} records of {STREAM}: record ids hash to record_ids_sha256 and fields to fields_sha256; each labeled whole_hospital_not_psych_unit, "
              "release 'HCRIS FY2024 (2552-10)', the hcris document, entity_id = its CCN field, one of the 24 unit CCNs, exactly the 8 named fields, and code_quote_ids holding the line 40 quote."},
    {'id': 'X90', 'trap': 'A whole-hospital amount presented as the psychiatric unit\'s own',
     'check': "Every line of the money section that mentions the general hospitals says 'whole hospital' and 'not the psychiatric unit alone'; no line in the bundle's own words calls a line 15 or line 73 amount of a general hospital the unit's, the ward's or psychiatric."},
    {'id': 'X91', 'trap': 'Line 40 read without the form\'s own label, or a blank read as zero',
     'check': f"quotes.json holds a public code_meaning quote '40 04000 Subprovider - IPF' from the form2552 document; the money section says line 40 holds a value in {l40n} of the {R['unit_reports']} reports and that a blank line means no amount on that line, not zero."},
    {'id': 'X92', 'trap': 'The money spine short of the roster, or the closed gap still open',
     'check': f"T64 is {R['money_rows_after']} / {R['money_ccns_after']} / 33 and T65 as expected; no gap says the unit hospitals' cost reports are not carried; one gap says their amounts cover the whole hospital and are not split out; the gaps are v12's 36 ids plus that one (37)."},
    {'id': 'X93', 'trap': 'Anything besides the unit hospital records moving in v14',
     'check': "contradictions, documents, entities, findings, law and routing are byte-identical to v13; every v13 record is kept unchanged; quotes are v13's plus one; totals T01 to T63 equal v13's (the same as v12's)."}]
K['unchanged_v16'] = {
    'from_seal': man13.get('seal') or json.load(open(os.path.join(B13, 'export_meta.json')))['seal'],
    'data_file_sha256': {n: sha_f(os.path.join(B13, 'data', n + '.json')) for n in ('contradictions', 'documents', 'entities', 'findings', 'law', 'routing')},
    'v13_record_ids_sha256': sha_l(r['record_id'] for r in recs13), 'v13_records': len(recs13),
    'v13_quote_ids_sha256': sha_l(q['quote_id'] for q in q13), 'v13_quotes': len(q13),
    'totals_T01_T63_sha256': K['unchanged_v15']['totals_T01_T63_sha256'],
    'gap_ids_kept': sorted(g['gap_id'] for g in gaps13 if g['gap_id'] != unithcris[0]), 'gaps_expected': len(gaps13),
    'rule': 'v14 = v13 plus the 24 unit hospital records, their 24 money spine rows (spine, records_spine, slim index), the line 40 quote, T64 restated, T65, one report section restated, the not-carried gap closed and one whole-hospital gap added'}
assert K['unchanged_v16']['gap_ids_kept'] == sorted(K['unchanged_v15']['gap_ids_v12'])
K['decision_v16'] = {
    'basis': 'Alexander, 2026-12-20 03:44 UTC in the Prism lane, "Yes both" (relayed by the Prism lane at 03:48 UTC): add the 24 general hospitals with psychiatric units to the money spine, '
             'M03 33 of 33, each report labeled as covering the whole hospital. v13 was already sealed under "Every one that is ready to be sealed, seal it" (03:42 UTC), so this is v14.',
    'one_change': 'the 24 unit hospitals\' FY2024 cost reports as records and money spine rows',
    'line40': 'Worksheet A line 40 is the cost center the form names Subprovider - IPF (quoted). It is carried for the unit hospitals only, as filed, because it is the one line the form gives the psychiatric unit; the psychiatric hospital records stay as v13 has them.',
    'not_changed': 'every v13 record, finding, law row, document and total T01 to T63; the other spines; the facility roster',
    'standing_rule': 'Alexander 2026-12-20 03:23 UTC: the national slices get the money spine as WA v14 has it, under their own key.'}
json.dump(K, open(sys.argv[4], 'w'), indent=1, ensure_ascii=False)
print('written v0.16', K['expected_totals'][-1]['value'], MS['rows'], MS['distinct_key_values'], SL['records']['record_count'], SL['records_spine_rows'], VE)
