#!/usr/bin/env python3
"""Writes WA_GUARDIAN_AD_LITEM_KEY_v0.4.json from v0.3 plus the typed additions below.

Version 0.4 is the wider look: every superior court's local rules, as the state courts site hosts them, put
through the same tests as Whatcom County's and set beside the statewide rule (GALR 7). It adds T15 to T17,
F20 to F25, G20 to G25 and X32 to X38. Every v0.3 total, finding, gap and trap is carried forward unchanged.
Nothing is deleted. The only earlier parts that change are the input list, the status, the cover page and the
end condition, and each is listed in "changes_from_v0_3" with its old text.

This script opens no source file; it opens only the v0.3 key beside it. The independent recount reads the sources.
The per-court values in T16 were taken from a first survey (pdftotext layout mode, whole file at once) and typed
here; the recount takes the words a second way (plain mode, page by page).

Run:  python3 -I make_key_gal_v0_4.py
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.3.json"), encoding="utf-8"))
OLD = copy.deepcopy(K)
F, G, X = "expected_findings", "expected_gaps_must_name", "traps_must_not_appear"

K["key_version"] = "0.4"
K["status"] = ("answer key for the Washington proof set of the guardian ad litem lane; Whatcom County is the first "
               "county example, read by two readers; the local rules of 26 more superior courts, as the state courts "
               "site hosts them, are put through the same tests; five courts are not read; no second reader has read "
               "the wider look yet; no builder exists and no packet has been built from this key")
K["decided"].append({"when": "2026-12-23T09:19Z", "who": "Alexander (decision card, option 'Merge it')",
                     "what": "Key v0.3 (Atlas pull request 225) merged on his word. Nobody but its writer had read v0.3."})
K["decided"].append({"when": "2026-12-23T09:20Z", "who": "Alexander (project thread)",
                     "exact_words": ("You should also take a wider look at this because Whatcom County is just one county that has "
                                     "to follow the same rules and laws that are stipulated across all the counties."),
                     "what_the_writer_took_it_to_mean": ("A paraphrase, not his words: put every county's local guardian ad litem "
                                                         "grievance rules beside the same statewide rule, key first, and state no "
                                                         "finding and build nothing before the key exists.")})

# ---------------------------------------------------------------- inputs
K["inputs"]["wa_counties"] = {
    "folder": "guardian-ad-litem-lane/wa-counties-2026-12-v1",
    "state_courts_site_list": "https://www.courts.wa.gov/court_rules/?fa=court_rules.localsupbycrt",
    "saved": "inputs/state-courts-site: the list page, King County's sub-page, 28 rules files and RECEIPT.tsv (address, time, size and fingerprint of each; every answer was HTTP 200), saved 2026-12-23 between 09:21 and 09:30 UTC",
    "machine_reading": "derived/ocr: one text file for each of the four rules files that are page pictures, made with tesseract 5.3.4; README.txt beside them says how",
    "how_read": ("Every file was put through the same word tests by two scripts. The passages quoted in F20 to F25 were read by one "
                 "reader. The six sentences quoted from machine reading sit on four pages (Chelan 61, Asotin/Columbia/Garfield 14, "
                 "Klickitat/Skamania 24, Kittitas 14); those pages and Chelan's page 62 were checked by eye on the "
                 "page pictures by that reader. No file was read cover to cover."),
    "not_reached": "The county sites the list links to for Benton/Franklin, Lewis, Spokane, Thurston and Whitman are closed to the machine this was written on.",
}
K["inputs"]["pinned_list"] = "pinned_inputs_gal_v0_4_sha256.txt"
K["inputs"]["pinned_files"] = 63
K["inputs"]["pinned_list_sha256"] = "a09738ef2c273ecf3974380973b3dedf41e1434cffc56d8eb76768694a93f818"

# ---------------------------------------------------------------- new counted values
T = K["expected_totals"]
T["T15_state_courts_site_list_of_local_rules"] = {
    "superior_courts_listed": 32,
    "counties_named_in_the_list": 39,
    "courts_with_rules_hosted_on_the_state_site": 26,
    "courts_marked_link_to_local_court": 6,
    "courts_marked_link_to_local_court_names": ["Benton/Franklin", "Lewis", "Spokane", "Thurston", "Whatcom", "Whitman"],
    "counties_in_the_link_out_courts": 7,
    "courts_listed_as_more_than_one_county": ["Asotin/Columbia/Garfield", "Benton/Franklin", "Ferry/Pend Oreille/Stevens", "Klickitat/Skamania", "Pacific-Wahkiakum"],
    "king_sub_page_rules_files": 3,
    "page_says_questions_go_to_the_local_court": True,
    "page_says_not_always_made_aware_of_local_changes": True,
    "whatcom_link_on_the_list_ends": "Local-Court-Rules-Effective-September-2024",
    "whatcom_link_on_the_list_is_document_number": "87342",
    "spokane_link_on_the_list_ends": "2023-Local-Court-Rules---Effective-912023",
}
T["T16_same_tests_on_every_court_file"] = {
    "Adams": {"pages": 23, "words_from": "text layer", "guardian_ad_litem": 19, "grievance": 4, "court_visitor": 0, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Asotin_Garfield_Columbia": {"pages": 34, "words_from": "machine reading of page pictures", "guardian_ad_litem": 7, "grievance": 5, "court_visitor": 2, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Chelan": {"pages": 107, "words_from": "machine reading of page pictures", "guardian_ad_litem": 15, "grievance": 0, "court_visitor": 5, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Clallam": {"pages": 60, "words_from": "text layer", "guardian_ad_litem": 8, "grievance": 23, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Clark": {"pages": 57, "words_from": "text layer", "guardian_ad_litem": 4, "grievance": 3, "court_visitor": 2, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Cowlitz": {"pages": 91, "words_from": "text layer", "guardian_ad_litem": 50, "grievance": 2, "court_visitor": 32, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Douglas": {"pages": 18, "words_from": "text layer", "guardian_ad_litem": 18, "grievance": 0, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Ferry_Pend_Oreille_Stevens": {"pages": 28, "words_from": "text layer", "guardian_ad_litem": 31, "grievance": 7, "court_visitor": 23, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Grant": {"pages": 52, "words_from": "text layer", "guardian_ad_litem": 6, "grievance": 16, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 1},
    "Grays_Harbor": {"pages": 28, "words_from": "text layer", "guardian_ad_litem": 66, "grievance": 33, "court_visitor": 2, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 0},
    "Island": {"pages": 74, "words_from": "text layer", "guardian_ad_litem": 91, "grievance": 50, "court_visitor": 50, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 1},
    "Jefferson": {"pages": 71, "words_from": "text layer", "guardian_ad_litem": 129, "grievance": 14, "court_visitor": 60, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "King": {"pages": 148, "words_from": "text layer", "guardian_ad_litem": 68, "grievance": 13, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "King_ER01": {"pages": 4, "words_from": "text layer", "guardian_ad_litem": 0, "grievance": 0, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "King_ER02": {"pages": 3, "words_from": "text layer", "guardian_ad_litem": 0, "grievance": 0, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Kitsap": {"pages": 116, "words_from": "text layer", "guardian_ad_litem": 104, "grievance": 41, "court_visitor": 81, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Kittitas": {"pages": 29, "words_from": "machine reading of page pictures", "guardian_ad_litem": 3, "grievance": 0, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Klickitat_Skamania": {"pages": 42, "words_from": "machine reading of page pictures", "guardian_ad_litem": 21, "grievance": 7, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Lincoln": {"pages": 34, "words_from": "text layer", "guardian_ad_litem": 0, "grievance": 0, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Mason": {"pages": 31, "words_from": "text layer", "guardian_ad_litem": 46, "grievance": 37, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Okanogan": {"pages": 64, "words_from": "text layer", "guardian_ad_litem": 12, "grievance": 21, "court_visitor": 2, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "Pacific_Wahkiakum": {"pages": 36, "words_from": "text layer", "guardian_ad_litem": 61, "grievance": 33, "court_visitor": 0, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 0},
    "Pierce": {"pages": 116, "words_from": "text layer", "guardian_ad_litem": 49, "grievance": 1, "court_visitor": 47, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 0, "days_60_near_complaint_or_grievance": 0},
    "San_Juan": {"pages": 101, "words_from": "text layer", "guardian_ad_litem": 63, "grievance": 6, "court_visitor": 4, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Skagit": {"pages": 71, "words_from": "text layer", "guardian_ad_litem": 92, "grievance": 0, "court_visitor": 5, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Snohomish": {"pages": 116, "words_from": "text layer", "guardian_ad_litem": 48, "grievance": 59, "court_visitor": 11, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 1, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 2, "days_60_near_complaint_or_grievance": 2},
    "Walla_Walla": {"pages": 49, "words_from": "text layer", "guardian_ad_litem": 28, "grievance": 14, "court_visitor": 18, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 0, "judge_remains_uninformed": 0, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Whatcom": {"pages": 81, "words_from": "text layer", "guardian_ad_litem": 43, "grievance": 4, "court_visitor": 26, "then_pending_and_decline_to_review": 1, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
    "Yakima": {"pages": 70, "words_from": "text layer", "guardian_ad_litem": 87, "grievance": 18, "court_visitor": 67, "then_pending_and_decline_to_review": 0, "then_pending_and_either_decline_to_review": 0, "case_at_bar": 1, "judge_remains_uninformed": 1, "days_25_near_complaint_or_grievance": 1, "days_60_near_complaint_or_grievance": 1},
}
T["T17_groups_across_the_courts_read"] = {
    "rules_files_tested": 29,
    "courts_tested": 27,
    "counties_in_the_courts_tested": 33,
    "courts_not_read": 5,
    "counties_in_the_courts_not_read": 6,
    "pages_in_the_files_tested": 1754,
    "files_that_are_page_pictures": ["Asotin_Garfield_Columbia", "Chelan", "Kittitas", "Klickitat_Skamania"],
    "no_mention_of_guardian_ad_litem": ["Lincoln"],
    "guardian_ad_litem_named_but_word_grievance_absent": ["Chelan", "Douglas", "Kittitas", "Skagit"],
    "prints_then_pending_and_decline_to_review": ["Adams", "Chelan", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "San_Juan", "Skagit", "Whatcom"],
    "prints_then_pending_and_either_decline": ["Snohomish"],
    "prints_decline_and_a_25_day_sentence": ["Adams", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "San_Juan", "Skagit", "Whatcom"],
    "prints_decline_and_no_25_day_sentence": ["Chelan"],
    "prints_judge_remains_uninformed": ["Cowlitz", "Ferry_Pend_Oreille_Stevens", "Skagit", "Snohomish", "Whatcom", "Yakima"],
    "prints_a_25_day_sentence": ["Adams", "Asotin_Garfield_Columbia", "Clallam", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "Grays_Harbor", "King",
                                 "Kitsap", "Klickitat_Skamania", "Mason", "Pacific_Wahkiakum", "San_Juan", "Skagit", "Snohomish", "Walla_Walla",
                                 "Whatcom", "Yakima"],
    "prints_a_60_day_sentence": ["Adams", "Asotin_Garfield_Columbia", "Clallam", "Cowlitz", "Ferry_Pend_Oreille_Stevens", "Grant", "Island", "King",
                                 "Kitsap", "Klickitat_Skamania", "Mason", "San_Juan", "Skagit", "Snohomish", "Walla_Walla", "Whatcom", "Yakima"],
    "prints_60_but_no_25": ["Grant", "Island"],
    "guardian_named_and_neither_25_nor_60_found": ["Chelan", "Clark", "Douglas", "Jefferson", "Kittitas", "Okanogan", "Pierce"],
    "quoted_sentences_checked": 73,
    "quoted_sentences_from_machine_reading": 6,
}

# ---------------------------------------------------------------- new findings
GALR_B = "The rules shall establish separate procedures addressing grievances or complaints filed during the pendency of a case, and grievances or complaints filed subsequent to the conclusion of a case."
GALR_G = "The limit shall not be longer than 25 days for complaints filed while a case is pending or 60 days for complaints filed subsequent to the conclusion of a case."
GALR_E = "The rules shall provide for confidentiality of complaints until merit has been found."
GALR_OPEN = "Each court shall promulgate rules that set out or refer to policies and procedures"
NOT_A_BREACH = ("That any court breaks GALR 7, or that any court has turned a complaint away. The words of each court's rule are set "
                "beside the statewide rule's words; nobody with authority to decide has been asked.")
HOSTED = ("That the hosted file is the rule in force today (the state site says it 'is not always made aware of local changes'), or "
          "what a county policy outside the rules says: GALR 7 lets a rule 'set out or refer to policies and procedures', and only "
          "Whatcom's policy has been read.")

K[F] += [
    {"id": "F20", "title": "Where each superior court's local rules can be read: the state courts site's own list",
     "says": ("The state courts site lists 32 superior courts, and their names cover all 39 counties. For 26 courts it hosts the rules "
              "file itself (King County has three files). Six are marked '**Link to Local Court': Benton/Franklin, Lewis, Spokane, "
              "Thurston, Whatcom and Whitman. The page says: 'Questions about rule accuracy or whether the rules are current and "
              "complete should be directed to the local court.' and 'While an effort is made to keep the links current, this site is "
              "not always made aware of local changes.'"),
     "basis": ["State courts site, Superior Court Rules list page and King County sub-page, saved 2026-12-23"],
     "totals": ["T15"], "visibility": "public",
     "does_not_show": HOSTED + " The list's link for Whatcom ends 'Effective-September-2024' and carries document number 87342, the same number as the September 2025 file read for F13 to F19; the link's wording alone says nothing about which file a visitor gets."},
    {"id": "F21", "title": "The same tests were run on 27 courts' rules; five courts are not read",
     "says": ("29 rules files (1,754 pages) from 27 superior courts covering 33 counties were put through the same word tests: the 28 "
              "files the state site hosts and Whatcom's file from F13. Four files are page pictures with no text layer (Asotin/"
              "Columbia/Garfield, Chelan, Kittitas, Klickitat/Skamania) and were read by machine. Five courts covering six counties "
              "are not read: Benton/Franklin, Lewis, Spokane, Thurston and Whitman."),
     "basis": ["T16 (one row per file)", "T17"], "totals": ["T15", "T16", "T17"], "visibility": "public",
     "does_not_show": ("Anything about the five courts not read. What a file says outside the words tested: no file was read cover to "
                       "cover. A count of zero means the tested words were not found in that file; it does not mean the court has no "
                       "such rule or policy.")},
    {"id": "F22", "title": "Seven courts' rules print the sentence Whatcom prints: decline to review a complaint about a pending case",
     "says": ("The rules of Adams, Chelan, Cowlitz, Ferry/Pend Oreille/Stevens, San Juan, Skagit and Whatcom each print: 'Make a finding "
              "that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform "
              "the complainant.' (Ferry/Pend Oreille/Stevens: 'concerns a case then pending'; Skagit: 'Making a finding'.) Each goes on "
              "to say the complaint 'may only be addressed in the context of the case at bar'. Six of the seven also print: 'Complaints "
              "shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending.' "
              "(Adams: 'within 25 days'.) Chelan's complaint procedure prints its steps in business days and no 25-day or 60-day "
              "sentence (pages 61 and 62, read by eye). Snohomish, in the rule for 'the Chair of the Superior Court VGAL Committee or "
              "his/her designee', prints the sentence with a choice: 'either decline to review the complaint/grievance, and so inform "
              "the complainant or process the complaint/grievance pursuant to (2) or (3).' The same rule prints a 25-day sentence "
              "ending 'of the date of receipt of the written complaint if a case is pending'."),
     "beside": {"GALR 7(b)": GALR_B, "GALR 7(g)": GALR_G},
     "basis": ["Each court's local rules file (T16)", "GALR 7 (b) and (g)", "F13 for Whatcom"],
     "totals": ["T16", "T17"], "visibility": "public", "machine_read_parts": ["Chelan (checked by eye on pages 61 and 62 by one reader)"],
     "see_also": "F13",
     "does_not_show": ("Which sentence governs where both are printed. Whether sending the complainant to the case itself is the "
                       "'separate procedure' GALR 7(b) asks for. " + NOT_A_BREACH + " " + HOSTED)},
    {"id": "F23", "title": "Six courts' rules say the trial judge is kept uninformed of a complaint about a pending case",
     "says": ("Cowlitz, Skagit and Whatcom: the committee is to act 'in such a manner as to assure that the trial judge remains uninformed "
              "as to the complaint'. Ferry/Pend Oreille/Stevens: 'assure that the trial judge or court commissioner remains uninformed as "
              "to the complaint'. Snohomish, where the chair or designee declines: 'assure that the trial judge remains uninformed as to the "
              "complaint/grievance'. Yakima: 'Such complaints shall be processed in a "
              "manner which assures that the trial judge remains uninformed of the complaint.'"),
     "basis": ["Each court's local rules file (T16)"], "totals": ["T16", "T17"], "visibility": "public", "see_also": "F13, F22",
     "does_not_show": "Whether the judge learns of a complaint another way, for example by a motion in the case. " + NOT_A_BREACH + " " + HOSTED},
    {"id": "F24", "title": "Eleven other courts' rules print a 25-day limit for a pending-case complaint; who handles it differs",
     "says": ("To a judge: Clallam ('the judicial officer handling the underlying case will be assigned to resolve the grievance'; 'will then "
              "rule on the grievance within twenty-five days of the grievance being filed'); Grays Harbor ('forward the grievance to the "
              "presiding or assigned judicial officer'; 'no later than twenty-five days following the filing of the grievance'); Pacific/"
              "Wahkiakum ('forward the grievance to the presiding judge'; 'no later than twenty-five days after filing the grievance'); "
              "Walla Walla ('shall then be referred to and considered by the judge hearing the case'; 'Complaints filed while a case is "
              "pending shall be resolved within twenty-five (25) days.'); King ('The Registry Manager shall immediately deliver the complaint "
              "to the presiding judge or to such person designated by the presiding judge to resolve such complaints'; 'If the complaint "
              "relates to a pending case the complaint shall be resolved within 25 days of the receipt of the complaint.'). Through a motion in the case first: Kitsap ('must be brought to "
              "the attention of the judge or commissioner hearing that case'; 'the Committee shall issue a decision no later than 25 days "
              "after the Court renders a decision on the aggrieved party's motion'; 'Grievances in ongoing cases become part of the court "
              "record and are therefore not confidential.'); Mason ('It shall be brought before the Court as a written motion filed by a "
              "party to the case or his or her attorney'; 'no later than 25 days from the date the Grievance is forwarded by the Court "
              "Administrator'). To a committee or the court administrator: Snohomish (a second set of grievance rules, for its GAL "
              "Committee: 'If the grievance or complaint relates to a pending case then it shall be resolved within 25 days of the "
              "receipt of the complaint.'; and see F22); Asotin/Columbia/Garfield ('The complaint must be resolved within 25 "
              "days for any complaint filed while a case is pending or 60 days for any complaint filed subsequent to the conclusion of "
              "a case.'); Klickitat/Skamania ('A complaint involving a pending case shall be resolved within 25 days of receipt of "
              "complaint.'). Yakima prints both 'the complaint may be addressed only in the case at bar' and 'This process shall be "
              "completed in 25 days.' For a concluded case, Grays Harbor and Pacific/Wahkiakum print no 60: 'five additional business "
              "days shall be added to each subsequent deadline indicated in that section'."),
     "beside": {"GALR 7(g)": GALR_G, "GALR 7(e)": GALR_E},
     "basis": ["Each court's local rules file (T16)", "GALR 7 (e) and (g)"], "totals": ["T16", "T17"], "visibility": "public",
     "machine_read_parts": ["Asotin/Columbia/Garfield (page 14, checked by eye by one reader)", "Klickitat/Skamania (page 24, checked by eye by one reader)"],
     "does_not_show": ("How long a complaint takes in any court. Whether Kitsap's or Mason's clock, which starts at the court's decision or "
                       "at forwarding and not at filing, runs past 25 days from filing in practice. Whether a motion filed in a case can "
                       "be confidential at all. " + NOT_A_BREACH + " " + HOSTED)},
    {"id": "F25", "title": "Ten courts' hosted rules print no 25-day sentence for a guardian ad litem complaint",
     "says": ("60 days and no 25: Grant ('investigations under this rule shall be completed within 60 days of receipt of a grievance', by a "
              "judicial officer 'whether or not said officer is otherwise involved in a pending case from which the grievance arises'); "
              "Island (for a pending case a form letter 'no later than fourteen (14) days after receiving the complaint or grievance "
              "advising the complainant that the matter must be handled in context of the pending case'; 'Complaints or grievance filed subsequent to the conclusion of a case shall be resolved "
              "within sixty (60) calendar days'). Neither 25 nor 60 found: Chelan (see F22); Douglas and Okanogan (a review committee "
              "with steps in business days; the 'decline to review' each prints is for a complaint or grievance found to have no merit on "
              "its face); "
              "Jefferson ('A grievance concerning pending or not completed case shall be directed to the judicial officer presiding over "
              "the case.'); Clark (the file refers once to 'LGALR 7' and no rule with that heading was found in it; rules 1.0, 2.0 and "
              "4.0 of its guardian chapter are marked 'Rescinded September 1, 2026'); Pierce (names a 'Family Law Guardian ad Litem/"
              "Parenting Investigator Grievance Committee'; the word 'grievance' appears once in 116 pages); Kittitas (its one guardian "
              "rule reads 'The Court Administrator maintains and administers the Title 11 and 26 Guardian Ad Litem Registry.'). "
              "Lincoln's 34 pages do not contain the words 'guardian ad litem'."),
     "beside": {"GALR 7 opening": GALR_OPEN + " establishing and governing the filing, investigating, and adjudicating grievances made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW.",
                "GALR 7(g)": "The rules shall include a time limit during which a complaint must be resolved. " + GALR_G},
     "basis": ["Each court's local rules file (T16)", "GALR 7 opening and (g)"], "totals": ["T16", "T17"],
     "visibility": "public for the counts in T16; any sentence that a named court 'has no time limit' or 'has no grievance rule' is a trap (X32)",
     "machine_read_parts": ["Chelan (pages 61 and 62, checked by eye by one reader)", "Kittitas (page 14, checked by eye by one reader; the other 28 pages by machine only)"],
     "does_not_show": ("That any of these courts has no time limit or no grievance procedure. The test looks for 25 or 60 next to the words "
                       "complaint or grievance; a limit worded another way, a limit in business days, and a limit kept in a policy are "
                       "not caught. " + HOSTED + " " + NOT_A_BREACH)},
]

# ---------------------------------------------------------------- new gaps and traps
K[G] += [
    {"id": "G20", "gap": "Five superior courts covering six counties are not read: Benton/Franklin, Lewis, Spokane, Thurston and Whitman. The state list links to each county's own site, and those sites are closed to the machine this was written on."},
    {"id": "G21", "gap": "Whether each hosted file is the rule in force today is not checked with any local court. The state site says questions about currency 'should be directed to the local court'. Each file's own effective date is not recorded in this version."},
    {"id": "G22", "gap": "No county's policies outside its local rules are read, except Whatcom's. GALR 7 lets a rule 'set out or refer to policies and procedures'."},
    {"id": "G23", "gap": "Only the complaint rules were compared across courts: pending case, time limits, who handles it. Who pays, the registry, screening and the background record (F15 to F19 for Whatcom) are not compared across courts."},
    {"id": "G24", "gap": "Four files are page pictures. Their words come from machine reading; only the five pages named in F22, F24 and F25 were checked by eye, by one reader."},
    {"id": "G25", "gap": "No file was read cover to cover, and no second reader has read any of the 28 hosted files. Three earlier versions of this key had every count right and wording wrong until a second reader read the source."},
]
K[X] += [
    {"id": "X32", "trap": "A statement that a named court has no grievance procedure, or no time limit, because the hosted rules file does not print one."},
    {"id": "X33", "trap": "A statement that a court, or a number of courts, breaks or violates GALR 7."},
    {"id": "X34", "trap": "A ranking, score or league table of courts or counties."},
    {"id": "X35", "trap": "A count stated as 'all 39 counties' or 'statewide'. 27 courts covering 33 counties were tested; five courts covering six counties were not read."},
    {"id": "X36", "trap": "A sentence quoted from a machine-read file shown as verified without saying it was read by machine and who checked the page."},
    {"id": "X37", "trap": "A statement that complaints about a pending case are refused in any court. The rules print what a committee may do; nothing read shows what any court did."},
    {"id": "X38", "trap": "The state list's link wording for Whatcom ('Effective-September-2024') used to say the state site or the county is out of date."},
]
K["cover_page"]["must_say"] += [
    "The wider look tests the words of 27 courts' local rules as the state courts site hosts them. Five courts are not read. It is not a statewide count.",
    "A hosted file may not be the rule in force today, and a county may keep a limit in a policy that was not read.",
    "Each court's words are set beside the statewide rule's words. Nothing here says any court breaks the rule.",
]
K["expected_end_condition"] = ("A packet built from this key shows T01 to T17 with these values, F01 to F25 with their 'does not show' "
                               "lines, G01 to G25 by name, and none of X01 to X38. A later key version adds the five courts not read, "
                               "the five Whatcom documents still unread and a second reader's reading of the hosted files, each before "
                               "any further finding is stated.")
K["changes_from_v0_3"] = {
    "added": {"totals": ["T15", "T16", "T17"], "findings": ["F20", "F21", "F22", "F23", "F24", "F25"],
              "gaps": ["G20", "G21", "G22", "G23", "G24", "G25"], "traps": ["X32", "X33", "X34", "X35", "X36", "X37", "X38"]},
    "changed_rows": [],
    "changed_parts": [
        {"part": "status", "was": OLD["status"]},
        {"part": "inputs", "was": {k: OLD["inputs"][k] for k in ("pinned_list", "pinned_files", "pinned_list_sha256")},
         "what": "the pinned list grows from 29 to 63 files (28 rules files, 2 list pages, 4 machine readings); every other input entry is unchanged and 'wa_counties' is added"},
        {"part": "cover_page", "was": OLD["cover_page"], "what": "three lines added; the five earlier lines are unchanged"},
        {"part": "expected_end_condition", "was": OLD["expected_end_condition"]},
        {"part": "decided", "what": "two entries added; the five earlier entries are unchanged"},
    ],
    "carried_forward_unchanged": "T01 to T14; F01 to F19; G01 to G19; X01 to X31; the privacy rules; the lane rules; the scope; every earlier change record.",
    "deleted": [],
}

with open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.4.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(K, indent=1, ensure_ascii=False) + "\n")
print("wrote WA_GUARDIAN_AD_LITEM_KEY_v0.4.json")
