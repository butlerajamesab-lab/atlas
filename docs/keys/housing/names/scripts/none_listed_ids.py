#!/usr/bin/env python3
"""Can the explorer's compact index alone say which properties HUD lists no owner or agent for? For each bundle: the roster (facility_entity_ids)
less the properties with a row by HUD ID, against the properties whose own sealed record holds participant ID 0. Also writes the lists.
Usage: python3 -I none_listed_ids.py <slices dir> <Washington bundle> <out.json>. Exit 1 unless the two agree everywhere."""
import gzip, hashlib, json, os, sys
D, WA, OUT = sys.argv[1:4]
S = {'ownership': ('hud_owner_participant_id', 'owner_participant_id'), 'management_agent': ('hud_mgmt_agent_participant_id', 'mgmt_agent_participant_id')}
out, bad = {}, []
for st in sorted(os.listdir(D)) + ['wa']:
    b = WA if st == 'wa' else os.path.join(D, st, 'bundle')
    if not os.path.isdir(b): continue
    i = json.loads(gzip.open(os.path.join(b, 'data/explorer_index.json.gz')).read()); c = {n: k for k, n in enumerate(('spine_id', 'key_system', 'key_value', 'entity_id'))}   # the index's fixed column order
    recs = [r for r in json.load(open(os.path.join(b, 'data/records.json'), encoding='utf-8')) if r['stream'] == 'hud_mf_property']
    o = {'seal': hashlib.sha256(open(os.path.join(b, 'SHA256SUMS'), 'rb').read()).hexdigest()}
    for sp, (ks, f) in S.items():
        a = set(i['facility_entity_ids']) - {r[c['entity_id']] for r in i['rows'] if r[c['key_system']] == ks}
        z = {r['entity_id'] for r in recs if r['fields'][f] == '0'}
        if a != z: bad.append((st, sp, len(a), len(z)))
        o[sp] = sorted(z)
    out[st.upper()] = o
json.dump(out, open(OUT, 'w'), indent=1)
print(len(out), 'bundles; owner', sum(len(v['ownership']) for v in out.values()), 'agent', sum(len(v['management_agent']) for v in out.values()), 'WA', out['WA']['management_agent'], 'disagree:', bad[:5])
sys.exit(bool(bad))
