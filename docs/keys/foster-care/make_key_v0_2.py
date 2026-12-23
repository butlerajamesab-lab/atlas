#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_COURTS_KEY_v0.2.json from v0.1 and the changes typed below.

v0.2 restates three items after the pinned law was read again, sentence by sentence, on 2026-12-23,
before any builder code existed. Nothing in v0.1 is removed; v0.1 stays in this folder as merged.

1. F08. v0.1's title said "The law requires a count of who had a lawyer". The pinned sections say less:
   RCW 26.09.231 says the parties shall file the residential time summary report, and RCW 26.18.230 says the
   Administrative Office of the Courts shall develop the form and that the form must record the representation
   status of the parties. Neither section says who must publish a count or how often. The title and one
   must-say line are restated, and a trap is added.
2. F02. The notes printed under RCW 13.34.100 carry the legislature's own finding from 2017 (2017 c 99 s 1):
   courts must be notified of a removal, and "there is no requirement that a county must act on that
   information". It is added to what F02 must say.

3. F10. The docket's public rows count complaints, not judges, cases or sanctions: the eight dismissed rows and
   the three public rows add up to the 1,037 complaints disposed. v0.1's fact labels ("public admonishments: 2")
   could be read as two admonishments. The labels are restated, one must-say line and a trap are added.

This script reads no source file. The second count is foster_care_courts_key_recount_v2_additions.py.

Run:  python3 -I make_key_v0_2.py
"""
import json
import os

here = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(here, "WA_FOSTER_CARE_COURTS_KEY_v0.1.json")))

K["key_version"] = "0.2"
K["status"] = ("answer key for the Washington proof set of the foster care lane, first part: courts, guardians ad litem "
               "and mandated reporting; v0.1 was merged on Alexander's word on 2026-12-23 (05:26 UTC); v0.2 restates three "
               "items from the pinned law and was written before any builder code")
K["decided"].append({"when": "2026-12-23T05:26Z", "who": "Alexander (decision card)",
                     "what": "Merge the courts and guardians answer key (Atlas pull request 209)."})
K["changed_since_v0_1"] = [
    "F08 title and one must-say line restated: the pinned sections require the form in each case and that it record who had a lawyer; they do not say who must publish a count or how often. Trap X19 added.",
    "F02 gains one must-say line: the legislature's 2017 finding printed under RCW 13.34.100.",
    "F10 fact labels restated: the docket's public rows count complaints closed, not judges, cases or sanctions. One must-say line and trap X20 added.",
    "T01 gains one item, T10 gains two and T15 gains one, each counted again from the pinned files.",
]

T = K["expected_totals"]
T["T01_background_record"]["dependency_RCW_13.34.100"]["legislature_2017_finding_says_no_requirement_that_a_county_act"] = True
T["T10_who_had_a_lawyer"]["law_form_developed_by_the_administrative_office_of_the_courts"] = True
T["T10_who_had_a_lawyer"]["words_about_publishing_a_count_in_the_two_sections"] = 0

T["T15_conduct_commission_2025"]["dismissed_rows_plus_public_rows_equal_total_disposed"] = True

F = {f["id"]: f for f in K["expected_findings"]}
F["F10"]["facts_in_v0_1"] = dict(F["F10"]["facts"])
for old, new in (("public admonishments", "complaints closed by public admonishment"), ("public reprimands", "complaints closed by public reprimand"),
                 ("recommended removals sent to the Supreme Court", "complaints closed by a recommended removal sent to the Supreme Court")):
    F["F10"]["facts"][new] = F["F10"]["facts"].pop(old)
F["F10"]["must_say"].insert(0, ("the docket counts complaints, not judges, cases or sanctions: its dismissed rows and its public rows add up to "
                                "the 1,037 complaints disposed"))
F["F08"]["title_in_v0_1"] = F["F08"]["title"]
F["F08"]["title"] = "Each case's form must say who had a lawyer; the last published count is from 2016"
F["F08"]["facts"]["times annual, publish, legislature, compile or transmit appear in RCW 26.09.231 and 26.18.230"] = 0
F["F08"]["must_say"].insert(0, ("RCW 26.09.231 says the parties shall file the form and RCW 26.18.230 says the form must record the "
                                "representation status of the parties; neither section says who must publish a count or how often"))
F["F02"]["must_say"].append(("the legislature's 2017 finding, printed in the notes under RCW 13.34.100, says courts must be notified "
                             "when a guardian ad litem is removed from a county's registry and that there is no requirement that a "
                             "county must act on that information"))

K["traps_must_not_appear"].append({"id": "X19", "trap": ("a statement that the law requires the courts to publish a count of who had a lawyer "
                                                          "(the pinned sections require the form, not a publication)")})
K["traps_must_not_appear"].append({"id": "X20", "trap": "the 2025 public-case rows (2, 7, 10) stated as a number of judges, cases or sanctions"})
K["expected_end_condition"] = K["expected_end_condition"].replace("X01 to X18", "X01 to X20")

with open(os.path.join(here, "WA_FOSTER_CARE_COURTS_KEY_v0.2.json"), "w") as f:
    json.dump(K, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("totals", len(T), "findings", len(K["expected_findings"]), "gaps", len(K["expected_gaps_must_name"]), "traps", len(K["traps_must_not_appear"]))
