#!/usr/bin/env python3
"""Per-bundle row counts of all 52 packets with the December 2026 inspection layer and roll-up v8, for the explorer's key: read from the sealed bundles, never from the builder, and set beside the edition before.
Usage: python3 -I explorer_counts_history.py <folder pattern with {st}> <pattern of the edition before> <Washington before> <roll-up bundle> <out.json>"""
import collections, gzip, hashlib, json, os, sys
PAT, OLD, WAOLD, RU, OUT = sys.argv[1:6]; J = lambda p: json.load(open(p, encoding='utf-8')); out = {}
def seal(b):
    s = hashlib.sha256(open(f'{b}/SHA256SUMS', 'rb').read()).hexdigest(); assert s == J(f'{b}/export_meta.json')['seal'], b; return s
sz = lambda b, f: os.path.getsize(f'{b}/data/{f}')
members = [p['jurisdiction'] for p in J(f'{RU}/manifest.json')['pins']]; folder = {p['jurisdiction']: (p['bundle'], p['seal']) for p in J(f'{RU}/manifest.json')['pins']}
for st in members:
    b = PAT.replace('{st}', st.lower()); o = WAOLD if st == 'WA' else OLD.replace('{st}', st.lower()); s = seal(b); assert s == folder[st][1]
    S, SO = J(f'{b}/data/spine.json'), J(f'{o}/data/spine.json'); ids = lambda ks: len({r['key_value'] for r in S if r['key_system'] == ks})
    out[st] = {'folder': folder[st][0], 'seal': s, 'rows': len(S), 'rows_before': len(SO), 'spine_equals_the_edition_before': S == SO,
        'by_spine_key_system_visibility': dict(sorted(collections.Counter(f"{r['spine_id']} | {r['key_system']} | {r['visibility']}" for r in S).items())),
        'owner_ids': ids('hud_owner_participant_id'), 'agent_ids': ids('hud_mgmt_agent_participant_id'), 'properties_with_a_row': len({r['entity_id'] for r in S}),
        'explorer_index_gz_bytes': sz(b, 'explorer_index.json.gz'), 'explorer_index_gz_bytes_before': sz(o, 'explorer_index.json.gz'), 'records_spine_gz_bytes': sz(b, 'records_spine.json.gz')}
out['US'] = {'folder': 'us-housing-federal-2026-12-v8', 'seal': seal(RU), 'rows': 0, 'note': 'the roll-up holds counts only; it has no explorer rows'}
json.dump(out, open(OUT, 'w'), indent=1); W = [v for k, v in out.items() if k != 'US']
print(len(W), 'packets', sum(v['rows'] for v in W), 'rows; spine equal in', sum(v['spine_equals_the_edition_before'] for v in W), '; index bytes', sum(v['explorer_index_gz_bytes'] for v in W), 'before', sum(v['explorer_index_gz_bytes_before'] for v in W))
