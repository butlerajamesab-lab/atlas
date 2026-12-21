#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.2.json: v0.1 with DEA ARCOS added to every state bundle, and nothing else
changed. Every v0.1 item is carried and the script stops if one differs.
Usage: python3 -I make_us_pharmacy_key_v0_2.py <key v0.1 json> <DEA ARCOS key json> <out json>"""
import copy, hashlib, json, sys

V1 = json.load(open(sys.argv[1], encoding='utf-8'))
A = json.load(open(sys.argv[2], encoding='utf-8'))
K = copy.deepcopy(V1)
K['key_version'] = '0.2'
K['written'] = '2026-12-21, before ARCOS was added to the state bundle builder'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.1.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['DEA ARCOS added to every state bundle (decided, definitions, inputs, expected per_state[..].arcos, traps)',
                                "the WA trap now reads that WA v3 adds CMS statement text and DEA ARCOS only"],
               'unchanged': 'every other item of v0.1, checked by this script'}
K['decided'] = V1['decided'] + [
    "Alexander, 2026-12-21 00:27 UTC: DEA's opioid shipment reports (ARCOS) yes; DEA's site allowed. Every state bundle carries them (his every-state rule).",
    "Mine, his to change: each bundle carries its state's ARCOS rows as records (one per year, drug and 3-digit registrant ZIP; one per year, buyer type and drug), DEA's state grams per drug for 2024 and 2025 as a total, and no ARCOS finding in this version.",
    "Mine, his to change: DEA's per-100,000 figures and average grams per buyer stay out (ratios); each bundle names that as a gap.",
]
K['inputs']['dea_arcos'] = {'release': A['definitions']['release_folder'], 'key': A['key'],
                            'pins': 'scripts/lanes/pharmacy-national-2026-12/dea-arcos-release-pins.sha256 (SHA256SUMS, lane-result.json, README.md of the release)'}
K['definitions']['dea_arcos'] = {
    'source': A['definitions']['source'], 'years': A['definitions']['years'], 'drugs': A['definitions']['drugs'],
    'business_activities': A['definitions']['business_activities'],
    'streams': {'dea_arcos_zip3_grams': 'one record per row of <st>-dea-arcos-retail-grams-by-zip3.csv (entity: the 3-digit registrant ZIP)',
                'dea_arcos_buyer_type': 'one record per row of <st>-dea-arcos-registrants-by-business-activity.csv (entity: the state)'},
    'total': "T13: DEA's state grams per drug, [drug_code, grams 2024, grams 2025] for each drug DEA lists for the state in either year, from <st>-dea-arcos-state-grams.csv; blank where DEA has no row",
    'gap': "arcos_ratio: DEA's grams per 100,000 people (Reports 03, 04) and average grams per buyer, left out as ratios",
}
for st in V1['definitions']['jurisdictions']:
    K['expected']['per_state'][st]['arcos'] = {y: A['expected']['years'][y]['per_state'].get(st, {}) for y in A['definitions']['years']}
old_trap = 'every WA v2 total and finding carried into WA v3 with the same value; WA v3 adds CMS statement text only'
assert old_trap in K['traps']
K['traps'] = [t if t != old_trap else 'every WA v2 total and finding carried into WA v3 with the same value; WA v3 adds CMS statement text and DEA ARCOS only' for t in K['traps']] + [
    'no ARCOS figure per 100,000 people, no average grams per buyer, and no grams added across drugs, anywhere in a bundle',
    "each state's T13 equals DEA's Report 02 row for that state, as the DEA ARCOS key's pypdf recount read it",
]
# carry-check: every v0.1 item is unchanged except the ones named above
for k_, v_ in V1.items():
    if k_ in ('key_version', 'written', 'decided', 'inputs', 'definitions', 'expected', 'traps'):
        continue
    assert K[k_] == v_, k_
assert K['decided'][:len(V1['decided'])] == V1['decided']
assert all(K['inputs'][k] == v for k, v in V1['inputs'].items()) and all(K['definitions'][k] == v for k, v in V1['definitions'].items())
for k_, v_ in V1['expected'].items():
    if k_ != 'per_state':
        assert K['expected'][k_] == v_, k_
for st, v_ in V1['expected']['per_state'].items():
    assert {k: v for k, v in K['expected']['per_state'][st].items() if k != 'arcos'} == v_, st
json.dump(K, open(sys.argv[3], 'w'), indent=1)
print(K['key_id'], K['key_version'], 'WA arcos 2024 oxycodone', K['expected']['per_state']['WA']['arcos']['2024']['9143'])
