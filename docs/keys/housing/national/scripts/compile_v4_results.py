#!/usr/bin/env python3
"""Collect the v4 slice results (the names editions, national key v0.9: participant ID 0 corrected): seal, replay seal, shared checks, key grade, PDF pages, the
screen counts, and the names totals each slice carries (counts only; no name is read into the result).
Usage: python3 -I compile_v4_results.py <hnat_dir> <key v0.9.json> <out.json>"""
import hashlib, json, os, subprocess, sys
H, KEYP, OUT = sys.argv[1:4]
K = json.load(open(KEYP, encoding='utf-8'))
rows, bad = [], []
for ST in sorted(K['per_jurisdiction']):
    st = ST.lower()
    b = os.path.join(H, 'b6', st)
    seal = json.load(open(os.path.join(b, 'bundle', 'export_meta.json')))['seal']
    rseal = hashlib.sha256(open(os.path.join(H, 'rp6', st, 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest()
    ck = json.load(open(os.path.join(b, 'check-result.json')))
    g = json.load(open(os.path.join(b, 'grade-result.json')))
    pages = {}
    for e in ('public', 'admin'):
        o = subprocess.run(['pdfinfo', os.path.join(b, f'{ST}-housing-readable-DRAFT-v4-{e}.pdf')], capture_output=True, text=True).stdout
        pages[e] = int(next(l.split()[-1] for l in o.splitlines() if l.startswith('Pages:')))
    man = json.load(open(os.path.join(b, 'bundle', 'manifest.json')))
    T = {x['id']: x for x in man['totals']}
    sc = json.load(open(os.path.join(H, 'logs6', f'{st}.screen.json')))
    r = {'jurisdiction': ST, 'folder': K['per_jurisdiction'][ST]['folder'], 'seal': seal, 'replay_seal_equal': seal == rseal,
         'checks_passed': sum(1 for v in ck['checks'].values() if v['pass']), 'checks_of': len(ck['checks']), 'check_status': ck['status'],
         'key_v0_9': f"{g['passed']}/{g['of']}", 'key_v0_9_failed': g['failed'], 'key_v0_9_not_graded': g['not_graded'],
         'supersedes': man.get('supersedes'), 'answer_key': man.get('scope', {}).get('answer_key'), 'pdf_pages': pages,
         'records': len(json.load(open(os.path.join(b, 'bundle', 'data', 'records.json')))),
         'T04_owners': T['T04']['value'], 'T04_properties_none_listed': T['T04']['properties_none_listed'], 'T05_agents': T['T05']['value'], 'T05_properties_none_listed': T['T05']['properties_none_listed'],
         'T46_owner_agent_pairs': T['T46']['value'], 'T47_named': T['T47']['value'], 'T47_held_back': T['T47']['split']['held_back_by_the_marker_screen'],
         'T47_firm_rows_with_notes_carried': T['T47']['split']['firm_rows_with_notes_carried'], 'T48_named_admin_only': T['T48']['value'],
         'T48_counted_admin_only': T['T48']['split']['counted'], 'names_streams': (man.get('names_layer') or {}).get('streams'),
         'screen': {k: v for k, v in sc.items() if isinstance(v, int)}}
    rows.append(r)
    if g['failed'] or g['not_graded'] or seal != rseal or r['checks_passed'] != r['checks_of'] or ck['status'] != 'complete' or ck.get('unmet'):
        bad.append(ST)
_b = {json.dumps(json.load(open(os.path.join(H, 'b6', x['jurisdiction'].lower(), 'bundle', 'manifest.json')))['builder'], sort_keys=True) for x in rows}
assert len(_b) == 1, 'slices built by more than one builder'
out = {'built': '2026-12-22', 'builder': json.loads(_b.pop()), 'key': f"{K['key_id']} v{K['key_version']}", 'key_sha256': hashlib.sha256(open(KEYP, 'rb').read()).hexdigest(),
       'sums': {'T46': [sum(x['T46_owner_agent_pairs'][i] for x in rows) for i in (0, 1)], 'T47_named': sum(x['T47_named'] for x in rows),
                'T47_held_back': sum(x['T47_held_back'] for x in rows), 'note': 'sums over the 51 slices; Washington is not a slice'},
       'slices': rows, 'not_passing': bad}
json.dump(out, open(OUT, 'w'), indent=1)
print(len(rows), 'slices;', 'not passing:', bad)
