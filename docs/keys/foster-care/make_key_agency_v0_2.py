#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_AGENCY_KEY_v0.2.json from v0.1 and the changes typed below.

v0.1 was merged on Alexander's word on 2026-12-23 (09:10 UTC). After that a second reader read the 17 pinned
sources first and the key second, and wrote down nine differences between what the key says and what the law,
the rule and the policies say (project files, second-reader/fc-agency-key-v0.1-check-2026-12-23.md). Each one
was checked against the pinned text by the lane and each one held. v0.2 carries the corrections. It also carries
what two pictures of the department's own dashboards say; those pictures were saved after v0.1 was written.

No count in v0.1 changes. Nothing in v0.1 is removed; v0.1 stays in this folder as merged. Where a line of v0.1
is reworded, the old line is replaced here and the change is listed under changed_since_v0_1.

Written before any builder code for this part. This script reads no source file: every value is typed.
The second count is foster_care_agency_key_recount_v2_additions.py, which shares no code with this file.

Run:  python3 -I make_key_agency_v0_2.py <out.json>
"""
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(here, "WA_FOSTER_CARE_AGENCY_KEY_v0.1.json"), encoding="utf-8"))


def finding(fid):
    return [f for f in K["expected_findings"] if f["id"] == fid][0]


def swap(lines, starts_with, new):
    """Replace the one line that starts with the given words."""
    hits = [i for i, line in enumerate(lines) if line.startswith(starts_with)]
    assert len(hits) == 1, (starts_with, len(hits))
    lines[hits[0]] = new


def by_id(rows, rid):
    return [r for r in rows if r["id"] == rid][0]


K["key_version"] = "0.2"
K["written_v0_2"] = "2026-12-23"
K["status"] = ("answer key for the Washington proof set of the foster care lane, agency part: the department's own published performance record, "
               "set beside the law, the rule and the department's policies. v0.1 was merged on Alexander's word on 2026-12-23 (09:10 UTC). "
               "v0.2 corrects its wording after a second reading of the sources and adds what two pictures of the department's dashboards say. "
               "No count in v0.1 changes. Written before any builder code for this part. "
               "It does not change the courts key (v0.2) or the facilities and money key (v0.2).")
K["decided"].append({"when": "2026-12-23T09:08Z", "who": "Alexander (in the thread)",
                     "what": "Merge the agency answer key v0.1 (Atlas pull request 224)."})
# Each entry's "what" is the lane's description. His own words are given where the lane holds them exactly; otherwise the entry is marked a paraphrase.
assert [d["when"] for d in K["decided"]] == ["2026-12-23T04:22Z", "2026-12-23T07:40Z", "2026-12-23T08:44Z", "2026-12-23T09:08Z"]
K["decided"][0]["his_words"] = "Yes, courts and guardians first (the option he chose on the decision card)"
K["decided"][1]["paraphrase"] = True
K["decided"][2]["his_words"] = "merge."
K["decided"][3]["his_words"] = "Merge."

K["second_reading"] = {
    "who": "the project's second reader, a separate session that read the 17 pinned sources and wrote its own answers before it opened the key",
    "report": "project files, second-reader/fc-agency-key-v0.1-check-2026-12-23.md",
    "what_matched": "all 25 phrase counts in T11; T02, T03, T05, T06 and T10 in full (124 values, 0 different); T07, T08 and T14",
    "what_it_did_not_recount": "T04's detail, T12, most of T13, T09's earlier years",
    "differences_and_what_was_done": [
        "1. The investigation time limit was counted and used nowhere, and the rule and the statute do not read alike. Held. New finding F11, gap G16, trap X25.",
        "2. F01 gave RCW 26.44.030(13)(a) as law for the first contact; that subsection is about investigations. Held. F01 restated; trap X22.",
        "3. No trap against the statute's other 24 and 72 hours, or the rule's seventy-two hours for the court. Held. Trap X21. The rule's chapter prints 'seventy-two hours' four times, not three.",
        "4. The dashboard picture, saved after v0.1, changes G01 and X04 and brings a state target. Held. F01, G01, G12, G18, X04, X23, X24.",
        "5. F03's quotation of RCW 74.13.031(8) stopped in the middle of the sentence. Held. The whole sentence is given.",
        "6. Policies 2310 and 4420 were counted and left out of the findings. Held. F01 and F02 carry their words; G05.",
        "7. The rule's chapter was pinned and unused. Held. F05 cites WAC 110-30-0060; G17 on 'emergent'; F11 on the rule's reference to subsection (15).",
        "8. F02 and G05 gave the unannounced visit without the statute's two limits. Held. Both restated.",
        "9. Smaller points (F07's four items, the federal wording, the page's data source line, the placement moves, the history note, where the extra first contact records sit). Held. Each is in the finding it belongs to.",
    ],
    "limit": "A second reading tests wording against the saved sources. It does not show the department's file is complete or right.",
}

K["second_reading_of_v0_2"] = {
    "who": "the same second reader, who read the second dashboard picture and re-read RCW 26.44.030 before opening v0.2",
    "report": "project files, second-reader/fc-agency-key-v0.2-check-2026-12-23.md",
    "read": "the first draft of v0.2 (sha256 f40ed2ec...db7f), before any merge was asked for",
    "what_held": "every number in the changed lines, recounted from the file; every quotation tested in F01 to F05, F07 and F11; both pictures against the block; both maps against the file, by eye",
    "differences_and_what_was_done": [
        "1. F11: 'subsection (15)' and '0 times' are true, but the saved statute does limit investigating when the person reporting cannot be identified, at subsection (11), in other words. Held. F11 now gives (11) and says (15) 'opens', not 'is about'.",
        "2. F01: 'under 95' holds (19,149 of 20,247). Missing: the picture draws the target across all ten years and does not say since when; and 'the other 29' is statewide only, while the file's 180 region rows hold 11 under 95.0. Held. Both are now said, with no region named.",
        "3. The first picture's map scale is labeled 'Compliance', 95.0 to 99.1; the second chart's title is cut off; the lines print no values. Held. Added to the block, F01, G01 and X04.",
        "4. A script cannot check what a map prints; T18 holds the file's six rates only. Held. The 'how' sentence restated.",
        "5. The second picture has now been read by the second reader too, and matches. Restated.",
        "6. G19 read as a full list. Held. It now says 'among'.",
        "7. G17 could name the two nearest things that were read. Done.",
        "8. 'Seventy-two hours' is 4 in lower case and 5 whatever the case. Held. Both counts are in T15.",
        "9. The 'decided' entries were the lane's descriptions. Held. His exact words are given where the lane holds them; the other entry is marked a paraphrase.",
    ],
}

K["changed_since_v0_1"] = [
    "No count in T01 to T14 changes.",
    "Four groups of totals added: T15 (words read after the second reading), T16 (first contact rows in detail), T17 (placement moves against All Placements), T18 (the two dashboard pictures).",
    "F01, F02, F03, F04, F05 and F07 restated. F11 added.",
    "Gaps G01, G03, G05 and G12 reworded. G16 to G19 added.",
    "Trap X04 reworded. X21 to X27 added.",
    "A block for what was read by eye from two dashboard pictures, which no script can count.",
    "Scope, pinned inputs, privacy rule 2, the lane's choices, the cover page and the end condition updated to match.",
]

# ---------------------------------------------------------------- scope and inputs
K["scope"]["this_version"] = (
    "the department's 'CW Agency Performance Dashboard Summary Data' file (statewide rows), its older single point in time file, its Safe Reduction file; "
    "WAC 110-30-0070 and, from the saved chapter, WAC 110-30-0020, 110-30-0060 and 110-30-0120; RCW 26.44.030 and RCW 74.13.031; 42 U.S.C. 624(f); "
    "department policies 2310, 4420, 2200 and 4260; two department pages about the dashboards; and one picture of each of the department's two dashboards")
K["scope"]["later_versions"] = (
    "the dashboards' other tabs, their Notes tabs and their pages on how each measure is calculated; the earlier text of the rule; region rows; "
    "the federal review and federal visit data; the ombuds reports; the yearly data to the governor and the legislature; every other state")
K["pinned_inputs"]["dashboard_pictures"] = {
    "folder": "foster-care-lane/wa-agency-2026-12-v1/dashboard-read/",
    "files": 2,
    "what": "one picture of each dashboard's first tab, as the department publishes it on public.tableau.com, each kept exactly as fetched inside a .zip",
    "receipt": "RECEIPT-dashboard-read.tsv",
    "fetched": "2026-12-23 at 09:10 and 09:13 UTC, after key v0.1 was written",
    "why_inside_a_zip": "saving a .png into the project's shared folder adds a metadata block to the file, so a loose picture there no longer has the fetched bytes; the copy inside the .zip does",
}

# ---------------------------------------------------------------- totals
T = K["expected_totals"]
T["T15_words_read_after_the_second_reading"] = {
    "law/wac_110-30-0070.html": {
        "but not exceed beyond 90 calendar days unless": 1,
        "The investigation is being conducted under local county protocol, per chapter 26.44 RCW; or": 1,
        "A law enforcement agency or prosecuting attorney has determined a longer investigation period is necessary": 1,
        "filed 4/14/26, effective 6/5/26": 1,
        "emergent": 2,
        "Provide an in-person response to": 1,
        "using a risk assessment process to determine program type, risk level, and response time": 1,
    },
    "law/rcw_26.44.030.htm": {
        "accepted for investigation by the department": 1,
        "under a written protocol pursuant to": 1,
        "and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary": 1,
        "screened in and accepted for departmental response": 1,
        "Complete the family assessment response within 45 days of receiving the report": 1,
        "shall notify the proper law enforcement agency within 24 hours": 1,
        "shall notify the law enforcement agency within 72 hours": 1,
        "face-to-face": 0,
        "in-person": 0,
        "in person": 0,
        "anonymous": 0,
        "In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency": 1,
        "May interview children": 1,
        "shall make reasonable efforts to learn the name, address, and telephone number of each person making a report": 1,
        "If the department is unable to learn the information required under this subsection, the department shall only investigate cases in which": 1,
        "The department believes there is a serious threat of substantial harm to the child": 1,
        "The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim": 1,
        "The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral": 1,
        "Imminent danger, level of risk, number of previous child abuse or neglect reports": 1,
    },
    "law/wac_110-30_chapter.html": {
        "seventy-two hours": 4,
        "CPS must record a report from any source alleging child abuse or neglect": 1,
        "CPS must assess or investigate all reports of alleged child abuse or neglect that meet the definitions": 1,
        "CPS must maintain a record of reports received that are not investigated because they do not meet the definitions": 1,
        "CPS must investigate anonymous reports only as provided in": 1,
        "emergent": 2,
    },
    "law/rcw_74.13.031.htm": {
        "quality of care being provided is within the scope of the intent of the legislature as defined in": 1,
        "No caregiver will receive an unannounced visit through the random selection process for two consecutive years": 1,
        "visit to that caregiver need not be unannounced": 1,
        "The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services": 1,
        "Within available resources, the department shall recruit": 1,
        "providing supports to kinship caregivers including guardianship assistance payments": 1,
        "meeting the need for nonrelative family foster homes when children cannot be placed with relatives": 1,
    },
    "law/usc_42_624.htm": {
        "under the responsibility of the State during a fiscal year": 2,
        "if each such child were so visited once every month while in such care": 1,
        "then the percentage that would otherwise apply for purposes of subsection (a) for the fiscal year shall be reduced by": 2,
    },
    "dcyf/policy_2310.html": {
        "within the following timeframes once intakes are received": 1,
        "Meet with the alleged victims or identified children or youth in-person for an IFF and assess for present danger": 1,
        "emergent": 2,
    },
    "dcyf/policy_4420.html": {
        "Private individual face-to-face health and safety visits at a minimum of every calendar month": 1,
        "The first health and safety visit within seven calendar days of a child or youth": 1,
        "initial placement or any change of placement": 1,
        "must not conduct more than four visits per year, with no two visits occurring consecutively": 1,
    },
    "dcyf/policy_4260.html": {
        "Effective Date: July 1, 2024": 1,
        "Revised Date: July 1, 2024": 1,
        "Review Date: July 31, 2024": 1,
    },
    "dcyf/cw-supplemental-dashboard.html": {
        "Data Source: DCYF. (October 2026). [July 2017-June 2026]. FamLink.": 1,
    },
    "the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names": "15",
    "both_uses_of_emergent_in_the_chapter_are_in_the_sentence_on_time_frames": True,
    "times_seventy_two_hours_sits_under_the_heading_of_wac_110_30_0120": 4,
    "times_seventy_two_hours_appears_in_the_chapter_whatever_the_case": 5,
    "the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information": "11",
    "times_state_target_or_the_whole_word_target_appears": {
        "law/wac_110-30-0070.html": 0,
        "law/rcw_26.44.030.htm": 0,
        "dcyf/policy_2310.html": 0,
        "opendata/642c-ux29_rows.csv": 0,
        "opendata/642c-ux29_view.json": 0,
    },
}

T["T16_first_contact_rows_in_detail"] = {
    "statewide_24_hours_rate_by_fiscal_year_2017_to_2026": ["98.0", "97.6", "97.9", "98.0", "98.1", "96.6", "94.6", "95.0", "95.8", "95.6"],
    "statewide_first_contact_rate_rows": 30,
    "of_those_under_95_0": 1,
    "the_row_under_95_0": ["2023", "Initial Face to Face: 24 Hours", "94.6"],
    "region_years": 60,
    "region_years_where_24_hours_and_72_hours_add_to_total_compliant": 60,
    "region_years_where_24_hours_and_72_hours_add_to_total_required": 60,
    "statewide_total_less_the_two_rows_added_compliant_by_fiscal_year": [22, 53, 11, 15, 0, 0, 0, 0, 0, 0],
    "statewide_total_less_the_two_rows_added_required_by_fiscal_year": [22, 53, 12, 15, 1, 0, 0, 0, 4, 12],
    "measures_whose_name_holds_investigat": 0,
    "fy2023_statewide_24_hours_compliant_and_total_required": [19149, 20247],
    "region_first_contact_rate_rows": 180,
    "region_rows_under_95_0": 11,
    "region_rows_under_95_0_by_label": {"24 Hours": 9, "72 Hours": 0, "Total": 2},
    "fiscal_years_that_hold_a_region_row_under_95_0": ["2023", "2024", "2025", "2026"],
    "region_rows_under_95_0_in_fy2026": 2,
    "region_rows_under_95_0_under_total_by_fiscal_year": {"2023": 2},
    "smallest_numerator_or_denominator_in_those_region_rows_is_10_or_more": True,
}

T["T17_placement_moves_against_all_placements"] = {
    "fiscal_years": 9,
    "years_in_which_the_three_named_settings_moves_add_to_all_placements": 0,
    "fy2025_moves_of_the_three_named_settings_added": 1216,
    "fy2025_moves_all_placements": 1755,
}

T["T18_dashboard_pictures"] = {
    "timely_cps_response": {
        "zip_bytes": 191846,
        "zip_sha256": "a00e34b657363a127992c4c2ba6410043948c5f7eabd6007c6fe0726a55371ee",
        "files_inside": 1,
        "picture_bytes": 196321,
        "picture_sha256": "bd4fe9a8f1e1f4c8442ed97061bbacab49ac78d3b284d1453ec9edd23ad4b7d5",
        "picture_width_and_height": [1100, 877],
        "the_files_six_region_rates_for_first_contact_total_fy2026_sorted": ["96.2", "96.3", "96.4", "97.1", "97.2", "99.1"],
    },
    "cps_response_rate": {
        "zip_bytes": 168999,
        "zip_sha256": "c426f49e71703c11de656a6a8b5eae26d4310e29c43d2daa3785d7b7e2626212",
        "files_inside": 1,
        "picture_bytes": 173349,
        "picture_sha256": "a26cb9b33167defa38322f6830819fde7814c5acdf4a625fee1c59144f764afa",
        "picture_width_and_height": [1100, 877],
        "the_files_six_region_rates_for_cps_response_rate_fy2026_sorted": ["17.7", "23.5", "28.6", "33.0", "34.0", "38.0"],
    },
}

# ---------------------------------------------------------------- read by eye (no script can count this)
K["read_by_eye_from_two_dashboard_pictures"] = {
    "how": ("No script on the build machine can read words out of a picture, so nothing in this block is in the second count. "
            "The second count checks each picture's bytes and fingerprint, and works out the data file's six region rates (T18). "
            "It cannot see what a map prints: the six rates typed in this block were read from each map by eye and then set beside the file's six, and they are the same. "
            "Each picture was read by the lane and, separately and before opening this key, by the second reader; the two readings match."),
    "timely_cps_response": {
        "workbook": "Agency Performance - Child Welfare Quality Assurance, Office of Innovation, Alignment, and Accountability",
        "tab_shown": "Timely Response",
        "tabs_named_on_the_picture": ["Timely Response", "Monthly Visits", "Permanency", "Stability", "Recurrence", "Maltreat. in Care", "Kinship", "FH Monitoring", "Notes"],
        "heading": "Timely CPS Response",
        "text": ("When a child or group of children meets the legal criteria for an emergent response or is determined to be at \"imminent risk\" of harm, "
                 "a worker must initiate a Child Protective Services (CPS) investigation and make face-to-face contact with the child within 24 hours of receipt of the report. "
                 "A CPS report meeting the criteria for a non-emergent response requires workers to initiate a CPS investigation or a CPS Family Assessment Response (FAR) "
                 "and make face-to-face contact with the child within 72 hours of receipt of the report."),
        "chart_titles": ["Initial Face-to-Face Timeliness, by State Fiscal Year (SFY)", "Initial Face-to-Face Timeliness by Response Time by SFY", "Initial Face-to-Face Timeliness by Region in 2026"],
        "axis_label": "Percent Seen in Timeframe",
        "line_drawn_on_both_charts": "State Target 95% or greater",
        "series_on_the_second_chart": ["24 Hours", "72 Hours"],
        "data_last_updated": "10/6/2026",
        "six_rates_on_the_map_sorted": ["96.2", "96.3", "96.4", "97.1", "97.2", "99.1"],
        "the_map_prints_no_region_numbers": True,
        "scale_under_the_map": {"label": "Compliance", "from": "95.0", "to": "99.1"},
        "what_the_picture_does_not_show": ["the second chart's title is cut off at its last word", "neither line chart prints a value", "the target line runs across all ten fiscal years with no date on it"],
        "not_read": ["the page behind the 'Info' button ('For more information on how this metric is calculated, click here')", "the Notes tab", "the seven other tabs"],
    },
    "cps_response_rate": {
        "workbook": "Agency Performance - Child Welfare, Office of Innovation, Alignment, and Accountability",
        "tab_shown": "CPS Response",
        "tabs_named_on_the_picture": ["CPS Response", "Screening Decisions", "Out-of-Home", "Length of Stay", "Kinship Care", "Re-Entry", "Notes"],
        "heading": "CPS Response Rate",
        "text": ("One of DCYF's resilience goals is that parents and caregivers are supported to meet the needs of children and youth. From a prevention standpoint, "
                 "if parents are supported in meeting the needs of their children and youth, they will experience improved outcomes in safety and well-being. "
                 "As an indicator for this outcome, DCYF is monitoring the rate at which children require a response from CPS."),
        "chart_titles": ["CPS Response Rate per 1,000 Children and Youth (Age 0-17), by State Fiscal Year (SFY)", "CPS Response Rate per 1,000 Children and Youth (Age 0-17), by Region and State Fiscal Year (SFY) 2026"],
        "data_last_updated": "10/5/2026",
        "six_rates_on_the_map_sorted": ["17.7", "23.5", "28.6", "33.0", "34.0", "38.0"],
        "the_map_prints_no_region_numbers": True,
        "scale_under_the_map": {"label": "CPS Response Rate", "from": "17.7", "to": "38.0"},
        "not_read": ["the page behind the 'Info' button", "the Notes tab", "the five other tabs"],
    },
}

# ---------------------------------------------------------------- F01
F01 = finding("F01")
F01["law"] = ["WAC 110-30-0070(1)(a)(ii)", "RCW 26.44.030(12)(a)", "RCW 26.44.030(13)(a)", "RCW 26.44.030(14)(c)"]
F01["policy"] = ["DCYF policy 2310, Child Protective Services (CPS) Contact with Children and Youth (effective June 5, 2026)"]
F01["facts"]["fiscal year 2023, 24 Hours: compliant rate"] = "94.6"
F01["facts"]["statewide first contact rates in the file (three labels, 10 years), and how many read under 95.0"] = [30, 1]
F01["facts"]["region-years in which the 24 Hours and 72 Hours rows add to the Total row: compliant, total required, of how many"] = [60, 60, 60]
F01["facts"]["fiscal year 2026, State Wide Total row less the 24 Hours and 72 Hours rows added: compliant, total required"] = [0, 12]
F01["facts"]["times 'face-to-face', 'in-person' and 'in person' appear in RCW 26.44.030 as saved"] = [0, 0, 0]
F01["facts"]["fiscal year 2023, 24 Hours, State Wide: compliant, total required"] = [19149, 20247]
F01["facts"]["region rows for first contact in the file, and how many read under 95.0"] = [180, 11]
F01["facts"]["region rows under 95.0: under 24 Hours, under 72 Hours, under Total"] = [9, 0, 2]
m = F01["must_say"]
swap(m, "RCW 26.44.030(13)(a) says",
     "RCW 26.44.030(13)(a) says that for reports of alleged abuse or neglect that are accepted for investigation by the department, the investigation shall be conducted "
     "within time frames established by the department in rule; that subsection is about investigations")
swap(m, "the rule read is the text in effect",
     "the rule read is the text in effect on the day it was saved; its history note reads 'filed 4/14/26, effective 6/5/26'; the text in force before June 5, 2026 was not read")
swap(m, "the Total row is the sum of",
     "in each of the six regions and each of the 10 years the 24 Hours and 72 Hours rows add exactly to the Total row; in the State Wide rows they add to the Total row "
     "in 6 of 10 years for compliant and in 3 of 10 for total required; for fiscal year 2026 the State Wide Total row holds 12 more in total required and 0 more in "
     "compliant than the two rows added; the file does not say why")
m[2:2] = [
    "RCW 26.44.030(12)(a) says the department shall use one of two responses to reports that are screened in and accepted for departmental response: investigation, or family assessment; "
    "(14)(c) says the family assessment response is to be completed within 45 days of receiving the report, with exceptions it lists",
    "RCW 26.44.030 as saved prints no time within which a child must be seen: the words 'face-to-face', 'in-person' and 'in person' appear 0 times in the section; "
    "the 24 and 72 hours are in the rule and in the department's policy 2310, not in that section",
]
m += [
    "the department's policy 2310, effective June 5, 2026, says the department is required to meet with the alleged victims or identified children or youth in-person "
    "within twenty-four hours for emergent responses and seventy-two hours for non-emergent responses, 'once intakes are received'; the rule's clock runs "
    "'from the date and time the report was received'; nothing read says whether those are the same moment",
    "the department's own dashboard, read by eye from a picture saved on 2026-12-23, labels this measure 'Percent Seen in Timeframe' and says a worker must make "
    "face-to-face contact with the child within 24 hours or within 72 hours of receipt of the report; its 72-hour sentence names both a CPS investigation and a "
    "CPS Family Assessment Response; those are the dashboard's words, and the data file itself still defines nothing",
    "the same picture draws a line labeled 'State Target 95% or greater' on both of its charts, across all ten fiscal years; the picture does not say where that target "
    "comes from or for which years it applied, and it is not in the rule, the statute, policy 2310 or the data file as read",
    "the scale under the picture's map is labeled 'Compliance' and runs from 95.0 to 99.1; that is the dashboard's word, used beside its 'Percent Seen in Timeframe'",
    "the file's State Wide rate for 24 Hours reads 94.6 for fiscal year 2023 (19,149 of 20,247), which is under 95; the other 29 State Wide first contact rates in the file, "
    "three labels over 10 years, read 95.0 or more; nothing read says 95 was the target in fiscal year 2023",
    "that count is of State Wide rows only; the file's 180 region rows for first contact hold 11 that read under 95.0: 9 under the 24 Hours label, in fiscal years 2023 "
    "to 2026 (2 of them in 2026), and 2 under Total, both in 2023; no region is named here",
    "that state target for first contact is a different thing from the federal 95 percent for monthly caseworker visits in 42 U.S.C. 624(f)",
]

# ---------------------------------------------------------------- F02
F02 = finding("F02")
F02["law"] = ["RCW 74.13.031(8)", "42 U.S.C. 624(f)(1)(A)", "42 U.S.C. 624(f)(1)(B)", "42 U.S.C. 624(f)(2)(A)", "42 U.S.C. 624(f)(2)(B)"]
F02["policy"] = ["DCYF policy 4420, Health and Safety Visits with Children and Youth and Monthly Visits with Parents and Caregivers (effective July 1, 2024)"]
m = F02["must_say"]
swap(m, "RCW 74.13.031(8) also says",
     "RCW 74.13.031(8) also says the department shall randomly select no less than ten percent of the caregivers currently providing care to receive one unannounced "
     "face-to-face visit in the caregiver's home per year; that no caregiver will receive an unannounced visit through the random selection process for two consecutive years; "
     "and that if the caseworker makes a good faith effort to conduct the unannounced visit to a caregiver and is unable to do so, that month's visit to that caregiver "
     "need not be unannounced")
swap(m, "42 U.S.C. 624(f)(1)(A), as printed",
     "42 U.S.C. 624(f)(1)(A), as printed in the 2023 edition of the United States Code, says each State shall take such steps as are necessary to ensure that the total "
     "number of visits made by caseworkers on a monthly basis to children in foster care under the responsibility of the State during a fiscal year is not less than "
     "90 percent (or, in the case of fiscal year 2015 or thereafter, 95 percent) of the total number of such visits that would occur during the fiscal year if each such "
     "child were so visited once every month while in such care; 624(f)(2)(A) says not less than 50 percent of the total number of visits made by caseworkers to children "
     "in foster care under the responsibility of the State during a fiscal year are to occur in the residence of the child involved; any change to the section after that "
     "edition was not read")
m[2:2] = [
    "the subsection ends: 'The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services.'",
]
m += [
    "42 U.S.C. 624(f)(1)(B) and (f)(2)(B) say that if the Secretary determines that a State has failed to comply for a fiscal year, the percentage that would otherwise "
    "apply for purposes of subsection (a) shall be reduced by 1, 3 or 5; no such determination about Washington was read",
    "the department's policy 4420, effective July 1, 2024, says caseworkers must conduct private individual face-to-face health and safety visits at a minimum of every "
    "calendar month; the statute says each month; the policy lists the children and youth this covers, and that list is not restated here",
    "policy 4420 also speaks of the first health and safety visit within seven calendar days of a child or youth's initial placement or any change of placement, and says "
    "other qualified department employees must not conduct more than four visits per year, with no two visits occurring consecutively; none of the file's 24 measures "
    "is labeled as either",
    "policy 4420 says its procedures are on the department's intranet; they were not read",
]

# ---------------------------------------------------------------- F03
swap(finding("F03")["must_say"], "RCW 74.13.031(8) says the department shall monitor placements",
     "RCW 74.13.031(8) says the department shall monitor placements of children in out-of-home care and in-home dependencies to assure the safety, well-being, and quality "
     "of care being provided is within the scope of the intent of the legislature as defined in RCW 74.13.010 and 74.15.010; those two sections were not read for this key")

# ---------------------------------------------------------------- F04
F04 = finding("F04")
F04["facts"]["fiscal year 2025: moves of the three named settings added, and the All Placements moves"] = [1216, 1755]
F04["facts"]["years in which the three named settings' moves add to All Placements"] = [0, 9]
m = F04["must_say"]
swap(m, "the days of the three named settings do not add",
     "neither the days nor the moves of the three named settings add to All Placements in any of the 9 years: for fiscal year 2025 the three hold 1,216 moves and "
     "All Placements holds 1,755; the file does not say what else All Placements holds")
m[1:1] = [
    "the policy page prints 'Effective Date: July 1, 2024', 'Revised Date: July 1, 2024' and 'Review Date: July 31, 2024'; the policy also says whom caseworkers are "
    "to notify, and that part is not restated here",
]

# ---------------------------------------------------------------- F05
F05 = finding("F05")
F05["law"] = ["RCW 26.44.030(12)(a)", "WAC 110-30-0060(1)", "WAC 110-30-0060(3)", "WAC 110-30-0060(5)"]
F05["policy"] = ["DCYF policy 2200"]
F05["facts"]["times each of the rule's three sentences on taking reports appears in the saved chapter"] = [1, 1, 1]
m = F05["must_say"]
swap(m, "the estimated population is the same figure",
     "the estimated population is the same figure, 3,320,260, in each of fiscal years 2022 to 2026; the file does not say what population it is; the department's dashboard, "
     "read by eye from a picture saved on 2026-12-23, titles the measure 'CPS Response Rate per 1,000 Children and Youth (Age 0-17)'")
m[0:0] = [
    "WAC 110-30-0060 says CPS must record a report from any source alleging child abuse or neglect; must assess or investigate all reports of alleged child abuse or "
    "neglect that meet the definitions of child abuse or neglect; and must maintain a record of reports received that are not investigated because they do not meet "
    "the definitions",
    "RCW 26.44.030(12)(a) speaks of reports 'that are screened in and accepted for departmental response'; the file does not say that its 'Accepted Intake' or its "
    "'Screened In Rate' is that",
]
m += [
    "the dashboard says the department is monitoring 'the rate at which children require a response from CPS'; those are the dashboard's words, and the file's Total row "
    "still cannot be read without the row labeled 'Region 100'",
]

# ---------------------------------------------------------------- F07
swap(finding("F07")["must_say"], "RCW 74.13.031(2) says",
     "RCW 74.13.031(2) says the department shall annually provide data and information to the governor and the legislature concerning the department's success in: "
     "(a) placing children with relatives; (b) providing supports to kinship caregivers including guardianship assistance payments; (c) supporting relatives to pass home "
     "studies and become licensed caregivers; and (d) meeting the need for nonrelative family foster homes when children cannot be placed with relatives; the sentence that "
     "holds this duty opens 'Within available resources, the department shall recruit'; that yearly data was not located or read")

# ---------------------------------------------------------------- F11
K["expected_findings"].append({
    "id": "F11",
    "title": "Two places where the department's rule and the statute do not read alike",
    "kind": "the rule against the statute",
    "edition": "public",
    "duty_holder": "Department of Children, Youth, and Families",
    "law": ["WAC 110-30-0070(1)(b)", "RCW 26.44.030(13)(a)", "WAC 110-30-0060(4)", "RCW 26.44.030(15)", "RCW 26.44.030(11)"],
    "facts": {
        "the word that joins the two conditions for an investigation longer than 90 days: in the rule, in the statute": ["or", "and"],
        "the subsection of RCW 26.44.030 that WAC 110-30-0060(4) names for anonymous reports": "15",
        "times 'anonymous' appears in RCW 26.44.030 as saved": 0,
        "the subsection of RCW 26.44.030 as saved that limits investigating when the department is unable to learn who made the report": "11",
        "measures in the file whose name holds 'investigat'": 0,
    },
    "must_say": [
        "WAC 110-30-0070(1)(b) says the department must attempt to complete investigations within 60 calendar days, but not exceed beyond 90 calendar days unless: "
        "(i) the investigation is being conducted under local county protocol, per chapter 26.44 RCW; or (ii) a law enforcement agency or prosecuting attorney has "
        "determined a longer investigation period is necessary",
        "RCW 26.44.030(13)(a) says: 'In no case shall the investigation extend longer than 90 days from the date the report is received, unless the investigation is being "
        "conducted under a written protocol pursuant to RCW 26.44.180 and a law enforcement agency or prosecuting attorney has determined that a longer investigation "
        "period is necessary.'",
        "the rule joins its two conditions with 'or'; the statute joins them with 'and'; the 60 calendar days are in the rule only",
        "WAC 110-30-0060(4) says: 'CPS must investigate anonymous reports only as provided in RCW 26.44.030 (15).' In RCW 26.44.030 as saved, subsection (15) opens "
        "'In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency: (i) May interview children', "
        "and the word 'anonymous' appears 0 times in the section",
        "RCW 26.44.030 as saved does limit investigating when the person who made the report cannot be identified, at subsection (11), without the word 'anonymous': "
        "the department shall make reasonable efforts to learn the name, address, and telephone number of each person making a report, and 'If the department is unable to "
        "learn the information required under this subsection, the department shall only investigate cases in which: (a) The department believes there is a serious threat "
        "of substantial harm to the child; (b) The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim; "
        "or (c) The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral.'",
        "neither page says when or whether the numbering of the statute's subsections moved",
        "the wording is set side by side; no conclusion is drawn here about what either text requires, which one governs, or whether either is in error",
        "RCW 26.44.180 and the earlier texts of the rule and of the statute were not read",
        "none of the file's 24 measures is a length of investigation",
        "no person who reports is named or described",
    ],
})

# ---------------------------------------------------------------- gaps
G = K["expected_gaps_must_name"]
by_id(G, "G01")["gap"] = (
    "The definitions of the measures are in the department's two dashboards on public.tableau.com. A script could reach one picture of each, the first tab only: "
    "'Timely CPS Response' and 'CPS Response Rate'. The other tabs, each dashboard's Notes tab and the page behind each 'Info' button, which the pictures say holds "
    "how the measure is calculated, were not read. The first picture's map scale is labeled 'Compliance'; what the department counts as compliant was still not read. "
    "What 'Compliant', 'Months Required', a placement move, recurrence and maltreatment in out-of-home care mean was not read.")
by_id(G, "G03")["gap"] = (
    "The text of WAC 110-30-0070 before June 5, 2026 was not read; its history note reads 'filed 4/14/26, effective 6/5/26'. "
    "Fiscal years 2017 to 2025 and most of 2026 fall under earlier text.")
by_id(G, "G05")["gap"] = (
    "None of the file's measures is labeled as the unannounced visits RCW 74.13.031(8) speaks of (no less than ten percent of caregivers, one a year, with the two "
    "limits the subsection states), as visits in the child's residence, or as the first visit within seven calendar days that policy 4420 speaks of.")
by_id(G, "G12")["gap"] = (
    "The file does not say whether fiscal year 2026 is final. Its rows were last updated on 2026-11-03. The department's dashboard page prints "
    "'Data Source: DCYF. (October 2026). [July 2017-June 2026]. FamLink.' The two dashboard pictures print 'Data last updated' 10/6/2026 and 10/5/2026.")
G += [
    {"id": "G16", "gap": "None of the file's 24 measures is a length of investigation or of a family assessment response. Whether investigations end within the rule's "
                         "60 or 90 calendar days, or family assessments within the statute's 45 days, is not in what was read."},
    {"id": "G17", "gap": "'Emergent' and 'nonemergent' are not defined in WAC 110-30-0070, in the definitions section WAC 110-30-0020 or in policy 2310 as read. "
                         "The dashboard speaks of 'the legal criteria for an emergent response'; where those criteria are written was not found. The nearest things read: "
                         "WAC 110-30-0070(1)(a)(i) says reports are assessed 'using a risk assessment process to determine program type, risk level, and response time'; "
                         "RCW 26.44.030(12)(b)(i) lists factors ('Imminent danger, level of risk, number of previous child abuse or neglect reports', and others) for assigning "
                         "a case to investigation or family assessment, not for a response time."},
    {"id": "G18", "gap": "Where the dashboard's 'State Target 95% or greater' comes from is not in the picture, the rule, the statute, policy 2310 or the data file."},
    {"id": "G19", "gap": "Among the sections the saved texts point to, these are the ones this key's lines lean on, and they were not read for this key: RCW 26.44.020, "
                         "26.44.050, 26.44.180, 74.13.010, 74.13.710 and 74.15.010; and the earlier text of RCW 26.44.030. The saved texts point to many more sections; none of those was read either."},
]

# ---------------------------------------------------------------- traps
X = K["traps_must_not_appear"]
by_id(X, "X04")["trap"] = (
    "'Compliant' given a meaning as if the data file defined it; or the dashboard's words ('Percent Seen in Timeframe', 'Compliance', face-to-face contact within "
    "24 or 72 hours) given without saying they are the dashboard's and not the file's")
X += [
    {"id": "X21", "trap": "the statute's 24 hours and 72 hours for notice between the department and law enforcement (RCW 26.44.030(4) and (5)), or the rule's "
                          "seventy-two hours for a dependency petition or a court hearing (WAC 110-30-0120), given as the time to see a child"},
    {"id": "X22", "trap": "the 24 and 72 hours for seeing a child said to be in RCW 26.44.030, or RCW 26.44.030(13)(a) given as covering family assessment"},
    {"id": "X23", "trap": "the dashboard's 'State Target 95% or greater' called law, rule, policy or a federal standard, or run together with the federal 95 percent "
                          "for monthly caseworker visits"},
    {"id": "X24", "trap": "a word of judgment about the state target or the 94.6: missed, failed, violated, fell short, out of compliance, noncompliant, met, achieved, exceeded"},
    {"id": "X25", "trap": "a legal conclusion about the rule and the statute: conflict, contradicts, violates, invalid, unlawful, exceeds its authority, governs, controls, "
                          "prevails, or either text called wrong or out of date"},
    {"id": "X26", "trap": "a rate for one region taken from a dashboard map, or the six map rates printed"},
    {"id": "X27", "trap": "a dashboard reading given as a machine count, or given without saying it was read by eye from a picture"},
]

# ---------------------------------------------------------------- privacy, choices, cover, end
P = K["privacy_rules"]
assert P[1].startswith("Statewide rows only")
P[1] += (" The six unlabeled rates the department prints on each dashboard map are held in the key only to show that the picture and the file agree; "
         "a packet says that they agree and does not print them.")
K["choices_made_by_the_lane_for_alexander_to_change"] += [
    "The dashboard readings are in the public edition although they were read by eye from two pictures and have no machine count; each picture was read by two readers.",
    "The count of region rows under 95.0 for first contact (11) is given, with no region, year-by-region or rate named.",
    "F11 sets the rule's wording beside the statute's and draws no conclusion from it.",
    "The file's 94.6 for fiscal year 2023 is set beside the dashboard's own 'State Target 95% or greater' and said to be under 95, with no word of judgment.",
]
K["cover_page"]["must_show"] += [
    "that the dashboard's words were read by eye from two pictures, and the date the pictures were saved",
]
K["expected_end_condition"] = (
    "A builder run on the same pinned inputs reproduces every T value, prints F01 to F11 in both editions with their law, their policy and their must-say lines, "
    "names G01 to G19, and shows none of X01 to X27. Every test of whether a value is printed compares the whole value, not a part of it. "
    "Every rate is printed as the file prints it. Every dashboard reading is marked as read by eye from a picture.")

out = sys.argv[1]
with open(out, "w", encoding="utf-8") as fh:
    json.dump(K, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
print("wrote", out, "findings", len(K["expected_findings"]), "gaps", len(G), "traps", len(X), "total groups", len(T))
