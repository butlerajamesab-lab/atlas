#!/usr/bin/env python3
"""Collect the v2 slice results: seal, replay seal, shared checks, key grade, PDF pages, and the v0.4 grade kept for the record.
Usage: python3 -I compile_v2_results.py <hnat_dir> <out.json>"""
import json, os, subprocess, sys
H, OUT = sys.argv[1:3]
K = json.load(open(os.path.join(H, 'key', 'US_HOUSING_FEDERAL_SLICE_KEY_v0.5.json')))
rows, bad = [], []
for ST in sorted(K['per_jurisdiction']):
    st = ST.lower()
    b = os.path.join(H, 'b3', st)
    seal = json.load(open(os.path.join(b, 'bundle', 'export_meta.json')))['seal']
    rseal = json.load(open(os.path.join(H, 'rp', st, 'bundle', 'export_meta.json')))['seal']
    ck = json.load(open(os.path.join(b, 'check-result.json')))
    g = json.load(open(os.path.join(b, 'grade-result.json')))
    g4 = json.load(open(os.path.join(H, 'proof', 'keyv0.4-pass', f'{st}-grade.json')))
    pages = {}
    for e in ('public', 'admin'):
        o = subprocess.run(['pdfinfo', os.path.join(b, f'{ST}-housing-readable-DRAFT-v2-{e}.pdf')], capture_output=True, text=True).stdout
        pages[e] = int(next(l.split()[-1] for l in o.splitlines() if l.startswith('Pages:')))
    man = json.load(open(os.path.join(b, 'bundle', 'manifest.json')))
    ckp = ck.get('passed') if isinstance(ck, dict) else None
    r = {'jurisdiction': ST, 'folder': K['per_jurisdiction'][ST]['folder'], 'seal': seal, 'replay_seal_equal': seal == rseal,
         'checks_passed': sum(1 for v in ck['checks'].values() if v['pass']), 'checks_of': len(ck['checks']), 'check_status': ck['status'],
         'key_v0_5': f"{g['passed']}/{g['of']}", 'key_v0_5_failed': g['failed'],
         'first_v2_render_key_v0_4': f"{g4['passed']}/{g4['of']}", 'first_v2_render_key_v0_4_failed': g4['failed'],
         'supersedes': man.get('supersedes'), 'answer_key': man.get('scope', {}).get('answer_key'), 'pdf_pages': pages}
    rows.append(r)
    if g['failed'] or seal != rseal or r['checks_passed'] != 12 or ck['status'] != 'complete':
        bad.append(ST)
_b = {json.dumps(json.load(open(os.path.join(H, 'b3', x['jurisdiction'].lower(), 'bundle', 'manifest.json')))['builder'], sort_keys=True) for x in rows}
assert len(_b) == 1, 'slices built by more than one builder'
out = {'built': '2026-12-20', 'builder': json.loads(_b.pop()),
       'key': 'export.key.us-housing-federal-slices-2026-12 v0.5', 'slices': rows, 'not_passing': bad}
json.dump(out, open(OUT, 'w'), indent=1)
print(len(rows), 'slices;', 'not passing:', bad)
