#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.7.json from v0.6 (carried, with the names holds restated openly) and the names recount.

Usage: python3 -I make_wa_housing_key_v0_7.py <v0.6.json> <names/names_recount_v1_output.json> <out v0.7.json>

Written 2026-12-21 before builder 0.8.0 or any module, renderer or grader change for the names layer. The new items come from
names/key_items_names.py; every value comes from the recount output (names/recount_names_v1.py, which reads only the raw King County
zips, the HUD property file, the Seattle registration file, the SAM exclusion extract and the court file the bundle already pins).
"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'names'))
import key_items_names as X

K = json.load(open(sys.argv[1], encoding='utf-8'))
O = json.load(open(sys.argv[2], encoding='utf-8'))
OUT = sys.argv[3]
assert K['key_version'] == '0.6' and O['recount'] == 'housing names layer v1' and O['county_fips'] == X.FIPS
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
f = lambda n: f'{n:,}'
before = json.loads(json.dumps(K))
d, sam = O['king_county_deeds'], O['sam_hud_excluded_individuals']
c = O['federal_court_individual_defendants']['by_state'][X.ST]
fmt = dict(named=f(d['named']['value']), counted=f(d['counted_not_named']['value']), non_org=f(d['non_organization_entries']),
           resid=f(d['counted_not_named']['of_which_the_sale_principal_use_reads_residential']), sam_rows=f(sam['hud_individual_rows']),
           court_named=f(c['named']), court_counted=f(sum(v for k, v in c.items() if k.startswith('counted_'))),
           small_named=f(d['complexes_under_5_units']['with_a_name']), small_blank=f(d['complexes_under_5_units']['blank']), screen=sam['marker_screen'])
fmt.update(sam_named=f(sam['by_state'][X.ST]['named']), sam_held=f(sam['by_state'][X.ST]['held_back_by_the_marker_screen']))

# what the recount must agree with in key v0.6 before anything is added (the two keys read the same raw files)
T = {t['id']: t for t in K['expected_totals']}
assert d['roster_sale_rows'] == T['T36']['detail']['buyer']['rows_with_a_kept_organization'] + T['T36']['detail']['buyer']['rows_with_no_party_kept'] + T['T36']['detail']['buyer']['rows_blank']
assert d['non_organization_entries'] == T['T36']['detail']['buyer']['parties_not_kept'] + T['T36']['detail']['seller']['parties_not_kept']
assert d['party_entries']['organization'] == T['T36']['detail']['buyer']['parties_kept'] + T['T36']['detail']['seller']['parties_kept']
assert d['latest_deed_record']['parcels'] == T['T37']['value']
assert sam['by_state'][X.ST]['rows'] == T['T25']['split']['individuals'] and sam['firm_and_special_entity_notes_by_state'][X.ST]['firm_and_special_entity_rows'] == T['T25']['split']['firms'] + T['T25']['split']['special_entities']
assert c['first_defendant_not_an_organization'] == T['T29']['split']['defendants_not_org'] and c['first_defendant_organization'] == T['T29']['split']['defendants_org']
assert O['king_county_attention_lines']['roster_account_rows'] == T['T33']['value']
assert O['hud_individuals']['by_state'][X.ST]['properties'] == T['T01']['value'] if isinstance(T['T01']['value'], int) else True

K['key_version'] = '0.7'
K['written'] = '2026-12-21'
K['written_before_run'] = True
K['status'] = ("Seventh version of the answer key for the Washington housing bundle, written and committed before the sixth edition (v6) is built. It adds the names "
               "layer: system-side people a government record names are carried as the record writes them (deed parties of rental housing under a stated rule, tax "
               "account attention lines, Seattle's registered property contacts, the individuals HUD lists as or beside owners and agents, individuals HUD excluded, "
               "and defendants the United States sued under the Fair Housing Act). Every total and finding of v0.6 is carried unchanged. Three traps, one gap and six "
               "privacy lines of v0.5 and v0.6 that held those names back are restated openly, with the reason. Eight totals (T43 to T50), two findings (f23, f24), "
               "four gaps, ten traps (X46 to X55). v0.1 to v0.6 stay as written and are still graded against the editions they were written for. Not frozen: "
               "freezing keys is Alexander's call.")
D = dict(X.DECIDED)
D['what_went_wrong'] = D['what_went_wrong'].format(**fmt)
D['decided_by_the_builder_his_to_reverse'] = [s.format(**fmt) for s in D['decided_by_the_builder_his_to_reverse']]
D['switch'] = X.SWITCH
K['decided_names'] = D
K['scope']['held_now'] += ["The rule document rules/housing-names-rule-2026-12-21.md (his words of 2026-12-21 and the rules that follow from them); no new data file: the "
                           "names come from files the fifth version already pins"]
K['scope']['count_unit_rule'] += (" New units in v0.7: party entries (a name in a buyer or seller field of one sale row), tax account rows with an attention line, "
                                  "registrations with a contact name, participant ID and name pairs, exclusion records of individuals (SAM Number), court records with a "
                                  "named first defendant. A name is never a unit of identity: names are counted by the exact-name rule and labeled as names.")
K['ids_v0_7'] = X.IDS
K['streams_v0_7'] = {'streams': X.STREAMS, 'expected_counts': X.stream_counts(O), 'fields_kept': X.FIELDS_KEPT,
                     'changed_records': X.CHANGED_RECORDS.format(**fmt),
                     'every_record': "a record that carries a person's name carries the source row's own ID beside it; no field name holds a score-like word (shared check 8)"}
R = dict(X.RULES)
R['marker_screen'] = R['marker_screen'].format(**fmt)
K['rules_v0_7'] = R
NT = X.totals(O)
K['expected_totals'] += NT
NF = X.findings(O)
K['expected_findings'] += NF
K['expected_gaps_must_name'] += X.GAPS[:3]
i_old = K['expected_gaps_must_name'].index(X.RESTATED_GAP['v0_6'])
K['expected_gaps_must_name'][i_old] = X.RESTATED_GAP['v0_7']
K['gap_keywords_v0_7'] = {'rule': "the grader's reading of the four names gaps, fixed here before any build: each list of lower-case words must all appear in one gap's item, "
                                  "reason or blocks text", 'keywords': X.GAP_KEYWORDS,
                          'v0_6_keyword_list_retired': ['trusts', 'estates']}
nc = K['privacy_rules']['never_carried']
for line in X.PRIVACY_REMOVED:
    nc.remove(line)
K['privacy_rules']['never_carried'] = nc + [x for x in X.PRIVACY_NEVER if x not in nc]
K['privacy_rules']['never_carried_lines_removed_in_v0_7'] = X.PRIVACY_REMOVED
K['privacy_rules']['on_record_v0_7'] = X.PRIVACY_ON_RECORD
K['privacy_rules']['admin_only_v0_7'] = X.PRIVACY_ADMIN
K['privacy_rules']['on_record_v0_6'] = K['privacy_rules']['on_record_v0_6'].replace('complex names for complexes of 5 or more units', 'complex names for every complex that has one (v0.7)')
tid = {t['id']: t for t in K['traps_must_not_appear']}
for xid, r in X.TRAP_RESTATED.items():
    old_key = 'v0_5' if 'v0_5' in r else 'v0_6'
    assert tid[xid]['check'] == r[old_key], xid
    tid[xid]['check'] = r['v0_7']
for i, (trap, check) in enumerate(X.TRAPS):
    K['traps_must_not_appear'].append({'id': f'X{46 + i}', 'trap': trap, 'check': check.format(**fmt)})
K['synopsis']['v0_7'] = X.SYNOPSIS
K['expected_entity_tables']['rules_v0_7'] = X.PACKET['tables']
K['packet_format']['v0_7'] = {'section_title': X.PACKET['section_title'], 'order_note': X.PACKET['order_note'], 'finding_titles': X.TITLES}
K['expected_cross_vector']['v0_7'] = {'findings_touching_no_property_add': X.NOPROP,
                                      'rule': "no property cell changes: this version ties no person to a HUD property beyond what HUD's own participant ID already ties"}
K['restated_from_v0_6'] = (
    [{'id': xid, 'on': '2026-12-21', 'why': r['why'], **{k: v for k, v in r.items() if k != 'why'}} for xid, r in X.TRAP_RESTATED.items()]
    + [{'id': 'GAP_PEOPLE_ON_DEEDS', 'on': '2026-12-21', 'why': X.RESTATED_GAP['why'], 'v0_6': X.RESTATED_GAP['v0_6'], 'v0_7': X.RESTATED_GAP['v0_7']},
       {'id': 'PRIVACY_NEVER_CARRIED', 'on': '2026-12-21', 'why': "His 2026-12-21 rule: the six lines held back system-side names a government record publishes.",
        'v0_6': X.PRIVACY_REMOVED, 'v0_7': X.PRIVACY_NEVER},
       {'id': 'DECIDED_KING_COUNTY_LINES_1_3_4', 'on': '2026-12-21',
        'why': "The three builder's choices that held names back are reversed by his rule; lines 2, 5 and 6 stand.",
        'v0_6': [K['decided_king_county']['decided_by_the_builder_his_to_reverse'][i] for i in (0, 2, 3)],
        'v0_7': "see decided_names.decided_by_the_builder_his_to_reverse"},
       {'id': 'ON_RECORD_COMPLEX_NAMES', 'on': '2026-12-21',
        'why': "privacy_rules.on_record_v0_6 said complex names are carried for complexes of 5 or more units; from v0.7 every complex that has a name carries it.",
        'v0_6': before['privacy_rules']['on_record_v0_6'], 'v0_7': K['privacy_rules']['on_record_v0_6']},
       {'id': 'SYNOPSIS_AND_REPORT_WORDING', 'on': '2026-12-21',
        'why': "The fifth edition says, in the synopsis, report 01 and the King County pages, that people are counted and never named, and that excluded individuals are "
               "counted. From the sixth edition those lines say who is named and who is counted. v0.6's synopsis phrase 'never named' is met by the line on tenants, "
               "residents, complainants and applicants.",
        'v0_6': "organizations are named as recorded and people are counted and never named",
        'v0_7': "organizations and, under the deed rule, people, trusts and estates are named as recorded; tenants, residents, complainants and applicants are never named"}])
K['expected_end_condition'] += (" v0.7 adds: T43 to T50 met; f23 and f24 with their gaps, tables and stream counts; every record that carries a person's name carries the "
                                "source row's ID; no person named outside the deed rule, the court rule and the marker screen; no tenant, resident, complainant, "
                                "applicant or individual plaintiff named; no mailing address and no individual's street address, phone, fax or email in any sealed "
                                "file or edition; traps X46 to X55; the public edition holds back T48, T49, T50's groups, f23, f24 and every named court individual; "
                                "every total and finding of v0.1 to v0.6 unchanged; and a build without the rule document gives the fifth edition's data and reports "
                                "byte for byte.")
K['added_in_v0_7'] = [{'id': x, 'on': '2026-12-21', 'why': 'the names layer (his 2026-12-21 09:13 UTC rule)'}
                      for x in ['T43-T50', 'findings f23-f24', 'gaps', 'privacy rules', 'X46-X55', 'synopsis section', 'entity tables', 'stream counts', 'rule document switch']]
K['rule_document_v0_7'] = {'file': 'rules/housing-names-rule-2026-12-21.md', 'kept_at': 'docs/keys/housing/names/housing-names-rule-2026-12-21.md',
                           'sha256': sha(os.path.join(HERE, 'names', 'housing-names-rule-2026-12-21.md')), 'doc_type': 'decision_record',
                           'use': "its presence in the inputs manifest switches the names layer on; report lines that say who is named cite it"}
K['recount_v0_7'] = {'script': 'names/recount_names_v1.py', 'output': 'names/names_recount_v1_output.json', 'output_sha256': sha(sys.argv[2]),
                     'script_sha256': sha(os.path.join(HERE, 'names', 'recount_names_v1.py')), 'sources': O['sources'],
                     'agrees_with_v0_6': "before anything was added, the recount's roster sale rows, organization and non-organization party entries, latest deed records, "
                                         "account rows, HUD exclusion rows and court defendant counts were checked equal to T25, T29, T33, T36 and T37 of key v0.6",
                     'every_state': {'hud_individuals': O['hud_individuals']['all_states'],
                                     'sam_hud_individual_rows': sam['hud_individual_rows'], 'sam_rows_held_back_by_the_marker_screen': sam['held_back_by_the_marker_screen'],
                                     'court': O['federal_court_individual_defendants']['all_states']}}
K['every_state_note_v0_7'] = ("Washington is the proof set (Alexander, 2026-12-20 03:23 UTC). The HUD, SAM.gov and court parts of the names layer are national files and go "
                              "to every state's slice next, under a national key written before those builds; the King County and Seattle parts are per-county and "
                              "per-city work. Board members and officers come after, from sources with an official ID where one exists (SAM.gov entity registrations "
                              "by UEI) and labeled name-only where none does (IRS Form 990 Part VII).")

# amended before any build (2026-12-21): two expectations carried from earlier keys that the names layer itself changes; see key_items_names.AMENDED
t31 = next(t for t in K['expected_totals'] if t['id'] == 'T31')
assert t31['split']['complex_name_withheld_under_5_units'] == d['complexes_under_5_units']['with_a_name']
t31['split']['complex_name_withheld_under_5_units'] = 0
f9 = next(x for x in K['expected_findings'] if x['definition_id'] == 'export.housing.hud_excluded_firms_on_exclusion_list')
xs = sam['by_state'][X.ST]
assert f9.pop('individuals_counted_not_named') == xs['rows'] == xs['named'] + xs['held_back_by_the_marker_screen']
f9['individuals_named'] = xs['named']
f9['individuals_held_back_by_the_marker_screen'] = xs['held_back_by_the_marker_screen']
f9['note'] = X.F9_NOTE
K['amended_before_any_build'] = {
    'rule': ("An answer key is written before the build it grades. This key was first committed in atlas 5ae3d1e. The lines below were corrected after that commit and "
             "before any build ran against the key; each fault was found while the builder was being written or by the code review of the key's pull request, none "
             "from a build's output. The first text is in git history."),
    'items': [{k: (v.format(**fmt) if isinstance(v, str) else v) for k, v in a.items()} for a in X.AMENDED]}

# carry check: everything of v0.6 is unchanged except the lines restated above, each listed in restated_from_v0_6 or amended_before_any_build
def strip(k):
    k = json.loads(json.dumps(k))
    for key in ('key_version', 'written', 'status', 'expected_end_condition'):
        k.pop(key, None)
    return k
a, b = strip(before), strip(K)
changed = sorted(key for key in a if a[key] != b.get(key))
allowed = {'scope', 'expected_totals', 'expected_findings', 'expected_gaps_must_name', 'privacy_rules', 'traps_must_not_appear', 'synopsis', 'expected_entity_tables',
           'packet_format', 'expected_cross_vector'}
assert set(changed) <= allowed, changed
def same_but(old, new, ident, id_field, allowed_fields):
    """Every carried item equals its v0.6 text, except the named fields of the one amended item."""
    for o, n in zip(old, new):
        if o == n:
            continue
        assert o[id_field] == ident, o[id_field]
        diff = {k for k in set(o) | set(n) if o.get(k) != n.get(k)}
        assert diff <= allowed_fields, diff
same_but(a['expected_totals'], b['expected_totals'], 'T31', 'id', {'split'})
t31a = next(t for t in a['expected_totals'] if t['id'] == 'T31')
assert {k: v for k, v in t31a['split'].items() if k != 'complex_name_withheld_under_5_units'} == {k: v for k, v in t31['split'].items() if k != 'complex_name_withheld_under_5_units'}
same_but(a['expected_findings'], b['expected_findings'], 'export.housing.hud_excluded_firms_on_exclusion_list', 'definition_id',
         {'individuals_counted_not_named', 'individuals_named', 'individuals_held_back_by_the_marker_screen', 'note'})
ta = {t['id']: t for t in a['traps_must_not_appear']}
for t in b['traps_must_not_appear'][:len(a['traps_must_not_appear'])]:
    assert t == ta[t['id']] or t['id'] in X.TRAP_RESTATED, t['id']
assert [g for g in a['expected_gaps_must_name'] if g not in b['expected_gaps_must_name']] == [X.RESTATED_GAP['v0_6']]
for key in ('synopsis', 'expected_entity_tables', 'packet_format', 'expected_cross_vector'):
    assert {k: v for k, v in b[key].items() if not k.endswith('v0_7')} == a[key], key
assert a['scope']['area_status'] == b['scope']['area_status']
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')
print('written', OUT, 'totals', [t['id'] for t in NT], [t['value'] for t in NT], 'findings', [x['definition_id'].split('.')[-1] for x in NF],
      'traps to', K['traps_must_not_appear'][-1]['id'], 'changed sections', changed)
