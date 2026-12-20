#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.4 from key v0.3, recount v0.4, WA key v0.17 and the sealed v2 slices.
No number is typed by hand.

v0.4 adds one thing to every slice: SAMHSA's FindTreatment.gov listings as the slice's own 'directory' population, the
way WA bundle v15 carries it (WA key v0.17; prism key explorer-directory-listings 0.1, 5186521):
- every listing whose own state is the jurisdiction becomes a record (stream samhsa_findtreatment_<st>_mh, label
  self_reported_to_samhsa_not_joined); WA from the 2026-12-18 read WA v3 to v15 sealed, every other state and DC from
  the 2026-12-20 read; Puerto Rico has no state ID in SAMHSA's guide table and is not read (a named gap, no population);
- the listings are declared in slim_index.spines.directory as their own population ('samhsa:' + record_id), never
  added to the CCN roster;
- the only directory spine rows are address matches between a listing and a roster CCN (the pharmacy lane's street
  address key): admin, shared_detail_not_identity, counted in no total;
- rows whose own state differs from the state searched (18) are carried in the roll-up only, named, in no slice.
Why: Alexander, 2026-12-20 03:17 UTC (widen the roster, SAMHSA first) and 03:23 UTC (standing rule: what is done in one
state is done in every state, WA as the proof set).
v0.3 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.4.py <key_v0.3.json> <recount_v0.4_output.json> <WA_key_v0.17.json> <WA key_recount_v17_output.json>
       <v2 slices parent> <WA v15 records.json> <read MANIFEST.json> <samhsa guide pdf> <out.json>
"""
import hashlib, json, os, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); W = json.load(open(sys.argv[3])); W17 = json.load(open(sys.argv[4]))
V2 = sys.argv[5]; WREC = sys.argv[6]; MAN = json.load(open(sys.argv[7])); GUIDE = sys.argv[8]
assert K['version'] == '0.3' and W['key_version'] == '0.17'
assert sorted(R['per_jurisdiction']) == sorted(K['template']['jurisdictions'])
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_l = lambda xs: sha('\n'.join(sorted(xs)))
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
         'DC': 'District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'IA': 'Iowa', 'ID': 'Idaho',
         'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland',
         'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana', 'NC': 'North Carolina',
         'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NV': 'Nevada', 'NY': 'New York',
         'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina',
         'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia', 'VT': 'Vermont', 'WA': 'Washington',
         'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
SID = {f['state']: f['state_id'] for f in MAN['files']}
WD = W['slice']['spines']['directory']
UNIT = WD['population_unit']; BASIS = WD['population_id_basis']; EUNIT = WD['population_entities_unit']; LABEL = WD['record_label']
FIELDS = ['locator row (as returned)', 'name1', 'name2', 'street1', 'city', 'state', 'zip', 'Facility Type', 'Service Setting', 'Type of Care',
          'Facility Operation', 'License/Certification/Accreditation']

K['version'] = '0.4'
K['written'] = '2026-12-20'
K['written_before'] = "builder 0.4.0 (SAMHSA FindTreatment listings as each slice's own directory population) and the rebuild of every slice and the roll-up under it as -v3"
K['basis'] = list(K['basis']) + [
    "Alexander, 2026-12-20 03:17 UTC: widen the roster past the CMS hospitals, one layer per version, SAMHSA's directory first. WA bundle v15 carried it first (WA key v0.17).",
    "Prism lane key explorer-directory-listings 0.1 (prism 5186521, written before any slice carries it): the listings are their own population; facility_entity_ids stay CCN-only; "
    "the only spine rows are admin address matches; each state slice holds its own state's listings; the 18 rows listing another state are named in the roll-up; Puerto Rico is a named gap.",
]
K['recount'] = {'script': 'key_recount_us_v0.4.py', 'output': 'key_recount_us_v0.4_output.json', 'key_writer': 'make_key_us_v0.4.py',
                'previous': 'key_recount_us_v0.3.py, v0.2 and v0.1 (kept)'}
K['sources']['samhsa_read'] = {'folder': 'project files atlas-mental-health/samhsa-findtreatment-us/read-2026-12-20/ (raw/, MANIFEST.json, pull.py, pull.log)',
                               'manifest_sha256': R['national']['read_2026_12_20_manifest_sha256'], 'read_date': '2026-12-20', 'files': len(MAN['files']),
                               'url_rule': 'https://findtreatment.gov/locator/exportsAsJson/v2?sAddr=%2247.6062,-122.3321%22&limitType=0&limitValue=<state ID>&sType=mh&pageSize=2000&page=1&sort=0',
                               'truncation': 'every file: rows = recordCount (largest 1,066, below pageSize 2000)'}
K['sources']['samhsa_wa'] = {'sha256': R['per_jurisdiction']['WA']['source_sha256'][0], 'file_name': R['per_jurisdiction']['WA']['source_files'][0],
                             'note': 'the WA read of 2026-12-18 that WA bundles v3 to v15 sealed; the WA slice uses it so its records equal WA v15 byte for byte'}
K['sources']['samhsaguide'] = {'sha256': fsha(GUIDE), 'file_name': os.path.basename(GUIDE), 'url': 'https://findtreatment.gov/assets/FindTreatment-Developer-Guide.pdf',
                               'note': 'FindTreatment.gov API Developer Guide, August 17, 2026; Appendix B, Table 3, State ID Table (PDF page 9)'}

T = K['template']
T['builder'] = 'build_mh_federal_slice.py 0.4.0 (written after this key)'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v3'
T['streams']['samhsa_findtreatment_<st>_mh'] = {
    'rule': "one record per row of the jurisdiction's FindTreatment read whose own state field is the jurisdiction (per_jurisdiction.directory.source_files); rows listing another state are counted, not kept, and go to the roll-up",
    'fields': FIELDS,
    'field_rule': 'locator row (as returned) = _irow, kept as the row position in that response only, never an id; name2 empty string when absent; '
                  'the five service lists are the services entries with f2 FT, SET, TC, FOP, LCA, f3 split on ";" and joined by "; "',
    'entity_id_rule': "'samhsa: ' + name1 + ' | ' + (name2 or '') + ' | ' + street1 + ' | ' + city, written as WA v15 sealed it (a missing street prints as None, as in 20 WA listings)",
    'id_system': 'samhsa_name_and_address_as_listed', 'name_as_listed': 'name1', 'label': LABEL,
    'release': "'read 2026-12-20' ('read 2026-12-18' for WA)", 'doc': 'the read file the row came from',
    'record_id_rule': "sha256 of '<stream>|' + json.dumps(fields, sort_keys=True, ensure_ascii=False), as bundle_core computes it"}
T['spines']['directory'] = {
    'population': "slim_index.spines.directory: population_total = N41 first value, population_unit '" + UNIT + "', population_ids = sorted 'samhsa:' + record_id of every listing "
                  "(sha256 of the sorted ids joined by newline = per_jurisdiction.directory.population_ids_sha256), population_id_basis \"" + BASIS + "\", "
                  "population_entities = N41 second value, population_entities_unit '" + EUNIT + "'",
    'rows': WD['spine_row'] + '; one row per (listing, roster CCN) pair whose address keys are equal, so a listing can have more than one row',
    'address_rule': WD['address_rule'],
    'pairs_rule': 'address_pairs_sha256 = sha256 of the sorted lines key_value|entity_id|record_id joined by newline',
    'facility_roster': 'facility_entity_ids and facility_total stay the CCN roster (N04); no listing is a slim index entity (every directory row points to a roster CCN)',
    'records_spine': 'one admin row per listing that has a directory row (per_jurisdiction.directory.listings_matched)',
    'no_read': 'a jurisdiction with no read (Puerto Rico) has no directory spine, no directory population and no SAMHSA record; its gap names why',
    'never': WD['never']}
T['slim_index_must_carry']['spines.directory'] = T['spines']['directory']['population']
T['quotes_must_carry_v0.4'] = {'samhsa_state_id': {
    'rule': "every slice with a read holds one quote from the SAMHSA guide (doc samhsaguide), location 'page 9, Table 3, state ID table', quote_text '<state name> <state ID>' "
            "for its own jurisdiction (per_jurisdiction.directory.state_id_quote); every listing record's doc is the read file",
    'location': 'page 9, Table 3, state ID table'}}
T['not_in_v3'] = [x for x in T['not_in_v2'] if x != 'SAMHSA FindTreatment directory']
assert len(T['not_in_v3']) == len(T['not_in_v2']) - 1

wrec = [r for r in json.load(open(WREC)) if r['stream'] == 'samhsa_findtreatment_wa_mh']
wa_v15_records_sha = sha(json.dumps(sorted(wrec, key=lambda r: r['record_id']), sort_keys=True, ensure_ascii=False))
for st, E in K['per_jurisdiction'].items():
    v = R['per_jurisdiction'][st]
    assert v['roster'] == E['N04_roster_psych_unit_together'][2], st
    v2b = os.path.join(V2, E['bundle_name'], 'bundle')
    v2recs = json.load(open(os.path.join(v2b, 'data', 'records.json')))
    v2sp = json.load(open(os.path.join(v2b, 'data', 'spine.json')))
    v2rs = json.load(open(os.path.join(v2b, 'data', 'records_spine.json')))
    v2tot = json.load(open(os.path.join(v2b, 'data', 'slim_index.json')))['totals']
    assert len(v2recs) == E['record_count'], (st, len(v2recs), E['record_count'])
    E['unchanged_from_v2'] = {'bundle': E['bundle_name'], 'seal': fsha(os.path.join(v2b, 'SHA256SUMS')),
                              'record_ids_sha256': sha_l(r['record_id'] for r in v2recs),
                              'spine_rows_sha256': sha(json.dumps(v2sp, sort_keys=True, ensure_ascii=False)),
                              'records_spine_rows_sha256': sha(json.dumps(v2rs, sort_keys=True, ensure_ascii=False)),
                              'totals_sha256': sha(json.dumps(v2tot, sort_keys=True, ensure_ascii=False)),
                              'rule': 'v3 minus the SAMHSA records, the directory spine rows and their records_spine rows equals v2 exactly; totals N01 to N36 equal v2\'s (the totals list without N41, N42)'}
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v3'
    ex = list(E.get('must_name_extra', []))
    if v['read'] is None:
        E['directory'] = None
        E['directory_gap'] = v['gap']
        ex.append({'id': 'samhsa_noread', 'keywords': ['no state ID', 'FindTreatment'],
                   'why': 'Puerto Rico has no state ID in the guide table, so no FindTreatment read; the count of its listings is unknown, not zero'})
    else:
        d = {k_: v[k_] for k_ in ('read', 'stream', 'source_files', 'source_sha256', 'rows_returned', 'rows_listing_another_state', 'listings',
                                   'distinct_name_address_entities', 'population_ids_sha256', 'record_ids_sha256', 'listings_without_address_key',
                                   'address_match_rows', 'listings_matched', 'ccns_matched', 'listings_matching_more_than_one_ccn', 'address_pairs_sha256')}
        assert d['stream'] == f'samhsa_findtreatment_{st.lower()}_mh'
        d['state_id'] = SID[st]
        d['state_id_quote'] = f'{NAMES[st]} {SID[st]}'
        E['directory'] = d
        E['N41_directory_listings_entities'] = [v['listings'], v['distinct_name_address_entities']]
        E['N42_directory_address_rows_listings_ccns'] = [v['address_match_rows'], v['listings_matched'], len(v['ccns_matched'])]
        E['records_by_stream'][d['stream']] = v['listings']
        E['record_count'] += v['listings']
        E['spine_rows']['directory'] = v['address_match_rows']
        E['records_spine_rows'] += v['listings_matched']
        E['population']['directory'] = [v['listings'], UNIT]
        ex.append({'id': 'samhsa_id', 'keywords': ['no facility ID', 'self-reported'],
                   'why': 'listings carry no CCN, license number or facility ID, so no listing is joined to a hospital'})
    E['must_name_extra'] = ex
    if st == 'WA':
        E['directory']['wa_v15_records_sha256'] = wa_v15_records_sha
        E['directory']['wa_v15_records_rule'] = "sha256 of json.dumps(the WA v15 records of stream samhsa_findtreatment_wa_mh sorted by record_id, sort_keys=True, ensure_ascii=False): every field of every record, byte for byte (prism D06)"

WAE = K['per_jurisdiction']['WA']
tot = {x['id']: x['value'] for x in W['expected_totals']}
pairs = {
    'T66 = N41': [tot['T66'], WAE['N41_directory_listings_entities']],
    'T67 = N42': [tot['T67'], WAE['N42_directory_address_rows_listings_ccns']],
    'v0.17 population_ids_sha256 = directory.population_ids_sha256': [WD['population_ids_sha256'], WAE['directory']['population_ids_sha256']],
    'v0.17 pairs_sha256 = directory.address_pairs_sha256': [WD['pairs_sha256'], WAE['directory']['address_pairs_sha256']],
    'v0.17 recount record_ids_sha256 = directory.record_ids_sha256': [W17['record_ids_sha256'], WAE['directory']['record_ids_sha256']],
    'v0.17 ccns_matched = directory.ccns_matched': [WD['ccns_matched'], WAE['directory']['ccns_matched']],
    'v0.17 listings_without_address_key = directory.listings_without_address_key': [WD['listings_without_address_key'], WAE['directory']['listings_without_address_key']],
    'WA v15 sealed records sha (computed from its records.json) = the recount\'s record ids sha (same set)': [
        sha_l(r['record_id'] for r in wrec), WAE['directory']['record_ids_sha256']],
}
bad = {k_: p for k_, p in pairs.items() if p[0] != p[1]}
assert not bad, bad
K['regression_wa']['rule_v0.4'] = ('the template\'s WA slice must also reproduce the WA bundle v15 directory population and address rows as WA key v0.17 states them, and carry the '
                                   'WA v15 SAMHSA records byte for byte (directory.wa_v15_records_sha256); checked here before the key is written')
K['regression_wa']['pairs_v0.4'] = pairs

RU = K['rollup']
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v3'
N = R['national']
RU['national']['N43_directory_listings_entities_summed_jurisdictions_read'] = [N['listings'], N['distinct_name_address_entities_summed'], N['jurisdictions_read']]
RU['national']['N44_directory_address_rows_listings_ccns_listings_with_more_than_one'] = [N['address_match_rows'], N['listings_matched'], N['ccns_matched'],
                                                                                           N['listings_matching_more_than_one_ccn']]
RU['national']['N45_rows_listing_another_state_carried_here_also_returned_by_listed_state'] = [R['rollup']['rows'], R['rollup']['also_returned_by_listed_state_search']]
s41 = [sum(E['N41_directory_listings_entities'][i] for E in K['per_jurisdiction'].values() if 'N41_directory_listings_entities' in E) for i in (0, 1)]
s42 = [sum(E['N42_directory_address_rows_listings_ccns'][i] for E in K['per_jurisdiction'].values() if 'N42_directory_address_rows_listings_ccns' in E) for i in (0, 1, 2)]
assert s41 == [N['listings'], N['distinct_name_address_entities_summed']] and s42 == [N['address_match_rows'], N['listings_matched'], N['ccns_matched']], (s41, s42)
assert N['listings'] == 13447 and R['rollup']['rows'] == 18   # the Prism key's D07 and D05 figures, copied there from this lane's report
RU['other_state_rows'] = {'stream': R['rollup']['stream'], 'rows': R['rollup']['rows'], 'record_ids_sha256': R['rollup']['record_ids_sha256'],
                          'label': 'listed_state_differs_from_state_searched',
                          'fields': ['state searched'] + FIELDS,
                          'rule': 'one record per row of a read whose own state differs from the state searched (WA from the 2026-12-18 file); in no slice and in no population; '
                                  'docs = the read files they came from',
                          'also_returned_rule': "also returned by its listed state's search = the same name1, name2, street1, city and zip among that state's own rows (none for a state with no read)",
                          'detail': [{k_: r[k_] for k_ in ('record_id', 'state_searched', 'listed_state', 'name1', 'city', 'also_returned_by_listed_state_search')} for r in R['rollup']['detail']]}
RU['records'][R['rollup']['stream']] = R['rollup']['rows']
RU['records_note_v0.4'] = 'the roll-up carries the 18 rows listing another state as records of their own stream (N45) and no listing that a slice holds'

old = [g for g in K['gaps_must_name'] if g['id'] == 'samhsa']
K['gaps_must_name'] = [g for g in K['gaps_must_name'] if g['id'] != 'samhsa']
K['retired_gaps'] = list(K['retired_gaps']) + [dict(old[0], retired_in='0.4', why='the FindTreatment listings are carried from v3 of the slices; a gap saying they are not would be false')]
RU['gaps_must_name_v0.4'] = [{'id': 'samhsa_pr', 'keywords': ['Puerto Rico', 'no state ID']},
                             {'id': 'samhsa_other_state', 'keywords': ['another state', 'in no slice']}]

K['traps']['X27'] = ('directory records: the record id set of the slice\'s samhsa_findtreatment_<st>_mh stream equals directory.record_ids_sha256 and its size N41 first value; field names are '
                     'exactly template.streams fields; every record has label ' + LABEL + ', id system samhsa_name_and_address_as_listed, entity id by the entity_id_rule, release as the template '
                     'says, doc = a read file, and state field = the jurisdiction; no other stream holds a SAMHSA row; for WA the records equal WA v15\'s byte for byte (directory.wa_v15_records_sha256)')
K['traps']['X28'] = ('directory population in slim_index.spines.directory: population_ids = sorted \'samhsa:\' + record_id of the stream (sha = directory.population_ids_sha256), each matching '
                     'samhsa:[0-9a-f]{64} (never the locator row); population_total = N41 first value; unit, basis and entities unit exactly the template\'s; population_entities = N41 second value '
                     '= distinct entity ids of the stream; facility_entity_ids and facility_total unchanged (the roster); no slim index entity is a listing')
K['traps']['X29'] = ('directory spine rows: key_system ccn, key_value = entity_id = a roster CCN, record_id = a listing, name_as_listed = the listing\'s name1, label shared_detail_not_identity, '
                     'visibility admin, reason name_only; count = N42 first value, distinct listings = N42 second, distinct CCNs = N42 third; pairs sha = directory.address_pairs_sha256; '
                     'one admin records_spine row per listing with a directory row and none for any other listing')
K['traps']['X30'] = ('report section "## Treatment directory listings (SAMHSA), their own population (N41, N42)": lines say "their own population" and "never added together", "no facility ID" '
                     'and "no listing is joined to a hospital", "distinct name and address", "shared detail, not identity" and "admin edition"; no line there prints the roster count plus the '
                     'listing count as one number')
K['traps']['X31'] = ('unchanged from v2 (per_jurisdiction.unchanged_from_v2): the record ids other than the SAMHSA stream, the spine rows other than directory, the records_spine rows other than '
                     'those of listings, and the totals other than N41 and N42 equal the sealed v2 slice exactly')
K['traps']['X32'] = ('no read (Puerto Rico): no SAMHSA record, no directory spine or population, no N41 or N42 total, and a gap with "no state ID" and "FindTreatment"; a read slice holds the '
                     'template.quotes_must_carry_v0.4.samhsa_state_id quote exactly for its jurisdiction (doc samhsaguide)')
K['traps']['X33'] = ('roll-up: N43, N44 and N45 equal rollup.national; the other-state rows are records of rollup.other_state_rows.stream with that record id sha and label, each with a doc; '
                     'no roll-up record is in any slice\'s SAMHSA stream; the roll-up names Puerto Rico\'s missing read and the other-state rows in its gaps (rollup.gaps_must_name_v0.4); '
                     'the roll-up declares no directory population')
K['changes_from_v0.3'] = [
    {'what': 'SAMHSA FindTreatment listings as each slice\'s own directory population: one record stream per slice, the directory spine (admin address matches only), N41 and N42 per '
             'jurisdiction, N43 to N45 and the 18 other-state rows in the roll-up',
     'why': 'Alexander\'s 03:17 UTC direction (widen the roster, SAMHSA first) and standing rule (03:23 UTC). WA v15 carried it first; the WA slice reproduces WA key v0.17 and the WA v15 '
            'records byte for byte (regression_wa.pairs_v0.4).'},
    {'what': 'gap samhsa retired; must_name_extra per jurisdiction (samhsa_id; samhsa_noread for Puerto Rico); roll-up gaps samhsa_pr and samhsa_other_state',
     'why': 'the listings are now carried; they carry no facility ID; Puerto Rico has no state ID in SAMHSA\'s table, so its listings are unknown, not zero'},
    {'what': 'unchanged_from_v2 per jurisdiction and traps X27 to X33',
     'why': 'one change per version: everything v2 sealed stays exactly as it was, and the new rows are pinned by record id, population id, pair and quote'},
]
json.dump(K, open(sys.argv[9], 'w'), indent=1, sort_keys=False)
print('written v0.4; N43', RU['national']['N43_directory_listings_entities_summed_jurisdictions_read'], 'N44', RU['national']['N44_directory_address_rows_listings_ccns_listings_with_more_than_one'],
      'N45', RU['national']['N45_rows_listing_another_state_carried_here_also_returned_by_listed_state'], '; WA', WAE['N41_directory_listings_entities'], WAE['N42_directory_address_rows_listings_ccns'])
