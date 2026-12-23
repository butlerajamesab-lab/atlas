#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json from v0.1 and the changes typed below.

v0.2 widens one word test after the 39 pinned sections of chapter 74.15 RCW were searched again on 2026-12-23,
before any builder code for this part existed. Nothing in v0.1 is removed; v0.1 stays in this folder as merged.

1. F01 and T03. v0.1 counted 'roster', 'directory', 'website' and 'publish'. It did not count 'list' or 'public'.
   A word beginning 'list' appears twice. RCW 74.15.040: "The department shall maintain a list of applicants
   through which placement may be undertaken." That is a list of people applying to be a foster family home; the
   section does not say it is public. RCW 74.15.325: criteria "as listed in subsection (2) of this section",
   which is about accreditation criteria. (The value first typed here was 1; the second count found the second
   place, and the key was corrected before anything was built from it.) The chapter uses 'public' five times (public agencies, a public or tribal agency,
   public high schools); none is about making a record public. Both counts, one more law cite, two must-say
   lines and trap X17 are added. F01's title and its other lines are unchanged.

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
               "v0.1 was merged on Alexander's word on 2026-12-23 (07:25 UTC); v0.2 widens one word test in the licensing chapter "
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

open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(K, indent=1, ensure_ascii=False) + "\n")
