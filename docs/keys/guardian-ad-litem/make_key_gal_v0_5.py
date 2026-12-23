#!/usr/bin/env python3
"""Writes WA_GUARDIAN_AD_LITEM_KEY_v0.5.json from v0.4 plus the typed changes below.

Version 0.5 adds four superior courts whose rules sit on their own county sites (Benton/Franklin, Lewis, Thurston,
Whitman). Alexander allowed those sites on two access cards on 2026-12-23. Spokane's site refuses the machine this
was written on, so one court is still not read. It adds T18 to T21, F26, F27, G26, G27 and X39 to X42, and brings the
counts in F21, F22, F23 and F25 up to 31 courts. T01 to T17 are carried forward unchanged. No row is deleted; every row
that changes is listed in "changes_from_v0_4" with its old text.

Before the merge a second reader read all 31 courts' complaint rules and found eight places that left nearby text out.
Each was checked against the court's file; all eight are corrected here ("corrected_v0_5_before_merge").

This script opens no source file; it opens only the v0.4 key beside it. The independent recount reads the sources.

Run:  python3 -I make_key_gal_v0_5.py
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.4.json"), encoding="utf-8"))
OLD = copy.deepcopy(K)
F, G, X = "expected_findings", "expected_gaps_must_name", "traps_must_not_appear"
changes = []


def row(part, ident):
    hit = [r for r in K[part] if r["id"] == ident]
    assert len(hit) == 1, ident
    return hit[0]


def change(part, ident, field, new, why):
    r = row(part, ident)
    changes.append({"id": ident, "field": field, "was": copy.deepcopy(r.get(field)), "why": why})
    r[field] = new


def swap(part, ident, field, old, new, why):
    """Replace one passage inside a field; the whole old field is recorded."""
    text = row(part, ident)[field]
    assert text.count(old) == 1, (ident, old[:50], text.count(old))
    change(part, ident, field, text.replace(old, new), why)


FOUR = "Four courts were read from their own county sites after v0.4."
SECOND = "The second reader's reading of the 31 courts found that nearby text was left out; checked against the court's file."
REPORT = "second-reader/gal-key-v0.5-check-2026-12-23.md (project files)"

K["key_version"] = "0.5"
K["status"] = ("answer key for the Washington proof set of the guardian ad litem lane; Whatcom County is the first "
               "county example, read by two readers; the local rules of 30 more superior courts are put through the same "
               "tests (26 from the state courts site, four from their own county sites); one court, Spokane, is not read; "
               "a second reader has read the complaint rules of all 31 courts and eight places were corrected; no builder exists and no packet has been built from this key")
K["decided"] += [
    {"when": "2026-12-23T09:47Z and 09:50Z", "who": "Alexander (two access cards)",
     "what": "Allowed the county court sites of Benton/Franklin, Lewis, Spokane, Thurston and Whitman, and then the two newer addresses that Spokane and Whitman forward to."},
    {"when": "2026-12-23T09:55Z", "who": "Alexander (project thread)", "exact_words": "= merge.",
     "what": ("Key v0.4 (Atlas pull request 227) merged on his word. He had been told that no second reader had read it and "
              "when that reading was due.")},
]

# ---------------------------------------------------------------- inputs
K["inputs"]["wa_county_sites"] = {
    "folder": "guardian-ad-litem-lane/wa-counties-2026-12-v1/inputs/county-sites",
    "saved": "the current local rules file of Benton/Franklin, Lewis, Thurston and Whitman, the county page each was linked from, and RECEIPT.tsv, saved 2026-12-23 between 09:48 and 09:52 UTC",
    "refused": "Spokane's site answered with a robot check (HTTP 403). It was not worked around. The refusal is kept beside the files and is in the receipt; it is not a pinned input.",
    "how_read": "All four files have a text layer. Each went through the same word tests as T16, and its guardian complaint rule was read by two readers. No file was read cover to cover.",
}
K["inputs"]["pinned_list"] = "pinned_inputs_gal_v0_5_sha256.txt"
K["inputs"]["pinned_files"] = 72
K["inputs"]["pinned_list_sha256"] = "aadd48e831bf6f9d6196813a6fd61226101e79ce3b0f7fdcd722c7bc861e3889"

# ---------------------------------------------------------------- new counted values
T = K["expected_totals"]
T["T18_county_sites_for_the_link_out_courts"] = {
    "rules_files_saved_from_a_county_site": ["Benton_Franklin", "Lewis", "Thurston", "Whitman"],
    "every_saved_file_answered_http_200": True,
    "courts_whose_county_site_refused": ["Spokane"],
    "refusal_http_code": ["403"],
    "benton_franklin_page_says_complete_set_effective_9_1_2026": True,
    "lewis_page_links_file_named_effective_september_1_2026": True,
    "thurston_page_names_rules_eff_9_1_2026": True,
    "whitman_page_links_local_court_rules_document_number": "9272",
    "file_prints_effective_date": {"Benton_Franklin": ["September 1, 2026"], "Lewis": ["September 1, 2026"],
                                   "Thurston": ["September 1, 2026"], "Whitman": ["SEPTEMBER 1, 2025"]},
}


def tests(pages, gal, grievance, visitor, decline, bar, uninformed, d25, d60):
    return {"pages": pages, "words_from": "text layer", "guardian_ad_litem": gal, "grievance": grievance, "court_visitor": visitor,
            "then_pending_and_decline_to_review": decline, "then_pending_and_either_decline_to_review": 0, "case_at_bar": bar,
            "judge_remains_uninformed": uninformed, "days_25_near_complaint_or_grievance": d25, "days_60_near_complaint_or_grievance": d60}


T["T19_same_tests_on_the_four_county_site_files"] = {
    "Benton_Franklin": tests(72, 26, 33, 27, 0, 0, 0, 0, 0),
    "Lewis": tests(37, 37, 9, 0, 1, 1, 1, 1, 1),
    "Thurston": tests(99, 86, 7, 1, 0, 0, 0, 0, 0),
    "Whitman": tests(29, 20, 4, 0, 1, 1, 0, 1, 1),
}
T["T20_groups_across_all_courts_read"] = {
    "courts_tested": 31,
    "counties_in_the_courts_tested": 38,
    "courts_not_read": 1,
    "counties_in_the_courts_not_read": 1,
    "rules_files_tested": 33,
    "pages_in_the_files_tested": 1991,
    "prints_then_pending_and_decline_to_review": ["Adams", "Chelan", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "Lewis", "San_Juan", "Skagit", "Whatcom", "Whitman"],
    "prints_decline_and_a_25_day_sentence": ["Adams", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "Lewis", "San_Juan", "Skagit", "Whatcom", "Whitman"],
    "prints_decline_and_no_25_day_sentence": ["Chelan"],
    "prints_judge_remains_uninformed": ["Cowlitz", "Ferry_Pend_Oreille_Stevens", "Lewis", "Skagit", "Snohomish", "Whatcom", "Yakima"],
    "prints_a_25_day_sentence": ["Adams", "Asotin_Garfield_Columbia", "Clallam", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "Grays_Harbor", "King", "Kitsap",
                                 "Klickitat_Skamania", "Lewis", "Mason", "Pacific_Wahkiakum", "San_Juan", "Skagit", "Snohomish", "Walla_Walla", "Whatcom",
                                 "Whitman", "Yakima"],
    "prints_no_25_day_sentence": ["Benton_Franklin", "Chelan", "Clark", "Douglas", "Grant", "Island", "Jefferson", "Kittitas", "Lincoln", "Okanogan", "Pierce", "Thurston"],
    "guardian_named_and_neither_25_nor_60_found": ["Benton_Franklin", "Chelan", "Clark", "Douglas", "Jefferson", "Kittitas", "Okanogan", "Pierce", "Thurston"],
    "quoted_sentences_checked_for_the_four_courts": 15,
}

# where each sentence quoted after the second reading stands: PDF pages, not printed page numbers
T["T21_sentences_added_after_the_second_reading"] = {
    "Asotin_Garfield_Columbia": [14], "Benton_Franklin": [54], "Chelan": [64], "Clallam": [29], "Cowlitz": [45, 56], "Grant": [9],
    "Island": [62], "Jefferson": [24, 25], "King": [75], "Kitsap": [76], "Klickitat_Skamania": [23], "Mason": [27],
    "Pacific_Wahkiakum": [22], "Pierce": [48], "Skagit": [57], "Snohomish": [114], "Thurston": [85, 86], "Yakima": [43],
}

# ---------------------------------------------------------------- rows brought up to 31 courts
change(F, "F21", "title", "The same tests were run on 31 courts' rules; one court is not read", FOUR)
change(F, "F21", "says",
       ("33 rules files (1,991 pages) from 31 superior courts covering 38 counties were put through the same word tests: the 28 files "
        "the state site hosts, Whatcom's file from F13, and the files of Benton/Franklin, Lewis, Thurston and Whitman from their own "
        "county sites. Four of the state site's files are page pictures with no text layer (Asotin/Columbia/Garfield, Chelan, "
        "Kittitas, Klickitat/Skamania) and were read by machine. One court, Spokane, is not read."), FOUR)
change(F, "F21", "basis", ["T16 and T19 (one row per file)", "T17 (27 courts, as v0.4)", "T20 (31 courts)"], FOUR)
change(F, "F21", "totals", ["T15", "T16", "T17", "T18", "T19", "T20"], FOUR)
swap(F, "F21", "does_not_show", "Anything about the five courts not read.", "Anything about Spokane, the one court not read.", FOUR)

change(F, "F22", "title", "Nine courts' rules print the sentence Whatcom prints: decline to review a complaint about a pending case", FOUR)
swap(F, "F22", "says", "Ferry/Pend Oreille/Stevens, San Juan, Skagit and Whatcom each print:", "Ferry/Pend Oreille/Stevens, Lewis, San Juan, Skagit, Whatcom and Whitman each print:", FOUR)
swap(F, "F22", "says", "Six of the seven also print:", "Eight of the nine also print:", FOUR)
swap(F, "F22", "says", "(Adams: 'within 25 days'.)", "(Adams and Whitman: 'within 25 days'; Lewis: 'Complaint shall be resolved within twenty five (25) days'.)", FOUR)
change(F, "F22", "basis", ["Each court's local rules file (T16, T19)", "Lewis LRGAL 1.3 (PDF pages 12 and 14)", "Whitman WCLGALR 1 (PDF pages 27 and 29)",
                           "GALR 7 (b) and (g)", "F13 for Whatcom"], FOUR)
change(F, "F22", "totals", ["T16", "T17", "T19", "T20"], FOUR)

change(F, "F23", "title", "Seven courts' rules say the trial judge is kept uninformed of a complaint about a pending case", FOUR)
swap(F, "F23", "says", "Ferry/Pend Oreille/Stevens: 'assure that", "Ferry/Pend Oreille/Stevens and Lewis: 'assure that", FOUR)
change(F, "F23", "basis", ["Each court's local rules file (T16, T19)"], FOUR)
change(F, "F23", "totals", ["T16", "T17", "T19", "T20"], FOUR)

change(F, "F25", "title", "Twelve courts' rules files print no 25-day sentence for a guardian ad litem complaint", FOUR)
swap(F, "F25", "says", "Neither 25 nor 60 found: Chelan (see F22);", "Neither 25 nor 60 found: Benton/Franklin and Thurston (what they print instead is in F26); Chelan (see F22);", FOUR)
change(F, "F25", "basis", ["Each court's local rules file (T16, T19)", "GALR 7 opening and (g)"], FOUR)
change(F, "F25", "totals", ["T16", "T17", "T19", "T20"], FOUR)

change(G, "G20", "gap", ("One superior court is not read: Spokane. The state list links to the county's site, which answers the machine this was "
                         "written on with a robot check (HTTP 403)."), FOUR)
swap(G, "G21", "gap", "Each file's own effective date is not recorded in this version.",
     "The effective date a file prints is recorded only for the four county-site files (T18); for the 28 state-site files it is not recorded in this version.", FOUR)
swap(G, "G25", "gap", "no second reader has read any of the 28 hosted files.", "no second reader has read any of the 28 hosted files or the four county-site files.", FOUR)
change(X, "X35", "trap", "A count stated as 'all 39 counties' or 'statewide'. 31 courts covering 38 counties were tested; Spokane was not read.", FOUR)

# ---------------------------------------------------------------- what the second reading added to those rows


def add(part, ident, field, text):
    change(part, ident, field, row(part, ident)[field].rstrip() + " " + text, SECOND)


add(F, "F22", "says",
    ("Skagit also prints, as rule 7.11 adopted September 1, 2026: 'In pending cases where a guardian ad litem is removed by the trial court, "
     "a complaint and the order of removal may be submitted for consideration by this Committee under sections 7.4(b) and (c) of this rule.' "
     "Cowlitz's sentence is in its rule 8; its rule 7, for volunteer and staff child advocates, does not print it (F27)."))
change(F, "F22", "see_also", "F13, F27", SECOND)
add(F, "F23", "says",
    ("Two of the seven print a second rule that treats the judge differently. Yakima's LGuR 2(d)(2), in the rule for its minor guardianship, "
     "conservatorship and protective arrangement registry: a grievance in a pending case 'must be brought to the attention of the Court in the form of a "
     "motion', and 'In a case assigned to a particular judge, the motion must be noted for hearing before that judge.' The sentence quoted "
     "first is in Yakima's LFLR 8. Snohomish's rule 7.1(b)(4), for its GAL Committee, covers only a judge who sits on that committee and has the "
     "case: 'that judicial officer shall be deemed recused. The judicial officer shall not be informed as to the content of the complaint.'"))
change(F, "F23", "see_also", "F13, F22, F24, F27", SECOND)
swap(F, "F24", "says", "Yakima prints both 'the complaint may be addressed only in the case at bar' and 'This process shall be completed in 25 days.'",
     ("In Kitsap and Mason the committee's 25 days begin only if the judge finds merit and sends the matter on: 'Grievances determined to have "
      "merit may also be forwarded to the Guardian ad Litem/Court Visitor Committee.' (Kitsap); 'The Court may also refer the Complaint to the "
      "Court Administrator to be forwarded to the Committee' (Mason). Neither rule prints a time for the judge's own decision on the motion. "
      "Yakima's LFLR 8 prints both 'the complaint may be addressed only in the case at bar' and 'This process shall be completed in 25 days.' "
      "Its LGuR 2(d) prints neither 25 nor 60 days (F23)."), SECOND)
add(F, "F24", "says",
    ("Pacific/Wahkiakum's sentence points to 'the procedures outlined in sections (A) and (B) above', while the pending-case steps and deadlines "
     "stand under (C)."))
change(F, "F24", "see_also", "F22, F23, F27", SECOND)
swap(F, "F25", "says", "Grant ('investigations under this rule shall be completed within 60 days of receipt of a grievance',",
     "Grant ('Unless otherwise directed by the Presiding Judge for good cause, investigations under this rule shall be completed within 60 days of receipt of a grievance',", SECOND)
swap(F, "F25", "says", "the word 'grievance' appears once in 116 pages);",
     ("the word 'grievance' appears once in 116 pages; the file also says 'Administrative Policy 1 re: Guardian ad Litem Registry' and "
      "'Administrative Policy 2', a code of conduct, 'can be found on the Pierce County Superior Court website', and neither policy is read here);"), SECOND)
change(F, "F25", "see_also", "F26, F27", SECOND)
change(G, "G24", "gap", ("Four files are page pictures. Their words come from machine reading; only the five pages named in F22, F24 and F25 were checked by "
                         "eye, by two readers, and Chelan page 64 and Klickitat/Skamania page 23 by one."), SECOND)
change(G, "G25", "gap", ("No file was read cover to cover. A second reader has read the guardian complaint sections of all 31 courts, not the rest of the "
                         "files, and did not re-run the per-file counts in T16 and T19. Every version of this key so far had its counts right and "
                         "wording wrong or incomplete until a second reader read the source."), SECOND)

# ---------------------------------------------------------------- new findings, gaps and traps
K[F].append({
    "id": "F26", "title": "Benton/Franklin and Thurston: a pending-case complaint goes to a judge, and the times printed are not 25 or 60 days",
    "says": ("Benton/Franklin: 'If a grievance is not dismissed as outlined above and pertains to a pending case or a case in trial, the Court "
             "Administrator shall forward it within three (3) business days to the Administrative Presiding Judge or, if trial is underway, "
             "to the judicial officer hearing the trial.' Before that, 'The Administrative Presiding Judge shall endeavor to complete initial "
             "screening within fourteen (14) days.' After it, 'The judicial officer will endeavor to issue the final decision no later than "
             "forty-five (45) days after filing.' That sentence is in the pending-case paragraph only. A separate paragraph covers "
             "'Grievances Filed After Conclusion of the Case or After Discharge.' and prints no time for the decision. 'Timelines may be "
             "modified for good cause by the Administrative Presiding Judge or judicial officer for the grievance.' Thurston: a Complaint Review Board decides; 'Within 10 court days after the Superior Court Administrator receives "
             "the written complaint, the Board shall review the complaint'; where the case is pending, 'the Superior Court Administrator "
             "shall refer the complaint to the Family Court Chief Judge in Title 11, 13 and 26 RCW cases, and shall so inform the "
             "complaining person in writing'; 'the Board shall issue its final decision within 10 court days following receipt of the "
             "guardian ad litem's or DGAL's response or passage of the time allowed for response'. 'Timelines stated herein can be extended by "
             "the Superior Court Administrator or by a judicial officer for good cause.' Apart from the Board, 'At any time, a party may bring a "
             "motion in court to address the issues raised by a complaint', and 'Such a motion shall be heard by a judicial officer other than "
             "the one making rulings in the underlying case(s) at issue in the complaint.'"),
    "beside": copy.deepcopy(row(F, "F25")["beside"]),
    "basis": ["Benton/Franklin local rules effective September 1, 2026 (PDF pages 53 and 54)",
              "Thurston local guardian ad litem rules effective September 1, 2026 (PDF pages 85 to 87)", "GALR 7 opening and (g)"],
    "totals": ["T18", "T19", "T20"], "visibility": "public", "see_also": "F24, F25",
    "does_not_show": ("How long a complaint takes in either court. Whether 'will endeavor to' is a limit at all, or whether the steps Thurston prints "
                      "add up to more or fewer than 25 days: neither rule says so and no sum is made here. What Thurston's Family Court "
                      "Chief Judge does with a referred complaint, or by when. That either court breaks GALR 7; nobody with authority to "
                      "decide has been asked. What a policy outside the rules says."),
})
K[F].append({
    "id": "F27", "title": "Eight courts print something separate for volunteer, child advocate or dependency (Title 13) guardians",
    "says": ("Asotin/Columbia/Garfield: for a guardian from the Child Advocate program, 'the grievance resolution procedure set forth by the WACAP "
             "association may be substituted by order of the Court provided that the resolution can occur within the time frame set forth in "
             "subsection (3) below' (25 or 60 days). Clallam: 'All grievances involving Juvenile Service volunteers shall be handled as set forth by the "
             "Juvenile Services as long as that program continues to be accredited'; a party who is not satisfied may then seek Superior Court "
             "review. Cowlitz: rule 7 covers 'complaints made regarding the guardian ad litem services provided by CCCA staff/volunteers'. It goes "
             "through the program director or a committee, prints its steps in business days, and prints neither the pending-case sentence of F22 "
             "nor 25 or 60 days; page 45 says child advocates appointed under Titles 11 or 26 are 'subject to the disciplinary procedures in CCLGALR "
             "8'. Island: a grievance against a volunteer 'shall be handled as set forth in the Island County VGAL Volunteer Policies and "
             "Procedures, a copy of which is available from the VGAL director upon request'. Jefferson: a complaint against a volunteer goes to the "
             "Director of Juvenile and Family Court Services, and 'either the Judge or Director shall decide any grievance that concerns' a closed "
             "case, a complaint by a person who is not a party, or 'A case that is open, and the complaint is brought by a party or his/her "
             "attorney, but the complaining party has not moved the court to decide the matter.' King: its guardian rules 'do not apply to' 'Court "
             "Appointed Special Advocates (CASA) with respect to whom other grievance procedures apply'. Klickitat/Skamania: under 'Complaints "
             "involving Title 13 GALs', an issue that can be addressed at the program level goes to the GAL coordinator first. Snohomish: rule "
             "11.4 is for volunteers appointed under RCW 13.34.100 (F22), and rule 7.1 for other guardians (F24). Chelan prints a separate heading for "
             "Title 13 guardians, but it says such a complaint 'will follow the complaint procedure outlined in LGALR 98.10(F)', the same "
             "procedure as F22, so it is not counted among the eight."),
    "basis": ["Asotin/Columbia/Garfield LGALR 7(2) (PDF page 14)", "Clallam LGALR 7 II.a (page 29)", "Cowlitz GAL rule 7 (pages 56 to 59) and page 45",
              "Island LGALR 7(d) (page 62)", "Jefferson 1.7 (pages 24 and 25)", "King LGALR 1 (page 75)", "Klickitat/Skamania LGALR 7(d)(3) (page 23)",
              "Snohomish rules 11.4 and 7.1", "Chelan LGALR 98.11 (page 64)"],
    "totals": ["T21"], "visibility": "public", "see_also": "F14, F15, F22 to F25",
    "machine_read_parts": ["Asotin/Columbia/Garfield (page 14, checked by eye by two readers)", "Klickitat/Skamania (page 23) and Chelan (page 64), each checked by eye by one reader"],
    "does_not_show": ("What any of the volunteer programs' own procedures say: none is read. That the other courts treat volunteers differently or the same; "
                      "their rules were searched for the words volunteer, CASA, VGAL, child advocate and Title 13 near a complaint, not read cover to "
                      "cover. That any court breaks GALR 7. That the hosted file is the rule in force today."),
})
K[G].append({"id": "G26", "gap": ("Whitman's file prints 'EFFECTIVE SEPTEMBER 1, 2025' and is the file its county page linked on 2026-12-23. The other three "
                                  "print September 1, 2026. Whether Whitman's 2025 rules are still in force was not asked.")})
K[G].append({"id": "G27", "gap": ("Policies the rules point to and this key has not read: Clallam Juvenile Services' grievance procedure, Island's VGAL Volunteer Policies "
                                  "and Procedures, King's 'other grievance procedures' for CASA, the WACAP procedure Asotin/Columbia/Garfield names, and "
                                  "Pierce's Administrative Policies 1 and 2.")})
K[X] += [
    {"id": "X39", "trap": "Benton/Franklin's 45 days shown without the words 'will endeavor to', or shown as a breach of the 25 days in GALR 7(g)."},
    {"id": "X40", "trap": "A statement that Spokane has no rule, hides its rules or refuses to publish them. Its site refused one machine; the state list links to a rules file there."},
    {"id": "X41", "trap": "One rule shown as a court's whole complaint procedure where the court prints more than one (Yakima LFLR 8 and LGuR 2; Snohomish 11.4 and 7.1; Cowlitz 7 and 8; the other courts in F27)."},
    {"id": "X42", "trap": "Kitsap's or Mason's 25 days shown as running from the day a complaint is made, or without saying the judge must first find merit and send it on."},
]

cover = K["cover_page"]["must_say"]
i = cover.index("The wider look tests the words of 27 courts' local rules as the state courts site hosts them. Five courts are not read. It is not a statewide count.")
cover[i] = ("The wider look tests the words of 31 courts' local rules, from the state courts site or the county's own site. One court, Spokane, is not "
            "read. It is not a statewide count.")
K["expected_end_condition"] = ("A packet built from this key shows T01 to T21 with these values, F01 to F27 with their 'does not show' "
                               "lines, G01 to G27 by name, and none of X01 to X42. Where T17 and T20 differ, T20 is the later count and T17 is "
                               "the 27 courts of v0.4. A later key version adds Spokane, the five Whatcom documents still unread and the "
                               "policies in G27, each before any further finding is stated.")
K["changes_from_v0_4"] = {
    "added": {"totals": ["T18", "T19", "T20", "T21"], "findings": ["F26", "F27"], "gaps": ["G26", "G27"], "traps": ["X39", "X40", "X41", "X42"]},
    "changed_rows": changes,
    "changed_parts": [
        {"part": "status", "was": OLD["status"]},
        {"part": "inputs", "was": {k: OLD["inputs"][k] for k in ("pinned_list", "pinned_files", "pinned_list_sha256")},
         "what": "the pinned list grows from 63 to 72 files (four rules files, four county pages, one receipt); every other input entry is unchanged and 'wa_county_sites' is added"},
        {"part": "cover_page", "was": OLD["cover_page"], "what": "the one line that counted 27 courts now counts 31; every other line is unchanged"},
        {"part": "expected_end_condition", "was": OLD["expected_end_condition"]},
        {"part": "decided", "what": "two entries added; the earlier entries are unchanged"},
    ],
    "carried_forward_unchanged": "T01 to T17; every finding, gap and trap not listed above; the privacy rules; the lane rules; the scope; every earlier change record.",
    "deleted": [],
}

K["corrected_v0_5_before_merge"] = {
    "when": "2026-12-23",
    "why": ("A second reader read the guardian complaint rules of all 31 courts first, wrote their own answers, then opened key v0.5 (commit "
            "6a45f88). Every court list, quoted sentence, page number and the page total matched. Eight places left nearby text out. "
            "The key writer checked each against the court's file; all eight hold and are corrected here, before the merge."),
    "second_readers_report": REPORT,
    "differences": [
        {"n": 1, "rows": ["F23", "F24", "X41"], "what": "Yakima prints a second rule, LGuR 2(d)(2), that sends a pending-case grievance to the assigned judge by motion."},
        {"n": 2, "rows": ["F22", "F27", "G27", "X41"], "what": "Seven more courts besides Snohomish print something separate for volunteer or Title 13 guardians."},
        {"n": 3, "rows": ["F22"], "what": "Skagit's new rule 7.11: after the trial court removes the guardian, the complaint and the order may go to the Committee."},
        {"n": 4, "rows": ["F25"], "what": "Grant's sentence opens 'Unless otherwise directed by the Presiding Judge for good cause'; the opening was left off."},
        {"n": 5, "rows": ["F25", "G27"], "what": "Pierce's file points to two administrative policies on the court's website."},
        {"n": 6, "rows": ["F24", "X42"], "what": "In Kitsap and Mason the 25 days begin only if the judge finds merit and sends the matter to the committee."},
        {"n": 7, "rows": ["F26"], "what": "Benton/Franklin's 45 days is in the pending-case paragraph only; both courts let times change for good cause; Thurston also allows a motion at any time before a different judge."},
        {"n": 8, "rows": ["F23"], "what": "Snohomish's rule 7.1(b)(4) recuses a committee judge who has the case and keeps that judge uninformed."},
        {"n": "small", "rows": ["F24", "G24", "G25"], "what": "Pacific/Wahkiakum's pointer to sections (A) and (B); what two readers have now read."},
    ],
    "stated_differently_from_the_report": [
        "The report calls Yakima's LGuR 2 a rule for minor guardianship cases. Its registry is for 'Minor Guardianships/Conservatorships/Protective Arrangements', and the grievance paragraph also names the family law calendar for Title 26 cases, so F23 names the registry and does not limit the paragraph to minor guardianship.",
        "Not in the report: Cowlitz page 45 places child advocates appointed under Titles 11 or 26 under rule 8, and Chelan prints a Title 13 heading that sends the complaint to the same procedure. Both are in F27.",
    ],
    "not_read_again": "Nobody but the key writer has read these corrections.",
}

with open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.5.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(K, indent=1, ensure_ascii=False) + "\n")
print("wrote WA_GUARDIAN_AD_LITEM_KEY_v0.5.json")
