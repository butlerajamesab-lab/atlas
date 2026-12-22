#!/usr/bin/env python3
"""Altered copies of key v0.4. Each changes one thing it added; the oversight checker and/or the oversight second count must object.

Run: <python with duckdb> -I tamper_us_epa_water_key_oversight_v1.py <this folder> <CSV dir> <pinned documents dir> <WA key v0.6.json> <new empty work dir> <results.json> [workers]
"""
import concurrent.futures, hashlib, json, os, shutil, subprocess, sys

HERE, CSVS, DOCS, WAK, WORK, OUT = sys.argv[1:7]
W = int(sys.argv[7]) if len(sys.argv) > 7 else 3
KEY = 'US_EPA_WATER_KEY_v0.4.json'
os.makedirs(WORK, exist_ok=False)


def at(k, path):
    for a in path[:-1]:
        k = k[a]
    return k, path[-1]


def add(*path, by=1):
    def f(k, w):
        d, a = at(k, path); d[a] += by
    return f


def put(value, *path):
    def f(k, w):
        d, a = at(k, path); d[a] = value
    return f


E = lambda j, *p: ('jurisdictions', j, 'expected', *p)


def move(j, *path):                    # one permit moved from the two-year window into the one-year window
    def f(k, w):
        d, a = at(k, E(j, *path)); d[a]['visited_in_last_year'] += 1
    return f


def merge_expired(k, w):               # majors marked Expired added to the majors in force
    v = at(k, E('WI', 'visits', 'x'))[0]
    for a in v['majors']:
        v['majors'][a] += v['majors_marked_expired'][a]; v['majors_marked_expired'][a] = 0


def neither(k, w):                     # permits with an undated action taken out of the neither group
    t = at(k, E('GA', 'after_the_end_date', 'continued'))[0]['continued']; m = t['with_neither_but_an_action_without_a_date']
    assert m; t['with_neither'] -= m; t['with_neither_but_an_action_without_a_date'] = 0; t['with_a_formal_action_since_end_date'] += m


def calendar(k, w):                    # the nation's survey windows read as a calendar quarter
    s = k['national']['oversight']['sanitary_surveys']; s['all_active_systems']['CWS']['in_three_years'] = s['community_if_the_quarter_were_read_as_a_calendar_quarter'][0]


def listed(name, change):
    def f(k, w):
        n = f'US_EPA_WATER_annex_{name}_v0.4.tsv'; p = os.path.join(w, n); r = open(p).read().splitlines(True); change(r); open(p, 'w').writelines(r)
        k['annexes'][n] = {'sha256': hashlib.sha256(open(p, 'rb').read()).hexdigest(), 'rows': len(r) - 1}
    return f


def cell(i, c, v):
    def f(r):
        x = r[i].rstrip('\n').split('\t'); assert x[c] != v; x[c] = v; r[i] = '\t'.join(x) + '\n'
    return f


T = [('Ohio: one more major visited in the last year', move('OH', 'visits', 'majors')), ('Wisconsin: majors marked Expired folded into the majors in force', merge_expired),
     ('Georgia: permits with an undated action counted as acted on since the end date', neither), ('Texas: the rows of one penalty added twice', add(*E('TX', 'formal_actions', 'state_local_penalties_each_action_once'), by=1000.0)),
     ('Idaho: a federal amount moved to the state side', add(*E('ID', 'formal_actions', 'federal_penalties_each_action_once'), by=-500.0)), ('nation: fiscal quarter read as a calendar quarter', calendar),
     ('Vermont: a community system without a survey in five years left out', add(*E('VT', 'sanitary_surveys', 'own_program', 'CWS', 'in_five_years'))), ('Virgin Islands: none recorded turned into an old survey', lambda k, w: at(k, E('VI', 'sanitary_surveys', 'own_program', 'CWS'))[0]['CWS'].update(none_recorded=28, latest_is_older_than_five_years=48)),
     ('Montana: surveys dated after the quarter not disclosed', put(0, *E('MT', 'sanitary_surveys', 'own_program', 'systems_whose_latest_survey_is_dated_after_the_quarter'))),
     ('Pennsylvania: visits without a usable date set to zero', put(0, *E('PA', 'visits', 'visits_without_a_usable_date'))), ('Nebraska: latest visit moved', put('2026-12-19', *E('NE', 'visits', 'latest_visit'))),
     ('Maine: industrial user visits left out of the comparison figure', add(*E('ME', 'visits', 'distinct_visits_with_industrial_user_visits'), by=-1)), ('Alaska: a visit moved from the state to EPA', lambda k, w: at(k, E('AK', 'visits', 'by_lead'))[0]['by_lead'].update(E=at(k, E('AK', 'visits', 'by_lead'))[0]['by_lead']['E'] + 1, S=at(k, E('AK', 'visits', 'by_lead'))[0]['by_lead']['S'] - 1)),
     ('Kansas: Expired permits visited since their end date', add(*E('KS', 'after_the_end_date', 'marked_expired', 'visited_since_end_date'))), ('Utah: one action type dropped', lambda k, w: at(k, E('UT', 'formal_actions', 'actions_naming_each_type'))[0]['actions_naming_each_type'].popitem()),
     ('Washington: neither group changed', add(*E('WA', 'after_the_end_date', 'continued', 'with_neither'))), ('Oregon: an old v0.2 figure changed', add(*E('OR', 'permits', 'continued'))),
     ("Oregon: EPA's note reworded", put(['ICIS-NPDES (national program system) data for Oregon is not accurate according to state databases'], 'jurisdictions', 'OR', 'epa_known_data_problems', 'quotes')), ("Minnesota: EPA's note dropped", put({'entry': 'no entry', 'quotes': [], 'about': None}, 'jurisdictions', 'MN', 'epa_known_data_problems')),
     ('New Mexico: the yearly rule for state programs applied where EPA issues the permits', put('state-issued permits', 'jurisdictions', 'NM', 'yearly_visit_rule_applies_to')), ('Wyoming: survey limits for states applied where EPA runs the program', put(True, 'jurisdictions', 'WY', 'survey_interval_rule_applies')),
     ('list of major permits: one latest visit changed', listed('major_permit_visits', cell(700, 4, '2026-01-02'))), ('list of major permits: one row left out', listed('major_permit_visits', lambda r: r.pop(900))),
     ('list of actions: a penalty changed', listed('formal_actions_after_end_date', cell(40, 8, '123456'))), ('list of community systems: a blank date filled in', listed('community_systems_without_a_survey_in_five_years', lambda r: cell(next(i for i, x in enumerate(r) if x.endswith('\t\n')), 3, '2015-05-05')(r))),
     ('list of surveys at open violations: yes turned to no', listed('surveys_at_systems_with_an_unaddressed_violation', lambda r: cell(next(i for i, x in enumerate(r) if x.endswith('\tyes\n')), 5, 'no')(r))),
     ('nation: actions in more than one place left out', put([], 'national', 'oversight', 'actions_shown_in_more_than_one_place')), ('a trap from v0.2 dropped', lambda k, w: k['traps_must_not_appear'].pop(2))]


def run(i, name, fn):
    w = os.path.join(WORK, f'{i:02d}'); os.makedirs(w)
    for f in os.listdir(HERE):
        if f.startswith('US_EPA_WATER_annex') or f == KEY:
            shutil.copy(os.path.join(HERE, f), w)
    k = json.load(open(os.path.join(w, KEY)))
    if fn:
        before = json.dumps(k, sort_keys=True); fn(k, w); assert json.dumps(k, sort_keys=True) != before, name
    json.dump(k, open(os.path.join(w, KEY), 'w'))
    a = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'check_us_epa_water_key_oversight_v1.py'), os.path.join(w, KEY), os.path.join(HERE, 'US_EPA_WATER_KEY_v0.2.json'), w, DOCS, WAK], capture_output=True, text=True)
    b = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'epa_water_us_oversight_second_count_v1.py'), CSVS, '2026-12-20', os.path.join(w, KEY), w], capture_output=True, text=True)
    for r in (a, b):
        assert r.returncode in (0, 1) and not r.stderr.strip(), (name, r.stderr[-400:])
    return {'n': i, 'change': name, 'checker': a.returncode == 1, 'second_count': b.returncode == 1, 'said': [x[:170] for x in (a.stdout + b.stdout).splitlines() if x.startswith(('NOT MET', 'DIFFERENT'))][:2]}


with concurrent.futures.ThreadPoolExecutor(W) as ex:
    res = list(ex.map(lambda t: run(*t), [(0, 'unaltered', None)] + [(i, *t) for i, t in enumerate(T, 1)]))
for r in res:
    print(r['n'], r['change'], '| checker', 'objects' if r['checker'] else '-', '| second count', 'objects' if r['second_count'] else '-')
clean = not (res[0]['checker'] or res[0]['second_count']); got = sum(r['checker'] or r['second_count'] for r in res[1:])
print(f'unaltered key passes: {clean}; {got} of {len(T)} altered copies caught')
json.dump({'unaltered_passes': clean, 'caught': got, 'altered_copies': len(T), 'results': res}, open(OUT, 'w'), indent=1)
sys.exit(0 if clean and got == len(T) else 1)
