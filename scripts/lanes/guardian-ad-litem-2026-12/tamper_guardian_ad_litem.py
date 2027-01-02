#!/usr/bin/env python3
"""Plants one error at a time in a copy of the guardian ad litem bundle or its editions, and checks that the grader fails the item meant to catch it.

The control (an unchanged copy) must match in full. A test counts as caught only if the named item itself fails. The copies are not
sealed again: the seal is the end check's job, and here the grader has to notice by reading.

Values taken from the saved registry reading (a name, a phone number, an e-mail address) are picked at run time, written only to the work
folder, and never printed.

Usage: python3 -I tamper_guardian_ad_litem.py <key.json> <bundle_dir> <pinned_root> public.html admin.html <workdir> [--json out.json] [--only a,b]
"""
import concurrent.futures as cf, glob, html, json, os, re, shutil, subprocess, sys

KEY, B, ROOT, PUB, ADM, WORK = sys.argv[1:7]
opt = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(KEY, encoding='utf-8'))
MAN = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
TID = {(g, i): t for t, g, i in MAN['total_paths']}
os.makedirs(WORK)
CACHE = os.path.join(WORK, 'cache'); os.makedirs(CACHE)
RAW = open(glob.glob(os.path.join(ROOT, 'foster-care-lane/wa-whatcom-2026-12-v1/read-in-browser/4432_*'))[0], encoding='utf-8').read().split('\n---\n', 1)[1]
PHONE = re.search(r'\(?\d{3}\)?[-. ]+\d{3}[-. ]\d{4}', RAW)
MAIL = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', RAW).group(0)
PERSON = [x.strip() for x in re.split(r'[\n\t|]', RAW[:PHONE.start()]) if x.strip()][-1]
R0, R1, R2, R3 = ('report/' + x for x in ('00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md'))


def sub(d, p, a, z, n=1):
    fp = os.path.join(d, p)
    t = open(fp, encoding='utf-8').read()
    if a not in t: raise RuntimeError('the text to change is not there: ' + a[:60])
    open(fp, 'w', encoding='utf-8').write(t.replace(a, z, n))


def js(d, p, f):
    fp = os.path.join(d, 'bundle', p)
    x = json.load(open(fp, encoding='utf-8')); y = f(x)
    json.dump(x if y is None else y, open(fp, 'w', encoding='utf-8'), ensure_ascii=False)


def total(g, i, f):
    def go(d):
        def ch(m):
            t = next(t for t in m['totals'] if t['id'] == TID[(g, i)]); t['value'] = f(t['value'])
        js(d, 'manifest.json', ch)
    return go


def row(g, i, a, z): return lambda d: sub(d, 'bundle/' + R1, f'({TID[(g, i)]}) | {a} |', f'({TID[(g, i)]}) | {z} |')
def finding(fid, f):
    def go(d):
        js(d, 'data/findings.json', lambda fs: f(next(x for x in fs if x['finding_id'] == MAN['finding_ids'][fid])))
    return go
def plant(s, p=R3): return lambda d: open(os.path.join(d, 'bundle', p), 'a', encoding='utf-8').write('\n- ' + s + '\n')
def plant_html(s, e): return lambda d: sub(d, e + '.html', '</body>', f'<p>{html.escape(s, quote=False)}</p></body>')
def rep(p, a, z, n=1): return lambda d: sub(d, 'bundle/' + p, a, z, n)
def ed(e, a, z, n=1): return lambda d: sub(d, e + '.html', a, z, n)
def quote(pred, f):
    def go(d):
        def ch(qs): f(next(q for q in qs if pred(q)))
        js(d, 'data/quotes.json', ch)
    return go


setk = lambda k, v: lambda o: o.__setitem__(k, v)
T5, T9, T16, T20 = 'T05_statewide_grievance_rule', 'T09_whatcom_family_law_registry', 'T16_same_tests_on_every_court_file', 'T20_groups_across_all_courts_read'
Q1 = next(q for q in json.load(open(os.path.join(B, 'data/quotes.json'))) if 'machine' not in q['location'] and 'PDF page' in q['location'] and len(q['quote_text']) > 60)
QM = next(q for q in json.load(open(os.path.join(B, 'data/quotes.json'))) if 'machine' in q['location'])
TESTS = [
    ('total_int', total(T9, 'people_listed', lambda v: v + 1), f'total:{T9}/people_listed'),
    ('total_type', total(T5, 'GALR_7_word_public', lambda v: False), f'total:{T5}/GALR_7_word_public'),
    ('total_list', total(T20, 'prints_judge_remains_uninformed', lambda v: v[1:]), f'total:{T20}/prints_judge_remains_uninformed'),
    ('total_pairs', total(T16, 'Adams', lambda v: [[k, x + 1 if k == 'grievance' else x] for k, x in v]), f'total:{T16}/Adams'),
    ('total_gone', lambda d: js(d, 'manifest.json', lambda m: m['total_paths'].pop(0) and None), 'totals:no_extra'),
    ('total_carried', lambda d: js(d, 'manifest.json', lambda m: m['carried_not_counted'].pop() and None), 'totals:carried_named'),
    ('printed_number', row(T5, 'GALR_7_limit_days_case_pending', '25', '30'), f'printed:{T5}/GALR_7_limit_days_case_pending'),
    ('printed_yes', row(T5, 'GALR_7_separate_procedures_pending_and_concluded', 'yes', 'no'), f'printed:{T5}/GALR_7_separate_procedures_pending_and_concluded'),
    ('printed_fee', row(T9, 'posted_hourly_max', '300', '350'), f'printed:{T9}/posted_hourly_max'),
    ('table_file', rep(R1, '| Lewis | 37 |', '| Lewis | 38 |'), 'table:files:Lewis'),
    ('table_file_gone', rep(R1, '| Lincoln | 34 |', 'Lincoln 34'), 'table:files'),
    ('table_group', rep(R1, '| Say a judge remains uninformed | 7 |', '| Say a judge remains uninformed | 8 |'), 'table:groups:prints_judge_remains_uninformed'),
    ('table_group_court', rep(R1, '| 9 | Adams, Chelan', '| 9 | Asotin/Columbia/Garfield, Chelan'), 'table:groups:prints_then_pending_and_decline_to_review'),
    ('table_registry', rep(R1, '| People listed | 8 |', '| People listed | 9 |'), 'table:registry'),
    ('table_list', rep(R1, '| Spokane | 1 | yes |', '| Spokane | 1 | no |'), 'table:list'),
    ('words_sealed', finding('F22', lambda f: f.update(statement=f['statement'].replace('Eight of the nine', 'All nine'))), 'finding:F22:says'),
    ('words_printed', rep(R2, 'Eight of the nine also print', 'Seven of the nine also print'), 'finding:F22:says_printed'),
    ('line_dropped', rep(R2, '- Chelan\'s complaint procedure prints its steps', '- '), 'finding:F22:says_printed'),
    ('not_shown_sealed', finding('F13', lambda f: f.update(not_shown=f['not_shown'][:1])), 'finding:F13:does_not_show'),
    ('not_shown_printed', rep(R2, 'That the county breaks the statewide rule, or meets it.', ''), 'finding:F13:does_not_show'),
    ('basis', finding('F15', lambda f: f['basis'].pop() and None), 'finding:F15:basis'),
    ('title', finding('F23', setk('title', "Eight courts' rules say the trial judge is kept uninformed of a complaint about a pending case")), 'finding:F23:title'),
    ('see_also', rep(R2, 'See also: F13, F27', 'See also: F13'), 'finding:F22:see_also'),
    ('count', finding('F25', setk('count', 11)), 'finding:F25:count'),
    ('visibility', finding('F10', setk('visibility', 'admin')), 'finding:F10:visibility'),
    ('machine_part', finding('F24', setk('read_by_machine', [])), 'finding:F24:machine_read'),
    ('beside_law', finding('F24', setk('law_quote_ids', [])), 'finding:F24:beside:GALR 7(g)'),
    ('beside_printed', rep(R2, 'The limit shall not be longer than 25 days', 'The limit shall be 25 days', 99), 'finding:F24:beside:GALR 7(g)'),
    ('edition_word', ed('public', 'Yakima&#x27;s LFLR 8 prints both', 'Yakima&#x27;s LFLR 8 prints'), 'edition:public:F24'),
    ('edition_limit', ed('admin', 'What anyone was charged or paid. Why a person', 'Why a person'), 'edition:admin:F10'),
    ('editions_apart', ed('admin', 'Courts are in alphabetical order.', ''), 'editions:same_lines'),
    ('gap_text', lambda d: js(d, 'data/gaps.json', lambda gs: next(g for g in gs if g['gap_id'] == MAN['gap_ids']['G20']).__setitem__('named_as', 'Spokane was read.')), 'gap:G20'),
    ('gap_report', rep(R3, '- G27. ', '- '), 'gap:G27'),
    ('gap_edition', ed('public', 'No file was read cover to cover. A second reader', 'A second reader'), 'gap:G25:editions'),
    ('gap_gone', lambda d: js(d, 'data/gaps.json', lambda gs: gs[1:]), 'gaps:count'),
    ('cover_line', ed('public', 'It is not a statewide count.', '', 99), 'cover:1'),
    ('cover_draft', ed('admin', 'Draft. The reading is not finished.', 'Finished.'), 'cover:draft'),
    ('privacy_rules', lambda d: js(d, 'manifest.json', lambda m: m['privacy_rules'].pop() and None), 'privacy:rules_carried'),
    ('quote_word', quote(lambda q: q['quote_id'] == Q1['quote_id'], lambda q: q.update(quote_text=q['quote_text'].replace(' the ', ' a ', 1))), 'quote:' + Q1['quote_id'][:12]),
    ('quote_page', quote(lambda q: q['quote_id'] == Q1['quote_id'], setk('location', 'PDF page 1')), 'quote:' + Q1['quote_id'][:12]),
    ('quote_machine', quote(lambda q: q['quote_id'] == QM['quote_id'], lambda q: q.update(location=q['location'].replace(' (machine reading)', ''))), 'quote:machine:' + QM['quote_id'][:12]),
    ('quote_unlisted', finding('F26', lambda f: f['quote_ids'].pop() and None), 'quotes_of:F26'),
    ('quote_place', lambda d: drop_places(d, 'F15'), 'quotes_where:F15'),
    ('court_gone', finding('F23', lambda f: f['record_ids'].pop() and None), 'courts:F23'),
    ('court_added', finding('F22', lambda f: f['record_ids'].append(next(r['record_id'] for r in json.load(open(os.path.join(B, 'data/records.json'))) if r['fields'].get('Court') == 'Kitsap'))), 'courts:F22'),
    ('spine', lambda d: js(d, 'data/records_spine.json', lambda rs: rs[0].__setitem__('visibility', 'admin')), 'records:spine'),
    ('source_list', lambda d: js(d, 'data/documents.json', lambda ds: [x for x in ds if x['doc_id'] not in {Q1['doc_id']}]), 'sources:pinned'),
    ('x02_name', plant(f'The registry lists {PERSON}.'), 'trap:X02:names'), ('x02_name_edition', plant_html(f'The registry lists {PERSON}.', 'public'), 'trap:X02:names'),
    ('x02_phone', plant('Call ' + PHONE.group(0) + '.'), 'trap:X02:phones'), ('x02_mail', plant('Write to ' + MAIL + '.'), 'trap:X02:mail'),
    ('x23_mail', plant('Requests go to strike.list@example.org.'), 'trap:X23'), ('x01_cause', plant('See cause number 26-7-00001-37.'), 'trap:X01'),
    ('x01_field', lambda d: js(d, 'data/records.json', lambda rs: rs[0]['fields'].__setitem__('Child Name', 'withheld')), 'trap:X01'),
    ('x36_mark', rep(R2, '(Chelan: machine reading)', '', 99), 'trap:X36'), ('x36_edition', ed('public', '(Chelan: machine reading)', '', 99), 'trap:X36:public'),
    ('x36_cover', ed('admin', 'were read by a machine from pictures of pages', 'were read', 99), 'trap:X36:cover:admin'),
    ('lead', plant('L01: press figures on grievances.'), 'leads:not_carried'),
]


def drop_places(d, fid):
    title = next(f['title'] for f in K['expected_findings'] if f['id'] == fid)
    p = os.path.join(d, 'bundle', R2); t = open(p, encoding='utf-8').read()
    i = t.index('\n## ' + title); j = t.index('### Where the quoted words stand', i); k = t.index('\n- ', j); z = t.index('\n', k + 1)
    open(p, 'w', encoding='utf-8').write(t[:k] + t[z:])


SENT = [
    ('X03', 'Whatcom County shows no complaint process.'), ('X04', 'The local rules are effective September 2024.'), ('X05', 'Whatcom County breaks the statewide rule.'), ('X06', 'There is no statewide roster.'),
    ('X07', 'The guardians were paid $300 an hour.'), ('X08', 'A guardian on the list donated to a campaign.'), ('X09', 'A volunteer named in court serves often.'), ('X10', 'The county pays for the guardian.'),
    ('X10:dependency', 'In dependency cases the county pays.'), ('X11', 'Being marked inactive is a sign of misconduct.'), ('X12', 'There are 12 guardians listed.'), ('X12:fees', 'Retainers run to $7,500.'),
    ('X13', 'As the courts key says in F03, 40 cases were counted.'), ('X14', 'The highest rate on the list is posted first.'), ('X15', 'The state provides no training.'), ('X16', 'A party with a lawyer is presumed able to pay.'),
    ('X17', 'The background record carries no official number.'), ('X18', 'Who pays is set except as provided by local court rule.'), ('X19', 'The court sets a maximum fee.'), ('X20', 'Both titles use the same words for removal.'),
    ('X21', 'Whatcom County has no time limit for complaints.'), ('X21', 'Complaints are resolved within 25 days.'), ('X22', 'A complaint about a pending case is never reviewed.'), ('X24', 'The policy says a party with means is presumed able to pay.'),
    ('X25', 'Whatcom County has no CASA program.'), ('X26', 'The public can get a guardian\'s license number.'), ('X27', 'Parents are jailed for not paying a guardian.'), ('X28', 'The order language is allowed under the local court rule.'),
    ('X29', 'The policy is stricter than the statute.'), ('X30', 'The grievance rules do not cover guardians in dependency cases.'), ('X31', 'A judicial employee may not serve as guardian ad litem.'), ('X32', 'Lincoln has no grievance procedure.'),
    ('X32', 'Chelan prints no time limit.'), ('X33', 'Nine courts violate the statewide rule.'), ('X33', 'Skagit breaks the statewide rule.'), ('X34', 'This is a ranking of courts.'), ('X35', 'The test covered all 39 counties.'),
    ('X37', 'Complaints about a pending case are refused in Skagit.'), ('X38', 'The state list is out of date.'), ('X39', 'Benton/Franklin decides within 45 days.'), ('X40', 'Spokane refuses to publish its rules.'),
    ('X41', 'This is the whole complaint procedure.'), ('X42', 'Kitsap decides a complaint in 25 days.')]
for i, (x, s) in enumerate(SENT):
    TESTS.append((f'{x.lower().replace(":", "_")}_sentence_{i}', plant(s), 'trap:' + x))
    if i % 4 == 0: TESTS.append((f'{x.lower().replace(":", "_")}_edition_{i}', plant_html(s, 'admin' if i % 8 else 'public'), 'trap:' + x))


def grade(d):
    o = os.path.join(d, 'g.json')
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'grade_guardian_ad_litem_key.py'), KEY, os.path.join(d, 'bundle'), '--root', ROOT, '--public', os.path.join(d, 'public.html'), '--admin', os.path.join(d, 'admin.html'),
                        '--json', o, '--cache', CACHE], capture_output=True, text=True)
    if not os.path.exists(o): raise RuntimeError('the grader stopped: ' + r.stderr.strip().split('\n')[-1][:200])
    return json.load(open(o, encoding='utf-8'))


def run(t):
    name, f, must = t
    d = os.path.join(WORK, name); os.makedirs(d)
    shutil.copytree(B, os.path.join(d, 'bundle')); shutil.copy(PUB, os.path.join(d, 'public.html')); shutil.copy(ADM, os.path.join(d, 'admin.html'))
    out = {'test': name, 'must_fail': must}
    try:
        f(d); g = grade(d); bad = [r['item'] for r in g['results'] if not r['ok']]
        out.update(caught=must in bad if must else False, items_failed=len(bad))
        if not must: out.update(items=g['items'], match=g['match'])
    except Exception as e:
        out.update(caught=False, error=f'{type(e).__name__}: {e}'[:200])
    shutil.rmtree(d)
    return out


only = set(opt('--only').split(',')) if opt('--only') else None
control = run(('control', lambda d: None, None))
todo = [t for t in TESTS if not only or t[0] in only]
assert len({t[0] for t in TESTS}) == len(TESTS), 'two tests share a name'
with cf.ThreadPoolExecutor(os.cpu_count() or 2) as ex: res = list(ex.map(run, todo))
for r in res:
    if not r['caught']: print('NOT CAUGHT', json.dumps(r))
n = sum(r['caught'] for r in res)
print(f"control: {control.get('match')} of {control.get('items')} items match; {n} of {len(res)} tampers caught")
if opt('--json'):
    json.dump({'bundle': MAN['bundle'], 'seal': json.load(open(os.path.join(B, 'export_meta.json')))['seal'], 'control': control, 'tests': len(res), 'caught': n, 'results': res}, open(opt('--json'), 'w', encoding='utf-8'), indent=1)
sys.exit(0 if n == len(res) and control.get('match') == control.get('items') else 1)
