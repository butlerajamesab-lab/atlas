#!/usr/bin/env python3
"""Write export-format/SEAL_REGISTRY.json and .md: every sealed bundle folder, its seal, what it supersedes, and what it was built from.

Usage: python3 -I seal_registry.py <export-format dir>
Reads only bundle folders; the seal is always recomputed (sha256 of bundle/SHA256SUMS), never copied.
"""
import hashlib, json, os, re, sys
ROOT = sys.argv[1]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
rows = []
for base in ('bundles', ''):
    for d in sorted(os.listdir(os.path.join(ROOT, base) if base else ROOT)):
        folder = os.path.join(base, d) if base else d
        b = os.path.join(ROOT, folder, 'bundle')
        if not os.path.exists(os.path.join(b, 'SHA256SUMS')): continue
        m = json.load(open(os.path.join(b, 'manifest.json')))
        kg = os.path.join(ROOT, folder, 'key-grade-result.txt')
        grade = None
        if os.path.exists(kg):
            g = re.findall(r'(\d+/\d+) key items pass', open(kg).read())
            grade = g[-1] if g else None
        else:
            gj = [f for f in os.listdir(os.path.join(ROOT, folder)) if re.fullmatch(r'grade-result-key-v[\d.]+\.json', f)]
            if gj:
                top = max(gj, key=lambda f: tuple(int(x) for x in re.search(r'v([\d.]+)\.json', f).group(1).split('.')))
                gr = json.load(open(os.path.join(ROOT, folder, top)))
                grade = f"{gr['passed']}/{gr['of']} (key {re.search(r'(v[\d.]+)\.json', top).group(1)})"
        ex = os.path.join(ROOT, folder, 'bundle', 'export_meta.json')
        meta = json.load(open(ex)) if os.path.exists(ex) else {}
        rows.append({'folder': folder, 'bundle': m.get('bundle'), 'seal': sha(os.path.join(b, 'SHA256SUMS')),
                     'supersedes': m.get('supersedes'), 'format_version': m.get('format_version'),
                     'sources': len(json.load(open(os.path.join(b, 'data', 'documents.json')))),
                     'flags_raised': m.get('flags_raised', []), 'key_grade_beside_it': grade,
                     'engine': m.get('build_engine') or 'not recorded in this bundle (before v13)',
                     'superseded_folder_name': folder.endswith('-superseded')})
order = lambda r: (r['bundle'] or '', int(re.search(r'-v(\d+)', r['folder']).group(1)) if re.search(r'-v(\d+)', r['folder']) else 0)
rows.sort(key=order)
seals = {r['seal'] for r in rows}
for r in rows:
    sm = re.search(r'[0-9a-f]{64}', r['supersedes'] or '')
    r['supersedes_is_listed'] = (sm.group(0) if sm else r['supersedes']) in seals if r['supersedes'] else None
reg = {'registry': 'Sealed export bundles in project files export-format/', 'rule': 'seal = sha256 of the bundle folder\'s SHA256SUMS, recomputed here; never copied from a note',
       'how_to_obtain_the_export': 'Present the seal. The bundle folder whose SHA256SUMS hashes to that seal is the export; its sources are fetched by the URL and sha256 in data/documents.json and the builder must reproduce the same seal byte for byte.',
       'bundles': rows}
open(os.path.join(ROOT, 'SEAL_REGISTRY.json'), 'w').write(json.dumps(reg, indent=1, ensure_ascii=False) + '\n')
L = ['# Seal registry', '', reg['rule'] + '.', '', reg['how_to_obtain_the_export'], '',
     '| Folder | Seal | Supersedes | Sources | Key grade beside it | Flags |', '|---|---|---|---|---|---|']
for r in rows:
    L.append(f"| {r['folder']} | `{r['seal'][:16]}…` | {('`' + r['supersedes'][:16] + '…`') if r['supersedes'] else '—'} | {r['sources']} | {r['key_grade_beside_it'] or '—'} | {', '.join(r['flags_raised']) or '—'} |")
open(os.path.join(ROOT, 'SEAL_REGISTRY.md'), 'w').write('\n'.join(L) + '\n')
print(len(rows), 'bundles')
