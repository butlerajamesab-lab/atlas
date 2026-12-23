#!/usr/bin/env python3
"""Altered copies of the US housing roll-up v8, each graded; every alteration must fail at least one item, the unaltered copy none.

Usage: python3 -I tamper_rollup_v8.py <grader.py> <key.json> <rollup_bundle_dir> <work_dir> <results.json> <sam_zip> <blocked.txt> <superseded_rollup_bundle_dir>
Uses the pinned members (/tmp/h3/final/{st}/bundle), Washington v8, and for the wrong-edition tests the slices one edition back and Washington v7. The earlier tests are
those of tamper_rollup_v5.py; the last three groups alter what national keys v0.10, v0.11 and v0.12 added (the city code lines, HUD's December 2026 inspection file). Three tests run side by side. A person's name is read from the exclusion
extract at run time and never written here. Writes only under work_dir and the results file. A test is caught when an item it aims at fails.
"""
import concurrent.futures, csv, hashlib, io, json, os, shutil, subprocess, sys, zipfile
GRADER, KEY, SRC, WORK, OUT, SAMZ, BL, PREV = sys.argv[1:9]
V3, WA5 = '/tmp/h3/final/{st}/bundle', '/tmp/h3/final/wa/bundle'   # the pinned editions (names kept from the earlier script)
V2, WA4 = '/tmp/hnat/ru8/members/{st}/bundle', '/tmp/kcb/v7/final/out/bundle'   # one edition back
K = json.load(open(KEY))


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    shutil.copytree(SRC, os.path.join(w, 'bundle'))
    return w


def grade(w, pattern=V3, wa=WA5):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle'), pattern, wa, '--blocked', BL, '--sam', SAMZ, '--prev', PREV, '--json', j],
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
jobs, POOL = [], concurrent.futures.ThreadPoolExecutor(3)


def run(*a, **kw):
    jobs.append(POOL.submit(one, *a, **kw))


def one(name, expected, alter=None, **kw):
    w = fresh(name.replace(' ', '_').replace(',', ''))
    if alter: alter(w)
    f = grade(w, **kw)
    aim = [] if expected is None else [x.strip() for x in expected.split('/')]
    shutil.rmtree(w)
    return ({'test': name, 'expected': expected, 'failures': f, 'caught': (not f) if expected is None else any(a in f for a in aim)})


def rep_edit(w, name, fn):
    p = os.path.join(w, 'bundle', 'report', name)
    t = open(p, encoding='utf-8').read(); t2 = fn(t)
    if t2 == t:
        raise RuntimeError(f'the alteration changed nothing in {name}')
    open(p, 'w', encoding='utf-8').write(t2)


def gap_text(w, fn):
    def f(g):
        x = next(x for x in g if x['required_item'].startswith('Most state, county and city records'))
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
run('a pin names the v4 folder', 'R_PINS_FOLDERS', lambda w: man_edit(w, lambda m: m['pins'][0].__setitem__('bundle', m['pins'][0]['bundle'].replace('-v5', '-v4'))))
run('graded beside Washington v7, not v8', 'R_PINS_SEALS', wa=WA4)
run('graded beside the slices one edition back', 'R_HIST_LAYER', pattern=V2)
run('manifest pins Washington v7 instead of v8', 'R_WA_EDITION', lambda w: man_edit(w, lambda m: next(x for x in m['pins'] if x['jurisdiction'] == 'WA').update(
    {'bundle': 'wa-housing-2026-12-v7', 'seal': hashlib.sha256(open(os.path.join(WA4, 'SHA256SUMS'), 'rb').read()).hexdigest()})))
run('HUD exclusions in the members +1', 'R_SUM_T25 / R_SAM_IN / R_CHECK_T25 / R_CARRY_V08', lambda w: man_edit(w, lambda m: tot(m, 'U10')['value'].__setitem__(1, tot(m, 'U10')['value'][1] + 1)))
run('exclusions with no state: country dropped', 'R_SAM_BLANK_COUNTRY', lambda w: man_edit(w, lambda m: tot(m, 'U10')['no_state_by_country'].pop('CAN')))
run('443 records outside: Guam changed', 'R_FJC_OUT', lambda w: man_edit(w, lambda m: tot(m, 'U11')['outside_by_district_state'].__setitem__('GU', 12)))
run('443 distinct dockets changed', 'R_FJC_DOCKETS', lambda w: man_edit(w, lambda m: tot(m, 'U11').__setitem__('distinct_dockets_national', 31211)))
run('gap naming exclusions outside the members dropped', 'R_GAP_V06_1', lambda w: gaps_edit(w, lambda g: g.remove(next(x for x in g if 'HUD exclusions outside' in x['required_item']))))
run('an excluded individual named in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f"- Also excluded: {ind['First']} {ind['Last']}."))
run('a SAM Number in the synopsis', 'R_NO_PEOPLE', lambda w: syn_add(w, f'- Record {sno}.'))
# what national key v0.7 added
run('the state, county and city records gap put back to the third roll-up wording', 'R_GAP_V07_1 / R_NOT_SAID_V07 / R_COUNTY_HELD_V07', lambda w: gap_text(w, lambda t: OLD_GAP))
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
# what national key v0.9 added
run('a line counts participant ID 0 as an agent', 'R_NO_ID_0_V09', lambda w: syn_add(w, '- The agent with participant ID 0 manages 72 properties.'))
run('graded beside the uncorrected fourth-version slices', 'R_NO_ID_0_V09', pattern='/tmp/hnat/b5/{st}/bundle')
# what national key v0.8 added
A8 = K['rollup']['admin_only_not_in_the_rollup_v0_8']
names_gap = lambda g, start: next(x for x in g if x['required_item'].startswith(start))
run('owner-side pairs +1', 'R_SUM_T46 / R_MEMBERS_T46_T47', lambda w: man_edit(w, lambda m: tot(m, 'U12')['value'].__setitem__(0, tot(m, 'U12')['value'][0] + 1)))
run('agent-side pairs -1', 'R_SUM_T46 / R_MEMBERS_T46_T47', lambda w: man_edit(w, lambda m: tot(m, 'U12')['value'].__setitem__(1, tot(m, 'U12')['value'][1] - 1)))
run('pairs outside the members: Guam given one', 'R_T46_OUT', lambda w: man_edit(w, lambda m: tot(m, 'U12')['outside_members_on_the_national_file_owner_side_agent_side'].__setitem__('GU', [1, 0])))
run('excluded individuals named -1', 'R_SUM_T47 / R_MEMBERS_T46_T47 / R_CHECK_T47', lambda w: man_edit(w, lambda m: tot(m, 'U13')['value'].__setitem__(1, tot(m, 'U13')['value'][1] - 1)))
run('one moved from named to held back', 'R_SUM_T47 / R_MEMBERS_T46_T47', lambda w: man_edit(w, lambda m: (tot(m, 'U13')['value'].__setitem__(1, tot(m, 'U13')['value'][1] - 1),
                                                                                                      tot(m, 'U13')['value'].__setitem__(2, tot(m, 'U13')['value'][2] + 1))))
run('excluded individuals national +1', 'R_IND_NATIONAL / R_CHECK_T47', lambda w: man_edit(w, lambda m: tot(m, 'U13')['value'].__setitem__(0, tot(m, 'U13')['value'][0] + 1)))
run('excluded individuals outside: a territory dropped', 'R_IND_NATIONAL', lambda w: man_edit(w, lambda m: tot(m, 'U13')['outside_by_sam_state'].pop('GU')))
run('excluded individuals with no state changed', 'R_IND_NATIONAL / R_CHECK_T47', lambda w: man_edit(w, lambda m: tot(m, 'U13')['value'].__setitem__(4, 5)))
run('firm rows with notes carried changed', 'R_SUM_T47 / R_MEMBERS_T46_T47', lambda w: man_edit(w, lambda m: tot(m, 'U13').__setitem__('hud_excluded_firm_rows_whose_notes_the_members_carry', 506)))
run('gap on local names dropped', 'R_GAP_V08_1', lambda w: gaps_edit(w, lambda g: g.remove(names_gap(g, 'Held for one county and one city only'))))
run('gap on board members and officers dropped', 'R_GAP_V08_2', lambda w: gaps_edit(w, lambda g: g.remove(names_gap(g, 'Held for no state: board members'))))
run('gap on matching people dropped', 'R_GAP_V08_3', lambda w: gaps_edit(w, lambda g: g.remove(names_gap(g, 'No person is matched across files'))))
run('the limitation line removed from the synopsis', 'R_SYN_V08', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('no party is called a person on the rule alone', 'the rules sort names')))
run('never named removed from the synopsis', 'R_SYN_V08', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('are never named; they are counts only', 'are counts only')))
run('the section heading removed', 'R_SYN_V08', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('## People the records name', '## More counts')))
run('the earlier line put back', 'R_OLD_LINE_GONE_V08', lambda w: syn_add(w, '- Each slice counts its own and names only firms; people are counted, never named.'))
def docs_drop_rule(w):
    p = os.path.join(w, 'bundle', 'data', 'documents.json')
    kept = [d for d in json.load(open(p)) if d.get('doc_type') != 'decision_record']   # read whole before the file is opened for writing
    open(p, 'w').write(json.dumps(kept, ensure_ascii=False, indent=1) + '\n')


run('the rule document dropped from the documents', 'R_RULEDOC', docs_drop_rule)
run('the admin-only count of named court defendants printed', 'R_NO_T48', lambda w: syn_add(w, f"- The admin editions name {A8['T48']['T48_named']} first-listed defendants."))
run('the admin-only count of counted court defendants printed', 'R_NO_T48', lambda w: syn_add(w, f"- {A8['T48']['T48_counted']:,} first-listed defendants are counted."))
run('a total carrying the court defendants added', 'R_NO_T48 / R_CARRY_V08', lambda w: man_edit(w, lambda m: m['totals'].append(
    {'id': 'U20', 'what': 'First-listed defendants named in the members', 'value': 1, 'count_unit': 'court records', 'rule': 'sum of T48', 'doc_ids': []})))
run('an earlier total changed: territories properties', 'R_CARRY_V08 / R_MF_PROPS_OUT / R_CHECK_T01', lambda w: man_edit(w, lambda m: tot(m, 'U02')['outside_by_state_code'].__setitem__('GU', 99)))
run('an earlier total reworded', 'R_CARRY_V08', lambda w: man_edit(w, lambda m: tot(m, 'U09').__setitem__('rule', tot(m, 'U09')['rule'] + ' (reworded)')))
# what national key v0.10 added
run('one city record count +1', 'R_CITY_U14', lambda w: man_edit(w, lambda m: tot(m, 'U14')['by_city']['Chicago'].__setitem__('city_records', tot(m, 'U14')['by_city']['Chicago']['city_records'] + 1)))
run('an unknown violation count written as 0', 'R_CITY_U14', lambda w: man_edit(w, lambda m: tot(m, 'U14')['by_city']['Cincinnati'].__setitem__('rows_the_city_calls_a_violation', 0)))
run('Los Angeles, which cannot be checked, written as 0', 'R_CITY_U14', lambda w: man_edit(w, lambda m: tot(m, 'U14')['by_city']['Los Angeles'].__setitem__('with_a_city_record', 0)))
run('a public housing city dropped', 'R_CITY_U15', lambda w: man_edit(w, lambda m: tot(m, 'U15')['by_city'].pop('Austin')))
run('open violations added up over cities', 'R_CITY_NOT_ADDED', lambda w: syn_add(w, f"- {sum(x.get('still_open', 0) for x in K['rollup']['city_code_v0_10']['U14']['by_city'].values()):,} violations are still open."))
run('the sixteen-cities gap dropped', 'R_CITY_GAPS', lambda w: gaps_edit(w, lambda g: g.remove(names_gap(g, 'City code records at HUD addresses are held for sixteen'))))
run('the city label removed from the synopsis', 'R_CITY_SYN', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('address and map location match, not an official ID', 'official match')))
run('a city line taken out of the synopsis', 'R_CITY_SYN', lambda w: rep_edit(w, '00-synopsis.md', lambda t: '\n'.join(l for l in t.split('\n') if not l.startswith('- Boston:'))))
run('the line that says every other member is national files only', 'R_CITY_NOT_SAID', lambda w: syn_add(w, '- the other 51 are built from national files only.'))
run('the largest-cities phrase put back', 'R_CITY_NOT_SAID', lambda w: syn_add(w, '- Seven members add their largest cities.'))
run('an untied address read as clean', 'R_CITY_WORDS', lambda w: syn_add(w, '- The other addresses are clean.'))
# what national key v0.11 added
run('Indianapolis, which cannot be checked, written as 0', 'R_CITY_U14', lambda w: man_edit(w, lambda m: tot(m, 'U14')['by_city']['Indianapolis'].__setitem__('with_a_city_record', 0)))
run('Columbus open cases called open violations', 'R_CITY_U14', lambda w: man_edit(w, lambda m: tot(m, 'U14')['by_city']['Columbus'].__setitem__('still_open', tot(m, 'U14')['by_city']['Columbus'].pop('cases_still_open'))))
run('an earlier city changed', 'R_CARRY_V08', lambda w: man_edit(w, lambda m: tot(m, 'U15')['by_city']['Boston'].__setitem__('city_records', 8)))
run('Louisville without its 30 days', 'R_CITY_LIMITS', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace("holds only the last 30 days", 'is short')))
run('St. Louis without its 90 days', 'R_CITY_LIMITS', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace("holds only the past 90 days", 'is short')))
run('Cleveland without its elevators', 'R_CITY_LIMITS', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('935 of the records are about elevators', 'the records vary')))
run('Detroit without its dismissed tickets', 'R_CITY_LIMITS', lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace('dismissed ones are not counted', 'see the member')))
run('the sixth roll-up wording put back', 'R_CITY_NOT_SAID', lambda w: syn_add(w, '- City code records are held for nine cities only.'))
# what national key v0.12 added
def moved(w):   # one property moved from one member to another: the sum stays right
    def f(m):
        x = tot(m, 'U17')['by_member']; x['OH'][0] -= 1; x['WA'][0] += 1
    man_edit(w, f)


bump = lambda u, i: (lambda w: man_edit(w, lambda m: tot(m, u)['value'].__setitem__(i, tot(m, u)['value'][i] + 1)))
swap_syn = lambda a, b: (lambda w: rep_edit(w, '00-synopsis.md', lambda t: t.replace(a, b)))
run('properties held +1', 'R_HIST_U16', bump('U16', 0))
run('two in a row put back to the count the first recount gave', 'R_HIST_U17', bump('U17', 0))
run('one two-in-a-row property moved to another state', 'R_HIST_U17_MEMBERS', moved)
run('the 30 or less count +1', 'R_HIST_U18', bump('U18', 1))
run('the letter c count +1', 'R_HIST_U19', bump('U19', 0))
run("the territory's two-in-a-row property dropped", 'R_HIST_U17_OUT', lambda w: man_edit(w, lambda m: tot(m, 'U17')['outside_members'].pop('VI')))
run('members listed by count', 'R_HIST_U18_ADDS', lambda w: rep_edit(w, '../manifest.json', lambda t: (lambda m: (tot(m, 'U18').__setitem__('by_member', dict(sorted(tot(m, 'U18')['by_member'].items(), key=lambda x: -x[1][0]))), json.dumps(m, ensure_ascii=False, indent=1))[1])(json.loads(t))))
run('a member dropped from a line', 'R_HIST_U19_ADDS', lambda w: man_edit(w, lambda m: tot(m, 'U19')['by_member'].pop('WY')))
run('the synopsis count changed', 'R_HIST_SYN', swap_syn('Two latest scores both under 60: 188', 'Two latest scores both under 60: 190'))
run('may be referred written as shall', 'R_HIST_SAYS', swap_syn('may be referred', 'shall be referred'))
run('the line that referrals are not in the file taken out', 'R_HIST_SAYS', swap_syn('The file does not say whether HUD referred any property, and some', 'Some'))
run('unmarked scores read as no hazard', 'R_HIST_SAYS', swap_syn('so whether more had one is not known; ', ''))
run('a trend claimed', 'R_HIST_NO_TREND', swap_syn('Public housing is not in it.', 'Public housing is not in it. Scores have worsened.'))
run('the April line without its date', 'R_HIST_APRIL_DATED', swap_syn(" on HUD's file of April 8, 2026", ''))
tests = [j.result() for j in jobs]
res = {'rollup_seal': hashlib.sha256(open(os.path.join(SRC, 'SHA256SUMS'), 'rb').read()).hexdigest(), 'key': f"v{K['key_version']}", 'tests': tests,
       'caught': f"{sum(t['caught'] for t in tests)} of {len(tests)} (the first is the unaltered copy, which must pass)"}
open(OUT, 'w').write(json.dumps(res, indent=1) + '\n')
print(res['caught']); [print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t['failures']) for t in tests]
