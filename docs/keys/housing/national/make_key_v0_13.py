#!/usr/bin/env python3
"""National housing key v0.13: v0.12 with the seal of Washington's eighth version, which can only be known once that version is sealed. No number changes.
Usage: python3 -I make_key_v0_13.py <Washington v8 bundle folder>"""
import hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
k = json.load(open(os.path.join(H, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.12.json'), encoding='utf-8'))
wk = os.path.join(H, '..', 'WA_HOUSING_BUNDLE_KEY_v0.10.json')
old = k['scope']['washington']
k['key_version'] = '0.13'
k['status'] = ("Thirteenth version of the national housing key: version 0.12, unchanged in every number, with the seal of Washington's eighth version written in after that version was sealed and graded, "
               'and before the eighth roll-up was built. The 51 slices are built and graded against version 0.12.')
k['supersedes_key_v0_12'] = {'file': 'US_HOUSING_FEDERAL_SLICE_KEY_v0.12.json', 'sha256': sha(os.path.join(H, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.12.json')), 'changed': ['scope.washington', 'key_version', 'status'], 'added': ['restated_trap_v0_13']}
k['scope']['washington'] = {'folder': 'wa-housing-2026-12-v8', 'seal': sha(os.path.join(sys.argv[1], 'SHA256SUMS')),
                            'graded_by': f"{json.load(open(wk))['key_id']} v0.10 (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.10.json, sha256 {sha(wk)})",
                            'supersedes': f"{old['folder']} (seal {old['seal']})",
                            'note': "Washington's totals of the seventh version are unchanged in the eighth (inspection-history/scripts/split_history_layer.py), so every earlier sum over the members is unchanged."}
k['restated_trap_v0_13'] = {'id': 'NX05 (X05 in the Washington key)', 'was': 'No property is said to have two successive scores under 60.', 'why_it_stood': "HUD's April 8, 2026 file holds one inspection per property, so the claim could not rest on anything.",
    'now': "The claim is made only from HUD's file of December 1, 2026, which holds up to three inspections; items H06, H07 and H12 of grade_history_layer.py hold each one to its records. The April file still can't support it.",
    'effect': "The earlier graders, run on a packet with the layer lifted out but the reports whole, fail this one trap and the national grader's summary of it (NX40), and nothing else."}
open(os.path.join(H, 'US_HOUSING_FEDERAL_SLICE_KEY_v0.13.json'), 'w', encoding='utf-8').write(json.dumps(k, indent=1, ensure_ascii=False) + '\n')
print(k['scope']['washington']['seal'])
