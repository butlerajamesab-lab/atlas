#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.7 from key v0.6, recount v0.7, WA key v0.22, the sealed WA bundle v17 and
the sealed national v5 slices. No number is typed by hand.

v0.7 adds one thing to every slice: organization provider numbers from the federal NPPES file as the slice's own
'provider_number' population, the way WA bundle v17 carries it (WA keys v0.19 to v0.22; prism key
explorer-provider-numbers 0.1):
- every active NPPES organization provider number (Entity Type Code 2) whose primary business practice location state is
  exactly the jurisdiction's two-letter code and that holds one of eight NUCC mental health codes in any taxonomy slot
  becomes a record (stream nppes_org_<st>_mh, label provider_entered_in_nppes);
- the provider numbers are declared in slim_index.spines.provider_number as their own population ('npi:' + NPI), never
  added to the CCN roster;
- the only provider_number spine rows are official-ID links: an enrollment row (CMS hospital enrollments 2026-11-12) that
  carries both a population NPI and a roster CCN. The psychiatric hospitals' enrollment rows are already held; the unit
  hospitals' rows that a link points to are added as records of a new stream, cms_unit_hospital_enrollment;
- the provider numbers whose state field is not one of the 52 jurisdiction codes (40: territories outside the 52,
  spelled-out names, foreign regions) are carried in the roll-up only, as written, in no slice.
Why: Alexander, 2026-12-20 03:17 UTC (widen the roster one layer per version) and 03:23 UTC (standing rule: what is done
in one state is done in every state, WA as the proof set). He allowed nucc.org at 07:47 UTC so each code's meaning is read
from NUCC's code set. v0.6 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.7.py <key_v0.6.json> <recount_v0.7_output.json> <WA_key_v0.22.json> <WA v17 bundle dir>
       <v5 slices parent> <nppes zip> <nucc csv> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); W = json.load(open(sys.argv[3])); W17 = sys.argv[4]
V5 = sys.argv[5]; NPPES = sys.argv[6]; NUCC = sys.argv[7]; OUT = sys.argv[8]
assert K['version'] == '0.6' and W['key_version'] == '0.22'
assert sorted(R['per_jurisdiction']) == sorted(K['template']['jurisdictions'])
assert all(v['equal'] for v in R['wa_proof_set'].values()), 'the WA slice must reproduce WA key v0.19 exactly'
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_l = lambda xs: sha('\n'.join(sorted(xs)))
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
items_sha = lambda xs: sha('\n'.join(sorted(sj(x) for x in xs)))        # records, documents, gaps, entities
rows_sha = lambda xs: sha(json.dumps(xs, sort_keys=True, ensure_ascii=False))   # spine and records_spine, in file order
fmt = lambda v: f'{v:,}'
PN = W['slice']['spines']['provider_number']
IN = list(PN['codes_in']); LEFT = list(PN['codes_left_out'])
assert IN == list(R['in_scope_codes']) and LEFT == list(R['left_out_codes'])
KEEP = PN['records']['fields_kept']; assert KEEP == R['fields_kept']
UNIT, BASIS, PUNIT = PN['population_unit'], PN['population_id_basis'], PN['primary_figure_unit']
NPPES_ID, NUCC_ID = fsha(NPPES), fsha(NUCC)
assert NUCC_ID == PN['nucc_document']['doc_id']
W17D = os.path.join(W17, 'data')
w_recs = json.load(open(os.path.join(W17D, 'records.json')))
w_docs = {d['doc_id']: d for d in json.load(open(os.path.join(W17D, 'documents.json')))}
assert NPPES_ID in w_docs and NUCC_ID in w_docs
w_gap = [g for g in json.load(open(os.path.join(W17D, 'gaps.json'))) if g['required_item'].startswith('Whether the state licensed each organization')]
assert len(w_gap) == 1
GAP_TYPE, GAP_ITEM = w_gap[0]['gap_type'], w_gap[0]['required_item']
GAP_ID = sha(GAP_TYPE + '|' + GAP_ITEM)
assert GAP_ID == w_gap[0]['gap_id']
NP_ITEM = ('Organization provider numbers holding a NUCC mental health code whose NPPES practice location state is not one of the 52 jurisdiction codes '
           '(a territory outside them, a spelled-out name or a foreign region): carried in the roll-up only, as written, in no slice')
NP_ID = sha('scope_limit|' + NP_ITEM)
ENR_UNIT = 'cms_unit_hospital_enrollment'

K['version'] = '0.7'
K['written'] = '2026-12-20'
K['written_before'] = "builder 0.6.0 (NPPES organization provider numbers as each slice's own provider_number population) and the rebuild of every slice and the roll-up under it as -v6"
K['basis'] = list(K['basis']) + [
    "Alexander, 2026-12-20 03:17 UTC: widen the roster past the CMS hospitals, one layer per version; NPPES organization provider numbers are the second layer. "
    "WA bundle v17 carried it first (WA keys v0.19 to v0.22, seal 4cf59a5c...). He allowed nucc.org at 07:47 UTC so each code's meaning is NUCC's own.",
    "Prism lane key explorer-provider-numbers 0.1 (prism PR 84): 'npi:' population ids; the prescriber-spine row shape; spine id provider_number; never in facility_total.",
]
K['recount'] = {'script': 'key_recount_us_v0.7.py', 'output': 'key_recount_us_v0.7_output.json', 'key_writer': 'make_key_us_v0.7.py',
                'previous': 'key_recount_us_v0.4.py, v0.3, v0.2 and v0.1 (kept)'}
K['sources']['nppes'] = {'sha256': NPPES_ID, 'file_name': os.path.basename(NPPES), 'member': R['source_zip_member'],
                         'url': 'https://download.cms.gov/nppes/NPPES_Data_Dissemination_December_2026_V2.zip',
                         'note': 'the NPPES dissemination file WA bundle v17 sealed; only entity type 2 rows holding a code of codes_in or codes_left_out are read'}
K['sources']['nucc'] = {'sha256': NUCC_ID, 'file_name': os.path.basename(NUCC), 'url': PN['nucc_document']['source_url'], 'release': PN['nucc_document']['release']}

T = K['template']
T['builder'] = 'build_mh_federal_slice.py 0.6.0 (written after this key)'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v6'
T['streams']['nppes_org_<st>_mh'] = {
    'rule': ("one record per active NPPES organization provider number (Entity Type Code 2; no deactivation date, or a reactivation on or after it) whose "
             "'Provider Business Practice Location Address State Name' is exactly the jurisdiction's code and that holds a codes_in code in any of the 15 taxonomy slots; "
             "secondary practice locations are not used"),
    'fields': KEEP, 'codes_in': PN['codes_in'], 'codes_left_out': PN['codes_left_out'],
    'id_system': 'npi', 'entity_id_rule': 'the NPI field', 'name_as_listed': 'Provider Organization Name (Legal Business Name)', 'label': PN['record_label'],
    'doc': 'the NPPES file (sources.nppes)', 'release': 'as WA bundle v17 writes it for its nppes_org_wa_mh records',
    'record_id_rule': "sha256 of '<stream>|' + json.dumps(fields, sort_keys=True, ensure_ascii=False), as bundle_core computes it",
    'wa': 'the WA slice\'s records of this stream equal WA bundle v17\'s nppes_org_wa_mh records byte for byte (regression_wa.pairs_v0.7)'}
T['streams'][ENR_UNIT] = {
    'rule': ("one record per row of the hospital enrollment file (2026-11-12) whose NPI is a population provider number and whose CCN is a roster general hospital with "
             "psychiatric unit beds; the psychiatric hospitals' enrollment rows stay in cms_hospital_enrollment, unchanged"),
    'fields': list(T['streams']['cms_hospital_enrollment']['fields']),
    'id_system': 'cms_ccn', 'entity_id_rule': 'the CCN field', 'name_as_listed': "the unit hospital's FAC_NAME on the POS file, as cms_hospital_enrollment does for psychiatric hospitals",
    'doc': 'the hospital enrollment file', 'release': '2026-11-12'}
T['spines']['provider_number'] = {
    'population': (f"slim_index.spines.provider_number: population_total = N46 first value, population_unit '{UNIT}', population_ids = 'npi:' + each record's NPI, sorted "
                   f"(the bare NPIs in ascending order joined by newline hash to per_jurisdiction.provider_number.npis_sha256), population_id_basis '{BASIS}', "
                   f"primary_figure = N46 second value, primary_figure_unit '{PUNIT}'"),
    'rows': PN['spine_row'],
    'pairs_rule': PN['pairs_rule'],
    'records_spine': 'one row per enrollment record a provider_number row points to (one per pair)',
    'facility_roster': 'facility_entity_ids and facility_total stay the CCN roster (N04); every provider_number row points to a roster CCN, so slim index entities do not change',
    'never': PN['never']}
T['slim_index_must_carry']['spines.provider_number'] = T['spines']['provider_number']['population']
T['not_in_v6'] = [x for x in T['not_in_v3']]
T['provider_number_section'] = {
    'heading': '## Organization provider numbers (NPPES), their own population (N46 to N49)',
    'must': [['their own population', 'never added together'], ['any taxonomy slot'], ['enrollment row', 'both the NPI and the CCN'],
             ['entered by the organization', 'not a state license'], ['secondary practice locations'], ['no link row', 'proves nothing']],
    'must_numbers': 'one line holds N46 first value; one line holds N46 second and third values; one line holds "<N47 third> of the <N04 third>"',
    'code_table': 'one table row per codes_in code: the code, NUCC classification, NUCC specialization (or none), the N48 count, citing the NPPES and NUCC documents',
    'link_table': 'one table row per provider_number spine row in NPI then CCN order: NPI, organization name (NPPES), CCN, hospital (CMS), enrollment ID, citing the two records'}
T['gaps_v0.7'] = {'nppescode': {'gap_id': GAP_ID, 'gap_type': GAP_TYPE, 'required_item': GAP_ITEM,
                                'rule': 'every slice carries this gap (the WA v17 gap, same id); it is cited in the provider number section and under "What public files cannot show"'},
                  'nppes_not_placed': {'gap_id': NP_ID, 'gap_type': 'scope_limit', 'required_item': NP_ITEM, 'rule': 'the roll-up carries this gap and cites it in its synopsis'}}

# per jurisdiction
w_by_stream = {}
for r in w_recs:
    w_by_stream.setdefault(r['stream'], []).append(r)
SN = K['template']['synopsis']
for st, E in K['per_jurisdiction'].items():
    v = R['per_jurisdiction'][st]
    v5b = os.path.join(V5, E['bundle_name'], 'bundle')
    assert E['bundle_name'].endswith('-v5'), E['bundle_name']
    d5 = {f: json.load(open(os.path.join(v5b, 'data', f + '.json'))) for f in ('records', 'documents', 'gaps', 'entities', 'spine', 'records_spine', 'slim_index', 'quotes',
                                                                               'contradictions', 'findings', 'law', 'routing')}
    man5 = json.load(open(os.path.join(v5b, 'manifest.json')))
    rep5 = {f: open(os.path.join(v5b, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(v5b, 'report')))}
    roster = sorted(d5['slim_index']['facility_entity_ids'])
    assert len(roster) == v['roster'] == E['N04_roster_psych_unit_together'][2], st
    held = {(x['fields']['NPI'], x['fields']['CCN']): x for x in d5['records'] if x['stream'] == 'cms_hospital_enrollment'}
    rsp_ids5 = {x['record_id'] for x in d5['records_spine']}
    assert not any(x['record_id'] in rsp_ids5 for x in held.values()), (st, 'a held enrollment record already has a records_spine row')
    newids = {i.rsplit('|', 1)[0]: i.rsplit('|', 1)[1] for i in v['new_enrollment_rows_ids']}
    pairs = []
    for p_ in v['pairs']:
        n_, c_ = p_.split('|')
        eid = held[(n_, c_)]['fields']['ENROLLMENT ID'] if (n_, c_) in held else newids[p_]
        pairs.append(f'{n_}|{c_}|{eid}')
    assert len(pairs) == len(set(p_.split('|')[0] + '|' + p_.split('|')[1] for p_ in pairs))
    psych = {r['entity_id'] for r in d5['records'] if r['stream'] == 'cms_pos_psych_hospital'}
    assert all((c_ in psych) == ((n_, c_) in held) for n_, c_ in (p_.split('|') for p_ in v['pairs'])), (st, 'held = psychiatric hospital pairs')
    stream = f'nppes_org_{st.lower()}_mh'
    ent5 = {e['entity_id'] for e in d5['entities']}
    E['unchanged_from_v5'] = {
        'bundle': E['bundle_name'], 'seal': fsha(os.path.join(v5b, 'SHA256SUMS')),
        'data_file_sha256': {f: fsha(os.path.join(v5b, 'data', f + '.json')) for f in ('quotes', 'contradictions', 'findings', 'law', 'routing')},
        'records_sha256': items_sha(d5['records']), 'records_count': len(d5['records']),
        'documents_sha256': items_sha(d5['documents']), 'documents_count': len(d5['documents']),
        'gaps_sha256': items_sha(d5['gaps']), 'gaps_count': len(d5['gaps']),
        'entities_sha256': items_sha(d5['entities']), 'entities_count': len(d5['entities']),
        'spine_rows_sha256': rows_sha(d5['spine']), 'records_spine_rows_sha256': rows_sha(d5['records_spine']),
        'slim_index_other_sha256': sha(sj({k_: v_ for k_, v_ in d5['slim_index'].items() if k_ not in ('spines', 'supersedes')})),
        'slim_index_spines_other_sha256': sha(sj(d5['slim_index']['spines'])),
        'totals_sha256': sha(sj(man5['totals'])),
        'report_sha256': {f: sha(t_) for f, t_ in rep5.items()},
        'sorted_json_rule': 'records, documents, gaps and entities: sha256 of each item as json with sorted keys, sorted, one per line; spine and records_spine: sha256 of the row list as json with sorted keys, in file order',
        'rule': ("v6 = v5 plus the provider-number population (records, entities, the NPPES and NUCC documents, one gap, N46 to N49), its link rows, the unit hospitals' "
                 "enrollment records they point to and their records_spine rows, one report 01 section, two document index lines, one report 03 gap line and the synopsis lines that name it. "
                 "So: quotes, contradictions, findings, law and routing byte-identical; records minus the two new streams, documents minus the two new, gaps minus the new one, "
                 "entities minus the new npi entities, spine rows minus provider_number rows, records_spine rows minus those of the records provider_number rows point to, "
                 "the slim index minus spines.provider_number and the supersedes line, and totals minus N46 to N49 all hash to these values; reports 02 and 04 byte-identical; "
                 "report 01 without the N46 to N49 lines, the new section (heading to the next heading) and the two new document index lines, and report 03 without the new gap line, equal v5's")}
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v6'
    E['provider_number'] = {
        'stream': stream, 'npis': v['npis'], 'primary': v['primary'], 'secondary_only': v['secondary_only'],
        'by_code': dict(zip(IN, v['by_code'])), 'left_out_only_by_code': dict(zip(LEFT, v['left_out_only_by_code'])),
        'npis_sha256': v['npis_sha256'], 'records_fields_sha256': v['records_fields_sha256'],
        'records_fields_rule': 'sha256 of the kept fields of each record, json with sorted keys, one per line, in NPI order',
        'pairs': pairs, 'pairs_rule': PN['pairs_rule'], 'rows': len(pairs), 'npis_linked': v['pair_npis'], 'ccns_linked': v['pair_ccns'],
        'held_enrollment_pairs': v['pairs_held_in_v5_enrollment_records'],
        'new_enrollment_records': v['new_enrollment_rows'], 'new_enrollment_records_ids': v['new_enrollment_rows_ids'],
        'new_enrollment_records_fields_sha256': v['new_enrollment_rows_fields_sha256'],
        'new_entities': v['new_npi_entities'], 'npis_already_entities_in_v5': v['npis_already_entities_in_v5'],
        'new_entities_rule': 'one npi entity per population NPI that is not already an entity id in v5; a population NPI already an entity adds none and keeps its v5 entity'}
    E['N46_provider_numbers_primary_other_slot'] = [v['npis'], v['primary'], v['secondary_only']]
    E['N47_link_rows_npis_ccns'] = [len(pairs), v['pair_npis'], v['pair_ccns']]
    E['N48_by_code'] = v['by_code']
    E['N49_left_out_only_by_code'] = v['left_out_only_by_code']
    E['records_by_stream'][stream] = v['npis']
    E['records_by_stream'][ENR_UNIT] = v['new_enrollment_rows']
    E['record_count'] += v['npis'] + v['new_enrollment_rows']
    E['spine_rows']['provider_number'] = len(pairs)
    E['records_spine_rows'] += len(pairs)
    E['population']['provider_number'] = [v['npis'], UNIT]
    E['documents_count_v6'] = len(d5['documents']) + 2
    E['gaps_count_v6'] = len(d5['gaps']) + 1
    E['entities_count_v6'] = len(d5['entities']) + v['new_npi_entities']
    E['must_name_extra'] = list(E.get('must_name_extra', [])) + [{'id': 'nppescode', 'keywords': ['not a state license', 'NPPES'],
                                                                   'why': 'an NPPES code is entered by the organization itself; no file here says what care the state licensed'}]
    # synopsis
    SY = E['synopsis']
    sm = SY['section_must']
    n46, n47, roster_n = v['npis'], len(pairs), v['roster']
    sm['## Scope'] = list(sm['## Scope']) + [[f'{fmt(n46)} organization provider numbers', 'NPPES']]
    srcs = [g for g in sm['## Sources'] if not any(re.match(r'^\d[\d,]* source document', it) for it in g)]
    assert len(srcs) == len(sm['## Sources']) - 1, (st, sm['## Sources'])
    sm['## Sources'] = srcs + [[f'{fmt(len(d5["documents"]) + 2)} source document', 'provider code set']]
    sm['## 5. Beyond the hospitals'] = list(sm['## 5. Beyond the hospitals']) + [[f'{fmt(n46)} organization provider numbers', f'{fmt(v["pair_ccns"])} of the {fmt(roster_n)}', 'both numbers']]
    SY['must_cite_gaps_anywhere'] = sorted(set(SY['must_cite_gaps_anywhere']) | {GAP_ID})
    SY['cannot_show_must_cite_gaps'] = sorted(set(SY['cannot_show_must_cite_gaps']) | {GAP_ID})
    allowed5 = set()
    for t_ in man5['totals']:
        allowed5 |= set(re.findall(r'\d[\d,]*', json.dumps(t_['value']).replace(',', '')))
    newban = []
    for other in [roster_n, E['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank'][0]] + ([E['N41_directory_listings_entities'][0]] if 'N41_directory_listings_entities' in E else []):
        s_ = n46 + other
        if str(s_) not in allowed5 and s_ not in v['by_code'] and s_ != v['primary']:
            newban += [fmt(s_)] + ([str(s_)] if s_ >= 1000 else [])
    SY['ban_numbers'] = sorted(set(SY['ban_numbers']) | set(newban))
    SY['provider_number_lines'] = {
        'scope': "the Scope line that says 'never added together' also names the N46 first value as organization provider numbers in NPPES",
        'sources': 'the Sources line gives the document count (v5 count + 2) and names the provider code set',
        'beyond': "one '## 5. Beyond the hospitals' line: N46 first value organization provider numbers, '<N47 third> of the <N04 third>' hospitals tied by an enrollment row carrying both numbers, citing the nppescode gap",
        'cannot_show': "one 'What public files cannot show' line citing the nppescode gap"}
    v5syn = rep5['00-synopsis.md']
    E['synopsis_from_v5'] = {'bundle': E['unchanged_from_v5']['bundle'], 'synopsis_sha256': sha(v5syn),
                             'without_changed_lines_sha256': None,
                             'rule': ("drop from each synopsis the Scope fact line holding 'never added together', the first Sources fact line, and every line citing the nppescode gap; "
                                      "what remains of v6 equals what remains of v5")}
    lines5 = v5syn.split('\n'); keep5, cur, first_src = [], None, True
    for l_ in lines5:
        if l_.startswith('## '):
            cur = l_
        if cur == '## Scope' and l_.startswith('- ') and 'never added together' in l_:
            continue
        if cur == '## Sources' and l_.startswith('- ') and first_src:
            first_src = False; continue
        if l_.startswith('- ') and f'[G:{GAP_ID[:12]}' in l_:
            continue
        keep5.append(l_)
    E['synopsis_from_v5']['without_changed_lines_sha256'] = sha('\n'.join(keep5))
    if st == 'WA':
        E['provider_number']['wa_v17_records_sha256'] = sha(sj(sorted(w_by_stream['nppes_org_wa_mh'], key=lambda r: r['record_id'])))
        E['provider_number']['wa_v17_unit_enrollment_records_sha256'] = sha(sj(sorted(w_by_stream[ENR_UNIT], key=lambda r: r['record_id'])))
        E['provider_number']['wa_v17_rule'] = ("sha256 of json.dumps(the WA v17 records of the stream sorted by record_id, sort_keys=True, ensure_ascii=False): every field of every "
                                               "nppes_org_wa_mh and cms_unit_hospital_enrollment record, byte for byte")

WAE = K['per_jurisdiction']['WA']
tw = {x['id']: x['value'] for x in W['expected_totals']}
pairs_v07 = {
    'T68 = N46': [tw['T68'], WAE['N46_provider_numbers_primary_other_slot']],
    'T69 rows = N47 first': [PN['rows'], WAE['N47_link_rows_npis_ccns'][0]],
    'T70 = N48': [tw['T70'], WAE['N48_by_code']],
    'T71 = N49': [tw['T71'], WAE['N49_left_out_only_by_code']],
    'v0.22 provider_number.pairs = per_jurisdiction WA pairs': [sorted(PN['pairs']), sorted(WAE['provider_number']['pairs'])],
    'v0.22 population_npis_sha256 = npis_sha256': [PN['population_npis_sha256'], WAE['provider_number']['npis_sha256']],
    'v0.22 records.fields_sha256 = records_fields_sha256': [PN['records']['fields_sha256'], WAE['provider_number']['records_fields_sha256']],
    'v0.22 new enrollment records = new_enrollment_records': [PN['enrollment_records']['new_records'], WAE['provider_number']['new_enrollment_records']],
    'v0.22 new_records_fields_sha256 = new_enrollment_records_fields_sha256': [PN['enrollment_records']['new_records_fields_sha256'], WAE['provider_number']['new_enrollment_records_fields_sha256']],
    'WA v17 records of the stream (count) = N46 first': [len(w_by_stream['nppes_org_wa_mh']), WAE['N46_provider_numbers_primary_other_slot'][0]],
}
bad = {k_: p for k_, p in pairs_v07.items() if p[0] != p[1]}
assert not bad, bad
K['regression_wa']['rule_v0.7'] = ("the template's WA slice must reproduce WA bundle v17's provider-number population, link rows and enrollment records as WA key v0.22 states them, "
                                   "and carry the WA v17 nppes_org_wa_mh and cms_unit_hospital_enrollment records byte for byte; checked here before the key is written")
K['regression_wa']['pairs_v0.7'] = pairs_v07

RU = K['rollup']
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v6'
N = R
s46 = [sum(E['N46_provider_numbers_primary_other_slot'][i] for E in K['per_jurisdiction'].values()) for i in (0, 1, 2)]
s47 = [sum(E['N47_link_rows_npis_ccns'][i] for E in K['per_jurisdiction'].values()) for i in (0, 1, 2)]
assert s46[0] == N['placed_in_a_slice'] and s46[0] + N['not_placed'] == N['national_active_in_scope_npis']
RU['national']['N50_provider_numbers_national_in_slices_outside'] = [N['national_active_in_scope_npis'], N['placed_in_a_slice'], N['not_placed']]
RU['national']['N51_link_rows_npis_ccns_summed'] = s47
RU['national']['N52_provider_numbers_outside_by_state_field'] = N['not_placed_by_state_field']
RU['provider_numbers_outside'] = {'stream': 'nppes_org_not_in_a_slice', 'rows': N['not_placed'], 'npis_sha256': N['not_placed_npis_sha256'],
                                  'label': PN['record_label'], 'fields': KEEP,
                                  'rule': ("one record per active provider number holding a codes_in code whose practice location state field is not one of the 52 jurisdiction codes, "
                                           "its fields as written (a spelled-out 'PUERTO RICO' is not placed in PR, and 'GEORGIA' is not placed in GA: the field is read as written); "
                                           "in no slice and in no population; doc = the NPPES file"),
                                  'by_state_field': N['not_placed_by_state_field']}
RU['records']['nppes_org_not_in_a_slice'] = N['not_placed']
RU['every_provider_number_once'] = (f"sum of per-slice nppes_org_<st>_mh records plus the roll-up's nppes_org_not_in_a_slice records = N50 first value ({fmt(N['national_active_in_scope_npis'])}); "
                                    "no NPI in two bundles")
RU['gaps_must_name_v0.7'] = [{'id': 'nppes_not_placed', 'gap_id': NP_ID, 'keywords': ['not one of the 52', 'roll-up only']}]
RS = RU['synopsis']
RS['section_must']['## Scope'] = list(RS['section_must']['## Scope']) + [[f"{fmt(N['placed_in_a_slice'])} organization provider numbers", 'NPPES']]
srcs = [g for g in RS['section_must']['## Sources'] if not any(re.match(r'^\d[\d,]* source document', it) for it in g)]
assert len(srcs) == len(RS['section_must']['## Sources']) - 1
v5ru = os.path.join(V5, 'us-mental-health-federal-cms-2026q3-v5', 'bundle')
ru_docs5 = json.load(open(os.path.join(v5ru, 'data', 'documents.json')))
RS['section_must']['## Sources'] = srcs + [[f'{fmt(len(ru_docs5) + 2)} source document', '52 slices']]
RS['section_must']['## 4. Beyond the hospitals'] = list(RS['section_must']['## 4. Beyond the hospitals']) + [
    [fmt(N['national_active_in_scope_npis']), fmt(N['placed_in_a_slice']), fmt(N['not_placed']), 'exactly one bundle'],
    [f'{fmt(s47[2])} hospitals', 'both numbers']]
RS['must_cite_gaps_anywhere'] = sorted(set(RS['must_cite_gaps_anywhere']) | {GAP_ID, NP_ID})
RS['cannot_show_must_cite_gaps'] = sorted(set(RS['cannot_show_must_cite_gaps']) | {GAP_ID})
ru_syn5 = open(os.path.join(v5ru, 'report', '00-synopsis.md'), encoding='utf-8').read()
keep, cur, first_src = [], None, True
for l_ in ru_syn5.split('\n'):
    if l_.startswith('## '):
        cur = l_
    if cur == '## Scope' and l_.startswith('- ') and 'never added together' in l_:
        continue
    if cur == '## Sources' and l_.startswith('- ') and first_src:
        first_src = False; continue
    keep.append(l_)
RU['synopsis_from_v5'] = {'bundle': 'us-mental-health-federal-cms-2026q3-v5', 'seal': fsha(os.path.join(v5ru, 'SHA256SUMS')), 'synopsis_sha256': sha(ru_syn5),
                          'without_changed_lines_sha256': sha('\n'.join(keep)),
                          'rule': ("drop the Scope fact line holding 'never added together', the first Sources fact line, and every line citing the nppescode or nppes_not_placed gap; "
                                   "what remains of v6 equals what remains of v5")}
RU['pins_rule_v0.7'] = 'the v6 roll-up pins the v6 slices (per_jurisdiction.bundle_name) by their seals'

K['traps']['X43'] = ("provider-number records: exactly N46 first value records of nppes_org_<st>_mh, one per NPI, entity_id = the NPI field, id system npi, label provider_entered_in_nppes, "
                     "doc = the NPPES document, field names exactly template.streams fields, state field = the jurisdiction, each holding a codes_in code in a taxonomy slot; the bare NPIs "
                     "in ascending order hash to provider_number.npis_sha256 and the fields to records_fields_sha256; N46 second value records hold a codes_in code switched Y; "
                     "for WA the records equal WA v17's byte for byte")
K['traps']['X44'] = ("provider-number population in slim_index.spines.provider_number: population_ids = 'npi:' + the NPIs, sorted; population_total, population_unit, population_id_basis, "
                     "primary_figure and primary_figure_unit exactly as the template says; facility_entity_ids and facility_total unchanged; no 'npi:' id in facility_entity_ids; "
                     "rows, official_id_rows = N47 first value, name_only_rows 0, visibility all public")
K['traps']['X45'] = ("provider_number spine rows: exactly N47 first value rows, their 'NPI|CCN|ENROLLMENT ID' set = provider_number.pairs; each key_system npi, key_value a population NPI, "
                     "entity_id a roster CCN, record_id a cms_hospital_enrollment or cms_unit_hospital_enrollment record whose NPI and CCN fields are key_value and entity_id, doc_id that "
                     "record's document, name_as_listed its ORGANIZATION NAME, label official_id, visibility public, reason null; rows in key_value then entity_id order; one "
                     "records_spine row per pointed record")
K['traps']['X46'] = ("enrollment records: the cms_hospital_enrollment records are v5's, unchanged; exactly provider_number.new_enrollment_records cms_unit_hospital_enrollment records, "
                     "entity_id = CCN = a roster unit hospital, their 'NPI|CCN|ENROLLMENT ID' list = new_enrollment_records_ids and their fields hash to new_enrollment_records_fields_sha256 "
                     "(json with sorted keys, one per line, in NPI, CCN, enrollment ID order); each pointed to by exactly one provider_number row; for WA they equal WA v17's byte for byte")
K['traps']['X47'] = ("totals and documents: manifest totals N46 to N49 hold the per_jurisdiction values; the NPPES and NUCC documents are in documents.json with the sources' sha256 "
                     "as doc_id; the nppescode gap (template.gaps_v0.7.nppescode.gap_id) is in gaps.json")
K['traps']['X48'] = ("report 01 has template.provider_number_section.heading; each group of its must appears in one line of the section; the numbers rule holds; the code table and link "
                     "table are as the template says; the nppescode gap is cited in the section")
K['traps']['X49'] = ("synopsis: per_jurisdiction.synopsis.section_must (X38) holds with the provider-number groups; the nppescode gap is cited under 'What public files cannot show'; "
                     "synopsis_from_v5: v6 without the changed lines equals v5 without them")
K['traps']['X50'] = 'unchanged from v5 (per_jurisdiction.unchanged_from_v5): everything its rule lists, with the counts: documents v5 + 2, gaps v5 + 1'
K['traps']['X51'] = ("roll-up: N50, N51 and N52 as keyed; exactly N50 third value nppes_org_not_in_a_slice records, their NPIs hashing to provider_numbers_outside.npis_sha256, state fields as "
                     "by_state_field; no NPI of them in a slice; the nppes_not_placed gap carried and cited; per-slice provider numbers plus these = N50 first value")
K['traps']['X52'] = ('the v0.6 checks that pin v4 or v5 as unchanged (X40, X42) are read through unchanged_from_v5 and synopsis_from_v5 for v6; every other v0.6 check holds as written')
K['changes_from_v0.6'] = [{'what': 'NPPES organization provider numbers as each slice\'s own provider_number population, their official-ID link rows to roster hospitals, the unit hospitals\' enrollment rows those rows point to, two documents, one gap, totals N46 to N49 (roll-up N50 to N52), a report 01 section and four synopsis lines; bundle names -v6',
                           'why': "Alexander's 2026-12-20 03:17 and 03:23 UTC directions; WA v17 carried it first (WA keys v0.19 to v0.22)"}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'placed', N['placed_in_a_slice'], 'outside', N['not_placed'], 'link rows', s47)
