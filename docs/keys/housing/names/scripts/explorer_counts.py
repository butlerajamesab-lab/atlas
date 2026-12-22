#!/usr/bin/env python3
"""Explorer rows per bundle for the Prism lane: rows by spine, key system and visibility, distinct owner and agent IDs, and properties with a row.
Usage: python3 -I explorer_counts.py <slices dir> <Washington bundle> <out.json>"""
import collections, hashlib, json, os, sys
D, WA, OUT = sys.argv[1:4]
out = {}
for st in sorted(os.listdir(D)) + ['wa']:
    b = WA if st == 'wa' else os.path.join(D, st, 'bundle')
    if not os.path.isdir(b): continue
    s = json.load(open(os.path.join(b, 'data/spine.json'), encoding='utf-8'))
    ids = lambda k: len({r['key_value'] for r in s if r['key_system'] == k})
    out[st.upper()] = {'folder': 'wa-housing-2026-12-v7' if st == 'wa' else f'{st}-housing-federal-2026-12-v4', 'seal': hashlib.sha256(open(os.path.join(b, 'SHA256SUMS'), 'rb').read()).hexdigest(), 'rows': len(s),
        'by_spine_key_system_visibility': {' | '.join(k): n for k, n in sorted(collections.Counter((r['spine_id'], r['key_system'], r['visibility']) for r in s).items())},
        'owner_ids': ids('hud_owner_participant_id'), 'agent_ids': ids('hud_mgmt_agent_participant_id'),
        'properties_with_a_row': len({r['entity_id'] for r in s if r['entity_id'].startswith('hud_property:')})}
json.dump(out, open(OUT, 'w'), indent=1)
print(len(out), 'bundles', sum(v['rows'] for v in out.values()), 'rows', json.dumps(out['WA']))
