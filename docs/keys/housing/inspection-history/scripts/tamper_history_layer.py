#!/usr/bin/env python3
"""Altered copies for the inspection history layer: each one breaks one line of the key in a copy of a graded packet, reseals it, and the named item of grade_history_layer.py must fail
(the last group alters something outside the layer, which split_history_layer.py must refuse).
Usage: python3 -I tamper_history_layer.py <STATE> <graded folder> <reference.json> <edition before> <key the split reads> <scratch folder> <out.json> [part/of]"""
import json, hashlib, os, re, shutil, subprocess, sys
ST, F, REF, BEFORE, KEY, W, OUT = sys.argv[1:8]; PART, OF = map(int, (sys.argv[8:] or ['1/1'])[0].split('/'))
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(F, 'bundle'); V = next(x for x in os.listdir(F) if x.endswith('-public.html')).split('-DRAFT-')[1].split('-')[0]
P = lambda b, n: os.path.join(b, n if n == 'manifest.json' else f'data/{n}.json'); H = 'hud_mf_inspection_history'
def jfile(name, change):
    def go(b):
        d = json.load(open(P(b, name))); change(d); json.dump(d, open(P(b, name), 'w'), ensure_ascii=False)
    return go
def rec(pick, change): return jfile('records', lambda d: change(next(r for r in d if r['stream'] == H and pick(r['fields'])), d))
def swap(edition, a, b_):
    def go(b):
        p = os.path.join(os.path.dirname(b), edition + '.html'); s = open(p).read(); assert a in s, a; open(p, 'w').write(s.replace(a, b_))
    return go
def rep(name, a, b_, every=False):
    def go(b):
        n = 0
        for f in sorted(os.listdir(b + '/report')) if every else [name]:
            p = f'{b}/report/{f}'; s = open(p).read(); n += s.count(a); open(p, 'w').write(s.replace(a, b_))
        assert n, a
    return go
def fnd(tag, change): return jfile('findings', lambda d: change(next(f for f in d if f['definition_id'].endswith(tag))))
def tot(i, change): return jfile('manifest.json', lambda m: change(next(t for t in m['totals'] if t['id'] == i)))
TWO, LOW, LTH = 'two_successive_scores_under_60', 'latest_december_score_30_or_less', 'life_threatening_letter_on_two_or_more_inspections'
ins = lambda f: f['inspections']; yes = lambda f: True; three = lambda f: len([x for x in ins(f) if x['HUD_PUBLISHED_POINTS']]) == 3
def setx(i, k, v): return lambda r, d: r['fields']['inspections'][i].__setitem__(k, v)
CELL = "HUD's published scores for up to three inspections"
def cell(change): return jfile('cross_vector', lambda d: change(next(c for r in d if r.get('view') == 'property' for c in r['cells'] if c['field'].startswith(CELL) and c['value'])))
def gapout(words): return jfile('gaps', lambda d: d.remove(next(g for g in d if words in g['required_item'])))
T_ = [
 ('the key swapped', 'H01', jfile('manifest.json', lambda m: m['inspection_history_layer'].update(answer_key='other v0.1'))),
 ('a property left out', 'H02', rec(yes, lambda r, d: d.remove(r))),
 ('a property listed twice', 'H03', rec(yes, lambda r, d: d.append({**r, 'record_id': 'f' * 64}))),
 ('a score changed by one point', 'H03', rec(three, lambda r, d: setx(0, 'HUD_PUBLISHED_POINTS', str(int(re.match(r'\d+', ins(r['fields'])[0]['HUD_PUBLISHED_POINTS'])[0]) - 1))(r, d))),
 ('a letter c dropped', 'H03', rec(lambda f: any('c' in x['HUD_PUBLISHED_POINTS'] for x in ins(f)), lambda r, d: [x.update(HUD_PUBLISHED_POINTS=x['HUD_PUBLISHED_POINTS'].replace('c', '')) for x in ins(r['fields'])])),
 ('a date moved by a year', 'H03', rec(three, setx(0, 'RELEASE_DATE', '2027-01-01'))),
 ('the inspections turned oldest first', 'H04', rec(three, lambda r, d: r['fields']['inspections'].reverse())),
 ('an address field carried', 'H05', rec(yes, lambda r, d: r['fields'].update(ADDRESS='x'))),
 ('the property count one too high', 'H06', tot('T101', lambda t: t.update(value=t['value'] + 1))),
 ('three-score count one too high', 'H06', tot('T102', lambda t: t['value'].__setitem__(2, t['value'][2] + 1))),
 ('two in a row one too high', 'H06', tot('T103', lambda t: t.update(value=t['value'] + 1))),
 ('30 or less one too low', 'H06', tot('T104', lambda t: t['value'].__setitem__(1, t['value'][1] - 1))),
 ('letter c one too high', 'H06', tot('T105', lambda t: t['value'].__setitem__(0, t['value'][0] + 1))),
 ('not listed in December one too high', 'H06', tot('T106', lambda t: t['value'].__setitem__(1, t['value'][1] + 1))),
 ('a finding taken out', 'H07', jfile('findings', lambda d: d.remove(next(f for f in d if f['definition_id'].endswith(LTH))))),
 ('a finding one too high', 'H07', fnd(LTH, lambda f: f.update(count=f['count'] + 1))),
 ('a finding without one of its records', 'H07', fnd(LTH, lambda f: f['record_ids'].pop())),
 ('a grid box without its records', 'H08', cell(lambda c: c.update(record_ids=[]))),
 ('a grid box with a date dropped', 'H08', cell(lambda c: c.update(value=re.sub(r' \(\d{4}-\d\d-\d\d\)', '', c['value'], count=1)))),
 ("the notice's words changed", 'H09', jfile('quotes', lambda d: next(q for q in d if 'life threatening' in q['quote_text']).update(quote_text='LT is a minor matter.'))),
 ('the referral gap left out', 'H10', gapout('Whether HUD referred any property on its December 1, 2026')),
 ('the public housing gap left out', 'H10', gapout('older than the last three')),
 ('may be referred taken out of the reports', 'H11', rep(None, 'may be referred', 'was referred', True)),
 ('a trend claimed', 'H12', fnd(LTH, lambda f: f['not_shown'].append('Scores have worsened since.'))),
 ('no letter read as clean', 'H12', fnd(LTH, lambda f: f['not_shown'].append('A score with no letter is clean.'))),
 ('the property count gone from the synopsis', 'H13', rep('00-synopsis.md', 'up to three inspections for each of ', 'inspections of ')),
 ('the April line without its date', 'H13', rep('00-synopsis.md', 'dated April 8, 2026 hold one inspection per property', 'hold one inspection per property')),
 ('the cover line changed on the public pages', 'H14', swap('public', 'up to three inspections for each of', 'inspections for')),
 ('a property dropped from the admin table', 'H14', lambda b: (lambda p: (lambda s: open(p, 'w').write(re.sub(rf"(data-finding='export\.housing\.{LTH}'[^>]*>.*?)<tr><td>80\d{{7}}</td>.*?</tr>", r'\1', s, count=1, flags=re.S)))(open(p).read()))(os.path.dirname(b) + '/admin.html'))]
SPLIT = [
 ('an earlier total changed', jfile('manifest.json', lambda m: next(t for t in m['totals'] if t['id'] == 'T01').update(value=1))),
 ('an earlier record changed', jfile('records', lambda d: next(r for r in d if r['stream'] == 'hud_mf_property')['fields'].update(property_name_text='x'))),
 ('an earlier finding dropped', jfile('findings', lambda d: d.remove(next(f for f in d if not f['definition_id'].endswith((TWO, LOW, LTH)))))),
 ('an earlier report line dropped', lambda b: (lambda p: (lambda L: open(p, 'w').write('\n'.join(l for i, l in enumerate(L) if i != next(j for j, x in enumerate(L) if j > 20 and x.startswith('- ')))))(open(p).read().split('\n')))(b + '/report/01-record.md'))]
def fresh(d):
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.copytree(B, d + '/bundle', copy_function=os.link); [shutil.copy(B + '.zip', d + '/bundle.zip')] if os.path.exists(B + '.zip') else 0
    for r, _, fs in os.walk(d + '/bundle'):   # hard links are broken before any write
        for f in fs:
            if f in ('records.json', 'findings.json', 'gaps.json', 'cross_vector.json', 'quotes.json', 'manifest.json', 'SHA256SUMS') or f.endswith('.md'): p = os.path.join(r, f); q = p + '.x'; shutil.copy(p, q); os.replace(q, p)
    for e in ('public', 'admin'): shutil.copy(f'{F}/{ST}-housing-readable-DRAFT-{V}-{e}.html', f'{d}/{e}.html')
    return d + '/bundle'
def reseal(b):
    L = [x.split(None, 1)[1] for x in open(b + '/SHA256SUMS').read().splitlines()]
    open(b + '/SHA256SUMS', 'w').write(''.join(f"{hashlib.sha256(open(os.path.join(b, f), 'rb').read()).hexdigest()}  {f}\n" for f in L))
def grade(b, d):
    r = subprocess.run([sys.executable, '-I', HERE + '/grade_history_layer.py', b, REF, F + '/in', '--public', d + '/public.html', '--admin', d + '/admin.html', '--json', d + '/g.json'], capture_output=True, text=True)
    if r.returncode not in (0, 1) or 'Traceback' in r.stderr: return None, r.stderr[-300:]
    g = json.load(open(d + '/g.json')); g = g.get('results', g.get('items')) if isinstance(g, dict) else g
    return {x['item'] for x in g if x['result'] == 'FAIL'}, ''
def splits(b, d):
    r = subprocess.run([sys.executable, '-I', HERE + '/split_history_layer.py', b, BEFORE, KEY, d + '/s.json'], capture_output=True, text=True)
    return {'SPLIT'} if r.returncode else set(), r.stderr[-300:]
res = []; d = f'{W}/{ST}-{PART}'; b = fresh(d); base, err = grade(b, d); base2, err2 = splits(b, d)
print(ST, 'untouched copy fails', base, err, base2, err2)
for what, want, act, how in ([(w, i, a, grade) for w, i, a in T_] + [(w, 'SPLIT', a, splits) for w, a in SPLIT])[PART - 1::OF]:
    b = fresh(d); act(b); reseal(b); got, err = how(b, d); ok = got is not None and want in got
    res.append({'altered': what, 'expected': want, 'failed': sorted(got) if got is not None else err, 'caught': ok})
    if not ok: print('  MISSED', what, want, got, err)
shutil.rmtree(d); n = sum(x['caught'] for x in res); print(f'{ST} part {PART}/{OF} altered copies caught {n}/{len(res)}')
json.dump({'state': ST, 'untouched_copy_fails': sorted((base or set()) | base2), 'caught': n, 'of': len(res), 'results': res}, open(OUT, 'w'), indent=1)
sys.exit(bool(base or base2) or base is None or n != len(res))
