#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.3.json before the national slices are rebuilt in the elder-care v24 packet format.

Every new expected number comes from housing_key_recount_crossvector_v1_us_output.json, the independent recount of the
cross-finding values over the pinned raw files (HUD, LIHTC, the USAspending program pull). Nothing is read from a builder or
a bundle. Every item of v0.2 is carried; the changes are listed under restated_from_v0_2 and added_in_v0_3.

Usage: python3 -I make_us_housing_key_v0_3.py <US_HOUSING_FEDERAL_SLICE_KEY_v0.2.json> <crossvector_us_output.json>
                                              <WA_HOUSING_BUNDLE_KEY_v0.4.json> <national-slices-results.json> <out.json>

Why (Alexander, 2026-12-20 18:31 UTC, about the WA elder-care v24 readable edition): "All lanes should be like this."
And his 03:23 UTC rule: what Washington gets, every state gets. Washington's own line (wa-housing-2026-12-v3, graded by
WA key v0.4) is the proof set; this key gives the other 51 jurisdictions the same packet.
"""
import copy, json, sys

K2, CV, WAK, RES, OUT = sys.argv[1:6]
k2 = json.load(open(K2, encoding='utf-8'))
cv = json.load(open(CV, encoding='utf-8'))
wk = json.load(open(WAK, encoding='utf-8'))
res = json.load(open(RES, encoding='utf-8'))
PS = cv['per_state']
SLICES = k2['scope']['slices_built_from_this_key']
assert sorted(PS) == sorted(SLICES), 'the cross-vector recount must cover the 51 slices'
V1 = {x['jurisdiction']: x for x in res['slices']} if isinstance(res['slices'], list) else res['slices']
WA_V3 = {'folder': 'wa-housing-2026-12-v3', 'seal': '3953939186f6ac79f8d72a6a1fa1517bbc2e2de7fe710f3347a8695a0258f0a7',
         'graded_by': 'export.key.wa-housing-2026-12 v0.4 (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.4.json)',
         'supersedes': 'wa-housing-2026-12-v2 (seal 2d122d7cc98e742ced63d1290e8621f1ce0e0d492c230659ee93e51db8d8e898)'}
ROLLUP_V1_SEAL = 'e0770bb492e81b9e87ec6d4ebf960162cc1b035a488b2a5599165c30ad9384ce'

k = copy.deepcopy(k2)
k['key_version'] = '0.3'
k['written'] = '2026-12-20'
k['written_before_run'] = True
k['status'] = ("Third version of the answer key for the housing slices of every other jurisdiction: 49 states, the District of Columbia and "
               "Puerto Rico, one sealed bundle each, built from the national files only. Washington's own line (wa-housing-2026-12-v3, graded by "
               "WA key v0.4) is the proof set and the 52nd member. v0.3 carries every item of v0.2 and adds the elder-care v24 packet: the "
               "cross-finding view sealed in the bundle (data/cross_vector.json), one page per finding with its named entities, the packet "
               "layout P01-P12, four packet traps NX19-NX22, the T24 coverage total and each slice's lineage (supersedes its v1 seal). Written "
               "and committed before the v2 slices are built; v0.1 and v0.2 stay as written.")
k['decided']['packet_format'] = wk['decided_packet_format']

# ---- scope: v2 folders, Washington v3 pinned
k['scope']['washington'] = WA_V3
k['scope']['slice_folders'] = '<st>-housing-federal-2026-12-v2, each superseding <st>-housing-federal-2026-12-v1 by its seal'

# ---- totals_defined: T04 and T12 texts carried Washington's counts (Codex review on PR 162); T24 added
td = {t['id']: t for t in k['totals_defined']}
td['T04']['what'] = ("Owners of the <ST> properties by HUD owner participant ID; owners with 2 or more <ST> properties; properties those owners hold")
td['T12']['what'] = "USAspending place-of-performance codes on the award records for <ST> properties"
wt24 = next(t for t in wk['expected_totals'] if t['id'] == 'T24')
k['totals_defined'].append({'id': 'T24', 'count_unit': wt24['count_unit'], 'rule': wt24['rule'],
                            'what': ("HUD Section 8 properties, and how many carry each linked record: contract rows; an inspection row; an owner "
                                     "participant ID; a management agent participant ID; an award record found by contract number; a tax-credit project "
                                     "at the same address text (shared detail, not identity)")})

# ---- shared cross-vector rules (Washington's, without its Seattle cell)
wx = wk['expected_cross_vector']
NS_MORTGAGE = 'no property: the mortgage counts carry no HUD property ID, so they sit outside the grid'
k['expected_cross_vector'] = {
    'file': wx['file'], 'sealed': True, 'why_sealed': wx['why_sealed'], 'views_required': wx['views_required'],
    'property_view': {
        'one_row_per': wx['property_view']['one_row_per'], 'order': wx['property_view']['order'],
        'cells_required': [c for c in wx['property_view']['cells_required'] if 'Seattle' not in c],
        'cell_rule': wx['property_view']['cell_rule'], 'in_findings': wx['property_view']['in_findings'],
        'rows_and_spot_rows': 'per jurisdiction, under per_jurisdiction.<ST>.expected_cross_vector'},
    'finding_property_set_rule': wx['finding_property_set_rule'].replace('; f7 the property IDs at each matched address', ''),
    'overlap_rule': wx['overlap_rule'],
    'not_shown_must_name': [x for x in wx['not_shown_must_name'] if not x.startswith('no property:')] + [NS_MORTGAGE],
    'not_shown_note': ("The 'no property' item names only the mortgage counts: the national slices carry no Attorney General complaints "
                       "(those are Washington's own)."),
}
k['expected_entity_tables'] = {'rule': wk['expected_entity_tables']['rule'], 'tables': 'per jurisdiction, under per_jurisdiction.<ST>.expected_entity_tables'}

# ---- per jurisdiction
for st in SLICES:
    J = k['per_jurisdiction'][st]
    x = PS[st]
    J['folder'] = f'{st.lower()}-housing-federal-2026-12-v2'
    v1 = V1[st]
    assert v1['folder'] == f'{st.lower()}-housing-federal-2026-12-v1'
    J['supersedes'] = f"{v1['folder']} (seal {v1['seal']})"
    J['expected_totals'].append({'id': 'T24', 'value': x['T24']})
    assert x['sec8_property_ids_in_order'] == x['T24']['properties']
    J['expected_cross_vector'] = {
        'property_view': {'rows': x['sec8_property_ids_in_order'], 'property_ids_sha256': x['sec8_property_ids_sha256'],
                          'property_ids_sha256_rule': "sha256 of the property IDs in number order, joined by a newline, no newline at the end",
                          'spot_rows': x['spot_rows']},
        'finding_property_sets': {n: v['properties'] for n, v in x['finding_property_sets'].items()},
        'overlap': [{'findings': o['findings'], 'properties_in_both': o['properties_in_both']} for o in x['overlap']],
        'admin_only_findings': [],
        'findings_touching_no_property': x['findings_touching_no_property'],
    }
    J['expected_entity_tables'] = x['entity_tables']

# ---- synopsis front restated, packet format and traps added
k['synopsis']['readable_front'] = wk['synopsis']['readable_front']
pf = copy.deepcopy(wk['packet_format'])
for it in pf['items']:
    it['check'] = it['check'].replace('the f2 and f3 pages', 'the owner and agent pages')
k['packet_format'] = pf
TRAPMAP = {'X17': 'NX19', 'X18': 'NX20', 'X19': 'NX21', 'X20': 'NX22'}
for t in wk['traps_must_not_appear']:
    if t['id'] in TRAPMAP:
        k['traps_must_not_appear'].append({**t, 'id': TRAPMAP[t['id']], 'same_as': f"WA key v0.4 {t['id']}"})
k['seal_checks'].append({'id': 'S05', 'check': "The manifest's supersedes field names the jurisdiction's v1 folder and seal, as per_jurisdiction.<ST>.supersedes states."})
k['expected_end_condition'] = ("Each of the 51 slices passes all 12 shared checks and every graded item of its jurisdiction, packet items included; a replay "
                               "built in another folder gives the same SHA256SUMS; both readable editions follow the packet layout. A slice that fails stays "
                               "unplaced with the failure listed; the others are not held back by it.")

# ---- roll-up v2
ro = k['rollup']
ro['folder'] = 'us-housing-federal-2026-12-v2'
ro['pins'] = 'seal of each of the 51 v2 slices and of wa-housing-2026-12-v3'
ro['supersedes'] = f'us-housing-federal-2026-12-v1 (seal {ROLLUP_V1_SEAL})'
ro['sums_note'] = ("The v2 slices carry the same national records as v1 (only the packet and the cross-finding view are new), so every sum over "
                   "members and every outside count is unchanged.")

k['restated_from_v0_2'] = [
    {'id': 'totals_defined T04, T12', 'on': '2026-12-20',
     'why': "v0.1 and v0.2 wrote Washington's counts (431 properties, 489 award records) into the shared definitions; the per-jurisdiction values were "
            "right. Found by the code review on PR 162; fixed here, not in place.",
     'v0_2': {'T04': k2['totals_defined'][3]['what'], 'T12': k2['totals_defined'][11]['what']},
     'v0_3': {'T04': td['T04']['what'], 'T12': td['T12']['what']}},
    {'id': 'SYN_FRONT', 'on': '2026-12-20', 'why': "the v24 layout prints the sealed synopsis with its codes, before 'Summary: what this record shows' (WA key v0.4 restated_from_v0_3).",
     'v0_2': k2['synopsis']['readable_front'], 'v0_3': k['synopsis']['readable_front']},
    {'id': 'scope.washington', 'on': '2026-12-20', 'v0_2': k2['scope']['washington'], 'v0_3': WA_V3},
    {'id': 'folders', 'on': '2026-12-20', 'v0_2': '<st>-housing-federal-2026-12-v1 and us-housing-federal-2026-12-v1',
     'v0_3': '<st>-housing-federal-2026-12-v2 and us-housing-federal-2026-12-v2'},
]
k['added_in_v0_3'] = [
    {'id': 'T24', 'why': 'coverage of the cross-finding view'},
    {'id': 'expected_cross_vector', 'why': 'the cross-finding section (v24 packet), sealed in the bundle'},
    {'id': 'expected_entity_tables', 'why': 'one page per finding with its named entities'},
    {'id': 'packet_format', 'why': 'P01-P12, the v24 layout, same items as WA key v0.4'},
    {'id': 'NX19-NX22', 'why': 'the packet traps, same as WA key v0.4 X17-X20'},
    {'id': 'supersedes, S05', 'why': 'lineage: each v2 slice names the v1 seal it replaces (the elder-care v2 slices lacked it; their key X50 flagged it)'},
]
k['recount_v0_3'] = {'script': 'housing_key_recount_crossvector_v1.py (atlas e32ebdc)', 'mode': 'us', 'output': 'housing_key_recount_crossvector_v1_us_output.json',
                     'inputs_sha256': cv['inputs']}
for key_ in ('restated_from_v0_1',):
    assert key_ in k
open(OUT, 'w', encoding='utf-8').write(json.dumps(k, indent=1, ensure_ascii=False, sort_keys=False) + '\n')

# ---- carry check: every v0.2 item is still present and unchanged except where restated
changed = []
for kk, v in k2.items():
    if kk in ('key_version', 'status', 'decided', 'scope', 'totals_defined', 'per_jurisdiction', 'synopsis', 'traps_must_not_appear', 'seal_checks',
              'expected_end_condition', 'rollup'):
        continue
    if k[kk] != v:
        changed.append(kk)
for st in SLICES:
    a, b = k2['per_jurisdiction'][st], k['per_jurisdiction'][st]
    for kk, v in a.items():
        if kk == 'folder':
            continue
        if kk == 'expected_totals':
            if b[kk][:len(v)] != v:
                changed.append(f'{st}.expected_totals')
        elif b[kk] != v:
            changed.append(f'{st}.{kk}')
assert k['traps_must_not_appear'][:len(k2['traps_must_not_appear'])] == k2['traps_must_not_appear']
assert k['seal_checks'][:len(k2['seal_checks'])] == k2['seal_checks']
assert not changed, changed
print(f"wrote {OUT}: {len(SLICES)} jurisdictions; v0.2 items carried unchanged except the restated ones")
