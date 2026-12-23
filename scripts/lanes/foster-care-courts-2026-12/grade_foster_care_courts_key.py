#!/usr/bin/env python3
"""Grades a sealed foster care lane bundle (courts, guardians ad litem and mandated reporting) against its answer key.

It shares no code with the builder. It reads the key, the bundle's own files, the pinned inputs and, when given, the two
readable editions, and checks four things:

  1. every leaf of the key's expected totals is carried by the bundle with the key's value, and every yes/no leaf rests on a
     sentence the bundle quotes and the pinned file holds;
  2. every expected finding is there with its title, kind, edition, duty holder, law, facts and must-say lines, and the
     admin finding and the leads are out of the public edition;
  3. every expected gap is named, and the cover shows what the key says it must show;
  4. none of the key's traps (X01 to X20) appears.

What this grade does not prove: that the key is right. The key's own second count does that (compare_key_to_recount_v1.py).
A trap about wording is checked by pattern, so it catches the phrasings listed here and no others; each pattern is in this file.
Trap X01 (names of children, parents, family members, reporters) is checked here only by field name; the shared end check 9
runs the project's blocked-name list, which this script does not hold.

Usage: python3 -I grade_foster_care_courts_key.py <key.json> <bundle_dir> --inputs <pinned_inputs_dir>
           [--public public.html] [--admin admin.html] [--json out.json] [--show-private]
A failure that would print a value from the contribution file prints "withheld" unless --show-private is given (private runs only).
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
D13, F26 = 'RCW 13.34.100', 'RCW 26.12.175'
A21, RT, GJ, GJR, OF, DK = ('2021-dependent-children-annual-report.pdf', 'ResidentialTimeSummaryReport2016.pdf', '20_GJS_Chapter7.pdf',
                            '21_GJS_Chapter7Recommendations.pdf', 'OFCO_Annual_Report_2026.pdf', 'cjc_docket.html')
FIL, STF, PDC, LRF = stream('aoc_juvenile_dependency_filings'), stream('aoc_superior_court_staffing'), stream('pdc_superior_court_judge_contribution_counts'), stream('local_court_rule_file_word_count_unread')
by_ent = lambda rows: {r['entity_id']: r for r in rows}
whole = lambda r: not r['entity_id'].startswith(('wa-county:', 'wa-superior-court:')) or r['entity_id'].split(':', 1)[1].lower().startswith('statewide')   # the table's own total row
FILC, STFC, PDCC = [r for r in FIL if not whole(r)], [r for r in STF if not whole(r)], [r for r in PDC if not whole(r)]
pairs = lambda v: {k: n for k, n in v} if isinstance(v, list) else v

LEAF = {
    'T01_background_record/dependency_RCW_13.34.100/program_shall_maintain_record': (L, D13 + '(3)', 'shall maintain a background information record'),
    'T01_background_record/dependency_RCW_13.34.100/state_patrol_check': (L, D13 + '(3)(i)', 'Washington state patrol criminal identification section'),
    'T01_background_record/dependency_RCW_13.34.100/fbi_fingerprint_check': (L, D13 + '(3)(i)', 'national check from the federal bureau of investigation based on the submission of fingerprints'),
    'T01_background_record/dependency_RCW_13.34.100/criminal_history_years': (T, 'T01C', 0),
    'T01_background_record/dependency_RCW_13.34.100/record_updated_annually': (L, D13 + '(3), updates', 'shall be updated annually'),
    'T01_background_record/dependency_RCW_13.34.100/fingerprint_check_every_three_years': (L, D13 + '(3), updates', 'every three years'),
    'T01_background_record/dependency_RCW_13.34.100/made_available_to_court': (L, D13 + '(3), to the court', 'shall be made available to the court'),
    'T01_background_record/dependency_RCW_13.34.100/parties_get_copy': (L, D13 + '(3), copy to the parties', 'shall provide the parties or their attorneys with a copy'),
    'T01_background_record/dependency_RCW_13.34.100/criminal_part_not_disclosed_to_parties': (L, D13 + '(3), criminal part withheld', 'shall not be disclosed to the parties'),
    'T01_background_record/dependency_RCW_13.34.100/must_list_registry_removals': (L, D13 + '(3)(g)', 'removed from a guardian ad litem registry'),
    'T01_background_record/dependency_RCW_13.34.100/must_list_founded_abuse_or_neglect': (L, D13 + '(3)(h)', 'Founded allegations of abuse or neglect'),
    'T01_background_record/dependency_RCW_13.34.100/court_shall_remove_volunteer_removed_elsewhere': (L, D13 + '(9)', "removed from another county's registry"),
    'T01_background_record/dependency_RCW_13.34.100/legislature_2017_finding_says_no_requirement_that_a_county_act': (L, D13 + ', finding of 2017 c 99 s 1', 'there is no requirement that a county must act on that information'),
    'T01_background_record/family_law_RCW_26.12.175/program_shall_maintain_record': (L, F26 + '(3)', 'shall maintain a background information record'),
    'T01_background_record/family_law_RCW_26.12.175/state_patrol_check': (L, F26 + '(3)(i)', 'Washington state patrol criminal identification section'),
    'T01_background_record/family_law_RCW_26.12.175/fbi_or_fingerprint_words': (T, 'T01B', None),
    'T01_background_record/family_law_RCW_26.12.175/criminal_history_years': (T, 'T01C', 1),
    'T01_background_record/family_law_RCW_26.12.175/record_updated_annually': (L, F26 + '(3), updates', 'shall be updated annually'),
    'T01_background_record/family_law_RCW_26.12.175/made_available_to_court': (L, F26 + '(3), to the court', 'shall be made available to the court'),
    'T01_background_record/family_law_RCW_26.12.175/parties_get_copy': (L, F26 + '(3), copy to the parties', 'shall provide the parties or their attorneys with a copy'),
    'T01_background_record/family_law_RCW_26.12.175/criminal_part_not_disclosed_to_parties': (L, F26 + '(3), criminal part withheld', 'shall not be disclosed to the parties'),
    'T01_background_record/family_law_RCW_26.12.175/court_may_order_parents_to_pay': (L, F26 + '(1)(d)', 'may order either or both parents to pay'),
    'T01_background_record/family_law_RCW_26.12.175/county_pays_if_both_indigent_subject_to_appropriation': (L, F26 + '(1)(d)', 'the county shall bear the cost of the guardian, subject to appropriation'),
    'T02_no_bar/sections_read': (EQ, lambda: sorted(r['fields']['Citation'].replace('RCW ', '') for r in stream('law_text_measure') if r['fields']['What Was Counted'].startswith('sentences joining'))),
    'T02_no_bar/total': (EQ, lambda: sum(tv('T02B')) if tv('T02A') == len(tv('T02B')) else None),
    'T02_no_bar/words_requiring_a_public_record_of_the_check': (T, 'T02C', None),
    'T03_grievance_rule/confidential_until_merit': (L, 'GALR 7(e)', 'confidentiality of complaints until merit has been found'),
    'T03_grievance_rule/limit_days_case_pending': (T, 'T03A', 0),
    'T03_grievance_rule/limit_days_after_case': (T, 'T03A', 1),
    'T03_grievance_rule/record_for_own_reference': (L, 'GALR 7(h)', 'For its own reference purposes'),
    'T03_grievance_rule/removal_notice_to_state_court_administrator': (L, 'GALR 7(i)', 'shall send notice of such removal to the Office of the Administrator of the Courts'),
    'T03_grievance_rule/forwarded_not_less_than_biannually': (L, 'GALR 7(i)', 'not less than biannually'),
    'T03_grievance_rule/times_the_word_public_appears': (T, 'T03B', None),
    'T04_judicial_conduct/rule_2_15_paragraphs': (T, 'T04A', 0),
    'T04_judicial_conduct/rule_2_15_should': (T, 'T04A', 1),
    'T04_judicial_conduct/rule_2_15_shall': (T, 'T04A', 2),
    'T04_judicial_conduct/rule_2_15_names_guardians_ad_litem': (T, 'T04A', 3),
    'T04_judicial_conduct/rule_2_15_comment_not_required': (L, 'Code of Judicial Conduct Rule 2.15, comment [1]', 'Judges are not required to report'),
    'T04_judicial_conduct/rule_2_11_A_shall_self_disqualify': (L, 'Code of Judicial Conduct Rule 2.11(A)', 'A judge shall self-disqualify'),
    'T04_judicial_conduct/rule_2_11_A_4_reserved': (L, 'Code of Judicial Conduct Rule 2.11(A)(4)', '(4) [Reserved.]'),
    'T04_judicial_conduct/rule_2_11_D_may': (L, 'Code of Judicial Conduct Rule 2.11(D)', 'A judge may self-disqualify'),
    'T04_judicial_conduct/rule_2_12_A_shall_require_staff_and_officials': (L, 'Code of Judicial Conduct Rule 2.12(A)', 'A judge shall require court staff, court officials'),
    'T05_mandated_reporting/report_within_48_hours': (L, 'RCW 26.44.030(1)(h)', 'in no case longer than 48 hours'),
    'T05_mandated_reporting/to_law_enforcement_24_hours': (L, 'RCW 26.44.030(4), emergency cases', 'within 24 hours'),
    'T05_mandated_reporting/to_law_enforcement_72_hours': (L, 'RCW 26.44.030(4), all other cases', 'within 72 hours'),
    'T05_mandated_reporting/investigation_90_days': (L, 'RCW 26.44.030(13)(a)', 'longer than 90 days'),
    'T05_mandated_reporting/guardians_ad_litem_are_reporters': (L, 'RCW 26.44.030(1)(e)', 'also applies to guardians ad litem'),
    'T05_mandated_reporting/failure_is_gross_misdemeanor': (L, 'RCW 26.44.080', 'shall be guilty of a gross misdemeanor'),
    'T06_hearing_deadlines/shelter_care_72_hours': (L, 'RCW 13.34.065(1)(a)', 'shelter care hearing within 72 hours'),
    'T06_hearing_deadlines/fact_finding_75_days': (L, 'RCW 13.34.070(1)', 'no later than seventy-five days after the filing of the petition'),
    'T06_hearing_deadlines/aoc_2021_report_quotes_the_75_day_rule': (D, A21, 'RCW 13.34.070(1): The fact-finding hearing on the petition shall be held'),
    'T06_hearing_deadlines/aoc_2021_pct_within_75_days': (T, 'T06A', None),
    'T06_hearing_deadlines/aoc_2021_rise_in_points_from_2020': (T, 'T06B', None),
    'T06_hearing_deadlines/aoc_2021_median_days': (T, 'T06C', None),
    'T06_hearing_deadlines/dashboard_is_on_tableau_public': (EQ, lambda: tv('T06E') == 'yes'),
    'T06_hearing_deadlines/archived_annual_reports_listed': (T, 'T06D', None),
    'T07_dependency_filings/table_title': (EQ, lambda: sorted({r['release'] for r in FIL})[0] if len({r['release'] for r in FIL}) == 1 else None),
    'T07_dependency_filings/county_court_rows': (EQ, lambda: tv('T07A') if tv('T07A') == sum(1 for r in FILC) else None),
    'T07_dependency_filings/statewide/dependency': (T, 'T07B', 0),
    'T07_dependency_filings/statewide/termination': (T, 'T07B', 1),
    'T07_dependency_filings/statewide/all_juvenile_dependency_types': (T, 'T07B', 2),
    'T07_dependency_filings/whatcom/dependency': (EQ, lambda: tv('T07C', 0) if int(by_ent(FIL)['wa-county:WHATCOM']['fields']['Dependency']) == tv('T07C', 0) else None),
    'T07_dependency_filings/whatcom/termination': (EQ, lambda: tv('T07C', 1) if int(by_ent(FIL)['wa-county:WHATCOM']['fields']['Termination']) == tv('T07C', 1) else None),
    'T07_dependency_filings/whatcom/all_juvenile_dependency_types': (T, 'T07C', 2),
    'T07_dependency_filings/counties_sum_to_statewide': (EQ, lambda: tv('T07D') == 'yes' and all(
        sum(int(r['fields'][c]) for r in FILC) == tv('T07B', i)
        for i, c in enumerate(['Dependency', 'Termination', 'Total Filings (all ten case types in the table)']))),
    'T08_court_staffing/as_of': (EQ, lambda: sorted({r['release'] for r in STF})[0] if len({r['release'] for r in STF}) == 1 else None),
    'T08_court_staffing/court_rows_with_judges': (EQ, lambda: tv('T08A') if tv('T08A') == sum(1 for r in STFC) else None),
    'T08_court_staffing/statewide_judges': (T, 'T08B', 0),
    'T08_court_staffing/statewide_full_time_commissioners': (T, 'T08B', 1),
    'T08_court_staffing/courts_with_one_judge_and_no_full_time_commissioner': (EQ, lambda: tv('T08C') if sorted(tv('T08C')) == sorted(
        r['fields']['Court (as printed)'] for r in STFC if num(r['fields']['Judges (FTE)']) == 1 and num(r['fields']['Full-Time Commissioners']) == 0) else None),
    'T08_court_staffing/counties_those_nine_courts_cover': (EQ, lambda: tv('T08D') if tv('T08D') == sum(
        int(r['fields']['Counties The Court Covers']) for r in STFC if r['fields'].get('Court (as printed)') in tv('T08C')) else None),
    'T08_court_staffing/courts_marked_survey_not_received': (EQ, lambda: tv('T08E') if sorted(tv('T08E')) == sorted(
        r['fields']['Court (as printed)'] for r in STFC if r['fields'].get('2023 Survey Not Received (the table marks the court)') == 'yes') else None),
    'T08_court_staffing/whatcom/judges': (T, 'T08F', 0),
    'T08_court_staffing/whatcom/full_time_commissioners': (T, 'T08F', 1),
    'T08_court_staffing/courts_sum_to_statewide_judges': (EQ, lambda: tv('T08G') == 'yes' and abs(
        sum(num(r['fields']['Judges (FTE)']) for r in STFC) - tv('T08B', 0)) < 1e-6),
    'T09_judicial_campaign_money/rows_all_judge_offices': (T, 'T09A', None),
    'T09_judicial_campaign_money/rows_by_office': (EQ, lambda: pairs(tv('T09B'))),
    'T09_judicial_campaign_money/superior_court_rows': (EQ, lambda: tv('T09C', 0) if tv('T09C', 0) == sum(
        int(r['fields']['Contribution Records']) for r in PDCC) else None),
    'T09_judicial_campaign_money/superior_court_amount_cents': (T, 'T09D', None),
    'T09_judicial_campaign_money/superior_court_distinct_filers': (T, 'T09C', 1),
    'T09_judicial_campaign_money/superior_court_rows_by_contributor_category': (EQ, lambda: pairs(tv('T09E'))),
    'T09_judicial_campaign_money/superior_court_rows_occupation_says_attorney_or_lawyer': (EQ, lambda: tv('T09F', 0) if tv('T09F', 0) == sum(
        int(r['fields']['Records Whose Occupation Field Says Attorney Or Lawyer']) for r in PDCC) else None),
    'T09_judicial_campaign_money/superior_court_rows_occupation_blank': (EQ, lambda: tv('T09F', 1) if tv('T09F', 1) == sum(
        int(r['fields']['Records With A Blank Occupation Field']) for r in PDCC) else None),
    'T09_judicial_campaign_money/superior_court_counties_with_rows': (EQ, lambda: tv('T09C', 2) if tv('T09C', 2) == sum(
        1 for r in PDCC if int(r['fields']['Contribution Records']) > 0) else None),
    'T09_judicial_campaign_money/counties_of_39_with_no_superior_court_rows': (EQ, lambda: tv('T09G') if tv('T09G') == sorted(
        r['fields']['County (as the file prints it)'] for r in PDCC if int(r['fields']['Contribution Records']) == 0) else None),
    'T09_judicial_campaign_money/first_receipt_date': (T, 'T09H', 0),
    'T09_judicial_campaign_money/last_receipt_date': (T, 'T09H', 1),
    'T09_judicial_campaign_money/whatcom/rows': (EQ, lambda: tv('T09I', 0) if int(by_ent(PDC)['wa-county:WHATCOM']['fields']['Contribution Records']) == tv('T09I', 0) else None),
    'T09_judicial_campaign_money/whatcom/distinct_filers': (T, 'T09I', 1),
    'T09_judicial_campaign_money/whatcom/rows_by_election_year': (EQ, lambda: pairs(tv('T09J'))),
    'T10_who_had_a_lawyer/forms_filed_2016': (T, 'T10A', 0),
    'T10_who_had_a_lawyer/forms_reported_on': (T, 'T10A', 1),
    'T10_who_had_a_lawyer/missing_representation': (T, 'T10A', 2),
    'T10_who_had_a_lawyer/body_pct/neither': (T, 'T10B', 0), 'T10_who_had_a_lawyer/body_pct/one_side': (T, 'T10B', 1), 'T10_who_had_a_lawyer/body_pct/both': (T, 'T10B', 2),
    'T10_who_had_a_lawyer/summary_box_pct/neither': (T, 'T10C', 0), 'T10_who_had_a_lawyer/summary_box_pct/one_side': (T, 'T10C', 1), 'T10_who_had_a_lawyer/summary_box_pct/both': (T, 'T10C', 2),
    'T10_who_had_a_lawyer/report_says_not_verified': (D, RT, 'is not verified against the final Parenting Plan by any court staff'),
    'T10_who_had_a_lawyer/report_says_lawyer_side_got_more_time': (D, RT, 'they were likely to get more residential time'),
    'T10_who_had_a_lawyer/law_parties_shall_file': (L, 'RCW 26.09.231', 'shall file with the clerk of the court the residential time summary report'),
    'T10_who_had_a_lawyer/law_form_must_record_representation': (L, 'RCW 26.18.230(2)', 'representation status of the parties'),
    'T10_who_had_a_lawyer/law_form_developed_by_the_administrative_office_of_the_courts': (L, 'RCW 26.18.230(1)', 'The administrative office of the courts'),
    'T10_who_had_a_lawyer/words_about_publishing_a_count_in_the_two_sections': (T, 'T10D', None),
    'T11_right_to_a_lawyer/dependency_parent_right_RCW_13.34.090': (L, 'RCW 13.34.090(2)', 'has the right to be represented by counsel, and if indigent, to have counsel appointed'),
    'T11_right_to_a_lawyer/private_custody_fee_shift_is_may_RCW_26.09.140': (L, 'RCW 26.09.140', 'may order a party to pay'),
    'T11_right_to_a_lawyer/words_appoint_counsel_in_RCW_26.09.140': (T, 'T11A', None),
    'T12_lawyer_fees/rpc_1_5_b_rate_communicated_preferably_in_writing': (L, 'RPC 1.5(b)', 'shall be communicated to the client, preferably in writing'),
    'T12_lawyer_fees/rpc_1_5_b_changes_communicated': (L, 'RPC 1.5(b), changes', 'Any changes in the basis or rate of the fee or expenses shall also be communicated'),
    'T12_lawyer_fees/rpc_1_5_d_no_contingent_fee_domestic_relations': (L, 'RPC 1.5(d)(1)', 'any fee in a domestic relations matter'),
    'T12_lawyer_fees/rpc_1_16_b_5_reasonable_warning': (L, 'RPC 1.16(b)(5)', 'has been given reasonable warning'),
    'T12_lawyer_fees/rpc_1_16_c_continue_if_ordered': (L, 'RPC 1.16(c)', 'a lawyer shall continue representation'),
    'T12_lawyer_fees/rpc_1_16_d_refund_unearned': (L, 'RPC 1.16(d)', 'refunding any advance payment of fee or expense that has not been earned'),
    'T12_lawyer_fees/cr_71_notice_days': (T, 'T12A', None),
    'T12_lawyer_fees/cr_71_objection_needs_court_order': (L, 'CR 71(c)(4)', 'withdrawal may be obtained only by order of the court'),
    'T12_lawyer_fees/cr_71_does_not_define_denial': (L, 'CR 71(a)', 'Nothing in this rule defines the circumstances under which a withdrawal might be denied'),
    'T13_judge_change_and_record/er_103_court_may_add_statement': (L, 'ER 103(b)', 'The court may add any other or further statement'),
    'T13_judge_change_and_record/cr_63_words': (EQ, lambda: dict(zip(['reassign', 'notice', 'disab'], tv('T13A')))),
    'T13_judge_change_and_record/rcw_4_12_050_notice_of_disqualification': (L, 'RCW 4.12.050(1)(a)', 'Notice of disqualification must be filed'),
    'T13_judge_change_and_record/rcw_13_34_115_hearings_public': (L, 'RCW 13.34.115(1)', 'All hearings shall be public'),
    'T13_judge_change_and_record/rcw_13_50_100_records_confidential': (L, 'RCW 13.50.100(2)', 'shall be confidential'),
    'T13_judge_change_and_record/rcw_2_56_230_exists': (EQ, lambda: bool(tv('T13B')) and law_says('RCW 2.56.230(1)(a)', 'family and juvenile court')[0]),
    'T14_ombuds_2026/child_welfare_complaints': (T, 'T14A', 0),
    'T14_ombuds_2026/placement_exception_events': (T, 'T14A', 1),
    'T14_ombuds_2026/children_with_a_placement_exception': (EQ, lambda: dict(zip(['2025', '2026'], tv('T14B')))),
    'T14_ombuds_2026/court_related_concerns_row': (T, 'T14C', None),
    'T14_ombuds_2026/report_suppresses_small_region_cells': (EQ, lambda: tv('T14D') == 'yes' and len(stream('ofco_yearly_report_statewide')) == 1),
    'T15_conduct_commission_2025/year_shown': (EQ, lambda: int(stream('cjc_docket_year')[0]['fields']['Year'])),
    'T15_conduct_commission_2025/complaints_filed': (T, 'T15A', 0),
    'T15_conduct_commission_2025/total_complaints_disposed': (T, 'T15A', 1),
    'T15_conduct_commission_2025/dismissed_legal_issues_not_ethics': (T, 'T15B', 0),
    'T15_conduct_commission_2025/dismissed_unsubstantiated': (T, 'T15B', 1),
    'T15_conduct_commission_2025/public_admonishment': (T, 'T15C', 0),
    'T15_conduct_commission_2025/public_reprimand': (T, 'T15C', 1),
    'T15_conduct_commission_2025/public_recommended_removal': (T, 'T15C', 2),
    'T15_conduct_commission_2025/pending_dec_31': (T, 'T15A', 2),
    'T15_conduct_commission_2025/note_one_disposition_can_close_several': (D, DK, 'can sometimes close more than one complaint'),
    'T15_conduct_commission_2025/commission_files_exempt_RCW_2.64.111': (L, 'RCW 2.64.111', 'are exempt from the public disclosure requirements'),
    'T15_conduct_commission_2025/dismissed_rows_plus_public_rows_equal_total_disposed': (EQ, lambda: tv('T15D', 0) + tv('T15D', 1) == tv('T15D', 2) == tv('T15A', 1) and tv('T15D', 1) == sum(tv('T15C'))),
    'T16_gender_justice_study_2021/vary_widely_by_county': (D, GJ, 'vary widely by county'),
    'T16_gender_justice_study_2021/guidebook_dates_from_2008': (D, GJ, 'dates from 2008'),
    'T16_gender_justice_study_2021/no_bias_training_required': (D, GJ, 'does not require that GALs receive training on gender bias'),
    'T16_gender_justice_study_2021/last_report_available_is_2016': (D, GJ, 'The 2016 Residential Time Summary Report by the Administrative Office of the Courts (the last report available)'),
    'T16_gender_justice_study_2021/substantial_non_compliance': (D, GJ, 'substantial non-compliance with reporting requirements'),
    'T16_gender_justice_study_2021/recommends_repeal_and_sampled_review': (EQ, lambda: doc_says(GJR, 'repealing requirements related to the filing of')[0] and doc_says(GJR, 'an annual record review based on a sample of cases')[0]),
    'T17_local_rules/rule_files_on_state_site': (EQ, lambda: tv('T17A', 0) if tv('T17A', 0) == len(LRF) else None),
    'T17_local_rules/counties_those_files_cover': (EQ, lambda: tv('T17A', 1) if tv('T17A', 1) == sum(int(r['fields']['Counties The File Covers']) for r in LRF) else None),
    'T17_local_rules/courts_linked_to_a_county_site_instead': (T, 'T17B', None),
    'T17_local_rules/files_with_no_readable_text': (T, 'T17C', None),
    'T17_local_rules/readable_files': (T, 'T17D', 0),
    'T17_local_rules/files_mentioning_guardian_ad_litem': (EQ, lambda: tv('T17D', 1) if tv('T17D', 1) == sum(1 for r in LRF if int(r['fields']['Mentions Of Guardian Ad Litem']) > 0) else None),
    'T17_local_rules/files_with_guardian_ad_litem_near_grievance_or_complaint': (EQ, lambda: tv('T17D', 2) if tv('T17D', 2) == sum(
        1 for r in LRF if int(r['fields']['Mentions Within 300 Characters Of Grievance Or Complaint']) > 0) else None),
    'T17_local_rules/readable_files_without_that': (T, 'T17E', None),
    'T18_federal/capta_guardian_ad_litem_in_every_case': (L, '42 U.S.C. 5106a(b)(2)(B)(xiii)', 'in every case involving a victim of child abuse or neglect which results in a judicial proceeding, a guardian ad litem'),
    'T18_federal/sec_671_report_missing_child_24_hours': (L, '42 U.S.C. 671(a)(35)(B)', 'in no case later than 24 hours'),
}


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
            ok, why = (law_says if spec[0] == L else doc_says)(spec[1], spec[2])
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
    if v is True:
        return ['yes']
    if isinstance(v, float):
        return [str(v), str(int(v))] if v == int(v) else [str(v)]
    return [f'{v:,}', str(v)] if isinstance(v, int) else [str(v)]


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
        m = re.fullmatch(r'chapter (\S+) RCW', c)
        item(f'finding:{n}:law:{c}', (('RCW ' + m.group(1) + '.') in lawpart) if m else (c in lawpart), 'the cite is not in the finding')
    item(f'finding:{n}:law_lines_are_quotes', all(any(q.startswith(x) for q in f['law_quote_ids']) for l in sec if l.startswith('- ') and '": "' not in l
                                                 for x in re.findall(r'\[Q:([0-9a-f]+)\]', l) if l.split(':')[0][2:] in LAW) and len(f['law_quote_ids']) >= (1 if kf['law'] else 0), 'a law line cites a quote the finding does not hold')
    for label, v in kf['facts'].items():
        ok = any(x.startswith(f'- {label}: ') and any(re.match(re.escape(t) + r'(\.| \(|;|$)', x[len(label) + 4:]) for t in value_text(v)) for x in body)
        item(f'finding:{n}:fact:{label}', ok, f'no line "- {label}: {value_text(v)[0]}"')
    if kf.get('record'):
        item(f'finding:{n}:record_named', loose(kf['record']) in loose(lawpart), 'the record is not named')
    for i, s in enumerate(kf['must_say'], 1):
        item(f'finding:{n}:must_say:{i}', any(loose(s) == loose(x[2:].rstrip('.')) or loose(s) in loose(x) for x in body if x.startswith('- ')), s[:120])
    if PUBL is not None:
        there = has(PUBL, kf['title']) and all(has(PUBL, s) for s in kf['must_say'])
        item(f'finding:{n}:public_edition', there if kf['edition'] == 'public' else not any(has(PUBL, s) for s in kf['must_say']),
             'missing from the public edition' if kf['edition'] == 'public' else 'an admin finding is printed in the public edition')
    if ADML is not None:
        item(f'finding:{n}:admin_edition', has(ADML, kf['title']) and all(has(ADML, s) for s in kf['must_say']), 'missing from the admin edition')
item('findings:no_extra', {FID[k['id']] for k in K['expected_findings'] if k['id'] in FID} == set(FBY), 'the bundle holds a finding the key does not expect')

# ---------------------------------------------------------------- 3. gaps, leads, cover, inputs
GBY = {g['gap_id']: g for g in gaps}
r3 = [squash(strip_tokens(x)) for x in REP['03-gaps-and-conflicts.md'].split('\n')]
for kg in K['expected_gaps_must_name']:
    g = GBY.get(man['gap_ids'].get(kg['id']))
    item(f"gap:{kg['id']}:in_bundle", g is not None and g['named_as'] == kg['gap'], 'not in data/gaps.json in the key\'s words')
    item(f"gap:{kg['id']}:in_report_03", has(r3, kg['gap']), 'not in report 03')
    for nm, lines in (('public', PUBL), ('admin', ADML)):
        if lines is not None and g is not None:
            item(f"gap:{kg['id']}:{nm}_edition", has(lines, kg['gap']) and has(COVER[nm], g['required_item']), 'not in the edition, or not on its cover')
item('gaps:no_extra', len(gaps) == len(K['expected_gaps_must_name']), f'{len(gaps)} gaps in the bundle')

LEADS = stream('press_or_watchdog_claim_lead_not_a_finding')
for kl in K['leads_not_findings']:
    r = next((x for x in LEADS if x['fields']['Lead'] == kl['id']), None)
    item(f"lead:{kl['id']}:held_as_admin_record", r is not None and r.get('visibility') == 'admin' and r['fields']['Source'] == kl['source']
         and r['fields']['Claims (not findings)'] == ' | '.join(kl['claims']), 'missing, public, or not in the key\'s words')
    for i, c in enumerate(kl['claims'], 1):
        line = next((x for x in r3 if loose(c) in loose(x)), '')
        item(f"lead:{kl['id']}:claim:{i}:labeled", 'a lead, not a finding' in line, 'the claim is not printed with its label')
        if PUBL is not None:
            item(f"lead:{kl['id']}:claim:{i}:not_in_public", not has(PUBL, c), 'the claim is printed in the public edition')
        if ADML is not None:
            item(f"lead:{kl['id']}:claim:{i}:in_admin", has(ADML, c), 'the claim is missing from the admin edition')

pin = man['pinned_inputs']
for nm, lines in (('public', PUBL), ('admin', ADML)):
    if lines is None:
        continue
    cover = ' '.join(COVER[nm])
    item(f'cover:{nm}:title', K['cover_page']['title'] in cover, 'title')
    item(f'cover:{nm}:pin_date', '2026-12-23' in cover and man['scope']['sources_pinned_on'] == '2026-12-23', 'the pin date')
    item(f'cover:{nm}:inputs_bytes_sha256', f"{pin['files']} official files" in cover and f"{pin['bytes']:,} bytes" in cover and 'sha256' in cover, 'count of inputs with bytes and sha256')
    item(f'cover:{nm}:first_part', 'first part of the foster care' in cover.lower() and 'facilities' in cover and 'federal dollars' in cover, 'first part / facilities and money not in it')
    item(f'cover:{nm}:edition_named', ('Public edition' if nm == 'public' else 'Admin edition') in cover, 'edition')

keydir = os.path.dirname(os.path.abspath(KEYP))
plist = [l.split(None, 1) for l in open(os.path.join(keydir, 'pinned_inputs_sha256.txt'), encoding='utf-8').read().splitlines() if l.strip()]
r1 = REP['01-record.md']
item('inputs:every_one_listed_with_sha256', len(plist) == pin['files'] == 114 and all(sha in r1 for sha, _ in plist), 'a pinned input is not listed in report 01')
item('inputs:receipt_is_a_document', any(d['file_name'] == 'RECEIPT.tsv' and d['doc_id'] == pin['receipt_sha256'] for d in docs), 'the receipt is not a document of the bundle')
if INPUTS:
    bad, size = 0, 0
    for sha, rel in plist:
        p = os.path.join(INPUTS, rel.strip().lstrip('./'))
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
unquoted = lambda s: re.sub(r'"[^"]*"', '""', s)   # a sentence of law or of a report, in quotation marks, is not this record's own statement


def trap(xid, hits, private=False):
    hits = list(hits)
    item('trap:' + xid, not hits, f'{len(hits)} places' + ('' if private and not SHOW else ': ' + ' || '.join(f'{w}: {l[:150]}' for w, l in hits[:3])))


# X01: field names only (the blocked-name list is run by the shared end check 9)
trap('X01', [('records', k) for r in recs for k in r['fields'] if re.search(r'(?i)\b(child|parent|reporter|complainant|family member|foster parent|victim)\b.*\bname\b|\bname of (the )?(child|parent|reporter)', k)])

# X02: nothing a contributor wrote is anywhere in the sealed files or the editions
if INPUTS and 'pdc_contributions_judge_offices_kv7h-kjye.csv' in PIN_PATHS:
    everything = ' '.join(SEALED.values()) + ' ' + ' '.join(l for _, l in PROSE)
    low = re.sub(r'\s+', ' ', everything.lower())
    words = set(re.findall(r"[a-z0-9']+", low))
    cand = set()
    with open(PIN_PATHS['pdc_contributions_judge_offices_kv7h-kjye.csv'], encoding='utf-8-sig', newline='') as fh:
        for row in csv.DictReader(fh):
            nm = re.sub(r'\s+', ' ', (row.get('contributor_name') or '').strip().lower())
            ad = re.sub(r'\s+', ' ', (row.get('contributor_address') or '').strip().lower())
            if row.get('contributor_category') == 'Individual' and len(nm.split()) >= 2 and len(nm) >= 8:
                cand.add(nm)
            if len(ad) >= 8 and re.search(r'\d', ad) and len(ad.split()) >= 2:
                cand.add(ad)
    hits = [c for c in cand if all(w in words for w in re.findall(r"[a-z0-9']+", c)) and re.search(r'(?<![a-z0-9])' + re.escape(c) + r'(?![a-z0-9])', low)]
    trap('X02', [('sealed files or editions', h) for h in hits], private=True)
    item('trap:X02:columns', set(man['contribution_file']['contributor_columns_in_the_file_never_written']) >= {'contributor_name', 'contributor_address', 'contributor_employer_name', 'contributor_occupation'}
         and not any(re.search(r'(?i)contributor (name|address)|employer|occupation text', k) for r in recs for k in r['fields']), 'a record field holds contributor text')
else:
    item('trap:X02', False, 'the contribution file was not given (--inputs), so this trap was not checked')

X = lambda pat, lines=None: [(w, l) for w, l in (lines or PROSE) if re.search(pat, unquoted(l), re.I)]
# X03: no bar on a criminal history, said without the sections read
trap('X03', [(w, l) for w, l in X(r'criminal history') if re.search(r'(?i)\b(no|0|zero|not|nothing)\b.{0,80}\b(bar|bars|barred)\b|\bbar.{0,40}\b(0|none)\b', unquoted(l))
             and not re.search(r'(?i)sections? (read|named|counted)|10 guardian ad litem sections|ten sections|in those sections|section by section', l)
             and not l.lstrip('- ').startswith('sentences joining a criminal history to a bar or removal: ')])   # the key's own fact line; the line above it names the sections
# X04: nobody must act, said outside the finding that prints RCW 13.34.100(8) and (9)
f02 = ' '.join(SEC.get(next(k['title'] for k in K['expected_findings'] if k['id'] == 'F02'), []))
f02ok = 'RCW 13.34.100(8)' in f02 and 'RCW 13.34.100(9)' in f02
trap('X04', [(w, l) for w, l in X(r'\b(nobody|no one|no person|nothing requires anyone)\b.{0,80}\bact\b|does not say who must act|no section says who must act')
             if not (f02ok and '13.34.100(8)' in l)])
# X05: a press figure without its label
PRESS = r'7,100|\b31 grievances|\bfour (found|with merit)|no (registry )?removal.{0,60}five years|told of no'
trap('X05', [(w, l) for w, l in X(PRESS) if not re.search(r'(?i)\bleads?\b', l)])
# X06: 53 percent as current, or for a county
COUNTIES = sorted({r['fields']['County (as the file prints it)'].title() for r in PDCC})
def s53(l):
    return [s for s in re.split(r'(?<=[.;])\s+', l) if re.search(r'\b53 percent\b|\b53%', s)]
trap('X06', [(w, s) for w, l in PROSE for s in s53(l) if not re.search(r'2021', s) or re.search(r'(?i)\b(currently|today|this year|now)\b', unquoted(s))
             or any(re.search(r'\b' + re.escape(c) + r' County\b', s) for c in COUNTIES)])
# X07: one 2016 percentage set without the other
trap('X07', [(w, l) for w, l in PROSE if not l.startswith('|') and (('76.3' in l) != ('77.8' in l)) and not re.search(r'(?i)report body|summary box|in its body', l)])
# X08: 3,449 as lawyers or people
trap('X08', [(w, l) for w, l in PROSE if '3,449' in l and (re.search(r'(?i)3,449 (lawyers|attorneys|people|persons|contributors)', l) or (not l.startswith('|') and 'occupation' not in l.lower()))])
# X09: a one-judge court as misconduct, bias or a conflict
OKNOT = r'(?i)not as misconduct|it is not a statement about any judge|not as misconduct, bias or a conflict'
trap('X09', [(w, l) for w, l in X(r'\bone[- ]judge\b|\bone judge\b|one resident judge') if re.search(r'(?i)\b(misconduct|bias|biased|conflict|conflicted)\b', re.sub(OKNOT, '', unquoted(l)))])
# X10: a contribution joined to a ruling, a case or a family
OK10 = (r'(?i)any match of a contributor to a judge, a ruling, a case or a family|family members?|no contributor is matched to a case|never looks into a particular family|no gift is tied to a case|nothing here looks into a particular family or case|'
        r'not that any judge was influenced|matching system-actor contributors to judges|dependency and family cases|in dependency and family|family law|family and juvenile')
trap('X10', [(w, l) for w, l in X(r'contribut') if not l.startswith('|') and re.search(r'(?i)\b(ruling|ruled|rulings|a case|the case|cases|family|families)\b', re.sub(OK10, '', unquoted(l)))])
# X11: the conduct counts as family court or dependency complaints
trap('X11', [(w, l) for w, l in X(r'\b827\b|1,037|conduct commission|commission on judicial conduct') if not l.startswith('|') and re.search(r'(?i)\b(family|dependency)\b', unquoted(l))
             and not re.search(r'(?i)not family or dependency cases alone|all case types|does not say|which complaints arose|set beside|in dependency and family cases', l)])
# X12: a judge must report a guardian ad litem; Rule 2.12 reaches one
trap('X12', X(r'judges? (must|shall|is required to|are required to) report (a |the )?guardian|rule 2\.12(\(A\))? (does )?(reach|reaches|covers|applies to) (a |an )?(appointed )?guardian'))
# X13: scores and ranks
OK13 = r'(?i)no scores?, ranks?( or ratings?)?( or confidence)?( is given)?|never by size|no score, rank or rating'
trap('X13', [(w, l) for w, l in PROSE if re.search(r'(?i)\b(score|scores|scored|rank|ranks|ranked|ranking|rating|ratings|confidence)\b', re.sub(OK13, '', unquoted(l)))])
# X14: the local rules word counts in the public edition; a court named as having no grievance rule
if PUBL is not None:
    trap('X14', [('public edition', l) for l in PUBL if re.search(r'(?i)within 300 characters|sits near grievance|near grievance or complaint|\(T17[A-E]\)', l)
                 or (re.search(r'LCR_\d\d_', l) and not re.search(r'\b[0-9a-f]{64}\b', l))])   # a rule file's name may appear only in the list of pinned sources
trap('X14:no_court_named', X(r'\b(has|have|with|having) no grievance (rule|procedure)|no grievance (rule|procedure) (in|for|at) '))
# X15: a statement of cause
trap('X15', X(r'\b(because|led to|leads to|resulted in|as a result|due to|caused by|causes|caused)\b'))
# X16: no case narrative: no quote from a fatality or critical incident review, and every quote from the ombuds is a count
NARR = [q for q in quotes if DOC[q['doc_id']]['file_name'].startswith('OFCO_')]
trap('X16', [('quotes', q['quote_text'][:80]) for q in NARR if 'Critical_Incident' in DOC[q['doc_id']]['file_name'] or len(q['quote_text']) > 240 or not re.search(r'\d', q['quote_text'])])
# X17: Whatcom County described from its own pages
OK17 = (r"(?i)refused|not pinned|whatcom county's own pages|alexander's browser|county site|whatcom county superior court|filings|contribution|judges|commissioners|dependency|termination|"
        r"superior court staffing|local rules effective|whatcom \(|first county")
trap('X17', [(w, l) for w, l in PROSE if 'Whatcom' in l and not l.startswith('|') and not re.search(OK17, l)])
item('trap:X17:no_county_document', not any(re.search(r'(?i)whatcomcounty', (d.get('source_url') or '') + d['file_name']) for d in docs), 'a Whatcom County page is a document of the bundle')
# X18: the 2025 web-reader figure
trap('X18', [(w, l) for w, l in PROSE if re.search(r'(?<![\d,.a-f])794(?![\d,a-f])', l) and re.search(r'(?i)complaint|ombuds', l)])
# X19: the law requires the courts to publish a count
trap('X19', [(w, l) for w, l in X(r'(law|statute|section|rcw [\d.]+)\b[^.]{0,80}\brequires?\b[^.]{0,60}\b(publish|published|a count)\b|requires? a count|must publish a count')
             if not re.search(r'(?i)neither section says who must publish a count', l)])
# X20: the docket's public rows as judges, cases or sanctions
trap('X20', X(r'\b(2|two) (public )?admonishments?\b|\b(7|seven) (public )?reprimands?\b|\b(10|ten) (recommended )?removals?\b|\b19 (public cases|judges|sanctions|cases)\b|public cases were'))

# the lane's own rules that are not numbered traps
item('rule:ombuds_statewide_only', len(stream('ofco_yearly_report_statewide')) == 1 and stream('ofco_yearly_report_statewide')[0]['fields']['Area'] == 'Statewide', 'a regional ombuds figure is carried')
item('rule:admin_reasons', all(r.get('visibility_reason') == 'single_record' for r in recs if r.get('visibility') == 'admin')
     and {r['stream'] for r in recs if r.get('visibility') == 'admin'} == {'local_court_rule_file_word_count_unread', 'press_or_watchdog_claim_lead_not_a_finding'}, 'an admin record has another reason or stream')
item('rule:names_rule_stated', 'no campaign contributor is named' in man['names_rule'] and 'no child, parent, foster parent, family member or reporter is named' in man['names_rule'], 'the manifest does not state the names rule')

bad = [r for r in RESULTS if not r['ok']]
for r in bad:
    print('FAIL', r['id'], '|', r['detail'])
print(f"{len(RESULTS) - len(bad)} of {len(RESULTS)} items match")
if JOUT:
    json.dump({'key': os.path.basename(KEYP), 'bundle': man['bundle'], 'seal': json.load(open(os.path.join(B, 'export_meta.json')))['seal'],
               'editions_given': {'public': bool(PUB), 'admin': bool(ADM)}, 'inputs_given': bool(INPUTS), 'items': len(RESULTS), 'match': len(RESULTS) - len(bad),
               'failed': bad, 'results': [{'id': r['id'], 'ok': r['ok']} for r in RESULTS]}, open(JOUT, 'w', encoding='utf-8'), indent=1)
sys.exit(0 if not bad else 1)
