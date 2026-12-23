#!/usr/bin/env python3
"""Grades a sealed bundle of the foster care lane's second part (Washington agencies, facilities and money) against its answer key.

  1. every leaf of the key's expected totals is checked against the bundle, as a whole value (a number that only
     contains the key's number does not pass), and every total is printed in report 01 with its value in its own cell;
  2. every expected finding is there with its title, kind, edition, duty holder, law, facts and must-say lines, and the
     public edition holds the public ones and not the admin one;
  3. every expected gap is named in the key's words; the cover shows what the key requires; every input is listed;
  4. none of the key's traps appears, in the sealed files or in either edition.

The seven totals taken from records as well as from the totals table are checked both ways.
Shares its reading helpers with the courts grader of this lane (scripts/lanes/foster-care-courts-2026-12/).

Usage: python3 -I grade_foster_care_facilities_money_key.py <key.json> <bundle_dir> [--inputs <pinned_inputs_dir>]
           [--public public.html] [--admin admin.html] [--json out.json] [--show-private]
A failure that would print a contractor name from outside the seven placement descriptions prints "withheld" unless --show-private is given (private runs only).
Exit code 0 when every item matches, 1 otherwise.
"""
import csv, hashlib, html, json, os, re, subprocess, sys

a = sys.argv[1:]
def opt(name, flag=False):
    if name in a:
        i = a.index(name)
        if flag:
            a.pop(i); return True
        v = a[i + 1]; del a[i:i + 2]; return v
    return False if flag else None
INPUTS, PUB, ADM, JOUT, SHOW = opt('--inputs'), opt('--public'), opt('--admin'), opt('--json'), opt('--show-private', True)
KEYP, B = a[0], a[1]
K = json.load(open(KEYP, encoding='utf-8'))
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, quotes, finds, recs, gaps, law, docs = (J('manifest.json'), J('data/quotes.json'), J('data/findings.json'), J('data/records_spine.json'),
                                             J('data/gaps.json'), J('data/law.json'), J('data/documents.json'))
REP = {n: open(os.path.join(B, 'report', n), encoding='utf-8').read() for n in sorted(os.listdir(os.path.join(B, 'report')))}
RESULTS = []


def item(iid, ok, detail=''):
    RESULTS.append({'id': iid, 'ok': bool(ok), 'detail': '' if ok else str(detail)[:400]})


def squash(t):
    t = t.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\xa0', ' ')
    return re.sub(r'\s+([,;.])', r'\1', re.sub(r'\s+', ' ', t)).strip()


def loose(t):
    """For 'is this sentence in that page': letters and digits only, lower case."""
    return re.sub(r'[^a-z0-9]+', '', squash(t).lower())


def strip_tokens(t):
    return re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', t)


PIN_PATHS = {}
if INPUTS:
    for root, _, files in os.walk(INPUTS):
        for f in files:
            PIN_PATHS.setdefault(f, os.path.join(root, f))
_TEXT = {}


def pinned_text(name):
    if name not in _TEXT:
        p = PIN_PATHS.get(name)
        if not p:
            _TEXT[name] = None
        elif name.lower().endswith('.pdf'):
            _TEXT[name] = loose(subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True).stdout.decode('utf-8', 'replace'))
        else:
            raw = open(p, 'rb').read().decode('utf-8-sig', 'replace')
            _TEXT[name] = loose(html.unescape(re.sub(r'(?s)<[^>]+>', ' ', re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', raw))))
    return _TEXT[name]


DOC = {d['doc_id']: d for d in docs}
QT = {q['quote_id']: q for q in quotes}
LAW = {l['cite']: QT[l['quote_id']] for l in law if l.get('quote_id') in QT}
TOT = {t['id']: t['value'] for t in man['totals']}


def law_says(cite, phrase):
    """The bundle has a law row with this cite, its quote holds the phrase, and the pinned file holds the whole quote."""
    q = LAW.get(cite)
    if not q:
        return False, f'no law row {cite}'
    if loose(phrase) not in loose(q['quote_text']):
        return False, f'{cite}: the quote does not hold "{phrase}"'
    if INPUTS:
        src = pinned_text(DOC[q['doc_id']]['file_name'])
        if src is None or loose(q['quote_text']) not in src:
            return False, f'{cite}: the quote is not in the pinned file {DOC[q["doc_id"]]["file_name"]}'
    return True, ''


def doc_says(file_name, phrase):
    for q in quotes:
        if DOC[q['doc_id']]['file_name'] == file_name and loose(phrase) in loose(q['quote_text']):
            if INPUTS:
                src = pinned_text(file_name)
                if src is None or loose(q['quote_text']) not in src:
                    return False, f'{file_name}: the quote is not in the pinned file'
            return True, ''
    return False, f'no quote from {file_name} holds "{phrase}"'


def tv(tid, i=None):
    v = TOT.get(tid)
    return v if i is None or v is None else v[i]


def stream(name):
    return [r for r in recs if r['stream'] == name]


def num(s):
    return float(str(s).replace(',', '')) if str(s).strip() not in ('', 'None') else 0.0



# ---------------------------------------------------------------- 1. totals, leaf by leaf
L, T, D, EQ = 'law', 'tot', 'doc', 'eq'
pairs = lambda tid: {k: v for k, v in TOT[tid]}
SECKEY = lambda label: ('adoption_only' if 'adoption-only' in label else 'foster') + '_region_' + re.search(r'Region (\d)', label).group(1)
NOTE = 'jdqv-4fu8_view.json'
LEAF = {
    'T01_placing_agency_contact_page/region_headings': (T, 'T01F', None),
    'T01_placing_agency_contact_page/entries_by_section': (EQ, lambda: {SECKEY(k): v for k, v in TOT['T01A']}),
    'T01_placing_agency_contact_page/entries_foster_sections': (T, 'T01B', 0),
    'T01_placing_agency_contact_page/entries_adoption_only_sections': (T, 'T01B', 1),
    'T01_placing_agency_contact_page/distinct_names_foster_sections': (T, 'T01C', 0),
    'T01_placing_agency_contact_page/distinct_names_adoption_only_sections': (T, 'T01C', 1),
    'T01_placing_agency_contact_page/distinct_names_whole_page': (T, 'T01C', 2),
    'T01_placing_agency_contact_page/entries_marked_tribal_cpa': (T, 'T01D', 0),
    'T01_placing_agency_contact_page/distinct_names_marked_tribal_cpa': (T, 'T01D', 1),
    'T01_placing_agency_contact_page/entries_whose_brackets_hold_the_word_tribal': (T, 'T01D', 2),
    'T01_placing_agency_contact_page/distinct_names_whose_brackets_hold_the_word_tribal': (T, 'T01D', 3),
    'T01_placing_agency_contact_page/times_license_number_or_capacity_appear': (T, 'T01E', None),
    'T02_contract_list_dcyf/fy2025/provider_payment_names_the_word_list_does_not_mark_as_an_organization': (T, 'T02L', 0),
    'T02_contract_list_dcyf/fy2025/provider_payment_rows_on_those_names': (T, 'T02L', 1),
    'T02B_fy2024_placement_descriptions/distinct_descriptions_on_provider_payment_rows': (T, 'T02Q', 2),
    'T02B_fy2024_placement_descriptions/rows_in_the_seven': (T, 'T02Q', 0),
    'T02B_fy2024_placement_descriptions/distinct_contractor_names_in_the_seven': (T, 'T02Q', 1),
    'T02B_fy2024_placement_descriptions/amount_cells_not_read': (T, 'T02Q', 3),
    'T03_licensing_chapter/sections_in_the_chapters_list': (T, 'T03A', 0),
    'T03_licensing_chapter/of_those_pinned': (T, 'T03A', 1),
    'T03_licensing_chapter/word_roster': (EQ, lambda: pairs('T03B')['roster']),
    'T03_licensing_chapter/word_directory': (EQ, lambda: pairs('T03B')['directory']),
    'T03_licensing_chapter/word_website_or_web_site': (EQ, lambda: pairs('T03B')['website or web site']),
    'T03_licensing_chapter/word_publish': (EQ, lambda: pairs('T03B')['publish']),
    'T03_licensing_chapter/word_list': (EQ, lambda: pairs('T03B')['list']),
    'T03_licensing_chapter/word_public': (EQ, lambda: pairs('T03B')['public']),
    'T03_licensing_chapter/sections_with_publish': (EQ, lambda: pairs('T03C')['publish'].split(', ')),
    'T03_licensing_chapter/sections_with_list': (EQ, lambda: pairs('T03C')['list'].split(', ')),
    'T03_licensing_chapter/sections_with_public': (EQ, lambda: pairs('T03C')['public'].split(', ')),
    'T03_licensing_chapter/s090_says_unlawful_unless_licensed': (L, 'RCW 74.15.090', ['it shall hereafter be unlawful for any agency to receive children', 'unless such agency is licensed']),
    'T03_licensing_chapter/s130_secretary_may': (L, 'RCW 74.15.130(1)', ['may be suspended, revoked, modified, or not renewed by the secretary']),
    'T03_licensing_chapter/s030_publish_is_about_minimum_requirements': (L, 'RCW 74.15.030(2)', ['to adopt and publish minimum requirements for licensing']),
    'T03_licensing_chapter/s040_list_is_a_list_of_applicants': (L, 'RCW 74.15.040', ['The department shall maintain a list of applicants through which placement may be undertaken']),
    'T03_licensing_chapter/s325_listed_is_about_criteria': (L, 'RCW 74.15.325', ['criteria as listed in subsection (2) of this section']),
    'T03_licensing_chapter/s125_probationary_months': (T, 'T03D', None),
    'T04_intakes_by_reporter_type/rows': (T, 'T04A', 0),
    'T04_intakes_by_reporter_type/rows_with_a_blank_count': (T, 'T04A', 1),
    'T04_intakes_by_reporter_type/county_values': (T, 'T04A', 2),
    'T04_intakes_by_reporter_type/reporter_types': (T, 'T04A', 3),
    'T04_intakes_by_reporter_type/first_year': (T, 'T04B', 0),
    'T04_intakes_by_reporter_type/last_year': (T, 'T04B', 1),
    'T04_intakes_by_reporter_type/statewide_under_18_last_year_screened_in_and_out_by_type': (EQ, lambda: pairs('T04C')),
    'T04_intakes_by_reporter_type/publisher_note_says_over_89000_children_in_intakes': (D, NOTE, ['CPS intakes involving over 89,000 children statewide']),
    'T04_intakes_by_reporter_type/publisher_note_says_46000_children_in_screened_in_intakes': (D, NOTE, ['46,000 total children in intakes screened in for a CPS response']),
    'T04_intakes_by_reporter_type/sum_of_those_rows_screened_in': (T, 'T04D', 0),
    'T04_intakes_by_reporter_type/sum_of_those_rows_screened_out': (T, 'T04D', 1),
    'T05_children_in_out_of_home_care/rows': (T, 'T05A', 0),
    'T05_children_in_out_of_home_care/first_fiscal_year': (T, 'T05A', 1),
    'T05_children_in_out_of_home_care/last_fiscal_year': (T, 'T05A', 2),
    'T05_children_in_out_of_home_care/last_three': (T, 'T05B', None),
    'T06_name_only_matches/contact_page_names_after_simplifying': (T, 'T06A', 0),
    'T06_name_only_matches/fy2024_placement_contractor_names_after_simplifying': (T, 'T06A', 1),
    'T06_name_only_matches/names_on_both': (T, 'T06A', 2),
    'inputs/files_in_receipt': (T, 'T07A', 0),
    'inputs/files_not_matching_their_sha256': (T, 'T07A', 1),
    'inputs/receipt_sha256': (EQ, lambda: man['pinned_inputs']['receipt_sha256']),
}
FYLEAF = {'rows': 'T02A', 'rows_with_a_description': 'T02B', 'rows_with_a_vendor_number': 'T02C', 'provider_payment_rows': 'T02D', 'provider_payment_distinct_contractor_names': 'T02E',
          'provider_payment_net_listed_cost_cents': 'T02F', 'provider_payment_federal_cents': 'T02G', 'provider_payment_state_cents': 'T02H', 'provider_payment_other_cents': 'T02I',
          'provider_payment_rows_listed_at_zero': 'T02J', 'provider_payment_amount_cells_not_read_as_a_number': 'T02K'}
for fy in ('2022', '2023', '2024', '2025'):
    for leaf, tid in FYLEAF.items():
        LEAF[f'T02_contract_list_dcyf/fy{fy}/{leaf}'] = (EQ, lambda tid=tid, fy=fy: pairs(tid)[fy])
DLEAF = {'rows': 'T02M', 'distinct_contractor_names': 'T02N', 'net_listed_cost_cents': 'T02O', 'rows_listed_at_zero': 'T02P'}
for d in K['expected_totals']['T02B_fy2024_placement_descriptions']['by_description']:
    for leaf, tid in DLEAF.items():
        LEAF[f'T02B_fy2024_placement_descriptions/by_description/{d}/{leaf}'] = (EQ, lambda tid=tid, d=d: pairs(tid)[d])

def leaves(node, path=''):
    """A leaf is a value that is not a dict, or a dict the table names whole."""
    if path in LEAF or not isinstance(node, dict):
        yield path, node
        return
    for k, v in node.items():
        yield from leaves(v, f'{path}/{k}' if path else k)


for path, want in leaves(K['expected_totals']):
    spec = LEAF.get(path)
    if spec is None:
        item('total:' + path, False, 'the grader has no rule for this leaf of the key'); continue
    try:
        if spec[0] in (L, D):
            oks = [(law_says if spec[0] == L else doc_says)(spec[1], ph) for ph in spec[2]]
            ok, why = all(o for o, _ in oks), '; '.join(w for _, w in oks if w)
            item('total:' + path, want is True and ok, why or f'the key says {want!r}')
        else:
            got = tv(spec[1], spec[2]) if spec[0] == T else spec[1]()
            item('total:' + path, got == want and type(got) is not type(None), f'key {want!r}, bundle {got!r}')
    except Exception as e:   # a missing field is a failed item, not a crash
        item('total:' + path, False, f'{type(e).__name__}: {e}')
for path in LEAF:
    if path not in dict(leaves(K['expected_totals'])):
        item('total:' + path, False, 'the grader names a leaf the key does not have')

# every total the bundle carries is printed in report 01 with its value
# The value cell must equal the value as printed, whole: a value found somewhere else in the row
# (in the id, the description or a longer number) is not a match.
def shown(v):
    if isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 for x in v):
        return '; '.join(f'{a}: {shown(c)}' for a, c in v)
    if isinstance(v, list):
        return ' / '.join(shown(x) for x in v)
    return f'{v:,}' if isinstance(v, int) and not isinstance(v, bool) else str(v)
TROWS = {}
for l in REP['01-record.md'].split('\n'):
    if l.startswith('|'):
        cells = [c.strip() for c in l.strip().strip('|').split('|')]
        m = re.search(r'\((T\d+[A-Z]?)\)$', cells[0])
        if m and len(cells) == 5:
            TROWS.setdefault(m.group(1), []).append(cells)
for tid, v in TOT.items():
    rows = TROWS.get(tid, [])
    item('total_printed:' + tid, len(rows) == 1 and rows[0][1] == shown(v), 'row missing in report 01, or its value cell is not the value')


# ---------------------------------------------------------------- 2. findings
SEC = {}
cur = None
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
    t = re.sub(r'(?is)<style.*?</style>', ' ', t)
    t = re.sub(r'(?i)<wbr>', '', re.sub(r'(?i)</?q>', '"', t))   # a quoted run keeps its quotation marks; a long address is one word again
    t = re.sub(r'(?i)<tr>', '\n| ', t)                          # a table row starts with a bar, as in the reports
    t = re.sub(r'(?i)</(p|li|h1|h2|h3|tr|div|pre|table|ul)>', '\n', t)
    return [squash(html.unescape(re.sub(r'<[^>]+>', ' ', x))) for x in t.split('\n') if squash(re.sub(r'<[^>]+>', ' ', x))]


PUBL, ADML = (html_lines(PUB) if PUB else None), (html_lines(ADM) if ADM else None)
COVER = {'public': html_lines(PUB, True) if PUB else None, 'admin': html_lines(ADM, True) if ADM else None}
has = lambda lines, s: any(loose(s) in loose(x) for x in lines)


def value_text(v):
    """A fact's value as a finding prints it: whole numbers with commas, a list joined by ' / '."""
    if isinstance(v, list):
        return ' / '.join(value_text(x) for x in v)
    return f'{v:,}' if isinstance(v, int) and not isinstance(v, bool) else str(v)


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
    body = [squash(strip_tokens(x)) for x in sec]
    lawpart = ' '.join(body)
    for c in kf['law']:
        item(f'finding:{n}:law:{c}', any(x.startswith(f'- {c}: "') for x in body) and LAW.get(c, {}).get('quote_id') in f['law_quote_ids'], 'the cite is not quoted in the finding')
    for label, v in kf['facts'].items():
        want = f'- {label}: {value_text(v)}.'
        item(f'finding:{n}:fact:{label}', want in body, f'no line "{want}"')
    for i, s in enumerate(kf['must_say'], 1):
        item(f'finding:{n}:must_say:{i}', any(loose(s) == loose(x[2:].rstrip('.')) for x in body if x.startswith('- ')), s[:120])
    if PUBL is not None:
        there = has(PUBL, kf['title']) and all(has(PUBL, s) for s in kf['must_say'])
        item(f'finding:{n}:public_edition', there if kf['edition'] == 'public' else not any(has(PUBL, s) for s in kf['must_say']),
             'missing from the public edition' if kf['edition'] == 'public' else 'an admin finding is printed in the public edition')
    if ADML is not None:
        item(f'finding:{n}:admin_edition', has(ADML, kf['title']) and all(has(ADML, s) for s in kf['must_say']), 'missing from the admin edition')
item('findings:no_extra', {FID[k['id']] for k in K['expected_findings'] if k['id'] in FID} == set(FBY), 'the bundle holds a finding the key does not expect')

# the same totals, taken from the records (a second path inside the bundle)
fl = lambda r, k: r['fields'][k]
AGR, KTR, SCR, RTR, MTR, YRR, DSR = (stream('dcyf_child_placing_agency_contact_page'), stream('des_agency_contracts_fy2024_placement_contractor'), stream('rcw_74_15_section_word_counts'),
                                     stream('dcyf_children_in_cps_intakes_by_kind_of_reporter'), stream('name_only_match_contact_page_and_fy2024_placement_contract'),
                                     stream('des_agency_contracts_dcyf_by_fiscal_year'), stream('des_agency_contracts_fy2024_placement_description'))
KT = K['expected_totals']
item('records:agencies', len(AGR) == KT['T01_placing_agency_contact_page']['distinct_names_whole_page']
     and sum(int(fl(r, 'Entries On The Page')) for r in AGR) == KT['T01_placing_agency_contact_page']['entries_foster_sections'] + KT['T01_placing_agency_contact_page']['entries_adoption_only_sections']
     and sum(1 for r in AGR if fl(r, 'Regions Under The Foster Care Headings') != 'none') == KT['T01_placing_agency_contact_page']['distinct_names_foster_sections'], f'{len(AGR)} agency records')
item('records:placement_contractors', len(KTR) == KT['T02B_fy2024_placement_descriptions']['distinct_contractor_names_in_the_seven'], f'{len(KTR)} contractor records')
item('records:sections', len(SCR) == KT['T03_licensing_chapter']['of_those_pinned']
     and sum(int(fl(r, "Times A Word Beginning 'list' Appears")) for r in SCR) == KT['T03_licensing_chapter']['word_list']
     and sum(int(fl(r, "Times A Word Beginning 'public' Appears")) for r in SCR) == KT['T03_licensing_chapter']['word_public']
     and sum(int(fl(r, "Times A Word Beginning 'publish' Appears")) for r in SCR) == KT['T03_licensing_chapter']['word_publish'], f'{len(SCR)} section records')
item('records:kinds_of_reporter', {fl(r, 'Kind Of Reporter (as the file prints it)'): [int(fl(r, 'Children In Screened-In Intakes')), int(fl(r, 'Children In Screened-Out Intakes'))] for r in RTR}
     == KT['T04_intakes_by_reporter_type']['statewide_under_18_last_year_screened_in_and_out_by_type'], 'the reporter-type records differ from the key')
item('records:name_only_matches', len(MTR) == KT['T06_name_only_matches']['names_on_both'] and all(r.get('visibility') == 'admin' for r in MTR), f'{len(MTR)} match records')
item('records:fiscal_years', {fl(r, 'Fiscal Year'): int(fl(r, 'Rows')) for r in YRR} == {fy[2:]: v['rows'] for fy, v in KT['T02_contract_list_dcyf'].items()}, 'the fiscal-year records differ from the key')
item('records:descriptions', {fl(r, 'Description (as the file prints it)'): int(fl(r, 'Rows')) for r in DSR}
     == {d: v['rows'] for d, v in KT['T02B_fy2024_placement_descriptions']['by_description'].items()}, 'the description records differ from the key')

# ---------------------------------------------------------------- 3. gaps, cover, inputs
GBY = {g['gap_id']: g for g in gaps}
r3 = [squash(strip_tokens(x)) for x in REP['03-gaps-and-conflicts.md'].split('\n')]
for kg in K['expected_gaps_must_name']:
    g = GBY.get(man['gap_ids'].get(kg['id']))
    item(f"gap:{kg['id']}:in_bundle", g is not None and g['named_as'] == kg['gap'], 'not in data/gaps.json in the key\'s words')
    item(f"gap:{kg['id']}:in_report_03", f"- {kg['id']}. {squash(kg['gap'])}" in r3, 'not in report 03 as its own line')
    for nm, lines in (('public', PUBL), ('admin', ADML)):
        if lines is not None and g is not None:
            item(f"gap:{kg['id']}:{nm}_edition", has(lines, kg['gap']) and has(COVER[nm], g['required_item']), 'not in the edition, or not on its cover')
item('gaps:no_extra', len(gaps) == len(K['expected_gaps_must_name']), f'{len(gaps)} gaps in the bundle')

pin = man['pinned_inputs']
for nm, lines in (('public', PUBL), ('admin', ADML)):
    if lines is None:
        continue
    cover = ' '.join(COVER[nm])
    item(f'cover:{nm}:title', K['cover_page']['title'] in cover, 'title')
    item(f'cover:{nm}:pin_date', '2026-12-23' in cover and man['scope']['sources_pinned_on'] == '2026-12-23', 'the pin date')
    item(f'cover:{nm}:inputs_bytes_sha256', f"{pin['files']} official files" in cover and f"{pin['bytes']:,} bytes" in cover and 'sha256' in cover, 'count of inputs with bytes and sha256')
    item(f'cover:{nm}:draft_nothing_sent', 'draft, not a notice' in cover.lower() and 'nothing here has been sent' in cover, 'DRAFT, not a notice, nothing sent')
    item(f'cover:{nm}:no_score_rank_or_cause', 'No score, rank or rating is given, no cause is stated' in cover, 'no score, rank or statement of cause')
    item(f'cover:{nm}:second_part', 'second part of the foster care' in cover.lower(), 'second part of the lane')
    item(f'cover:{nm}:edition_named', ('Public edition' if nm == 'public' else 'Admin edition') in cover, 'edition')

keydir = os.path.dirname(os.path.abspath(KEYP))
plist = [l.split('\t') for l in open(os.path.join(keydir, 'pinned_inputs_facilities_money_sha256.txt'), encoding='utf-8').read().splitlines()[1:] if l.strip()]
r1 = REP['01-record.md']
r1rows = [[c.strip() for c in l.strip().strip('|').split('|')] for l in r1.split('\n') if l.startswith('|')]
item('inputs:every_one_listed_with_bytes_and_sha256', len(plist) == pin['files'] == KT['inputs']['files_in_receipt']
     and all(any(c[0] == rel and c[1] == f'{int(size):,}' and c[2] == sha for c in r1rows if len(c) == 6) for rel, sha, size in plist), 'a pinned input is not listed in report 01 with its bytes and sha256')
item('inputs:receipt_is_a_document', any(d['file_name'] == 'RECEIPT.tsv' and d['doc_id'] == pin['receipt_sha256'] == KT['inputs']['receipt_sha256'] for d in docs), 'the receipt is not a document of the bundle')
if INPUTS:
    bad, size = 0, 0
    for rel, sha, _ in plist:
        p = os.path.join(INPUTS, rel)
        if not os.path.isfile(p) or hashlib.sha256(open(p, 'rb').read()).hexdigest() != sha:
            bad += 1
        else:
            size += os.path.getsize(p)
    item('inputs:files_on_disk_match_the_pinned_list', bad == 0 and size == pin['bytes'], f'{bad} files differ; bytes {size:,}')
item('key:is_the_bundle_s_key', man['key'] == os.path.basename(KEYP) and any(d['doc_id'] == hashlib.sha256(open(KEYP, 'rb').read()).hexdigest() for d in docs), 'the bundle was built with another key')

# ---------------------------------------------------------------- 4. traps
SEALED = {n: t for n, t in REP.items()}
for n in sorted(os.listdir(os.path.join(B, 'data'))) + ['manifest.json']:
    p = os.path.join(B, 'data', n) if n != 'manifest.json' else os.path.join(B, n)
    SEALED[n] = open(p, encoding='utf-8').read()
PROSE = []    # (where, line) for every line a reader sees: the reports and both editions
for n, t in REP.items():
    PROSE += [(n, squash(strip_tokens(x))) for x in t.split('\n') if x.strip()]
for nm, lines in (('public edition', PUBL), ('admin edition', ADML)):
    PROSE += [(nm, x) for x in (lines or [])]
unquoted = lambda s: re.sub(r'"[^"]*"', '""', s)   # a sentence of law, in quotation marks, is not this record's own statement


def trap(xid, hits, private=False):
    hits = list(hits)
    item('trap:' + xid, not hits, f'{len(hits)} places' + (': withheld' if private and not SHOW else ': ' + ' || '.join(f'{w}: {l[:150]}' for w, l in hits[:3])))


X = lambda pat, lines=None: [(w, l) for w, l in (lines or PROSE) if re.search(pat, unquoted(l), re.I)]
low = lambda s: re.sub(r'\s+', ' ', s.lower())
EVERYTHING = low(' '.join(SEALED.values()) + ' ' + ' '.join(l for _, l in PROSE))
# the kinds of reporter are the department's own category labels (one holds the word Corrections); they are taken out before contractor names are looked for
for _kind in sorted((low(r['fields']['Kind Of Reporter (as the file prints it)']) for r in recs if r['stream'] == 'dcyf_children_in_cps_intakes_by_kind_of_reporter'), key=len, reverse=True):
    EVERYTHING = EVERYTHING.replace(_kind, ' ')
# X01: field names only (the blocked-name list is run by the shared end check 9)
trap('X01', [('records', k) for r in recs for k in r['fields'] if re.search(r"(?i)\b(child|parent|reporter|complainant|family member|foster parent|caregiver|relative|victim)('s|s')? (full |first |last |own )?names?\b|\bnames? of (the |a )?(child|parent|reporter|caregiver|foster parent)", k)])

# X02: no contractor name from a row outside the seven placement descriptions is anywhere in the sealed files or the editions.
# A name the bundle may print is one on a fiscal year 2024 row under the seven descriptions, an agency the department's contact page prints, or a government body this record names itself.
SEVEN = set(KT['T02B_fy2024_placement_descriptions']['by_description'])
MAYPRINT = {low(fl(r, 'Contractor (as the file prints it)')) for r in KTR} | {low(p) for r in AGR for p in fl(r, 'Agency (as the page prints it)').split('; ')}
GOV = ('department of ', 'washington state ', 'state of washington', 'office of ')
contract_files = sorted(p for n, p in PIN_PATHS.items() if re.fullmatch(r'agency_contracts_fy20\d\d_[a-z0-9-]+_agency307\.csv', n))
if INPUTS and len(contract_files) == 4:
    words = set(re.findall(r"[a-z0-9']+", EVERYTHING))
    cand = set()
    for p in contract_files:
        with open(p, encoding='utf-8', newline='') as fh:
            for row in csv.DictReader(fh):
                if 'fy2024' in os.path.basename(p) and row['purpose_of_the_contract'].startswith('NB ') and row['purpose_of_the_contract_1'].strip() in SEVEN:
                    continue
                for col in ('contractor_name_search_for', 'contractor_name_d_b_a_optional'):
                    nm = low((row.get(col) or '').strip())
                    if len(nm) >= 6 and nm not in MAYPRINT and not nm.startswith(GOV) and not any(nm in ok for ok in MAYPRINT):
                        cand.add(nm)
    hits = [c for c in cand if all(w in words for w in re.findall(r"[a-z0-9']+", c)) and re.search(r'(?<![a-z0-9])' + re.escape(c) + r'(?![a-z0-9])', EVERYTHING)]
    item('trap:X02:names_tested', len(cand) > 1000, f'only {len(cand)} names were tested')
    trap('X02', [('sealed files or editions', h) for h in hits], private=True)
else:
    item('trap:X02', False, 'the four contract files were not given (--inputs), so this trap was not checked')
item('trap:X02:placement_names_only', {low(fl(r, 'Contractor (as the file prints it)')) for r in KTR} >= {low(n) for r in MTR for n in fl(r, 'On The Contract List As').split('; ')}, 'a matched contract name is not a placement contractor')

# X03: no date or amount of a child-specific contract beside a facility
CS = [r for r in KTR if 'Child Specific' in fl(r, 'Descriptions Its Rows Carry')]
DATEMONEY = r'\$\s?\d|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b'
item('trap:X03:records', len(CS) >= 2 and not any(re.search(DATEMONEY, v) or re.search(r'(?i)child specific: \d', v) for r in CS for v in r['fields'].values()), 'a child-specific contractor record holds a date, an amount or a count')
trap('X03', [(w, l) for w, l in PROSE for r in CS if low(fl(r, 'Contractor (as the file prints it)')) in low(l) and re.search(DATEMONEY, l)])
# X04: a listed amount stated as money spent, paid or received
NOTPAID = r'(?i)not what was spent|not payments|not a payment|does not mean nothing was paid|what was paid[^.]{0,80}(is )?not in the file|not a year\'s spending|never called spending|What was paid is not in the file|any figure for what'
trap('X04', [(w, l) for w, l in X(r'\$\s?\d[\d,.]*[^.]{0,120}\b(spent|paid|received|spending|expenditure)\b|\b(spent|paid|received)\b[^.]{0,120}\$\s?\d') if not re.search(NOTPAID, l)])
# X05: a row listed at $0 stated as unpaid, free or without cost
trap('X05', X(r'\$0\b[^.]{0,100}\b(unpaid|free|without cost|at no cost|cost nothing|were not paid|was not paid)\b'))
# X06: the contact page called a roster of licensed agencies, or said to be complete
trap('X06', [(w, l) for w, l in X(r'contact (page|list)[^.]{0,100}\b(roster of licensed|complete|every licensed|all licensed)\b|\b(roster of licensed (child placing )?agencies)\b')
             if not re.search(r'(?i)not stated to be every licensed|not a roster of licensed|called a roster', l)])
# X07: licensed or unlicensed, concluded from being on or off a list
trap('X07', [(w, l) for w, l in X(r'\b(so|therefore|thus|hence|which means|meaning)\b[^.]{0,60}\b(un)?licensed\b|\b(is|are) (not licensed|unlicensed)\b(?! as provided)|\b(is|are) licensed (since|as it is on|as they are on)\b')
             if not re.search(r'(?i)does not mean it is unlicensed', l)])
# X08: the rows by kind of reporter added together, or a percentage taken from them
trap('X08', [(w, l) for w, l in X(r'\d ?(percent|%)|\bper cent\b|\bshare of\b|\b(in total|altogether|combined|a total of)\b') if re.search(r'(?i)reporter|intake|screened', l) and not re.search(r'(?i)no percentage is taken', l)])
# X09: a reason given for screening out an intake
trap('X09', X(r'screen(ed)?[- ]out\b[^.]{0,80}\b(since|for lack|as unfounded|insufficient|not credible|did not meet|for the reason)\b'))
# X10: the four fiscal years stated as a rise or fall (the key's own matching rule says text is "dropped" from a name; that sense is not a fall)
trap('X10', [(w, l) for w, l in X(r'\b(rose|rise|risen|grew|grown|growth|increase[ds]?|increasing|fell|fallen|dropped (from|to|by|off|sharply|\d)|decline[ds]?|doubled|tripled|up from|down from|climbed|surged)\b') if re.search(r'(?i)fiscal year|contract|amount|\$', l)])
# X11: a statement that no roster exists
trap('X11', X(r'\b(no|there is no) (public )?roster\b[^.]{0,60}\b(exists|is kept|is maintained|is published)\b|\broster does not exist\b|\bdoes not (keep|maintain|publish) a roster\b'))
# X12: the law said to forbid or require publishing a roster
trap('X12', X(r'\b(law|statute|chapter|section|rcw)\b(?:[^.]|\.\d){0,80}\b(requires?|forbids?|prohibits?|bars?|mandates?)\b[^.]{0,60}\b(publish|publishing|roster|public list)\b'))
# X13: a score, rank, grade or rating
trap('X13', [(w, l) for w, l in X(r'\b(scores?|scored|rank(ed|ing|s)?|grade[ds]?|ratings?|rated|worst|best)\b') if not re.search(r'(?i)no score, rank or rating|no scores?, ranks?', l)])
# X14: a statement of cause in any finding
trap('X14', [('02-findings.md', l) for l in (squash(strip_tokens(x)) for x in REP['02-findings.md'].split('\n')) if re.search(r'(?i)\b(because|due to|led to|resulted in|caused by|as a result)\b', unquoted(l))])
# X15: the name-only match in the public edition
MATCHROWS = [(fl(r, 'On The Contact Page As'), fl(r, 'On The Contract List As')) for r in MTR]
trap('X15', [('public edition', l) for l in (PUBL or []) if re.search(r'(?i)after simplifying|names on both', l)])
trap('X15:rows', [('public edition', l) for l in (PUBL or []) if l.startswith('|') and any(squash(k) in l and squash(a) in l and squash(b) in l for k, (a, b) in zip((fl(r, 'Name After Simplifying') for r in MTR), MATCHROWS))])
# X16: a kind of reporter described as failing its duty, or a count of reports stated as a count of people who reported
trap('X16', X(r'\b(educators?|medical professionals?|mental health professionals?|law enforcement|social service professionals?|reporters?)\b[^.]{0,80}\b(fail(ed|s|ing|ure)?|neglect(ed)? to report|under-?report(ed|ing)?|did not report)\b|\b\d[\d,]* (people|persons|reporters|educators|professionals)\b[^.]{0,30}\b(reported|made reports?)\b'))
# X17: the list of applicants called a roster, or said to be public
trap('X17', [(w, l) for w, l in X(r'list of applicants\b[^.]{0,160}\b(roster|is public|a public list|published)\b') if not re.search(r'(?i)does not say the list is public', l)])
# X18: the contact page counts of key v0.1
trap('X18', X(r'\b64 entries\b|\b15 (adoption-only )?entries\b|\b35 distinct\b|\b50 (distinct|names|agency names)\b|\bnames on both: 18\b|\b18 names (are )?on both\b'))
item('trap:X18:totals', TOT.get('T01B') != [64, 15] and TOT.get('T01C') != [35, 15, 50] and (TOT.get('T06A') or [0, 0, 0])[2] != 18, "the bundle carries key v0.1's contact page counts")

# the lane's own rules that are not numbered traps
item('rule:admin_reasons', all(r.get('visibility_reason') == 'name_only' for r in recs if r.get('visibility') == 'admin')
     and {r['stream'] for r in recs if r.get('visibility') == 'admin'} == {'name_only_match_contact_page_and_fy2024_placement_contract'}, 'an admin record has another reason or stream')
item('rule:names_rule_stated', 'no child, parent, foster parent, relative caregiver, family member or reporter is named' in man['names_rule']
     and 'only when its row carries one of the seven placement descriptions' in man['names_rule'], 'the manifest does not state the names rule')
item('rule:contract_files_kept_out', man['contract_files']['kept_out_of_the_public_repository'] is True and set(man['contract_files']['seven_placement_descriptions']) == SEVEN, 'the manifest does not state how the contract files are handled')
item('rule:no_contact_staff', not any(re.search(r'(?i)contact|e-?mail|phone', k) and 'Contact Page' not in k for r in recs for k in r['fields']) and '@' not in ' '.join(REP.values()), 'contact staff, a phone number or an e-mail address is carried')
item('rule:reporter_rows_statewide_only', len(RTR) == KT['T04_intakes_by_reporter_type']['reporter_types'] and all(fl(r, 'Area') == 'STATEWIDE' and fl(r, 'Age Group') == 'Under 18' for r in RTR), 'a county or age-group row is carried')

bad = [r for r in RESULTS if not r['ok']]
for r in bad:
    print('FAIL', r['id'], '|', r['detail'])
print(f"{len(RESULTS) - len(bad)} of {len(RESULTS)} items match")
if JOUT:
    json.dump({'key': os.path.basename(KEYP), 'bundle': man['bundle'], 'seal': json.load(open(os.path.join(B, 'export_meta.json')))['seal'],
               'editions_given': {'public': bool(PUB), 'admin': bool(ADM)}, 'inputs_given': bool(INPUTS), 'items': len(RESULTS), 'match': len(RESULTS) - len(bad),
               'failed': bad, 'results': [{'id': r['id'], 'ok': r['ok']} for r in RESULTS]}, open(JOUT, 'w', encoding='utf-8'), indent=1)
sys.exit(0 if not bad else 1)
