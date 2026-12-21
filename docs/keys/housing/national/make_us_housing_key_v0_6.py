#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json from v0.5 and the exclusions and court recounts, before any v3 slice is built.

Usage: python3 -I make_us_housing_key_v0_6.py <v0.5.json> <exclusions_recount_v2_output.json> <courts_recount_v2_output.json>
                                             <national-v2-results.json> <wa_v4_seal> <rollup_v2_seal> <out v0.6.json>

Why a sixth version (2026-12-21). Alexander's go-ahead (2026-12-20 23:33 UTC) put federal exclusions and federal court cases into
the Washington proof set (WA key v0.5), and his standing rule (2026-12-20 03:23 UTC: "If it's done in one state, it has to be done in
all the states") carries them to every slice. The new items come from ../exclusions-courts/key_items_exclusions_courts.py, the same
module Washington's key used, applied to each jurisdiction's block of the two recounts; nothing is typed in by hand. Each slice v3
supersedes its v2 seal; the roll-up v3 pins the 51 v3 slices and Washington's fourth version. Every item of v0.5 is carried unchanged
(checked at the end), except the fields this version names: key_version, written, status, scope.washington, per-jurisdiction folder and
supersedes, and the roll-up's folder, pins and supersedes.
"""
import copy, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'exclusions-courts'))
import key_items_exclusions_courts as X

K5P, EXP, COP, RESP, WA_SEAL, RU2_SEAL, OUT = sys.argv[1:8]
k5 = json.load(open(K5P, encoding='utf-8'))
EX = json.load(open(EXP, encoding='utf-8'))
CO = json.load(open(COP, encoding='utf-8'))
V2 = {s['jurisdiction']: s for s in json.load(open(RESP, encoding='utf-8'))['slices']}
assert k5['key_version'] == '0.5' and len(WA_SEAL) == 64 and len(RU2_SEAL) == 64
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
SL = k5['scope']['slices_built_from_this_key']
assert sorted(V2) == sorted(SL), 'v2 results do not cover the slices'

k = copy.deepcopy(k5)
k['key_version'] = '0.6'
k['written'] = '2026-12-21'
k['written_before_run'] = True
k['status'] = ("Sixth version, written and committed before any v3 slice is built. Every item of v0.5 is carried unchanged; v0.6 adds, for every slice, the "
               "exclusions and federal court layer of WA key v0.5 (Alexander's go-ahead 2026-12-20 23:33 UTC; his rule 03:23 UTC that what Washington gets every "
               "state gets): HUD's exclusions on SAM's current exclusion list by SAM's address state, the slice's award recipients checked by UEI against the whole "
               "list, and the federal district court records of nature of suit 443 in the slice's districts, with name-only matches to HUD owners and agents held "
               "as shared detail in the admin edition. Totals T25 to T30, findings f9 to f13 where their rules make them, five law rows, five gaps, privacy rules and "
               "traps NX23 to NX33 (WA X21 to X31). Not frozen: freezing keys is Alexander's call.")
k['decided_exclusions_courts'] = X.DECIDED
k['scope']['washington'] = {
    'folder': 'wa-housing-2026-12-v4', 'seal': WA_SEAL,
    'graded_by': 'export.key.wa-housing-2026-12 v0.5 (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.5.json)',
    'supersedes': f"wa-housing-2026-12-v3 (seal {k5['scope']['washington']['seal']})",
    'note': 'Built with builder 0.6.0, the builder of every v3 slice.'}
k['scope']['held_in_each_slice'] = k5['scope']['held_in_each_slice'] + [
    'SAM.gov public exclusions extract of 2026-12-20 (current exclusions only): HUD exclusions whose SAM address state is the jurisdiction, and the whole list for the UEI check',
    "Federal Judicial Center Integrated Database, civil file cv88on_0.zip (last modified 2026-11-24): nature-of-suit 443 lines in the jurisdiction's districts, with the codebook",
    'Law: 2 CFR part 180 and part 2424 (eCFR 2026-12-01); 42 U.S.C. 3613 and 3614 (GPO, 2023 edition)']
k['totals_defined_v0_6'] = X.TOTALS_DEFINED
new_traps = [{'id': f'NX{23 + i}', 'trap': t, 'check': c, 'same_as': f'WA key v0.5 X{21 + i}'} for i, (t, c) in enumerate(X.TRAPS)]
k['traps_must_not_appear'] = k5['traps_must_not_appear'] + new_traps
k['expected_law'] = k5['expected_law'] + [c for c in X.LAW if c not in k5['expected_law']]
k['expected_gaps_must_name'] = k5['expected_gaps_must_name'] + X.GAPS
k['privacy_rules'] = {**k5['privacy_rules'], 'never_carried': k5['privacy_rules']['never_carried'] + X.PRIVACY_NEVER,
                      'admin_only_v0_6': X.PRIVACY_ADMIN, 'organization_rule': X.ORG_RULE}
k['synopsis'] = {**k5['synopsis'], 'v0_5': {**X.SYNOPSIS, 'numbers_must_equal_totals_add': ['T25', 'T27']}}
k['packet_format'] = {**k5['packet_format'], 'v0_5': {'finding_titles': X.TITLES,
                      'order_note': 'the new finding pages follow the earlier pages, in the order f9, f10, f11, f12, f13, each only where the slice has it; P06 applies to each',
                      'coverage_table_add': 'T30 printed under T24 in the vectors section'}}
k['expected_entity_tables'] = {**k5['expected_entity_tables'], 'rules_v0_5': X.ENTITY_TABLES}
k['expected_cross_vector'] = {**k5['expected_cross_vector'], 'v0_5_cells': X.CROSS_VECTOR_CELLS}

for st in SL:
    J = k['per_jurisdiction'][st]
    ex, co = EX['states'][st], CO['states'].get(st)
    J['folder'] = f'{st.lower()}-housing-federal-2026-12-v3'
    J['supersedes'] = f"{V2[st]['folder']} (seal {V2[st]['seal']})"
    T = X.totals(ex, co, st)
    for t in T:
        dfn = next(x for x in X.TOTALS_DEFINED if x['id'] == t['id'])
        J['expected_totals'].append({'id': t['id'], 'what': dfn['what'].replace('<ST>', st), **{a: b for a, b in t.items() if a != 'id'}, 'count_unit': dfn['count_unit']})
    F = X.findings(ex, co, st)
    J['expected_findings'] = J['expected_findings'] + F
    J['expected_entity_tables'] = {**J['expected_entity_tables'], 'tables_v0_5': {
        **({'export.housing.hud_excluded_firms_on_exclusion_list': {'rows': next(f['value'] for f in F if f['definition_id'].endswith('excluded_firms_on_exclusion_list')), 'unit': 'firms and special entities (SAM Number)'}}
           if any(f['definition_id'].endswith('excluded_firms_on_exclusion_list') for f in F) else {}),
        **({'export.housing.federal_443_civil_rights_cases': {'rows': None, 'unit': 'summary counts only'}} if co and co['records'] else {}),
        **({'export.housing.federal_443_cases_brought_by_united_states': {'rows': co['gov_plaintiff'], 'unit': 'case records (FJC row)'}} if co and co['gov_plaintiff'] else {}),
        **({'export.housing.hud_owner_agent_names_equal_443_defendants': {'rows': co['court_name_hits']['names'], 'unit': 'names (admin only)', 'properties': co['court_name_hits']['properties']}}
           if co and co['court_name_hits']['names'] else {}),
        **({'export.housing.hud_owner_agent_names_equal_excluded_firms': {'rows': co['hud_name_equal_excluded_org']['names'], 'unit': 'names (admin only)', 'properties': co['hud_name_equal_excluded_org']['properties']}}
           if co and co['hud_name_equal_excluded_org']['names'] else {})}}
    J['expected_cross_vector'] = {**J['expected_cross_vector'], 'v0_5': {
        'property_cells_add': X.CROSS_VECTOR_CELLS,
        'findings_touching_no_property_add': {a: b for a, b in X.NOPROP.items() if any(f['definition_id'] == a for f in F)},
        'T30': next(t['value'] for t in T if t['id'] == 'T30')}}

# roll-up v3: members are the 51 slices and Washington; every member sum plus the outside counts equals the national file
members = SL + ['WA']
ex_sum = sum(EX['states'][s]['hud_exclusions'] for s in members)
ex_out = {s: EX['states'][s]['hud_exclusions'] for s in EX['states'] if s not in members and EX['states'][s]['hud_exclusions']}
ex_blank = EX['files']['hud_rows_blank_state']
assert ex_sum + sum(ex_out.values()) + ex_blank == EX['files']['hud_rows'], (ex_sum, ex_out, ex_blank)
co_sum = sum(CO['states'][s]['records'] for s in members if s in CO['states'])
co_out = {s: CO['states'][s]['records'] for s in CO['states'] if s not in members and CO['states'][s]['records']}
assert co_sum + sum(co_out.values()) == CO['national']['records'], (co_sum, co_out)
r = k['rollup']
r['folder'] = 'us-housing-federal-2026-12-v3'
r['pins'] = 'seal of each of the 51 v3 slices and of wa-housing-2026-12-v4'
r['supersedes'] = f'us-housing-federal-2026-12-v2 (seal {RU2_SEAL})'
r['sums_over_members_v0_6'] = {'T25_hud_exclusions': ex_sum, 'T27_443_case_records': co_sum}
r['national_and_outside_v0_6'] = {
    'sam_hud_exclusions': {'national': EX['files']['hud_rows'], 'in_members': ex_sum, 'outside_members_by_sam_state': ex_out,
                           'blank_state': ex_blank, 'blank_state_by_country': EX['files']['hud_rows_blank_state_by_country']},
    'fjc_443_case_records': {'national': CO['national']['records'], 'in_members': co_sum, 'outside_members_by_district_state': co_out,
                             'distinct_dockets_national': CO['national']['distinct_dockets']}}
r['gaps_must_name_v0_6'] = [f"HUD exclusions outside the 52 members: {', '.join(f'{a} {b}' for a, b in sorted(ex_out.items()))} by SAM's state, and {ex_blank} with a blank state",
                            f"443 court records in districts outside the 52 members: {', '.join(f'{a} {b}' for a, b in sorted(co_out.items()))}"]
r['checks_v0_6'] = ['sum of T25 over members + outside + blank state = SAM HUD rows in the extract', 'sum of T27 over members + outside districts = NOS 443 lines in the cut']
k['expected_end_condition'] = k5['expected_end_condition'] + (
    " v0.6 adds: in every slice, T25 to T30 met; the exclusions and court findings with their law rows, gaps and entity tables; no excluded individual and no court "
    "party the organization rule refuses in any sealed file or edition; traps NX23 to NX33; the public edition holds back f12 and f13 and every court organization "
    "name found only in the court records. The roll-up v3 meets the v0.6 sums.")
k['added_in_v0_6'] = [{'id': x, 'on': '2026-12-21', 'why': 'exclusions and federal court layer for every slice (his go-ahead 2026-12-20 23:33 UTC; his rule 03:23 UTC)'}
                      for x in ['T25-T30 per slice', 'findings f9-f13 per slice', 'law rows', 'gaps', 'privacy rules', 'NX23-NX33', 'synopsis section',
                                'entity tables', 'cross-vector cells', 'roll-up v0.6 sums']]
D = os.path.join(HERE, '..', 'exclusions-courts')
k['recount_v0_6'] = {'scripts': ['../exclusions-courts/recount_exclusions_v2.py', '../exclusions-courts/recount_courts_v2.py', '../exclusions-courts/filter_idb_nos_v2.py'],
                     'outputs_sha256': {n: sha(os.path.join(D, n)) for n in ('exclusions_recount_v2_output.json', 'courts_recount_v2_output.json')},
                     'sources': X.SOURCES, 'module_sha256': sha(os.path.join(D, 'key_items_exclusions_courts.py'))}
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')

# carry check: every v0.5 item is still there unchanged, apart from the fields named above
NAMED_TOP = {'key_version', 'written', 'status', 'scope', 'per_jurisdiction', 'rollup', 'traps_must_not_appear', 'expected_law', 'expected_gaps_must_name',
             'privacy_rules', 'synopsis', 'packet_format', 'expected_entity_tables', 'expected_cross_vector', 'expected_end_condition'}
for kk, v in k5.items():
    if kk not in NAMED_TOP:
        assert k[kk] == v, kk
assert k['traps_must_not_appear'][:len(k5['traps_must_not_appear'])] == k5['traps_must_not_appear']
assert k['expected_law'][:len(k5['expected_law'])] == k5['expected_law']
assert k['expected_gaps_must_name'][:len(k5['expected_gaps_must_name'])] == k5['expected_gaps_must_name']
for kk in ('synopsis', 'packet_format', 'expected_entity_tables', 'expected_cross_vector'):
    assert all(k[kk][a] == b for a, b in k5[kk].items()), kk
assert all(k['privacy_rules'][a] == b for a, b in k5['privacy_rules'].items() if a != 'never_carried')
assert {a: b for a, b in k['scope'].items() if a not in ('washington', 'held_in_each_slice')} == {a: b for a, b in k5['scope'].items() if a not in ('washington', 'held_in_each_slice')}
for st, J5 in k5['per_jurisdiction'].items():
    J = k['per_jurisdiction'][st]
    for a, b in J5.items():
        if a in ('folder', 'supersedes'):
            continue
        if a in ('expected_totals', 'expected_findings'):
            assert J[a][:len(b)] == b, (st, a)
        elif a in ('expected_entity_tables', 'expected_cross_vector'):
            assert all(J[a][x] == y for x, y in b.items()), (st, a)
        else:
            assert J[a] == b, (st, a)
for a, b in k5['rollup'].items():
    if a not in ('folder', 'pins', 'supersedes'):
        assert r[a] == b, a
print(f"wrote {OUT}: {len(SL)} slices; roll-up sums T25 {ex_sum} (outside {ex_out}, blank {ex_blank}), T27 {co_sum} (outside {co_out}); every v0.5 item carried")
for st in SL:
    J = k['per_jurisdiction'][st]
    print(' ', st, 'T25', next(t['value'] for t in J['expected_totals'] if t['id'] == 'T25'), 'T27', next((t['value'] for t in J['expected_totals'] if t['id'] == 'T27'), None),
          [f['definition_id'].split('.')[-1][:28] for f in J['expected_findings'][len(k5['per_jurisdiction'][st]['expected_findings']):]], end='\n')
