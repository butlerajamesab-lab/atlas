#!/usr/bin/env python3
"""Grades a sealed bundle of the foster care lane's agency part (Washington's Department of Children, Youth, and Families: its own
performance record) against its answer key.

  1. every item of the key's expected totals is checked against the bundle, whole value and type, and every total is printed in
     report 01 with its value in its own cell;
  2. the year-by-year tables of report 01 and the records are checked against the key, a second and a third path to the same numbers.
     The few rows the key does not hold are worked out here again from the pinned file (--inputs);
  3. every expected finding is there with its title, kind, edition, duty holder, law, policy, facts and must-say lines, in both editions;
  4. every expected gap is named in the key's words; the cover shows what the key requires; every input is listed;
  5. none of the key's traps appears, in the sealed files or in either edition.

What this shows: the bundle carries what the key says. It does not show that the key is right, or that the State's files are complete.
The wording traps look for patterns. They cannot catch every way of saying the same thing. The key's own sentences are set aside
before a wording trap is run, because the key uses some of the words to say what is not claimed.
Shares its reading helpers with the other graders of this lane.

Usage: python3 -I grade_foster_care_agency_key.py <key.json> <bundle_dir> [--inputs <pinned_inputs_dir>] [--pictures <dashboard_read_dir>] [--reports <first_contact_reports_dir>]
           [--public public.html] [--admin admin.html] [--json out.json]
Needs poppler's pdftotext, to find the reports' words in their .pdf pages (the builder reads them with another tool).
Exit code 0 when every item matches, 1 otherwise.
"""
import collections, csv, hashlib, html, json, os, re, subprocess, sys

a = sys.argv[1:]
def opt(name):
    if name in a:
        i = a.index(name); v = a[i + 1]; del a[i:i + 2]; return v
INPUTS, PICS, REPS, PUB, ADM, JOUT = opt('--inputs'), opt('--pictures'), opt('--reports'), opt('--public'), opt('--admin'), opt('--json')
KEYP, B = a[0], a[1]
K = json.load(open(KEYP, encoding='utf-8'))
KT, EYE = K['expected_totals'], K['read_by_eye_from_two_dashboard_pictures']
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, quotes, finds, recs, gaps, law, docs = (J('manifest.json'), J('data/quotes.json'), J('data/findings.json'), J('data/records_spine.json'),
                                             J('data/gaps.json'), J('data/law.json'), J('data/documents.json'))
REP = {n: open(os.path.join(B, 'report', n), encoding='utf-8').read() for n in sorted(os.listdir(os.path.join(B, 'report')))}
RESULTS = []
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()


def item(iid, ok, detail=''):
    RESULTS.append({'id': iid, 'ok': bool(ok), 'detail': '' if ok else str(detail)[:400]})


def squash(t):
    t = t.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\xa0', ' ')
    return re.sub(r'\s+([,;.])', r'\1', re.sub(r'\s+', ' ', t)).strip()


loose = lambda t: re.sub(r'[^a-z0-9]+', '', squash(t).lower())   # for 'is this sentence in that page': letters and digits only
strip_tokens = lambda t: re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', t)
DOC = {d['doc_id']: d for d in docs}
QT = {q['quote_id']: q for q in quotes}
LAW = {l['cite']: QT[l['quote_id']] for l in law if l.get('quote_id') in QT}
TOT = {t['id']: t['value'] for t in man['totals']}
same = lambda x, y: json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True)     # whole value and type: 0 is not false, 1 is not "1"

# ---------------------------------------------------------------- 1. totals
def named(v):
    """The bundle keeps a dictionary as a sorted list of [name, value]; the key's dictionaries are put in that form to compare."""
    return [[k, named(x)] for k, x in sorted(v.items())] if isinstance(v, dict) else v


RATELISTS = {'the_files_six_region_rates_for_first_contact_total_fy2026_sorted', 'the_files_six_region_rates_for_the_response_rate_fy2026_sorted'}
def held(v):
    """The six region rates are held in the bundle as a fingerprint only (privacy rule 2 of the key)."""
    if not isinstance(v, dict):
        return v
    return {('fingerprint_of_the_six_region_rates' if re.match(r'the_files_six_region_rates', k) else k):
            (hashlib.sha256('/'.join(x).encode()).hexdigest() if re.match(r'the_files_six_region_rates', k) else held(x)) for k, x in v.items()}


PATHS = {(g, i): t for t, g, i in man['total_paths']}
want_paths = {(g, i) for g, items in KT.items() for i in items}
item('totals:no_extra_and_none_missing', set(PATHS) == want_paths and len(PATHS) == len(man['total_paths']) == len(TOT) and set(PATHS.values()) == set(TOT), sorted(set(PATHS) ^ want_paths)[:4])
for g, items in KT.items():
    for i, v in items.items():
        got = TOT.get(PATHS.get((g, i)))
        item(f'total:{g}/{i}', got is not None and same(got, named(held(v))), f'key {v!r:.150}, bundle {got!r:.150}')


def cell(v):
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    return f'{v:,}' if isinstance(v, int) else str(v)


def shown(v):
    if isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) for x in v):
        inner = lambda x: isinstance(x, list) and x and all(isinstance(y, list) and len(y) == 2 and isinstance(y[0], str) for y in x)
        return '; '.join(f'{k}: ({shown(x)})' if inner(x) else f'{k}: {shown(x)}' for k, x in v)
    if isinstance(v, list):
        return ('; ' if v and isinstance(v[0], list) else ' / ').join(shown(x) for x in v)
    return cell(v)


cells_of = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
TROWS = {}
for l in REP['01-record.md'].split('\n'):
    if l.startswith('|'):
        c = cells_of(l)
        m = re.search(r'\((T\d+[A-Z]+)\)$', c[0])
        if m and len(c) == 5:
            TROWS.setdefault(m.group(1), []).append(c)
for tid, v in TOT.items():
    rows = TROWS.get(tid, [])
    item('total_printed:' + tid, len(rows) == 1 and rows[0][1] == shown(v), 'row missing in report 01, or its value cell is not the value')

# ---------------------------------------------------------------- 2. the tables of report 01 and the records
TAB, cur = {}, None
for l in REP['01-record.md'].split('\n'):
    if l.startswith('## '):
        cur = l[3:].strip(); TAB[cur] = []
    elif cur and l.startswith('|') and not re.fullmatch(r'\|[-|\s]+\|', l):
        TAB[cur].append(cells_of(l))
body = lambda title: [r[:-1] for r in TAB.get(title, [[]])[1:]]
FILE = []
if INPUTS:
    with open(os.path.join(INPUTS, 'opendata', next(f for f in os.listdir(os.path.join(INPUTS, 'opendata')) if f.startswith('642c-ux29') and f.endswith('.csv'))), encoding='utf-8-sig', newline='') as fh:
        FILE = list(csv.DictReader(fh))
n_ = lambda s: int(float(s))
REGION = re.compile(r'Region [1-6]$')
c_ = lambda xs: [cell(x) for x in xs]
T2, T3, T5, T6, T7, T8, T9, T10, T13 = (KT[k] for k in KT if re.match(r'T(02|03|05|06|07|08|09|10|13)_', k))
T4, T14, T1, T19, T20, T21 = (KT[next(k for k in KT if k.startswith(p))] for p in ('T04_', 'T14_', 'T01_', 'T19_', 'T20_', 'T21_'))
YRS, KINDS3, PARTS = T19['by_fiscal_year'], ('CPS-FAR', 'CPS-Investigation', 'CPS-Risk Only'), ('within', 'attempted', 'late_or_none')
yearly = lambda y, k: YRS[y][k][0] if y in YRS else 'no yearly report read'
RRM = 'CPS Response Rate by Population per 1000'


def region_sum(m, y):
    x = [r for r in FILE if r['metric'] == m and r['year'] == y and REGION.match(r['category'])]
    assert len(x) == 6, (m, y, len(x))
    return [sum(n_(r['numerator']) for r in x), sum(n_(r['denominator']) for r in x)]


OUTCOMES = ('Placement', 'Re-Referral', 'Neither')
SEVW = {**T4['maltreatment_in_out_of_home_care_statewide'], 'Licensed Foster Homes Monitored': T4['licensed_foster_homes_monitored_statewide'], 'Recurrence of Maltreatment': T4['recurrence_of_maltreatment_statewide']}
WANT = {
    'First contact after a report, statewide': [[y] + [x for k in ('24 Hours', '72 Hours', 'Total') for x in c_(v[k]) + ([yearly(y, k)] if k != 'Total' else [])] for y, v in T2['by_fiscal_year'].items()],
    "First contact in the department's two publications": [[y] + v['24 Hours'] + [T19['state_target_as_printed'][y][0]] + v['72 Hours'] + [T19['state_target_as_printed'][y][1]] for y, v in YRS.items()],
    'First contact in calendar year 2023, from the 2025 Annual Progress and Services Report': [[k, cell(T20[k]['total'])] + [x for p in PARTS for x in c_(T20[k][p])] for k in KINDS3]
    + [['Three kinds added here', cell(T20['three_types_added']['total']), cell(T20['three_types_added']['within']), T20['worked_out_percent_of_total']['within'], cell(T20['three_types_added']['attempted']),
        T20['worked_out_percent_of_total']['attempted'], cell(T20['three_types_added']['late_or_none']), 'not worked out']],
    'Monthly visits, statewide': [[y] + c_(v) for y, v in T3['by_fiscal_year'].items()],
    'Calls and accepted intakes, statewide': [[y] + c_(v) for y, v in T6['screened_in']['by_fiscal_year'].items()],
    'Children in out-of-home care, statewide, from the performance file': [[y] + c_(v[k] for k in ('Entry', 'Exit', 'Single Point in Time', 'Any 1+ Days')) for y, v in T7['performance_file_by_fiscal_year'].items()],
    "The same count in the department's two files": [[y, cell(T7['performance_file_by_fiscal_year'][y]['Single Point in Time']), cell(T7['other_file']['point_in_time'][y]), cell(T7['other_file_less_performance_file'][y])] for y in T7['fiscal_years_in_both_files']],
    'Placement moves per 1,000 days in placement, statewide': [[s, y] + c_(v) for s, ys in T5['by_setting'].items() for y, v in ys.items()],
    'Certified kin, statewide': [[y] + c_(v) for y, v in T8['by_fiscal_year'].items()],
    "Median length of stay, under the file's own labels": [[k] + list(dict(sorted(v.items())).values()) for k, v in T9['median_length_of_stay'].items()],
    "Reentry, under the file's own labels": [[k] + list(dict(sorted(v.items())).values()) for k, v in T9['reentry'].items()],
    'What followed an intake, statewide, from the Safe Reduction file': [[y, cell(v['All Outcomes'][0])] + [x for k in OUTCOMES for x in c_(v[k])] for y, v in T10['by_fiscal_year'].items()],
    "The file's 24 measures, and how many rows each has for one year and category": [[m, cell(n)] + c_(T4['by_measure'][m]) + [cell(T14['by_measure'].get(m, 0))] for m, n in T1['rows_by_measure'].items()],
    'Measures with several statewide rows for one year: lowest and highest': [[m, y] + c_(v[:3]) for m, ys in SEVW.items() for y, v in ys.items()],
    'The statewide row beside the six region rows added': [[m] + c_(v) for m, v in T13['measures_with_numerators'].items()] + [[m + ' (one number)', cell(v[0]), cell(v[1]), 'one number only'] for m, v in T13['out_of_home_counts'].items()],
}
for title, want in WANT.items():
    got = body(title)
    item('table:' + title, sorted(got) == sorted(want) and len(want) > 0, f'rows that differ: {[r for r in got if r not in want][:2]} / missing {[r for r in want if r not in got][:2]}')
rt = body('The response rate, and what its Total row holds')
rr_key = T6['response_rate']['by_fiscal_year']
item('table:The response rate, Total row', [r[:4] for r in rt] == [[y] + c_(v) for y, v in rr_key.items()], 'the Total cells differ from the key')
if FILE:
    r100 = {r['year']: [n_(r['numerator']), n_(r['denominator']), r['rate']] for r in FILE if r['metric'] == RRM and r['category'] == 'Region 100'}
    ok = all(r[4:] == c_(region_sum(RRM, r[0]) + r100[r[0]]) for r in rt) and len(rt) == len(r100) == 10
    item('table:The response rate, the rows the key does not hold, counted here from the file', ok, 'the six regions added or Region 100 differ from the file')
else:
    item('table:The response rate, the rows the key does not hold, counted here from the file', False, '--inputs was not given')
r26 = next((r for r in rt if r[0] == '2026'), [''] * 9)
item('table:The response rate, fiscal year 2026 against the key', r26[4:] == c_(T13['response_rate']['fiscal_year_2026']['six regions added'] + T13['response_rate']['fiscal_year_2026']['Region 100']), r26)
item('tables:no_other', set(TAB) == set(WANT) | {'Every counted value, for checking', 'The response rate, and what its Total row holds', "What the department's two dashboard pictures say, read by eye", 'Where the rule and the statute are set side by side', 'The pinned sources'}, 'report 01 has a table this grader does not check')

stream = lambda s: [r['fields'] for r in recs if r['stream'] == s]
by = lambda s, key, cols: sorted([f[key]] + [f[x] for x in cols] for f in stream(s))
PFX = 'dcyf_performance_'
RECS = {
    PFX + 'first_contact_statewide': ('Fiscal Year', [f'{k}: {x}' for k in ('24 Hours', '72 Hours', 'Total') for x in ('Compliant', 'Total Required', 'Compliant Rate (as printed)', "The Yearly Report's Rate For The Same Year") if k != 'Total' or x[0] != 'T' or x == 'Total Required'], WANT['First contact after a report, statewide']),
    PFX + 'monthly_visits_statewide': ('Fiscal Year', ['Months with Made Visits', 'Months Required', 'Met Rate (as printed)'], WANT['Monthly visits, statewide']),
    PFX + 'screened_in_statewide': ('Fiscal Year', ['Accepted Intake', 'Calls', 'Screened in Rate (as printed)'], WANT['Calls and accepted intakes, statewide']),
    PFX + 'response_rate_statewide': ('Fiscal Year', ['Accepted Victims', 'Estimated Population', 'CPS Response Rate (as printed)'], [[y] + c_(v) for y, v in rr_key.items()]),
    PFX + 'certified_kin_statewide': ('Fiscal Year', ['Licensed Kin Provider Count', 'Total Kin Provider Count', 'Certified Kin Rate (as printed)'], WANT['Certified kin, statewide']),
    PFX + 'out_of_home_care_statewide': ('Fiscal Year', ['Entry', 'Exit', 'Single Point in Time', 'Any 1+ Days'], WANT['Children in out-of-home care, statewide, from the performance file']),
    'dcyf_out_of_home_care_single_point_in_time_older_file': ('State Fiscal Year', ['Performance File, Single Point in Time', 'Children In Out-Of-Home Care On The Last Day', 'Older File Less Performance File'], WANT["The same count in the department's two files"]),
    PFX + 'file_measures': ('Measure (as the file prints it)', ['Rows In The File', 'Pairs Of Year And Category With One Row', 'Pairs With Several Rows', 'Pairs Whose Several Rows Differ', 'Numerators Or Denominators From 0 To 9 (counted, not shown)'],
                            WANT["The file's 24 measures, and how many rows each has for one year and category"]),
    PFX + 'measures_with_several_rows_statewide': ('Measure (as the file prints it)', ['Fiscal Year', 'Rows For The Year', 'Lowest Rate In Any Row (as printed)', 'Highest Rate In Any Row (as printed)'],
                                                   WANT['Measures with several statewide rows for one year: lowest and highest']),
    PFX + 'placement_moves_statewide': ('Measure (as the file prints it)', ['Fiscal Year', 'Placement Moves', 'Days in Placement', 'Placement Moves Per 1000 Days (as printed)'],
                                        [['Placement Moves Per 1000 days in Placement:' + r[0]] + r[1:] for r in WANT['Placement moves per 1,000 days in placement, statewide']]),
    'dcyf_safe_reduction_outcomes_statewide': ('State Fiscal Year', ['All Outcomes: Intakes'] + [f'{k}: {x}' for k in OUTCOMES for x in ('Intakes', 'Percentage (as printed)')],
                                               [[re.sub('^FY', '', r[0])] + r[1:] for r in WANT['What followed an intake, statewide, from the Safe Reduction file']]),
}
for s, (key, cols, want) in RECS.items():
    try:
        got = by(s, key, cols)
        got = [[re.sub('^FY', '', r[0])] + r[1:] for r in got] if s.startswith('dcyf_safe') else got
        item('records:' + s, got == sorted(want), f'differs: {[r for r in got if r not in want][:2]}')
    except KeyError as e:
        item('records:' + s, False, f'a field is missing: {e}')
YF = ('Yearly Report Rate (as printed)', 'Data File Compliant Rate (as printed)', 'Data File Less Yearly Report (points)', 'State Target (as the yearly report prints it)')
item('records:first_contact_two_publications', by('dcyf_first_contact_yearly_report_beside_data_file', 'Fiscal Year', [f'{k}: {x}' for k in ('24 Hours', '72 Hours') for x in YF]) == sorted(WANT["First contact in the department's two publications"]), 'differs from the key')
CF = ['Total'] + [x for p in ('IFF Within Timeframe', 'Attempted IFF Within Timeframe', 'Late IFF/No or Attempted IFF') for x in (p, p + ': Percent (as printed)')]
item('records:calendar_2023', by('dcyf_federal_report_first_contact_calendar_year_2023', 'Kind Of Case (as printed)', CF) == sorted(WANT['First contact in calendar year 2023, from the 2025 Annual Progress and Services Report'][:3]), 'differs from the key')
item('records:case_review', by('dcyf_federal_report_case_review_calendar_year_2023', 'Calendar Year', ['Cases Timely', 'Cases Reviewed', 'Percent (as printed)']) == [['2023'] + c_(T20['case_review_calendar_2023'])], 'differs from the key')
los = {(f['Measure (as the file prints it)'], f['Label (as the file prints it)']): {m.group(1): v for k, v in f.items() if (m := re.match(r'Fiscal Year (\d{4}) \(as printed\)', k))} for f in stream(PFX + 'length_of_stay_and_reentry_by_label')}
item('records:length_of_stay_and_reentry', los == {(m, k): v for m, t in (('Median Length of Stay', T9['median_length_of_stay']), ('Reentry', T9['reentry'])) for k, v in t.items()}, 'the label records differ from the key')
adds = {f['Measure (as the file prints it)']: f for f in stream(PFX + 'statewide_row_beside_six_regions_added')}
AD = 'Fiscal Years In Which The Six Region Rows Add To The Statewide Row'
item('records:statewide_row_beside_six_regions', set(adds) == set(T13['measures_with_numerators']) | set(T13['out_of_home_counts'])
     and all([adds[m]['Fiscal Years With Rows'], adds[m][AD + ': Numerator'], adds[m][AD + ': Denominator']] == c_(v) for m, v in T13['measures_with_numerators'].items() if m in adds), 'the regions-added records differ from the key')

# the dashboard words, read by eye: every cell against the key's own reading
PB = {'Timely CPS Response': EYE['timely_cps_response'], 'CPS Response Rate': EYE['cps_response_rate']}
dash = body("What the department's two dashboard pictures say, read by eye")
for head, e in PB.items():
    rows = {r[1].replace(' (read by eye)', ''): r[2] for r in dash if r[0] == head}
    want = {'Workbook': e['workbook'], 'Tab Shown': e['tab_shown'], 'Heading': e['heading'], 'Text On The Picture': e['text'], 'Data Last Updated, As Printed': e['data_last_updated']}
    if 'axis_label' in e:
        want.update({'Axis Label': e['axis_label'], 'Line Drawn On Both Charts': e['line_drawn_on_both_charts'], 'Label Of The Scale Under The Map': e['scale_under_the_map']['label'],
                     'Scale Runs From And To': f"{e['scale_under_the_map']['from']} to {e['scale_under_the_map']['to']}"})
    else:
        want['Chart Title'] = e['chart_titles'][0]
    item('dashboard:' + head, {k: squash(v) for k, v in rows.items() if k != 'Not Read'} == {k: squash(v) for k, v in want.items()}, f'{rows}')
    item(f'dashboard:{head}:marked_read_by_eye', all('(read by eye)' in r[1] or r[1] == 'Not Read' for r in dash if r[0] == head) and len(rows) == len(want) + 1, 'a dashboard row is not marked')
dr = [r for r in recs if r['stream'] == 'dcyf_dashboard_picture_read_by_eye']
item('dashboard:records_marked', len(dr) == 2 and all('read by eye from a picture saved on 2026-12-23' in r['fields']['How Read'] and 'not a machine count' in r['fields']['How Read']
     and all('(read by eye)' in k or k in ('How Read', 'Not Read', 'Six Rates On The Map') for k in r['fields']) for r in dr), 'a dashboard record is not marked')
T18 = KT['T18_dashboard_pictures']
if PICS:
    zips = {sha_f(os.path.join(PICS, f)): os.path.getsize(os.path.join(PICS, f)) for f in os.listdir(PICS) if f.endswith('.zip')}
    item('dashboard:pictures_on_disk', zips == {v['zip_sha256']: v['zip_bytes'] for v in T18.values()}, 'the pictures given are not the pinned ones')

# ---------------------------------------------------------------- 3. findings
SEC, cur = {}, None
for l in REP['02-findings.md'].split('\n'):
    if l.startswith('## '):
        cur = l[3:].strip(); SEC[cur] = []
    elif cur:
        SEC[cur].append(l)
FID, FBY = man['finding_ids'], {f['finding_id']: f for f in finds}
SP = {r['record_id']: r for r in recs}


def html_lines(p, cover_only=False):
    """The edition as lines of text, one per paragraph, list item, heading or table row. The cover is what comes before the synopsis page."""
    t = open(p, encoding='utf-8').read()
    if cover_only:
        t = t.partition('<div class="synopsispage">')[0]
    t = re.sub(r'(?is)<(style|title)\b.*?</\1>', ' ', t)
    t = re.sub(r'(?i)<wbr>', '', re.sub(r'(?i)</?q>', '"', t))   # a quoted run keeps its quotation marks; a long address is one word again
    t = re.sub(r'(?i)<tr>', '\n| ', t)                          # a table row starts with a bar, as in the reports
    t = re.sub(r'(?i)</(p|li|h1|h2|h3|tr|div|pre|table|ul)>', '\n', t)
    return [squash(html.unescape(re.sub(r'<[^>]+>', ' ', x))) for x in t.split('\n') if squash(re.sub(r'<[^>]+>', ' ', x))]


ED = {nm: html_lines(p) for nm, p in (('public', PUB), ('admin', ADM)) if p}
COVER = {nm: html_lines(p, True) for nm, p in (('public', PUB), ('admin', ADM)) if p}
EDL = {nm: [loose(x) for x in lines] for nm, lines in ED.items()}
has = lambda nm, s: any(loose(s) in x for x in EDL[nm])
value_text = lambda v: ' / '.join(value_text(x) for x in v) if isinstance(v, list) else cell(v)
SRC = {}


def source(doc_id):
    if doc_id not in SRC and DOC[doc_id]['file_name'].endswith('.pdf'):
        p = os.path.join(REPS or '', DOC[doc_id]['file_name'])
        flow = [subprocess.run(['pdftotext', *way, p, '-'], capture_output=True, text=True).stdout for way in ([], ['-layout'], ['-raw'])] if REPS and os.path.isfile(p) else []
        SRC[doc_id] = '|'.join(loose(x) for x in flow)
    if doc_id not in SRC and INPUTS:
        hit = [os.path.join(r, f) for r, _, fs in os.walk(INPUTS) for f in fs if f == os.path.basename(DOC[doc_id]['file_name'])]
        raw = open(hit[0], 'rb').read().decode('utf-8-sig', 'replace') if hit else ''
        raw = json.dumps(json.loads(raw), ensure_ascii=False).replace('\\n', ' ').replace('\\"', '"') if hit and hit[0].endswith('.json') else raw
        SRC[doc_id] = loose(html.unescape(re.sub(r'(?s)<[^>]+>', ' ', re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', raw))))
    return SRC.get(doc_id, '')


for q in quotes:
    nm = next((l['cite'] for l in law if l.get('quote_id') == q['quote_id']), q['quote_text'][:40])
    pieces = [q['quote_text']] if loose(q['quote_text']) in source(q['doc_id']) else [x for x in re.split(r'(?<=[.;:])\s', q['quote_text']) if x]
    item('quote_in_its_source:' + nm + ':' + q['quote_id'][:8], bool(INPUTS) and all(loose(x) in source(q['doc_id']) for x in pieces), 'the quote, or a sentence of it, is not in the pinned file')

for kf in K['expected_findings']:
    n = kf['id']
    f = FBY.get(FID.get(n))
    item(f'finding:{n}:present', f is not None, 'not in the bundle')
    if f is None:
        continue
    sec = SEC.get(kf['title'])
    item(f'finding:{n}:title', f.get('title') == kf['title'] and sec is not None, f"bundle title {f.get('title')!r}")
    item(f'finding:{n}:kind', f.get('kind_in_the_answer_key') == kf['kind'], f.get('kind_in_the_answer_key'))
    item(f'finding:{n}:duty_holder', f.get('duty_holder') == kf['duty_holder'], f.get('duty_holder'))
    item(f'finding:{n}:edition', (f.get('visibility') or 'public') == kf['edition'] == f.get('edition'), f"bundle {f.get('visibility')!r}/{f.get('edition')!r}")
    ents = {SP[r]['entity_id'] for r in f['record_ids'] if r in SP}
    item(f'finding:{n}:count_is_distinct_entities', f['count'] == len(ents) and len(ents) > 0, f"count {f['count']}, entities {len(ents)}")
    item(f'finding:{n}:status_and_not_shown', f.get('status') in ('found', 'candidate') and len(f.get('not_shown') or []) >= 2, f.get('status'))
    if sec is None:
        continue
    lines = [squash(strip_tokens(x)) for x in sec]
    for c in kf['law']:
        item(f'finding:{n}:law:{c}', any(x.startswith(f'- {c}: "') for x in lines) and LAW.get(c, {}).get('quote_id') in f['law_quote_ids'], 'the cite is not quoted in the finding')
    if not kf['law']:
        item(f'finding:{n}:law:none', '- No section of law is quoted for this finding.' in lines and not f['law_quote_ids'], 'the finding should say no law is quoted')
    for p in kf.get('policy') or []:
        at = lines.index("### What the department's policy says") if "### What the department's policy says" in lines else -1
        item(f'finding:{n}:policy:{p}', at >= 0 and f'- {p}.' in lines[at:] and any(x.startswith('- "') for x in lines[at:lines.index('### What the record shows')]), 'the policy is not named and quoted under its own heading')
    at = lines.index('### What the record shows'); end = lines.index('### What this does and does not say')
    facts = [x for x in lines[at + 1:end] if x]
    beside = [x for x in facts if x.startswith('_')]           # one note may stand under the facts of F01: the yearly report's rate beside the file's
    facts = [x for x in facts if not x.startswith('_')]
    if n == 'F01':
        item('finding:F01:yearly_rate_beside_the_file_s', len(beside) == 1 and T2['by_fiscal_year']['2023']['24 Hours'][2] in beside[0] and YRS['2023']['24 Hours'][0] in beside[0] and 'yearly report' in beside[0], beside)
        for nm in ED:
            item(f'finding:F01:yearly_rate_beside_the_file_s:{nm}', bool(beside) and has(nm, beside[0].strip('_')), 'missing from the edition')
    else:
        item(f'finding:{n}:no_other_note', not beside, beside)
    for label, v in kf['facts'].items():
        want = squash(f'- {label}: {value_text(v)}.')
        item(f'finding:{n}:fact:{label}', want in facts, f'no line "{want}"')
    item(f'finding:{n}:facts:no_extra', len(facts) == len(kf['facts']), f"{len(facts)} fact lines, the key has {len(kf['facts'])}")
    says = [loose(x[2:]) for x in lines[end:] if x.startswith('- ')]
    for i, s in enumerate(kf['must_say'], 1):
        item(f'finding:{n}:must_say:{i}', loose(s) in says, s[:120])
    for nm in ED:
        item(f'finding:{n}:{nm}_edition', has(nm, kf['title']) and all(has(nm, s) for s in kf['must_say']) and all(has(nm, f'{x}: {value_text(v)}') for x, v in kf['facts'].items()), f'missing from the {nm} edition')
order = [l[3:].strip() for l in REP['02-findings.md'].split('\n') if l.startswith('## ')]
title = {f['id']: f['title'] for f in K['expected_findings']}
item('findings:F12_directly_after_F01', order.index(title['F12']) == order.index(title['F01']) + 1 if {title['F01'], title['F12']} <= set(order) else False, order[:3])
for nm in ED:
    c = [x for x in COVER[nm] if re.sub(r' \((found|candidate)\)$', '', x) in title.values()]
    item(f'cover:{nm}:F12_directly_after_F01', len(c) == 12 and c[1].startswith(title['F12']) and c[0].startswith(title['F01']), c[:2])
words = [squash(strip_tokens(x)) for x in SEC.get(title['F12'], [])]
said = words[words.index("### What the department's reports say"):words.index('### What the record shows')] if "### What the department's reports say" in words else []
for y, v in YRS.items():
    for h, k in (('24', '24 Hours'), ('72', '72 Hours')):
        w = [x for x in said if x.startswith(f'- Report for fiscal year {y}, the {h}-hour line: "')]
        item(f'finding:F12:report_line:{y}:{h}', len(w) == 1 and w[0].endswith(f' {v[k][0]}%"') and ('no longer counted as compliant' in w[0]) == (h == '24' and int(y) > 2022), w)
item('findings:no_extra', {FID[k['id']] for k in K['expected_findings'] if k['id'] in FID} == set(FBY), 'the bundle holds a finding the key does not expect')

# ---------------------------------------------------------------- 4. gaps, cover, inputs
GBY = {g['gap_id']: g for g in gaps}
r3 = [squash(strip_tokens(x)) for x in REP['03-gaps-and-conflicts.md'].split('\n')]
for kg in K['expected_gaps_must_name']:
    g = GBY.get(man['gap_ids'].get(kg['id']))
    item(f"gap:{kg['id']}:in_bundle", g is not None and g['named_as'] == kg['gap'], "not in data/gaps.json in the key's words")
    item(f"gap:{kg['id']}:in_report_03", f"- {kg['id']}. {squash(kg['gap'])}" in r3, 'not in report 03 as its own line')
    for nm in ED:
        if g is not None:
            item(f"gap:{kg['id']}:{nm}_edition", has(nm, kg['gap']) and any(loose(g['required_item']) == loose(x) for x in COVER[nm]), 'not in the edition, or not on its cover')
item('gaps:no_extra', len(gaps) == len(K['expected_gaps_must_name']), f'{len(gaps)} gaps in the bundle')

pin = man['pinned_inputs']
for nm in ED:
    cover = ' '.join(COVER[nm])
    item(f'cover:{nm}:title', K['cover_page']['title'] in COVER[nm], 'title')
    item(f'cover:{nm}:pin_date', '2026-12-23' in cover and man['scope']['sources_pinned_on'] == '2026-12-23', 'the date the sources were saved')
    item(f'cover:{nm}:file_updated', f"rows were last updated on {KT['T01_performance_file']['rows_updated_utc_date']}" in cover, 'the date the performance file was last updated')
    item(f'cover:{nm}:inputs_bytes_sha256', f"{pin['files']} official files" in cover and f"{pin['bytes']:,} bytes" in cover and 'sha256' in cover, 'count of inputs with bytes and sha256')
    item(f'cover:{nm}:draft_nothing_sent', 'draft, not a notice' in cover.lower() and 'nothing here has been sent' in cover, 'DRAFT, not a notice, nothing sent')
    item(f'cover:{nm}:no_score_rank_or_cause', 'No score, rank or rating is given, no cause is stated' in cover, 'no score, rank or statement of cause')
    item(f'cover:{nm}:read_by_eye', "two pictures of the department's dashboards, saved on 2026-12-23" in cover and 'were read by eye' in cover, 'the dashboard words were read by eye, with the date')
    item(f'cover:{nm}:two_first_contact_rates', 'For fiscal years 2023 to 2025 the department has published two different first contact rates for the same years' in cover and 'the other stands with it' in cover, 'the two first contact rates')
    item(f'cover:{nm}:reports', f"{T21['files']} of the department's reports" in cover and f"{sum(v[0] for v in T21['bytes_and_sha256'].values()):,} bytes" in cover, 'the six reports with their bytes')
    item(f'cover:{nm}:edition_named', ('Public edition' if nm == 'public' else 'Admin edition') in cover, 'edition')
if len(ED) == 2:
    plain = lambda nm: [x for x in ED[nm] if not re.search(r'(?i)(public|admin) edition', x)]
    item('editions:same_lines', plain('public') == plain('admin'), 'the two editions differ, though nothing is held')

keydir = os.path.dirname(os.path.abspath(KEYP))
plist = [l.split('\t') for l in open(os.path.join(keydir, 'pinned_inputs_agency_sha256.txt'), encoding='utf-8').read().splitlines()[1:] if l.strip()]
src = TAB.get('The pinned sources', [])
item('inputs:every_one_listed_with_bytes_and_sha256', len(plist) == pin['files'] == KT['inputs']['files_in_receipt'] and all(any(c[0] == rel and c[1] == f'{int(size):,}' and c[2] == sha for c in src) for rel, sha, size in plist),
     'a pinned input is not listed in report 01 with its bytes and sha256')
item('inputs:pictures_listed', all(any(c[1] == f"{v['zip_bytes']:,}" and c[2] == v['zip_sha256'] for c in src) for v in T18.values()), 'a dashboard picture is not listed')
item('inputs:reports_listed', all(any(c[:3] == [f, f'{v[0]:,}', v[1]] for c in src) for f, v in T21['bytes_and_sha256'].items()), 'a report is not listed in report 01 with its bytes and sha256')
item('inputs:reports_on_disk', bool(REPS) and all(os.path.isfile(os.path.join(REPS, f)) and [os.path.getsize(os.path.join(REPS, f)), sha_f(os.path.join(REPS, f))] == v for f, v in T21['bytes_and_sha256'].items()), 'the reports given are not the pinned ones, or --reports was not given')
item('inputs:reports_receipt_is_a_document', any(d['doc_id'] == T21['receipt_sha256'] for d in docs), 'the receipt of the reports is not a document of the bundle')
item('inputs:receipt_is_a_document', any(d['doc_id'] == pin['receipt_sha256'] == KT['inputs']['receipt_sha256'] for d in docs), 'the receipt is not a document of the bundle')
if INPUTS:
    bad, size = 0, 0
    for rel, sha, _ in plist:
        p = os.path.join(INPUTS, rel)
        if not os.path.isfile(p) or sha_f(p) != sha:
            bad += 1
        else:
            size += os.path.getsize(p)
    item('inputs:files_on_disk_match_the_pinned_list', bad == 0 and size == pin['bytes'], f'{bad} files differ; bytes {size:,}')
item('key:is_the_bundle_s_key', man['key'] == os.path.basename(KEYP) and any(d['doc_id'] == sha_f(KEYP) for d in docs), 'the bundle was built with another key')

# ---------------------------------------------------------------- 5. traps
KEYS_OWN = {loose(s) for f in K['expected_findings'] for s in [f['title'], *f['must_say'], *(f'{x}: {value_text(v)}' for x, v in f['facts'].items())]} | {loose(g['gap']) for g in K['expected_gaps_must_name']} | \
           {loose(f"{g['id']}. {g['gap']}") for g in K['expected_gaps_must_name']}
own = lambda l: loose(re.sub(r'^- ', '', l)) in KEYS_OWN
unquoted = lambda s: re.sub(r'"[^"]*"', '""', s)      # a sentence of law, rule or policy in quotation marks is not this record's own statement
PROSE = []                                            # (where, line) for every line a reader sees: the reports and both editions
for n, t in REP.items():
    PROSE += [(n, squash(strip_tokens(x))) for x in t.split('\n') if x.strip()]
for nm, lines in ED.items():
    PROSE += [(nm + ' edition', squash(strip_tokens(x))) for x in lines]
DATA = []                                             # every record, finding, gap, quote and total, one line each
for n, xs in (('records', recs), ('findings', finds), ('gaps', gaps), ('quotes', quotes), ('totals', man['totals'])):
    DATA += [(n, json.dumps(x, ensure_ascii=False)) for x in xs]
DATA += [('manifest', json.dumps({k: v for k, v in man.items() if k != 'totals'}, ensure_ascii=False))]
WORDROW = re.compile(r'^\| (Words|More words) in the saved law, rule and policy: .*\((T11|T15)[A-Z]+\) ')      # the rows that list counted phrases of the law, the rule and the policies
DASHROW = re.compile(r'^\| (Timely CPS Response|CPS Response Rate) (\| )?[^|]*\(read by eye\) ')
MINE = [(w, unquoted(l)) for w, l in PROSE if not own(l) and not WORDROW.search(l) and not DASHROW.search(l)]
FMINE = [('data/findings.json', unquoted(f['statement'])) for f in finds] + [('manifest one_line', unquoted(x)) for x in man['one_line'].values()]


def trap(xid, hits):
    hits = list(hits)
    item('trap:' + xid, not hits, f'{len(hits)} places: ' + ' || '.join(f'{w}: {l[:170]}' for w, l in hits[:3]))


def X(pat, but=None, lines=None):
    return [(w, l) for w, l in (lines or MINE + FMINE) if re.search(pat, l, re.I) and not (but and re.search(but, l, re.I))]


# X01: field names only (the blocked-name list is run by the shared end check 9)
trap('X01', [('records', k) for r in recs for k in r['fields'] if re.search(r"(?i)\b(child|parent|reporter|caseworker|family member|foster parent|caregiver|relative|victim)('s|s')? (full |first |last |own )?names?\b|\bnames? of (the |a )?(child|parent|reporter|caregiver|caseworker|foster parent)", k)])
trap('X02', X(r'(98\.2|met rate|visit rate|7,266)[^|]*\b(95 percent|95%|federal)|\b(meets?|met|exceed(s|ed)?|satisf(y|ies|ied)|compl(y|ies|ied)|miss(es|ed)?|fail(s|ed)?)\b[^.]{0,60}\b(federal|95 percent)'))
trap('X03', X(r'\b(child(ren)?|visits?|months?)\b[^.]{0,60}\b(unseen|unvisited|not seen|not visited|never (seen|visited)|at risk|harmed|missed)\b', r'^(- )?any count of children harmed in care \(G06\)\.$'))
trap('X04', X(r"'?compliant'? (means|is defined as|refers to|stands for)|\bcompliant (first )?(contacts?|visits?) (is|are|was|were) (made|seen)\b")
     + X(r'percent seen in timeframe|face-to-face contact|\bseen (within|in time|on time)\b', r'dashboard|read by eye|the statute says a private and individual face-to-face visit|IFF is the initial face-to-face contact; CW is child welfare'))
trap('X05', X(r'\baverag(e|ed|es|ing)\b|\bmean of\b|\brows (add up|sum) to\b|\bthe value (is|for)\b', r'never added or averaged|not added or averaged'))
trap('X06', X(r'\b(rose|risen|rising|fell|fallen|grew|grown|shrank|shrunk|improv(ed|es|ing|ement)|worsen(ed|s|ing)|increas(e[sd]?|ing)|decreas(e[sd]?|ing)|declin(e[sd]?|ing)|dropp(ed|ing)|climb(ed|ing)|better|worse|up from|down from)\b'))
trap('X07', X(r'\b(because|due to|as a result( of)?|driven by|caused( by)?|led to|resulted (in|from)|owing to|thanks to)\b'))
LABELS = r"(AI/AN|Asian/PI|Black|Hispanic|White|Multi-Unknown)"
trap('X08', X(LABELS + r'\b[^|]{0,80}\b(higher|lower|longer|shorter|better|worse|over-?represented|under-?represented|more likely|less likely)\b|\bdisparit(y|ies)\b|\bdisproportionate(ly)?\b'))
trap('X09', X(r'\b(congregate care|kinship care|non-kinship foster care)\b[^.|]{0,80}\b(operated|run|owned|provided|licensed) by\b|\b(congregate care|kinship care|non-kinship foster care)\b[^|]{0,80}\b(LLC|Inc)\b'))
PMF = {'Area', 'Days in Placement', 'Fiscal Year', 'Measure (as the file prints it)', 'Placement Moves', 'Placement Moves Per 1000 Days (as printed)'}
item('trap:X09:records', all(set(f) == PMF and f['Area'] == 'Statewide' for f in stream(PFX + 'placement_moves_statewide')), 'a placement move record holds another field or area')
trap('X10', X(r'\b(maltreatment|recurrence|placement moves?|moves per)\b[^.|]{0,120}\b(national|federal|nationwide|standard)\b|\b(national|federal|nationwide)\b[^.|]{0,80}\b(maltreatment|recurrence|placement moves?|moves per)\b'))
sums = set()
for y, v in T10['by_fiscal_year'].items():
    s = T6['screened_in']['by_fiscal_year'][y[2:]]
    for p in v.values():
        sums |= {p[0] + s[0], p[0] + s[1], abs(p[0] - s[0]), abs(p[0] - s[1])}
known = {x for t in TOT.values() for x in re.findall(r'\d+', json.dumps(t))}
sums = {f'{x:,}' for x in sums if x > 999 and str(x) not in known}
trap('X11', [(w, l) for w, l in PROSE + DATA for x in re.findall(r'(?<![\d,])\d{1,3}(?:,\d{3})+(?![\d,])', l) if x in sums] + X(r'\b(both files|two files|together|combined)\b[^.|]{0,60}\bintakes\b', r'never combined'))
item('trap:X11:sums_tested', len(sums) >= 40, f'{len(sums)} sums tested')
trap('X12', X(r'\b(count|counts|file|figure|number)\b[^.|]{0,60}\b(is|are|was|were) (the )?(correct|right|final|wrong|accurate|inaccurate|mistaken)( one)?\b', r'neither count is'))
# X13: no region or age row, no number below 10
trap('X13', [(w, l) for w, l in PROSE + DATA if re.search(r'\bRegion [1-7]\b|\bRegions? (one|two|three|four|five|six|seven)\b|\b(age|ages|aged) \d+(?! ?-17)\b', l, re.I)])
if FILE:
    state = {(r['numerator'], r['denominator'], r['rate']) for r in FILE if r['category'] in ('State Wide', 'State-Wide', 'Total', 'Region 100')}
    hide = {(r['numerator'], r['denominator'], r['rate']) for r in FILE if r['numerator'].strip() and r['denominator'].strip()} - state
    forms = {sep.join([cell(n_(x)), cell(n_(y)), z]) for x, y, z in hide for sep in (' | ', ' / ')}
    text_all = '\n'.join(l for _, l in PROSE + DATA)
    grams = {m for m in re.findall(r'(?=(?<![\d,.])(\d[\d,]* \| \d[\d,]* \| \d+(?:\.\d+)?)(?!\d))', text_all)} | {m for m in re.findall(r'(?=(?<![\d,.])(\d[\d,]* / \d[\d,]* / \d+(?:\.\d+)?)(?!\d))', text_all)}
    item('trap:X13:region_and_age_rows', len(forms) > 2000 and not (forms & grams), f'{len(forms)} row forms tested; printed: {len(forms & grams)}')
else:
    item('trap:X13:region_and_age_rows', False, '--inputs was not given')
SMALLOK = r'Years|Pairs|Rows|From 0 To 9|Region Rows|Subsection|Times|Less Performance|Rate|Percentage|as printed|Distinct|Joining|Word'
trap('X13:small_numbers', [(r['stream'], f'{k} (a number below 10, withheld)') for r in recs for k, v in r['fields'].items() if re.fullmatch(r'\d', v) and not re.search(SMALLOK, k)])
trap('X14', X(r'\bevery child\b|\ball (of the )?children (were|are|was)\b|\b(share|percent|percentage|proportion) of (the )?children\b'))
trap('X15', X(r'\b(in force|in effect|applied|required|the standard) (in|since|during|for|throughout) (each )?(fiscal year )?20(1\d|2[0-5])\b'))
trap('X16', X(r'\b(scores?|scored|rank(ed|ing|ings|s)?|graded?|grades|ratings?|rated|confidence)\b', r'no score, rank or rating'))
trap('X17', X(r'\bfiscal year 2026\b[^.|]{0,60}\b(is|are|was|not yet) (final|complete|partial|preliminary|provisional)|\b(partial|preliminary|incomplete|final) (fiscal )?year 2026\b', r'^whether fiscal year 2026 is final$'))
OFFR = KT['T12_printed_rates_against_their_own_numbers']['the_rows_measure_year_numerator_denominator_printed_rounded_once']
trap('X18', [(w, l) for w, l in PROSE + DATA for m, y, nu, de, pr, once in OFFR for sep in (' | ', ' / ') if sep.join([cell(nu), cell(de), once]) in l])
item('trap:X18:rows_tested', len(OFFR) == 6 and all(p != o for *_, p, o in OFFR), 'the six rows')
trap('X19', X(r'90,786 (children|victims|child)\b|\b(children|victims)\b[^.|]{0,40}\b90,786\b'))
trap('X20', X(r"Region 100'? (is|means|stands for|covers|holds|may be|appears to be|probably)\b", r"does not say what Region 100 is|file does not explain|^(- )?what 'Region 100' is( \(G15\)\.|, and why some rows do not add or hold numbers below 10)$") + X(r'\b(probably|likely|presumably|perhaps|possibly|seems to)\b'))
trap('X21', X(r'\b(24|72|twenty-four|seventy-two) hours\b[^.|]{0,100}\b(law enforcement|petition|hearing|notif)'))
trap('X22', X(r'26\.44\.030\b(?!\((14|15|11|12))[^|]{0,120}\b(24|72|twenty-four|seventy-two) hours|\bstatute says[^.|]{0,60}\b(24|72) hours|26\.44\.030\(13\)\(a\)[^.|]{0,80}family assessment'))
trap('X23', X(r'\bstate target\b[^.|]{0,80}\b(law|statute|rule|policy|federal|required by)\b|\b(legal|statutory|federal) target\b', r'three different things'))
JW = r'\b(missed|failed|fails|violated|fell short|falls short|out of compliance|non-?compliant|met|achieved|exceeded|short of)\b'
trap('X24', X(r'(94\.6|state target|95% or greater)[^.|]{0,120}' + JW + '|' + JW + r'[^.|]{0,120}(94\.6|state target|95% or greater)'))
RATES = sorted({v[k][0] for y, v in YRS.items() for k in v})
RX = '(' + '|'.join(re.escape(x) for x in RATES) + ')'
trap('X24:yearly_rates', X(RX + r'(?![\d])[^.|]{0,120}' + JW + '|' + JW + r'[^.|]{0,120}' + RX))
trap('X25', X(r'\b(conflicts?|contradict(s|ion|ory)?|violat(es|e|ion)|invalid|unlawful|exceeds its authority|governs|controls|prevails|out of date|in error|supersedes)\b'))
SIX = [set(EYE[k]['six_rates_on_the_map_sorted']) for k in ('timely_cps_response', 'cps_response_rate')]
trap('X26', [(w, '(a line that holds three or more of the six map rates)') for w, l in PROSE + DATA if not re.search(r'by fiscal year|\(T\d+[A-Z]\)|"id": "T', l) and any(len(s & set(re.findall(r'(?<![\d.,])\d+\.\d(?!\d)', l))) >= 3 for s in SIX)])
trap('X26:lists', [(w, l[:80]) for w, l in PROSE + DATA for e in ('timely_cps_response', 'cps_response_rate') for sep in (' / ', '/', ', ', '", "') if sep.join(EYE[e]['six_rates_on_the_map_sorted']) in l])
trap('X27', X(r'percent seen in timeframe|state target|dashboard (says|shows|prints|labels|titles|draws)', r"read by eye|three different things|yearly reports?\b|^what document set the 95 percent state target for first contact, and when$") +
     [(w, l) for w, l in PROSE if re.search(r'(State Target 95%|Percent Seen in Timeframe)', l) and not re.search(r'read by eye', l) and not own(l) and not WORDROW.search(l)] + X(r'dashboards?\b[^.|]{0,80}\bmachine count', r'not a machine count'))

# X28: the yearly report's rate stands in the same line as the file's rate for the same year, in every line a reader sees and in every record and total
FR = {(y, k): T2['by_fiscal_year'][y][k][2] for y in YRS for k in ('24 Hours', '72 Hours')}
num = lambda s, l: re.search(r'(?<![\d.,])' + re.escape(s) + r'(?![\d]|\.\d)', l)
CONTACT = re.compile(r'first contact|face to face|face-to-face|(24|72)[ -]hours?|compliant|compliance|required', re.I)
def alone(l):
    """The file's rates in this line that stand without the yearly rate for the same year and the same hours."""
    out = []
    for (y, k), f in FR.items():
        if num(y, l) and num(f, l) and (CONTACT.search(l) or (re.match(r'\| ?20\d\d \|', l) and cell(T2['by_fiscal_year'][y][k][0]) in l)) and not num(YRS[y][k][0], l):
            other = [v for (yy, kk), v in FR.items() if yy != y or kk != k]
            row = re.match(r'\| ?' + y + r' \|', l)
            if row or l.count('20') < 3 or f not in other:
                out.append(f'{y} {k} {f}')
    return out
F01FACT = '- fiscal year 2023, 24 Hours: compliant rate: 94.6.'          # the key's own fact; the note under the facts of F01 is checked above
NOTCONTACT = re.compile(r'^\| (?!20\d\d \|)(?!First contact|.*\((T02|T16|T19|T20)[A-Z]+\)).*\|')   # rows of other tables, whose rates are other measures
trap('X28', [(w, f'{a}: {l}') for w, l in PROSE + DATA if l.strip('|- ') != F01FACT.strip('- ') and not NOTCONTACT.search(l) and not re.search(r'dcyf_(performance_(?!first_contact)|safe|out_of)', l)
             and not ((m := re.search(r'\((T\d\d)[A-Z]+\)|"id": "(T\d\d)[A-Z]+"', l)) and (m.group(1) or m.group(2)) not in ('T02', 'T16', 'T19', 'T20')) for a in alone(l)])
item('trap:X28:rates_tested', len(FR) == 10 and all(num(x, ' '.join(l for _, l in PROSE)) for x in FR.values()), 'the ten rates')
trap('X29', X(r'\b(data )?file\b[^.|]{0,80}\b(share|percent|percentage|proportion|rate) of children\b|\b(data )?file\b[^.|]{0,80}\b(children|child) (were |was )?seen\b|' + '(' + '|'.join(re.escape(x) for x in sorted(set(FR.values()))) + r')( percent|%)? of children'))
trap('X30', X(r'\b(file|dashboard)\b[^.|]{0,80}\b(still counts?|goes on counting|go on counting|continues? to count|counts? attempt\w*|includes? attempt\w*|counts? (extensions|attempts|attempted))\b', r'nothing read says|how the data file counts'))
trap('X31', X(r'\b(inflat(ed|es|ing)|hid|hides|hidden|hiding|conceal(ed|s|ing)?|mislead(s|ing)?|misled|false(ly)?|misreport(ed|s|ing)?|manipulat(ed|es|ing|ion)|deceiv(ed|es|ing)|deceptive|overstat(ed|es|ing)|understat(ed|es|ing)|cooked)\b')
     + X(r'\b(rates?|reports?|publications?)\b[^.|]{0,60}\b(is|are) (the )?(true|real|right|correct|wrong|accurate|honest)\b', r'neither (rate|is called)|neither is called|nothing here says'))
trap('X31:quotation', [(w, l) for w, l in PROSE if 'deceiving' in l.lower() and not (own(l) and 'FamLink' in l and 'does not mention the public data file' in l)])
COUNTING = r'not counted the same|counting (changed|note)|no longer counted|stopped counting'
trap('X32', [(w, l) for w, l in PROSE + DATA for x, y in (('96.5', '81.3'), ('97.8', '89.4')) if num(x, l) and num(y, l) and not re.search(COUNTING, l) and not own(l) and not l.startswith('{"id": "T')]
     + X(r'\bseen less often\b|\bfewer children (were )?seen\b|\bless often\b'))
LESS = sorted({f'{100 - float(v[k][0]):.1f}' for v in YRS.values() for k in v})
trap('X33', X('(' + '|'.join(re.escape(x) for x in LESS) + r')( percent|%)[^.|]{0,80}\b(children|child|contact|reports?)\b') + X(r'\b(no|without) (first )?contact\b|\bLate IFF[^.|]{0,80}\b(means|is|were) (no|not|never)\b'))
trap('X34', X(r'\b(85\.0|95\.6)\b[^|]{0,160}\b(fiscal year|department says|department\'s own)\b|\bfiscal year[^.|]{0,80}\b(55,527|47,207|27,431|21,159)\b', r'^(- )?(fiscal year 2026, 24 Hours: )|not the department|^\| First contact[^|]*\(T(02|16)[A-Z]+\)'))
if REPS:
    pg = subprocess.run(['pdftotext', '-raw', '-f', '15', '-l', '15', os.path.join(REPS, '2025APSR.pdf'), '-'], capture_output=True, text=True).stdout
    pairs15 = {m.replace('\n', ' ') for m in re.findall(r'[\d,]+\s\([\d.]+%\)', pg)}
    state15 = {f'{cell(T20[k][p][0])} ({T20[k][p][1]}%)' for k in KINDS3 for p in PARTS} | {f'{T20[k][p][0]} ({T20[k][p][1]}%)' for k in KINDS3 for p in PARTS}
    region15 = {x for x in pairs15 if x not in state15}
    forms15 = region15 | {re.sub(r' \(([\d.]+)%\)', s, x) for x in region15 for s in (r' | \1', r' / \1')}
    lines15 = '\n'.join(l for _, l in PROSE + DATA)
    item('trap:X35:region_rows', len(region15) == 54 and not any(re.search(r'(?<![\d,])' + re.escape(f) + r'(?!\d|\.\d)', lines15) for f in forms15), f'{len(region15)} region cells tested')
    first = subprocess.run(['pdftotext', '-raw', '-l', '20', os.path.join(REPS, '2025APSR.pdf'), '-'], capture_output=True, text=True).stdout
    people = {p.strip() for m in re.findall(r'Approved for distribution by ([^|\n,]+)', first) for p in m.split(' and ') if len(p.split()) > 1}
    item('trap:X35:names', len(people) >= 2 and not any(loose(p) in loose(lines15) for p in people), f'{len(people)} names tested (not shown here)')
else:
    item('trap:X35:region_rows', False, '--reports was not given')
trap('X36', [(w, l) for w, l in PROSE if re.search(r'\b(29|other (State Wide )?first contact rates)\b[^|]{0,120}95\.0 or more|under 95[._]0', l) and re.search(r'first contact|State Wide', l, re.I) and 'yearly report' not in l.lower() and not own(l) and 'region' not in l.lower()])

# the lane's own rules that are not numbered traps
item('rule:nothing_held_for_admin', not any(x.get('visibility') == 'admin' for xs in (recs, finds, quotes) for x in xs), 'an item is marked admin, though the key has every finding public')
item('rule:names_rule_stated', 'no child, parent, foster parent, relative caregiver, family member, reporter or caseworker is named' in man['names_rule'] and 'no single region or age is shown' in man['names_rule']
     and 'no number below 10 is shown' in man['names_rule'], 'the manifest does not state the names rule')
item('rule:statewide_records_only', all(r['fields'].get('Area', 'Statewide') == 'Statewide' for r in recs), 'a record for another area is carried')
item('rule:no_e_mail_or_phone', not re.search(r'[\w.]+@[\w.]+\.\w+|\(\d{3}\) ?\d{3}-\d{4}|\b\d{3}-\d{3}-\d{4}\b', ' '.join(l for _, l in PROSE + DATA)), 'an e-mail address or a phone number is carried')

bad = [r for r in RESULTS if not r['ok']]
for r in bad:
    print('FAIL', r['id'], '|', r['detail'])
print(f"{len(RESULTS) - len(bad)} of {len(RESULTS)} items match")
if JOUT:
    json.dump({'key': os.path.basename(KEYP), 'key_sha256': sha_f(KEYP), 'bundle': man['bundle'], 'seal': json.load(open(os.path.join(B, 'export_meta.json')))['seal'],
               'editions_given': {'public': bool(PUB), 'admin': bool(ADM)}, 'inputs_given': bool(INPUTS), 'pictures_given': bool(PICS), 'reports_given': bool(REPS), 'items': len(RESULTS), 'match': len(RESULTS) - len(bad),
               'failed': bad, 'results': [{'id': r['id'], 'ok': r['ok']} for r in RESULTS]}, open(JOUT, 'w', encoding='utf-8'), indent=1)
sys.exit(0 if not bad else 1)
