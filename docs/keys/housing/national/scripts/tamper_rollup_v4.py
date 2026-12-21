#!/usr/bin/env python3
"""Altered copies of the US housing roll-up v4, each graded; every alteration must fail at least one item, the unaltered copy none.

Usage: python3 -I tamper_rollup_v4.py <grader.py> <key.json> <rollup_bundle_dir> <work_dir> <results.json> <sam_zip> <blocked.txt>
Uses the v3 slices (/tmp/hnat/b4/{st}/bundle), Washington v5 (/tmp/kcb/v5/out/bundle), and for the wrong-edition tests the v2 slices
(/tmp/hnat/b3/{st}/bundle) and Washington v4 (/tmp/hb4/out/bundle). The first twelve tests are those of tamper_rollup_v3.py, moved up one
edition; the rest alter what national key v0.7 added (the restated state, county and city records gap). A person's name is read
from the exclusion extract at run time and never written here. Writes only under work_dir and the results file.
"""
import csv, hashlib, io, json, os, shutil, subprocess, sys, zipfile
GRADER, KEY, SRC, WORK, OUT, SAMZ, BL = sys.argv[1:8]
V3, WA5 = '/tmp/hnat/b4/{st}/bundle', '/tmp/kcb/v5/out/bundle'
V2, WA4 = '/tmp/hnat/b3/{st}/bundle', '/tmp/hb4/out/bundle'
K = json.load(open(KEY))


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    shutil.copytree(SRC, os.path.join(w, 'bundle'))
    return w


def grade(w, pattern=V3, wa=WA5):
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


def rep_edit(w, name, fn):
    p = os.path.join(w, 'bundle', 'report', name)
    t = open(p, encoding='utf-8').read(); t2 = fn(t)
    if t2 == t:
        raise RuntimeError(f'the alteration changed nothing in {name}')
    open(p, 'w', encoding='utf-8').write(t2)


def gap_text(w, fn):
    def f(g):
        x = next(x for x in g if x['required_item'].startswith('State, county and city records'))
        t2 = fn(x['required_item'])
        if t2 == x['required_item']:
            raise RuntimeError('the alteration changed nothing in the gap')
        x['required_item'] = t2
    gaps_edit(w, f)


COUNTY = K['rollup']['county_land_records_held_v0_7'][0]['county']
OLD_GAP = K['restated_from_v0_6'][0]['v0_6_bundle_text']
ONE = 'are held for one county only: ' + COUNTY


run('unaltered', None)
run('supersedes seal changed', 'R_SUPERSEDES', lambda w: man_edit(w, lambda m: m.__setitem__('supersedes', m['supersedes'][:-3] + 'abc')))
run('a pin names the v2 folder', 'R_PINS_FOLDERS', lambda w: man_edit(w, lambda m: m['pins'][0].__setitem__('bundle', m['pins'][0]['bundle'].replace('-v3', '-v2'))))
run('graded beside Washington v4, not v5', 'R_PINS_SEALS', wa=WA4)
run('graded beside the v2 slices', 'R_PINS_SEALS', pattern=V2)
run('manifest pins Washington v4 instead of v5', 'R_WA_EDITION', lambda w: man_edit(w, lambda m: next(x for x in m['pins'] if x['jurisdiction'] == 'WA').update(
    {'bundle': 'wa-housing-2026-12-v4', 'seal': hashlib.sha256(open(os.path.join(WA4, 'SHA256SUMS'), 'rb').read()).hexdigest()})))
run('HUD exclusions in the members +1', 'R_SUM_T25 / R_SAM_IN / R_CHECK_T25', lambda w: man_edit(w, lambda m: tot(m, 'U10')['value'].__setitem__(1, tot(m, 'U10')['value'][1] + 1)))
run('exclusions with no state: country dropped', 'R_SAM_BLANK_COUNTRY', lambda w: man_edit(w, lambda m: tot(m, 'U10')['no_state_by_country'].pop('CAN')))
run('443 records outside: Guam changed', 'R_FJC_OUT', lambda w: man_edit(w, lambda m: tot(m, 'U11')['outside_by_district_state'].__setitem__('GU', 12)))
run('443 distinct dockets changed', 'R_FJC_DOCKETS', lambda w: man_edit(w, lambda m: tot(m, 'U11').__setitem__('distinct_dockets_national', 31211)))
run('gap naming exclusions outside the members dropped', 'R_GAP_V06_1', lambda w: gaps_edit(w, lambda g: g.remove(next(x for x in g if 'HUD exclusions outside' in x['required_item']))))
run('an excluded individual named in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f"- Also excluded: {ind['First']} {ind['Last']}."))
run('a SAM Number in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f'- Record {sno}.'))
# what national key v0.7 added
run('the state, county and city records gap put back to the third roll-up wording', 'R_GAP_V07_1 to 3 / R_NOT_SAID_V07 / R_COUNTY_HELD_V07', lambda w: gap_text(w, lambda t: OLD_GAP))
run('the gap no longer says what is held for no state', 'R_GAP_V07_3', lambda w: gap_text(w, lambda t: t.replace('Held for no state: a business registry, a manufactured-home community registry, eviction filings. ', '')))
run('the gap names the county without saying one county only', 'R_GAP_V07_2', lambda w: gap_text(w, lambda t: t.replace('Held for one county only, ', 'Held for ')))
run('the retired sentence added to the synopsis', 'R_NOT_SAID_V07', lambda w: syn_add(w, '- State and city records are sourced only for Washington so far.'))
run('the retired cannot-show line added to a report', 'R_NOT_SAID_V07', lambda w: rep_edit(w, '03-gaps-and-conflicts.md', lambda t: t + '\n- For every state but Washington, county parcels and sales are not yet sourced.\n'))
run('the synopsis no longer says one county only', 'R_SYN_V07', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace(ONE, 'are held for Washington, in ' + COUNTY)))
run('the synopsis no longer says held for no state', 'R_SYN_V07', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('are held for no state, Washington included', 'are missing')))
run('another county named in the synopsis and the gap', 'R_COUNTY_HELD_V07', lambda w: (rep_edit(w, '00-synopsis.md', lambda t: t.replace(COUNTY, 'Pierce County, Washington')),
                                                                                    gap_text(w, lambda t: t.replace(COUNTY, 'Pierce County, Washington'))))
run('a line says county parcels are held for all of Washington', 'R_NO_STATEWIDE_CLAIM_V07', lambda w: syn_add(w, '- County parcels and sales are held for all of Washington.'))
run('a line says eviction filings are held for Washington', 'R_NO_STATEWIDE_CLAIM_V07', lambda w: rep_edit(w, '01-record.md', lambda t: t + '\n- Eviction filings are held for Washington.\n'))
run('a gap text says a business registry is held for Washington', 'R_NO_STATEWIDE_CLAIM_V07', lambda w: gaps_edit(w, lambda g: g[0].__setitem__('required_item', g[0]['required_item'] + '. A business registry is held for Washington')))
res = {'rollup_seal': hashlib.sha256(open(os.path.join(SRC, 'SHA256SUMS'), 'rb').read()).hexdigest(), 'key': f"v{K['key_version']}", 'tests': tests,
       'caught': f"{sum(t['caught'] for t in tests)} of {len(tests)} (the first is the unaltered copy, which must pass)"}
open(OUT, 'w').write(json.dumps(res, indent=1) + '\n')
print(res['caught']); [print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t['failures']) for t in tests]
