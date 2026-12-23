#!/usr/bin/env python3
"""Per-bundle row counts for the six slices that gained a city (Ohio and Pennsylvania v6, four v5) and roll-up v7, for the explorer's key: read from the sealed bundles, never from the builder.
Usage: python3 -I explorer_counts_v6.py <out.json>"""
import collections, hashlib, json, os, sys
H = '/tmp/hnat'; out = {}
J = lambda p: json.load(open(p, encoding='utf-8'))
def seal(b):
    s = hashlib.sha256(open(f'{b}/SHA256SUMS', 'rb').read()).hexdigest()
    assert s == J(f'{b}/export_meta.json')['seal'], b
    return s
for st, V in dict(oh='v6', pa='v6', mi='v5', **{'in': 'v5'}, ky='v5', mo='v5').items():
    b = f'{H}/f8/{st}/bundle'; S = J(f'{b}/data/spine.json')
    ids = lambda ks: len({r['key_value'] for r in S if r['key_system'] == ks})
    out[st.upper()] = {'folder': f'{st}-housing-federal-2026-12-{V}', 'seal': seal(b), 'rows': len(S),
        'by_spine_key_system_visibility': dict(sorted(collections.Counter(f"{r['spine_id']} | {r['key_system']} | {r['visibility']}" for r in S).items())),
        'owner_ids': ids('hud_owner_participant_id'), 'agent_ids': ids('hud_mgmt_agent_participant_id'), 'properties_with_a_row': len({r['entity_id'] for r in S}),
        'city_code_rows_by_city': dict(sorted(collections.Counter(c for r in S if r['spine_id'] == 'city_code' for c in [CITY[r['record_id']]]).items())) if (CITY := {r['record_id']: r['fields']['city'] for r in J(f'{b}/data/records.json') if r['stream'] == 'city_code_place_match'}) else {},
        'explorer_index_gz_bytes': os.path.getsize(f'{b}/data/explorer_index.json.gz')}
out['US'] = {'folder': 'us-housing-federal-2026-12-v7', 'seal': seal(f'{H}/ru8/out/bundle'), 'rows': 0, 'note': 'the roll-up holds counts only; it has no explorer rows'}
json.dump(out, open(sys.argv[1], 'w'), indent=1); print({k: (v['rows'], v.get('city_code_rows_by_city'), v['seal'][:8]) for k, v in out.items()})
