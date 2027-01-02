#!/usr/bin/env python3
"""Up run: reads every row once, puts its ID in the lanes it belongs to. Usage: recount_up_owner_pairs_v0_1.py <folder> <out json>"""
import csv, json, sys, itertools
from collections import defaultdict
F, OUT = sys.argv[1:3]; L = defaultdict(set)
def rows(p):
    for e in ('utf-8-sig', 'cp1252'):
        try: open(p, encoding=e).read(); break
        except UnicodeDecodeError: pass
    return csv.DictReader(open(p, encoding=e, newline=''))
psy = set()
for n, lane in (('snf', 'V-0a'), ('hospital', 'V-07'), ('hha', 'V-25'), ('hospice', 'V-25'), ('fqhc', 'V-10'), ('rhc', 'V-10')):
    for x in rows(f'{F}/{n}_e.csv'):
        L[lane].add(x['ASSOCIATE ID'])
        if n == 'hospital' and 'Y' in (x['SUBGROUP - PSYCHIATRIC'], x['SUBGROUP - PSYCHIATRIC UNIT']): psy.add(x['ENROLLMENT ID']); L['V-0b'].add(x['ASSOCIATE ID'])
    for x in rows(f'{F}/{n}_o.csv'):
        i = x['ASSOCIATE ID - OWNER']; L[lane].add(i)
        if n == 'hospital' and x['ENROLLMENT ID'] in psy: L['V-0b'].add(i)
        if x['TYPE - OWNER'] == 'O': L['S-1'].add(i)
        if x['TYPE - OWNER'] == 'I': L['S-3'].add(i)
        if x['PRIVATE EQUITY COMPANY - OWNER'] == 'Y': L['V-24'].add(i)
        if x['MEDICAL STAFFING COMPANY - OWNER'] == 'Y': L['S-2'].add(i)
for x in rows(f'{F}/ppef.csv'):
    t, i = x['PROVIDER_TYPE_DESC'], x['PECOS_ASCT_CNTL_ID']
    if 'CLINIC/GROUP' in t: L['V-10'].add(i)
    if t.startswith('PRACTITIONER'): L['V-20'].add(i)
    if t.endswith('PHARMACY'): L['S-0'].add(i)
    if 'OPIOID' in t: L['V-28'].add(i)
for v in L.values(): v.discard('')
import hashlib
P = {f'{a}|{b}': [len(L[a] & L[b]), hashlib.sha256('\n'.join(sorted(L[a] & L[b])).encode()).hexdigest()] for a, b in itertools.combinations(sorted(L), 2)}
json.dump({'lanes': {k: len(v) for k, v in L.items()}, 'pairs': P}, open(OUT, 'w')); print({k: len(v) for k, v in L.items()}, len(P))
