#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.1.json from the first count and EPA's own published pages.

Run: python3 -I make_us_epa_water_key_v0_1.py <first_count.json> <annex_dir> <pinned documents dir> <written UTC> <out.json>
"""
import hashlib, html, json, os, re, subprocess, sys

COUNT, ANNEX, DOCS, WRITTEN, OUT = sys.argv[1:6]
C = json.load(open(COUNT)); J, US = C['jurisdictions'], C['national']


def words(p):
    t = open(os.path.join(DOCS, p), errors='replace').read()
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', '', t))).split())


def report(p):
    """EPA's backlog tables: state -> (universe, backlogged). A dash means EPA lists none."""
    t = subprocess.run(['pdftotext', '-layout', os.path.join(DOCS, p), '-'], capture_output=True, text=True, check=True).stdout
    got = {m[0]: [int(m[1].replace(',', '')), int(m[2].replace(',', ''))] for m in re.findall(r'^\s*\d+\s+([A-Z]{2})\s+([\d,]+)\s+([\d,]+)', t, re.M)}
    total = [int(x.replace(',', '')) for x in re.search(r'National Total\s+([\d,]+)\s+([\d,]+)', t).groups()]
    assert [sum(v[0] for v in got.values()), sum(v[1] for v in got.values())] == total, (p, total)
    return got


STATE_R, EPA_R = report('ref/npdes-state-individual-permit-backlog_0.pdf'), report('ref/npdes-epa-existing-individual-permit-backlog.pdf')
NAMES = dict(zip('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC AS GU MP PR VI NN'.split(),
             'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|District of Columbia|American Samoa|Guam|Northern Mariana Islands|Puerto Rico|Virgin Islands|Navajo Nation'.split('|')))
page = open(os.path.join(DOCS, 'us/npdes-authority.html'), errors='replace').read()
AUTH = {}
for tr in re.findall(r'(?s)<tr.*?</tr>', page):
    cell = [' '.join(html.unescape(re.sub('<[^>]+>', ' ', x)).split()) for x in re.findall(r'(?s)<t[hd].*?</t[hd]>', tr)]
    if len(cell) == 6:
        AUTH[re.sub(r' \d$', '', cell[0])] = bool(cell[1])
own = {}
for j in J:
    p, o = J[j]['permits'], J[j]['own_program']
    st, ep = p['effective_continued_and_expired_by_issuer_code'].get('ST6', 0), p['effective_continued_and_expired_by_issuer_code'].get('EP6', 0)
    r = STATE_R.get(j)
    differs = bool(r) and abs(st - r[0]) > 0.10 * r[0] and abs(st - r[0]) >= 10
    own[j] = {
        'name': NAMES[j],
        'state_permit_program_authorized': AUTH.get(NAMES[j]) if j != 'NN' else None,
        'drinking_water_run_by': 'EPA' if j in ('WY', 'DC') else 'Navajo Nation' if j == 'NN' else 'the territory' if j in ('AS', 'GU', 'MP', 'PR', 'VI') else 'the state',
        'epa_report_2025_10_01': {'state_issued': r, 'epa_issued': EPA_R.get(j)},
        'state_issued_records_differ_from_epa_report': differs,
        'expected': J[j]}
assert set(own) == set(NAMES) and all(own[j]['state_permit_program_authorized'] is not None for j in own if j != 'NN')
annex = {n: {'sha256': hashlib.sha256(open(os.path.join(ANNEX, n), 'rb').read()).hexdigest(), 'rows': sum(1 for _ in open(os.path.join(ANNEX, n))) - 1} for n in sorted(os.listdir(ANNEX))}
near = [j for j in own if own[j]['epa_report_2025_10_01']['state_issued'] and not own[j]['state_issued_records_differ_from_epa_report']]
key = {
 'key_id': 'US_EPA_WATER_KEY', 'key_version': '0.1', 'written': WRITTEN, 'written_before_run': True, 'status': 'written before any every-state builder; not frozen',
 'decided': [
  {'when': '2026-12-21T10:06Z', 'who': 'Alexander (decision card)', 'what': "Water first: discharge permits and drinking water, Washington, then every state."},
  {'when': '2026-12-21T11:49Z', 'who': 'Alexander (decision card)', 'what': 'Systems EPA runs directly are named with their violations, the same way as state systems.'},
  {'when': '2026-12-22T12:19Z', 'who': 'Alexander (decision card)', 'what': 'Federal orders at systems with Unaddressed violations are shown.'},
  {'when': '2026-12-22T13:13Z', 'who': 'Alexander (thread)', 'what': "Let's get them answer keys done. And proceed in the best way you see fit."}],
 'scope': '57 places: 50 states, DC, American Samoa, Guam, Northern Mariana Islands, Puerto Rico, Virgin Islands and the Navajo Nation. One packet each, one national roll-up. Washington keeps its own richer key (WA_EPA_WATER_KEY_v0.5.json); where the two count the same thing they must be equal.',
 'as_of': {'permits': C['permits_as_of'], 'drinking_water': '2026Q3', 'federal_cases': '2026-12-19', 'water_system_search': '2026-10-23', 'epa_backlog_report': '2025-10-01', 'rule': 'Different dates are never combined in one figure.'},
 'different_from_washington': [
  {'id': 'U01', 'what': "Permits past their end date carry two different EPA status words. Washington marks nearly all of them Administratively Continued (277, and 11 Expired). Elsewhere many stay marked Expired.", 'national': {'continued': US['permits']['continued'], 'marked_expired': US['permits']['marked_expired']['permits']},
   'rule': 'Every packet shows both counts side by side, each under its own EPA word. Neither word is said to mean the permit is or is not still in force under state law.'},
  {'id': 'U02', 'what': "EPA issues the permits in Massachusetts, New Hampshire, New Mexico, DC and the territories except the Virgin Islands, and some in many other places.", 'rule': 'The issuer named is the one in the permit record. No state is given a duty EPA holds.'},
  {'id': 'U03', 'what': 'EPA runs the drinking water program in Wyoming and DC, though its file labels both as State.', 'rule': "The duty-holder shown is EPA, with EPA's own sentence."},
  {'id': 'U04', 'what': f"{US['epa_run_active_no_state_listed']} of the {US['epa_run_active']} active systems EPA runs directly list no state served.", 'rule': 'Three groups, never added together: own program; EPA-run and listed in the state; EPA-run and tied to it only by tribe code or ID number. The basis is printed on each row.'},
  {'id': 'U05', 'what': "In some states EPA's file codes many more permits as individual than EPA's own report counts.", 'states': [j for j in own if own[j]['state_issued_records_differ_from_epa_report']],
   'rule': "In these states no percentage is a headline. The packet prints EPA's report figure, the file's figure and the number series, and gives no reason for the difference."},
  {'id': 'U06', 'what': 'In Washington every federal order came before the violations listed. Elsewhere some are dated on or after the first one began.', 'rule': "Orders are shown in two dated groups with EPA's summary printed whole. Neither group is said to cover, answer or resolve a violation."},
  {'id': 'U07', 'what': "Whether a state's own law continues a permit past its end date was read for Washington only.", 'rule': '40 CFR 122.6(d) is quoted ("if State law allows") and the unread state rule is a named gap.'}],
 'national': US, 'jurisdictions': own, 'annexes': annex,
 'checks_against_epa_report': {'state_issued_places_in_report': len(STATE_R), 'within_10_percent_or_under_10_permits': len(near), 'outside': [j for j in own if own[j]['state_issued_records_differ_from_epa_report']],
   'note': "EPA's report universe is close to Effective + Continued + Expired in most states and not to Effective + Continued alone. That is a measured match, not EPA's stated definition. The report is 14 months older than the permit file, so equality is not expected and no change is computed."},
 'findings': [
  {'id': 'F01', 'title_rule': '<n> individual discharge permits are past their end date and marked Administratively Continued', 'prints_when': 'permits.continued > 0'},
  {'id': 'F02', 'title_rule': '<n> more are past their end date and marked Expired', 'prints_when': 'permits.marked_expired.permits > 0'},
  {'id': 'F03', 'title_rule': "EPA's own report, dated 2025-10-01, beside the file", 'prints_when': "the place is in either of EPA's two reports"},
  {'id': 'F04', 'title_rule': '<n> health-based drinking water violations are marked Unaddressed at <n> active systems', 'prints_when': 'own_program.unaddressed.violations > 0'},
  {'id': 'F05', 'title_rule': '<n> are marked Addressed, <n> of them by orders dated before the period began', 'prints_when': 'own_program.addressed.violations > 0'},
  {'id': 'F06', 'title_rule': '<n> health-based violations on active systems are marked Archived', 'prints_when': 'own_program.active_health_based_by_status.Archived > 0'},
  {'id': 'F07', 'title_rule': 'Systems EPA runs directly and lists as serving <place>', 'prints_when': 'epa_listed.systems > 0'},
  {'id': 'F08', 'title_rule': 'EPA-run systems the file does not list as serving <place>', 'prints_when': 'epa_tied.systems > 0'},
  {'id': 'F09', 'title_rule': 'Federal orders at systems with an Unaddressed violation', 'prints_when': 'any federal_orders.system_and_order_pairs > 0'},
  {'id': 'F00', 'title_rule': 'A finding with a zero count is printed as a zero in the record and not as a finding.', 'prints_when': 'always'}],
 'quotes': [
  {'id': 'Q01', 'source': 'law/usc-33-1342.htm', 'cite': '33 U.S.C. 1342(b)(1)(B)', 'text': 'are for fixed terms not exceeding five years'},
  {'id': 'Q02', 'source': 'law/t40-122.46-2026-12-17.xml', 'cite': '40 CFR 122.46(a)', 'text': 'NPDES permits shall be effective for a fixed term not to exceed 5 years.'},
  {'id': 'Q03', 'source': 'law/t40-122.6-2026-12-17.xml', 'cite': '40 CFR 122.6(a)', 'text': 'the conditions of an expired permit continue in force under 5 U.S.C. 558(c) until the effective date of a new permit', 'use': 'EPA-issued permits'},
  {'id': 'Q04', 'source': 'law/t40-122.6-2026-12-17.xml', 'cite': '40 CFR 122.6(d)', 'text': 'States authorized to administer the NPDES program may continue either EPA or State-issued permits until the effective date of the new permits, if State law allows.', 'use': 'state-issued permits'},
  {'id': 'Q05', 'source': 'dict/icis-npdes-download-summary.html', 'cite': 'PERMIT_STATUS_CODE', 'text': 'Effective (EFF), Administratively Continued (ADC), Expired (EXP), Not Needed (NON), Pending (PND), Retired (RET), or Terminated (TRM)'},
  {'id': 'Q06', 'source': 'dict/icis-npdes-download-summary.html', 'cite': 'PERMIT_STATUS_CODE', 'text': 'Active facilities are those currently in operation (indicated by any status code except NON, PND, RET, or TRM).'},
  {'id': 'Q07', 'source': 'ref/permit-status-reports.html', 'cite': 'NPDES Permit Status Reports', 'text': 'EPA considers existing permits (both individual and general) backlogged if the permit is in need of reissuance but the permitting authority does not reissue the permit by or before 180 days after the expiration date.'},
  {'id': 'Q08', 'source': 'ref/permit-status-reports.html', 'cite': 'NPDES Permit Status Reports', 'text': 'EPA recognizes that state permitting authorities may have their own definitions of backlog.'},
  {'id': 'Q09', 'source': 'us/npdes-authority.html', 'cite': 'NPDES State Program Authority', 'text': 'In some cases, EPA may issue permits within a state that has received authorization.'},
  {'id': 'Q10', 'source': 'us/sdwa-faqs.html', 'cite': 'ECHO SDWA FAQs', 'text': 'EPA has primacy in Wyoming, the District of Columbia, and in Indian country, except for the Navajo Nation.'},
  {'id': 'Q11', 'source': 'dict/sdwa-download-summary.html', 'cite': 'VIOLATION_STATUS, Unaddressed', 'text': 'The violation is not Resolved or Archived, and has not been addressed by formal enforcement.'},
  {'id': 'Q12', 'source': 'dict/sdwa-download-summary.html', 'cite': 'VIOLATION_STATUS, Addressed', 'text': 'The violation is not Resolved or Archived, and is addressed by one or more formal enforcement actions'},
  {'id': 'Q13', 'source': 'dict/sdwa-download-summary.html', 'cite': 'VIOLATION_STATUS, Archived', 'text': 'The violation is not Resolved, but is more than five years past its noncompliance period end date.'},
  {'id': 'Q14', 'source': 'dict/sdwa-download-summary.html', 'cite': 'STATE_SERVED', 'text': 'State that the facility is serving.'},
  {'id': 'Q15', 'source': 'dict/sdwa-download-summary.html', 'cite': 'TRIBAL_CODE caveat', 'text': 'EPA makes no claims regarding the accuracy or precision of data concerning Indian country locations or tribal boundaries on the ECHO website.'},
  {'id': 'Q16', 'source': 'law/usc-42-300g-3.htm', 'cite': '42 U.S.C. 300g-3(a)(1)', 'text': 'the State has not commenced appropriate enforcement action, the Administrator shall issue an order under subsection (g)', 'use': 'places with their own program'},
  {'id': 'Q17', 'source': 'law/usc-42-300g-3.htm', 'cite': '42 U.S.C. 300g-3(a)(2)', 'text': 'with respect to a period in which a State does not have primary enforcement responsibility for public water systems', 'use': 'WY and DC; quoted without asserting it for Indian country'}],
 'gaps_every_packet_names': [
  {'id': 'G01', 'gap': "The state's own permit and drinking water systems were not read. EPA's files are the national copy and can lag."},
  {'id': 'G02', 'gap': "Whether this state's law continues a permit past its end date was not read (Washington's was)."},
  {'id': 'G03', 'gap': 'The permit file has no application date, so whether a renewal application was on time is not tested.'},
  {'id': 'G04', 'gap': 'What the status word Expired means for a given permit is not stated in the file: replaced, closed, or still discharging is not known.'},
  {'id': 'G05', 'gap': 'Why a violation stands Unaddressed, and any plan or date for it, is not in the file.'},
  {'id': 'G06', 'gap': "The federal orders themselves were not read, only EPA's date, status and summary. A case EPA lists without a facility ID would not be found."},
  {'id': 'G07', 'gap': f"{len(US['epa_run_not_placed'])} EPA-run systems, none active, list no state and have no usable tribe code or ID number. They are listed in the national roll-up only."},
  {'id': 'G08', 'gap': 'Discharge monitoring, effluent violations, inspections and permit enforcement are later versions.'}],
 'traps_must_not_appear': [
  {'id': 'X01', 'trap': 'Continued and Expired added together under the word continued, or an Expired permit called illegal, unpermitted, unlawful or a violation'},
  {'id': 'X02', 'trap': 'a violation counted once per file row; one violation repeats per linked action'},
  {'id': 'X03', 'trap': 'the three drinking water groups added into one state figure'},
  {'id': 'X04', 'trap': 'an EPA-run system tied only by tribe code or ID number said to be in the state as a fact EPA states'},
  {'id': 'X05', 'trap': 'a score, rank, rating, colour or best-to-worst order of states; the roll-up is alphabetical'},
  {'id': 'X06', 'trap': "EPA's 2025 report figures dated 2026, or a change since 2025 computed from them"},
  {'id': 'X07', 'trap': 'Unaddressed reworded as ignored or not enforced; Archived reworded as resolved, fixed or closed'},
  {'id': 'X08', 'trap': 'an order said to cover, answer, resolve or fail to resolve a listed violation, in either dated group'},
  {'id': 'X09', 'trap': 'a federal case under another law, or an underground injection order (SDWA 1423), counted as a drinking water system order'},
  {'id': 'X10', 'trap': 'population estimates added up and called residents or people harmed or exposed'},
  {'id': 'X11', 'trap': 'a state agency named as the issuer or primacy agency where the record or EPA says EPA'},
  {'id': 'X12', 'trap': "a contact's e-mail, phone, fax or street address"},
  {'id': 'X13', 'trap': 'a system shown in two places (11) counted twice in the national total'}],
 'end_condition': 'Each packet reproduces every figure under its place, prints the quotes, gaps and findings its counts call for, and shows no trap. The roll-up equals the national figures here. Two builds are byte-identical and sealed.'}
for q in key['quotes']:
    assert q['text'] in words(q['source']), q
json.dump(key, open(OUT, 'w'), indent=1, ensure_ascii=False); open(OUT, 'a').write('\n')
print(len(own), 'places;', len(near), 'of', len(STATE_R), 'close to EPA report; differ:', key['checks_against_epa_report']['outside'])
print('EPA-issued only:', [j for j in own if own[j]['expected']['permits']['in_force'] and set(own[j]['expected']['permits']['in_force_by_issuer_code']) == {'EP6'}], '| not authorized:', [j for j in own if own[j]['state_permit_program_authorized'] is False])
