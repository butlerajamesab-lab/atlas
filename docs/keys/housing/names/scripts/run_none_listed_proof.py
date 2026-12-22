#!/usr/bin/env python3
"""Run compare_none_listed.py on Washington (v6 to v7) and on the 51 slices (the uncorrected v4 builds, never placed, to the corrected ones), and write
one proof file with the seals of both sides. Usage: python3 -I run_none_listed_proof.py <old slices dir> <new slices dir> <old WA bundle> <new WA bundle> <out.json>"""
import concurrent.futures as F, hashlib, json, os, subprocess, sys
OLD, NEW, WO, WN, OUT = sys.argv[1:6]
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'compare_none_listed.py')
seal = lambda b: hashlib.sha256(open(os.path.join(b, 'SHA256SUMS'), 'rb').read()).hexdigest()
def one(a, b):
    r = json.loads(subprocess.run([sys.executable, '-I', C, a, b], capture_output=True, text=True).stdout.strip().splitlines()[-1]); r.pop('old', None)
    return {'old_seal': seal(a), 'new_seal': seal(b), **r}
sts = sorted(s for s in os.listdir(NEW) if os.path.isdir(os.path.join(NEW, s, 'bundle')))
with F.ThreadPoolExecutor(2) as ex:
    res = dict(zip([s.upper() for s in sts], ex.map(lambda s: one(f'{OLD}/{s}/bundle', f'{NEW}/{s}/bundle'), sts)))
out = {'compared_by': 'names/scripts/compare_none_listed.py', 'script_sha256': hashlib.sha256(open(C, 'rb').read()).hexdigest(), 'washington': one(WO, WN), 'slices': res}
out['holds'] = out['washington']['holds'] and all(r['holds'] for r in res.values())
json.dump(out, open(OUT, 'w'), indent=1)
print(len(res), 'slices and Washington; all hold:', out['holds'], [s for s, r in res.items() if not r['holds']])
