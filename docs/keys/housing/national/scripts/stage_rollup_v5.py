#!/usr/bin/env python3
"""Stage the pinned inputs of the fifth US housing roll-up: the fourth roll-up's inputs, the same bytes, plus the names rule document.

Usage: python3 -I stage_rollup_v5.py <rollup_v3_inputs_dir> <out_inputs_dir> <rule_document.md> <wa manifest-inputs.json> <key v0.9.json>
The rule document's manifest entry is copied word for word from Washington's inputs manifest (the sixth and seventh versions use the same inputs), and its bytes must be the ones
the key names. Every other entry is the earlier roll-up's, unchanged, and each file's bytes are checked against it.
"""
import hashlib, json, os, shutil, sys
SRC, OUT, RULE, WAMAN, KEYP = sys.argv[1:6]
RD = 'rules/housing-names-rule-2026-12-21.md'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
K = json.load(open(KEYP, encoding='utf-8'))
man = json.load(open(os.path.join(SRC, 'manifest-inputs.json'), encoding='utf-8'))
os.makedirs(os.path.join(OUT, 'rules'), exist_ok=True)
for f, m in man['files'].items():
    src = os.path.realpath(os.path.join(SRC, f))
    if sha(src) != m['sha256']:
        raise SystemExit(f'{f}: bytes differ from the earlier roll-up manifest')
    dst = os.path.join(OUT, f)
    if not os.path.exists(dst):
        os.symlink(src, dst)
entry = json.load(open(WAMAN, encoding='utf-8'))['files'][RD]
if sha(RULE) != entry['sha256'] or entry['sha256'] != K['names_v0_8']['rule_document']['sha256']:
    raise SystemExit('the rule document is not the one the key and Washington\'s manifest name')
shutil.copyfile(RULE, os.path.join(OUT, RD))
man['files'][RD] = entry
man['folder'] = 'housing-lane/national-2026-12-v4/rollup'
man['note'] = "Pinned inputs for the US housing roll-up v5: the fourth roll-up's national files, the same bytes, and the names rule document (built 2026-12-21)"
open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8').write(json.dumps(man, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
print(len(man['files']), 'inputs staged')
