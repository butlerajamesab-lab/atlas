#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.3 from key v0.2, recount v0.3 and WA key v0.16. No number is typed by hand.

v0.3 adds one thing to every slice: the public money spine, the way WA bundle v14 carries it (key v0.16).
- every FY2024 hospital cost report (CMS HCRIS, form 2552-10) of the jurisdiction's psychiatric hospital CCNs of any status
  becomes a hcris_hosp_pharmacy_lines record (Worksheet A column 7 of lines 15 and 73; a blank stays blank);
- every FY2024 cost report of the jurisdiction's active general hospitals with psychiatric unit beds becomes a
  hcris_unit_hospital_cost_report_lines record, labeled whole_hospital_not_psych_unit, with line 40 (Subprovider - IPF) too;
- every such record at a roster hospital gets one public official_id money spine row keyed by the CCN.
Why: Alexander's standing rule (2026-12-20 03:23 UTC): WA is the proof set, and what is done in one state is done in every
state. The money spine was his word at 03:06 UTC and the 24 unit hospitals his "Yes both" at 03:44 UTC.
v0.2 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.3.py <key_v0.2.json> <recount_v0.3_output.json> <WA_key_v0.16.json> <sources.json> <out.json>
sources.json: {"hcris": [sha256, file_name], "form2552": [...], "instr2552": [...]}
"""
import json, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); W = json.load(open(sys.argv[3])); S = json.load(open(sys.argv[4]))
assert K['version'] == '0.2' and W['key_version'] == '0.16'
assert sorted(R['per_jurisdiction']) == sorted(K['template']['jurisdictions'])
assert R['national']['hcris_zip_sha256'] == S['hcris'][0]

L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
HEAD = ['CCN', 'Report record number', 'Fiscal year begin', 'Fiscal year end', 'Report status code']
UNIT = W['slice']['spines']['money']['unit_hospital_records']
assert UNIT['fields'] == HEAD + [L15, L73, L40], UNIT['fields']

K['version'] = '0.3'
K['written'] = '2026-12-20'
K['written_before'] = 'builder 0.3.0 (public money spine in every slice) and the rebuild of every slice and the roll-up under it as -v2'
K['basis'] = list(K['basis']) + [
    "Alexander, 2026-12-20 03:06 UTC (Prism lane): \"Let's get that money spine in place.\" WA bundle v13 carried it first.",
    "Alexander, 2026-12-20 03:23 UTC (standing rule): \"If it's done in one state, it has to be done in all the states.\" WA is the proof set; whatever is added for WA is carried to every state and WA is used to check it.",
    "Alexander, 2026-12-20 03:44 UTC (Prism lane): \"Yes both\": the general hospitals with psychiatric unit beds join the money spine with their whole-hospital cost reports, labeled as covering the whole hospital, and the same goes to every state slice. WA bundle v14 carried it first (WA key v0.16).",
]
K['recount'] = {'script': 'key_recount_us_v0.3.py', 'output': 'key_recount_us_v0.3_output.json', 'key_writer': 'make_key_us_v0.3.py',
                'previous': 'key_recount_us_v0.2.py and key_recount_us_v0.1.py (kept)'}
for k_, (sha, fn) in S.items():
    K['sources'][k_] = {'sha256': sha, 'file_name': fn}
K['sources']['hcris']['url'] = 'https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2024.ZIP'
K['sources']['hcris']['rpt_rows'] = R['national']['hcris_file_rows_rpt']
K['sources']['form2552']['url'] = 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240f.pdf)'
K['sources']['instr2552']['url'] = 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240i.pdf)'

T = K['template']
T['builder'] = 'build_mh_federal_slice.py 0.3.0 (written after this key)'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v2'
NMRC = 'NMRC rows A000000, column 00700 (Worksheet A column 7, net expenses for allocation); a blank stays blank (no amount on that line, not zero)'
T['streams']['hcris_hosp_pharmacy_lines'] = {
    'rule': 'one record per FY2024 cost report (RPT row of HOSP10FY2024.ZIP) whose PRVDR_NUM is one of the jurisdiction\'s psychiatric hospital CCNs of any status',
    'fields': HEAD + [L15, L73], 'nmrc_rule': NMRC + '; lines 01500 and 07300', 'release': 'HCRIS FY2024 (2552-10)',
    'code_quote_ids': ['hc15', 'hc73', 'hccol7'], 'label': None,
    'record_id_rule': "sha256 of 'hcris_hosp_pharmacy_lines|' + json.dumps(fields, sort_keys=True, ensure_ascii=False), as bundle_core computes it"}
T['streams']['hcris_unit_hospital_cost_report_lines'] = {
    'rule': 'one record per FY2024 cost report whose PRVDR_NUM is one of the jurisdiction\'s active general or critical access hospitals with PSYCH_UNIT_BED_CNT above 0',
    'fields': HEAD + [L15, L73, L40], 'nmrc_rule': NMRC + '; lines 01500, 07300 and 04000', 'release': 'HCRIS FY2024 (2552-10)',
    'code_quote_ids': ['hc15', 'hc73', 'hc40', 'hccol7'], 'label': 'whole_hospital_not_psych_unit',
    'record_id_rule': "sha256 of 'hcris_unit_hospital_cost_report_lines|' + json.dumps(fields, sort_keys=True, ensure_ascii=False)"}
T['spines']['money'] = {
    'rows': 'one public official_id row per HCRIS record of either stream whose CCN is on the roster, key_system ccn, key_value = entity_id = the record\'s CCN',
    'name_only_rows': 0,
    'population': 'the roster hospitals (N04 third value), unit hospitals (CCN), never prescribers',
    'pairs_rule': 'money_pairs_sha256 = sha256 of the sorted lines key_value|entity_id|record_id joined by newline'}
T['quotes_must_carry'] = {
    'rule': 'every slice that holds an HCRIS record holds these quotes exactly, from the documents named; each HCRIS record\'s code_quote_ids point to them',
    'hc15': {'doc': 'form2552', 'location': 'Worksheet A (form CMS-2552-10, section 4090), line 15', 'quote_text': '15 01500 Pharmacy'},
    'hc73': {'doc': 'form2552', 'location': 'Worksheet A (form CMS-2552-10, section 4090), line 73', 'quote_text': '73 07300 Drugs Charged to Patients'},
    'hc40': {'doc': 'form2552', 'location': 'Worksheet A (form CMS-2552-10, section 4090), line 40', 'quote_text': '40 04000 Subprovider - IPF'},
    'hccol7': {'doc': 'instr2552', 'location': 'section 4013, Worksheet A, column 7',
               'quote_text': 'Column 7--Adjust the amounts in column 5 by the amounts in column 6 (increase or decrease), and extend the net balances to column 7.'}}
T['not_in_v2'] = [x for x in T['not_in_v1'] if x != 'HCRIS cost report lines'] + [
    'drug cost per patient-day, per bed or per patient (Alexander decided on 2026-12-18: no per-day ratio; a blank line is not zero)']
assert len(T['not_in_v2']) == len(T['not_in_v1'])

for st, E in K['per_jurisdiction'].items():
    v = R['per_jurisdiction'][st]
    assert v['N36_money_spine_rows_hospitals_roster'][2] == E['N04_roster_psych_unit_together'][2], st
    assert v['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40'][2] == E['N03_unit_hospitals_beds_fewest_most'][0], st
    for k_ in ('N33_hcris_reports_psych_ccns_with_report', 'N34_psych_reports_with_line15_line73',
               'N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40', 'N36_money_spine_rows_hospitals_roster',
               'hcris_record_ids_sha256', 'hcris_unit_record_ids_sha256', 'money_pairs_sha256', 'money_ccns_sha256'):
        E[k_] = v[k_]
    n33, n35, n36 = v['N33_hcris_reports_psych_ccns_with_report'][0], v['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40'][0], v['N36_money_spine_rows_hospitals_roster'][0]
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v2'
    E['records_by_stream']['hcris_hosp_pharmacy_lines'] = n33
    E['records_by_stream']['hcris_unit_hospital_cost_report_lines'] = n35
    E['record_count'] += n33 + n35
    E['spine_rows']['money'] = n36
    E['records_spine_rows'] += n36
    E['population']['money'] = [E['N04_roster_psych_unit_together'][2], 'hospitals (CCN)']
    ex = []
    if v['N36_money_spine_rows_hospitals_roster'][1] < v['N36_money_spine_rows_hospitals_roster'][2]:
        ex.append({'id': 'money_missing', 'keywords': ['no FY2024 hospital cost report', 'unknown, not zero'],
                   'why': f"{v['N36_money_spine_rows_hospitals_roster'][2] - v['N36_money_spine_rows_hospitals_roster'][1]} roster hospitals have no FY2024 cost report in the CMS file"})
    if n35 and v['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40'][5] < n35:
        ex.append({'id': 'line40_blank', 'keywords': ['line 40', 'not zero'], 'where': 'report text (X25), not gaps',
                   'why': 'some unit hospital reports show no amount on line 40'})
    E['must_name_extra'] = ex

WAE = K['per_jurisdiction']['WA']
tot = {x['id']: x['value'] for x in W['expected_totals']}
MS = W['slice']['spines']['money']
pairs = {
    'T26 = N33': [tot['T26'], WAE['N33_hcris_reports_psych_ccns_with_report']],
    'T27 = N34': [tot['T27'], WAE['N34_psych_reports_with_line15_line73']],
    'T65 = N35': [tot['T65'], WAE['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40']],
    'T64 = N36': [tot['T64'], WAE['N36_money_spine_rows_hospitals_roster']],
    'v0.16 unit record_ids_sha256 = hcris_unit_record_ids_sha256': [UNIT['record_ids_sha256'], WAE['hcris_unit_record_ids_sha256']],
    'v0.16 money pairs_sha256 = money_pairs_sha256': [MS['pairs_sha256'], WAE['money_pairs_sha256']],
    'v0.16 money entities sha = money_ccns_sha256 (= roster sha)': [WAE['roster_ccns_sha256'], WAE['money_ccns_sha256']],
}
bad = {k_: p for k_, p in pairs.items() if p[0] != p[1]}
assert not bad, bad
K['regression_wa']['rule_v0.3'] = ('the template\'s WA slice must also reproduce the WA bundle v14 money spine as WA key v0.16 states it; checked here before '
                                   'the key is written (the psychiatric hospital records match WA v13 record for record: record ids sha in key_recount_us_v0.3_output.json)')
K['regression_wa']['pairs_v0.3'] = pairs
K['regression_wa']['differences_declared'] = [x for x in K['regression_wa']['differences_declared']]
K['regression_wa']['differences_declared'][1] = K['regression_wa']['differences_declared'][1].replace('by-drug rows, HCRIS, ', 'by-drug rows, ')

RU = K['rollup']
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v2'
for k_ in ('N37_hcris_reports_psych_ccns', 'N38_unit_reports_hospitals_with_report_unit_hospitals', 'N39_money_spine_rows_hospitals_roster',
           'N40_reports_at_psych_ccns_outside_slices'):
    RU['national'][k_] = R['national'][k_]
assert RU['national']['N40_reports_at_psych_ccns_outside_slices'] == 0
s33 = sum(E['N33_hcris_reports_psych_ccns_with_report'][0] for E in K['per_jurisdiction'].values())
s35 = sum(E['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40'][0] for E in K['per_jurisdiction'].values())
s36 = sum(E['N36_money_spine_rows_hospitals_roster'][0] for E in K['per_jurisdiction'].values())
assert s33 == RU['national']['N37_hcris_reports_psych_ccns'][0] and s35 == RU['national']['N38_unit_reports_hospitals_with_report_unit_hospitals'][0] \
    and s36 == RU['national']['N39_money_spine_rows_hospitals_roster'][0], (s33, s35, s36)
RU['records_note_v0.3'] = 'the roll-up carries no HCRIS record: every FY2024 report at a psychiatric hospital CCN is in a slice (N40 = 0)'

old = [g for g in K['gaps_must_name'] if g['id'] == 'hcris']
K['gaps_must_name'] = [g for g in K['gaps_must_name'] if g['id'] != 'hcris'] + [
    {'id': 'unit_money_whole', 'keywords': ['whole hospital', 'not split out']}]
K['retired_gaps'] = [dict(old[0], retired_in='0.3', why='the cost report lines are carried from v2 of the slices; a gap saying they are not would be false')]

K['traps']['X20'] = ('HCRIS records: the record id sets of hcris_hosp_pharmacy_lines and hcris_unit_hospital_cost_report_lines equal hcris_record_ids_sha256 and '
                     'hcris_unit_record_ids_sha256 (this pins every field as the recount reads it, so a blank line stays blank and is never 0); field names are exactly '
                     'the template\'s; every unit record is labeled whole_hospital_not_psych_unit and no psychiatric hospital record is')
K['traps']['X21'] = ('money spine rows: key_system ccn, key_value = entity_id = the record\'s CCN field, official_id and public, every key_value on the roster; '
                     'pairs sha = money_pairs_sha256 and distinct key values = N36 second value')
K['traps']['X22'] = 'money spine population = the roster count (N04 third value) with a unit naming hospitals, never prescribers'
K['traps']['X23'] = ('every report line that speaks of the general hospitals\' cost reports (a line holding both "cost report" and "general hospital") says '
                     '"whole hospital" and "not the psychiatric unit alone"')
K['traps']['X24'] = ('no drug cost per patient-day, per day, per bed or per patient is computed: a report line that speaks of the cost reports (cost report, HCRIS, '
                     'line 15, line 73 or line 40) and matches per day, per patient-day, per bed or per patient must carry the sentence "No per-day or per-bed figure is computed."')
K['traps']['X25'] = ('where some unit hospital reports show no amount on line 40 (N35 sixth value below the first), a report line says "line 40" and "not zero"; '
                     'where some roster hospitals have no FY2024 report (N36 second value below the third), a gap names them with "no FY2024 hospital cost report" and '
                     '"unknown, not zero" (per_jurisdiction must_name_extra)')
K['traps']['X26'] = 'every slice holding an HCRIS record holds the four template.quotes_must_carry quotes exactly, and every HCRIS record\'s code_quote_ids point to quotes that exist'
K['changes_from_v0.2'] = [
    {'what': 'public money spine in every slice: two HCRIS record streams, the money spine, N33 to N36 per jurisdiction and N37 to N40 in the roll-up',
     'why': 'Alexander\'s standing rule (03:23 UTC): what WA carries, every state carries. WA v13 and v14 carried the money spine first; the WA slice of this key '
            'reproduces WA key v0.16 (regression_wa.pairs_v0.3).'},
    {'what': 'gap hcris retired; gap unit_money_whole added; must_name_extra per jurisdiction (money_missing, line40_blank)',
     'why': 'the cost report lines are now carried. The general hospitals\' amounts cover the whole hospital and the psychiatric unit\'s share is not split out on lines 15 and 73; '
            'roster hospitals with no FY2024 report are named, their amounts unknown, not zero.'},
    {'what': 'traps X20 to X26', 'why': 'pin the records, the spine rows, the population, the whole-hospital wording, the no-ratio decision, the line 40 blanks and the form quotes'},
]
json.dump(K, open(sys.argv[5], 'w'), indent=1, sort_keys=False)
mm = sum(1 for E in K['per_jurisdiction'].values() if any(x['id'] == 'money_missing' for x in E['must_name_extra']))
print('written v0.3;', 'N37', RU['national']['N37_hcris_reports_psych_ccns'], 'N38', RU['national']['N38_unit_reports_hospitals_with_report_unit_hospitals'],
      'N39', RU['national']['N39_money_spine_rows_hospitals_roster'], '; jurisdictions with roster hospitals lacking a report:', mm)
