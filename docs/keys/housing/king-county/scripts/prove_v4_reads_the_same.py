#!/usr/bin/env python3
"""Proof that the fifth version's renderer and grader read the sealed fourth Washington version exactly as before.

The renderer and the grader gained the county pages and the county checks. Rule 1 of the stack: every earlier win is
carried. This script shows it on the sealed fourth version itself:

  renderer  the sealed bundle rendered by the renderer that made its placed editions (kept as
            render_housing_readable_f2cf9cc6.py) and by the new one: both editions' HTML are byte for byte the same.
  grader    the sealed bundle graded by the new grader (with the new packet, cross-check and county modules beside it)
            against key v0.5, with the same replay, screen list, raw files and editions as its sealed grade: every
            item, its pass mark and its detail text equal the sealed grade result.

Usage: python3 -I prove_v4_reads_the_same.py <tools_dir> <sealed_v4_bundle> <v4_public.html> <v4_admin.html> <v4_replay_bundle>
                                             <key_v0.5.json> <sealed_grade.json> <blocked_names_v4.txt> <sam_zip> <nos443_tsv> <work_dir> <out.json>
The screen list holds names: it is scratch only and is never placed or committed. Exit code 0 only if every statement holds.
"""
import hashlib, json, os, shutil, subprocess, sys

TOOLS, BUNDLE, PUB, ADM, REPLAY, KEY, SEALED_GRADE, BLOCKED, SAMZ, TSV, WORK, OUT = sys.argv[1:13]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
problems = []


def need(ok, what):
    if not ok:
        problems.append(what)
    return bool(ok)


shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)
OLD_R, NEW_R = os.path.join(TOOLS, 'render_housing_readable_f2cf9cc6.py'), os.path.join(TOOLS, 'render_housing_readable.py')
res = {'what': 'The sealed fourth Washington housing version read by the fifth version\'s renderer and grader',
       'sealed_seal': sha(os.path.join(BUNDLE, 'SHA256SUMS')), 'renderer_old_sha256': sha(OLD_R), 'renderer_new_sha256': sha(NEW_R),
       'grader_sha256': sha(os.path.join(TOOLS, 'grade_housing_key.py')), 'key': os.path.basename(KEY), 'renderer': {}}

# ── renderer ──
for ed, placed in (('public', PUB), ('admin', ADM)):
    out = {}
    for tag, r in (('old', OLD_R), ('new', NEW_R)):
        d = os.path.join(WORK, f'render-{tag}')
        os.makedirs(d, exist_ok=True)
        p = subprocess.run([sys.executable, '-I', r, BUNDLE, os.path.join(d, f'v4-{ed}.pdf'), ed], capture_output=True, text=True)
        need(p.returncode == 0, f'{tag} renderer failed on the {ed} edition: {p.stderr[-300:]}')
        out[tag] = sha(os.path.join(d, f'v4-{ed}.html'))
    res['renderer'][ed] = {'html_sha256_old_renderer': out['old'], 'html_sha256_new_renderer': out['new'], 'html_sha256_edition_graded_when_sealed': sha(placed)}
    need(out['old'] == out['new'], f'the {ed} edition differs under the new renderer')
    need(out['new'] == sha(placed), f'the {ed} edition rendered now differs from the edition graded when the version was sealed')

# ── grader ──
gj = os.path.join(WORK, 'grade.json')
p = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'grade_housing_key.py'), KEY, BUNDLE, REPLAY, '--blocked', BLOCKED, '--sam', SAMZ, '--courts', TSV,
                    '--readable', PUB, '--readable', ADM, '--json', gj], capture_output=True, text=True)
new, old = json.load(open(gj, encoding='utf-8')), json.load(open(SEALED_GRADE, encoding='utf-8'))
ni, oi = {x['item']: x for x in new['results']}, {x['item']: x for x in old['results']}
diff = sorted(k for k in set(ni) | set(oi) if ni.get(k) != oi.get(k))
res['grader'] = {'sealed_grade': f"{old['passed']}/{old['of']}", 'grade_now': f"{new['passed']}/{new['of']}", 'items': len(oi), 'items_now': len(ni),
                 'items_whose_pass_mark_or_detail_differs': diff, 'not_graded_then': old['not_graded'], 'not_graded_now': new['not_graded']}
need(not diff and list(ni) == list(oi), f'items differ from the sealed grade: {diff[:6]}')
need((new['passed'], new['of'], new['failed'], new['not_graded']) == (old['passed'], old['of'], old['failed'], old['not_graded']), 'the grade totals differ from the sealed grade')
need(new['passed'] == new['of'], 'the fourth version no longer passes every graded item')

res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(json.dumps(res, indent=1))
sys.exit(1 if problems else 0)
