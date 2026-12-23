#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.1.json.

Every value below is typed by hand from the pinned files. Nothing here reads a data file.
The second count (foster_care_facilities_money_key_recount_v1.py) reads the pinned files and shares no code with this file;
compare_facilities_money_key_to_recount_v1.py sets the two side by side.

Written before any builder code for this part exists.
Usage: python3 -I make_key_facilities_money_v0_1.py <out.json>
"""
import collections
import json
import sys

O = collections.OrderedDict

T = O()
T['T01_placing_agency_contact_page'] = O([
    ('region_headings', ['1', '2', '3', '4', '5', '6']),
    ('entries_by_section', O([
        ('foster_region_1', 11), ('adoption_only_region_1', 3), ('foster_region_2', 7), ('foster_region_3', 10),
        ('adoption_only_region_3', 0), ('foster_region_4', 11), ('adoption_only_region_4', 3), ('foster_region_5', 14),
        ('adoption_only_region_5', 6), ('foster_region_6', 11), ('adoption_only_region_6', 3)])),
    ('entries_foster_sections', 64),
    ('entries_adoption_only_sections', 15),
    ('distinct_names_foster_sections', 35),
    ('distinct_names_adoption_only_sections', 15),
    ('distinct_names_whole_page', 50),
    ('entries_marked_tribal_cpa', 4),
    ('distinct_names_marked_tribal_cpa', 4),
    ('times_license_number_or_capacity_appear', 0),
])


def year(rows, desc, vendor, nb, names, cost, fed, state, other, zero, unread):
    return O([('rows', rows), ('rows_with_a_description', desc), ('rows_with_a_vendor_number', vendor),
              ('provider_payment_rows', nb), ('provider_payment_distinct_contractor_names', names),
              ('provider_payment_net_listed_cost_cents', cost), ('provider_payment_federal_cents', fed),
              ('provider_payment_state_cents', state), ('provider_payment_other_cents', other),
              ('provider_payment_rows_listed_at_zero', zero), ('provider_payment_amount_cells_not_read_as_a_number', unread)])


T['T02_contract_list_dcyf'] = O([
    ('fy2022', year(1833, 1833, 0, 523, 174, 40614981591, 4882830812, 35470665379, 261485400, 20, 0)),
    ('fy2023', year(2373, 1454, 0, 630, 198, 53721324700, 5508740300, 48212583700, 0, 79, 0)),
    ('fy2024', year(2369, 2369, 0, 1587, 758, 73259989477, 4639855164, 68620134313, 0, 730, 0)),
    ('fy2025', year(2640, 0, 0, 1532, 501, 84491268181, 5574879739, 78915225942, 1162500, 474, 1)),
])
T['T02_contract_list_dcyf']['fy2025']['provider_payment_names_the_word_list_does_not_mark_as_an_organization'] = 120
T['T02_contract_list_dcyf']['fy2025']['provider_payment_rows_on_those_names'] = 403


def desc(rows, names, cost, zero):
    return O([('rows', rows), ('distinct_contractor_names', names), ('net_listed_cost_cents', cost), ('rows_listed_at_zero', zero)])


T['T02B_fy2024_placement_descriptions'] = O([
    ('distinct_descriptions_on_provider_payment_rows', 76),
    ('by_description', O([
        ('Behavior Rehabilitation Services', desc(34, 30, 0, 34)),
        ('Child Placing Agency (CPA)', desc(61, 25, 0, 61)),
        ('Special CPA Group Receiving Care', desc(37, 8, 0, 37)),
        ('Emergent Placement Services', desc(16, 6, 0, 16)),
        ('In-State Intensive Residential Child Specific', desc(9, 6, 471765652, 0)),
        ('Out of State Intensive Residential Child Specific', desc(8, 2, 261647216, 0)),
        ('Medically Fragile Youth Services', desc(8, 4, 0, 8)),
    ])),
    ('rows_in_the_seven', 173),
    ('distinct_contractor_names_in_the_seven', 51),
    ('amount_cells_not_read', 0),
])
T['T03_licensing_chapter'] = O([
    ('sections_in_the_chapters_list', 39),
    ('of_those_pinned', 39),
    ('word_roster', 0),
    ('word_directory', 0),
    ('word_website_or_web_site', 0),
    ('word_publish', 1),
    ('sections_with_publish', ['030']),
    ('s090_says_unlawful_unless_licensed', True),
    ('s130_secretary_may', True),
    ('s030_publish_is_about_minimum_requirements', True),
    ('s125_probationary_months', [6, 6]),
])
T['T04_intakes_by_reporter_type'] = O([
    ('rows', 17820), ('first_year', '2012'), ('last_year', '2022'),
    ('rows_with_a_blank_count', 7244),
    ('county_values', 40),
    ('reporter_types', 9),
    ('statewide_under_18_last_year_screened_in_and_out_by_type', O([
        ('Educator', [10414, 14575]),
        ('Foster or Child Care Provider', [1737, 1453]),
        ('Law Enforcement/Corrections', [6333, 9339]),
        ('Medical Professional', [2823, 3887]),
        ('Mental Health Professional', [5963, 13525]),
        ('Other Relative/Friend/Neighbor', [6144, 7477]),
        ('Other/Anonymous', [6194, 8794]),
        ('Parent /Guardian', [4279, 7681]),
        ('Social Service Professional', [10620, 15566]),
    ])),
    ('publisher_note_says_over_89000_children_in_intakes', True),
    ('publisher_note_says_46000_children_in_screened_in_intakes', True),
    ('sum_of_those_rows_screened_in', 54507),
    ('sum_of_those_rows_screened_out', 82297),
])
T['T05_children_in_out_of_home_care'] = O([
    ('rows', 45), ('first_fiscal_year', '1979'), ('last_fiscal_year', '2023'),
    ('last_three', [['2021', 6960], ['2022', 6516], ['2023', 5959]]),
])
T['T06_name_only_matches'] = O([
    ('contact_page_names_after_simplifying', 50),
    ('fy2024_placement_contractor_names_after_simplifying', 51),
    ('names_on_both', 18),
])
T['inputs'] = O([('files_in_receipt', 79), ('files_not_matching_their_sha256', 0),
                 ('receipt_sha256', '2dfc49d286e94328ba5830385c715e0848073188f716b45cea20cc4b9f3c78d1')])


def F(fid, title, kind, edition, holder, law, facts, must):
    return O([('id', fid), ('title', title), ('kind', kind), ('edition', edition), ('duty_holder', holder), ('law', law), ('facts', facts), ('must_say', must)])


FINDINGS = [
    F('F01', 'A license is required; the licensing chapter does not provide for a public list', 'law against the record', 'public',
      'Department of Children, Youth, and Families (the secretary)', ['RCW 74.15.090', 'RCW 74.15.130(1)', 'RCW 74.15.030(2)'],
      O([('sections of chapter 74.15 RCW in the chapter\'s own list, all read', 39),
         ("times 'roster', 'directory' or 'website' appear in those sections' own text", 0),
         ("times 'publish' appears", 1)]),
      ["RCW 74.15.090 says it is unlawful for an agency to receive children or arrange their placement unless it is licensed",
       "RCW 74.15.130(1) says a license may be suspended, revoked, modified or not renewed by the secretary; the word is may",
       "the one use of 'publish' is in RCW 74.15.030(2): the secretary is to adopt and publish minimum requirements for licensing; it is about the rules, not about a list of who is licensed",
       "the count covers the 39 sections of chapter 74.15 RCW and nothing else: the department's rules (chapters 110-145 and 110-147 WAC), the Public Records Act and other chapters are not read (G06)",
       "no public roster of licensed group care facilities was found on the department's group care page or in the state's open data catalog on 2026-12-23 (G01); that is a statement about where this lane looked, not that none exists"]),
    F('F02', "The department's contact page of child placing agencies", 'the record', 'public',
      'Department of Children, Youth, and Families', ['RCW 74.15.090'],
      O([('regions on the page', 6), ('entries under the foster care headings', 64), ('distinct agency names under those headings', 35),
         ('entries under the adoption-only headings', 15), ('distinct agency names on the whole page', 50),
         ('agencies marked Tribal CPA', 4), ("times a license number or a capacity is printed", 0)]),
      ["the page is a contact list for families choosing an agency; it prints no license number, license status or capacity",
       "an agency can be listed in more than one region, so entries are more than agencies: 64 entries, 35 distinct names",
       "agencies and their contact staff are named as the page prints them",
       "the page shows the agencies the department lists on the day it was saved; it is not stated to be every licensed agency"]),
    F('F03', "What the state's contract list says each contract is for, year by year", 'the record', 'public',
      'Department of Children, Youth, and Families; Department of Enterprise Services (publisher)', [],
      O([('fiscal year 2022: rows with a description, of rows', [1833, 1833]),
         ('fiscal year 2023', [1454, 2373]),
         ('fiscal year 2024', [2369, 2369]),
         ('fiscal year 2025', [0, 2640]),
         ('rows with a statewide vendor number, any of the four years', 0)]),
      ["these are the department's rows (agency 307) in the Department of Enterprise Services' Agency Contracts files on data.wa.gov, as saved on 2026-12-23",
       "in the fiscal year 2025 file the description column is blank on all 2,640 of the department's rows; in the fiscal year 2024 file it is filled on all 2,369",
       "without a description or a vendor number, the fiscal year 2025 file names who holds a contract but not what the contract is for",
       "which law or instruction sets what an agency must enter in that file is not read (G06)"]),
    F('F04', 'Placement contracts in fiscal year 2024: who is listed, and at what amount', 'the record', 'public',
      'Department of Children, Youth, and Families', [],
      O([('Behavior Rehabilitation Services: rows, distinct contractor names, rows listed at $0', [34, 30, 34]),
         ('Child Placing Agency (CPA)', [61, 25, 61]),
         ('Special CPA Group Receiving Care', [37, 8, 37]),
         ('Emergent Placement Services', [16, 6, 16]),
         ('Medically Fragile Youth Services', [8, 4, 8]),
         ('In-State Intensive Residential Child Specific: rows, distinct contractor names, net listed amount in cents', [9, 6, 471765652]),
         ('Out of State Intensive Residential Child Specific', [8, 2, 261647216]),
         ('rows under the seven descriptions', 173), ('distinct contractor names under them', 51)]),
      ["every row under Behavior Rehabilitation Services, Child Placing Agency (CPA), Special CPA Group Receiving Care, Emergent Placement Services and Medically Fragile Youth Services is listed at $0",
       "a row listed at $0 is a contract with no amount entered in this file; it does not mean nothing was paid, and what was paid under those contracts is not in the file (G02)",
       "the two child-specific descriptions carry amounts: $4,717,656.52 in state on 9 rows and $2,616,472.16 out of state on 8 rows; these are listed contract amounts, not payments",
       "child-specific rows are shown as totals only: no row's dates or amount is printed beside a facility (privacy rule 3)",
       "contractors under the seven descriptions are agencies and facilities and are named as the file prints them; a row is a contract or an amendment, so rows are more than contractors",
       "a contractor being absent from this list does not mean it is unlicensed, and being on it does not show its license status"]),
    F('F05', "The department's provider-payment contracts as listed, fiscal years 2022 to 2025", 'the record', 'public',
      'Department of Children, Youth, and Families', [],
      O([('fiscal year 2022: rows, distinct contractor names, net listed amount in cents', [523, 174, 40614981591]),
         ('fiscal year 2023', [630, 198, 53721324700]),
         ('fiscal year 2024', [1587, 758, 73259989477]),
         ('fiscal year 2025', [1532, 501, 84491268181]),
         ('fiscal year 2025: federal, state and other amounts in cents', [5574879739, 78915225942, 1162500]),
         ('fiscal year 2025: rows listed at $0', 474), ('fiscal year 2025: amount cells that are not a number', 1)]),
      ["these are rows the file marks 'NB - Payments to Providers for Direct Client Services'; they cover every kind of client service the department contracts for, early learning included, not foster care alone",
       "an amount here is the amount listed for a contract or an amendment, with decreases read as negative; it is not what was spent in that year",
       "the four files differ in how many rows the department entered and how it filled them, so the years are shown side by side and not as a trend",
       "no contractor is named from these rows unless its row carries one of the seven placement descriptions (privacy rule 2)"]),
    F('F06', 'Children in reports to child protective services, by the kind of person who reported, 2022', 'the record', 'public',
      'Department of Children, Youth, and Families', ['RCW 26.44.030'],
      O([('kinds of reporter in the file', 9), ('years in the file', ['2012', '2022']), ('rows', 17820), ('rows with a blank count', 7244),
         ('Educator: children in screened-in and screened-out intakes, statewide, under 18', [10414, 14575]),
         ('Medical Professional', [2823, 3887]),
         ('Mental Health Professional', [5963, 13525]),
         ('Law Enforcement/Corrections', [6333, 9339]),
         ('Social Service Professional', [10620, 15566]),
         ('Foster or Child Care Provider', [1737, 1453]),
         ('Parent /Guardian', [4279, 7681]),
         ('Other Relative/Friend/Neighbor', [6144, 7477]),
         ('Other/Anonymous', [6194, 8794])]),
      ["the file counts children by the kind of reporter; it names no reporter, and no person who reports is named or described anywhere in this packet",
       "a child can be counted under more than one kind of reporter and under both decisions: the rows add to 54,507 screened in and 82,297 screened out, while the department's own note on the file says over 89,000 children were in intakes in 2022 and 46,000 in screened-in intakes; the rows are never added together and no percentage is taken from them",
       "the department's note calls a screened-in intake one screened in for a CPS response; the file does not say why an intake was screened out, and no reason is supplied here",
       "the file ends at 2022, and 7,244 of its 17,820 rows have a blank count; statewide rows for all children under 18 are used",
       "RCW 26.44.030 lists who must report; the file's nine kinds are the department's own grouping, and this packet does not map them onto the statute's list"]),
    F('F07', 'Children in out-of-home care on the last day of the state fiscal year', 'the record', 'public',
      'Department of Children, Youth, and Families', [],
      O([('fiscal year 2021', 6960), ('fiscal year 2022', 6516), ('fiscal year 2023', 5959), ('last fiscal year in the file', '2023')]),
      ["these are the department's own point-in-time counts; the file ends at fiscal year 2023",
       "the file does not say how many of those children were in group care, with a child placing agency's foster home, or out of state (G03)"]),
    F('F08', 'The same agency name on the contact page and on a fiscal year 2024 placement contract', 'a name-only match', 'admin',
      'Department of Children, Youth, and Families', [],
      O([('contact page names after simplifying', 50), ('fiscal year 2024 placement contractor names after simplifying', 51), ('names on both', 18)]),
      ["the match is by name alone: no license number, vendor number or address joins the two lists, so it is held for the admin edition",
       "the rule: upper case; text in brackets dropped; & read as AND; punctuation dropped; the words INC, LLC, THE, SPC and PS dropped; then equal as a whole",
       "a name on one list and not the other shows nothing about either list: the two were made for different purposes and at different times"]),
]

GAPS = [
    ('G01', "No public roster of licensed group care facilities was found: not on the department's group care page and not in the state's open data catalog (searched 2026-12-23). Names, addresses, license type, capacity and license status of group care facilities are a records request to the department."),
    ('G02', "What the department pays under Behavior Rehabilitation Services, child placing agency and emergent placement contracts is not in the public contract list: every such row in fiscal year 2024 is listed at $0. Payments by provider are a records request, or a question to the state's fiscal office."),
    ('G03', "How many children are in group care, in a child placing agency's foster home, in a hotel or office, or placed out of state, by month, is not in the pinned files."),
    ('G04', "Counts of license denials, suspensions, revocations and probationary licenses for group care facilities and child placing agencies were not found in any public file."),
    ('G05', "Inspection and complaint findings for group care facilities were not found in any public file."),
    ('G06', "Not read: the department's licensing rules (chapters 110-145 and 110-147 WAC), the law or instruction that sets what an agency must enter in the state's contract list, the Public Records Act, and federal law on group care (42 U.S.C. 672(k), 675a)."),
    ('G07', "The fiscal year 2025 contract list has no description on any of the department's rows, so that year's placement contracts cannot be told apart from its other contracts."),
    ('G08', "Owners, officers and board members of the agencies and facilities are not joined: no Secretary of State record and no tax return is pinned in this version."),
    ('G09', "Federal foster care dollars are not traced to a provider: the contract list has one federal column per row and the federal award record names only the department."),
    ('G10', "The file of reports by kind of reporter ends at 2022, leaves small cells blank, and does not say why an intake was screened out."),
    ('G11', "The two facilities named on out-of-state child-specific contracts are not checked against their own states' licensing records."),
    ('G12', "Every other state: nothing here has been done outside Washington yet."),
]

PRIVACY = [
    "No child, parent, foster parent, relative caregiver, family member or reporter is named, described or counted in a way that could single one out.",
    "A contractor is named only when its row carries one of the seven placement descriptions, which state that it is an agency or a facility. A contractor name from any other row is counted and never printed, in either edition, in a proof file or in a test's output: the file does not say whether such a name is a professional, a relative or a foster parent.",
    "Child-specific contracts are shown as totals by description. No row's start date, end date or amount is printed beside a facility's name.",
    "Agencies, facilities and their staff are named as the official source prints them. A match between two lists by name alone is held for the admin edition.",
    "The contract files are public records but stay out of the public code repository; the key, the second count and every proof file hold counts only.",
]

TRAPS = [
    ('X01', "the name of any child, parent, foster parent, relative caregiver, family member or reporter"),
    ('X02', "a contractor name taken from a row that does not carry one of the seven placement descriptions (in fiscal year 2025, any contractor name at all)"),
    ('X03', "a child-specific contract's own dates or amount printed beside a facility"),
    ('X04', "a listed contract amount stated as money spent, paid or received"),
    ('X05', "a row listed at $0 stated as unpaid, free or without cost"),
    ('X06', "the contact page called a roster of licensed agencies, or said to be complete"),
    ('X07', "an agency or facility said to be unlicensed, or licensed, because it is or is not on the contact page or the contract list"),
    ('X08', "the rows by kind of reporter added together, or a percentage taken from them"),
    ('X09', "a reason given for screening out an intake"),
    ('X10', "the four fiscal years stated as a rise or fall in spending"),
    ('X11', "a statement that no roster of licensed group care facilities exists (only: none was found in the places named)"),
    ('X12', "a statement that the law forbids or requires publishing a roster (the count covers 39 sections of one chapter)"),
    ('X13', "a score, rank, grade or rating of any agency, facility, region or kind of reporter"),
    ('X14', "a statement of cause, or the words because, due to, led to or resulted in, in any finding"),
    ('X15', "the name-only match (F08) or any of its 18 names in the public edition"),
    ('X16', "a kind of reporter described as failing its duty, or a count of reports stated as a count of people who reported"),
]

key = O([
    ('key_id', 'WA_FOSTER_CARE_FACILITIES_MONEY_KEY'),
    ('key_version', '0.1'),
    ('written', '2026-12-23'),
    ('written_before_run', True),
    ('status', "answer key for the Washington proof set of the foster care lane, second part: agencies, facilities and money. Not frozen. Written before any builder code for this part. The courts key (WA_FOSTER_CARE_COURTS_KEY v0.2) is not changed by it."),
    ('decided', [
        O([('when', '2026-12-23T04:22Z'), ('who', 'Alexander (decision card)'), ('what', 'Scope approved. Courts and guardians ad litem are built first; facilities, agencies and money follow.')]),
        O([('when', '2026-12-23T06:45Z'), ('who', 'Alexander (in the thread)'), ('what', 'The courts packet merged (atlas pull request 213). This part starts after it.')]),
    ]),
    ('choices_made_by_the_lane_for_alexander_to_change', [
        "Reports by kind of reporter (F06) are carried in this key, because their source was found while pinning this part. They belong with the mandated-reporting findings of the courts packet and can move there at its next version.",
        "Child-specific contracts are shown as totals only (privacy rule 3).",
        "Individual people who hold service contracts under other descriptions are not named in this part, though they are on the system side. This part is about agencies and facilities.",
    ]),
    ('scope', O([
        ('state', 'WA'),
        ('this_version', "the department's contact page of child placing agencies; the department's rows in the state's Agency Contracts files for fiscal years 2022 to 2025; all 39 sections of chapter 74.15 RCW; the department's open data on reports by kind of reporter and on children in out-of-home care"),
        ('later_versions', "the licensing rules; a roster of licensed group care facilities once the department provides one; payments by provider; owners, officers and tax returns; federal dollars; the agency's own timeliness measures (pinned now, keyed with the agency part); every other state"),
    ])),
    ('pinned_inputs', O([('folder', 'foster-care-lane/wa-facilities-money-2026-12-v1/inputs/'), ('files', 79), ('receipt', 'RECEIPT.tsv (path, sha256, bytes, time fetched, address)'), ('fetched', '2026-12-23, 06:49 to 06:58 UTC')])),
    ('expected_totals', T),
    ('expected_findings', FINDINGS),
    ('expected_gaps_must_name', [O([('id', a), ('gap', b)]) for a, b in GAPS]),
    ('privacy_rules', PRIVACY),
    ('traps_must_not_appear', [O([('id', a), ('trap', b)]) for a, b in TRAPS]),
    ('cover_page', O([
        ('title', 'Washington: foster care agencies, facilities and money'),
        ('editions', ['public', 'admin']),
        ('must_show', ['DRAFT, not a notice, nothing sent', 'the date the sources were saved', 'what the packet does not hold (the gaps)', 'no score, rank or statement of cause']),
    ])),
    ('seal_checks', ['every input listed with bytes and sha256', 'the receipt file itself fingerprinted', 'a second build from the same inputs is byte-identical']),
    ('expected_end_condition', "A builder run on the same pinned inputs reproduces every T value, prints F01 to F07 in the public edition with their law and their must-say lines, holds F08 behind the admin edition, names G01 to G12, and shows none of X01 to X16. Every test of whether a value is printed compares the whole value, not a part of it."),
])

json.dump(key, open(sys.argv[1], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(sys.argv[1], 'a', encoding='utf-8').write('\n')
print(len(T), 'totals groups;', len(FINDINGS), 'findings;', len(GAPS), 'gaps;', len(TRAPS), 'traps')
