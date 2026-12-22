#!/usr/bin/env python3
"""Altered copies of the every-state key. Each changes one thing; the checker and/or the second count must object.

Run: <python with duckdb> -I tamper_us_epa_water_key_v1.py <this folder> <CSV dir> <pinned documents dir> <WA key.json> <work dir> <results.json> [workers]
"""
import concurrent.futures, hashlib, json, os, shutil, subprocess, sys

HERE, CSVS, DOCS, WAK, WORK, OUT = sys.argv[1:7]
N = int(sys.argv[7]) if len(sys.argv) > 7 else 3
KEY = 'US_EPA_WATER_KEY_v0.1.json'
ANX = 'US_EPA_WATER_annex_{}_v0.1.tsv'.format


def P(j): return lambda k: k['jurisdictions'][j]['expected']


def wi_merge(k):      # Expired folded into Continued, every sum kept right
    p = P('WI')(k)['permits']; e = p['marked_expired']; m = e['permits']
    p['by_status']['ADC'] += m; p['by_status'].pop('EXP'); p['in_force'] += m; p['continued'] += m
    for b, v in e['by_years_past_end_date'].items(): p['continued_by_years_past_end_date'][b] += v; e['by_years_past_end_date'][b] = 0
    for b, v in e['by_issuer_code'].items(): p['continued_by_issuer_code'][b] = p['continued_by_issuer_code'].get(b, 0) + v
    e['permits'] = 0; e['by_issuer_code'] = {}
    k['national']['permits']['continued'] += m; k['national']['permits']['in_force'] += m; k['national']['permits']['marked_expired']['permits'] -= m


def shift(k):         # one permit moved between two year groups, sums unchanged
    b = P('OH')(k)['permits']['continued_by_years_past_end_date']; b['over_10'] += 1; b['under_1'] -= 1


def tie(k):           # an ID-number tie called a tribe-code tie
    t = P('OR')(k)['epa_tied']; t['by_basis'] = {'tribe code': t['systems']}; t['active_by_basis'] = {'tribe code': t['active']}


def dates(k):         # orders dated after a violation began moved to the earlier group
    o = P('LA')(k)['own_program']['federal_orders']
    o['pairs_dated_before_every_listed_violation_began'] += o['pairs_dated_on_or_after_the_first_listed_violation_began']; o['pairs_dated_on_or_after_the_first_listed_violation_began'] = 0


def annex_drop(k, w):
    p = os.path.join(w, ANX('violations')); r = open(p).read().splitlines(True); r.pop(100); open(p, 'w').writelines(r)
    k['annexes'][ANX('violations')] = {'sha256': hashlib.sha256(open(p, 'rb').read()).hexdigest(), 'rows': len(r) - 1}


def annex_date(k, w):
    p = os.path.join(w, ANX('orders')); r = open(p).read().splitlines(True); f = r[5].split('\t'); f[4] = '1999-01-01'; r[5] = '\t'.join(f); open(p, 'w').writelines(r)
    k['annexes'][ANX('orders')]['sha256'] = hashlib.sha256(open(p, 'rb').read()).hexdigest()


def setv(*path):
    *a, last, v = path
    def f(k):
        for x in a: k = k[x]
        k[last] = v
    return f


def add(j, *path):
    def f(k):
        x = P(j)(k)
        for y in path[:-1]: x = x[y]
        x[path[-1]] += 1
    return f


T = [('Wisconsin: Expired permits folded into Continued', wi_merge), ('Ohio: one permit moved to the over-ten-years group', shift), ('Oregon: ID-number ties called tribe-code ties', tie),
     ('Louisiana: later orders moved to the earlier group', dates), ('Texas: one more Unaddressed system', add('TX', 'own_program', 'unaddressed', 'systems')),
     ('Montana: one more violation at the tied systems', add('MT', 'epa_tied', 'unaddressed', 'violations')), ('Georgia: a permit counted under another issuer', lambda k: P('GA')(k)['permits'].update(continued_by_issuer_code={'ST6': 288, 'EP6': 1})),
     ('Iowa: earliest Continued end date moved', lambda k: P('IA')(k)['permits']['earliest_end_dates'][0].update(end_date='1990-01-01')), ('Utah: population estimate changed', add('UT', 'own_program', 'active_population_estimates_summed')),
     ("Colorado: EPA's report figure changed", setv('jurisdictions', 'CO', 'epa_report_2025_10_01', 'state_issued', [353, 223])), ('Pennsylvania: the flag that the file differs from the report is dropped', setv('jurisdictions', 'PA', 'state_issued_records_differ_from_epa_report', False)),
     ('Wyoming: drinking water said to be run by the state', setv('jurisdictions', 'WY', 'drinking_water_run_by', 'the state')), ('New Mexico: said to have an authorized permit program', setv('jurisdictions', 'NM', 'state_permit_program_authorized', True)),
     ('a law quote reworded', lambda k: k['quotes'][3].update(text=k['quotes'][3]['text'].replace('may continue', 'shall continue'))), ('Washington: one more tied system than its own key', add('WA', 'epa_tied', 'systems')),
     ('a violation left out of the list, list re-fingerprinted', annex_drop), ("an order's date changed in the list, list re-fingerprinted", annex_date),
     ('the EPA-run systems not placed are left out', lambda k: k['national'].update(epa_run_not_placed=[]))]


def run(i, name, fn):
    w = os.path.join(WORK, f'{i:02d}'); shutil.rmtree(w, ignore_errors=True); os.makedirs(w)
    for f in os.listdir(HERE):
        if f.startswith('US_EPA') or f.endswith('.txt'): shutil.copy(os.path.join(HERE, f), w)
    k = json.load(open(os.path.join(w, KEY)))
    if fn:
        before = json.dumps(k, sort_keys=True); fn(k, w) if fn.__code__.co_argcount == 2 else fn(k); assert json.dumps(k, sort_keys=True) != before, name
    json.dump(k, open(os.path.join(w, KEY), 'w'))
    a = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'check_us_epa_water_key_v1.py'), os.path.join(w, KEY), w, DOCS, WAK, os.path.join(w, 'pinned_documents_sha256.txt')], capture_output=True, text=True)
    b = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'epa_water_us_second_count_v1.py'), CSVS, '2026-12-20', os.path.join(w, KEY), w], capture_output=True, text=True)
    for r in (a, b):
        assert r.returncode in (0, 1) and not r.stderr.strip(), (name, r.stderr[-400:])
    shutil.rmtree(w)
    return {'n': i, 'change': name, 'checker': a.returncode == 1, 'second_count': b.returncode == 1, 'said': [x[:170] for x in (a.stdout + b.stdout).splitlines() if x.startswith(('NOT MET', 'DIFFERENT'))][:2]}


with concurrent.futures.ThreadPoolExecutor(N) as ex:
    res = list(ex.map(lambda t: run(*t), [(0, 'unaltered', None)] + [(i, *t) for i, t in enumerate(T, 1)]))
for r in res:
    print(r['n'], r['change'], '| checker', 'objects' if r['checker'] else '-', '| second count', 'objects' if r['second_count'] else '-')
clean = not (res[0]['checker'] or res[0]['second_count']); got = sum(r['checker'] or r['second_count'] for r in res[1:])
print(f'unaltered key passes: {clean}; {got} of {len(T)} altered copies caught')
json.dump({'unaltered_passes': clean, 'caught': got, 'altered_copies': len(T), 'results': res}, open(OUT, 'w'), indent=1)
sys.exit(0 if clean and got == len(T) else 1)
