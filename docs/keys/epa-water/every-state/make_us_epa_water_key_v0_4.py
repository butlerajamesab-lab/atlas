#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.4.json: key v0.2 with every figure kept, plus permit visits, formal actions and sanitary surveys.

Run: python3 -I make_us_epa_water_key_v0_4.py <key v0.2.json> <oversight count.json> <annex_dir> <pinned documents dir> <written UTC> <out.json>
There is no key v0.3 in this repository: that number was used for a draft rule that was withdrawn before it was ever pushed.
"""
import hashlib, html, json, os, re, sys

OLD, COUNT, ANNEX, DOCS, WRITTEN, OUT = sys.argv[1:7]
k, C = json.load(open(OLD)), json.load(open(COUNT))
J, N = k['jurisdictions'], C['national']
VIS, SUR = N['visits'], N['sanitary_surveys']
KDP = 'ref/echo-known-data-problems.html'
flat = lambda t: ' '.join(html.unescape(re.sub('<[^>]+>', ' ', t)).replace('\u200b', '').split())


def entries():
    """EPA's Known Data Problems page, Clean Water Act part: place name -> EPA's whole entry."""
    t = open(os.path.join(DOCS, KDP), encoding='utf-8', errors='replace').read()
    heads = [m for m in re.finditer(r'(?s)<h2[^>]*>(.*?)</h2>', t)]
    at = next(i for i, m in enumerate(heads) if 'Clean Water Act (CWA) Alerts' in flat(m[1]))
    part = t[heads[at].end():heads[at + 1].start()]
    return {flat(a): flat(b) for a, b in re.findall(r'(?s)<tr><th[^>]*>(.*?)</th><td[^>]*>(.*?)</td></tr>', part)}


E = entries(); GENERAL = E.pop('General')
# EPA's own sentences that bear on what these packets count. A place whose entry is about something else is named as such.
BEARS = {
    'AZ': ["there may be data quality errors between November 2012 and July 2015."],
    'IA': ["continues to work with EPA to address issues with the transfer of data from the state system to ICIS-NPDES."],
    'IN': ["IDEM is steadily terminating the old individual NPDES permit records in EPA's national NPDES data system as they convert to coverage under the December 2021 NPDES general permit.",
           "The approximately 1500 active individual permits will be required to re-apply under the new master general permit"],
    'MI': ["Discrepancies can occur in data flow to ECHO when permits are superseded by different permit types, when violations are addressed through State compliance and enforcement actions, and with duplicate schedules of compliance."],
    'MN': ["Until the MPCA's ICIS-NPDES data flow is fully implemented, the information presented through the dashboard will not be complete, current and/or accurate."],
    'NJ': ["for major facilities, the database only contains State-populated NPDES information (e.g., permit, DMR, State-issued formal enforcement action and inspections) dating back to January 1, 2011.",
           "State-issued formal and informal enforcement action and inspection data, as well as compliance schedule data, subsequent to March 2018."],
    'OH': ["continues to work with EPA to address issues with the transfer of data from the state system to ICIS-NPDES."],
    'OR': ["ICIS-NPDES (national program system) data for Oregon is accurate according to state databases, with the exception of actual inspection dates for stormwater permits."],
    'VT': ["Some errors may be seen due to communication problems between the state data system and ICIS-NPDES."],
    'WA': ["The Washington State Department of Ecology has a separate State database to collect the data that flows to EPA.", "Users should verify data both via the PARIS permit database"],
    'WV': ["has identified issues in data flowing from its data system to the EPA's NPDES data system, ICIS", "Until this work is completed, West Virginia's state database remains the most reliable source of accurate information."],
    'WY': ["Wyoming is experiencing issues affecting the upload of data to the national program system ICIS."]}
ABOUT_SOMETHING_ELSE = {'CA': 'sewer spills and discharge monitoring reports', 'DE': 'pH limits', 'GA': 'industrial stormwater facilities', 'KY': 'general permits', 'NE': 'discharge monitoring reports', 'NC': 'units of measurement in monitoring data',
                        'PA': 'discharge monitoring reports', 'VA': 'pH limits', 'WI': 'discharge monitoring reports'}
plain = lambda s: s.translate(str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'}))
code = {x['name']: j for j, x in J.items()}
assert set(E) <= set(code) and {code[n] for n in E} == set(BEARS) | set(ABOUT_SOMETHING_ELSE) and not set(BEARS) & set(ABOUT_SOMETHING_ELSE), sorted(set(E) ^ {J[j]['name'] for j in {**BEARS, **ABOUT_SOMETHING_ELSE}})
for j, x in J.items():
    kind = 'bears on these counts' if j in BEARS else 'about something else' if j in ABOUT_SOMETHING_ELSE else 'no entry'
    x['epa_known_data_problems'] = {'entry': kind, 'quotes': BEARS.get(j, []), 'about': ABOUT_SOMETHING_ELSE.get(j)}
    for s in BEARS.get(j, []):
        assert s in plain(E[x['name']]), (j, s)
    new = C['jurisdictions'][j]
    assert not set(new) & set(x['expected'])
    x['expected'].update(new)
    x['yearly_visit_rule_applies_to'] = 'state-issued permits' if x['state_permit_program_authorized'] else 'no permits: EPA issues them here' if x['state_permit_program_authorized'] is False else 'not stated by EPA for this place'
    x['survey_interval_rule_applies'] = x['drinking_water_run_by'] != 'EPA'
k['national']['oversight'] = N
for f in sorted(os.listdir(ANNEX)):
    if f.endswith('_v0.4.tsv'):
        k['annexes'][f] = {'sha256': hashlib.sha256(open(os.path.join(ANNEX, f), 'rb').read()).hexdigest(), 'rows': sum(1 for _ in open(os.path.join(ANNEX, f))) - 1}

k.update(key_version='0.4', written=WRITTEN, supersedes='0.2 (every figure, quote and trap in it is kept)', status='written before the every-state builder was changed; not frozen')
k['decided'] += [{'when': '2026-12-22T14:36Z', 'who': 'Alexander (decision card)', 'what': "Homeowners' names on single-home permits are printed as EPA lists them."},
                 {'when': '2026-12-22T18:05Z', 'who': 'Alexander (decision card)', 'what': "Add inspections, enforcement and water system surveys, Washington first. Inspectors' free-text comments stay out."},
                 {'when': '2026-12-22T18:54Z', 'who': 'Alexander (decision card)', 'what': 'Add the same three pieces to every other place: answer key first, then the packets and the national roll-up.'}]
k['scope'] = k['scope'].replace('WA_EPA_WATER_KEY_v0.5.json', 'WA_EPA_WATER_KEY_v0.6.json')
k['as_of']['drinking_water'] = "2026Q3, which EPA defines as a FISCAL year and quarter: April to June 2026"
k['as_of']['permit_visits_and_actions'] = '2026-12-20'
k['as_of']['survey_windows'] = 'a survey dated 2023-06-30 or later is inside three years, 2021-06-30 or later inside five'
k['different_from_washington'] += [
    {'id': 'U08', 'what': "In some places many major permits are marked Expired, not in force (Wisconsin 103 beside 16 in force; California 101 beside 120).", 'national': {'majors_in_force': VIS['majors']['permits'], 'majors_marked_expired': VIS['majors_marked_expired']['permits']},
     'rule': "Visits are counted for both groups, side by side, never added together."},
    {'id': 'U09', 'what': f"{VIS['majors']['no_visit_recorded']} major permits in force have no visit in EPA's file at all, and Oregon shows 1 of 72 visited in two years. In Washington every major has one.", 'rule': "Printed as what EPA's file records, beside EPA's own note on that place's data where EPA has one. No reason is offered."},
    {'id': 'U10', 'what': '',      # filled in below, from the counts
     'rule': 'An undated action is counted as an action and never placed before or after an end date. Permits left in the neither group that hold one are counted beside it.'},
    {'id': 'U11', 'what': f"{VIS['visits_without_a_usable_date']} visits have a blank date or one before the permit program existed (Pennsylvania's file holds years such as 0020; Nebraska's file holds dates in 1970 to 1972).", 'rule': 'Counted as recorded without a usable date. Never corrected.'},
    {'id': 'U12', 'what': f"{SUR['survey_rows_dated_after_the_quarter']} survey rows in Colorado, Massachusetts, Montana, North Carolina and Pennsylvania are dated after June 30, 2026, the end of the quarter the file covers.",
     'rule': "They count as surveys. The packet says so and prints how many systems it touches. The plan of 2026-12-22 left them out and gave 43,671 and 48,094 community systems; the right figures are 43,736 and 48,101."},
    {'id': 'U13', 'what': 'EPA issues the permits in Massachusetts, New Hampshire, New Mexico, DC and four territories, and runs drinking water in Wyoming and DC.', 'rule': "The yearly visit rule speaks of state programs and the survey rule of states. Neither is quoted as a duty where EPA does the work; EPA's own strategy goal is quoted instead for permits, and for surveys the counts are printed with no limit beside them."},
    {'id': 'U14', 'what': 'One formal action can name permits in more than one place (4 do).', 'rule': 'It is shown in each place and counted once in the nation, so the places add up to more than the national figure.'}]
k['findings'] = [f for f in k['findings'] if f['id'] != 'F00'] + [
    {'id': 'F10', 'title_rule': "EPA's file records a visit in the last year at <n> of the <n> major permits in force", 'prints_when': 'visits.majors.permits + visits.majors_marked_expired.permits > 0; with none in force the title speaks of the majors marked Expired'},
    {'id': 'F11', 'title_rule': "What EPA's file shows after the end date of the <n> permits marked Continued and the <n> marked Expired", 'prints_when': 'permits.continued + permits.marked_expired.permits > 0'},
    {'id': 'F12', 'title_rule': "EPA's file records no complete sanitary survey in the last five years at <n> of <n> community water systems", 'prints_when': 'own_program has an active community system; with none missing the title says every one has a survey in the last five years'},
    *[f for f in k['findings'] if f['id'] == 'F00']]
k['sentences_added_to_findings'] = [{'findings': ['F04', 'F07', 'F08'], 'when': 'the group has an Unaddressed violation', 'fact': 'of_those_surveyed_since_the_first_listed_violation_began', 'must_say': 'a survey is not an enforcement action and does not show that a violation was dealt with'}]
k['must_say_about_visits_and_surveys'] = ["a blank in EPA's file does not show that nobody went; the state's own system may hold visits, actions or surveys EPA's file does not",
    'a visit is any type EPA records except visits to industrial users; whether it was a comprehensive inspection is not tested',
    'a visit or a formal action after the end date shows that someone came back to the facility; it does not show that the renewal moved, or that the action was about the end date',
    'a penalty is counted once per action, and federal and state amounts are not added together',
    "EPA's file does not say which community systems a state allows five years, so no system is said to be past its own limit"]
Q = lambda i, s, c, t, u=None: {'id': i, 'source': s, 'cite': c, 'text': t, **({'use': u} if u else {})}
STRAT, SDWA, NP = 'ref/epa-cwa-npdes-compliance-monitoring-strategy.pdf', 'dict/sdwa-download-summary.html', 'dict/icis-npdes-download-summary.html'
k['quotes'] += [
    Q('Q18', 'law/t40-123.26-2026-12-17.xml', '40 CFR 123.26(e)(5)', 'State NPDES compliance evaluation programs shall have procedures and ability for:', 'places with an authorized state permit program'),
    Q('Q19', 'law/t40-123.26-2026-12-17.xml', '40 CFR 123.26(e)(5)', 'Inspecting the facilities of all major dischargers at least annually.', 'with Q18'),
    Q('Q20', STRAT, 'Clean Water Act NPDES Compliance Monitoring Strategy (2014)', 'goal for state and regional inspection of major permittees is a minimum frequency of at least one comprehensive inspection every two years.', 'every place with a major permit'),
    Q('Q21', STRAT, 'Clean Water Act NPDES Compliance Monitoring Strategy (2014)', 'inspection frequency to one comprehensive inspection every three years for NPDES major facilities that are in compliance', 'with Q20'),
    Q('Q22', 'law/t40-142.16-2026-12-17.xml', '40 CFR 142.16(o)(2)(i)', 'no less frequently than every three years for community water systems, except as provided in paragraph (o)(2)(iii) of this section, and every five years for non-community water systems.', 'places that run their own drinking water program'),
    Q('Q23', 'law/t40-142.16-2026-12-17.xml', '40 CFR 142.16(o)(2)(iii)', 'The State may conduct sanitary surveys once every five years for community water systems if the system either provides at least 4-log treatment of viruses', 'with Q22'),
    Q('Q24', 'law/t40-142.16-2026-12-17.xml', '40 CFR 142.16(b)(3)(i)', 'no less frequently than every three years for community systems and no less frequently than every five years for noncommunity systems.', 'with Q22'),
    Q('Q25', 'law/t40-142.16-2026-12-17.xml', '40 CFR 142.16(b)(3)(ii)', 'For community systems determined by the State to have outstanding performance based on prior sanitary surveys, subsequent sanitary surveys may be conducted no less than every five years.', 'with Q22'),
    Q('Q26', SDWA, 'SUBMISSIONYEARQUARTER', 'Fiscal year and quarter of the quarterly snapshot of SDWIS.'),
    Q('Q27', NP, 'ACTUAL_END_DATE', 'Identifies the calendar date of the listed inspection (MM/DD/YYYY).'),
    Q('Q28', NP, 'SETTLEMENT_ENTERED_DATE', 'The date of the enforcement action (MM/DD/YYYY).'),
    Q('Q29', NP, 'MAJOR_MINOR_STATUS_FLAG', 'A 1-character code that designates the facility as a major discharger (M), non-major discharger (N)'),
    Q('Q30', NP, 'AGENCY_TYPE_CODE', 'A three character code indicating the type of organization issuing or granting a permit.'),
    Q('Q31', KDP, 'Known Data Problems, Clean Water Act, Penalty Data', 'it was not a requirement that penalty data be reported to the national system.', 'every place with a formal action'),
    Q('Q32', KDP, 'Known Data Problems, Safe Drinking Water Act, General', 'EPA is aware of inaccuracies and underreporting of some data in this system.', 'every place')]
k['gaps_every_packet_names'] = [g if g['id'] != 'G08' else {'id': 'G08', 'gap': 'Discharge monitoring reports, effluent violations and informal enforcement actions are not in this version.'} for g in k['gaps_every_packet_names']] + [
    {'id': 'G09', 'gap': "EPA's file can lack a visit, an action or a survey that the state's own record holds. A blank is printed as none recorded in EPA's file, never as none done."},
    {'id': 'G10', 'gap': "Inspectors' free-text comments are left out on purpose: they name private people and describe problems at specific wells. What a visit or a survey found is not carried either."},
    {'id': 'G11', 'gap': "EPA's file does not say which community water systems the state allows five years between surveys, so the three-year and five-year counts are printed side by side and no system is said to be past its own limit."},
    {'id': 'G12', 'gap': 'Whether a permit visit was a comprehensive inspection, and which major facilities a state plan lets go three years, is not tested.'}]
k['traps_must_not_appear'] += [
    {'id': 'X14', 'trap': 'a permit or water system said to be uninspected, not inspected, never inspected, not surveyed, overdue, late, missed or neglected; the measured fact is what EPA\'s file records'},
    {'id': 'X15', 'trap': 'a penalty total that adds file rows, or federal and state amounts added together'},
    {'id': 'X16', 'trap': f"visits to industrial users counted as visits to the permit holder ({VIS['majors_visited_in_last_year_if_industrial_user_visits_were_counted']:,} majors in the last year instead of {VIS['majors']['visited_in_last_year']:,})"},
    {'id': 'X17', 'trap': 'any text or column of VISIT_COMMENTS or SECURITY_EVAL_CODE'},
    {'id': 'X18', 'trap': "{:,} or {:,} community systems surveyed (the national counts if EPA's fiscal quarter is read as July to September 2026)".format(*SUR['community_if_the_quarter_were_read_as_a_calendar_quarter'])},
    {'id': 'X19', 'trap': 'a visit, survey or action said to have been caused by an end date or a violation, or to have settled one'},
    {'id': 'X20', 'trap': 'majors in force and majors marked Expired added into one count of majors'},
    {'id': 'X21', 'trap': 'a visit or an action without a usable date placed inside a time window or after an end date, or a date such as 0020 corrected to 2020'},
    {'id': 'X22', 'trap': 'the yearly visit rule or the survey limits quoted as a duty of a state where EPA issues the permits or runs the drinking water program'},
    {'id': 'X23', 'trap': "'2026 third quarter' printed without saying it is EPA's fiscal quarter, April to June 2026"},
    {'id': 'X24', 'trap': 'the national count of formal actions said to be the sum of the places'}]
k['changed_from_0_2'] = [{'what': 'Adds, for every place and the nation: permit visits, formal enforcement under the permits, what the file shows after the end date, and complete sanitary surveys; findings F10 to F12; one sentence on F04, F07 and F08; EPA\'s own note on each place\'s data.', 'figures_changed': 0},
                         {'what': "Wording: the drinking water file's 2026Q3 is EPA's fiscal quarter, April to June 2026. Version 1 of the packets prints '2026 third quarter' without the months.", 'figures_changed': 0},
                         {'what': 'Version number 0.3 is skipped. It named a draft rule on homeowners\' names that was withdrawn and never pushed.', 'figures_changed': 0}]
u = next(x for x in k['different_from_washington'] if x['id'] == 'U10')
und = sorted(((x['expected']['formal_actions']['actions_without_a_date'], x['name']) for x in J.values()), reverse=True)[:3]
u['what'] = f"{N['formal_actions']['actions_without_a_date']:,} formal actions at permits in force carry no date, most in " + ', '.join(f'{n} ({c})' for c, n in und) + '. Washington has none.'
json.dump(k, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('wrote', OUT, len(BEARS), 'places with a note that bears on the counts,', len(ABOUT_SOMETHING_ELSE), 'about something else')
