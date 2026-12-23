#!/usr/bin/env python3
"""Stage the pinned inputs of the seventh US housing roll-up: the sixth roll-up's inputs, the same bytes, but for the city tie list, now of fifteen cities.

Usage: python3 -I stage_rollup_v7.py <rollup_v6_inputs_dir> <out_inputs_dir> <city_ties.json> <key v0.11.json>
Every entry of the earlier roll-up is unchanged, and each file's bytes are checked against it. The tie list must be the one the key names."""
import hashlib, json, os, shutil, sys
SRC, OUT, TIES, KEYP = sys.argv[1:5]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
K = json.load(open(KEYP, encoding='utf-8'))
man = json.load(open(os.path.join(SRC, 'manifest-inputs.json'), encoding='utf-8'))
os.makedirs(os.path.join(OUT, 'rules'), exist_ok=True)
for f, m in man['files'].items():
    if f == 'city_ties.json':   # replaced below by the list the key names
        continue
    src = os.path.realpath(os.path.join(SRC, f))
    if sha(src) != m['sha256']:
        raise SystemExit(f'{f}: bytes differ from the earlier roll-up manifest')
    dst = os.path.join(OUT, f)
    if not os.path.exists(dst):
        os.symlink(src, dst)
if sha(TIES) != K['city_code_v0_10']['ties_sha256']:
    raise SystemExit('the tie list is not the one the key names')
shutil.copyfile(TIES, os.path.join(OUT, 'city_ties.json'))
man['files']['city_ties.json'] = {'sha256': sha(TIES), 'bytes': os.path.getsize(TIES), 'retrieved': '2026-12-23', 'source': 'made by the housing lane (docs/keys/housing/city-code/match.py and second-group/) and checked by a second recount',
                                  'what': "HUD addresses in fifteen cities and the city code file places found at the same address, with each one's map distance"}
man['folder'] = 'housing-lane/national-2026-12-v6/rollup'
man['note'] = "Pinned inputs for the US housing roll-up v7: the sixth roll-up's files, the same bytes, with the city tie list of fifteen cities (built 2026-12-23)"
open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8').write(json.dumps(man, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
print(len(man['files']), 'inputs staged')
