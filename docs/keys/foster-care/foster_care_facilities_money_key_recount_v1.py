#!/usr/bin/env python3
"""Second count for WA_FOSTER_CARE_FACILITIES_MONEY_KEY v0.1.

Reads only the pinned input files and prints every number the key states, as JSON.
It shares no code with the key's own file, where the values are typed by hand.
Usage: python3 -I foster_care_facilities_money_key_recount_v1.py <pinned inputs dir> [out.json]

No contractor name is ever printed: the state's contract list may name individual people
whose role the file does not state. Names are counted only.
"""
import csv, decimal, hashlib, html, json, re, sys, collections, glob, os

IN = sys.argv[1]
P = lambda *a: os.path.join(IN, *a)
out = collections.OrderedDict()


def page_lines(path):
    t = open(path, encoding='utf-8', errors='replace').read()
    m = re.search(r'(?is)<main.*?</main>', t)
    t = m.group(0) if m else t
    t = re.sub(r'(?is)<(script|style).*?</\1>', ' ', t)
    t = html.unescape(re.sub(r'<[^>]+>', '\n', t)).replace('\xa0', ' ')
    return [re.sub(r'\s+', ' ', l).strip() for l in t.split('\n') if l.strip()]


# ---- T01: DCYF's contact page of child placing agencies
L = page_lines(P('dcyf', 'cpa-contacts.html'))
HEAD = re.compile(r'^(Adoption-Only )?Child Placing Agencies Serving Region (\d)$')
CONTACT = re.compile(r'^(Contact|Contacts)\s*:')
sections, cur = collections.OrderedDict(), None
for i, l in enumerate(L):
    m = HEAD.match(l)
    if m:
        cur = ('adoption_only' if m.group(1) else 'foster') + '_region_' + m.group(2)
        sections[cur] = []
    elif cur and CONTACT.match(l):
        j = i - 1
        while j >= 0 and L[j].startswith('('):      # a line such as "(Refugee and Immigrant Youth Served)" sits between the name and the contact
            j -= 1
        sections[cur].append(L[j])
norm = lambda n: re.sub(r'\s+', ' ', re.sub(r'\(.*?\)', '', n)).strip().upper()
foster = [n for k, v in sections.items() if k.startswith('foster') for n in v]
adopt = [n for k, v in sections.items() if k.startswith('adoption') for n in v]
out['T01_placing_agency_contact_page'] = collections.OrderedDict([
    ('region_headings', sorted({k[-1] for k in sections})),
    ('entries_by_section', collections.OrderedDict((k, len(v)) for k, v in sections.items())),
    ('entries_foster_sections', len(foster)),
    ('entries_adoption_only_sections', len(adopt)),
    ('distinct_names_foster_sections', len({norm(n) for n in foster})),
    ('distinct_names_adoption_only_sections', len({norm(n) for n in adopt})),
    ('distinct_names_whole_page', len({norm(n) for n in foster + adopt})),
    ('entries_marked_tribal_cpa', sum(1 for n in foster + adopt if '(TRIBAL CPA)' in n.upper())),
    ('distinct_names_marked_tribal_cpa', len({norm(n) for n in foster + adopt if '(TRIBAL CPA)' in n.upper()})),
    ('times_the_word_licensed_appears_on_the_page', sum(len(re.findall(r'(?i)\blicensed\b', l)) for l in L)),
    ('times_license_number_or_capacity_appear', sum(len(re.findall(r'(?i)license number|license #|capacity', l)) for l in L)),
])

# ---- T02: the state's contract list, DCYF rows
ORG = re.compile(r"\b(INC|LLC|PLLC|PS|CORP|CORPORATION|COMPANY|CO|LTD|LLP|PC|DBA|SERVICES|SERVICE|CENTER|CENTRE|ASSOCIATION|FOUNDATION|TRIBE|TRIBES|TRIBAL|NATION|COUNTY|CITY|UNIVERSITY|COLLEGE|SCHOOL|SCHOOLS|DISTRICT|YMCA|YWCA|COUNCIL|HOUSE|HOME|HOMES|MINISTRIES|CHURCH|CLINIC|HEALTH|HOSPITAL|COUNSELING|THERAPY|FAMILY|FAMILIES|CHILDREN|CHILDRENS|YOUTH|COMMUNITY|ALLIANCE|PROGRAM|PROGRAMS|GROUP|PARTNERS|SOLUTIONS|INSTITUTE|NETWORK|CONSULTING|ASSOCIATES|DEPARTMENT|OFFICE|STATE|WASHINGTON|SOCIETY|PROJECT|RANCH|ACADEMY|MISSION|COALITION|CONNECTIONS|RESOURCES|ACTION|VILLAGE|CLUB|LEARNING|EDUCATION|EDUCATIONAL|BEHAVIORAL|TREATMENT|RECOVERY|FOSTER|FOSTERING|CARE|SUPPORT|LEGAL|LAW|EVALUATIONS|PSYCHOLOGICAL|PSYCHOLOGY)\b")
UNREAD = collections.Counter()


def money(x, fy=None):
    """Cents, read exactly. Forms met in these files: 1234.5, "$   600,000.00", "$   (25,000.00)" (a decrease, read as negative)
    and 1.25E7. Anything else is counted as unread and taken as 0."""
    t = (x or '').replace('$', '').replace(',', '').replace(' ', '')
    if t == '':
        return 0
    neg = t.startswith('(') and t.endswith(')')
    if neg:
        t = t[1:-1]
    if not re.fullmatch(r'-?\d+(\.\d+)?(E\d+)?', t):
        UNREAD[fy] += 1
        return 0
    c = int((decimal.Decimal(t) * 100).to_integral_value(rounding=decimal.ROUND_HALF_UP))
    return -c if neg else c


PLACEMENT = ['Behavior Rehabilitation Services', 'Child Placing Agency (CPA)', 'Special CPA Group Receiving Care', 'Emergent Placement Services',
             'In-State Intensive Residential Child Specific', 'Out of State Intensive Residential Child Specific', 'Medically Fragile Youth Services']
con = collections.OrderedDict()
for fy in ('2022', '2023', '2024', '2025'):
    f = glob.glob(P('des', f'agency_contracts_fy{fy}_*_agency307.csv'))
    assert len(f) == 1
    R = list(csv.DictReader(open(f[0], encoding='utf-8')))
    assert all(r['agency_number_agency_name'].startswith('307') for r in R)
    NB = [r for r in R if r['purpose_of_the_contract'].startswith('NB ')]
    names = {r['contractor_name_search_for'].strip() for r in NB}
    notorg = {n for n in names if not ORG.search(n.upper().replace("'", '').replace('.', ''))}
    con['fy' + fy] = collections.OrderedDict([
        ('rows', len(R)),
        ('rows_with_a_description', sum(1 for r in R if r.get('purpose_of_the_contract_1', '').strip())),
        ('rows_with_a_vendor_number', sum(1 for r in R if r.get('statewide_vendor_number', '').strip())),
        ('rows_with_a_cost_explanation', sum(1 for r in R if r.get('explanation_of_costs_optional', '').strip())),
        ('provider_payment_rows', len(NB)),
        ('provider_payment_distinct_contractor_names', len(names)),
        ('provider_payment_names_the_word_list_does_not_mark_as_an_organization', len(notorg)),
        ('provider_payment_rows_on_those_names', sum(1 for r in NB if r['contractor_name_search_for'].strip() in notorg)),
        ('provider_payment_net_listed_cost_cents', sum(money(r['cost_of_contract'], fy) for r in NB)),
        ('provider_payment_federal_cents', sum(money(r['federal_amount'], fy) for r in NB)),
        ('provider_payment_state_cents', sum(money(r['state_amount'], fy) for r in NB)),
        ('provider_payment_other_cents', sum(money(r['other_amount'], fy) for r in NB)),
        ('provider_payment_rows_listed_at_zero', sum(1 for r in NB if money(r['cost_of_contract'], fy) == 0)),
        ('provider_payment_amount_cells_not_read_as_a_number', UNREAD[fy]),
    ])
out['T02_contract_list_dcyf'] = con

# ---- T02B: fiscal year 2024 is the one year whose description column is filled on every row; seven placement descriptions, as written (each names a kind of agency or facility)
f = glob.glob(P('des', 'agency_contracts_fy2024_*_agency307.csv'))[0]
R = [r for r in csv.DictReader(open(f, encoding='utf-8')) if r['purpose_of_the_contract'].startswith('NB ')]
pl = collections.OrderedDict()
for d in PLACEMENT:
    S = [r for r in R if r['purpose_of_the_contract_1'].strip() == d]
    names = {r['contractor_name_search_for'].strip() for r in S}
    pl[d] = collections.OrderedDict([('rows', len(S)), ('distinct_contractor_names', len(names)),
                                     ('names_the_word_list_does_not_mark_as_an_organization', len({n for n in names if not ORG.search(n.upper().replace("'", '').replace('.', ''))})),
                                     ('net_listed_cost_cents', sum(money(r['cost_of_contract'], 'pl') for r in S)),
                                     ('rows_listed_at_zero', sum(1 for r in S if money(r['cost_of_contract'], 'pl') == 0))])
out['T02B_fy2024_placement_descriptions'] = collections.OrderedDict([
    ('distinct_descriptions_on_provider_payment_rows', len({r['purpose_of_the_contract_1'].strip() for r in R})),
    ('by_description', pl),
    ('rows_in_the_seven', sum(v['rows'] for v in pl.values())),
    ('distinct_contractor_names_in_the_seven', len({r['contractor_name_search_for'].strip() for r in R if r['purpose_of_the_contract_1'].strip() in PLACEMENT})),
    ('amount_cells_not_read', UNREAD['pl']),
])

# ---- T06: the same name on the contact page and on a fiscal year 2024 placement row (a name-only match: no id or address joins them)
simple = lambda n: re.sub(r'[^A-Z0-9 ]', '', re.sub(r'\(.*?\)', '', n).upper().replace('&', ' AND ')).split()
strip_tail = lambda w: [x for x in w if x not in ('INC', 'LLC', 'THE', 'SPC', 'PS')]
page_names = {' '.join(strip_tail(simple(n))) for n in foster + adopt}
row_names = {' '.join(strip_tail(simple(r['contractor_name_search_for']))) for r in R if r['purpose_of_the_contract_1'].strip() in PLACEMENT}
out['T06_name_only_matches'] = collections.OrderedDict([
    ('contact_page_names_after_simplifying', len(page_names)),
    ('fy2024_placement_contractor_names_after_simplifying', len(row_names)),
    ('names_on_both', len(page_names & row_names)),
    ('rule', 'upper case; text in brackets dropped; & read as AND; punctuation dropped; the words INC, LLC, THE, SPC and PS dropped; then equal as a whole'),
])

# ---- T03: chapter 74.15 RCW, every section the chapter's own list names
def law_text(path):
    b = open(path, encoding='utf-8', errors='replace').read()
    b = re.sub(r'(?is)<(script|style).*?</\1>', ' ', b)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', b))).strip()
toc = law_text(P('law', 'rcw_74.15_chapter.htm'))
listed = sorted(set(re.findall(r'74\.15\.(\d+[A-Z]?)\b', toc)))
have = {os.path.basename(p)[len('rcw_74.15.'):-4] for p in glob.glob(P('law', 'rcw_74.15.[0-9]*.htm'))}
own = {s: law_text(P('law', f'rcw_74.15.{s}.htm')).split(' NOTES:')[0] for s in listed if s in have}
cnt = lambda w: sum(len(re.findall(r'(?i)\b' + w, t)) for t in own.values())
out['T03_licensing_chapter'] = collections.OrderedDict([
    ('sections_in_the_chapters_list', len(listed)),
    ('of_those_pinned', len(own)),
    ('word_roster', cnt('roster')), ('word_directory', cnt('directory')), ('word_website_or_web_site', cnt('website') + cnt('web site')),
    ('word_publish', cnt('publish')),
    ('sections_with_publish', sorted(s for s, t in own.items() if re.search(r'(?i)\bpublish', t))),
    ('s090_says_unlawful_unless_licensed', 'it shall hereafter be unlawful for any agency to receive children' in own['090'] and 'unless such agency is licensed' in own['090']),
    ('s130_secretary_may', 'may be suspended, revoked, modified, or not renewed by the secretary' in own['130']),
    ('s030_publish_is_about_minimum_requirements', 'to adopt and publish minimum requirements for licensing' in own['030']),
    ('s125_probationary_months', [int({'six': 6}[m]) for m in re.findall(r'for up to (six) months|an additional (six) months', own['125'])[0] if m] +
                                  [int({'six': 6}[m]) for m in re.findall(r'for up to (six) months|an additional (six) months', own['125'])[1] if m]),
])

# ---- T04: children in CPS intakes by type of reporter, statewide, all children under 18
R = list(csv.DictReader(open(P('opendata', 'jdqv-4fu8_rows.csv'), encoding='utf-8')))
last = max(r['intake_year'] for r in R)
S = [r for r in R if r['county'] == 'STATEWIDE' and r['age_group'] == 'Under 18' and r['intake_year'] == last]
by = collections.OrderedDict()
for t in sorted({r['referent_type'] for r in S}):
    d = {r['decision']: r['child_count'] for r in S if r['referent_type'] == t}
    by[t] = [int(d['Screen In']), int(d['Screen Out'])]
NOTE = json.load(open(P('opendata', 'jdqv-4fu8_view.json'), encoding='utf-8')).get('description') or ''
out['T04_intakes_by_reporter_type'] = collections.OrderedDict([
    ('rows', len(R)), ('first_year', min(r['intake_year'] for r in R)), ('last_year', last),
    ('rows_with_a_blank_count', sum(1 for r in R if not r['child_count'].strip())),
    ('county_values', len({r['county'] for r in R})),
    ('reporter_types', len({r['referent_type'] for r in R})),
    ('statewide_under_18_last_year_screened_in_and_out_by_type', by),
    ('publisher_note_says_over_89000_children_in_intakes', 'CPS intakes involving over 89,000 children statewide' in NOTE),
    ('publisher_note_says_46000_children_in_screened_in_intakes', '46,000 total children in intakes screened in for a CPS response' in NOTE),
    ('sum_of_those_rows_screened_in', sum(v[0] for v in by.values())),
    ('sum_of_those_rows_screened_out', sum(v[1] for v in by.values())),
])

# ---- T05: children in out-of-home care on the last day of the state fiscal year
O = sorted(csv.DictReader(open(P('opendata', '4g8r-4ydu_rows.csv'), encoding='utf-8')), key=lambda r: r['state_fiscal_year'])
out['T05_children_in_out_of_home_care'] = collections.OrderedDict([
    ('rows', len(O)), ('first_fiscal_year', O[0]['state_fiscal_year']), ('last_fiscal_year', O[-1]['state_fiscal_year']),
    ('last_three', [[r['state_fiscal_year'], int(r['point_in_time_children_in'])] for r in O[-3:]]),
])

# ---- inputs
rc = list(csv.DictReader(open(P('RECEIPT.tsv'), encoding='utf-8'), delimiter='\t'))
bad = [r['path'] for r in rc if hashlib.sha256(open(P(r['path']), 'rb').read()).hexdigest() != r['sha256']]
out['inputs'] = collections.OrderedDict([('files_in_receipt', len(rc)), ('files_not_matching_their_sha256', len(bad)),
                                         ('receipt_sha256', hashlib.sha256(open(P('RECEIPT.tsv'), 'rb').read()).hexdigest())])
s = json.dumps(out, indent=1, ensure_ascii=False)
if len(sys.argv) > 2:
    open(sys.argv[2], 'w', encoding='utf-8').write(s + '\n')
print(s)
