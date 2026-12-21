#!/usr/bin/env python3
"""Independent recount for the DEA ARCOS key: DEA's Report 02 (grams by drug and state, by quarter), read with pypdf.

Written before any ARCOS release builder. The builder reads the same PDFs with a different engine (poppler's
pdftotext -layout) and a different report (Report 01, grams by 3-digit ZIP within state); its state totals must equal
the numbers this recount reads from Report 02.

How Report 02 is read: on each Report 02 page, every line "STATE NAME q1 q2 q3 q4 total" is a state row; a line that
begins with a four-digit DEA drug code followed by five numbers is that drug's total and closes the block of state rows
above it (DEA sometimes cuts the drug name on that line, so the code alone is used). The sum of a block must be within
DEA's rounding (0.10 g) of its total line, and both differences are recorded.

Usage: python3 -I dea_arcos_recount_v1.py <report_yr_2024.pdf> <report_yr_2025.pdf> <out json>
"""
import datetime, hashlib, json, re, sys
from decimal import Decimal

import pypdf

N = r'(-?[\d,]+(?:\.\d+)?)'
ROW = re.compile(r'^([A-Z][A-Z .]*?[A-Z])\s+' + r'\s+'.join([N] * 5) + r'\s*$')
TOT = re.compile(r'^(\d{4})\b.*?\s' + r'\s+'.join([N] * 5) + r'\s*$')
num = lambda s: Decimal(s.replace(',', ''))
STATES = {'ALABAMA': 'AL', 'ALASKA': 'AK', 'AMERICAN SAMOA': 'AS', 'ARIZONA': 'AZ', 'ARKANSAS': 'AR', 'CALIFORNIA': 'CA', 'COLORADO': 'CO',
          'CONNECTICUT': 'CT', 'DELAWARE': 'DE', 'DISTRICT OF COLUMBIA': 'DC', 'FLORIDA': 'FL', 'GEORGIA': 'GA', 'GUAM': 'GU', 'HAWAII': 'HI',
          'IDAHO': 'ID', 'ILLINOIS': 'IL', 'INDIANA': 'IN', 'IOWA': 'IA', 'KANSAS': 'KS', 'KENTUCKY': 'KY', 'LOUISIANA': 'LA', 'MAINE': 'ME',
          'MARYLAND': 'MD', 'MASSACHUSETTS': 'MA', 'MICHIGAN': 'MI', 'MINNESOTA': 'MN', 'MISSISSIPPI': 'MS', 'MISSOURI': 'MO', 'MONTANA': 'MT',
          'NEBRASKA': 'NE', 'NEVADA': 'NV', 'NEW HAMPSHIRE': 'NH', 'NEW JERSEY': 'NJ', 'NEW MEXICO': 'NM', 'NEW YORK': 'NY',
          'NORTH CAROLINA': 'NC', 'NORTH DAKOTA': 'ND', 'OHIO': 'OH', 'OKLAHOMA': 'OK', 'OREGON': 'OR', 'PENNSYLVANIA': 'PA',
          'PUERTO RICO': 'PR', 'RHODE ISLAND': 'RI', 'SOUTH CAROLINA': 'SC', 'SOUTH DAKOTA': 'SD', 'TENNESSEE': 'TN', 'TEXAS': 'TX',
          'UTAH': 'UT', 'VERMONT': 'VT', 'VIRGIN ISLANDS': 'VI', 'VIRGINIA': 'VA', 'WASHINGTON': 'WA', 'WEST VIRGINIA': 'WV',
          'WISCONSIN': 'WI', 'WYOMING': 'WY'}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def read(path):
    r = pypdf.PdfReader(path)
    drugs, block, run_dates, ranges, pages = {}, [], set(), set(), 0
    for p in r.pages:
        t = p.extract_text() or ''
        if 'ARCOS 3 - REPORT 02' not in t:
            continue
        pages += 1
        run_dates.update(re.findall(r'RUN DATE: (\d\d/\d\d/\d{4})', t))
        ranges.update(re.findall(r'DATE RANGE: (\d\d/\d\d/\d{4} TO \d\d/\d\d/\d{4})', t))
        for ln in t.split('\n'):
            ln = ln.strip()
            m = TOT.match(ln)
            if m:
                code, tot = m.group(1), [num(x) for x in m.groups()[1:]]
                if code in drugs:
                    raise SystemExit(f'drug {code} closed twice')
                s = [sum((v[i] for _, v in block), Decimal(0)) for i in range(5)]
                diff = [str(a - b) for a, b in zip(s, tot)]
                if any(abs(Decimal(d)) > Decimal('0.10') for d in diff):
                    raise SystemExit(f'drug {code}: state rows do not add to the total line {diff}')
                if len({n for n, _ in block}) != len(block):
                    raise SystemExit(f'drug {code}: a state appears twice')
                drugs[code] = {'total_line': [str(x) for x in tot], 'state_rows_sum_minus_total_line': diff,
                               'states': {STATES[n]: [str(x) for x in v] for n, v in block}}
                block = []
                continue
            m = ROW.match(ln)
            if m and m.group(1) in STATES:
                block.append((m.group(1), [num(x) for x in m.groups()[1:]]))
    if block:
        raise SystemExit('state rows left without a drug total line')
    return {'report_02_pages': pages, 'run_dates': sorted(run_dates), 'date_ranges': sorted(ranges), 'drugs': drugs}


out = {'what': 'DEA ARCOS Retail Drug Summary, Report 02, read with pypdf ' + pypdf.__version__,
       'written_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'years': {}}
for y, p in zip(('2024', '2025'), sys.argv[1:3]):
    d = read(p)
    d['pdf_sha256'] = sha(p)
    out['years'][y] = d
    print(y, d['report_02_pages'], 'pages', len(d['drugs']), 'drugs', d['run_dates'], d['date_ranges'],
          'states per drug', sorted({len(v['states']) for v in d['drugs'].values()}))
json.dump(out, open(sys.argv[3], 'w'), indent=1, sort_keys=True)
