#!/usr/bin/env python3
"""Stage the pinned inputs of the eighth US housing roll-up: the seventh roll-up's inputs, the same bytes, plus HUD's inspection file of December 1, 2026 (Excel and PDF) and 77 FR 47708.

Usage: python3 -I stage_rollup_v8.py <rollup_v7_inputs_dir> <a slice's staged inputs dir, which holds the three files> <out_inputs_dir>
Each earlier file's bytes are checked against the earlier list; the three new entries are the slice's own, bytes checked."""
import hashlib, json, os, sys
SRC, SLICE, OUT = sys.argv[1:4]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
man = json.load(open(os.path.join(SRC, 'manifest-inputs.json'), encoding='utf-8'))
sl = json.load(open(os.path.join(SLICE, 'manifest-inputs.json'), encoding='utf-8'))['files']
NEW = ('MF-Inspection-Report.xls', 'MF-Inspection-Report.pdf', 'law/FR-2012-08-09_77FR47708.pdf')
if set(NEW) & set(man['files']):
    raise SystemExit('the earlier roll-up holds the file already')
for sub in ('rules', 'law'):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
for d, files in ((SRC, dict(man['files'])), (SLICE, {f: sl[f] for f in NEW})):
    for f, m in files.items():
        src = os.path.realpath(os.path.join(d, f))
        if sha(src) != m['sha256']:
            raise SystemExit(f'{f}: bytes differ from the list')
        os.symlink(src, os.path.join(OUT, f))
        man['files'][f] = m
man['folder'] = 'housing-lane/national-2026-12-v7/rollup'
man['note'] = "Pinned inputs for the US housing roll-up v8: the seventh roll-up's files, the same bytes, with HUD's inspection file dated December 1, 2026 and the notice on its letters (built 2026-12-23)"
open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8').write(json.dumps(man, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
print(len(man['files']), 'inputs staged')
