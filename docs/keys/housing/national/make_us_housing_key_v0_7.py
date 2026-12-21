#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.7.json from v0.6, before the fourth roll-up is built.

Usage: python3 -I make_us_housing_key_v0_7.py <v0.6.json> <wa_v5_seal> <rollup_v3_seal> <builder_070_proof.json> <out v0.7.json>

Why a seventh version (2026-12-21). Washington's fifth version adds King County land and owners (WA key v0.6, atlas e7eba5c:
the spine of the lane is land and owners, Alexander 2026-12-20 00:15 UTC) and is sealed. The roll-up pins Washington by its
seal, so the pin moves and the roll-up gets a fourth version.

No slice is rebuilt and no per-jurisdiction item changes. County land records are a state's own piece: a slice built from the
national files names them as a gap, never as zero, and builder 0.7.0 writes each of the 51 third-version slices byte for
byte as sealed (the proof file given on the command line is read here and must say so). Every sum over the members is
unchanged, because Washington's totals T01 to T30 are unchanged in its fifth version.

One wording is restated, openly. The roll-up's gap about state and city records said they "are sourced only for Washington
so far" and listed, among them, county parcels and sales, business registries, manufactured-home community registries and
eviction filings. Washington's own bundle has always listed the business registry, the manufactured-home community registry
and eviction filings as gaps, and it held no county parcels until its fifth version, which holds one county's. So the
sentence said more than the bundles hold. From the fourth roll-up it says what is held for Washington, what is held for
one county only (King County), and what is held for no state. No number changes.

Everything else of v0.6 is carried unchanged (checked at the end), apart from the fields this version names: key_version,
written, status, scope.washington, the roll-up's folder, pins and supersedes, and the roll-up's v0.7 items.
"""
import copy, json, sys

K6P, WA5_SEAL, RU3_SEAL, PROOF, OUT = sys.argv[1:6]
k6 = json.load(open(K6P, encoding='utf-8'))
proof = json.load(open(PROOF, encoding='utf-8'))
assert k6['key_version'] == '0.6' and len(WA5_SEAL) == 64 and len(RU3_SEAL) == 64
SL = k6['scope']['slices_built_from_this_key']
# the proof must cover every slice and say each is as sealed under builder 0.7.0
PJ = proof['jurisdictions_without_a_profile']
assert proof['result'] == 'every statement holds' and PJ['all_under_the_sealed_root'] and sorted(x.upper() for x in PJ['per_jurisdiction']) == sorted(SL), 'the builder proof does not cover the slices'
assert all(v['files_differing'] == ['SHA256SUMS', 'export_meta.json', 'manifest.json'] and v['manifest_fields_differing'] == ['/builder/builder_sha256', '/builder/builder_version']
           for v in PJ['per_jurisdiction'].values())
WA4 = k6['scope']['washington']
assert proof['washington_fourth_version_inputs']['sealed_seal'] == WA4['seal']

k = copy.deepcopy(k6)
k['key_version'] = '0.7'
k['written'] = '2026-12-21'
k['written_before_run'] = True
k['status'] = ("Seventh version, written and committed before the fourth roll-up is built. Every item of v0.6 is carried unchanged. v0.7 moves the roll-up's Washington pin to "
               "Washington's fifth version (King County land and owners, graded by WA key v0.6) and restates the roll-up's gap about state, county and city records so it "
               "says what is held for Washington, for one county only, and for no state. The 51 slices stay at their third version, graded by v0.6: no slice is rebuilt, and "
               "builder 0.7.0 writes each of them byte for byte as sealed. Not frozen: freezing keys is Alexander's call.")
k['scope']['washington'] = {
    'folder': 'wa-housing-2026-12-v5', 'seal': WA5_SEAL,
    'graded_by': 'export.key.wa-housing-2026-12 v0.6 (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.6.json)',
    'supersedes': f"{WA4['folder']} (seal {WA4['seal']})",
    'note': "Built with builder 0.7.0, which adds the places a state's profile can put county land records. The 51 slices stay at builder 0.6.0: builder 0.7.0 writes each of "
            "them byte for byte as sealed (atlas docs/keys/housing/king-county/proof/builder-070-no-county-result.json). Washington's totals T01 to T30 are unchanged in its "
            "fifth version, so every sum over the members is unchanged."}
r = k['rollup']
r['folder'] = 'us-housing-federal-2026-12-v4'
r['pins'] = 'seal of each of the 51 v3 slices and of wa-housing-2026-12-v5'
r['supersedes'] = f"{k6['rollup']['folder']} (seal {RU3_SEAL})"
OLD_GAP = ('State and city records (county parcels and sales, business registries, manufactured-home community registries, attorney general complaints, city rental registries '
           'and code records, state housing law, eviction filings) are sourced only for Washington so far; each other slice names them as its own gaps, never as zero')
r['gaps_must_name_v0_7'] = ["Held for Washington only: attorney general complaints, state housing law, and Seattle's rental registrations and code records",
                            'Held for one county only, King County, Washington: county parcels, tax accounts and sales',
                            'Held for no state: a business registry, a manufactured-home community registry, eviction filings']
r['must_not_say_v0_7'] = ['are sourced only for Washington so far', 'For every state but Washington, county parcels']
r['synopsis_must_contain_v0_7'] = ['held for one county only: King County, Washington', 'held for no state']
r['county_land_records_held_v0_7'] = [{'county': 'King County, Washington', 'county_fips': '53033', 'in_bundle': 'wa-housing-2026-12-v5',
                                       'read_from': "the pinned Washington bundle's own manifest (county_layer), never typed into the roll-up"}]
r['checks_v0_7'] = ["Washington is pinned by its fifth version's seal, and the fourth roll-up supersedes the third by folder and seal",
                    'every sum over the members and every outside count equals the third roll-up (no slice changed; Washington T01 to T30 unchanged)',
                    'no line of the roll-up says county parcels, a business registry, a manufactured-home registry or eviction filings are sourced for Washington as a whole']
r['restated_v0_7'] = [{
    'id': 'ROLLUP_STATE_COUNTY_CITY_RECORDS_GAP', 'on': '2026-12-21',
    'why': "The first three roll-ups said state and city records 'are sourced only for Washington so far' and listed county parcels and sales, business registries, "
           "manufactured-home community registries and eviction filings among them. Washington's own bundle lists the business registry, the manufactured-home community "
           "registry and eviction filings as gaps, and holds county parcels for King County only, from its fifth version. The sentence was the roll-up builder's wording, not a "
           "key item; it is restated so the roll-up says no more than the bundles hold. No number changes.",
    'v0_6_bundle_text': OLD_GAP, 'v0_7': r['gaps_must_name_v0_7']}]
k['expected_end_condition'] = k6['expected_end_condition'] + (
    " v0.7 adds: the fourth roll-up pins Washington's fifth version, meets every v0.6 sum unchanged, and states what is held for Washington, for King County only, and for no state.")
k['added_in_v0_7'] = [{'id': x, 'on': '2026-12-21', 'why': "Washington's fifth version (King County land and owners) is sealed; the roll-up pins Washington by seal"}
                      for x in ['scope.washington pin', 'rollup folder, pins and supersedes', 'rollup.gaps_must_name_v0_7', 'rollup.must_not_say_v0_7',
                                'rollup.synopsis_must_contain_v0_7', 'rollup.county_land_records_held_v0_7', 'rollup.checks_v0_7']]
k['restated_from_v0_6'] = r['restated_v0_7']
k['builder_070_proof'] = {'file': 'docs/keys/housing/king-county/proof/builder-070-no-county-result.json', 'slices_rebuilt_and_as_sealed': len(PJ['per_jurisdiction']),
                          'builder_0_7_0_sha256': proof['builder_0_7_0_sha256'], 'washington_fourth_version_seal': WA4['seal']}
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')

# carry check: every v0.6 item is still there unchanged, apart from the fields named above
NAMED_TOP = {'key_version', 'written', 'status', 'scope', 'rollup', 'expected_end_condition'}
for kk, v in k6.items():
    if kk not in NAMED_TOP:
        assert k[kk] == v, kk
assert {a: b for a, b in k['scope'].items() if a != 'washington'} == {a: b for a, b in k6['scope'].items() if a != 'washington'}
for a, b in k6['rollup'].items():
    if a not in ('folder', 'pins', 'supersedes'):
        assert r[a] == b, a
assert k['per_jurisdiction'] == k6['per_jurisdiction'] and k['expected_end_condition'].startswith(k6['expected_end_condition'])
print(f"wrote {OUT}: Washington pinned at {k['scope']['washington']['folder']} ({WA5_SEAL[:12]}); roll-up {r['folder']} supersedes {r['supersedes'][:60]}; "
      f"{len(SL)} slices and every other v0.6 item carried unchanged")
