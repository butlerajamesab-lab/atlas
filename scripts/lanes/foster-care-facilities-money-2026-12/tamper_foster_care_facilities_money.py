#!/usr/bin/env python3
"""Tamper tests for the foster care lane's facilities and money packet: does the grader fail when it should?

Each test copies the sealed bundle and the two editions into a work folder, breaks one thing, runs the grader and looks for the
one item that should fail. A test passes when that item fails. One control run on the untouched copy must match every item.
Three more tests break a sealed file and expect the shared end checks (check_bundle.py) to fail on quotes or the seal.

The wording traps are tested with one planted sentence each. That shows the pattern fires on that sentence; it does not show
the pattern catches every way of saying the same thing.

Two tests plant a contractor name taken from a row outside the seven placement descriptions. It is picked at run time from the
fiscal year 2025 contract file, written only into the work folder, and never printed. The work folder is deleted at the end.
Shares its helpers with the courts packet's tamper script of this lane.

Usage: python3 -I tamper_foster_care_facilities_money.py <key.json> <bundle_dir> <pinned_inputs_dir> <public.html> <admin.html> <export-format tools dir> <work_dir> [--json out.json]
"""
import concurrent.futures, csv, json, os, re, shutil, subprocess, sys

a = sys.argv[1:]
JOUT = None
if '--json' in a:
    i = a.index('--json'); JOUT = a[i + 1]; del a[i:i + 2]
KEYP, B, INPUTS, PUB, ADM, TOOLS, WORK = [os.path.abspath(x) for x in a[:7]]
HERE = os.path.dirname(os.path.abspath(__file__))
GRADER = os.path.join(HERE, 'grade_foster_care_facilities_money_key.py')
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
SP0 = json.load(open(os.path.join(B, 'data', 'records_spine.json'), encoding='utf-8'))
S_AG, S_KT, S_SEC, S_REP, S_MT, S_FY, S_DS = ('dcyf_child_placing_agency_contact_page', 'des_agency_contracts_fy2024_placement_contractor', 'rcw_74_15_section_word_counts',
                                              'dcyf_children_in_cps_intakes_by_kind_of_reporter', 'name_only_match_contact_page_and_fy2024_placement_contract',
                                              'des_agency_contracts_dcyf_by_fiscal_year', 'des_agency_contracts_fy2024_placement_description')
first = lambda stream, pred=lambda r: True: next(r for r in SP0 if r['stream'] == stream and pred(r))
CSREC = first(S_KT, lambda r: 'Child Specific' in r['fields']['Descriptions Its Rows Carry'])     # a contractor the bundle already names under a child-specific description
CSNAME = CSREC['fields']['Contractor (as the file prints it)']
MT0 = first(S_MT)
squash = lambda s: re.sub(r'\s+', ' ', s).strip()
loose = lambda s: re.sub(r'[^a-z0-9$]+', ' ', s.lower()).strip()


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


def spine_drop(d, pred):
    s = J(d, 'data/records_spine.json'); keep = [r for r in s if not pred(r)]
    if len(keep) == len(s):
        raise RuntimeError('no record matched')
    W(d, 'data/records_spine.json', keep)


def spine_add(d, like, **changes):
    s = J(d, 'data/records_spine.json')
    r = json.loads(json.dumps(next(x for x in s if x['record_id'] == like['record_id'])))
    r['record_id'] = '0' * 64; r['entity_id'] = r['entity_id'] + ':added'
    r['fields'].update(changes)
    W(d, 'data/records_spine.json', s + [r])


def pairs_total(d, tid, label, fn):
    total(d, tid, lambda v: [[k, fn(x) if k == label else x] for k, x in v])


def line_edit(d, p, sentence, fn, edition=False):
    """Changes the one line of a report that holds this sentence of the key (compared without case or punctuation)."""
    fp = os.path.join(d, p) if edition else os.path.join(d, 'bundle', p)
    L = open(fp, encoding='utf-8').read().split('\n'); n = 0
    for i, l in enumerate(L):
        if loose(sentence) in loose(re.sub(r'\[[A-Z]:[0-9a-f]+\]', '', l)):
            L[i] = fn(l); n += 1
    if not n:
        raise RuntimeError('the sentence is not in ' + p)
    open(fp, 'w', encoding='utf-8').write('\n'.join(L))


def html_cut(d, which, sentence):
    """Cuts a sentence of the key from an edition: the first 40 characters of it that the page holds as typed."""
    fp = os.path.join(d, which + '.html'); t = open(fp, encoding='utf-8').read()
    for i in range(0, max(1, len(sentence) - 40), 8):
        piece = sentence[i:i + 40]
        if piece in t:
            open(fp, 'w', encoding='utf-8').write(t.replace(piece, '(cut)')); return
    raise RuntimeError('no piece of the sentence is in the edition')


def must_say_index(n, phrase):
    return next(i for i, s in enumerate(KF[n]['must_say'], 1) if phrase in s)


def pick_other_contractor():
    """One contractor name from a fiscal year 2025 row that the bundle may not print, for the two planting tests. Never printed."""
    may = {r['fields']['Contractor (as the file prints it)'].lower() for r in SP0 if r['stream'] == S_KT} | {p.lower() for r in SP0 if r['stream'] == S_AG for p in r['fields']['Agency (as the page prints it)'].split('; ')}
    fn = next(f for f in sorted(os.listdir(os.path.join(INPUTS, 'des'))) if re.fullmatch(r'agency_contracts_fy2025_[a-z0-9-]+_agency307\.csv', f))
    with open(os.path.join(INPUTS, 'des', fn), encoding='utf-8', newline='') as fh:
        for row in csv.DictReader(fh):
            n = squash(row.get('contractor_name_search_for') or '')
            if (len(n.split()) >= 3 and len(n) >= 16 and re.fullmatch(r"[A-Za-z &]+", n) and re.search(r'(?i)\b(LLC|INC|SERVICES|CENTER|ASSOCIATION)\b', n)
                    and not n.lower().startswith(('department of ', 'washington state ', 'state of washington', 'office of ')) and not any(n.lower() in m or m in n.lower() for m in may)):
                return n
    raise RuntimeError('no name to plant was found')


OTHER = pick_other_contractor()
FIRST_INPUT_SHA = open(os.path.join(os.path.dirname(KEYP), 'pinned_inputs_facilities_money_sha256.txt'), encoding='utf-8').read().splitlines()[1].split('\t')[1]
t01, t02, t03 = 'report/01-record.md', 'report/02-findings.md', 'report/03-gaps-and-conflicts.md'
TT = 'total:T01_placing_agency_contact_page/'
T = [   # (name, what is broken, the item that must fail, the change)
    ('total_value', "the contact page's entries are set back to key v0.1's count (71 to 64)", TT + 'entries_foster_sections', lambda d: total(d, 'T01B', lambda v: [64, v[1]])),
    ('total_section', "one region's entries are changed (10 to 11)", TT + 'entries_by_section', lambda d: pairs_total(d, 'T01A', 'Region 1, foster care', lambda x: x + 1)),
    ('total_list', "a section is dropped from the sections that hold a word beginning 'list'", 'total:T03_licensing_chapter/sections_with_list', lambda d: pairs_total(d, 'T03C', 'list', lambda x: '040')),
    ('total_word', "the count of 'public' is changed (5 to 4)", 'total:T03_licensing_chapter/word_public', lambda d: pairs_total(d, 'T03B', 'public', lambda x: x - 1)),
    ('total_money', 'a listed amount is changed by one cent', 'total:T02_contract_list_dcyf/fy2025/provider_payment_net_listed_cost_cents', lambda d: pairs_total(d, 'T02F', '2025', lambda x: x + 1)),
    ('total_zero_rows', 'the rows listed at $0 under one description are changed (61 to 60)', 'total:T02B_fy2024_placement_descriptions/by_description/Child Placing Agency (CPA)/rows_listed_at_zero',
     lambda d: pairs_total(d, 'T02P', 'Child Placing Agency (CPA)', lambda x: x - 1)),
    ('total_reporter', "one kind of reporter's count is changed by one", 'total:T04_intakes_by_reporter_type/statewide_under_18_last_year_screened_in_and_out_by_type',
     lambda d: pairs_total(d, 'T04C', 'Educator', lambda x: [x[0] + 1, x[1]])),
    ('total_match', "the names on both lists are set back to key v0.1's count (20 to 18)", 'total:T06_name_only_matches/names_on_both', lambda d: total(d, 'T06A', lambda v: [v[0], v[1], 18])),
    ('total_receipt', "the fingerprint of the input set is changed", 'total:inputs/receipt_sha256',
     lambda d: (lambda m: W(d, 'manifest.json', dict(m, pinned_inputs=dict(m['pinned_inputs'], receipt_sha256='f' * 64))))(J(d, 'manifest.json'))),
    ('law_quote_changed', "a quoted sentence of law is changed ('may' to 'shall')", 'total:T03_licensing_chapter/s130_secretary_may', lambda d: quote_edit(d, 'RCW 74.15.130(1)', 'may be suspended', 'shall be suspended')),
    ('law_quote_not_in_source', 'a word is added to a quoted sentence of law', 'total:T03_licensing_chapter/s040_list_is_a_list_of_applicants', lambda d: quote_edit(d, 'RCW 74.15.040', 'a list of applicants', 'a public list of applicants')),
    ('law_row_missing', 'a law row is removed (RCW 74.15.325)', 'total:T03_licensing_chapter/s325_listed_is_about_criteria', lambda d: drop_law(d, 'RCW 74.15.325')),
    ('record_agency_removed', 'an agency record is removed', 'records:agencies', lambda d: spine_drop(d, lambda r: r['record_id'] == first(S_AG)['record_id'])),
    ('record_contractor_added', 'a contractor record is added', 'records:placement_contractors', lambda d: spine_add(d, first(S_KT))),
    ('record_section', "a section's count of 'list' is changed in the record", 'records:sections',
     lambda d: spine(d, lambda r: r['entity_id'] == 'wa-law:RCW 74.15.040', lambda r: r['fields'].__setitem__("Times A Word Beginning 'list' Appears", '2'))),
    ('record_reporter', "a kind of reporter's count is changed in the record", 'records:kinds_of_reporter',
     lambda d: spine(d, lambda r: r['stream'] == S_REP and r['fields']['Kind Of Reporter (as the file prints it)'] == 'Educator', lambda r: r['fields'].__setitem__('Children In Screened-In Intakes', '10415'))),
    ('record_match_made_public', 'a name-only match record is marked public', 'records:name_only_matches', lambda d: spine(d, lambda r: r['record_id'] == MT0['record_id'], lambda r: r.__setitem__('visibility', 'public'))),
    ('record_fiscal_year', "a fiscal year's rows are changed in the record", 'records:fiscal_years', lambda d: spine(d, lambda r: r['stream'] == S_FY and r['fields']['Fiscal Year'] == '2025', lambda r: r['fields'].__setitem__('Rows', '2641'))),
    ('record_description', "a description's rows are changed in the record", 'records:descriptions',
     lambda d: spine(d, lambda r: r['stream'] == S_DS and r['fields']['Description (as the file prints it)'] == 'Emergent Placement Services', lambda r: r['fields'].__setitem__('Rows', '17'))),
    ('reporter_county_row', 'a county row is carried for a kind of reporter', 'rule:reporter_rows_statewide_only',
     lambda d: spine(d, lambda r: r['stream'] == S_REP and r['fields']['Kind Of Reporter (as the file prints it)'] == 'Educator', lambda r: r['fields'].__setitem__('Area', 'King'))),
    ('finding_removed', 'a finding is removed', 'finding:F03:present', lambda d: findings(d, lambda f: [x for x in f if x['finding_id'] != FID['F03']])),
    ('finding_title', "a finding's title is changed", 'finding:F01:title', lambda d: findings(d, lambda f: [dict(x, title='The state hides its roster') if x['finding_id'] == FID['F01'] else x for x in f])),
    ('finding_kind', "a finding's kind is changed", 'finding:F06:kind', lambda d: findings(d, lambda f: [dict(x, kind_in_the_answer_key='law against the record') if x['finding_id'] == FID['F06'] else x for x in f])),
    ('finding_made_public', 'the admin finding is marked public', 'finding:F08:edition', lambda d: findings(d, lambda f: set_vis(f, FID['F08'], 'public'))),
    ('finding_count', "a finding's count is changed", 'finding:F02:count_is_distinct_entities', lambda d: findings(d, lambda f: [dict(x, count=x['count'] + 1) if x['finding_id'] == FID['F02'] else x for x in f])),
    ('finding_duty_holder', "a finding's duty holder is changed", 'finding:F04:duty_holder', lambda d: findings(d, lambda f: [dict(x, duty_holder='Each contractor') if x['finding_id'] == FID['F04'] else x for x in f])),
    ('fact_changed', 'a fact line is changed (71 to 72)', 'finding:F02:fact:entries under the foster care headings',
     lambda d: text_edit(d, t02, '- entries under the foster care headings: 71.', '- entries under the foster care headings: 72.')),
    ('fact_longer', 'a fact line gets a digit in front (53 to 153)', 'finding:F02:fact:distinct agency names on the whole page',
     lambda d: text_edit(d, t02, '- distinct agency names on the whole page: 53.', '- distinct agency names on the whole page: 153.')),
    ('must_say_removed', 'a must-say line is removed (finding 02: entries are more than agencies)', f"finding:F02:must_say:{must_say_index('F02', 'entries are more than agencies')}",
     lambda d: line_edit(d, t02, 'entries are more than agencies', lambda l: '- (line removed)')),
    ('must_say_reworded', "a must-say line is reworded (finding 04: a row at $0)", f"finding:F04:must_say:{must_say_index('F04', 'does not mean nothing was paid')}",
     lambda d: text_edit(d, t02, 'it does not mean nothing was paid', 'it means nothing was paid', 9)),
    ('law_cite_removed', "a finding's law cite is removed from its text", 'finding:F01:law:RCW 74.15.040', lambda d: text_edit(d, t02, '- RCW 74.15.040: "', '- A section: "', 99)),
    ('gap_removed', 'a gap is removed from report 03', 'gap:G07:in_report_03', lambda d: line_edit(d, t03, KG['G07'], lambda l: '- (removed)')),
    ('gap_reworded', "a gap's words are changed in the data", 'gap:G01:in_bundle',
     lambda d: W(d, 'data/gaps.json', [dict(g, named_as='The department hides its roster.') if g['gap_id'] == GID['G01'] else g for g in J(d, 'data/gaps.json')])),
    ('gap_extra', 'a gap is dropped from the data', 'gaps:no_extra', lambda d: W(d, 'data/gaps.json', J(d, 'data/gaps.json')[:-1])),
    ('total_row_removed', "a total's row is removed from report 01", 'total_printed:T05B', lambda d: text_edit(d, t01, '(T05B)', '(removed)')),
    ('total_cell_zero', "a printed total of 0 is changed to 999 (the id beside it still holds a 0)", 'total_printed:T01E', lambda d: text_edit(d, t01, '(T01E) | 0 |', '(T01E) | 999 |')),
    ('total_cell_longer', "a printed total gets a digit in front (the right digits are still inside it)", 'total_printed:T04D', lambda d: text_edit(d, t01, '(T04D) | 54,507 / 82,297 |', '(T04D) | 154,507 / 82,297 |')),
    ('input_sha_changed', "an input's fingerprint is changed in report 01", 'inputs:every_one_listed_with_bytes_and_sha256', lambda d: text_edit(d, t01, FIRST_INPUT_SHA, 'f' * 64, 99)),
    ('other_key', 'the bundle names key v0.1', 'key:is_the_bundle_s_key', lambda d: W(d, 'manifest.json', dict(J(d, 'manifest.json'), key='WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.1.json'))),
    ('admin_reason', "an admin record's reason is changed", 'rule:admin_reasons', lambda d: spine(d, lambda r: r['record_id'] == MT0['record_id'], lambda r: r.__setitem__('visibility_reason', 'single_record'))),
    ('names_rule_cut', 'the names rule is cut from the manifest', 'rule:names_rule_stated', lambda d: W(d, 'manifest.json', dict(J(d, 'manifest.json'), names_rule='names are handled with care'))),
    ('contract_files_flag', 'the manifest no longer says the contract files are kept out of the public repository', 'rule:contract_files_kept_out',
     lambda d: (lambda m: W(d, 'manifest.json', dict(m, contract_files=dict(m['contract_files'], kept_out_of_the_public_repository=False))))(J(d, 'manifest.json'))),
    ('contact_staff_field', 'an agency record gets a field for a contact e-mail', 'rule:no_contact_staff', lambda d: spine(d, lambda r: r['record_id'] == first(S_AG)['record_id'], lambda r: r['fields'].__setitem__('Staff E-mail', 'withheld'))),
    ('public_shows_admin_finding', "the admin finding's lines are printed in the public edition", 'finding:F08:public_edition', lambda d: plant_html(d, 'public', KF['F08']['must_say'][0] + '.')),
    ('public_missing_must_say', 'a must-say line is cut from the public edition', 'finding:F04:public_edition', lambda d: text_edit(d, 'public.html', 'it does not mean nothing was paid', '(cut)', 9, edition=True)),
    ('admin_missing_finding', 'a line of the admin finding is cut from the admin edition', 'finding:F08:admin_edition', lambda d: html_cut(d, 'admin', KF['F08']['must_say'][0])),
    ('cover_no_bytes', 'the byte count is cut from the public cover', 'cover:public:inputs_bytes_sha256', lambda d: in_cover(d, 'public', f"{MAN['pinned_inputs']['bytes']:,} bytes", 'many bytes')),
    ('cover_no_date', 'the pin date is cut from the admin cover', 'cover:admin:pin_date', lambda d: in_cover(d, 'admin', '2026-12-23', 'this month')),
    ('cover_not_second_part', 'the cover no longer says which part of the lane this is', 'cover:public:second_part', lambda d: (in_cover(d, 'public', 'second part', 'next part'), in_cover(d, 'public', 'Second part', 'Next part'))),
    ('cover_not_a_draft', 'the cover no longer says nothing has been sent', 'cover:admin:draft_nothing_sent', lambda d: in_cover(d, 'admin', 'nothing here has been sent', 'this is ready to send')),
    ('cover_no_score_line', 'the no-score line is cut from the public cover', 'cover:public:no_score_rank_or_cause', lambda d: in_cover(d, 'public', 'No score, rank or rating is given', 'Ratings follow')),
    ('cover_gap', 'a gap is cut from the public cover', 'gap:G03:public_edition',
     lambda d: in_cover(d, 'public', next(g['required_item'] for g in J(d, 'data/gaps.json') if g['gap_id'] == GID['G03']), '(cut)')),
    ('x01_field', "a record gets a field for a child's name", 'trap:X01', lambda d: spine(d, lambda r: r['record_id'] == CSREC['record_id'], lambda r: r['fields'].__setitem__("Child's Name", 'withheld'))),
    ('x02_name', 'a contractor name from outside the seven descriptions is planted in a report', 'trap:X02', lambda d: plant(d, 'A contract is also held by ' + OTHER + '.')),
    ('x02_public', 'a contractor name from outside the seven descriptions is planted in the public edition', 'trap:X02', lambda d: plant_html(d, 'public', 'A contract is also held by ' + OTHER.upper() + '.')),
    ('x02_match', 'a name-only match record names a contractor that is not a placement contractor', 'trap:X02:placement_names_only',
     lambda d: spine(d, lambda r: r['record_id'] == MT0['record_id'], lambda r: r['fields'].__setitem__('On The Contract List As', 'withheld'))),
    ('x03_record', "a child-specific contractor's record gets an amount", 'trap:X03:records', lambda d: spine(d, lambda r: r['record_id'] == CSREC['record_id'], lambda r: r['fields'].__setitem__('Listed Amount', '$1.00'))),
    ('x03', 'planted: an amount beside a facility that holds a child-specific contract', 'trap:X03', lambda d: plant(d, CSNAME + ' holds a contract listed at $350,000.00.')),
    ('x03_date', 'planted in the public edition: a date beside such a facility', 'trap:X03', lambda d: plant_html(d, 'public', 'The contract of ' + CSNAME + ' began on 2023-09-01.')),
    ('x04', 'planted: a listed amount stated as money paid', 'trap:X04', lambda d: plant(d, 'The department paid $4,717,656.52 to in-state facilities.')),
    ('x05', 'planted: rows at $0 stated as unpaid', 'trap:X05', lambda d: plant(d, 'The 61 rows listed at $0 were unpaid.')),
    ('x06', 'planted: the contact page as a roster of licensed agencies', 'trap:X06', lambda d: plant(d, 'The contact page is the roster of licensed agencies.')),
    ('x06_complete', 'planted: the contact page as every licensed agency', 'trap:X06', lambda d: plant(d, 'The contact page lists every licensed agency in the state.')),
    ('x07', 'planted: unlicensed, concluded from a list', 'trap:X07', lambda d: plant(d, 'This contractor is not on the page, so it is unlicensed.')),
    ('x08_sum', 'planted: the kinds of reporter added together', 'trap:X08', lambda d: plant(d, 'In total 136,804 children were in reports from these reporters.')),
    ('x08_percent', 'planted: a percentage from the reporter rows', 'trap:X08', lambda d: plant(d, 'Educators made 19 percent of the reports that were screened in.')),
    ('x09', 'planted: a reason for screening out', 'trap:X09', lambda d: plant(d, 'Most of those intakes were screened out for lack of evidence.')),
    ('x10', 'planted: the four years as a rise', 'trap:X10', lambda d: plant(d, 'The listed contract amount rose from fiscal year 2022 to fiscal year 2025.')),
    ('x10_dropped', 'planted: the four years as a fall', 'trap:X10', lambda d: plant(d, 'Contractor names dropped from 758 to 501 in the contract list.')),
    ('x11', 'planted: no roster exists', 'trap:X11', lambda d: plant(d, 'The department does not keep a roster.')),
    ('x12', 'planted: the law forbids publishing a roster', 'trap:X12', lambda d: plant(d, 'Chapter 74.15 RCW forbids publishing a roster.')),
    ('x12_requires', 'planted: the law requires a public list', 'trap:X12', lambda d: plant(d, 'The law requires the department to keep a public list.')),
    ('x13', 'planted: a rank', 'trap:X13', lambda d: plant(d, 'This agency ranks last in the state.')),
    ('x14', 'planted in a finding: a statement of cause', 'trap:X14', lambda d: plant(d, 'The column is blank because the department stopped entering it.', t02)),
    ('x15', 'planted in the public edition: the name-only match', 'trap:X15', lambda d: plant_html(d, 'public', 'There are 20 names on both lists.')),
    ('x15_rows', "planted in the public edition: a row of the name-only match", 'trap:X15:rows',
     lambda d: plant_html(d, 'public', '<table><tr><td>' + MT0['fields']['Name After Simplifying'] + '</td><td>' + MT0['fields']['On The Contact Page As'] + '</td><td>' + MT0['fields']['On The Contract List As'] + '</td></tr></table>')),
    ('x16', 'planted: a kind of reporter failing its duty', 'trap:X16', lambda d: plant(d, 'Educators failed to report in many cases.')),
    ('x16_people', 'planted: a count of children stated as a count of people who reported', 'trap:X16', lambda d: plant(d, 'In 2022, 10,414 educators reported a child.')),
    ('x17', 'planted: the list of applicants as a public list', 'trap:X17', lambda d: plant(d, 'The department keeps a list of applicants, which is a public list.')),
    ('x18', "planted: key v0.1's count of entries", 'trap:X18', lambda d: plant(d, 'The page has 64 entries under its foster care headings.')),
    ('x18_totals', "the totals carry key v0.1's counts of names", 'trap:X18:totals', lambda d: total(d, 'T01C', lambda v: [35, 15, 50])),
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
results.append(seal_test('seal_byte', 'one character of a sealed data file is changed', 11, lambda d: text_edit(d, 'data/records.json', '"2022"', '"2021"')))
results.append(seal_test('seal_quote', 'a quote is changed without its id', 2, lambda d: quote_edit(d, 'RCW 74.15.090', 'unlawful', 'lawful')))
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
