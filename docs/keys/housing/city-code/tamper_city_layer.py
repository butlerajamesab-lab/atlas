#!/usr/bin/env python3
"""Altered copies for the city code layer: each one breaks one line of the key in a copy of a graded slice, reseals it, and the city grader must fail the named item.
Usage: python3 -I tamper_city_layer.py <STATE> <national key> <graded folder> <staged inputs> <city_ties.json> <scratch folder> <out.json>"""
import json, hashlib, os, re, shutil, subprocess, sys
ST, KEY, F, INP, TIES, W, OUT = sys.argv[1:8]
V = 'v' + json.load(open(KEY))['per_jurisdiction'][ST]['folder'].rsplit('-v', 1)[1]
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(HERE, 'grade_city_layer.py')
B = os.path.join(F, 'bundle'); TWO = 'address and map location match, not an official ID'
P = lambda b, n: os.path.join(b, n if '/' in n or n.endswith('.json') and n == 'manifest.json' else f'data/{n}.json')
S = lambda s: (lambda r: r['stream'] == s)
def rec(stream, pick, change):
    def go(b):
        d = json.load(open(P(b, 'records'))); r = next(x for x in d if x['stream'] == stream and pick(x)); change(r, d); json.dump(d, open(P(b, 'records'), 'w'), ensure_ascii=False)
    return go
def jfile(name, change):
    def go(b):
        d = json.load(open(P(b, name))); change(d); json.dump(d, open(P(b, name), 'w'), ensure_ascii=False)
    return go
def swap(edition, a, b_):
    def go(b):
        p = os.path.join(os.path.dirname(b), edition + '.html'); s = open(p).read(); assert a in s; open(p, 'w').write(s.replace(a, b_))
    return go
def text(edition, add): return lambda b: open(os.path.join(os.path.dirname(b), edition + '.html'), 'a').write(f'<p>{add}</p>')
def fnd(tag, change): return jfile('findings', lambda d: change(next(f for f in d if tag in f['definition_id'])))
def tot(pick, change): return jfile('manifest.json', lambda m: change(next(t for t in m['totals'] if re.fullmatch(r'T[6-9]\d', t['id']) and pick(t))))
yes = lambda r: True; fl = lambda r: r['fields']
def setf(k, v): return lambda r, d: r['fields'].__setitem__(k, v)
near, far = (lambda t: 'text only' not in t['what']), (lambda t: 'text only' in t['what'])
COMMON = [
 ('a second copy of one city record', ('C05', 'C06', 'C07', 'C10'), rec('city_code_record', lambda r: fl(r)['tie'] == TWO, lambda r, d: d.append({**r, 'record_id': 'f' * 64}))),
 ('a record dropped from a tied place', ('C06', 'C07'), rec('city_code_record', lambda r: fl(r)['tie'] == TWO, lambda r, d: d.remove(r))),
 ('an apartment number carried', ('C02',), rec('city_code_record', yes, setf('apartment', '4B'))),
 ("an inspector's comment carried", ('C02',), rec('city_code_record', yes, setf('inspector_comment', 'x'))),
 ('a record status not in the city file', ('C10',), rec('city_code_record', yes, setf('status', 'zzz') if ST not in ('NY',) else setf('record_date', '2020-02-30'))),
 ('a HUD property taken off a shared place', ('C04',), rec('city_code_record', lambda r: fl(r)['hud_property_ids'], setf('hud_property_ids', []))),
 ('a tie called an official ID', ('C06',), rec('city_code_place_match', yes, lambda r, d: r.update(tie_label='official ID match'))),
 ('map points 400 metres apart called a match', ('C06',), rec('city_code_place_match', yes, setf('metres_between_map_points', 400))),
 ('a count of one too many on a line', ('C06',), rec('city_code_place_match', yes, lambda r, d: r['fields'].update(records=fl(r)['records'] + 1))),
 ('the looked-up count without its reasons', ('C08',), rec('city_code_coverage', yes, setf('by_how_each_was_looked_up', {}))),
 ('a total one too high', ('C07',), tot(near, lambda t: t['value'].__setitem__(2, t['value'][2] + 1))),
 ('a finding one too high', ('C09',), fnd('records_at_properties' if ST != 'CA' else 'records_at_properties_sf', lambda f: f.update(count=f['count'] + 1))),
 ('the number in a sentence changed', ('C09',), fnd('records_at_properties', lambda f: f.update(statement='9,999 ' + f['statement'].split(' ', 1)[1]))),
 ('an untied property read as clean', ('C13',), text('public', 'Properties not listed here are clean.')),
 ('a score in a city sentence', ('C15',), fnd('records_at_properties', lambda f: f['not_shown'].append('This is the worst city for housing.'))),
 ('a finding blamed on the owner', ('C15',), fnd('records_at_properties', lambda f: f['not_shown'].append('The owner is guilty of each one.'))),
 ('the gap about other cities taken out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'code records of every city but' in g['required_item'])))),
 ('a grid box without its city record', ('C18',), jfile('cross_vector', lambda d: next(c for r in d for c in r.get('cells', []) if c['vector'] == 'city code records' and c['record_ids']).update(record_ids=[]))),
 ('the explorer calls a tie an official ID', ('C19',), jfile('spine', lambda d: next(x for x in d if x['spine_id'] == 'city_code').update(label='official_id'))),
 ('the city key swapped', ('C01',), jfile('manifest.json', lambda m: m['city_code_layer'].update(answer_key='other v0.1')))]
FAR = [
 ('an address-only line made public', ('C06',), rec('city_code_address_only', yes, lambda r, d: r.update(visibility='public'))),
 ('an address-only finding made public', ('C09',), fnd('address_text_only', lambda f: f.update(visibility='public'))),
 ('an address-only total made public', ('C07',), tot(far, lambda t: t.update(visibility='public')))]
def leak(b):
    f = next(f for f in json.load(open(P(b, 'findings'))) if 'address_text_only' in f['definition_id']); text('public', f['statement'])(b)
FAR.append(('an address-only finding printed in the public edition', ('C20',), leak))
viol = lambda k, kind='violation': rec('city_code_record', lambda r: k(fl(r)), setf('kind', kind))
OWN = {
 'OH': [('a Columbus case called a violation', ('C11', 'C23'), viol(lambda f: f['city'] == 'Columbus')),
        ('Columbus open cases called open violations', ('C23',), text('public', 'Columbus has 32 open violations at these homes.')),
        ("Cleveland's total without its elevators", ('C23',), fnd('records_at_properties_cle', lambda f: f.update(statement=f['statement'].replace('935 of them are elevator violations. ', '')))),
        ("the cover's Cleveland count without its elevators", ('C23',), swap('public', 'of the open ones are about elevators', 'of the open ones are noted')),
        ("a Cleveland notice's own mark switched", ('C06', 'C07'), rec('city_code_record', lambda r: fl(r)['city'] == 'Cleveland' and fl(r)['notice_active'] == 'Yes', setf('notice_active', 'No'))),
        ('Cleveland notice types changed', ('C06', 'C07'), rec('city_code_record', lambda r: fl(r)['title'] == 'Elevator', setf('title', 'Interior Maintenance'))),
        ('the Columbus gap left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'Which Columbus' in g['required_item'])))),
        ('a Cincinnati case closed with no violation called a violation', ('C11',), viol(lambda f: f['status'] == 'Closed - No Violation')),
        ('an unknown violation count written as 0', ('C22',), rec('city_code_place_match', lambda r: fl(r)['city'] in ('Cincinnati', 'Columbus'), setf('violations', 0))),
        ('the Cincinnati drop left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if '774,879 before' in g['required_item'])))),
        ('an open count for Cincinnati', ('C12',), tot(lambda t: t['what'].startswith('Cincinnati') and near(t), lambda t: t['split'].update(open_violations=5)))],
 'NY': [('a NYCHA row issued in error called a violation', ('C11',), viol(lambda f: f.get('issued_in_error') == 'Y')),
        ('immediately hazardous without its source', ('C14',), text('public', 'These homes are immediately hazardous for the people in them.')),
        ('the year 217 date used in a range', ('C06',), rec('city_code_place_match', lambda r: fl(r)['record_dates'], lambda r, d: r['fields'].update(record_dates=['0217-01-01', fl(r)['record_dates'][1]]))),
        ('an open count for the NYCHA file', ('C12',), tot(lambda t: 'separate file' in t['what'] and near(t), lambda t: t['split'].update(open_violations=5)))],
 'IL': [('a no-entry inspection called a violation', ('C11',), viol(lambda f: f['status'] == 'NO ENTRY'))],
 'PA': [('a Pittsburgh case with no violation found called one', ('C06', 'C07'), viol(lambda f: f['kind'] == 'case file with no violation-found outcome', 'case file with a violation found')),
        ('the Pittsburgh start date gap left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'before June 2020' in g['required_item'])))),
        ('a Philadelphia ERROR row called a violation', ('C11',), viol(lambda f: f['status'] == 'ERROR')),
        ("the present parcel owner carried", ('C02',), rec('city_code_record', yes, setf('opa_owner', 'x')))],
 'MI': [('a dismissed Detroit ticket called a violation', ('C11',), viol(lambda f: 'dismissed' in f['kind'], 'blight ticket with a finding of responsible')),
        ('the dismissed tickets left out of the sentence', ('C23',), fnd('records_at_properties_det', lambda f: f.update(statement=f['statement'].replace('dismissed or found not responsible', 'other')))),
        ('an open count for Detroit', ('C12',), tot(near, lambda t: t['split'].update(open_violations=5))), ("the ticketed person's name carried", ('C02',), rec('city_code_record', yes, setf('violator_name', 'x')))],
 'IN': [('Indianapolis matches made public', ('C06', 'C09'), rec('city_code_address_only', yes, lambda r, d: r.update(visibility='public'))), ('Indianapolis printed in the public edition', ('C23',), text('public', '59 HUD-assisted properties in Indianapolis match.')),
        ('Indianapolis, which cannot be checked, written as 0', ('C22',), tot(near, lambda t: t['value'].__setitem__(1, 0))), ('a voided case called a violation', ('C11',), viol(lambda f: f['status'] == 'Void', 'violation case'))],
 'KY': [('a Louisville count without its 30 days', ('C23',), fnd('records_at_properties_lou', lambda f: f.update(statement=f['statement'].replace('last 30 days', 'file')))), ('a visit with no violation listed called one', ('C11',), viol(lambda f: f['status'] == '', 'violation line on a site visit')),
        ('the 30-day gap left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'before the last 30 days' in g['required_item']))))],
 'MO': [('a St. Louis count without its 90 days', ('C23',), fnd('records_at_properties_stl', lambda f: f.update(statement=f['statement'].replace('past 90 days', 'file')))), ('an inspection with no violation result called one', ('C06', 'C07', 'C11'), viol(lambda f: f['kind'] == 'inspection with another result or none yet', 'inspection with a violation result')),
        ('the 90-day gap left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'before the past 90 days' in g['required_item']))))],
 'TX': [('an Austin complaint case called a violation', ('C11',), viol(lambda f: f['kind'] == 'complaint case')), ('the Austin public housing gap left out', ('C16',), jfile('gaps', lambda d: d.remove(next(g for g in d if 'Austin public housing' in g['required_item']))))],
 'MA': [('an open count for Boston', ('C12',), tot(near, lambda t: t['split'].update(open_violations=5))), ('a Boston contact address carried', ('C02',), rec('city_code_record', yes, setf('contact_addr1', 'x')))],
 'CA': [('Los Angeles, which cannot be checked, written as 0', ('C22',), tot(lambda t: t['what'].startswith('Los Angeles') and near(t), lambda t: t['value'].__setitem__(1, 0))),
        ('a Los Angeles case called a violation', ('C11',), viol(lambda f: f['city'] == 'Los Angeles')), ('an unknown violation count written as 0', ('C22',), rec('city_code_address_only', lambda r: fl(r)['city'] == 'Los Angeles', setf('violations', 0)))]}
def grade(b, d):
    r = subprocess.run([sys.executable, '-I', G, KEY, b, '--state', ST, '--inputs', INP, '--ties', TIES, '--public', d + '/public.html', '--admin', d + '/admin.html', '--json', d + '/g.json'], capture_output=True, text=True)
    if r.returncode not in (0, 1) or 'Traceback' in r.stderr: return None, r.stderr[-300:]
    return {x['item'] for x in json.load(open(d + '/g.json'))['results'] if x['result'] == 'FAIL'}, ''
def fresh(d):
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.copytree(B, d + '/bundle', copy_function=os.link); shutil.copy(B + '.zip', d + '/bundle.zip')
    for r, _, fs in os.walk(d + '/bundle'):   # hard links are broken before any write
        for f in fs:
            if f in ('records.json', 'findings.json', 'gaps.json', 'cross_vector.json', 'spine.json', 'manifest.json', 'SHA256SUMS'): p = os.path.join(r, f); q = p + '.x'; shutil.copy(p, q); os.replace(q, p)
    for e in ('public', 'admin'): shutil.copy(f'{F}/{ST}-housing-readable-DRAFT-{V}-{e}.html', f'{d}/{e}.html')
    return d + '/bundle'
def reseal(b):
    L = [x.split(None, 1)[1] for x in open(b + '/SHA256SUMS').read().splitlines()]
    open(b + '/SHA256SUMS', 'w').write(''.join(f"{hashlib.sha256(open(os.path.join(b, f), 'rb').read()).hexdigest()}  {f}\n" for f in L))
res = []; d = f'{W}/{ST}'; b = fresh(d); base, err = grade(b, d)
print(ST, 'untouched copy fails', base, err)
only = {'OH': COMMON + FAR, 'MA': COMMON + FAR, 'MI': COMMON + FAR}.get(ST, [])
for what, want, act in only + OWN[ST]:
    b = fresh(d); act(b); reseal(b); got, err = grade(b, d)
    ok = got is not None and bool(set(want) & got); res.append({'altered': what, 'expected': list(want), 'failed': sorted(got) if got is not None else err, 'caught': ok})
    if not ok: print('  MISSED', what, want, got, err)
shutil.rmtree(d)
n = sum(x['caught'] for x in res); print(f'{ST} altered copies caught {n}/{len(res)}')
json.dump({'state': ST, 'untouched_copy_fails': sorted(base or []), 'caught': n, 'of': len(res), 'results': res}, open(OUT, 'w'), indent=1)
sys.exit(bool(base) or n != len(res))
