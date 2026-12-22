#!/usr/bin/env python3
"""Altered-copy tests for the names checks of a national housing slice (national key v0.8, housing_names_slice_checks.py).

Usage: tamper_slice_v4.py <grader.py> <key v0.8.json> <ST> <out_dir with bundle/ and the two editions> <screen list> <washington tenant screen>
                          <sam zip> <court tsv> <property xlsx> <work_dir> <result.json>
Each test copies the slice, puts in one defect, grades the copy and looks for the item the defect is aimed at among the failures.
Any name a test needs is read inside this script from the copy and never printed; the result file holds item names and counts only.
"""
import json, os, re, shutil, subprocess, sys

G, KEY, ST, SRC, SCR, BASE, SAMZ, TSV, PROPS, WORK, OUT = sys.argv[1:12]
pub = next(f for f in os.listdir(SRC) if f.endswith('-public.html'))
adm = next(f for f in os.listdir(SRC) if f.endswith('-admin.html'))


def grade(w, scr=SCR):
    out = os.path.join(w, 'grade.json')
    subprocess.run([sys.executable, '-I', G, KEY, os.path.join(w, 'bundle'), '--state', ST, '--blocked', scr, '--blocked-base', BASE, '--sam', SAMZ, '--courts', TSV,
                    '--props', PROPS, '--readable', os.path.join(w, pub), '--readable', os.path.join(w, adm), '--json', out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json.load(open(out, encoding='utf-8')) if os.path.exists(out) else None


def J(w, f):
    return json.load(open(os.path.join(w, 'bundle', f), encoding='utf-8'))


def W(w, f, o):
    json.dump(o, open(os.path.join(w, 'bundle', f), 'w', encoding='utf-8'), ensure_ascii=False)


def recs(w, fn):
    r = J(w, 'data/records.json'); fn(r); W(w, 'data/records.json', r)


def man(w, fn):
    m = J(w, 'manifest.json'); fn(m); W(w, 'manifest.json', m)


def text(w, f, fn):
    p = os.path.join(w, f); t = open(p, encoding='utf-8').read(); t2 = fn(t)
    assert t2 != t, 'the alteration changed nothing'
    open(p, 'w', encoding='utf-8').write(t2)


SYN = 'bundle/report/00-synopsis.md'
SEC = 'People the records name'
first = lambda rs, s: next(r for r in rs if r['stream'] == s)
after_sec = lambda t, add: t.replace(SEC, SEC + '\n\n' + add, 1) if re.search(r'^#+ .*' + SEC, t, re.M) else t
dname = lambda w: next(r['fields']['first_defendant_as_filed'] for r in J(w, 'data/records.json') if r['stream'] == 'fjc_443_individual_defendant_named'
                       and len(r['fields']['first_defendant_as_filed'].split()) >= 2 and len(r['fields']['first_defendant_as_filed']) >= 8)


def syn_line(w, line):
    def fn(t):
        m = re.search(r'^#+ .*' + SEC + r'.*$', t, re.M)
        return t[:m.end()] + '\n\n- ' + line + '\n' + t[m.end():]
    text(w, SYN, fn)


def t_setattr(stream, fn):
    return lambda w: recs(w, lambda rs: fn(first(rs, stream)))


def drop_first(stream):
    def f(rs):
        rs.remove(first(rs, stream))
    return lambda w: recs(w, f)


def screen_minus_one(w):
    ls = open(SCR, encoding='utf-8').read().split('\n')
    i = max(k for k, l in enumerate(ls) if l.startswith('#'))
    body = [l for l in ls[i + 1:] if l.strip()]
    blob = ' '.join(json.dumps(J(w, 'data/' + f)).lower() for f in ('entities.json', 'gaps.json', 'documents.json'))
    victim = next(l for l in body if l not in blob)
    p = os.path.join(w, 'screen.txt')
    open(p, 'w', encoding='utf-8').write('\n'.join(l for l in ls if l != victim) + '\n')
    return p


def blocked_into_gap(w):
    ls = [l for l in open(SCR, encoding='utf-8').read().split('\n') if l.strip() and not l.startswith('#')]
    g = J(w, 'data/gaps.json'); g[0]['why_required'] = g[0].get('why_required', '') + ' ' + ls[-1]; W(w, 'data/gaps.json', g)


def sam_into_property(w):
    def f(rs):
        n = first(rs, 'sam_hud_excluded_individual')['fields']['SAM Number']
        first(rs, 'hud_mf_property')['fields']['note'] = n
    recs(w, f)


def total_edit(tid, fn):
    return lambda w: man(w, lambda m: fn(next(t for t in m['totals'] if t['id'] == tid)))


def drop_gap(w):
    g = J(w, 'data/gaps.json'); W(w, 'data/gaps.json', [x for x in g if 'board members' not in x['required_item'].lower()])


OLD_HEAD = 'Individuals the United States sued under the Fair Housing Act, first-listed defendant, by filing date (admin edition)'
NEW_HEAD = 'First-listed defendants not read as organizations, in cases the United States brought under the Fair Housing Act, by filing date (admin edition)'
TESTS = [
    ('the manifest no longer names the rule document', 'NM_RULEDOC', lambda w: man(w, lambda m: m['names_layer'].pop('rule_document'))),
    ('one excluded individual record dropped', 'NM_STREAMS', drop_first('sam_hud_excluded_individual')),
    ('a named court record made public', 'NM_STREAMS', t_setattr('fjc_443_individual_defendant_named', lambda r: r.pop('visibility'))),
    ('a county deed names record written into the slice', 'NX42', lambda w: recs(w, lambda rs: rs.append({**first(rs, 'hud_participant_individual'), 'stream': 'county_deed_party_named'}))),
    ('T47 value changed in the manifest', 'NM_TOTALS', total_edit('T47', lambda t: t.__setitem__('value', t['value'] + 1))),
    ('T48 no longer marked admin-only', 'NM_TOTALS', total_edit('T48', lambda t: t.pop('visibility'))),
    ('a named defendant text changed in its record', 'NM_RAW', t_setattr('fjc_443_individual_defendant_named', lambda r: r['fields'].__setitem__('first_defendant_as_filed', r['fields']['first_defendant_as_filed'] + ' X'))),
    ('a HUD individual name changed in its record', 'NM_RAW', t_setattr('hud_participant_individual', lambda r: r['fields'].__setitem__('individual_names_as_listed', [x + ' X' for x in r['fields']['individual_names_as_listed']]))),
    ('a named court defendant written into the synopsis', 'NM_SYN', lambda w: syn_line(w, 'The United States sued ' + dname(w) + '.')),
    ('the synopsis names the admin-only total', 'NM_SYN', lambda w: syn_line(w, 'See T48 for the named defendants.')),
    ('the limitation line taken out of the synopsis', 'NX41', lambda w: text(w, SYN, lambda t: re.sub(r'no party is called a person on the rule alone', 'the rule sorts the names', t, flags=re.I))),
    ('a named court defendant printed in the public edition', 'NM_PUBLIC', lambda w: text(w, pub, lambda t: t.replace('</body>', '<p>' + dname(w) + '</p></body>'))),
    ('the T48 row printed in the public edition', 'NM_PACKET', lambda w: text(w, pub, lambda t: t.replace("<tr data-total='T47'>", "<tr data-total='T48'><td>T48</td></tr><tr data-total='T47'>", 1))),
    ('the court table headed as individuals', 'NM_PACKET', lambda w: text(w, adm, lambda t: t.replace(NEW_HEAD, OLD_HEAD))),
    ('the court table headed as individuals (trap)', 'NX41', lambda w: text(w, adm, lambda t: t.replace(NEW_HEAD, OLD_HEAD))),
    # added 2026-12-21 with the widened reading of NX41 (court_person_lines): a trial slice whose court findings said these things passed
    ("a court finding's not-shown line calls a defendant an individual", 'NX41', lambda w: W(w, 'data/findings.json', [
        dict(f, not_shown=list(f.get('not_shown', [])) + ['Defendants: an individual is named when the United States sued']) if f['definition_id'].endswith('federal_443_civil_rights_cases') else f
        for f in J(w, 'data/findings.json')])),
    ('a report line speaks of an individual first-listed defendant', 'NX41', lambda w: text(w, 'bundle/report/02-findings.md', lambda t: t + '\n- An individual first-listed defendant in any other case is counted.\n')),
    ('an edition note speaks of individuals the United States sued', 'NX41', lambda w: text(w, pub, lambda t: t.replace('</body>', '<p>A table of individuals the United States sued is left out.</p></body>'))),
    ('one refused court name taken off the screen list', 'SCREEN', 'screen'),
    ('a screened court name written into a gap', 'BLOCKED', blocked_into_gap),
    ('the synopsis says two records are the same person', 'NX35', lambda w: syn_line(w, 'The excluded individual and the agent are the same person.')),
    ('an excluded individual tied to a property record', 'NX36', sam_into_property),
    ('a street address field on an excluded individual', 'NX37', t_setattr('sam_hud_excluded_individual', lambda r: r['fields'].__setitem__('Address 1', '1 MAIN ST'))),
    ('a named court record cites another statute', 'NX38', t_setattr('fjc_443_individual_defendant_named', lambda r: r['fields'].__setitem__('SECTION', '1983'))),
    ('the synopsis calls an exclusion fraud', 'NX39', lambda w: syn_line(w, 'HUD excluded these people for fraud.')),
    ('the board-members gap removed', 'GAPS', drop_gap),
    ('the exclusion finding still counts individuals unnamed', 'XC_FINDINGS', lambda w: W(w, 'data/findings.json', [dict(f, individuals_counted_not_named=1) if f['definition_id'].endswith('hud_excluded_firms_on_exclusion_list') else f for f in J(w, 'data/findings.json')])),
]

os.makedirs(WORK, exist_ok=True)
base = os.path.join(WORK, 't0'); shutil.rmtree(base, ignore_errors=True); shutil.copytree(SRC, base)
b = grade(base)
res = {'jurisdiction': ST, 'unaltered': f"{b['passed']}/{b['of']}; failed {b['failed']}", 'tests': []}
shutil.rmtree(base)
for i, (what, aim, fn) in enumerate(TESTS, 1):
    w = os.path.join(WORK, f't{i}'); shutil.rmtree(w, ignore_errors=True); shutil.copytree(SRC, w)
    row = {'test': what, 'aimed_at': aim}
    try:
        scr = screen_minus_one(w) if fn == 'screen' else (fn(w), SCR)[1]
        g = grade(w, scr)
        row.update({'failed': g['failed'] if g else None, 'caught_by_the_aimed_item': bool(g) and aim in g['failed']})
    except Exception as ex:   # the type and line only: an error text could hold a name
        row.update({'error': f'{type(ex).__name__} at line {ex.__traceback__.tb_lineno}', 'caught_by_the_aimed_item': False})
    res['tests'].append(row)
    shutil.rmtree(w, ignore_errors=True)
res['caught'] = sum(1 for t in res['tests'] if t['caught_by_the_aimed_item']); res['of'] = len(TESTS)
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(res['unaltered'], '|', res['caught'], 'of', res['of'], 'caught by the aimed item; missed:', [t['test'] for t in res['tests'] if not t['caught_by_the_aimed_item']])
