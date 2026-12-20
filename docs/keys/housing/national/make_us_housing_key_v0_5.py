#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.5.json from v0.4, before the v2 slices are rebuilt for placement.

Usage: python3 -I make_us_housing_key_v0_5.py <US_HOUSING_FEDERAL_SLICE_KEY_v0.4.json> <out.json>

Why a fifth version (2026-12-20). The v2 pass graded against v0.4 passed 49 of 51 jurisdictions on every item. Of the two that
did not, Texas was the grader's misreading (a HUD property name that holds another property's ID, fixed in the grader, not here).
Ohio was this key's error: its spot row "lowest_property_id_scored_30_or_less" (property 800016457) has no award record whose
Award ID begins with its contract number, and v0.4 wrote its award_amount_sum as 0, a sum over no records. The lane's rule is that
unknown is never written as zero: no award record found is not a measured $0 (payments under another Award ID form, or outside the
fiscal years pulled, would not show). The bundle leaves the cell blank and says why, which is the rule. v0.5 restates every spot row
whose award_ids is empty with award_amount_sum null and the reason beside it; Ohio's is the only one. No number is read from a
builder or a bundle: the rule reads only v0.4's own award_ids.
Every other item of v0.4 is carried unchanged (checked below).
"""
import copy, json, sys

K4, OUT = sys.argv[1:3]
k4 = json.load(open(K4, encoding='utf-8'))
REASON = "no award record whose Award ID begins with one of its contract numbers in the fiscal years pulled; not a measured $0"
k = copy.deepcopy(k4)
k['key_version'] = '0.5'
k['written'] = '2026-12-20'
k['written_before_run'] = True
k['status'] = (k4['status'].replace('Fourth version', 'Fifth version').replace('v0.4 carries every item of v0.3', 'v0.5 carries every item of v0.4; v0.4 carried every item of v0.3')
               + " v0.5 restates one rule: a spot row with no award record has a blank award sum, never 0 (see restated_from_v0_4).")
changed = []
for st, J in k['per_jurisdiction'].items():
    for nm, r in J.get('expected_cross_vector', {}).get('property_view', {}).get('spot_rows', {}).items():
        if not r.get('award_ids') and r.get('award_amount_sum') == 0:
            r['award_amount_sum'] = None
            r['award_amount_sum_blank_reason'] = REASON
            changed.append(f'{st}.{nm} ({r["property_id"]})')
k['restated_from_v0_4'] = [
    {'id': 'per_jurisdiction.<ST>.expected_cross_vector.property_view.spot_rows.<row>.award_amount_sum', 'on': '2026-12-20',
     'why': ("v0.4 wrote 0 for a spot row with no award record, a sum over nothing. Unknown is never written as zero; the bundle's blank cell with "
             "its reason is the rule. Found by the v2 pass graded against v0.4: Ohio's XV_SPOT failed on this one value."),
     'v0_4': 0, 'v0_5': None, 'rows': changed},
]
open(OUT, 'w', encoding='utf-8').write(json.dumps(k, indent=1, ensure_ascii=False) + '\n')

# carry check
for kk, v in k4.items():
    if kk in ('key_version', 'status', 'per_jurisdiction'):
        continue
    assert k[kk] == v, kk
for st, J in k4['per_jurisdiction'].items():
    a = copy.deepcopy(k['per_jurisdiction'][st])
    for nm, r in a.get('expected_cross_vector', {}).get('property_view', {}).get('spot_rows', {}).items():
        if r.pop('award_amount_sum_blank_reason', None):
            r['award_amount_sum'] = 0
    assert a == J, st
print(f"wrote {OUT}: spot rows restated: {changed}; every other v0.4 item carried unchanged")
