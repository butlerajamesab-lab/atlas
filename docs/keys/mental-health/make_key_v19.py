#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.19 from key v0.18, recount v19 and the sealed v16 bundle. No count is typed by hand: every
count comes from key_recount_v19.py's output (read straight from the NPPES December 2026 V2 zip, CMS's hospital enrollment file of
2026-11-12 and NUCC's code set 26.1) or from the v16 bundle's own sealed files.

v17 changes one thing: the organization provider numbers (NPPES, entity type 2) with a Washington primary business practice location
that hold a NUCC mental health code in any taxonomy slot become their own population in a new explorer spine, 'provider_number',
beside the 33-hospital CCN roster and never added to it. A link row joins a provider number to a roster hospital only through a CMS
hospital enrollment row that carries both the NPI and the CCN (official ID). Why: Alexander's wider-roster direction (2026-12-20 03:17
UTC: one layer per version, NPPES organization numbers among them) and his rule that WA is the proof set (03:23 UTC). Format agreed
with the Prism lane (2026-12-20 10:08 UTC): population ids "npi:<npi>"; link rows in the prescriber spine's shape; the unit says which
taxonomy slot counts; spine id "provider_number"; kept out of facility_total.
Usage: python3 -I make_key_v19.py <key v0.18> <recount v19 output> <v16 bundle dir> <nucc MANIFEST.json> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); B16 = sys.argv[3]; NM = json.load(open(sys.argv[4]))
assert K['key_version'] == '0.18'
assert R['wa_npis'] == R['wa_in_scope_primary'] + R['wa_in_scope_secondary_only'] and R['deactivated_rows_seen'] == 0
assert R['wa_roster_pair_npis'] == R['wa_roster_pair_ccns'] == len(R['wa_roster_pairs']) and all(v == 1 for v in R['enrollment_rows_per_pair'].values())
assert R['pairs_held_in_v16_all_rows_equal'] and not R['wa_npis_already_entities_in_v16']
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
f = lambda v: f'{v:,}'
man = json.load(open(os.path.join(B16, 'manifest.json')))
meta = json.load(open(os.path.join(B16, 'export_meta.json')))
T = {t['id']: t['value'] for t in man['totals']}
assert [t['id'] for t in man['totals']][-1] == 'T67' and len(man['totals']) == 67
IN, LEFT = list(R['in_scope_codes']), list(R['left_out_codes'])
nucc = [x for x in NM['files'] if x['file'] == 'nucc_taxonomy_261.csv'][0]
STREAM, ENR_NEW = 'nppes_org_wa_mh', 'cms_unit_hospital_enrollment'
LABEL = 'provider_entered_in_nppes'
UNIT = 'organization provider numbers (NPPES) holding a NUCC mental health code in any taxonomy slot'
HEAD = '## Organization provider numbers (NPPES), their own population (T68 to T71)'
NPP_DOC = '91968ae618cc08fef1eea70dbdb185d6d3ead65441d1ebc4c18feec334e9abae'
ENR_DOC = 'd7ce302f73195b3ce6018291f3ee82af0ec026e51a3145bb9af41be8fbaa194e'
code_names = {c: ' '.join(x for x in R['in_scope_codes'][c][:2] if x) for c in IN}
left_names = {c: ' '.join(x for x in R['left_out_codes'][c] if x) for c in LEFT}
NEW = R['wa_npis'] + len(R['new_enrollment_rows_ids'])

K['key_version'] = '0.19'
K['written'] = '2026-12-20, before any v17 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.19 for the WA mental-health facilities bundle, written before any v17 builder change. v17 changes one thing: '
               f"the {f(R['wa_npis'])} organization provider numbers (NPPES, December 2026) with a Washington primary business practice location that hold a "
               "NUCC mental health code in any taxonomy slot become their own population in a new explorer spine, 'provider_number', beside the 33-hospital "
               f"CCN roster and never added to it. {R['wa_roster_pair_npis']} of them are linked to {R['wa_roster_pair_ccns']} roster hospitals, each through the CMS "
               'hospital enrollment row (2026-11-12) that carries both the NPI and the CCN; no link is made by name or address. Every v16 record, quote, '
               'finding, law row and total T01 to T67 stays as sealed.')
K['expected_totals'] += [
    {'id': 'T68', 'what': ('NPPES organization provider numbers (entity type 2, active, December 2026 file) whose primary business practice location is in '
                           f"Washington and that hold a NUCC mental health code ({', '.join(IN)}) in any of the 15 taxonomy slots, their own population "
                           '(never added to the roster): provider numbers / with a mental health code as the primary taxonomy / with one only in another slot'),
     'value': [R['wa_npis'], R['wa_in_scope_primary'], R['wa_in_scope_secondary_only']], 'count_unit': 'organization provider numbers (NPI)'},
    {'id': 'T69', 'what': ('Explorer files (provider_number spine): official-ID links from a T68 provider number to a roster hospital through a CMS hospital '
                           'enrollment row (2026-11-12) that carries both the NPI and the CCN: rows / provider numbers / hospitals (CCN)'),
     'value': [len(R['wa_roster_pairs']), R['wa_roster_pair_npis'], R['wa_roster_pair_ccns']], 'count_unit': 'rows; provider numbers (NPI); hospitals (CCN)'},
    {'id': 'T70', 'what': (f"T68 provider numbers by NUCC mental health code, in the order {', '.join(IN)} (a provider number that holds several codes is "
                           'counted under each)'),
     'value': [R['wa_by_code'][c] for c in IN], 'count_unit': 'organization provider numbers (NPI) per code'},
    {'id': 'T71', 'what': (f"Washington organization provider numbers left out of T68 because they hold only codes outside it, by code, in the order {', '.join(LEFT)} "
                           f"(NUCC: {'; '.join(left_names[c] for c in LEFT)}); counted under each such code they hold; in no other total"),
     'value': [R['wa_left_out_only_by_code'][c] for c in LEFT], 'count_unit': 'organization provider numbers (NPI) per code'}]
NEWGAP = ("Whether the state licensed each organization for the mental health care its NPPES code names: the NPPES file carries the codes the "
          'organization entered, not a state license check')
K['expected_gaps_must_name'] += [NEWGAP]
K['gap_keywords_v19'] = {'id': 'nppescode', 'keywords': ['nppes', 'licens'], 'note': 'grader GAPKW entry added with key v0.19, before the v17 build'}

SL = K['slice']
SL['spine_order'] = SL['spine_order'] + ['provider_number']
SL['records_spine_rows'] += len(R['wa_roster_pairs'])
VE = SL['visibility_expected']
VE['spine'] = {'public': VE['spine']['public'] + len(R['wa_roster_pairs']), 'admin': VE['spine']['admin']}
VE['records_spine'] = {'public': VE['records_spine']['public'] + len(R['wa_roster_pairs']), 'admin': VE['records_spine']['admin']}
VE['per_spine']['provider_number'] = {'public': len(R['wa_roster_pairs']), 'admin': 0}
RB = SL['records']
RB['record_count'] += NEW
RB['added_after_v6'] = RB.get('added_after_v6', []) + [STREAM, ENR_NEW]
RB['rule'] += (f'; from key v0.19 also the {R["wa_npis"]} records of {STREAM} and the {len(R["new_enrollment_rows_ids"])} records of {ENR_NEW} (v17), '
               'which are not v6 records either')
SL['spines']['provider_number'] = {
    'spine_id': 'provider_number', 'stream': STREAM, 'record_label': LABEL,
    'population_total': R['wa_npis'], 'population_unit': UNIT, 'population_id_basis': 'the NPI (NPPES organization provider number)',
    'population_ids_rule': "'npi:' + the NPI of each nppes_org_wa_mh record, sorted; one record per NPI",
    'population_npis_sha256': R['wa_npis_sha256'], 'population_npis_rule': 'sha256 of the bare NPIs in ascending order, one per line, no trailing newline',
    'primary_figure': R['wa_in_scope_primary'], 'primary_figure_unit': 'of them with a mental health code as the primary taxonomy (a figure, not a population)',
    'key_system': 'npi', 'rows': len(R['wa_roster_pairs']), 'official_id_rows': len(R['wa_roster_pairs']), 'name_only_rows': 0,
    'npis_linked': R['wa_roster_pair_npis'], 'ccns_linked': R['wa_roster_pair_ccns'],
    'pairs': R['pairs_with_enrollment_ids'], 'pairs_rule': "'NPI|CCN|ENROLLMENT ID' of each link row: key_value, entity_id, and the ENROLLMENT ID field of the record it points to",
    'link_streams': ['cms_hospital_enrollment', ENR_NEW],
    'spine_row': ("key_system npi, key_value = the T68 NPI, entity_id = the roster CCN, record_id = the CMS hospital enrollment record (2026-11-12) whose NPI and "
                  "CCN fields are that pair, doc_id = that record's document, name_as_listed = the record's ORGANIZATION NAME, label official_id, "
                  'visibility public, visibility_reason null; one row per pair, ordered by key_value then entity_id'),
    'enrollment_records': {'held_since_v6': R['pairs_held_in_v16_enrollment_records'],
                           'new_stream': ENR_NEW, 'new_records': len(R['new_enrollment_rows_ids']), 'new_records_ids': R['new_enrollment_rows_ids'],
                           'new_records_fields_sha256': R['new_enrollment_rows_fields_sha256'],
                           'new_records_rule': ("the hospital enrollment rows of general hospitals with psychiatric unit beds that a link row points to, "
                                                "fields as the cms_hospital_enrollment stream keeps them, entity_id = the CCN, doc = the 2026-11-12 enrollment file; "
                                                "a separate stream because cms_hospital_enrollment has held only the psychiatric hospitals' rows since v1 (trap X09)"),
                           'not_carried': 'enrollment rows of the other unit hospitals, which no link row points to'},
    'records': {'fields_kept': R['fields_kept'], 'fields_sha256': R['wa_records_fields_sha256'], 'fields_rule': R['wa_records_fields_rule'],
                'entity_id': 'the bare NPI, id_system npi (as every NPI-keyed record of this bundle)', 'doc_id': NPP_DOC,
                'release': 'NPPES full replacement monthly file, December 2026 (members dated 2026-12-13)',
                'not_kept': 'street lines, mailing address, telephone and fax, authorized official, license number slots, EIN, parent TIN'},
    'codes_in': {c: R['in_scope_codes'][c][:2] for c in IN}, 'codes_left_out': R['left_out_codes'],
    'code_rule': ("a provider number is in T68 when any of its 15 taxonomy slots holds a code of codes_in; primary when such a code carries the primary "
                  "switch Y. codes_left_out (NUCC: developmental disability and physical disability residential treatment, substance use rehabilitation) "
                  "are not mental health codes in NUCC's own definitions and stay out"),
    'state_rule': ("counted by the primary business practice location's state only, so each provider number belongs to one state; NPPES's secondary practice "
                   'locations (pl_pfile) are not used; deactivated numbers carry no details in the dissemination file and are not counted'),
    'nucc_document': {'file_name': nucc['file'], 'doc_id': nucc['sha256'], 'source_url': nucc['url'], 'release': 'NUCC Health Care Provider Taxonomy code set 26.1',
                      'cited_by': 'the report 01 section lines that say what each code means (T70, T71)'},
    'never': ['a provider number in facility_entity_ids or facility_total', 'a provider number joined to a hospital or listing by name or address',
              'one number adding provider numbers to hospitals, listings or prescribers', 'a link row that points to anything but an enrollment record with that NPI and CCN',
              'a provider number counted in two states'],
    'prism_agreement': 'Prism lane 2026-12-20 10:08 UTC: npi:<npi> ids; prescriber-spine row shape; unit names the slot rule; spine id provider_number; out of facility_total',
    'recount': 'key_recount_v19.py (reads the NPPES zip, the enrollment CSV, the NUCC CSV and the v16 bundle directly, not the builder)',
    'section_heading': HEAD,
    'section_must': [['their own population', 'never added together'], ['any taxonomy slot', f(R['wa_in_scope_primary']), f(R['wa_in_scope_secondary_only'])],
                     ['enrollment row', 'both the NPI and the CCN', f"{R['wa_roster_pair_ccns']} of the 33"],
                     ['entered by the organization', 'not a state license'], ['secondary practice locations'], ['no link row', 'proves nothing']],
    'section_ban_numbers': sorted({f(x) for x in (R['wa_npis'] + 33, R['wa_npis'] + 328, R['wa_npis'] + T['T53'][0])}
                                  | {str(x) for x in (R['wa_npis'] + 33, R['wa_npis'] + 328, R['wa_npis'] + T['T53'][0])})}

# synopsis: the new population in Scope and section 5, the new document in Sources, the new gap under What public files cannot show
SY = K['synopsis']
M = SY['section_must']
scope = M['## Scope']
assert scope[1][-1] == 'never added together'
scope[1] = scope[1][:-1] + [f(R['wa_npis']), 'never added together']
src = M['## Sources']
src[0] = [x if not x.endswith('source documents') else f"{len(json.load(open(os.path.join(B16, 'data', 'documents.json')))) + 1} source documents" for x in src[0]]
M['## 5. Beyond the hospitals'] += [[f(R['wa_npis']), 'organization provider numbers', f"{R['wa_roster_pair_ccns']} of the 33"]]
SY['cannot_show_must_cite_new_gap'] = NEWGAP
pops = {'roster': T['T29'][2], 'prescribers': T['T53'][0], 'listings': T['T66'][0], 'provider_numbers': R['wa_npis']}
import itertools
sums = sorted({sum(c) for k in range(2, 5) for c in itertools.combinations(pops.values(), k)})
SY['ban_numbers'] = sorted({f(n) for n in sums} | {str(n) for n in sums})
SY['ban_numbers_why'] = ('sums of populations that are never added together: the 33-hospital roster, the 33,339 Part D prescribers, the 328 SAMHSA listings '
                         f"and the {f(R['wa_npis'])} organization provider numbers")

K['retired_traps'] += [
    {'id': 'X99', 'replaced_by': 'X113', 'why': 'X99 checked v15 against v14; v17 adds records, a document, a gap and totals T68 to T71. X113 checks v17 against v16.'},
    {'id': 'X106', 'replaced_by': 'X113', 'why': 'X106 checked that nothing but the synopsis moved from v15 to v16. X113 checks v17 against v16.'}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] not in ('X99', 'X106')]
K['traps_must_not_appear'] += [
    {'id': 'X107', 'trap': 'A provider number counted as a hospital, or added to the roster or another population',
     'check': (f"facility_total 33 and facility_entity_ids equal key v0.18's; no npi: id among them; slim_index spines.provider_number population_total {R['wa_npis']} "
               f"with population_unit '{UNIT}', primary_figure {R['wa_in_scope_primary']}; no line of report 01, the synopsis or the T68 to T71 lines holds a "
               'section_ban_numbers or synopsis.ban_numbers value')},
    {'id': 'X108', 'trap': 'Population ids that are not the NPIs of the sealed records, or one record per NPI broken',
     'check': (f"exactly {R['wa_npis']} {STREAM} records, one per NPI, each entity_id = its NPI field, label {LABEL}, doc_id the NPPES document, fields exactly "
               "records.fields_kept and their hash records.fields_sha256; spines.provider_number population_ids are 'npi:' + those NPIs, sorted, and the bare NPIs "
               'hash to population_npis_sha256')},
    {'id': 'X109', 'trap': 'A code outside NUCC mental health counted, or a provider number counted in two states',
     'check': ('every record holds a codes_in code in a taxonomy slot and its practice location state is WA; the count of records with a codes_in code '
               f"switched Y is {R['wa_in_scope_primary']}; T70 per code and T71 as expected; the NUCC document is in documents.json with doc_id nucc_document.doc_id")},
    {'id': 'X110', 'trap': 'A link row made any way but through an enrollment row carrying both IDs',
     'check': (f"spine.json has exactly {len(R['wa_roster_pairs'])} provider_number rows, their 'NPI|CCN|ENROLLMENT ID' set equal to pairs; each key_system npi, "
               'key_value a population NPI, entity_id a roster CCN, record_id a record of link_streams whose NPI and CCN fields equal key_value and entity_id, '
               "doc_id the enrollment document, name_as_listed the record's ORGANIZATION NAME, label official_id, visibility public, reason null; 0 name_only rows; "
               'slim_index spines.provider_number rows, official_id_rows, name_only_rows and visibility as keyed; T69 as expected')},
    {'id': 'X111', 'trap': 'Enrollment rows changed, or unit hospitals filed under the psychiatric hospitals\' enrollment stream',
     'check': (f"the 9 cms_hospital_enrollment records are v16's, unchanged; exactly {len(R['new_enrollment_rows_ids'])} {ENR_NEW} records, entity_id = CCN = a "
               "roster unit hospital, fields as keyed (new_records_fields_sha256), each pointed to by exactly one provider_number row")},
    {'id': 'X112', 'trap': 'The provider-number section without its plain limits',
     'check': f"report 01 has the section '{HEAD}' and each group of section_must appears in one of its lines; the new gap (nppescode) is cited in it and under 'What public files cannot show' in the synopsis."},
    {'id': 'X113', 'trap': 'Anything besides the provider-number population moving in v17',
     'check': ("quotes, contradictions, findings, law and routing are byte-identical to v16's; every v16 record is present unchanged and the only other records are "
               f"the {NEW} keyed here; documents = v16's plus the NUCC document; gaps = v16's plus the one new gap; entities = v16's plus one npi entity per new NPI; "
               "spine and records_spine rows other than provider_number's equal v16's; totals T01 to T67 equal v16's; reports 02 is byte-identical; report 01 without "
               'the T68 to T71 lines and the new section, report 03 without the new gap line and report 04 without the NUCC document line equal v16\'s')}]
recs16 = json.load(open(os.path.join(B16, 'data', 'records.json')))
docs16 = json.load(open(os.path.join(B16, 'data', 'documents.json')))
gaps16 = json.load(open(os.path.join(B16, 'data', 'gaps.json')))
ents16 = json.load(open(os.path.join(B16, 'data', 'entities.json')))
rep16 = {r: open(os.path.join(B16, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B16, 'report')))}
K['unchanged_v19'] = {
    'from_seal': meta['seal'],
    'data_file_sha256': {n: sha_f(os.path.join(B16, 'data', n + '.json')) for n in ('quotes', 'contradictions', 'findings', 'law', 'routing')},
    'records_sha256': sha_s('\n'.join(sorted(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in recs16))),
    'records_count': len(recs16),
    'documents_sha256': sha_s('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in docs16))), 'documents_count': len(docs16),
    'gaps_sha256': sha_s('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in gaps16))), 'gaps_count': len(gaps16),
    'entities_sha256': sha_s('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in ents16))), 'entities_count': len(ents16),
    'spine_rows_sha256': sha_s(json.dumps(json.load(open(os.path.join(B16, 'data', 'spine.json'))), sort_keys=True, ensure_ascii=False)),
    'records_spine_rows_sha256': sha_s(json.dumps(json.load(open(os.path.join(B16, 'data', 'records_spine.json'))), sort_keys=True, ensure_ascii=False)),
    'totals_sha256': sha_s(json.dumps(man['totals'], sort_keys=True, ensure_ascii=False)),
    'report_sha256': {r: sha_s(t) for r, t in rep16.items()},
    'sorted_json_rule': 'records, documents, gaps and entities: sha256 of each item as json with sorted keys, sorted, one per line; spine and records_spine: sha256 of the row list as json with sorted keys, in file order',
    'rule': ('v17 = v16 plus the provider-number population (records, entities, the NUCC document, one gap, T68 to T71), its link rows and enrollment records, '
             'one report 01 section and the synopsis lines that name it')}
assert sorted(K['unchanged_v19']['report_sha256']) == ['00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']
K['decision_v19'] = {
    'basis': ("Alexander 2026-12-20 03:17 UTC: widen the WA roster past the 33 CMS hospitals, one layer per version (SAMHSA first, NPPES organization numbers "
              "next); 03:23 UTC: WA is the proof set and every layer goes to every state; 07:47 UTC: allowed nucc.org so each code's meaning is read from NUCC "
              'itself. The Prism lane agreed the format at 10:08 UTC.'),
    'one_change': 'the NPPES organization provider numbers holding a NUCC mental health code, declared as their own population, with official-ID links through enrollment rows',
    'not_changed': 'every v16 record, quote, finding, law row and total T01 to T67; the facility roster; the other five spines',
    'standing_rule': 'Alexander 2026-12-20 03:23 UTC: the national slices get the provider-number population as WA v17 has it, under their own key (national v6).'}
json.dump(K, open(sys.argv[5], 'w'), indent=1, ensure_ascii=False)
print('written v0.19', len(K['traps_must_not_appear']), K['expected_totals'][-4:], SL['records_spine_rows'], VE)
print('scope', scope, 'sources', src, 'ban', SY['ban_numbers'])
