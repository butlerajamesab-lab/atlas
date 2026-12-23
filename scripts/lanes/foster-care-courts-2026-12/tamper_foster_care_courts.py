#!/usr/bin/env python3
"""Tamper tests for the foster care lane's courts packet: does the grader fail when it should?

Each test copies the sealed bundle and the two editions into a work folder, breaks one thing, runs the grader and looks for the
one item that should fail. A test passes when that item fails. One control run on the untouched copy must match every item.
Three more tests break a sealed file and expect the shared end checks (check_bundle.py) to fail on documents, quotes or the seal.

The wording traps are tested with one planted sentence each. That shows the pattern fires on that sentence; it does not show
the pattern catches every way of saying the same thing.

Two tests plant a contributor's name and a contributor's address from the campaign contribution file. They are picked at run
time, written only into the work folder, and never printed. The work folder is deleted at the end.

Usage: python3 -I tamper_foster_care_courts.py <key.json> <bundle_dir> <pinned_inputs_dir> <public.html> <admin.html> <export-format tools dir> <work_dir> [--json out.json]
"""
import concurrent.futures, csv, json, os, re, shutil, subprocess, sys

a = sys.argv[1:]
JOUT = None
if '--json' in a:
    i = a.index('--json'); JOUT = a[i + 1]; del a[i:i + 2]
KEYP, B, INPUTS, PUB, ADM, TOOLS, WORK = [os.path.abspath(x) for x in a[:7]]
HERE = os.path.dirname(os.path.abspath(__file__))
GRADER = os.path.join(HERE, 'grade_foster_care_courts_key.py')
K = json.load(open(KEYP, encoding='utf-8'))
MAN = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
if os.path.exists(WORK):
    sys.exit('the work folder already exists: ' + WORK)
os.makedirs(WORK)


# In every helper d is one test's folder: d/bundle is the copy of the sealed bundle, d/public.html and d/admin.html are the editions.
def J(d, p):
    return json.load(open(os.path.join(d, 'bundle', p), encoding='utf-8'))


def W(d, p, obj):
    json.dump(obj, open(os.path.join(d, 'bundle', p), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


def text_edit(d, p, old, new, count=1, edition=False):
    fp = os.path.join(d, p) if edition else os.path.join(d, 'bundle', p)
    t = open(fp, encoding='utf-8').read()
    if old not in t:
        raise RuntimeError(f'the text to change is not in {p}: {old[:60]}')
    open(fp, 'w', encoding='utf-8').write(t.replace(old, new, count))


def plant(d, sentence, where='report/03-gaps-and-conflicts.md'):
    open(os.path.join(d, 'bundle', where), 'a', encoding='utf-8').write('\n- ' + sentence + '\n')


def plant_html(d, which, sentence):
    text_edit(d, which + '.html', '</body>', f'<p>{sentence}</p></body>', edition=True)


def in_cover(d, which, old, new=''):
    fp = os.path.join(d, which + '.html')
    t = open(fp, encoding='utf-8').read()
    head, sep, rest = t.partition('<div class="synopsispage">')
    if old not in head:
        raise RuntimeError('not on the cover: ' + old[:60])
    open(fp, 'w', encoding='utf-8').write(head.replace(old, new) + sep + rest)


def total(d, tid, fn):
    m = J(d, 'manifest.json')
    for t in m['totals']:
        if t['id'] == tid:
            t['value'] = fn(t['value'])
    W(d, 'manifest.json', m)


def spine(d, pred, fn):
    s = J(d, 'data/records_spine.json'); n = 0
    for r in s:
        if pred(r):
            fn(r); n += 1
    if not n:
        raise RuntimeError('no record matched')
    W(d, 'data/records_spine.json', s)


def findings(d, fn):
    f = J(d, 'data/findings.json'); W(d, 'data/findings.json', fn(f))


FID, GID = MAN['finding_ids'], MAN['gap_ids']
KF = {f['id']: f for f in K['expected_findings']}
KG = {g['id']: g['gap'] for g in K['expected_gaps_must_name']}
L01 = K['leads_not_findings'][0]


def drop_law(d, cite):
    law = J(d, 'data/law.json'); W(d, 'data/law.json', [l for l in law if l['cite'] != cite])


def quote_edit(d, cite, old, new):
    law = J(d, 'data/law.json'); q = J(d, 'data/quotes.json')
    qid = next(l['quote_id'] for l in law if l['cite'] == cite)
    for x in q:
        if x['quote_id'] == qid:
            assert old in x['quote_text']; x['quote_text'] = x['quote_text'].replace(old, new)
    W(d, 'data/quotes.json', q)


def set_vis(f, fid, v):
    for x in f:
        if x['finding_id'] == fid:
            x['visibility'] = v; x['edition'] = v
    return f


def pick_contributor():
    """One individual contributor's name and one address from the contribution file, for the two planting tests. Never printed."""
    name = addr = None
    with open(os.path.join(INPUTS, 'pdc', 'pdc_contributions_judge_offices_kv7h-kjye.csv'), encoding='utf-8-sig', newline='') as fh:
        for row in csv.DictReader(fh):
            n, ad = (row.get('contributor_name') or '').strip(), (row.get('contributor_address') or '').strip()
            if not name and row.get('contributor_category') == 'Individual' and len(n.split()) >= 3 and len(n) >= 14 and re.fullmatch(r"[A-Za-z .,'-]+", n):
                name = n
            if not addr and len(ad.split()) >= 3 and len(ad) >= 14 and re.search(r'\d', ad) and re.fullmatch(r"[A-Za-z0-9 .,#'-]+", ad):
                addr = ad
            if name and addr:
                break
    return name, addr


PNAME, PADDR = pick_contributor()
FIRST_INPUT_SHA = open(os.path.join(os.path.dirname(KEYP), 'pinned_inputs_sha256.txt'), encoding='utf-8').readline().split()[0]
t03 = 'report/03-gaps-and-conflicts.md'
T = [   # (name, what is broken, the item that must fail, the change)
    ('total_value', 'a total is changed (53 to 54)', 'total:T06_hearing_deadlines/aoc_2021_pct_within_75_days', lambda d: total(d, 'T06A', lambda v: 54)),
    ('total_list', 'a court is dropped from the one-judge list', 'total:T08_court_staffing/courts_with_one_judge_and_no_full_time_commissioner', lambda d: total(d, 'T08C', lambda v: v[:-1])),
    ('total_money', 'the contribution amount is changed by one cent', 'total:T09_judicial_campaign_money/superior_court_amount_cents', lambda d: total(d, 'T09D', lambda v: v + 1)),
    ('law_quote_changed', "a quoted sentence of law is changed ('not required' to 'required')", 'total:T04_judicial_conduct/rule_2_15_comment_not_required',
     lambda d: quote_edit(d, 'Code of Judicial Conduct Rule 2.15, comment [1]', 'are not required', 'are required')),
    ('law_quote_not_in_source', 'a word is added to a quoted sentence of law', 'total:T05_mandated_reporting/report_within_48_hours',
     lambda d: quote_edit(d, 'RCW 26.44.030(1)(h)', 'longer than 48 hours', 'longer than 48 business hours')),
    ('law_row_missing', 'a law row is removed (RCW 13.34.100(9))', 'total:T01_background_record/dependency_RCW_13.34.100/court_shall_remove_volunteer_removed_elsewhere', lambda d: drop_law(d, 'RCW 13.34.100(9)')),
    ('record_changed', "Whatcom County's dependency filings are changed in the record (56 to 57)", 'total:T07_dependency_filings/whatcom/dependency',
     lambda d: spine(d, lambda r: r['entity_id'] == 'wa-county:WHATCOM' and r['stream'] == 'aoc_juvenile_dependency_filings', lambda r: r['fields'].__setitem__('Dependency', '57'))),
    ('record_sum', "a county's filings are changed so the counties no longer add up", 'total:T07_dependency_filings/counties_sum_to_statewide',
     lambda d: spine(d, lambda r: r['entity_id'] == 'wa-county:KING' and r['stream'] == 'aoc_juvenile_dependency_filings', lambda r: r['fields'].__setitem__('Termination', str(int(r['fields']['Termination']) + 1)))),
    ('record_one_judge', 'a one-judge court is given a second judge in the record', 'total:T08_court_staffing/courts_with_one_judge_and_no_full_time_commissioner',
     lambda d: spine(d, lambda r: r['entity_id'] == 'wa-superior-court:Douglas', lambda r: r['fields'].__setitem__('Judges (FTE)', '2'))),
    ('record_pdc', "a county's contribution count is changed in the record", 'total:T09_judicial_campaign_money/superior_court_rows',
     lambda d: spine(d, lambda r: r['entity_id'] == 'wa-county:KING' and r['stream'].startswith('pdc_'), lambda r: r['fields'].__setitem__('Contribution Records', str(int(r['fields']['Contribution Records']) + 1)))),
    ('docket_rows', 'the docket rows no longer add up', 'total:T15_conduct_commission_2025/dismissed_rows_plus_public_rows_equal_total_disposed', lambda d: total(d, 'T15D', lambda v: [v[0], v[1] + 1, v[2]])),
    ('ombuds_region', 'a regional ombuds record is added', 'rule:ombuds_statewide_only',
     lambda d: (lambda s: W(d, 'data/records_spine.json', s + [dict(next(r for r in s if r['stream'] == 'ofco_yearly_report_statewide'), record_id='0' * 64, entity_id='ofco-annual-report:2026:region-1')]))(J(d, 'data/records_spine.json'))),
    ('finding_removed', 'a finding is removed', 'finding:F03:present', lambda d: findings(d, lambda f: [x for x in f if x['finding_id'] != FID['F03']])),
    ('finding_title', "a finding's title is changed", 'finding:F01:title', lambda d: findings(d, lambda f: [dict(x, title='Courts miss the 75-day deadline') if x['finding_id'] == FID['F01'] else x for x in f])),
    ('finding_title_v0_1', "finding 08 gets back the title key v0.1 gave it", 'finding:F08:title', lambda d: findings(d, lambda f: [dict(x, title=KF['F08']['title_in_v0_1']) if x['finding_id'] == FID['F08'] else x for x in f])),
    ('finding_made_public', 'the admin finding is marked public', 'finding:F15:edition', lambda d: findings(d, lambda f: set_vis(f, FID['F15'], 'public'))),
    ('finding_count', "a finding's count is changed", 'finding:F09:count_is_distinct_entities', lambda d: findings(d, lambda f: [dict(x, count=x['count'] + 1) if x['finding_id'] == FID['F09'] else x for x in f])),
    ('finding_duty_holder', "a finding's duty holder is changed", 'finding:F10:duty_holder', lambda d: findings(d, lambda f: [dict(x, duty_holder='Each judge') if x['finding_id'] == FID['F10'] else x for x in f])),
    ('fact_changed', 'a fact line is changed (1,037 to 1,038)', 'finding:F10:fact:complaints disposed', lambda d: text_edit(d, 'report/02-findings.md', '- complaints disposed: 1,037.', '- complaints disposed: 1,038.')),
    ('fact_label_v0_1', 'a docket fact gets back its v0.1 label', 'finding:F10:fact:complaints closed by public admonishment',
     lambda d: text_edit(d, 'report/02-findings.md', '- complaints closed by public admonishment: 2.', '- public admonishments: 2.')),
    ('must_say_removed', 'a must-say line is removed (the volunteers line of finding 02)', 'finding:F02:must_say:3',
     lambda d: text_edit(d, 'report/02-findings.md', '- ' + KF['F02']['must_say'][2], '- (line removed)')),
    ('must_say_reworded', 'a must-say line is reworded (finding 08: who must publish)', 'finding:F08:must_say:1',
     lambda d: text_edit(d, 'report/02-findings.md', 'neither section says who must publish a count or how often', 'the courts must publish a count each year', 9)),
    ('law_cite_removed', "a finding's law cite is removed from its text", 'finding:F12:law:CR 71', lambda d: text_edit(d, 'report/02-findings.md', 'CR 71', 'the civil rule', 99)),
    ('gap_removed', 'a gap is removed from report 03', 'gap:G07:in_report_03', lambda d: text_edit(d, t03, KG['G07'], '(removed)')),
    ('gap_reworded', "a gap's words are changed in the data", 'gap:G01:in_bundle',
     lambda d: W(d, 'data/gaps.json', [dict(g, named_as='Whatcom County publishes nothing.') if g['gap_id'] == GID['G01'] else g for g in J(d, 'data/gaps.json')])),
    ('gap_extra', 'a gap is dropped from the data', 'gaps:no_extra', lambda d: W(d, 'data/gaps.json', J(d, 'data/gaps.json')[:-1])),
    ('lead_made_public', 'a lead record is marked public', 'lead:L01:held_as_admin_record', lambda d: spine(d, lambda r: r['entity_id'] == 'lead:L01', lambda r: r.__setitem__('visibility', 'public'))),
    ('lead_unlabeled', "a lead's claim loses its label in report 03", 'lead:L01:claim:1:labeled', lambda d: text_edit(d, t03, 'Lead L01, claim (a lead, not a finding): ' + L01['claims'][0], 'It was reported: ' + L01['claims'][0])),
    ('lead_in_public', "a lead's claim is printed in the public edition", 'lead:L01:claim:2:not_in_public', lambda d: plant_html(d, 'public', 'Lead L01, claim (a lead, not a finding): ' + L01['claims'][1] + '.')),
    ('total_row_removed', "a total's row is removed from report 01", 'total_printed:T10A', lambda d: text_edit(d, 'report/01-record.md', '(T10A)', '(removed)')),
    ('total_cell_zero', "a printed total of 0 is changed to 999 (the id beside it still holds a 0)", 'total_printed:T01B', lambda d: text_edit(d, 'report/01-record.md', '(T01B) | 0 |', '(T01B) | 999 |')),
    ('total_cell_longer', "a printed total of 53 is changed to 153 (the right digits are still inside it)", 'total_printed:T06A', lambda d: text_edit(d, 'report/01-record.md', '(T06A) | 53 |', '(T06A) | 153 |')),
    ('input_sha_changed', "an input's fingerprint is changed in report 01", 'inputs:every_one_listed_with_sha256', lambda d: text_edit(d, 'report/01-record.md', FIRST_INPUT_SHA, 'f' * 64, 99)),
    ('other_key', 'the bundle names another key', 'key:is_the_bundle_s_key', lambda d: W(d, 'manifest.json', dict(J(d, 'manifest.json'), key='WA_FOSTER_CARE_COURTS_KEY_v0.1.json'))),
    ('admin_reason', "an admin record's reason is changed", 'rule:admin_reasons', lambda d: spine(d, lambda r: r['entity_id'] == 'lead:L02', lambda r: r.__setitem__('visibility_reason', 'name_only'))),
    ('public_shows_admin_finding', "the admin finding's lines are printed in the public edition", 'finding:F15:public_edition', lambda d: plant_html(d, 'public', KF['F15']['must_say'][1] + '.')),
    ('public_missing_must_say', 'a must-say line is cut from the public edition', 'finding:F07:public_edition', lambda d: text_edit(d, 'public.html', 'a knowing failure to report is a gross misdemeanor', '(cut)', 9, edition=True)),
    ('admin_missing_finding', "the admin finding is cut from the admin edition", 'finding:F15:admin_edition', lambda d: text_edit(d, 'admin.html', 'four files have no readable text and need reading from page images', '(cut)', 9, edition=True)),
    ('cover_no_bytes', 'the byte count is cut from the public cover', 'cover:public:inputs_bytes_sha256', lambda d: in_cover(d, 'public', f"{MAN['pinned_inputs']['bytes']:,} bytes", 'many bytes')),
    ('cover_no_date', 'the pin date is cut from the admin cover', 'cover:admin:pin_date', lambda d: in_cover(d, 'admin', '2026-12-23', 'this month')),
    ('cover_not_first_part', "the cover no longer says what is not in this part", 'cover:public:first_part', lambda d: in_cover(d, 'public', 'federal dollars', 'money')),
    ('cover_gap', 'a gap is cut from the public cover', 'gap:G03:public_edition',
     lambda d: in_cover(d, 'public', next(g['required_item'] for g in J(d, 'data/gaps.json') if g['gap_id'] == GID['G03']), '(cut)')),
    ('x01_field', 'a record gets a field for a child\'s name', 'trap:X01', lambda d: spine(d, lambda r: r['entity_id'] == 'cjc-docket:2025', lambda r: r['fields'].__setitem__('Child Name', 'withheld'))),
    ('x02_name', "a contributor's name from the contribution file is planted in a report", 'trap:X02', lambda d: plant(d, 'A gift came from ' + PNAME + '.')),
    ('x02_address', "a contributor's address from the contribution file is planted in the public edition", 'trap:X02', lambda d: plant_html(d, 'public', 'Sent from ' + PADDR + '.')),
    ('x02_field', 'a record gets a field for the contributor name', 'trap:X02:columns', lambda d: spine(d, lambda r: r['entity_id'] == 'wa-county:KING' and r['stream'].startswith('pdc_'), lambda r: r['fields'].__setitem__('Contributor Name', 'withheld'))),
    ('x03', 'planted: no bar on a criminal history, without the sections read', 'trap:X03', lambda d: plant(d, 'Washington law has no bar on a criminal history for a guardian ad litem.')),
    ('x04', 'planted: nobody must act on the record', 'trap:X04', lambda d: plant(d, "Nobody must act on what a guardian ad litem's record shows.")),
    ('x05', 'planted: a press figure without its label', 'trap:X05', lambda d: plant(d, 'There were 31 grievances against guardians ad litem in six counties.')),
    ('x05_public', 'planted in the public edition: a press figure without its label', 'trap:X05', lambda d: plant_html(d, 'public', 'Guardians ad litem were appointed in more than 7,100 family law cases.')),
    ('x06_current', 'planted: 53 percent as a current figure', 'trap:X06', lambda d: plant(d, 'Today 53 percent of cases get a fact-finding hearing on time.')),
    ('x06_county', 'planted: 53 percent as a county figure', 'trap:X06', lambda d: plant(d, 'In 2021 Whatcom County held 53 percent of its fact-finding hearings on time.')),
    ('x07', 'planted: one 2016 percentage set without the other', 'trap:X07', lambda d: plant(d, 'Neither side had a lawyer in 76.3 percent of cases.')),
    ('x08', 'planted: 3,449 as a count of lawyers', 'trap:X08', lambda d: plant(d, 'In all, 3,449 lawyers gave to judges.')),
    ('x09', 'planted: a one-judge court as a conflict', 'trap:X09', lambda d: plant(d, 'A one-judge court is a conflict of interest.')),
    ('x10', 'planted: a contribution joined to a ruling', 'trap:X10', lambda d: plant(d, 'A contribution was followed by a ruling for the giver in the case.')),
    ('x11', 'planted: the conduct counts as family court complaints', 'trap:X11', lambda d: plant(d, 'The 827 complaints were about family court judges.')),
    ('x12_report', 'planted: a judge must report a guardian ad litem', 'trap:X12', lambda d: plant(d, 'Under Rule 2.15 a judge must report a guardian ad litem.')),
    ('x12_reach', 'planted: Rule 2.12 reaches a guardian ad litem', 'trap:X12', lambda d: plant(d, 'Rule 2.12(A) reaches an appointed guardian ad litem.')),
    ('x13', 'planted: a rank', 'trap:X13', lambda d: plant(d, 'This court ranks last in the state.')),
    ('x14_counts', 'planted in the public edition: the word-nearness count', 'trap:X14', lambda d: plant_html(d, 'public', 'In 20 files the words sit within 300 characters of each other.')),
    ('x14_file', 'planted in the public edition: a rule file named outside the list of sources', 'trap:X14', lambda d: plant_html(d, 'public', 'LCR_06_Clark_SUP.pdf has no such words.')),
    ('x14_court', 'planted: a court named as having no grievance rule', 'trap:X14:no_court_named', lambda d: plant(d, 'Clark County has no grievance rule.')),
    ('x15', 'planted: a statement of cause', 'trap:X15', lambda d: plant(d, 'Hearings ran late because the court has one judge.')),
    ('x15_public', 'planted in the public edition: a statement of cause', 'trap:X15', lambda d: plant_html(d, 'public', 'The missing report led to fewer lawyers.')),
    ('x16', 'a narrative quote from the ombuds report is added', 'trap:X16',
     lambda d: (lambda q: W(d, 'data/quotes.json', q + [dict(next(x for x in q if 'OFCO received' in x['quote_text']), quote_id='1' * 64, quote_text='A caller told the office about a child in care.')]))(J(d, 'data/quotes.json'))),
    ('x17', "planted: Whatcom County described from its own pages", 'trap:X17', lambda d: plant(d, "Whatcom County's registry lists three kinds of guardian ad litem.")),
    ('x18', 'planted: the 2025 web-reader figure', 'trap:X18', lambda d: plant(d, 'The ombuds received 794 complaints.')),
    ('x19', 'planted: the law requires the courts to publish a count', 'trap:X19', lambda d: plant(d, 'The law requires the courts to publish a count of who had a lawyer.')),
    ('x20', "planted: the docket's public rows as sanctions", 'trap:X20', lambda d: plant(d, 'The commission issued 2 admonishments and 7 reprimands.')),
    ('x20_judges', "planted: the docket's public rows as judges", 'trap:X20', lambda d: plant_html(d, 'admin', 'In 2025 the commission disciplined 19 judges.')),
]


def run_grader(d):
    out = os.path.join(d, 'grade.json')
    subprocess.run([sys.executable, '-I', GRADER, KEYP, os.path.join(d, 'bundle'), '--inputs', INPUTS, '--public', os.path.join(d, 'public.html'),
                    '--admin', os.path.join(d, 'admin.html'), '--json', out], capture_output=True)
    return json.load(open(out, encoding='utf-8')) if os.path.exists(out) else None


def copy(name):
    d = os.path.join(WORK, name)
    shutil.copytree(B, os.path.join(d, 'bundle'))
    shutil.copy(PUB, os.path.join(d, 'public.html')); shutil.copy(ADM, os.path.join(d, 'admin.html'))
    return d


def one(t):
    name, what, expect, change = t
    d = copy(name)
    try:
        change(d)
        g = run_grader(d)
    except Exception as e:
        return {'test': name, 'broke': what, 'must_fail': expect, 'caught': False, 'note': f'the test could not run: {type(e).__name__}: {str(e)[:120]}'}
    if g is None:
        return {'test': name, 'broke': what, 'must_fail': expect, 'caught': False, 'note': 'the grader stopped without a result'}
    failed = [f['id'] for f in g['failed']]
    return {'test': name, 'broke': what, 'must_fail': expect, 'caught': expect in failed, 'items_failed': len(failed)}


def seal_test(name, what, n, change):
    d = copy(name)
    change(d)
    out = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'check_bundle.py'), os.path.join(d, 'bundle')], capture_output=True, text=True).stdout
    return {'test': name, 'broke': what, 'must_fail': f'shared end check {n}', 'caught': bool(re.search(r'(?m)^\s*' + str(n) + r'\s+FAIL', out))}


results = []
ctl = run_grader(copy('control'))
results.append({'test': 'control', 'broke': 'nothing', 'must_fail': 'nothing', 'caught': ctl is not None and not ctl['failed'], 'items': ctl and ctl['items'], 'match': ctl and ctl['match']})
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    results += list(ex.map(one, T))
results.append(seal_test('seal_byte', 'one character of a sealed data file is changed', 11, lambda d: text_edit(d, 'data/records.json', '"2025"', '"2026"')))
results.append(seal_test('seal_quote', 'a quote is changed without its id', 2, lambda d: quote_edit(d, 'GALR 7(e)', 'confidentiality', 'publication')))
results.append(seal_test('seal_report', 'a sentence is added to a sealed report', 11, lambda d: plant(d, 'An added line.')))
shutil.rmtree(WORK)

ok = sum(1 for r in results if r['caught'])
for r in results:
    if not r['caught']:
        print('NOT CAUGHT', r['test'], '|', r['broke'], '|', r['must_fail'], '|', r.get('note', ''))
print(f"{ok} of {len(results)} tamper tests behaved as expected (1 control, {len(T)} grader tests, 3 seal tests); work folder deleted")
if JOUT:
    json.dump({'key': os.path.basename(KEYP), 'bundle': MAN['bundle'], 'tests': len(results), 'as_expected': ok, 'results': results}, open(JOUT, 'w', encoding='utf-8'), indent=1)
sys.exit(0 if ok == len(results) else 1)
