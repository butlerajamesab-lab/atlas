#!/usr/bin/env python3
"""Tamper tests for the Washington housing bundle and its readable editions.

Each test copies the sealed bundle and both readable editions, changes one thing, runs the grader
against the key, and records which graded items newly fail. A test is caught when the item it is
aimed at fails. The unaltered copy must pass every item first.

Usage: python3 -I tamper_wa.py <grader.py> <key.json> <out_dir_with_bundle_and_html> <work_dir> <results.json> [grader args...]
"""
import hashlib, json, os, re, shutil, subprocess, sys

GRADER, KEY, SRC, WORK, OUT = sys.argv[1:6]
EXTRA = sys.argv[6:]   # passed to the grader as given, e.g. a replay bundle and --blocked <names file>
PUB = next(f for f in os.listdir(SRC) if f.endswith('-public.html'))
ADM = next(f for f in os.listdir(SRC) if f.endswith('-admin.html'))


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    shutil.copytree(os.path.join(SRC, 'bundle'), os.path.join(w, 'bundle'))
    for f in (PUB, ADM):
        shutil.copy(os.path.join(SRC, f), os.path.join(w, f))
    return w


def grade(w):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle')] + EXTRA + ['--readable', os.path.join(w, PUB),
                    '--readable', os.path.join(w, ADM), '--json', j], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    g = json.load(open(j))
    return sorted(g['failed']), g


def jload(w, f):
    return json.load(open(os.path.join(w, 'bundle', 'data', f), encoding='utf-8'))


def jsave(w, f, v):
    json.dump(v, open(os.path.join(w, 'bundle', 'data', f), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)


def edit_html(w, f, fn):
    p = os.path.join(w, f)
    t = open(p, encoding='utf-8').read()
    t2 = fn(t)
    assert t2 != t, 'tamper changed nothing'
    open(p, 'w', encoding='utf-8').write(t2)


def t_overlap(w):
    cv = jload(w, 'cross_vector.json')
    x = next(x for x in cv if x.get('view') == 'finding_overlap')
    x['properties_in_both'] += 1
    jsave(w, 'cross_vector.json', cv)


def t_rows(w):
    cv = jload(w, 'cross_vector.json')
    ix = [i for i, x in enumerate(cv) if x.get('view') == 'property']
    cv[ix[0]], cv[ix[1]] = cv[ix[1]], cv[ix[0]]
    jsave(w, 'cross_vector.json', cv)


def t_spot(w):
    key = json.load(open(KEY))
    pid = next(iter(key['expected_cross_vector']['property_view']['spot_rows'].values()))['property_id']
    cv = jload(w, 'cross_vector.json')
    x = next(x for x in cv if x.get('view') == 'property' and x['property_id'] == pid)
    c = next(c for c in x['cells'] if c['vector'] == 'money' and c['field'].startswith('award amounts'))
    c['value'] = (c['value'] or 0) + 1
    jsave(w, 'cross_vector.json', cv)


def t_infind(w):
    cv = jload(w, 'cross_vector.json')
    x = next(x for x in cv if x.get('view') == 'property' and x.get('in_findings'))
    x['in_findings'] = x['in_findings'][1:]
    jsave(w, 'cross_vector.json', cv)


ADMF = None


def admin_finding(w):
    return next(f for f in jload(w, 'findings.json') if f.get('visibility') == 'admin')


def t_admcode(w):
    f12 = admin_finding(w)['finding_id'][:12]
    edit_html(w, PUB, lambda t: t.replace('<h2>Sources</h2>', f'<p>See [F:{f12}].</p><h2>Sources</h2>', 1))


def t_linked(w):
    edit_html(w, PUB, lambda t: t.replace("<h2>The vectors side by side</h2>", "<h2>The vectors side by side</h2><p>These vectors are linked.</p>", 1))


def t_rank(w):
    edit_html(w, PUB, lambda t: t.replace("<h2>The vectors side by side</h2>", "<h2>The vectors side by side</h2><p>Properties in rank order.</p>", 1))


def t_entrow(w):
    def fn(t):
        i = t.index("<table class='ents' data-finding='export.housing.owner_portfolio_by_participant_id'")
        j = t.index('</table>', i)
        tab = t[i:j]
        rows = re.findall(r'<tr>.*?</tr>', tab, re.S)
        return t[:i] + tab.replace(rows[-1], '', 1) + t[j:]
    edit_html(w, PUB, fn)


def t_porder(w):
    def fn(t):
        rows = re.findall(r"<tr data-pid='[^']*'>.*?</tr>", t, re.S)
        a, b = rows[0], rows[1]
        return t.replace(a, '\0', 1).replace(b, a, 1).replace('\0', b, 1)
    edit_html(w, PUB, fn)


def t_syncodes(w):
    def fn(t):
        i = t.index("<h2 class='syn'>"); j = t.index('<h2>Summary')
        return t[:i] + re.sub(r"<span class='cite'>[^<]*</span>", '', t[i:j]) + t[j:]
    edit_html(w, PUB, fn)


def t_admpage(w):
    adm = open(os.path.join(w, ADM), encoding='utf-8').read()
    f = admin_finding(w)
    m = re.search(r"<div class='finding'[^>]*data-definition='" + re.escape(f['definition_id']) + r"'.*?(?=<div class='finding)", adm, re.S)
    assert m, 'admin page not found'
    edit_html(w, PUB, lambda t: t.replace("<div class='finding vectors'>", m.group(0) + "<div class='finding vectors'>", 1))


def t_grid(w):
    def fn(t):
        m = re.search(r"(data-pair='([0-9a-f]{12})\|([0-9a-f]{12})'>)(\d+)<", t)
        a, b = m.group(2), m.group(3)
        # change only one copy of an off-diagonal pair, so the two copies disagree
        m = next(m for m in re.finditer(r"(data-pair='([0-9a-f]{12})\|([0-9a-f]{12})'>)(\d+)<", t) if m.group(2) != m.group(3))
        return t[:m.start(4)] + str(int(m.group(4)) + 1) + t[m.end(4):]
    edit_html(w, PUB, fn)


def t_synadmrec(w):
    fs = jload(w, 'findings.json')
    pub = {r for f in fs if f.get('visibility') != 'admin' for r in f['record_ids']}
    only = [r for f in fs if f.get('visibility') == 'admin' for r in f['record_ids'] if r not in pub]
    p = os.path.join(w, 'bundle', 'report', '00-synopsis.md')
    t = open(p, encoding='utf-8').read()
    t = t.replace('\n## Sources', f'\n- One more property is on the record. [R:{only[0][:12]}]\n\n## Sources', 1)
    open(p, 'w', encoding='utf-8').write(t)


TESTS = [
    ('overlap+1', 'XV_OVERLAP', t_overlap),
    ('rows swapped', 'XV_PROPS', t_rows),
    ('spot award sum', 'XV_SPOT', t_spot),
    ('in_findings dropped', 'XV_INFINDINGS', t_infind),
    ('admin code in public', 'X20', t_admcode),
    ('linked in vectors prose', 'X18', t_linked),
    ('rank in vectors prose', 'X17', t_rank),
    ('entity row dropped', 'ENT', t_entrow),
    ('property table order', 'X19', t_porder),
    ('synopsis codes removed', 'SYN_FRONT', t_syncodes),
    ('admin page in public', 'X20', t_admpage),
    ('grid box changed', 'P07', t_grid),
    ('synopsis line on a record only an admin-only finding holds', 'SYN', t_synadmrec),
]

base_fail, g0 = grade(fresh('t0'))
res = {'grader_sha256': hashlib.sha256(open(GRADER, 'rb').read()).hexdigest(),
       'packet_checks_sha256': g0.get('packet_checks_sha256'),
       'key': os.path.basename(KEY), 'source': SRC,
       'unaltered': 'all graded items pass' if not base_fail else f'unaltered copy fails {base_fail}',
       'unaltered_passed': f"{g0['passed']}/{g0['of']}", 'tests': []}
for i, (name, item, fn) in enumerate(TESTS, 1):
    w = fresh(f't{i}')
    try:
        fn(w)
        fails, _ = grade(w)
        new = [x for x in fails if x not in base_fail]
        res['tests'].append({'test': name, 'expected_item': item, 'caught': item in new, 'new_failures': new})
    except Exception as e:
        res['tests'].append({'test': name, 'expected_item': item, 'caught': False, 'error': repr(e)})
    shutil.rmtree(w, ignore_errors=True)
res['caught'] = f"{sum(t['caught'] for t in res['tests'])} of {len(res['tests'])}"
json.dump(res, open(OUT, 'w'), indent=1)
print(res['unaltered'], res['unaltered_passed'], res['caught'])
for t in res['tests']:
    print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t.get('new_failures', t.get('error')))
