#!/usr/bin/env python3
"""Altered copies of the US housing roll-up v3, each graded; every alteration must fail at least one item, the unaltered copy none.

Usage: python3 -I tamper_rollup_v3.py <grader.py> <key.json> <rollup_bundle_dir> <work_dir> <results.json> <sam_zip> <blocked.txt>
Uses the v3 slices (/tmp/hnat/b4/{st}/bundle), Washington v4 (/tmp/hb4/out/bundle), and for the wrong-edition tests the v2 slices
(/tmp/hnat/b3/{st}/bundle) and Washington v3 (project files). Writes only under work_dir and the results file.
"""
import csv, hashlib, io, json, os, shutil, subprocess, sys, zipfile
GRADER, KEY, SRC, WORK, OUT, SAMZ, BL = sys.argv[1:8]
V3, WA4 = '/tmp/hnat/b4/{st}/bundle', '/tmp/hb4/out/bundle'
V2, WA3 = '/tmp/hnat/b3/{st}/bundle', '/mnt/project-files/export-format/bundles/wa-housing-2026-12-v3/bundle'
K = json.load(open(KEY))


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    shutil.copytree(SRC, os.path.join(w, 'bundle'))
    return w


def grade(w, pattern=V3, wa=WA4):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle'), pattern, wa, '--blocked', BL, '--sam', SAMZ, '--json', j],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return sorted(i['id'] for i in json.load(open(j))['items'] if not i['pass'])


def man_edit(w, fn):
    p = os.path.join(w, 'bundle', 'manifest.json')
    m = json.load(open(p)); fn(m); open(p, 'w').write(json.dumps(m, sort_keys=True, ensure_ascii=False, indent=1) + '\n')


def gaps_edit(w, fn):
    p = os.path.join(w, 'bundle', 'data', 'gaps.json')
    g = json.load(open(p)); fn(g); open(p, 'w').write(json.dumps(g, ensure_ascii=False, indent=1) + '\n')


def syn_add(w, line):
    open(os.path.join(w, 'bundle', 'report', '00-synopsis.md'), 'a', encoding='utf-8').write('\n' + line + '\n')


with zipfile.ZipFile(SAMZ) as z:
    rows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8'), newline='')))
ind = next(r for r in rows if r['Excluding Agency'] == 'HUD' and r['Classification'] == 'Individual' and r['First'] and len(r['Last']) >= 4)
sno = next(r['SAM Number'] for r in rows if r['Excluding Agency'] == 'HUD' and r['SAM Number'])
tot = lambda m, tid: next(x for x in m['totals'] if x['id'] == tid)
tests = []


def run(name, expected, alter=None, **kw):
    w = fresh(name.replace(' ', '_').replace(',', ''))
    if alter: alter(w)
    f = grade(w, **kw)
    tests.append({'test': name, 'expected': expected, 'failures': f, 'caught': (not f) if expected is None else bool(f)})


run('unaltered', None)
run('supersedes seal changed', 'R_SUPERSEDES', lambda w: man_edit(w, lambda m: m.__setitem__('supersedes', m['supersedes'][:-3] + 'abc')))
run('a pin names the v2 folder', 'R_PINS_FOLDERS', lambda w: man_edit(w, lambda m: m['pins'][0].__setitem__('bundle', m['pins'][0]['bundle'].replace('-v3', '-v2'))))
run('graded beside Washington v3, not v4', 'R_PINS_SEALS', wa=WA3)
run('graded beside the v2 slices', 'R_PINS_SEALS', pattern=V2)
run('manifest pins Washington v3 instead of v4', 'R_WA_EDITION', lambda w: man_edit(w, lambda m: next(x for x in m['pins'] if x['jurisdiction'] == 'WA').update(
    {'bundle': 'wa-housing-2026-12-v3', 'seal': hashlib.sha256(open(os.path.join(WA3, 'SHA256SUMS'), 'rb').read()).hexdigest()})))
run('HUD exclusions in the members +1', 'R_SUM_T25 / R_SAM_IN / R_CHECK_T25', lambda w: man_edit(w, lambda m: tot(m, 'U10')['value'].__setitem__(1, tot(m, 'U10')['value'][1] + 1)))
run('exclusions with no state: country dropped', 'R_SAM_BLANK_COUNTRY', lambda w: man_edit(w, lambda m: tot(m, 'U10')['no_state_by_country'].pop('CAN')))
run('443 records outside: Guam changed', 'R_FJC_OUT', lambda w: man_edit(w, lambda m: tot(m, 'U11')['outside_by_district_state'].__setitem__('GU', 12)))
run('443 distinct dockets changed', 'R_FJC_DOCKETS', lambda w: man_edit(w, lambda m: tot(m, 'U11').__setitem__('distinct_dockets_national', 31211)))
run('gap naming exclusions outside the members dropped', 'R_GAP_V06_1', lambda w: gaps_edit(w, lambda g: g.remove(next(x for x in g if 'HUD exclusions outside' in x['required_item']))))
run('an excluded individual named in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f"- Also excluded: {ind['First']} {ind['Last']}."))
run('a SAM Number in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f'- Record {sno}.'))
res = {'rollup_seal': hashlib.sha256(open(os.path.join(SRC, 'SHA256SUMS'), 'rb').read()).hexdigest(), 'key': f"v{K['key_version']}", 'tests': tests,
       'caught': f"{sum(t['caught'] for t in tests)} of {len(tests)} (the first is the unaltered copy, which must pass)"}
open(OUT, 'w').write(json.dumps(res, indent=1) + '\n')
print(res['caught']); [print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t['failures']) for t in tests]
