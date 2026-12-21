#!/usr/bin/env python3
"""Collect the v3 slice results: seal, replay seal, shared checks, key v0.6 grade, PDF pages, the first-run grade line kept for the
record (before the screen and grader corrections), and the exclusion and court totals each slice carries.
Usage: python3 -I compile_v3_results.py <hnat_dir> <out.json>"""
import json, os, subprocess, sys
H, OUT = sys.argv[1:3]
K = json.load(open('/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json'))
rows, bad = [], []
for ST in sorted(K['per_jurisdiction']):
    st = ST.lower()
    b = os.path.join(H, 'b4', st)
    seal = json.load(open(os.path.join(b, 'bundle', 'export_meta.json')))['seal']
    rseal = json.load(open(os.path.join(H, 'rp4', st, 'bundle', 'export_meta.json')))['seal']
    ck = json.load(open(os.path.join(b, 'check-result.json')))
    g = json.load(open(os.path.join(b, 'grade-result.json')))
    first = open(os.path.join(H, 'logs', f'{st}.v3.grade.txt')).readline().strip()
    first_fail = [l.split()[1].rstrip(':') for l in open(os.path.join(H, 'logs', f'{st}.v3.grade.txt')) if l.strip().startswith('FAIL')]
    pages = {}
    for e in ('public', 'admin'):
        o = subprocess.run(['pdfinfo', os.path.join(b, f'{ST}-housing-readable-DRAFT-v3-{e}.pdf')], capture_output=True, text=True).stdout
        pages[e] = int(next(l.split()[-1] for l in o.splitlines() if l.startswith('Pages:')))
    man = json.load(open(os.path.join(b, 'bundle', 'manifest.json')))
    T = {x['id']: x for x in man['totals']}
    fd = {f['definition_id']: f for f in json.load(open(os.path.join(b, 'bundle', 'data', 'findings.json')))} if os.path.exists(os.path.join(b, 'bundle', 'data', 'findings.json')) else {}
    sc = json.load(open(os.path.join(H, 'logs', f'{st}.v3f.screen.json')))
    r = {'jurisdiction': ST, 'folder': K['per_jurisdiction'][ST]['folder'], 'seal': seal, 'replay_seal_equal': seal == rseal,
         'checks_passed': sum(1 for v in ck['checks'].values() if v['pass']), 'checks_of': len(ck['checks']), 'check_status': ck['status'],
         'key_v0_6': f"{g['passed']}/{g['of']}", 'key_v0_6_failed': g['failed'], 'first_run_grade': first, 'first_run_failed': first_fail,
         'supersedes': man.get('supersedes'), 'answer_key': man.get('scope', {}).get('answer_key'), 'pdf_pages': pages,
         'T25_hud_exclusions': T['T25']['value'], 'T25_firms': T['T25']['split'].get('firms'), 'T25_individuals': T['T25']['split'].get('individuals'),
         'T26_ueis_on_list': T['T26']['value'], 'T26_of': T['T26'].get('of'), 'T27_443_records': T['T27']['value'], 'T30': T['T30']['value'],
         'findings_present': sorted(fd), 'screen': {k: v for k, v in sc.items() if k != 'state'}}
    rows.append(r)
    if g['failed'] or seal != rseal or r['checks_passed'] != 12 or ck['status'] != 'complete':
        bad.append(ST)
_b = {json.dumps(json.load(open(os.path.join(H, 'b4', x['jurisdiction'].lower(), 'bundle', 'manifest.json')))['builder'], sort_keys=True) for x in rows}
assert len(_b) == 1, 'slices built by more than one builder'
out = {'built': '2026-12-21', 'builder': json.loads(_b.pop()), 'key': 'export.key.us-housing-federal-slices-2026-12 v0.6', 'slices': rows, 'not_passing': bad}
json.dump(out, open(OUT, 'w'), indent=1)
print(len(rows), 'slices;', 'not passing:', bad)
