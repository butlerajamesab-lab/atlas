#!/usr/bin/env python3
"""Compare WA_FOSTER_CARE_FACILITIES_MONEY_KEY v0.1 with the second count, leaf by leaf.

Every leaf the key states under expected_totals must be at the same place in the second count and equal to it, as a whole value.
Run:  python3 -I compare_facilities_money_key_to_recount_v1.py <key.json> <recount_out.json>
Exits 1 if any item differs.
"""
import json
import sys

K = json.load(open(sys.argv[1], encoding='utf-8'))['expected_totals']
R = json.load(open(sys.argv[2], encoding='utf-8'))
rows = []


def walk(prefix, kv, rv, present=True):
    if isinstance(kv, dict):
        for k, v in kv.items():
            if not isinstance(rv, dict) or k not in rv:
                rows.append((f'{prefix}.{k}', False, v, '(not in the second count)'))
            else:
                walk(f'{prefix}.{k}', v, rv[k])
    else:
        rows.append((prefix, type(kv) is type(rv) and kv == rv, kv, rv))


for g, v in K.items():
    if g not in R:
        rows.append((g, False, '(group)', '(not in the second count)'))
    else:
        walk(g, v, R[g])
bad = [r for r in rows if not r[1]]
for item, ok, kv, rv in rows:
    if not ok:
        print(f'DIFFERS  {item}: key {kv!r} | second count {rv!r}')
print(f'{len(rows) - len(bad)} of {len(rows)} items agree')
sys.exit(1 if bad else 0)
