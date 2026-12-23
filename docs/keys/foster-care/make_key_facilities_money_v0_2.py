#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json from v0.1 and the changes typed below.

v0.2 widens one word test and corrects one count after the 39 pinned sections of chapter 74.15 RCW were searched again on 2026-12-23,
before any builder code for this part existed. Nothing in v0.1 is removed; v0.1 stays in this folder as merged.

1. F01 and T03. v0.1 counted 'roster', 'directory', 'website' and 'publish'. It did not count 'list' or 'public'.
   A word beginning 'list' appears twice. RCW 74.15.040: "The department shall maintain a list of applicants
   through which placement may be undertaken." That is a list of people applying to be a foster family home; the
   section does not say it is public. RCW 74.15.325: criteria "as listed in subsection (2) of this section",
   which is about accreditation criteria. (The value first typed here was 1; the second count found the second
   place, and the key was corrected before anything was built from it.) The chapter uses 'public' five times (public agencies, a public or tribal agency,
   public high schools); none is about making a record public. Both counts, one more law cite, two must-say
   lines and trap X17 are added. F01's title and its other lines are unchanged.

2. T01, F02, T06, F08. The contact page's entries were miscounted in v0.1 and are restated (see the comment
   in the code below). This is a correction of the merged key, not a widening.

This script reads no source file. The second count is foster_care_facilities_money_key_recount_v2_additions.py.

Run:  python3 -I make_key_facilities_money_v0_2.py <out.json>
"""
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(here, "WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.1.json"), encoding="utf-8"))

K["key_version"] = "0.2"
K["status"] = ("answer key for the Washington proof set of the foster care lane, second part: agencies, facilities and money. "
               "v0.1 was merged on Alexander's word on 2026-12-23 (07:25 UTC); v0.2 widens one word test in the licensing chapter, corrects the contact page counts, "
               "and was written before any builder code for this part. The courts key (WA_FOSTER_CARE_COURTS_KEY v0.2) is not changed by it.")
K["decided"].append({"when": "2026-12-23T07:25Z", "who": "Alexander (decision card)",
                     "what": "Merge the facilities and money answer key (Atlas pull request 215)."})
K["changed_since_v0_1"] = [
    "T03 gains six items: the counts of 'list' and 'public' in the 39 sections' own text, the sections that hold them, and what the two uses of 'list' are (a list of applicants in RCW 74.15.040; criteria 'as listed' in RCW 74.15.325).",
    "F01 gains two facts, one law cite (RCW 74.15.040) and two must-say lines. Its title and its other lines are unchanged.",
    "Trap X17 added.",
]

T03 = K["expected_totals"]["T03_licensing_chapter"]
T03["word_list"] = 2
T03["sections_with_list"] = ["040", "325"]
T03["s040_list_is_a_list_of_applicants"] = True
T03["s325_listed_is_about_criteria"] = True
T03["word_public"] = 5
T03["sections_with_public"] = ["010", "020", "030"]

F01 = [f for f in K["expected_findings"] if f["id"] == "F01"][0]
F01["law"].append("RCW 74.15.040")
F01["facts"]["times a word beginning 'list' appears"] = 2
F01["facts"]["times 'public' appears"] = 5
F01["must_say"] += [
    "a word beginning 'list' appears twice: RCW 74.15.040 says the department shall maintain a list of applicants through which placement may be undertaken, "
    "which is a list of people applying to be a foster family home, and the section does not say the list is public; "
    "RCW 74.15.325 says criteria 'as listed in subsection (2)', which is about accreditation criteria",
    "the five uses of 'public' are about public and private facilities, public agencies and public high schools; none is about making a record public",
]
K["traps_must_not_appear"].append(
    {"id": "X17", "trap": "the list of applicants in RCW 74.15.040 called a roster of licensed facilities or agencies, or said to be public"})
K["expected_end_condition"] = K["expected_end_condition"].replace("X01 to X16", "X01 to X17")

# 2. T01, F02, T06 and F08: the contact page, counted again from the page's own headings.
#    v0.1 took "the line before a Contact: line" as one entry. Read against the page, that rule is wrong twice over:
#    it misses an entry that has no "Contact:" label (nine of them), and it counts a second contact line under one
#    agency as another entry (three of them, whose "name" was a phone line). The key and its second count shared the
#    rule, so they agreed with each other and were both wrong. v0.1 said 64 and 15 entries, 35 and 50 distinct names
#    and 18 names on both lists.
#    The values below were typed from reading the page section by section: an entry is a heading under a region
#    heading. The second count reads the h3 and h4 headings with its own reader.
T01 = K["expected_totals"]["T01_placing_agency_contact_page"]
T01["entries_by_section"] = {"foster_region_1": 10, "adoption_only_region_1": 3, "foster_region_2": 9, "foster_region_3": 13,
                             "adoption_only_region_3": 1, "foster_region_4": 14, "adoption_only_region_4": 4, "foster_region_5": 13,
                             "adoption_only_region_5": 6, "foster_region_6": 12, "adoption_only_region_6": 3}
T01["entries_foster_sections"] = 71
T01["entries_adoption_only_sections"] = 17
T01["distinct_names_foster_sections"] = 36
T01["distinct_names_adoption_only_sections"] = 17
T01["distinct_names_whole_page"] = 53
T01["entries_marked_tribal_cpa"] = 4
T01["distinct_names_marked_tribal_cpa"] = 4
T01["entries_whose_brackets_hold_the_word_tribal"] = 9
T01["distinct_names_whose_brackets_hold_the_word_tribal"] = 8
T01["times_license_number_or_capacity_appear"] = 0

T06 = K["expected_totals"]["T06_name_only_matches"]
T06["contact_page_names_after_simplifying"] = 53
T06["fy2024_placement_contractor_names_after_simplifying"] = 51
T06["names_on_both"] = 20

F02 = [f for f in K["expected_findings"] if f["id"] == "F02"][0]
F02["facts"] = {
    "regions on the page": 6,
    "entries under the foster care headings": 71,
    "distinct agency names under those headings": 36,
    "entries under the adoption-only headings": 17,
    "distinct agency names on the whole page": 53,
    "entries marked (Tribal CPA)": 4,
    "entries whose brackets hold the word Tribal": 9,
    "times a license number or a capacity is printed": 0,
}
F02["must_say"] = [
    "the page is a contact list for families choosing an agency; it prints no license number, license status or capacity",
    "an agency can be listed in more than one region, so entries are more than agencies: 71 entries, 36 distinct names",
    "an entry is a heading under a region heading, as the page marks it; the page marks one agency as a region-level heading and one region heading as an agency-level heading, and both are read for what they say",
    "agencies are named as the page prints them; the page also prints contact staff, phone numbers and e-mail addresses, which stay in the saved page and are not carried here",
    "the page shows the agencies the department lists on the day it was saved; it is not stated to be every licensed agency",
]
F08 = [f for f in K["expected_findings"] if f["id"] == "F08"][0]
F08["facts"] = {"contact page names after simplifying": 53, "fiscal year 2024 placement contractor names after simplifying": 51, "names on both": 20}
for x in K["traps_must_not_appear"]:
    if x["id"] == "X15":
        x["trap"] = "the name-only match (F08) or any of its 20 pairings in the public edition"
K["traps_must_not_appear"].append({"id": "X18", "trap": "the contact page's entry counts of key v0.1 (64 and 15 entries, 35 and 50 distinct names, 18 names on both lists)"})
K["choices_made_by_the_lane_for_alexander_to_change"].append(
    "Contact staff, phone numbers and e-mail addresses on the contact page are not carried into the packet; agency names and regions are. v0.1 said staff would be named as the page prints them.")
K["changed_since_v0_1"] += [
    "T01 restated: v0.1's rule for an entry on the contact page miscounted (64 and 15 entries; the page has 71 and 17). Entries are now the page's headings under each region heading. Two items added for entries marked Tribal.",
    "F02 facts and must-say lines restated to the corrected counts; contact staff are no longer carried.",
    "T06 and F08 restated with the corrected page names: 53 names, 20 on both lists (v0.1: 50 and 18).",
    "Trap X15 reworded (20 pairings); trap X18 added.",
]
K["expected_end_condition"] = K["expected_end_condition"].replace("X01 to X17", "X01 to X18")

open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(K, indent=1, ensure_ascii=False) + "\n")
