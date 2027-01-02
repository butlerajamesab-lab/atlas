#!/usr/bin/env python3
"""Tamper tests for the foster care lane's agency packet: does the grader fail when it should?

Each test copies the sealed bundle and the two editions into a work folder, breaks one thing, runs the grader and looks for the
one item that should fail. A test passes when that item fails. One control run on the untouched copy must match every item.
Three more tests break a sealed file and expect the shared end checks (check_bundle.py) to fail.

The wording traps are tested with planted sentences. That shows the pattern fires on that sentence; it does not show
the pattern catches every way of saying the same thing. The work folder is deleted at the end.
Shares its helpers with the other tamper scripts of this lane.

Usage: python3 -I tamper_foster_care_agency.py <key.json> <bundle_dir> <pinned_inputs_dir> <dashboard_read_dir> <first_contact_reports_dir> <public.html> <admin.html>
           <export-format tools dir> <work_dir> [--json out.json] [--only test,test]   (--only is for a quick look; a recorded run has every test)
"""
import concurrent.futures, csv, json, os, re, shutil, subprocess, sys

a = sys.argv[1:]
JOUT = None
if '--json' in a:
    i = a.index('--json'); JOUT = a[i + 1]; del a[i:i + 2]
ONLY = None
if '--only' in a:
    i = a.index('--only'); ONLY = set(a[i + 1].split(',')); del a[i:i + 2]
KEYP, B, INPUTS, PICS, REPS, PUB, ADM, TOOLS, WORK = [os.path.abspath(x) for x in a[:9]]
GRADER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'grade_foster_care_agency_key.py')
K = json.load(open(KEYP, encoding='utf-8'))
MAN = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
if os.path.exists(WORK):
    sys.exit('the work folder already exists: ' + WORK)
os.makedirs(WORK)
FID, GID = MAN['finding_ids'], MAN['gap_ids']
TID = {(g, i): t for t, g, i in MAN['total_paths']}
KF = {f['id']: f for f in K['expected_findings']}
KG = {g['id']: g['gap'] for g in K['expected_gaps_must_name']}
SP0 = json.load(open(os.path.join(B, 'data', 'records_spine.json'), encoding='utf-8'))
G = {re.match(r'T\d+|inputs', g).group(0): g for g in K['expected_totals']}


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
    head, sep, rest = open(fp, encoding='utf-8').read().partition('<div class="synopsispage">')
    if old not in head:
        raise RuntimeError('not on the cover: ' + old[:60])
    open(fp, 'w', encoding='utf-8').write(head.replace(old, new) + sep + rest)


def total(d, g, i, fn):
    m = J(d, 'manifest.json')
    for t in m['totals']:
        if t['id'] == TID[(G[g], i)]:
            new = fn(json.loads(json.dumps(t['value'])))
            if json.dumps(new) == json.dumps(t['value']):
                raise RuntimeError('the total did not change')
            t['value'] = new
    W(d, 'manifest.json', m)


def at(path, fn):
    """Changes one value inside a total kept as [name, value] pairs: path is the list of names, then an index if the value is a list."""
    def go(v):
        node = v
        for p in path[:-1]:
            node = next(x[1] for x in node if x[0] == p)
        for x in node:
            if x[0] == path[-1]:
                x[1] = fn(x[1]); return v
        raise RuntimeError('no such name in the total')
    return go


def manifest(d, **kw):
    W(d, 'manifest.json', dict(J(d, 'manifest.json'), **kw))


def spine(d, pred, fn):
    s = J(d, 'data/records_spine.json'); n = 0
    for r in s:
        if pred(r):
            fn(r); n += 1
    if not n:
        raise RuntimeError('no record matched')
    W(d, 'data/records_spine.json', s)


def field(d, stream, key, val, name, new):
    spine(d, lambda r: r['stream'] == stream and r['fields'].get(key) == val, lambda r: r['fields'].__setitem__(name, new))


def spine_drop(d, stream):
    s = J(d, 'data/records_spine.json'); i = next(i for i, r in enumerate(s) if r['stream'] == stream); W(d, 'data/records_spine.json', s[:i] + s[i + 1:])


def finding(d, fid, **kw):
    W(d, 'data/findings.json', [dict(x, **kw) if x['finding_id'] == FID[fid] else x for x in J(d, 'data/findings.json')])


def quote_edit(d, cite, old, new):
    q = J(d, 'data/quotes.json')
    qid = next(l['quote_id'] for l in J(d, 'data/law.json') if l['cite'] == cite)
    for x in q:
        if x['quote_id'] == qid:
            assert old in x['quote_text']; x['quote_text'] = x['quote_text'].replace(old, new)
    W(d, 'data/quotes.json', q)


loose = lambda s: re.sub(r'[^a-z0-9]+', '', s.lower())


def line_edit(d, p, sentence, fn):
    """Changes the lines of a report that hold this sentence of the key (compared without case or punctuation)."""
    fp = os.path.join(d, 'bundle', p); L = open(fp, encoding='utf-8').read().split('\n'); n = 0
    for i, l in enumerate(L):
        if loose(sentence) in loose(re.sub(r'\[[A-Z]:[0-9a-f]+\]', '', l)):
            L[i] = fn(l); n += 1
    if not n:
        raise RuntimeError('the sentence is not in ' + p)
    open(fp, 'w', encoding='utf-8').write('\n'.join(L))


def say(n, phrase):
    i, s = next((i, s) for i, s in enumerate(KF[n]['must_say'], 1) if phrase in s)
    return f'finding:{n}:must_say:{i}', s


def region_row():
    """One region's first contact row from the pinned file, picked when the test runs, written only to the work folder and never printed."""
    fn = next(f for f in os.listdir(os.path.join(INPUTS, 'opendata')) if f.startswith('642c-ux29') and f.endswith('.csv'))
    with open(os.path.join(INPUTS, 'opendata', fn), encoding='utf-8-sig', newline='') as fh:
        r = next(r for r in csv.DictReader(fh) if r['metric'] == 'Initial Face to Face: Total' and r['category'] == 'Region 3' and r['year'] == '2026')
    return f"{int(float(r['numerator'])):,} / {int(float(r['denominator'])):,} / {r['rate']}"


def report_text(last):
    return subprocess.run(['pdftotext', '-raw', '-f', '15', '-l', str(last), os.path.join(REPS, '2025APSR.pdf'), '-'], capture_output=True, text=True).stdout


def region_cell():
    """One region's cell of the calendar year 2023 table, picked when the test runs, written only to the work folder and never printed."""
    return re.sub(r'\s+', ' ', re.search(r'IFF Within Timeframe\s+([\d,]+\s+\([\d.]+%\))', report_text(15)).group(1))


def report_name():
    """A name from the report's page heading, picked when the test runs, written only to the work folder and never printed."""
    return re.search(r'Approved for distribution by (.+?) and ', report_text(15)).group(1)


t01, t02, t03, t00 = 'report/01-record.md', 'report/02-findings.md', 'report/03-gaps-and-conflicts.md', 'report/00-synopsis.md'
S = 'dcyf_performance_'
FIRST_SHA = open(os.path.join(os.path.dirname(KEYP), 'pinned_inputs_agency_sha256.txt'), encoding='utf-8').read().splitlines()[1].split('\t')[1]
SIX = K['read_by_eye_from_two_dashboard_pictures']['timely_cps_response']['six_rates_on_the_map_sorted']
OFF = K['expected_totals'][G['T12']]['the_rows_measure_year_numerator_denominator_printed_rounded_once'][0]
tp = lambda g, i: f'total:{G[g]}/{i}'
printed = lambda g, i: 'total_printed:' + TID[(G[g], i)]
bump = lambda x: x + 1
T = [   # (name, what is broken, the item that must fail, the change)
    ('total_rows', "the file's row count is changed by one", tp('T01', 'rows'), lambda d: total(d, 'T01', 'rows', bump)),
    ('total_false_for_zero', 'a zero is replaced by false (same truth value, another type)', tp('T01', 'cells_equal_to_minus_99'), lambda d: total(d, 'T01', 'cells_equal_to_minus_99', lambda v: False)),
    ('total_number_as_text', 'a count is replaced by the same digits as text', tp('T02', 'rows'), lambda d: total(d, 'T02', 'rows', str)),
    ('total_deep_cell', "one number deep inside the first contact years is changed by one", tp('T02', 'by_fiscal_year'), lambda d: total(d, 'T02', 'by_fiscal_year', at(['2023', '24 Hours'], lambda v: [v[0] + 1, v[1], v[2]]))),
    ('total_rate_text', "a printed rate loses its last digit (98.0 to 98)", tp('T03', 'by_fiscal_year'), lambda d: total(d, 'T03', 'by_fiscal_year', at(['2024'], lambda v: [v[0], v[1], '98']))),
    ('total_list_order', 'a list is turned round', tp('T05', 'fiscal_years'), lambda d: total(d, 'T05', 'fiscal_years', lambda v: v[::-1])),
    ('total_word_count', "the count of 'anonymous' in the statute is changed (0 to 1)", tp('T15', 'law/rcw_26.44.030.htm'), lambda d: total(d, 'T15', 'law/rcw_26.44.030.htm', at(['anonymous'], bump))),
    ('total_picture', "a dashboard picture's fingerprint is changed", tp('T18', 'timely_cps_response'), lambda d: total(d, 'T18', 'timely_cps_response', at(['picture_sha256'], lambda v: 'f' * 64))),
    ('total_six_rates', "the fingerprint of the six region rates is changed", tp('T18', 'cps_response_rate'), lambda d: total(d, 'T18', 'cps_response_rate', at(['fingerprint_of_the_six_region_rates'], lambda v: 'f' * 64))),
    ('total_receipt', 'the fingerprint of the input set is changed', tp('inputs', 'receipt_sha256'), lambda d: total(d, 'inputs', 'receipt_sha256', lambda v: 'f' * 64)),
    ('total_missing', 'a total is removed', 'totals:no_extra_and_none_missing', lambda d: manifest(d, totals=J(d, 'manifest.json')['totals'][:-1])),
    ('total_cell_zero', 'a printed total of 0 is changed to 999', printed('T05', 'rows_for_2026'), lambda d: text_edit(d, t01, f"({TID[(G['T05'], 'rows_for_2026')]}) | 0 |", f"({TID[(G['T05'], 'rows_for_2026')]}) | 999 |")),
    ('total_cell_longer', 'a printed total gets a digit in front', printed('T01', 'rows'), lambda d: text_edit(d, t01, f"({TID[(G['T01'], 'rows')]}) | 6,464 |", f"({TID[(G['T01'], 'rows')]}) | 16,464 |")),
    ('table_first_contact', 'a year cell of the first contact table is changed', 'table:First contact after a report, statewide', lambda d: text_edit(d, t01, '| 2023 | 19,149 |', '| 2023 | 19,194 |')),
    ('table_visits', 'a year is dropped from the visits table', 'table:Monthly visits, statewide', lambda d: line_edit(d, t01, '| 2021 | 11,955 | 12,123 | 98.6 |', lambda l: '')),
    ('table_response_region100', "a 'Region 100' cell the key does not hold is changed", 'table:The response rate, the rows the key does not hold, counted here from the file', lambda d: text_edit(d, t01, '| 46,858 |', '| 46,859 |')),
    ('table_los', "one label's length of stay is changed", "table:Median length of stay, under the file's own labels", lambda d: text_edit(d, t01, '| 95.5 |', '| 195.5 |')),
    ('table_moves', 'a placement move rate is changed', 'table:Placement moves per 1,000 days in placement, statewide', lambda d: text_edit(d, t01, '| Congregate Care | 2025 | 99 | 9,085 | 10.9 |', '| Congregate Care | 2025 | 99 | 9,085 | 1.9 |')),
    ('table_lowest', 'a lowest rate is changed', 'table:Measures with several statewide rows for one year: lowest and highest', lambda d: text_edit(d, t01, '| Recurrence of Maltreatment | 2024 | 2 | 13.2 | 13.2 |', '| Recurrence of Maltreatment | 2024 | 2 | 3.2 | 13.2 |')),
    ('table_extra', 'a table the grader does not know is added', 'tables:no_other', lambda d: plant(d, 'x\n\n## By county\n\n| County | Rate |\n|---|---|\n| Somewhere | 1 |', t01)),
    ('record_first_contact', 'a first contact record is changed', f'records:{S}first_contact_statewide', lambda d: field(d, S + 'first_contact_statewide', 'Fiscal Year', '2026', 'Total: Compliant', '56,214')),
    ('record_response', 'a response rate record is changed', f'records:{S}response_rate_statewide', lambda d: field(d, S + 'response_rate_statewide', 'Fiscal Year', '2026', 'Accepted Victims', '90,768')),
    ('record_older_file', 'the older file\'s count is changed in the record', 'records:dcyf_out_of_home_care_single_point_in_time_older_file',
     lambda d: field(d, 'dcyf_out_of_home_care_single_point_in_time_older_file', 'State Fiscal Year', '2022', 'Older File Less Performance File', '35')),
    ('record_label', "a label's reentry record is changed", 'records:length_of_stay_and_reentry',
     lambda d: spine(d, lambda r: r['fields'].get('Measure (as the file prints it)') == 'Reentry' and r['fields'].get('Label (as the file prints it)') == 'White', lambda r: r['fields'].__setitem__('Fiscal Year 2025 (as printed)', '1.5'))),
    ('record_regions_added', 'a regions-added record is changed', 'records:statewide_row_beside_six_regions',
     lambda d: field(d, S + 'statewide_row_beside_six_regions_added', 'Measure (as the file prints it)', 'Monthly Visits', 'Fiscal Years In Which The Six Region Rows Add To The Statewide Row: Numerator', '10')),
    ('record_removed', 'a visits record is removed', f'records:{S}monthly_visits_statewide', lambda d: spine_drop(d, S + 'monthly_visits_statewide')),
    ('record_region', "a record's area is changed to one region", 'rule:statewide_records_only', lambda d: field(d, S + 'monthly_visits_statewide', 'Fiscal Year', '2026', 'Area', 'One region')),
    ('dashboard_word', "a word of the dashboard's text is changed", 'dashboard:Timely CPS Response', lambda d: text_edit(d, t01, 'a worker must initiate', 'a worker should initiate')),
    ('dashboard_mark_cut', "the 'read by eye' mark is cut from a dashboard row", 'dashboard:Timely CPS Response:marked_read_by_eye', lambda d: text_edit(d, t01, 'Axis Label (read by eye)', 'Axis Label')),
    ('dashboard_record_mark', "a dashboard record no longer says it was read by eye", 'dashboard:records_marked', lambda d: spine(d, lambda r: r['stream'] == 'dcyf_dashboard_picture_read_by_eye', lambda r: r['fields'].__setitem__('How Read', 'counted'))),
    ('law_quote_changed', "a quoted sentence of the statute is changed ('and a law' to 'or a law')", None, lambda d: quote_edit(d, 'RCW 26.44.030(13)(a)', 'and a law enforcement agency', 'or a law enforcement agency')),
    ('law_quote_added_word', 'a word is added to a quoted sentence of the rule', None, lambda d: quote_edit(d, 'WAC 110-30-0070(1)(a)(ii)', 'nonemergent reports', 'all nonemergent reports')),
    ('finding_removed', 'a finding is removed', 'finding:F03:present', lambda d: W(d, 'data/findings.json', [x for x in J(d, 'data/findings.json') if x['finding_id'] != FID['F03']])),
    ('finding_title', "a finding's title is changed", 'finding:F01:title', lambda d: finding(d, 'F01', title='Children were not seen in time')),
    ('finding_kind', "a finding's kind is changed", 'finding:F06:kind', lambda d: finding(d, 'F06', kind_in_the_answer_key='law against the record')),
    ('finding_admin', 'a public finding is marked admin', 'finding:F08:edition', lambda d: finding(d, 'F08', visibility='admin')),
    ('finding_admin_rule', 'a public finding is marked admin (the lane rule)', 'rule:nothing_held_for_admin', lambda d: finding(d, 'F08', visibility='admin')),
    ('finding_count', "a finding's count is changed", 'finding:F02:count_is_distinct_entities', lambda d: finding(d, 'F02', count=11)),
    ('finding_duty', "a finding's duty holder is changed", 'finding:F04:duty_holder', lambda d: finding(d, 'F04', duty_holder='Foster parents')),
    ('finding_status', "a finding's status is changed", 'finding:F05:status_and_not_shown', lambda d: finding(d, 'F05', status='proved')),
    ('fact_changed', 'a fact line is changed (94.6 to 95.6)', 'finding:F01:fact:fiscal year 2023, 24 Hours: compliant rate', lambda d: text_edit(d, t02, '- fiscal year 2023, 24 Hours: compliant rate: 94.6.', '- fiscal year 2023, 24 Hours: compliant rate: 95.6.')),
    ('fact_longer', 'a fact line gets a digit in front', 'finding:F04:fact:rows for fiscal year 2026', lambda d: text_edit(d, t02, '- rows for fiscal year 2026: 0.', '- rows for fiscal year 2026: 10.')),
    ('fact_extra', 'a fact the key does not hold is added', 'finding:F09:facts:no_extra', lambda d: line_edit(d, t02, 'fiscal years in the file: FY2019 / FY2025', lambda l: l + '\n- fiscal year 2025, one more fact: 12.')),
    ('must_say_removed', "a must-say line is removed (what 1,787 does not mean)", say('F01', 'does not say that any child was left unseen')[0], lambda d: line_edit(d, t02, say('F01', 'does not say that any child was left unseen')[1], lambda l: '- (removed)')),
    ('must_say_reworded', "a must-say line loses its 'not' (the federal measure)", say('F02', 'not said to be the federal measure')[0], lambda d: text_edit(d, t02, 'the file is not said to be the federal measure', 'the file is said to be the federal measure')),
    ('law_cite_removed', "a law cite is removed from a finding", 'finding:F11:law:RCW 26.44.030(11)', lambda d: text_edit(d, t02, '- RCW 26.44.030(11): "', '- A subsection: "', 9)),
    ('law_none_removed', "a finding no longer says that no law is quoted", 'finding:F06:law:none', lambda d: text_edit(d, t02, '- No section of law is quoted for this finding.', '- The law requires one count.', 9)),
    ('policy_removed', 'a policy line is removed from a finding', f"finding:F01:policy:{KF['F01']['policy'][0]}", lambda d: text_edit(d, t02, '- ' + KF['F01']['policy'][0] + '.', '- A policy.')),
    ('policy_as_law', "the policy heading is changed so that policy reads as law", f"finding:F04:policy:{KF['F04']['policy'][0]}", lambda d: text_edit(d, t02, "### What the department's policy says", '### What the law says', 9)),
    ('gap_removed', 'a gap is removed from report 03', 'gap:G07:in_report_03', lambda d: line_edit(d, t03, KG['G07'], lambda l: '- (removed)')),
    ('gap_reworded', "a gap's words are changed in the data", 'gap:G01:in_bundle', lambda d: W(d, 'data/gaps.json', [dict(g, named_as='The department hides its definitions.') if g['gap_id'] == GID['G01'] else g for g in J(d, 'data/gaps.json')])),
    ('gap_dropped', 'a gap is dropped from the data', 'gaps:no_extra', lambda d: W(d, 'data/gaps.json', J(d, 'data/gaps.json')[:-1])),
    ('input_sha', "an input's fingerprint is changed in report 01", 'inputs:every_one_listed_with_bytes_and_sha256', lambda d: text_edit(d, t01, FIRST_SHA, 'f' * 64, 9)),
    ('picture_unlisted', "a picture's fingerprint is changed in report 01", 'inputs:pictures_listed', lambda d: text_edit(d, t01, K['expected_totals'][G['T18']]['timely_cps_response']['zip_sha256'] + ' |', 'f' * 64 + ' |', 9)),
    ('other_key', 'the bundle names key v0.1', 'key:is_the_bundle_s_key', lambda d: manifest(d, key='WA_FOSTER_CARE_AGENCY_KEY_v0.1.json')),
    ('names_rule_cut', 'the names rule is cut from the manifest', 'rule:names_rule_stated', lambda d: manifest(d, names_rule='names are handled with care')),
    ('contact_detail', 'an e-mail address is planted', 'rule:no_e_mail_or_phone', lambda d: plant(d, 'Write to office@example.org.')),
    ('public_line_cut', 'a must-say line is cut from the public edition', 'finding:F01:public_edition', lambda d: text_edit(d, 'public.html', 'does not say that any child was left unseen', '(cut)', 9, edition=True)),
    ('admin_line_cut', 'a gap is cut from the admin edition', 'gap:G03:admin_edition', lambda d: text_edit(d, 'admin.html', 'before June 5, 2026 was not read', '(cut)', 9, edition=True)),
    ('editions_differ', 'a line is added to one edition only', 'editions:same_lines', lambda d: plant_html(d, 'admin', 'One more line.')),
    ('cover_title', 'the title on the cover is changed', 'cover:public:title', lambda d: in_cover(d, 'public', "own performance record</div>", "own failures</div>")),
    ('cover_updated', "the performance file's date is cut from the cover", 'cover:public:file_updated', lambda d: in_cover(d, 'public', 'last updated on 2026-11-03', 'last updated lately')),
    ('cover_draft', "'draft, not a notice' is cut from the cover", 'cover:admin:draft_nothing_sent', lambda d: in_cover(d, 'admin', 'draft, not a notice', 'final')),
    ('cover_eye', 'the read-by-eye note is cut from the cover', 'cover:public:read_by_eye', lambda d: in_cover(d, 'public', 'were read by eye', 'were counted')),
    ('cover_score', 'the no-score line is cut from the cover', 'cover:public:no_score_rank_or_cause', lambda d: in_cover(d, 'public', 'No score, rank or rating is given', 'It is fair')),
    ('cover_bytes', 'the byte count is cut from the cover', 'cover:public:inputs_bytes_sha256', lambda d: in_cover(d, 'public', f"{MAN['pinned_inputs']['bytes']:,} bytes", 'many bytes')),
    ('total_yearly_rate', "a yearly report's rate is changed (81.3 to 91.3)", tp('T19', 'by_fiscal_year'), lambda d: total(d, 'T19', 'by_fiscal_year', at(['2023', '24 Hours'], lambda v: ['91.3', v[1], v[2]]))),
    ('total_calendar', 'a count of the calendar year 2023 table is changed', tp('T20', 'CPS-FAR'), lambda d: total(d, 'T20', 'CPS-FAR', at(['within'], lambda v: [v[0] + 1, v[1]]))),
    ('total_report_sha', "a report's fingerprint is changed", tp('T21', 'bytes_and_sha256'), lambda d: total(d, 'T21', 'bytes_and_sha256', at(['2025APSR.pdf'], lambda v: [v[0], 'f' * 64]))),
    ('table_yearly_cut', "the yearly report's rate is cut from the first contact table", 'table:First contact after a report, statewide', lambda d: text_edit(d, t01, '| 94.6 | 81.3 |', '| 94.6 | |')),
    ('x28_table', "the yearly report's rate is cut from the first contact table (the rule on both rates)", 'trap:X28', lambda d: text_edit(d, t01, '| 94.6 | 81.3 |', '| 94.6 | |')),
    ('x28_record', "the yearly report's rate is cut from a first contact record", 'trap:X28', lambda d: field(d, S + 'first_contact_statewide', 'Fiscal Year', '2024', "24 Hours: The Yearly Report's Rate For The Same Year", 'see the report')),
    ('x28_total', "the yearly reports' rates are cut from the line of a total", 'trap:X28', lambda d: text_edit(d, t01, '2023: 81.3 for 24 Hours', '2023: see finding 12 for 24 Hours', 9)),
    ('table_two_publications', 'a difference in points is changed', "table:First contact in the department's two publications", lambda d: text_edit(d, t01, '| 13.3 |', '| 1.33 |')),
    ('table_calendar', 'a cell of the calendar year 2023 table is changed', 'table:First contact in calendar year 2023, from the 2025 Annual Progress and Services Report', lambda d: text_edit(d, t01, '| CPS-FAR | 27,431 |', '| CPS-FAR | 27,341 |')),
    ('record_two_publications', "a yearly rate is changed in its record", 'records:first_contact_two_publications', lambda d: field(d, 'dcyf_first_contact_yearly_report_beside_data_file', 'Fiscal Year', '2025', '24 Hours: Yearly Report Rate (as printed)', '90.8')),
    ('record_calendar', 'a calendar year 2023 record is changed', 'records:calendar_2023', lambda d: field(d, 'dcyf_federal_report_first_contact_calendar_year_2023', 'Kind Of Case (as printed)', 'CPS-FAR', 'Attempted IFF Within Timeframe', '2,292')),
    ('record_review', 'the case review record is changed', 'records:case_review', lambda d: field(d, 'dcyf_federal_report_case_review_calendar_year_2023', 'Calendar Year', '2023', 'Cases Timely', '110')),
    ('f01_note_cut', "the note with the yearly rate is cut from F01", 'finding:F01:yearly_rate_beside_the_file_s', lambda d: line_edit(d, t02, "Beside the file's 94.6 for 24 Hours", lambda l: '')),
    ('f12_moved', 'F12 no longer stands directly after F01', 'findings:F12_directly_after_F01', lambda d: text_edit(d, t02, '## ' + KF['F12']['title'], '## ' + KF['F02']['title'] + ' \n\n## ' + KF['F12']['title'])),
    ('f12_line', "a quoted line of a yearly report loses its counting note", 'finding:F12:report_line:2024:24', lambda d: line_edit(d, t02, 'Report for fiscal year 2024, the 24-hour line', lambda l: l.replace('no longer counted as compliant', 'counted'))),
    ('report_quote', 'a word of a quoted report is changed', None, lambda d: W(d, 'data/quotes.json', [dict(x, quote_text=x['quote_text'].replace('eliminated IFF extensions', 'kept IFF extensions')) for x in J(d, 'data/quotes.json')])),
    ('report_unlisted', "a report's fingerprint is changed in report 01", 'inputs:reports_listed', lambda d: text_edit(d, t01, '| ' + K['expected_totals'][G['T21']]['bytes_and_sha256']['2025APSR.pdf'][1] + ' |', '| ' + 'f' * 64 + ' |', 9)),
    ('cover_two_rates', 'the two first contact rates are cut from the cover', 'cover:public:two_first_contact_rates', lambda d: in_cover(d, 'public', 'two different first contact rates for the same years', 'first contact rates')),
    ('cover_f12', 'F12 is moved down the cover', 'cover:admin:F12_directly_after_F01', lambda d: in_cover(d, 'admin', KF['F12']['title'].replace("'", '&#x27;'), 'Another finding')),
    ('x35_region', "one region's cell of the federal report is planted with no region named", 'trap:X35:region_rows', lambda d: plant(d, 'A cell reads ' + region_cell() + '.')),
    ('x35_name', 'a name printed in the federal report is planted', 'trap:X35:names', lambda d: plant(d, 'Approved by ' + report_name() + '.')),
    ('x01_field', "a record gets a field for a child's name", 'trap:X01', lambda d: spine(d, lambda r: r['record_id'] == SP0[0]['record_id'], lambda r: r['fields'].__setitem__("Child's Name", 'withheld'))),
    ('x13_region', "one region's first contact row is planted with no region named", 'trap:X13:region_and_age_rows', lambda d: plant(d, 'A row of the file reads ' + region_row() + '.')),
    ('x13_region_name', 'a region is named', 'trap:X13', lambda d: plant(d, 'Region 4 has its own row.')),
    ('x13_age', 'an age is given', 'trap:X13', lambda d: plant(d, 'A row for age 3 is in the file.')),
    ('x13_small', 'a number below 10 is carried in a record', 'trap:X13:small_numbers', lambda d: field(d, S + 'placement_moves_statewide', 'Fiscal Year', '2025', 'Placement Moves', '4')),
    ('x11_sum', "one year's intakes of the two files are added", 'trap:X11', lambda d: plant(d, 'For fiscal year 2025 that is 104,912.')),
    ('x18_rate', 'a rate worked out again stands in place of the printed one', 'trap:X18', lambda d: plant(d, f'{OFF[2]:,} / {OFF[3]:,} / {OFF[5]}')),
    ('x26_list', 'the six map rates are printed in order', 'trap:X26:lists', lambda d: plant(d, 'The map prints ' + ', '.join(SIX) + ' (read by eye).')),
    ('x26_three', 'three of the six map rates are printed, out of order', 'trap:X26', lambda d: plant(d, f'The map prints {SIX[4]} and {SIX[0]} and {SIX[2]} (read by eye).')),
    ('x09_field', 'a placement move record gets a field for an agency', 'trap:X09:records', lambda d: field(d, S + 'placement_moves_statewide', 'Fiscal Year', '2025', 'Agency', 'withheld')),
]
PLANTS = [   # (trap, sentence): each one alone in report 03, except where a second item says another place
    ('X02', 'The State met the federal 95 percent visit standard.'), ('X02', 'The met rate of 98.2 stands above the federal 95 percent.'),
    ('X03', 'In fiscal year 2026, 1,787 children were not seen.'), ('X03', 'Months without a visit left children at risk.'),
    ('X04', "'Compliant' means the child was seen."), ('X04', 'The file counts face-to-face contact with the child.'),
    ('X05', 'The average of the rows is 0.7.'), ('X05', 'The value is 13.2.'),
    ('X06', 'The rate fell after fiscal year 2022.'), ('X06', 'Certified kin increased over ten years.'), ('X06', 'Visits improved.'),
    ('X07', 'Moves differ due to a shortage of homes.'), ('X07', 'A new policy led to the change.'),
    ('X08', 'AI/AN children stay longer than others.'), ('X08', 'The figures show a disparity.'),
    ('X09', 'Congregate care homes operated by one company hold these moves.'),
    ('X10', 'The recurrence figure is above the national standard.'), ('X10', 'Federal reviewers use this maltreatment figure.'),
    ('X12', 'The older count is the correct one.'), ('X12', "The performance file's number is wrong."),
    ('X14', 'It covers every child in care.'), ('X14', 'That is the share of children visited.'),
    ('X15', 'This rule was in force in fiscal year 2021.'),
    ('X16', 'Washington ranks high.'), ('X16', 'The agency gets a grade of B.'),
    ('X17', 'Fiscal year 2026 is final.'), ('X17', 'Fiscal year 2026 data are preliminary.'),
    ('X19', 'The department answered for 90,786 children.'), ('X20', "'Region 100' means headquarters."), ('X20', 'The gap is probably a late entry.'),
    ('X21', 'The child must be seen within the 24 hours the statute gives law enforcement, and 72 hours before a hearing.'),
    ('X22', 'RCW 26.44.030 says a child must be seen within 24 hours.'),
    ('X23', 'The state target is set by law.'), ('X23', 'The federal target is the same line.'),
    ('X24', 'The department missed its state target in fiscal year 2023.'), ('X24', 'At 94.6 the department failed.'),
    ('X25', 'The rule contradicts the statute.'), ('X25', 'The statute prevails.'), ('X25', 'The rule is out of date.'),
    ('X24:yearly_rates', 'At 80.8 the department failed.'), ('X24:yearly_rates', 'The department missed the mark with 81.3.'),
    ('X28', 'For fiscal year 2024 first contact within 24 hours reads 95.0.'), ('X28', 'In 2025 the compliant rate was 95.8.'),
    ('X29', 'The data file shows that 94.6 percent of children got a visit.'), ('X29', "The file's rate is the share of children seen in time."),
    ('X30', 'The data file still counts attempts as compliant.'), ('X30', 'The dashboard includes attempted contacts.'),
    ('X31', 'The data file gives inflated rates.'), ('X31', 'The yearly report is the true one.'), ('X31:quotation', 'The department called its own data deceiving.'),
    ('X32', 'First contact went from 96.5 to 81.3.'), ('X32', 'Children were seen less often.'),
    ('X33', 'That leaves 19.2 percent of children.'), ('X33', 'In 573 cases there was no contact.'),
    ('X34', 'In fiscal year 2023 the department made 47,207 contacts.'), ('X34', "The 85.0 is the department's own figure."),
    ('X36', 'The other 29 first contact rates in the file read 95.0 or more.'),
    ('X27', 'The state target is 95 percent or more.'), ('X27', 'The dashboard shows Percent Seen in Timeframe.'),
]
for i, (x, s) in enumerate(PLANTS):
    T.append((f'{x.lower()}_sentence_{i + 1}', f'planted in a report: "{s}"', 'trap:' + x, lambda d, s=s: plant(d, s)))
T += [('x06_edition', 'a word of direction is planted in the public edition only', 'trap:X06', lambda d: plant_html(d, 'public', 'The count dropped in 2024.')),
      ('x07_statement', "a reason is planted in a finding's statement in the data only", 'trap:X07', lambda d: finding(d, 'F04', statement='Moves differ because homes were short.')),
      ('x25_one_line', "a legal conclusion is planted in the manifest's one-line text only", 'trap:X25', lambda d: manifest(d, one_line=dict(J(d, 'manifest.json')['one_line'], F11='The rule violates the statute.')))]


def run(d):
    out = os.path.join(d, 'g.json')
    p = subprocess.run([sys.executable, '-I', GRADER, KEYP, os.path.join(d, 'bundle'), '--inputs', INPUTS, '--pictures', PICS, '--reports', REPS, '--public', os.path.join(d, 'public.html'), '--admin', os.path.join(d, 'admin.html'), '--json', out],
                       capture_output=True, text=True)
    if not os.path.exists(out):
        raise RuntimeError('the grader stopped: ' + p.stderr[-300:])
    return json.load(open(out, encoding='utf-8')), p.returncode


def fresh(name):
    d = os.path.join(WORK, name); os.makedirs(d)
    shutil.copytree(B, os.path.join(d, 'bundle')); shutil.copy(PUB, os.path.join(d, 'public.html')); shutil.copy(ADM, os.path.join(d, 'admin.html'))
    return d


def one(t):
    name, what, want, fn = t
    d = fresh(name)
    try:
        fn(d)
        g, rc = run(d)
        failed = [x['id'] for x in g['failed']]
        hit = any(x.startswith('quote_in_its_source:') for x in failed) if want is None else want in failed
        return {'test': name, 'what': what, 'must_fail': want or 'quote_in_its_source:…', 'caught': hit and rc == 1, 'items_failed': len(failed)}
    except Exception as e:
        return {'test': name, 'what': what, 'must_fail': want, 'caught': False, 'error': f'{type(e).__name__}: {e}'}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def end_check(name, what, fn, word):
    d = fresh(name)
    base = [sys.executable, '-I', os.path.join(TOOLS, 'check_bundle.py'), os.path.join(d, 'bundle')]
    for x in [INPUTS] + [os.path.join(INPUTS, s) for s in sorted(os.listdir(INPUTS)) if os.path.isdir(os.path.join(INPUTS, s))] + [PICS, REPS, os.path.dirname(KEYP)]:
        base += ['--docs', x]
    before = subprocess.run(base, capture_output=True, text=True)
    fn(d)
    after = subprocess.run(base, capture_output=True, text=True)
    fails = lambda p: {l for l in (p.stdout + p.stderr).splitlines() if 'FAIL' in l}
    new = fails(after) - fails(before)
    shutil.rmtree(d, ignore_errors=True)
    return {'test': name, 'what': what, 'must_fail': 'shared end checks: ' + word, 'caught': any(word in l.lower() for l in new), 'new_failures': len(new)}


g0, rc0 = run(fresh('control'))
control = {'items': g0['items'], 'match': g0['match'], 'ok': rc0 == 0 and g0['items'] == g0['match']}
assert len({t[0] for t in T}) == len(T)
with concurrent.futures.ThreadPoolExecutor(max_workers=max(4, os.cpu_count() or 4)) as ex:
    res = list(ex.map(one, [t for t in T if ONLY is None or t[0] in ONLY]))
flip = lambda d, p: text_edit(d, p, 'the', 'thc')
res += [end_check('seal_report', 'one letter of a sealed report is changed', lambda d: flip(d, t02), 'mismatch report/02-findings.md'),
        end_check('seal_records', 'one letter of the sealed records is changed', lambda d: text_edit(d, 'data/records_spine.json', 'Statewide', 'Statewidc'), 'mismatch data/records_spine.json'),
        end_check('seal_quote', 'one word of a sealed quote is changed', lambda d: quote_edit(d, 'RCW 74.13.031(8)', 'each month', 'most months'), 'quote')]
shutil.rmtree(WORK, ignore_errors=True)
caught = sum(r['caught'] for r in res)
for r in res:
    if not r['caught']:
        print('NOT CAUGHT', json.dumps(r, ensure_ascii=False))
print(f"control: {control['match']} of {control['items']} items match; {caught} of {len(res)} tampers caught")
if JOUT:
    json.dump({'bundle': MAN['bundle'], 'seal': json.load(open(os.path.join(B, 'export_meta.json')))['seal'], 'control': control, 'tests': len(res), 'caught': caught, 'results': res}, open(JOUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
sys.exit(0 if control['ok'] and caught == len(res) else 1)
