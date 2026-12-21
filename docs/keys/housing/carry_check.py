"""Carry check for a housing key generator: every item of the older key is in the newer one, unchanged.
Dicts may gain keys, lists may gain items at the end, and a string may gain text at its end; nothing else may change.
Usage: python3 -I carry_check.py <older.json> <newer.json>"""
import json, sys
SKIP = {'key_version', 'written', 'status'}
def within(a, b, path):
    if isinstance(a, dict):
        if not isinstance(b, dict): return [path]
        return [p for k in a for p in within(a[k], b.get(k, object()), f'{path}.{k}')]
    if isinstance(a, list):
        return [] if isinstance(b, list) and b[:len(a)] == a else [path]
    if isinstance(a, str) and isinstance(b, str):
        return [] if b.startswith(a) else [path]
    return [] if a == b else [path]
A, B = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:3])
bad = [p for k in A if k not in SKIP for p in within(A[k], B.get(k, object()), k)]
print('carry check:', 'ok' if not bad else 'CHANGED ' + ', '.join(bad))
sys.exit(1 if bad else 0)
