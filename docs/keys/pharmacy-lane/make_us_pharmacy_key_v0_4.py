#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.4.json: v0.3 with the prescriber spine added, written before the spine release
builder and before any bundle carries a spine file. Every v0.3 item is carried and the script stops if one differs.

The spine numbers come from prescriber_spine_recount_v1.py, which reads CMS's raw files only (never a release or a bundle).
The seals of the bundles this version supersedes come from the placement record of 2026-12-21.

Usage: python3 -I make_us_pharmacy_key_v0_4.py <key v0.3 json> <spine recount output json> <placement-record.json>
                                                <prism key explorer-prescriber-spine v0.3 json> <out json>"""
import copy, hashlib, json, sys

V3 = json.load(open(sys.argv[1], encoding='utf-8'))
R = json.load(open(sys.argv[2], encoding='utf-8'))
PL = json.load(open(sys.argv[3], encoding='utf-8'))
PRISM_SHA = hashlib.sha256(open(sys.argv[4], 'rb').read()).hexdigest()
PRISM = json.load(open(sys.argv[4], encoding='utf-8'))
assert PRISM['key_id'] == 'explorer-prescriber-spine' and PRISM['version'] == '0.3'
K = copy.deepcopy(V3)
J = V3['definitions']['jurisdictions']
K['key_version'] = '0.4'
K['written'] = '2026-12-22, before the prescriber spine release builder exists and before any pharmacy bundle carries a spine or explorer file'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.3.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['definitions.prescriber_spine and expected.prescriber_spine added (one new release, two new record streams, the explorer files, new totals T20-T23 and U20-U22)',
                                'expected.carried_forward added: every item of the superseded bundle is in the new bundle unchanged',
                                'decided: lines added', 'traps: spine traps added'],
               'unchanged': 'every other item of v0.3, checked by this script; every per-state and roll-up expectation of v0.3 applies to the new versions with the same values'}
K['decided'] = V3['decided'] + [
    'Alexander, 2026-12-21 06:13 UTC: "roaming doctors ... roaming police officers that are like basically committing offenses in one jurisdiction and then moving to another. '
    'We need to make sure that all of these files are able to be cross-correlated across every state line." 2026-12-22 11:05 UTC, in the cross-state thread: "Let\'s go, Captain." '
    '(both relayed and cited by that thread, which read the second as its card option "Use what we already hold first").',
    f"The Prism lane owns the spine rule: prism docs/keys/explorer-prescriber-spine.key.v0.3.json (commit 988dbb9, sha256 {PRISM_SHA}, not frozen), items P14 to P20, "
    "written from this lane's counts before any build. This key follows it. Alexander's to change or freeze.",
    "Mine, his to change: the rows come from one new release, pharmacy-lane/prescriber-spine-2026-12-v1/, which files the same CMS roles by the facility's enrollment state. "
    "The national release and its files are not changed.",
    "Mine, his to change: each bundle keeps its owner-roles records filed by the prescriber's Part D state (as before) and adds the roles at facilities enrolled in its own state. "
    "A role can therefore be in two bundles, or twice in one bundle under two stream names. It is one role, and nothing adds the two filings.",
    "Mine, his to change: data/records_spine.json keeps the nursing-home citation records it already held and adds the role records; the compressed copy is the same bytes. "
    "The Prism lane is told it may ask for a records file with the role records only.",
    "Mine, his to change: inside a bundle a CMS CCN keeps the id system name this bundle has always used (ccn); the explorer files name the same system cms_ccn, as every explorer slice does.",
    "Mine, his to change: no finding is run on the spine in this version. The readable view lists, in one new appendix, the roles held at this state's facilities by prescribers whose Part D state is another.",
]
ps, ns, N = R['per_facility_state'], R['facility_states_with_no_bundle'], R['national']
assert sorted(ps) == sorted(J) and sorted(ns) == ['AS', 'MP', 'VI']
F53 = N['filed_in_the_53_part_d_state_files']
# the roles filed by Part D state are the v0.3 owner-roles expectations: the two recounts must agree before this key is written
v3r = V3['expected']['rollup']['owner_roles']
assert v3r['members_sum'] == [F53['roles'], F53['prescribers']] and v3r['national'] == [N['roles_all'], N['prescribers_all']], (v3r, F53)
assert sum(V3['expected']['per_state'][s]['owner_roles'][0] for s in J) == F53['roles']
seals = {x['jurisdiction']: x['seal'] for x in PL['bundles'] if x['jurisdiction'] in J}
us_seal = [x['seal'] for x in PL['bundles'] if x['folder'] == 'us-pharmacy-lane-2026-12-v1']
assert sorted(seals) == sorted(J) and len(us_seal) == 1
ROLE_COLS = ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'owner_pac_id', 'owner_name_as_published', 'names_agree', 'owner_file', 'owner_file_release',
             'enrollment_id', 'facility_ccn', 'facility_name_as_published', 'facility_city', 'facility_enrollment_state', 'role_code', 'role_text', 'title_as_published',
             'association_date', 'percentage_ownership', 'link', 'visibility']
K['definitions']['prescriber_spine'] = {
    'rule_owner': f'prism docs/keys/explorer-prescriber-spine.key.v0.3.json sha256 {PRISM_SHA} (items P07, P09 to P11, P14 to P20; traps PT06 to PT11)',
    'role': V3['definitions']['owner_roles'].split('; the state is')[0] + '. One role = one owner-file row for one NPI; no role repeats (same NPI, owner file, enrollment and role code)',
    'filing': "a role is filed in the bundle of the FACILITY's enrollment state (ENROLLMENT STATE of CMS's Enrollments file), whatever the prescriber's Part D state",
    'population': "every enrollment in CMS's hospital, skilled nursing, home health, hospice, FQHC and rural health clinic Enrollments files whose ENROLLMENT STATE is that state",
    'two_states': "each role row carries prescriber_part_d_state_2024 (Prscrbr_State_Abrvtn as the Part D file prints it) and facility_enrollment_state (as the Enrollments file prints it), side by side, each named by its file. Nothing says a prescriber moved.",
    'part_d_code_without_a_bundle': "a role at a facility enrolled in a member state, held by a prescriber whose Part D code has no bundle, goes in the facility's state with the code as printed and part_d_code_has_a_bundle = no",
    'no_slice': 'a role at a facility enrolled in AS, MP or VI has no bundle to sit in: it is held in the release, counted and stated in the roll-up, never dropped',
    'entity': {'rule': 'facility_entity_id is the CCN; the one enrollment whose CCN CMS leaves blank takes its CMS enrollment ID',
               'id_system_in_explorer_files': {'CCN': 'cms_ccn', 'enrollment ID': 'cms_pecos_enrollment_id'},
               'id_system_in_entities_json': {'CCN': 'ccn (as every earlier version of these bundles)', 'enrollment ID': 'cms_pecos_enrollment_id'}},
    'release': {'folder': 'pharmacy-lane/prescriber-spine-2026-12-v1/',
                'state_files': {'<st>/<st>-prescriber-owner-roles-by-facility-state.csv': ROLE_COLS + ['prescriber_part_d_state_2024', 'part_d_code_has_a_bundle', 'facility_entity_id', 'facility_id_system', 'link_kind'],
                                '<st>/<st>-facility-enrollments-six-files.csv': ['facility_entity_id', 'facility_id_system', 'enrollment_id', 'facility_ccn', 'enrollments_file', 'enrollments_file_release',
                                                                                 'organization_name_as_published', 'doing_business_as_name_as_published', 'provider_type_text', 'facility_npi_as_published',
                                                                                 'city', 'enrollment_state', 'prescriber_role_rows']},
                'national_files': ['national/us-prescriber-owner-roles-at-facilities-with-no-bundle.csv', 'national/us-facility-enrollments-with-no-bundle.csv',
                                   'national/us-prescriber-spine-by-facility-state.csv'],
                'first_twenty_columns': 'equal, value for value, to the row of the national release (national-2026-12-v1) for the same NPI, owner file, enrollment and role code',
                'order': 'roles by NPI, owner file (hospital, snf, hha, hospice, fqhc, rhc), enrollment ID, role code; facilities by facility_entity_id',
                'link_kind': 'owner_file_role on every row', 'prescriber_role_rows': 'the count of role rows for that enrollment in the same state file (0 when none)'},
    'streams': {'cms_facility_enrollment': 'one record per enrollment of the population; entity = facility_entity_id; fields = the population file row',
                'prescriber_owner_role_by_facility_state': 'one record per role row of the state roles file; entity = facility_entity_id; fields = the roles file row'},
    'spine_row': {'spine_id': 'prescriber', 'key_system': 'npi', 'key_value': 'prescriber_npi', 'entity_id': 'facility_entity_id', 'label': 'official_id', 'visibility': 'public',
                  'name_as_listed': 'prescriber_name (first and last name as the Part D file prints them)', 'record': 'the prescriber_owner_role_by_facility_state record',
                  'one_per': 'role row', 'order': 'key_value, entity_id, record_id'},
    'explorer_files': {'data/slim_index.json': "bundle, domain pharmacy, jurisdiction (USPS code), facility_total and facility_entity_ids (the population), facility_unit, entities (the population only: entity_id, id_system, name_as_listed), "
                                               "findings (as findings.json lists them), spines.prescriber (rows, population_total, population_unit, population_ids, prescribers, facilities_with_a_role), records_spine counts",
                       'data/spine.json': 'the spine rows', 'data/records_spine.json': 'the nursing-home citation records it held before, unchanged, plus the role records the spine points to',
                       'data/explorer_index.json.gz': 'the compact index the Prism reader loads: facility_total, facility_unit, facility_entity_ids, spines, entities [id, name], rows [spine_id, key_system, key_value, entity_id, visibility, label, name, record_id], domain, jurisdiction',
                       'data/records_spine.json.gz': 'the bytes of data/records_spine.json, compressed', 'gzip': 'no file name, mtime 0, so two builds are byte-identical',
                       'population_unit': "enrollments in CMS's hospital, skilled nursing, home health, hospice, FQHC and rural health clinic Enrollments files"},
    'totals': {'T20': 'roles at facilities enrolled in the state: [roles, prescribers, facilities with a role]',
               'T21': 'the population: [enrollments, hospital, snf, hha, hospice, fqhc, rhc]',
               'T22': "those roles by the prescriber's Part D 2024 code: [same state, another state with a bundle, a code with no bundle, prescribers whose code is not this state]",
               'T23': 'explorer files: [spine rows, population ids, entities in the index, records in records_spine, of them role records]'},
    'bundles': {s: ('wa-pharmacy-lane-2026-12-v4' if s == 'WA' else f'{s.lower()}-pharmacy-lane-2026-12-v2') for s in J},
    'supersedes': {s: seals[s] for s in J},
    'rollup': {'name': 'us-pharmacy-lane-2026-12-v2', 'supersedes': us_seal[0],
               'adds': {'rollup_prescriber_spine_national': 'one record: the national figures of expected.prescriber_spine.national, each a distinct count in the whole record set',
                        'rollup_roles_with_no_slice': 'one record per facility state code with no bundle that holds a role (MP, VI): roles, prescribers, enrollments in the population',
                        'U20': '[roles in the 53 bundles, prescribers, facilities with a role, population]', 'U21': '[roles with no bundle to sit in, prescribers holding them]',
                        'U22': '[prescribers with a role outside their Part D state, with roles in two or more facility states, with every role outside their Part D state], counted over the 53 Part D state files'},
               'still': 'no prescriber, citation or owner-role row and no finding'},
}
K['expected']['prescriber_spine'] = {
    'per_state': {s: {'T20': [ps[s]['rows'], ps[s]['prescribers'], ps[s]['facilities_with_a_role']],
                      'T21': [ps[s]['population']['enrollments']] + [ps[s]['population']['by_file'][k] for k in ('hospital', 'snf', 'hha', 'hospice', 'fqhc', 'rhc')],
                      'T22': [ps[s]['rows_part_d_state_same'], ps[s]['rows_part_d_state_other_member'], ps[s]['rows_part_d_code_without_a_bundle'], ps[s]['prescribers_part_d_state_other']],
                      'rows_by_owner_file': ps[s]['rows_by_owner_file'], 'rows_names_agree_no': ps[s]['rows_names_agree_no'], 'rows_blank_ccn': ps[s]['rows_blank_ccn'],
                      'blank_ccn_enrollments_in_population': ps[s]['population']['blank_ccn_enrollments'],
                      'part_d_codes_without_a_bundle': ps[s]['part_d_codes_without_a_bundle']} for s in J},
    'no_slice': {s: {'roles': ns[s]['rows'], 'prescribers': ns[s]['prescribers'], 'population': ns[s]['population']['enrollments']} for s in sorted(ns)},
    'national': {'roles_in_the_53_bundles': N['roles_in_slices'], 'prescribers_in_the_53_bundles': N['prescribers_in_slices'],
                 'facilities_with_a_role_in_the_53_bundles': N['facility_enrollments_in_slices'], 'population_in_the_53_bundles': N['population_in_slices'],
                 'roles_with_no_bundle': N['roles_with_no_slice'], 'prescribers_with_a_role_with_no_bundle': N['prescribers_with_a_role_with_no_slice'],
                 'roles_all': N['roles_all'], 'prescribers_all': N['prescribers_all'], 'facilities_with_a_role_all': N['facility_enrollments_all'], 'population_all_codes': N['population_all_codes'],
                 'rows_names_agree_no': N['rows_names_agree_no_in_slices'], 'rows_blank_ccn': N['rows_blank_ccn_in_slices'],
                 'rows_where_part_d_code_differs_from_facility_state': N['rows_part_d_code_differs_from_facility_state_in_slices'],
                 'rows_by_owner_file': N['rows_by_owner_file_in_slices'],
                 'over_the_53_part_d_state_files': {k: F53[k] for k in ('roles', 'prescribers', 'facility_enrollments', 'rows_facility_state_differs',
                                                                        'prescribers_with_a_facility_state_other_than_part_d_state', 'prescribers_with_roles_in_two_or_more_facility_states',
                                                                        'prescribers_with_every_role_outside_part_d_state', 'most_facility_states_for_one_prescriber')},
                 'under_part_d_codes_without_a_bundle': N['filed_under_part_d_codes_without_a_bundle'],
                 'never_a_national_count': {'sum of the per-state prescriber counts': N['sum_of_per_slice_prescribers_is_state_and_prescriber_pairs'],
                                            'why': 'a prescriber with roles in two states is in two state counts; that sum counts state-and-prescriber pairs'}},
}
assert sum(v['T20'][0] for v in K['expected']['prescriber_spine']['per_state'].values()) == N['roles_in_slices']
assert sum(v['T21'][0] for v in K['expected']['prescriber_spine']['per_state'].values()) == N['population_in_slices']
assert sum(v['T20'][2] for v in K['expected']['prescriber_spine']['per_state'].values()) == N['facility_enrollments_in_slices']   # an enrollment sits in one state
assert all(sum(v['T22'][:3]) == v['T20'][0] and sum(v['T21'][1:]) == v['T21'][0] and sum(v['rows_by_owner_file'].values()) == v['T20'][0] for v in K['expected']['prescriber_spine']['per_state'].values())
K['expected']['carried_forward'] = {
    'rule': 'every document, quote, law row, entity, record, finding, gap and total of the superseded bundle is in the new bundle, same ID and same content; the new bundle adds documents, entities, records, gaps and totals and changes none',
    'per_state_and_rollup_expectations_of_v0.3': 'apply to the new versions with the same values (T01 to T13, F01 to F08, U01 to U13)',
    'T04_and_the_spine': "T04 (roles by the prescriber's Part D state) is unchanged; T20 files the same national set of roles by facility state. Summed over the 53, T04 gives "
                         f"{F53['roles']} and T20 gives {N['roles_in_slices']}; the difference is the {N['roles_in_slices'] - F53['roles']} roles held under Part D codes with no bundle at facilities in member states",
    'reports': 'the synopsis and reports carry every earlier line; lines are added for the spine and none is removed',
}
K['traps'] = V3['traps'] + [
    'a role in the facility-state stream and the same role in the Part D-state stream are one role: no total, line or page adds the two streams',
    'no national prescriber count is a sum of per-state prescriber counts; national counts are distinct NPIs in the whole record set',
    'no wording that a prescriber works at, treats patients at, prescribes at or works shifts at a facility: the link is the owner, officer, director or managing role CMS lists',
    'no wording that a named prescriber moved, relocated or roams: two states side by side, each named by its file',
    'no rank, rate, median, payment total or ordering by count rides into the spine: spine rows in NPI order, facilities in ID order',
    "a facility in the population with no role reads 0 with its total, and no page reads that as no prescriber being tied to it beyond these six owner files",
    "the enrollment whose CCN CMS leaves blank is never given a made-up CCN and never dropped",
    'names never make a row: every spine row is official_id_pac_npi; the rows where the two files print different names stay, with both names shown',
    'each .gz explorer file decompresses to the rows of its sealed source file (the index rows equal spine.json; the records equal records_spine.json byte for byte)',
    'every item of the superseded bundle is carried with the same ID and content; this version adds the spine and nothing else',
    'the spine release changes no earlier release folder; its first twenty role columns equal the national release row for the same role',
]
for k_, v_ in V3.items():
    if k_ in ('key_version', 'written', 'decided', 'definitions', 'expected', 'traps', 'amends'):
        continue
    assert K[k_] == v_, k_
assert K['decided'][:len(V3['decided'])] == V3['decided'] and K['traps'][:len(V3['traps'])] == V3['traps']
assert all(K['definitions'][k] == v for k, v in V3['definitions'].items()) and all(K['expected'][k] == v for k, v in V3['expected'].items())
json.dump(K, open(sys.argv[5], 'w'), indent=1)
n = K['expected']['prescriber_spine']['national']
print(K['key_id'], K['key_version'], 'roles in bundles', n['roles_in_the_53_bundles'], 'prescribers', n['prescribers_in_the_53_bundles'], 'facilities', n['facilities_with_a_role_in_the_53_bundles'],
      'population', n['population_in_the_53_bundles'], 'no bundle', n['roles_with_no_bundle'], 'cross-state', n['over_the_53_part_d_state_files']['prescribers_with_a_facility_state_other_than_part_d_state'])
