#!/usr/bin/env python3
"""Writes WA_GUARDIAN_AD_LITEM_KEY_v0.3.json from v0.2 plus the typed changes below.

Version 0.3 is the correction after a second reader read Whatcom County's policy and local court rules on their
own and then compared their answers with key v0.2. Every count matched. Ten differences were in what the
findings said or left out. Each was checked against the documents and the pinned law; all ten hold and are
corrected here. Every v0.2 total is carried forward unchanged. No row is deleted; rows that change are listed
in "changes_from_v0_2" with their old text.

This script opens no source file; it opens only the v0.2 key beside it. The independent recount reads the sources.

Run:  python3 -I make_key_gal_v0_3.py
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.2.json"), encoding="utf-8"))
changes = []


def row(part, ident):
    hit = [r for r in K[part] if r["id"] == ident]
    assert len(hit) == 1, ident
    return hit[0]


def change(part, ident, field, new, why):
    r = row(part, ident)
    changes.append({"id": ident, "field": field, "was": copy.deepcopy(r.get(field)), "why": why})
    r[field] = new


F, G, X = "expected_findings", "expected_gaps_must_name", "traps_must_not_appear"

K["key_version"] = "0.3"
K["status"] = ("answer key for the Washington proof set of the guardian ad litem lane; Whatcom County is the first "
               "county example, with its guardian ad litem policy and local court rules read by two readers; no "
               "builder exists yet and no packet has been built from this key")
K["decided"].append({"when": "2026-12-23T09:08Z", "who": "Alexander (project thread)", "exact_words": "merge.",
                     "what": ("Key v0.2 (Atlas pull request 223) merged on his word. He had been told that no second "
                              "reader had read the two documents yet; the second reading came back one minute later.")})

# ---------------------------------------------------------------- new counted values
K["expected_totals"]["T14_whatcom_second_reading_additions"] = {
    "policy_first_order_form_word_maximum": 1,
    "policy_retainer_order_form_word_maximum": 0,
    "policy_total_amount_at_the_discretion_of_the_court": True,
    "policy_prints_county_shall_bear_the_cost": False,
    "statute_who_pays_sentence_is_in_subsection": "1",
    "local_rule_WCSPR_94.01_words": {"maximum": 0, "per hour": 0, "hourly": 0, "rate": 0, "scale": 0, "retainer": 0},
    "local_rules_whole_document_words": {"agreement by the parties": 0, "additional court review": 0},
    "statute_13.34.100_2_another_party_or_employee_shall_not_be_appointed": True,
    "GALR_7_opening_by_or_against_guardians_or_court_visitors_titles_11_13_26": True,
    "GALR_7_word_month": 0,
    "GALR_7_adopted_effective": "November 27, 2001",
    "WCGAL_7.1_administers_complaints_about_guardians_ad_litem": True,
    "grievance_section_words": {"court visitor": 0, "CV": 1, "made by": 0, "registry": 7},
    "WCGAL_7.3_investigation_begins_when_notice_sent_to_committee": True,
    "WCGAL_7.4_removal_may_apply_to_each_registry_at_discretion_of_the_committee": True,
    "policy_WCO_9.01_registry_within_sole_discretion_of_committee_and_or_bench": True,
    "policy_WCO_9.02_G_last_sentence_stops_at": "after review of a complaint or",
    "policy_WCO_9.01_shall_not_have_been_convicted_of_a_felony": True,
    "policy_word_felony": 2,
    "statute_26.12.175_3_upon_appointment_shall_provide_the_parties": True,
    "statute_13.34.100_upon_appointment_shall_provide_the_parties": True,
    "local_rule_WCSPR_98.16_d_8_heading": "Lay Guardian Training",
    "local_rule_WCSPR_98.16_d_10_heading": "Appointment of Guardians ad Litem and Court Visitors",
    "policy_pdf_producer": "Adobe Acrobat (64-bit) 26 Paper Capture Plug-in",
}

# ---------------------------------------------------------------- findings that change
change(F, "F13", "says", row(F, "F13")["says"] + (
    " The clock: 7.6 counts 'of the date of receipt of the written complaint'; 7.3 says 'The Committee's "
    "investigation begins on the date that the Notice of Complaint is sent to all Committee members', and gives "
    "the guardian 'ten (10) business days' to respond. The rules do not say how those fit inside 25 days. The "
    "local rule also sets a filing deadline, 'within six (6) months of the court's discharge of the Guardian ad "
    "Litem'; the statewide rule prints no filing deadline."),
       "Second reading, difference 10: the clock and the six months were not set beside the limits.")

change(F, "F14", "says", row(F, "F14")["says"] + (
    " The statewide rule opens with grievances 'made by or against guardians ad litem or court visitors under "
    "Titles, 11, 13, and 26 RCW' and prints 'Adopted effective November 27, 2001'. The local rules' first rule says "
    "the committee 'will administer complaints about Guardians ad Litem'; they have no words for a grievance made "
    "by a guardian, and 'court visitor' appears 0 times ('CV' once, in 'the GAL/CV involved case'). Every outcome "
    "in rules 7.4 and 7.7 acts on 'the registry', and the policy says the registries 'shall not include any "
    "Voluntary Guardian ad Litem or CASA programs'. The same local rules name a CASA program of the court's own "
    "(F15). So the documents do not show what the committee can do about a guardian ad litem in a dependency case."),
       "Second reading, differences 4 and 5: the statewide rule's opening was not tested, and F14 did not point to the county's own CASA rule.")
row(F, "F14")["see_also"] = "F15, F19"
row(F, "F14")["basis"] = row(F, "F14")["basis"] + ["GALR 7, opening sentence and adoption line", "Policy WCO 9.02 B", "Local rules WCJuCR 2.4"]

change(F, "F15", "says", row(F, "F15")["says"] + (
    " The statute sentence the rule tracks is RCW 13.34.100(2): 'If the court does not have available to it a "
    "guardian ad litem program with a sufficient number of volunteers, the court may appoint a suitable person to "
    "act as guardian ad litem for the child under this chapter. Another party to the proceeding or the party's "
    "employee or representative shall not be so appointed.' The rule's 'who may be a judicial employee' is shown "
    "beside that second sentence. For private-pay cases the policy says 'employees of Whatcom County Superior Court "
    "are not eligible to take private-pay Whatcom County Guardian Ad Litem cases'; that covers a different kind "
    "of case."),
       "Second reading, differences 3 and 10: the finding rested on subsection (3) only and left out subsection (2).")
row(F, "F15")["basis"] = row(F, "F15")["basis"] + ["RCW 13.34.100(2)", "Policy WCO 9.03 B"]
change(F, "F15", "does_not_show", row(F, "F15")["does_not_show"] + (
    " That 'a judicial employee' conflicts with the statute's bar on a party's employee: the two sentences are "
    "shown together and nothing read says the court is a party."),
       "Second reading, difference 3.")

change(F, "F16", "says", row(F, "F16")["says"] + (
    " The statute's words on the background record are different: 'Upon appointment, the guardian ad litem, "
    "court-appointed special advocate program or guardian ad litem program, shall provide the parties or their "
    "attorneys with a copy of the background information record' (RCW 26.12.175(3)). One item of that record is "
    "'The names of any counties in which the person was removed from a guardian ad litem registry pursuant to a "
    "grievance action'. The policy puts 'any complaints received' in the file that is not public."),
       "Second reading, difference 9: 'upon request' was not set beside the statute's 'Upon appointment ... shall provide'.")
row(F, "F16")["basis"] = row(F, "F16")["basis"] + ["RCW 26.12.175(3)"]
change(F, "F16", "does_not_show", row(F, "F16")["does_not_show"] + (
    " That parties are not given the background record on appointment: the policy's 'upon request' is about the "
    "application form, resume and certificates, and the statute's duty sits on the guardian or the program."),
       "Second reading, difference 9.")

change(F, "F17", "title", "Whatcom County: what the policy says about screening (two standards printed)",
       "Second reading, difference 8: the title said 'stricter', which is more than the text supports.")
change(F, "F17", "says", row(F, "F17")["says"] + (
    " Three paragraphs on, the same section prints a second standard: 'The applicant should be of high moral "
    "character, shall not have been convicted of a felony, and shall not have any of the following within the last "
    "twenty (20) years'. So the policy prints both 'criminal conviction (including any deferred or no-contest)' and "
    "'a felony'. It also says inclusion on a registry 'is within the sole discretion of the Guardian ad Litem "
    "committee and/or Whatcom County Superior Court Bench'."),
       "Second reading, difference 8: only one of the policy's two standards was quoted.")
change(F, "F17", "does_not_show", row(F, "F17")["does_not_show"] + " Which of the two printed standards is applied.",
       "Second reading, difference 8.")

change(F, "F18", "says", row(F, "F18")["says"] + (
    " The retainer form of the order prints no maximum. After the forms the policy says 'The total amount awarded "
    "shall be at the discretion of the court after the guardian ad litem/investigator/lawyer files an itemized "
    "statement of time with the court'. The words about a maximum are in the policy only: the one local court rule "
    "on these guardians, WCSPR 94.01, prints no rate, no maximum and no fee scale. The policy's citation 'RCW "
    "26.12.175(d)' is as printed; the statute's who-pays paragraph is 26.12.175(1)(d), and the policy does not "
    "print that paragraph's sentence 'If both parents are indigent, the county shall bear the cost'."),
       "Second reading, differences 1, 2 and 10: the retainer form's missing maximum and where the words sit were not said.")
change(F, "F18", "does_not_show",
       ("What any family was charged, or that anyone was jailed. Whether the order language squares with the statute: "
        "the statute says the court 'shall specify the maximum amount the guardian ad litem or investigator under this "
        "title may charge without additional court review and approval', and that the section 'shall apply except as "
        "provided by local court rule'. The county's words are in a court policy, not in a local court rule, and "
        "whether a court policy counts as a local court rule is not said in anything pinned. So that exception is not "
        "given here as a reason. Whether a fee scale for indigent cases was adopted: none was found in the two "
        "documents read. The two order forms themselves are unread (G01)."),
       "Second reading, difference 1: the key had used 'except as provided by local court rule' as the reason. The same sentence was misapplied in F09 before v0.1 was merged.")

K[F].append(
    {"id": "F19", "title": "Whatcom County: who removes a guardian from the registry is printed three ways",
     "says": ("Local rule WCGAL 7.4 b): the committee may 'recommend to the Presiding Judge that the court suspend or "
              "remove the Guardian ad Litem from the registry', and the same paragraph ends 'the suspension or removal "
              "may apply to each registry the Guardian ad Litem is listed on, at the discretion of the Committee'. "
              "Policy WCO 9.02 G: 'A person may be removed or suspended for cause after a review by the Guardian ad Litem "
              "Advisory Committee. A GAL may be immediately suspended by the Superior Court Administrator in case of "
              "emergency'. Policy WCO 9.01 F: inclusion or maintenance on a registry 'is within the sole discretion of "
              "the Guardian ad Litem committee and/or Whatcom County Superior Court Bench'. The policy's only sentence "
              "on reviewing conduct after a complaint stops mid-way, as published: 'or upon request of the Superior "
              "Court Administrator after review of a complaint or'."),
     "basis": ["Local rules WCGAL 7.4 b) (page 54)", "Policy WCO 9.02 G (pages 8 and 9)", "Policy WCO 9.01 F (page 7)"],
     "totals": ["T12", "T13", "T14"], "visibility": "public", "see_also": "F13, F14",
     "does_not_show": ("Who decides in practice, or that the three texts conflict: a recommendation to the Presiding "
                       "Judge and a committee's discretion can both be true. What the unfinished sentence was meant "
                       "to say. Whether anyone was removed or suspended: no count is public (G06).")})

# ---------------------------------------------------------------- gaps and traps
change(G, "G18", "gap",
       ("Both documents have now been read in full by a second reader, who found no other rule on grievances or on who "
        "pays a guardian ad litem in the 74 pages of local rules the lane had only searched. The policy prints no "
        "adoption date in its text. 'Policy update 2019' is the start of the file name the county's site served; the "
        "copy in project files is named whatcom_33851_GAL-POLICY.pdf, and its own details say created 2019-08-27 and "
        "changed 2026-06-05. That file was last written by Adobe Acrobat's Paper Capture plug-in, a text recognition "
        "tool, and its page pictures are blank, so the words a reader sees are the text layer itself. If recognition "
        "misread a paper original, the county's published file carries the misreading and nothing pinned can show it. "
        "Three of its fourteen pages (8, 9, 12) were compared with the rendered page. The policy's WCO 9.02 G ends in "
        "an unfinished sentence."),
       "Second reading, differences 7 and 10: the file name was misdescribed, the unfinished sentence was not said, and how the policy's text layer was made was not said.")
K[G].append({"id": "G19", "gap": ("The local rules' own pointer for minor guardianship guardians ad litem reads 'WCSPR 98.16 "
                                 "(d)(8)'. In the rules, (d)(8) is 'Lay Guardian Training' and the appointment paragraph is "
                                 "(d)(10). Title 11 is outside this version (G10); the pointer is carried as printed in T12.")})
K[X] += [
    {"id": "X28", "trap": ("'Except as provided by local court rule' given as the reason Whatcom County's order language on the "
                           "fee maximum is allowed. The words are in a court policy; the local court rule prints no rate or "
                           "maximum (same error class as X18).")},
    {"id": "X29", "trap": "The policy's screening called stricter than the statute, or 'any conviction bars a guardian' without the policy's second sentence, 'shall not have been convicted of a felony'."},
    {"id": "X30", "trap": "A statement that Whatcom County's grievance rules cover, or do not cover, guardians ad litem in dependency cases. The documents do not show it either way (F14)."},
    {"id": "X31", "trap": "A statement that a judicial employee may not serve as guardian ad litem under RCW 13.34.100(2), or that the local rule breaks it. The two sentences are shown together; nothing read says the court is a party."},
]

K["corrected_after_second_reading"] = {
    "when": "2026-12-23",
    "why": ("A second reader read both Whatcom County documents in full on their own, wrote their answers, then compared "
            "them with key v0.2. Every count and every quoted passage they checked matched. Ten differences were in what "
            "the findings said or left out. Each was checked against the documents and the pinned law; all ten hold. "
            "Key v0.2 had been merged one minute before the reading arrived, so the correction is this new version."),
    "second_readers_report": "second-reader/gal-key-v0.2-whatcom-check-2026-12-23.md (project files)",
    "differences": [
        {"n": 1, "rows": ["F18", "X28"], "what": "F18 used 'except as provided by local court rule' as a reason; the county's words are in a policy, and the local rule prints no rate or maximum."},
        {"n": 2, "rows": ["F18"], "what": "The retainer order form prints no maximum; 'total amount ... at the discretion of the court' was left out."},
        {"n": 3, "rows": ["F15", "X31"], "what": "RCW 13.34.100(2), the sentence the local rule tracks, and its bar on a party's employee were not in the key."},
        {"n": 4, "rows": ["F14", "X30"], "what": "GALR 7's opening (by or against; court visitors; Titles 11, 13, 26) was not tested; outcomes act on a registry that excludes CASA programs."},
        {"n": 5, "rows": ["F14"], "what": "F14 did not point to the county's own rule naming a CASA program (F15)."},
        {"n": 6, "rows": ["F19"], "what": "Who removes: rule 7.4 b), policy 9.02 G and policy 9.01 F were not set together."},
        {"n": 7, "rows": ["F19", "G18"], "what": "Policy 9.02 G's last sentence stops mid-way; not said."},
        {"n": 8, "rows": ["F17", "X29"], "what": "The policy prints two conviction standards; the key quoted one and its title said 'stricter'."},
        {"n": 9, "rows": ["F16"], "what": "The policy's 'upon request' was not set beside RCW 26.12.175(3) 'Upon appointment ... shall provide'."},
        {"n": 10, "rows": ["F13", "F14", "F15", "F18", "G18", "G19"], "what": "Smaller: 26.12.175(d) against (1)(d); the (d)(8) pointer; six months against no deadline in GALR 7; the clock inside 25 days; the 2001 adoption date; the file name; court employees."},
    ],
    "one_point_stated_differently_from_the_report": (
        "The report says the policy's text layer 'was made by machine reading of a scan'. What is pinned shows the file "
        "was last written by Acrobat's text recognition plug-in and that its page pictures are blank; it does not show "
        "whether the words were recognised from paper or were digital to begin with. G18 says what is known and what "
        "is not."),
    "not_read_by_the_second_reader": ["RCW 13.34.030, GR 29 and GR 7 (none is pinned)", "whether RCW 11.88.090 or chapter 26.10 RCW is in force",
                                      "eleven of the policy's fourteen pages against the rendered page", "the five other county documents",
                                      "traps X01 to X20 and totals T01 to T11 again", "the recount scripts (they recounted by search)",
                                      "this correction (v0.3) itself"],
}
K["changes_from_v0_2"] = {
    "added": {"totals": ["T14"], "findings": ["F19"], "gaps": ["G19"], "traps": ["X28", "X29", "X30", "X31"]},
    "changed_rows": changes,
    "carried_forward_unchanged": "T01 to T13; every other finding, gap and trap; the privacy rules; the lane rules; the pinned input list.",
    "deleted": [],
}
K["expected_end_condition"] = ("A packet built from this key shows T01 to T14 with these values, F01 to F19 with their "
                               "'does not show' lines, G01 to G19 by name, and none of X01 to X31. A later key version adds "
                               "the five county documents still unread and the other counties, each before any finding "
                               "about it is stated.")

with open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.3.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(K, indent=1, ensure_ascii=False) + "\n")
print("wrote WA_GUARDIAN_AD_LITEM_KEY_v0.3.json")
