#!/usr/bin/env python3
"""Stage one jurisdiction's pinned inputs for its fourth version (the names layer, national key v0.8): the third version's
staged inputs, unchanged, plus the names rule document, whose presence in the manifest switches the layer on.

Usage: python3 -I stage_state_v4.py <ST> <v3_inputs_dir> <out_inputs_dir> <rule_document.md> <wa_v6_manifest-inputs.json> <key v0.8.json>
The rule document's manifest entry is copied word for word from Washington's sixth-version inputs manifest, and its sha256
must be the one the key names. No data file is added: the names come from files the third version already reads.
"""
import hashlib, json, os, shutil, sys

ST, V3, OUT, RULE, WAM, KEY = sys.argv[1].upper(), *sys.argv[2:7]
K = json.load(open(KEY, encoding='utf-8'))
rd = K['names_v0_8']['rule_document']
entry = json.load(open(WAM, encoding='utf-8'))['files'][rd['file']]
sha = hashlib.sha256(open(RULE, 'rb').read()).hexdigest()
assert sha == rd['sha256'] == entry['sha256'] and os.path.getsize(RULE) == entry['bytes'], 'not the rule document the key names'
m = json.load(open(os.path.join(V3, 'manifest-inputs.json'), encoding='utf-8'))
assert rd['file'] not in m['files'] and m['folder'].endswith('national-2026-12-v3/' + ST.lower())
if os.path.exists(OUT):
    raise SystemExit(f'{OUT} exists')
shutil.copytree(V3, OUT, symlinks=True)
os.makedirs(os.path.join(OUT, os.path.dirname(rd['file'])))
shutil.copyfile(RULE, os.path.join(OUT, rd['file']))
m['folder'] = f'housing-lane/national-2026-12-v4/{ST.lower()}'
m['note'] = m['note'].replace('slice v3', 'slice v4') + (' Fourth version: the 1 file added is the names rule document; it adds no data file: the names come from files already listed.')
m['files'][rd['file']] = entry
json.dump(m, open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(os.path.join(OUT, 'manifest-inputs.json'), 'a').write('\n')
print(json.dumps({'jurisdiction': ST, 'files': len(m['files']), 'added': rd['file'], 'sha256': sha}))
