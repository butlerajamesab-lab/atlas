#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.4.json from v0.3, before the v2 slices are rebuilt.

Usage: python3 -I make_us_housing_key_v0_4.py <US_HOUSING_FEDERAL_SLICE_KEY_v0.3.json> <out.json>

Why a fourth version (2026-12-20). The first v2 pass, graded against v0.3, stopped at 29 of 51 jurisdictions on three real
defects. Two were in the build and the readable edition and are fixed there. One was in this key: v0.3 wrote
admin_only_findings = [] for every jurisdiction. Alexander's rule (2026-12-19 09:21 UTC) puts a finding behind the admin gate
when it rests on a single piece of evidence, and the builder has applied that rule since 0.4.1. So a jurisdiction whose
score-59 finding holds one property or one development, or whose misplaced-award finding holds one award, has that finding
admin-only, and so is every overlap pair that includes it. v0.4 states the list by that rule, read from v0.3's own expected
values (the score-59 value is [properties, developments], one record each; the misplaced-award value counts award records).
No number is read from a builder or a bundle.

Washington's v3 was rebuilt with the final builder (the change leaves out of the synopsis table a property that only an admin-only
finding holds; Washington has none, and every sealed file but the manifest is byte-identical), so the pin moves to its new seal.
Every other item of v0.3 is carried unchanged (checked below).
"""
import copy, json, sys

K3, OUT = sys.argv[1:3]
k3 = json.load(open(K3, encoding='utf-8'))
WA_V3 = dict(k3['scope']['washington'], seal='13e080e8912ec9801cb28473d59f62fb8e0e26d6d3688bd38ad67b3e3177df94',
             note=("Rebuilt with builder da9e533d (the builder of every v2 slice); the edition pinned by v0.3 (seal 39539391...) was never placed. "
                   "Every sealed file but the manifest is byte-identical between the two."))


def single_record(f):
    d, v = f['definition_id'], f['value']
    if d == 'export.housing.scores_at_59_unit_rule_not_public':
        return sum(v) == 1
    if d.startswith('export.housing.federal_location_field_misplaces_'):
        return v == 1
    return False   # the 30-or-less finding holds the inspection row and the contract rows (two or more); owners and agents hold 2+ properties


k = copy.deepcopy(k3)
k['key_version'] = '0.4'
k['written'] = '2026-12-20'
k['written_before_run'] = True
k['status'] = (k3['status'].replace('Third version', 'Fourth version').replace('v0.3 carries every item of v0.2', 'v0.4 carries every item of v0.3; v0.3 carried every item of v0.2')
               + " v0.4 restates two items: each jurisdiction's admin-only findings, by Alexander's single-record rule, and Washington's pinned seal "
                 "(see restated_from_v0_3).")
k['scope']['washington'] = WA_V3
listed = {}
for st, J in k['per_jurisdiction'].items():
    a = sorted(f['definition_id'] for f in J['expected_findings'] if single_record(f))
    J['expected_cross_vector']['admin_only_findings'] = a
    if a:
        listed[st] = a
    for f in J['expected_findings']:
        if f['definition_id'] in a:
            f['visibility_v0_4'] = 'admin'
k['admin_only_rule'] = {
    'rule': "Alexander, 2026-12-19 09:21 UTC: an item is admin-gated only when it rests on a single piece of evidence (one row or document, a name-only match, "
            "an OCR-only quote). A finding whose record set is one record is admin-only; every overlap pair that includes it is admin-only; the public "
            "edition leaves out its page, its grid boxes and any synopsis line or table row that rests on its record, and says so.",
    'jurisdictions_with_an_admin_only_finding': listed,
}
k['restated_from_v0_3'] = [
    {'id': 'per_jurisdiction.<ST>.expected_cross_vector.admin_only_findings', 'on': '2026-12-20',
     'why': ("v0.3 wrote [] everywhere. The single-record rule makes the score-59 finding admin-only where it holds one record. Found by the first v2 pass: "
             "the grader's overlap check failed in HI, IA and ID because the bundles (rightly) marked those pairs admin."),
     'v0_3': 'every jurisdiction []', 'v0_4': listed},
    {'id': 'scope.washington.seal', 'on': '2026-12-20', 'v0_3': k3['scope']['washington']['seal'], 'v0_4': WA_V3['seal'],
     'why': "Washington v3 rebuilt with the same builder as the v2 slices, so all 52 members come from one builder."},
]
k['added_in_v0_4'] = [{'id': 'admin_only_rule', 'why': 'the single-record rule stated in the key, with the jurisdictions it touches'},
                      {'id': 'expected_findings[].visibility_v0_4', 'why': 'marks each admin-only finding where v0.2 left visibility unstated'}]
open(OUT, 'w', encoding='utf-8').write(json.dumps(k, indent=1, ensure_ascii=False) + '\n')

# carry check
for kk, v in k3.items():
    if kk in ('key_version', 'status', 'scope', 'per_jurisdiction', 'restated_from_v0_2', 'added_in_v0_3'):
        continue
    assert k[kk] == v, kk
assert k['restated_from_v0_2'] == k3['restated_from_v0_2'] and k['added_in_v0_3'] == k3['added_in_v0_3']
assert {kk: v for kk, v in k['scope'].items() if kk != 'washington'} == {kk: v for kk, v in k3['scope'].items() if kk != 'washington'}
for st, J in k3['per_jurisdiction'].items():
    a = copy.deepcopy(k['per_jurisdiction'][st])
    a['expected_cross_vector']['admin_only_findings'] = []
    for f in a['expected_findings']:
        f.pop('visibility_v0_4', None)
    assert a == J, st
print(f"wrote {OUT}: admin-only findings in {sorted(listed)}; every other v0.3 item carried unchanged")
