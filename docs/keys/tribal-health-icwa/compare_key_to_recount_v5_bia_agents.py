#!/usr/bin/env python3
"""Compare the BIA listing items of WA_TRIBAL_HEALTH_ICWA_KEY v0.5 (T19) with the second reading, item by item.

Run:  python3 -I compare_key_to_recount_v5_bia_agents.py <key_v0.5.json> <recount_v5_bia_agents_output.json>
Exits 1 if any item differs. Earlier items are compared by the v1, v3 and v4 compare scripts, which read this key too.
"""
import json
import sys

T = json.load(open(sys.argv[1], encoding='utf-8'))['expected_totals']['T19_bia_agent_listing_wa']
R = json.load(open(sys.argv[2], encoding='utf-8'))
V, C = R['values'], R['checks']
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


for f in ('rows', 'northwest_region_rows', 'washington_rows', 'data_last_edited', 'field_fill', 'rows_fingerprint_sha256'):
    eq(f'T19 {f}', T[f], V[f])
eq('T19 listed rows: how many', len(T['listed_rows']), len(V['listed_rows']))
by_row = {x['objectid']: x for x in V['listed_rows']}
for x in T['listed_rows']:
    eq(f"T19 row {x['objectid']} ({x['Name']})", x, by_row.get(x['objectid']))
P = T['provenance']
for f in ('bia_page_links_application', 'application_title', 'application_owner', 'application_access', 'layer_owner', 'layer_access', 'receipt_rows'):
    eq(f'T19 provenance {f}', P[f], V[f])
eq('T19 provenance: the application names the web map', True, P['application_names_web_map'] in V['application_names_web_map'])
eq('T19 provenance: the web map names the layer', [P['web_map_names_layer']], V['web_map_names_layer'])
for c in sorted(C):
    eq(f'T19 check {c}', True, C[c])

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(('MATCH ' if ok else 'DIFF  ') + item + ('' if ok else f'\n      key {a!r}\n      recount {b!r}'))
print(f'{len(rows) - len(bad)} of {len(rows)} items match')
sys.exit(1 if bad else 0)
