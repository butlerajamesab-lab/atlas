#!/usr/bin/env python3
"""Second count for WA_FOSTER_CARE_AGENCY_KEY v0.1, made a different way from the key.

The key's values were read from the files by column name and by the statewide labels
('State Wide', 'State-Wide', 'Total'). This count does not use those labels where a number can decide:
  - columns are read by position;
  - for a measure with numerators and denominators, the statewide row of a year is the one with the
    largest denominator; for a count-only measure it is the row with the largest count;
  - only where a measure has neither (a rate alone) is the label read, by pattern;
  - rows of one year and category are found by sorting and grouping, not by a lookup table;
  - rates are worked out again with whole-number arithmetic;
  - page text is taken with an HTML parser, not by cutting tags out with a pattern.
  - region rows are found by their number, and the response rate's Total is tested against every other row of its year.
It prints where its two ways of finding the statewide row disagree (they should not).

Run:  python3 -I foster_care_agency_key_recount_v1.py <pinned_inputs_dir> <out.json>
"""
import csv
import hashlib
import itertools
import json
import re
import sys
import time
from html.parser import HTMLParser

D = sys.argv[1].rstrip('/')
YEAR, MEASURE, CAT, NUM_L, NUM, DEN_L, DEN, RATE_L, RATE = range(9)

with open(D + '/opendata/642c-ux29_rows.csv', encoding='utf-8-sig', newline='') as f:
    rd = csv.reader(f)
    HEADER = next(rd)
    ROWS = [r for r in rd]
VIEW = json.load(open(D + '/opendata/642c-ux29_view.json', encoding='utf-8'))
STATE_PATTERN = re.compile(r'^(state[ -]?wide|total)$', re.I)
NOTES = []


def of(measure):
    return [r for r in ROWS if r[MEASURE] == measure]


def statewide_by_size(measure, col):
    """year -> the rows of the category whose largest value in column col is the largest of that year."""
    out = {}
    rows = sorted(of(measure), key=lambda r: r[YEAR])
    for y, grp in itertools.groupby(rows, key=lambda r: r[YEAR]):
        grp = list(grp)
        best = max(grp, key=lambda r: int(float(r[col])))
        chosen = [r for r in grp if r[CAT] == best[CAT]]
        if not STATE_PATTERN.match(best[CAT]):
            NOTES.append(f'{measure} {y}: largest row is under {best[CAT]!r}')
        out[y] = chosen
    return out


def statewide_by_label(measure):
    out = {}
    for r in sorted(of(measure), key=lambda r: r[YEAR]):
        if STATE_PATTERN.match(r[CAT]):
            out.setdefault(r[YEAR], []).append(r)
    return out


def trip(r):
    return [int(r[NUM]), int(r[DEN]), r[RATE]]


def one(rows):
    assert len(rows) == 1, rows
    return rows[0]


def tenth_half_up(n, d, mult):
    """n*mult/d to one decimal place, half up, whole numbers only."""
    t = (2 * n * mult * 10 + d) // (2 * d)
    return f'{t // 10}.{t % 10}'


def tenth_via_hundredth(n, d, mult):
    h = (2 * n * mult * 100 + d) // (2 * d)
    t = (h + 5) // 10
    return f'{t // 10}.{t % 10}'


OUT = {}
by_year = {}
by_measure = {}
for r in ROWS:
    by_year[r[YEAR]] = by_year.get(r[YEAR], 0) + 1
    by_measure[r[MEASURE]] = by_measure.get(r[MEASURE], 0) + 1
OUT['T01_performance_file'] = {
    'name': VIEW['name'], 'attribution': VIEW['attribution'], 'rows': len(ROWS), 'columns': HEADER,
    'measures': len(by_measure), 'fiscal_years': sorted(by_year), 'rows_by_fiscal_year': dict(sorted(by_year.items())),
    'rows_by_measure': dict(sorted(by_measure.items())), 'category_labels': len(set(r[CAT] for r in ROWS)),
    'rows_with_no_numerator': len([r for r in ROWS if not r[NUM].strip()]),
    'cells_equal_to_minus_99': sum(1 for r in ROWS for c in (NUM, DEN, RATE) if r[c].strip() in ('-99', '-99.0')),
    'posting_frequency': VIEW['metadata']['custom_fields']['Temporal']['Posting Frequency'],
    'period_of_time': VIEW['metadata']['custom_fields']['Temporal']['Period of Time'],
    'rows_updated_utc_date': time.strftime('%Y-%m-%d', time.gmtime(VIEW['rowsUpdatedAt'])),
}

# T02
iff = {}
first = None
for k in ('24 Hours', '72 Hours', 'Total'):
    for y, rows in statewide_by_size('Initial Face to Face: ' + k, DEN).items():
        r = one(rows)
        first = first or r
        iff.setdefault(y, {})[k] = trip(r)
OUT['T02_first_contact_statewide'] = {
    'labels': [first[NUM_L], first[DEN_L], first[RATE_L]], 'by_fiscal_year': iff, 'rows': sum(len(v) for v in iff.values()),
    'years_where_total_compliant_is_the_sum_of_the_two': len([y for y, v in iff.items() if v['Total'][0] - v['24 Hours'][0] - v['72 Hours'][0] == 0]),
    'years_where_total_required_is_the_sum_of_the_two': len([y for y, v in iff.items() if v['Total'][1] - v['24 Hours'][1] - v['72 Hours'][1] == 0]),
    'required_less_compliant_2026': {k: v[1] - v[0] for k, v in iff['2026'].items()},
}

# T03
mv = {y: one(rows) for y, rows in statewide_by_size('Monthly Visits', DEN).items()}
pit = {y: int(one(rows)[RATE]) for y, rows in statewide_by_size('Out of Home: Single Point in Time', RATE).items()}
anyd = {y: int(one(rows)[RATE]) for y, rows in statewide_by_size('Out of Home: Any 1+ Days', RATE).items()}
OUT['T03_monthly_visits_statewide'] = {
    'labels': [mv['2017'][NUM_L], mv['2017'][DEN_L], mv['2017'][RATE_L]], 'by_fiscal_year': {y: trip(r) for y, r in mv.items()},
    'same_file_2026': {'Months Required': int(mv['2026'][DEN]), 'Single Point in Time': pit['2026'], 'Any 1+ Days': anyd['2026']},
}

# T04: sort and group
bm = {m: [0, 0, 0] for m in by_measure}
for key, grp in itertools.groupby(sorted(ROWS, key=lambda r: (r[MEASURE], r[YEAR], r[CAT])), key=lambda r: (r[MEASURE], r[YEAR], r[CAT])):
    grp = list(grp)
    if len(grp) == 1:
        bm[key[0]][0] += 1
    else:
        bm[key[0]][1] += 1
        if any((g[NUM], g[DEN], g[RATE]) != (grp[0][NUM], grp[0][DEN], grp[0][RATE]) for g in grp):
            bm[key[0]][2] += 1


def span(state_rows, pairs):
    o = {}
    for y, rows in state_rows.items():
        rates = sorted(rows, key=lambda r: float(r[RATE]))
        e = [len(rows), '%.1f' % float(rates[0][RATE]), '%.1f' % float(rates[-1][RATE])]
        if pairs:
            e.append(len(set((r[NUM], r[DEN]) for r in rows)))
        o[y] = e
    return o


lf = statewide_by_size('Licensed Foster Homes Monitored', DEN)
rc = statewide_by_size('Recurrence of Maltreatment', DEN)
MAL = ['Maltreatment in OOH Per 100000 Days All', 'Maltreatment in OOH Per 100000 Days Family Settings-DCFS', 'Maltreatment in OOH Per 100000 Days Relative Care']


def alike(state_rows):
    return {y: trip(rows[0]) for y, rows in state_rows.items() if len(set((r[NUM], r[DEN], r[RATE]) for r in rows)) == 1}


OUT['T04_measures_with_several_rows_for_one_year_and_category'] = {
    'by_measure': dict(sorted(bm.items())), 'measures_with_any': len([m for m, a in bm.items() if a[1] > 0]),
    'statewide_years_in_which_every_row_reads_alike': {'Licensed Foster Homes Monitored': alike(lf), 'Recurrence of Maltreatment': alike(rc)},
    'licensed_foster_homes_monitored_statewide': span(lf, True),
    'labels_licensed_foster_homes_monitored': [lf['2017'][0][NUM_L], lf['2017'][0][DEN_L], lf['2017'][0][RATE_L]],
    'maltreatment_in_out_of_home_care_statewide': {m: span(statewide_by_label(m), False) for m in MAL},
    'recurrence_of_maltreatment_statewide': span(rc, True),
}

# T05
SETTINGS = ['All Placements', 'Congregate Care', 'Kinship Care', 'Non-Kinship Foster Care']
pm = {s: {y: trip(one(rows)) for y, rows in statewide_by_size('Placement Moves Per 1000 days in Placement:' + s, DEN).items()} for s in SETTINGS}
years = sorted(pm['All Placements'])
OUT['T05_placement_moves_statewide'] = {
    'by_setting': pm, 'fiscal_years': years,
    'rows_for_2026': len([r for r in ROWS if 'Placement Moves' in r[MEASURE] and r[YEAR] == '2026']),
    'rows': sum(len(v) for v in pm.values()),
    'years_where_days_of_the_three_named_settings_add_to_all': len([y for y in years if pm['All Placements'][y][1] == pm['Congregate Care'][y][1] + pm['Kinship Care'][y][1] + pm['Non-Kinship Foster Care'][y][1]]),
    'days_2025': {'three named settings added': pm['Congregate Care']['2025'][1] + pm['Kinship Care']['2025'][1] + pm['Non-Kinship Foster Care']['2025'][1], 'All Placements': pm['All Placements']['2025'][1]},
}

# T06
sc = {y: one(rows) for y, rows in statewide_by_size('Screened In Rate', DEN).items()}
rr = {y: one(rows) for y, rows in statewide_by_size('CPS Response Rate by Population per 1000', DEN).items()}
pops = sorted(int(r[DEN]) for r in rr.values())
rep = max(set(pops), key=pops.count)
OUT['T06_reports_statewide'] = {
    'screened_in': {'labels': [sc['2017'][NUM_L], sc['2017'][DEN_L], sc['2017'][RATE_L]], 'by_fiscal_year': {y: trip(r) for y, r in sc.items()}},
    'response_rate': {'labels': [rr['2017'][NUM_L], rr['2017'][DEN_L], rr['2017'][RATE_L]], 'by_fiscal_year': {y: trip(r) for y, r in rr.items()},
                      'population_figure_repeated': rep, 'fiscal_years_with_that_figure': sorted(y for y, r in rr.items() if int(r[DEN]) == rep)},
}

# T07
ooh = {}
for k in ('Entry', 'Exit', 'Single Point in Time', 'Any 1+ Days'):
    for y, rows in statewide_by_size('Out of Home: ' + k, RATE).items():
        ooh.setdefault(y, {})[k] = int(one(rows)[RATE])
with open(D + '/opendata/4g8r-4ydu_rows.csv', encoding='utf-8-sig', newline='') as f:
    rd = csv.reader(f)
    next(rd)
    other = [(r[0], int(r[1])) for r in rd]
od = dict(other)
both = [y for y in sorted(od) if y in pit]
OUT['T07_children_in_out_of_home_care_statewide'] = {
    'performance_file_by_fiscal_year': ooh,
    'other_file': {'rows': len(other), 'first_fiscal_year': sorted(od)[0], 'last_fiscal_year': sorted(od)[-1], 'point_in_time': {y: od[y] for y in both}},
    'fiscal_years_in_both_files': both, 'fiscal_years_where_the_two_files_agree': len([y for y in both if od[y] - pit[y] == 0]),
    'other_file_less_performance_file': {y: od[y] - pit[y] for y in both},
}

# T08
ck = {y: one(rows) for y, rows in statewide_by_size('Certified Kin Rate', DEN).items()}
OUT['T08_certified_kin_statewide'] = {'labels': [ck['2017'][NUM_L], ck['2017'][DEN_L], ck['2017'][RATE_L]], 'by_fiscal_year': {y: trip(r) for y, r in ck.items()}}


# T09: every label that is not a region
def labels_of(measure):
    o = {}
    for r in sorted(of(measure), key=lambda r: (r[CAT], r[YEAR])):
        if re.match(r'(?i)^region\b', r[CAT]):
            continue
        assert r[YEAR] not in o.setdefault(r[CAT], {})
        o[r[CAT]][r[YEAR]] = r[RATE]
    return o


OUT['T09_length_of_stay_and_reentry'] = {'median_length_of_stay': labels_of('Median Length of Stay'), 'reentry': labels_of('Reentry')}

# T10
with open(D + '/opendata/dmt8-quzg_rows.csv', encoding='utf-8-sig', newline='') as f:
    rd = csv.reader(f)
    h = next(rd)
    S = [r for r in rd]
sr = {}
for r in S:  # columns: fiscal year, filter, category, outcome type, intake count, percentage
    if r[1] == 'Region' and r[2].lower() == 'statewide':
        sr.setdefault(r[0], {})[r[3]] = [int(r[4]), r[5]]
OUT['T10_safe_reduction_file_statewide'] = {
    'rows': len(S), 'fiscal_years': sorted(set(r[0] for r in S)), 'by_fiscal_year': dict(sorted(sr.items())),
    'fiscal_years_where_the_three_outcomes_add_to_all': len([y for y, v in sr.items() if v['All Outcomes'][0] - v['Placement'][0] - v['Re-Referral'][0] - v['Neither'][0] == 0]),
}


# T11: page text with a parser
class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def page_text(path):
    p = Text()
    p.feed(open(D + '/' + path, encoding='utf-8', errors='replace').read())
    return ' '.join(' '.join(p.parts).split())


PHRASES = {
    'law/wac_110-30-0070.html': ['Twenty-four hours for emergent reports', 'Seventy-two hours for nonemergent reports', 'from the date and time the report was received', 'effective 6/5/26', 'Attempt to complete investigations within 60 calendar days'],
    'law/rcw_26.44.030.htm': ['within time frames established by the department in rule', 'In no case shall the investigation extend longer than 90 days'],
    'law/rcw_74.13.031.htm': ['shall receive a private and individual face-to-face visit each month', 'no less than ten percent of the caregivers', 'shall annually provide data and information to the governor and the legislature'],
    'law/usc_42_624.htm': ['95 percent', 'not less than 50 percent', 'occur in the residence of the child involved'],
    'dcyf/policy_2310.html': ['Twenty-four hours for emergent responses', 'Seventy-two hours for non-emergent responses', 'intranet', 'Effective Date: June 5, 2026'],
    'dcyf/policy_4420.html': ['at a minimum of every calendar month', 'within seven calendar days', 'intranet', 'Effective Date: July 1, 2024'],
    'dcyf/policy_2200.html': ['intranet'],
    'dcyf/policy_4260.html': ['intranet', 'Attempt to minimize placement moves'],
    'dcyf/child-welfare-qa.html': ['timely CPS response, monthly worker visits, placement stability, permanency, recurrence, maltreatment in care, kinship care placement, and foster home monitoring'],
}
OUT['T11_words_in_the_law_rule_and_policy'] = {}
for path, phrases in PHRASES.items():
    t = page_text(path)
    OUT['T11_words_in_the_law_rule_and_policy'][path] = {q: len(t.split(q)) - 1 for q in phrases}

# T12: rates again, whole numbers only
tested = once = twice = 0
off = []
for measure, mult, col in ([('Initial Face to Face: ' + k, 100, DEN) for k in ('24 Hours', '72 Hours', 'Total')] + [('Monthly Visits', 100, DEN), ('Screened In Rate', 100, DEN), ('Certified Kin Rate', 100, DEN), ('CPS Response Rate by Population per 1000', 1000, DEN)] + [('Placement Moves Per 1000 days in Placement:' + s, 1000, DEN) for s in SETTINGS]):
    for y, rows in statewide_by_size(measure, col).items():
        r = one(rows)
        n, d = int(r[NUM]), int(r[DEN])
        tested += 1
        a = tenth_half_up(n, d, mult)
        if a == r[RATE]:
            once += 1
        else:
            off.append([measure, y, n, d, r[RATE], a])
            if tenth_via_hundredth(n, d, mult) == r[RATE]:
                twice += 1
OUT['T12_printed_rates_against_their_own_numbers'] = {
    'statewide_rows_tested': tested, 'equal_when_rounded_once': once, 'not_equal_when_rounded_once': len(off),
    'of_those_equal_when_rounded_to_two_places_then_to_one': twice,
    'the_rows_measure_year_numerator_denominator_printed_rounded_once': sorted(off),
}

# T13: the statewide row (found by size) against the region rows (found by their number)
def region_rows(measure, y):
    out = []
    for r in of(measure):
        digits = re.sub(r'\D', '', r[CAT])
        if r[YEAR] == y and digits in ('1', '2', '3', '4', '5', '6') and r[CAT].replace('Region', '').strip() == digits:
            out.append(r)
    assert len(out) == 6, (measure, y, len(out))
    return out


WITH_NUMBERS = ['Initial Face to Face: 24 Hours', 'Initial Face to Face: 72 Hours', 'Initial Face to Face: Total', 'Monthly Visits', 'Screened In Rate', 'CPS Response Rate by Population per 1000', 'Certified Kin Rate'] + ['Placement Moves Per 1000 days in Placement:' + s for s in SETTINGS]
t13 = {'measures_with_numerators': {}, 'out_of_home_counts': {}, 'fiscal_year_2026': {}}
for measure in WITH_NUMBERS:
    sw = statewide_by_size(measure, DEN)
    a = b = 0
    for y, rows in sw.items():
        reg = region_rows(measure, y)
        a += 1 if sum(int(r[NUM]) for r in reg) - int(rows[0][NUM]) == 0 else 0
        b += 1 if sum(int(r[DEN]) for r in reg) - int(rows[0][DEN]) == 0 else 0
    t13['measures_with_numerators'][measure] = [len(sw), a, b]
for k in ('Entry', 'Exit', 'Single Point in Time', 'Any 1+ Days'):
    measure = 'Out of Home: ' + k
    sw = statewide_by_size(measure, RATE)
    a = b = 0
    for y, rows in sw.items():
        total = int(rows[0][RATE])
        a += 1 if sum(int(r[RATE]) for r in region_rows(measure, y)) == total else 0
        b += 1 if sum(int(r[RATE]) for r in of(measure) if r[YEAR] == y and 'Age' in r[CAT]) == total else 0
    t13['out_of_home_counts'][measure] = [len(sw), a, b]
for measure in ('Monthly Visits', 'Screened In Rate', 'Certified Kin Rate', 'Initial Face to Face: Total'):
    reg = region_rows(measure, '2026')
    top = statewide_by_size(measure, DEN)['2026'][0]
    t13['fiscal_year_2026'][measure] = {'six regions added': [sum(int(r[NUM]) for r in reg), sum(int(r[DEN]) for r in reg)], 'statewide row': [int(top[NUM]), int(top[DEN])]}
RESP = 'CPS Response Rate by Population per 1000'
sw = statewide_by_size(RESP, DEN)
adds = 0
for y, rows in sw.items():
    others = [r for r in of(RESP) if r[YEAR] == y and r is not rows[0]]  # every row of the year but the largest
    if sum(int(r[NUM]) for r in others) == int(rows[0][NUM]) and sum(int(r[DEN]) for r in others) == int(rows[0][DEN]) and len(others) == 7:
        adds += 1
reg = region_rows(RESP, '2026')
hundred = [r for r in of(RESP) if r[YEAR] == '2026' and re.sub(r'\D', '', r[CAT]) == '100'][0]
t13['response_rate'] = {'fiscal_years': len(sw), 'fiscal_years_in_which_total_is_the_six_regions_and_region_100_added': adds,
                        'fiscal_year_2026': {'six regions added': [sum(int(r[NUM]) for r in reg), sum(int(r[DEN]) for r in reg)], 'Region 100': trip(hundred), 'Total': trip(sw['2026'][0])}}
OUT['T13_statewide_row_against_the_six_region_rows'] = t13

# T14: numbers below 10
small = {}
rows_small = 0
over = {}
for r in ROWS:
    cells = [c for c in (r[NUM], r[DEN]) if re.fullmatch(r'[0-9]', c.strip())]
    if cells:
        rows_small += 1
        small[r[MEASURE]] = small.get(r[MEASURE], 0) + len(cells)
    if r[RATE_L].strip().lower().startswith('percent') and r[NUM].strip() and r[DEN].strip() and float(r[RATE]) > 100:
        over[r[MEASURE]] = over.get(r[MEASURE], 0) + 1
notes = [v for v in VIEW['metadata']['custom_fields']['Notes'].values() if '-99' in v]
OUT['T14_numbers_below_10'] = {
    'note_in_the_file': notes[0][notes[0].index('Numerator'):].strip(),
    'cells_equal_to_minus_99': OUT['T01_performance_file']['cells_equal_to_minus_99'],
    'numerators_or_denominators_from_0_to_9': sum(small.values()), 'rows_holding_one': rows_small, 'by_measure': dict(sorted(small.items())),
    'rows_of_a_percent_measure_where_the_numerator_is_larger_than_the_denominator': over,
}

# inputs
rec = open(D + '/RECEIPT.tsv', 'rb').read()
lines = [x for x in rec.decode('utf-8').split('\n')[1:] if x.strip()]
bad = 0
for line in lines:
    path, sha, size = line.split('\t')[:3]
    b = open(D + '/' + path, 'rb').read()
    if hashlib.sha256(b).hexdigest() != sha or len(b) != int(size):
        bad += 1
OUT['inputs'] = {'files_in_receipt': len(lines), 'files_not_matching_their_sha256': bad, 'receipt_sha256': hashlib.sha256(rec).hexdigest()}

OUT['_not_in_the_key'] = {'statewide_row_found_by_size_is_not_under_a_statewide_label': NOTES}

with open(sys.argv[2], 'w', encoding='utf-8') as f:
    json.dump(OUT, f, indent=1, ensure_ascii=False)
    f.write('\n')
print('second count written:', len(OUT) - 1, 'groups;', len(NOTES), 'disagreements between the two ways of finding the statewide row')
