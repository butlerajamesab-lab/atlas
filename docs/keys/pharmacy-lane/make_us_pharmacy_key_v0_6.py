#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.6.json: v0.5 with one thing made exact, what "carried forward" means for the
roll-up. Written before the roll-up builder is touched. No expected count changes; every other v0.5 item is carried and the
script stops if one differs. The state bundles are built and graded under v0.5 and name it; the roll-up names this key.

Why: v0.4 wrote one carry-forward rule for "the superseded bundle". A state bundle can meet it to the letter. The roll-up
can't: its member records and member documents ARE the pins of the member bundles, and the members are new versions with new
seals. This key says which parts of the roll-up are carried unchanged and which are, by its nature, the new members'.

Usage: python3 -I make_us_pharmacy_key_v0_6.py <key v0.5 json> <out json>"""
import copy, hashlib, json, sys

V5 = json.load(open(sys.argv[1], encoding='utf-8'))
assert V5['key_version'] == '0.5'
K = copy.deepcopy(V5)
K['key_version'] = '0.6'
K['written'] = '2026-12-22, after the state bundle builder (0.2.0) and before the roll-up builder is changed'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['expected.carried_forward.rollup added: what the roll-up carries unchanged and what is the new members\' by nature',
                                'definitions.prescriber_spine.rollup.checks_members added: the roll-up checks each member\'s spine totals against the spine release'],
               'unchanged': 'every other item of v0.5, checked by this script; the state bundles are graded under v0.5'}
K['expected']['carried_forward']['rollup'] = {
    'totals': 'U01 to U13: same ID, wording, value and unit as the superseded roll-up (the documents a total names are the new members\' fingerprint lists)',
    'gaps': 'every gap of the superseded roll-up, same ID and content',
    'records_unchanged': 'every rollup_code_without_a_bundle, rollup_hospitals_outside_the_53 and rollup_dea_national_line record: same record_id and same fields',
    'member_records': 'one rollup_member record per member, every field equal to the superseded roll-up\'s except bundle, seal and supersedes, which are the new version\'s; '
                      'each new member names the seal the superseded roll-up pinned for that state as the one it supersedes',
    'documents': 'every release document of the superseded roll-up is carried; the 53 member fingerprint lists and the answer key are those of the new versions',
    'reports': 'every line of the superseded roll-up\'s reports is carried, compared with its [D:] and [R:] codes taken out, except the lines that are a member pin by nature: '
               'the rows of the members table, the Washington proof-set line, the report subtitle and the Sources list',
    'adds': 'U20, U21, U22; the streams rollup_prescriber_spine_national and rollup_roles_with_no_slice; the spine release documents; gaps; report lines'}
K['definitions']['prescriber_spine']['rollup']['checks_members'] = ("before any total is read, each member's T20, T21 and T22 must equal its line of the spine release's national table, and each member "
                                                                    "must name the pinned spine release; the national distinct counts are counted by the roll-up from the release's 53 role files and must equal the release's own grade")
K['decided'] = V5['decided'] + [
    "Mine, his to change: for the roll-up, carried forward means its totals, gaps and non-member records are unchanged and each member record changes only in the bundle name, seal and superseded seal. "
    "v0.4's one-line rule could not be met by a roll-up whose members are new versions; this key says so before the roll-up builder is changed."]
a, b = copy.deepcopy(V5), copy.deepcopy(K)
for d in (a, b):
    for k in ('key_version', 'written', 'amends', 'decided'):
        d.pop(k)
    d['expected']['carried_forward'].pop('rollup', None)
    d['definitions']['prescriber_spine']['rollup'].pop('checks_members', None)
assert a == b, 'an item of v0.5 other than the named ones differs'
json.dump(K, open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False, sort_keys=False)
print('written', sys.argv[2], hashlib.sha256(open(sys.argv[2], 'rb').read()).hexdigest())
