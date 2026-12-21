#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.5.json from v0.4 (carried unchanged) and the exclusions and court recounts.

Usage: python3 -I make_wa_housing_key_v0_5.py <v0.4.json> <exclusions_recount_v2_output.json> <courts_recount_v2_output.json> <out v0.5.json>

Written 2026-12-21 before builder 0.6.0 or any renderer or grader change, after Alexander's go-ahead (2026-12-20 23:33 UTC) on the
proposed additions, exclusions and federal court cases first. The new items come from exclusions-courts/key_items_exclusions_courts.py,
the same module the national key uses; every value comes from the recount outputs.
"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exclusions-courts'))
import key_items_exclusions_courts as X

K = json.load(open(sys.argv[1], encoding='utf-8'))
EX = json.load(open(sys.argv[2], encoding='utf-8'))
CO = json.load(open(sys.argv[3], encoding='utf-8'))
OUT = sys.argv[4]
assert K['key_version'] == '0.4'
ex, co = EX['states']['WA'], CO['states']['WA']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

K['key_version'] = '0.5'
K['written'] = '2026-12-21'
K['written_before_run'] = True
K['status'] = ("Fifth version of the answer key for the Washington housing bundle, written and committed before the fourth edition (v4) is built. Every item of v0.4 "
               "is carried unchanged. v0.5 adds the exclusions and federal court layer Alexander gave the go-ahead for on 2026-12-20 at 23:33 UTC: HUD's exclusions on "
               "SAM's current exclusion list, the bundle's award recipients checked by UEI against the whole list, and the federal district court records of nature of "
               "suit 443 (housing or public accommodation civil rights) from the Federal Judicial Center's Integrated Database, with name-only matches to HUD owners and "
               "agents held as shared detail in the admin edition. Six totals (T25 to T30), up to five findings, five law rows, five gaps, privacy rules and eleven traps "
               "(X21 to X31), all from recounts exclusions v2 and courts v2 over pinned raw files. v0.1 to v0.4 stay as written and are still graded. "
               "Not frozen: freezing keys is Alexander's call.")
K['decided_exclusions_courts'] = X.DECIDED
K['scope']['held_now'] += [
    "SAM.gov public exclusions extract of 2026-12-20 (current exclusions only), file " + X.SOURCES['sam']['file'],
    "Federal Judicial Center Integrated Database, civil file cv88on_0.zip (last modified 2026-11-24): the nature-of-suit 443 lines, and its codebook",
    "Law: 2 CFR part 180 and part 2424 (eCFR 2026-12-01); 42 U.S.C. 3613 and 3614 (GPO, 2023 edition)"]
K['scope']['area_status']['exclusions_and_federal_courts'] = ("held: HUD exclusions and the UEI check on the bundle's award records; federal 443 records in WA's two districts "
                                                               "(Eastern 80, Western 81). Not held: bankruptcy cases, state court cases, HUD administrative cases.")
K['scope']['count_unit_rule'] += " New units: exclusion records (SAM Number), recipient UEIs, case records (FJC row), names (court name key or exact-name rule)."
K['totals_defined_v0_5'] = [{**t, 'what': t['what'].replace('<ST>', 'WA'), 'rule': t['rule'].replace('<ST>', 'WA')} for t in X.TOTALS_DEFINED]
for t in X.totals(ex, co, 'WA'):
    d = next(x for x in X.TOTALS_DEFINED if x['id'] == t['id'])
    K['expected_totals'].append({'id': t['id'], 'what': d['what'].replace('<ST>', 'WA'), **{k: v for k, v in t.items() if k != 'id'}, 'count_unit': d['count_unit']})
F = X.findings(ex, co, 'WA')
K['expected_findings'] += F
K['expected_law'] = K['expected_law'] + [c for c in X.LAW if c not in K['expected_law']]
K['expected_gaps_must_name'] += X.GAPS
K['privacy_rules']['never_carried'] += X.PRIVACY_NEVER
K['privacy_rules']['admin_only_v0_5'] = X.PRIVACY_ADMIN
K['privacy_rules']['organization_rule'] = X.ORG_RULE
for i, (trap, check) in enumerate(X.TRAPS):
    K['traps_must_not_appear'].append({'id': f'X{21 + i}', 'trap': trap, 'check': check})
K['synopsis']['v0_5'] = {**X.SYNOPSIS, 'numbers_must_equal_totals_add': ['T25', 'T27']}
K['packet_format']['v0_5'] = {'finding_titles': X.TITLES, 'order_note': 'the new finding pages follow the v0.4 pages, in the order f9, f10, f11, f12, f13; P06 applies to each',
                              'coverage_table_add': 'T30 printed under T24 in the vectors section'}
K['expected_entity_tables']['tables_v0_5'] = {
    **({'export.housing.hud_excluded_firms_on_exclusion_list': {'rows': next(f['value'] for f in F if f['definition_id'].endswith('excluded_firms_on_exclusion_list')), 'unit': 'firms and special entities (SAM Number)'}}
       if any(f['definition_id'].endswith('excluded_firms_on_exclusion_list') for f in F) else {}),
    'export.housing.federal_443_civil_rights_cases': {'rows': None, 'unit': 'summary counts only'},
    **({'export.housing.federal_443_cases_brought_by_united_states': {'rows': co['gov_plaintiff'], 'unit': 'case records (FJC row)'}} if co['gov_plaintiff'] else {}),
    **({'export.housing.hud_owner_agent_names_equal_443_defendants': {'rows': co['court_name_hits']['names'], 'unit': 'names (admin only)', 'properties': co['court_name_hits']['properties']}}
       if co['court_name_hits']['names'] else {})}
K['expected_entity_tables']['rules_v0_5'] = X.ENTITY_TABLES
K['expected_cross_vector']['v0_5'] = {'property_cells_add': X.CROSS_VECTOR_CELLS, 'findings_touching_no_property_add': X.NOPROP,
                                      'T30': next(t['value'] for t in X.totals(ex, co, 'WA') if t['id'] == 'T30')}
K['expected_end_condition'] += (" v0.5 adds: T25 to T30 met; the exclusions and court findings with their law rows, gaps and entity tables; no excluded individual and no "
                                "court party the organization rule refuses in any sealed file or edition; traps X21 to X31; both editions print the new pages, and the public "
                                "edition holds back f12 and f13 and every court organization name.")
K['added_in_v0_5'] = [{'id': x, 'on': '2026-12-21', 'why': 'exclusions and federal court layer (his go-ahead 2026-12-20 23:33 UTC)'}
                      for x in ['T25', 'T26', 'T27', 'T28', 'T29', 'T30', 'findings f9-f13', 'law rows', 'gaps', 'privacy rules', 'X21-X31', 'synopsis section', 'entity tables', 'cross-vector cells']]
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exclusions-courts')
K['recount_v0_5'] = {'scripts': ['exclusions-courts/recount_exclusions_v2.py', 'exclusions-courts/recount_courts_v2.py', 'exclusions-courts/filter_idb_nos_v2.py'],
                     'outputs_sha256': {n: sha(os.path.join(D, n)) for n in ('exclusions_recount_v2_output.json', 'courts_recount_v2_output.json')},
                     'sources': X.SOURCES,
                     'replaced': 'recount v1 (not committed) read awards by Award ID prefix for the UEI check, which is trap X01; v2 reads the award records by contract number'}
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')
print('written', OUT, 'totals', [t['id'] for t in K['expected_totals']][-6:], 'findings', [f['definition_id'].split('.')[-1] for f in F])
