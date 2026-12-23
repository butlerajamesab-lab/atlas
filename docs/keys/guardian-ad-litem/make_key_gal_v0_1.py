#!/usr/bin/env python3
"""Writes WA_GUARDIAN_AD_LITEM_KEY_v0.1.json. Every value below was typed from reading the pinned
sources on 2026-12-23. This script opens no source file; the independent recount does that.

Run:  python3 -I make_key_gal_v0_1.py
"""
import json
import os

LAW = "foster-care-lane/wa-courts-2026-12-v1/inputs"          # pinned with the merged courts packet; not pulled again
AOC = "guardian-ad-litem-lane/wa-2026-12-v1/inputs"            # pinned by this lane
WHATCOM = "foster-care-lane/wa-whatcom-2026-12-v1"             # read in the browser by the foster care lane, handed over
SECOND = "guardian-ad-litem-lane/wa-2026-12-v1/whatcom-second-read/second-read-2026-12-23.json"

K = {
    "key_id": "WA_GUARDIAN_AD_LITEM_KEY",
    "key_version": "0.1",
    "written": "2026-12-23",
    "written_before_run": True,
    "status": ("answer key for the Washington proof set of the guardian ad litem lane; Whatcom County is the first "
               "county example; no builder exists yet and no packet has been built from this key"),
    "decided": [
        {"when": "2026-12-23T07:40Z", "who": "Alexander (project chat, talk-to-text)",
         "exact_words": "And guarding ad litem is another lane. I think I blurred the line a little bit.",
         "what": "Guardian ad litem is its own lane, separate from foster care."},
        {"when": "2026-12-23T07:49Z", "who": "Alexander (decision card, option 'Yes, as written')",
         "what": ("Scope approved as written: children's cases in family law and dependency come first; guardianship "
                  "cases are named as a later addition; work starts with the Whatcom documents and this answer key."),
         "what_the_card_did_not_ask": ["whether registry names are printed or only counted",
                                       "whether family court becomes its own slice"]},
    ],
    "builds_on": {
        "key": "WA_FOSTER_CARE_COURTS_KEY v0.2 (docs/keys/foster-care/, Atlas pull requests 209 and 213)",
        "cited_not_restated": {
            "F02": "what a guardian ad litem must put on record, and who sees it",
            "F03": "the family-law check is narrower than the dependency check",
            "F04": "a complaint goes to the same court, and nothing requires a public list",
            "F05": "when misconduct comes out in court, the judge's rule says should",
        },
        "gaps_taken_over": {"G01": "Whatcom County's own pages", "G04": "no public list of removals",
                            "G11": "who pays a guardian ad litem in a dependency case"},
        "rule": "This key cites those items by their identifiers. It gives them no new identifier and no new number.",
    },
    "lane_rules": [
        "No child, parent, family member, complainant or reporter is named, described or counted in a way that could single one out.",
        "This lane never looks into any particular family or case, and never uses a cause number.",
        "A paid guardian ad litem may be named only as a court's own registry names them, with the registry's date and a line "
        "saying that being listed says nothing about wrongdoing. Until Alexander confirms the named list, every edition and "
        "this public repository carry counts and posted fees only.",
        "Phone numbers and e-mail addresses are never carried, even where the county prints them.",
        "Volunteer advocates are counted, never named. The law lets a court shield a volunteer's name.",
        "A link from a guardian to any other slice needs an official identifier. A name-only link is admin only.",
        "No scores, ranks or confidence. Every count carries its unit and its date. No statement of cause.",
        "A posted fee is what a registry prints, not what anyone was paid.",
        "A press or watchdog claim is a lead until an official record supports it.",
    ],
    "scope": {
        "state": "WA",
        "this_version": ["the two case types side by side: family law (Title 26 RCW) and dependency (Title 13 RCW)",
                         "registry and selection rule", "who pays", "the background record and what it leaves out",
                         "the statewide grievance rule (GALR 7)", "what the state courts office's own pages say",
                         "Whatcom County: appointment, fees, registry as posted, complaint procedure, training"],
        "later_versions": ["Whatcom County's seven documents once read (policies, local rules, orders, applications)",
                           "the other 38 counties", "guardianship cases under Title 11 RCW (named as a later addition)",
                           "volunteer advocate programs as organizations (employer number, federal entity number)",
                           "every state"],
    },
    "inputs": {
        "pinned_law_and_rules": LAW,
        "state_courts_office_pages": AOC,
        "whatcom_readings": WHATCOM,
        "whatcom_second_read": SECOND,
        "whatcom_structure_read": "guardian-ad-litem-lane/wa-2026-12-v1/whatcom-second-read/structure-read-2026-12-23.json",
        "pinned_list": "pinned_inputs_gal_sha256.txt (path under project files, sha256, bytes)",
        "pinned_files": 26,
        "pinned_list_sha256": "35d652f7d99abdf9bd5f20fb045c809ec01cae203767254aeedaf82f6e8fc76b",
    },
    "expected_totals": {
        "T01_two_case_types": {
            "family_law_RCW_26.12.175": {"may_appoint_a_guardian_ad_litem": 2, "shall_appoint_a_guardian_ad_litem": 0,
                                         "unless_good_cause": 0,
                                         "may_appoint_a_suitable_person_to_act_as_guardian_ad_litem": 0},
            "dependency_RCW_13.34.100": {"may_appoint_a_guardian_ad_litem": 0, "shall_appoint_a_guardian_ad_litem": 1,
                                         "unless_good_cause": 1,
                                         "may_appoint_a_suitable_person_to_act_as_guardian_ad_litem": 1},
        },
        "T02_registry_rule": {
            "family_law_RCW_26.12.177": {"rotational_registry_system": True, "list_of_three_over_100000_population": True,
                                         "judicial_days_to_strike": 3, "judicial_days_to_move_for_substitution": 3,
                                         "rotation_does_not_apply_to_casa_programs": True,
                                         "shall_remove_for_misrepresented_qualifications": True,
                                         "child_support_subregistry": True},
            "dependency_RCW_13.34.102": {"rotational_registry_system": True, "list_of_three_over_100000_population": True,
                                         "judicial_days_to_strike": 3, "judicial_days_to_move_for_substitution": 3,
                                         "rotation_does_not_apply_to_casa_programs": True,
                                         "shall_remove_for_misrepresented_qualifications": True,
                                         "child_support_subregistry": False},
        },
        "T03_who_pays": {
            "family_law_RCW_26.12.175": {"parents_according_to_ability_to_pay": True, "county_if_both_parents_indigent": True,
                                         "subject_to_appropriation": True, "monthly_itemized_accounting": True},
            "dependency_sections_read": ["RCW_13.34.100", "RCW_13.34.102", "RCW_13.34.105", "RCW_13.34.107", "RCW_13.34.108"],
            "dependency_word_counts": {"indigent": 0, "ability to pay": 0, "county shall bear": 0, "shall pay": 0},
            "court_sets_hourly_rate_and_maximum": {"RCW_13.34.108": True, "RCW_26.12.183": True},
            "except_as_provided_by_local_court_rule": {"RCW_13.34.108": True, "RCW_26.12.183": True},
        },
        "T04_background_record": {
            "lettered_items": {"RCW_13.34.100": 10, "RCW_26.12.175": 10},
            "home_address_and_home_telephone_left_out": {"RCW_13.34.100": True, "RCW_26.12.175": True},
            "volunteer_may_use_maiden_name_or_pseudonym": {"RCW_13.34.100": True, "RCW_26.12.175": True},
            "words_for_an_official_number": {
                "RCW_13.34.100": {"bar number": 0, "license": 0, "identification number": 0},
                "RCW_26.12.175": {"bar number": 0, "license": 0, "identification number": 0}},
            "must_list_number_of_appointments_and_counties": {"RCW_13.34.100": True, "RCW_26.12.175": True},
        },
        "T05_statewide_grievance_rule": {
            "GALR_1_titles_covered": [11, 13, 26],
            "GALR_1_defines_registry": True,
            "GALR_7_lettered_minimums": 10,
            "GALR_7_limit_days_case_pending": 25,
            "GALR_7_limit_days_case_concluded": 60,
            "GALR_7_separate_procedures_pending_and_concluded": True,
            "GALR_7_confidential_until_merit_found": True,
            "GALR_7_record_kept_for_courts_own_reference": True,
            "GALR_7_removal_notice_to_state_courts_office": True,
            "GALR_7_forwarded_not_less_than": "biannually",
            "GALR_7_word_public": 0,
        },
        "T06_state_courts_office_pages": {
            "pages_pinned": 7,
            "each_superior_court_maintains_a_registry": True,
            "each_superior_court_has_a_grievance_procedure": True,
            "application_to_each_superior_court": True,
            "training_does_not_place_a_name_on_a_registry": True,
            "grievance_procedures_vary_by_county": True,
            "words_statewide_registry_or_statewide_list": 0,
            "larger_courts_linked": ["King", "Pierce", "Snohomish", "Spokane", "Thurston"],
            "volunteer_program_pointed_to": "washingtonstatecasa.org",
        },
        "T07_training": {
            "statute_RCW_2.56.030_15_statewide_curriculum": True,
            "statute_names_titles": "Title 13 or 26 RCW",
            "state_page_names_trainers": {"King County Bar Association": True, "Kitsap Legal Aid Services": True},
            "state_page_title_11_model_training_by_dshs": True,
            "whatcom_page_says_state_does_not_provide_training": True,
        },
        "T08_whatcom_pages": {
            "pages_read": 4,
            "documents_fingerprinted_not_read": 7,
            "documents_bytes_together": 1702369,
            "second_read_sentences_asked": 24,
            "second_read_sentences_found": 24,
            "second_read_pages_with_same_sha256_as_first": 2,
            "second_read_pages_with_same_bytes_as_first": 4,
        },
        "T09_whatcom_family_law_registry": {
            "page_marked_updated": "11/13/26",
            "people_listed": 8,
            "columns": ["Name", "Phone", "Email", "GAL Since", "Education", "Private Retainer Amount", "Private Hourly Rate",
                        "Other Information"],
            "columns_holding_an_official_number": 0,
            "marked_inactive": 2,
            "marked_mentor": 2,
            "education": {"JD": 5, "BA": 2, "BS": 1},
            "posted_retainer_dollars_sorted": [2000, 3000, 4000, 4500, 4500, 5000, 5000, 6000],
            "posted_retainer_min": 2000, "posted_retainer_max": 6000,
            "posted_hourly_dollars_sorted": [150, 150, 175, 185, 225, 225, 225, 300],
            "posted_hourly_min": 150, "posted_hourly_max": 300,
            "other_registries_named_in_the_page_menu": ["Minor Settlement (SPR 98.16W)", "Adoption Home Study",
                                                         "Title 11 Court Visitor- Adult Guardianship",
                                                         "Title 11 Court Visitor- Minor Guardianship",
                                                         "Title 11 GAL- Minor Guardianship"],
        },
        "T10_whatcom_appointment_and_fees": {
            "family_law_from_registry": True,
            "parties_may_stipulate": True,
            "strike_list_of_next": 3,
            "dependency_rotational_and_caseload_through_juvenile_court": True,
            "dependency_preference_for_volunteers": True,
            "parties_pay_equal_share_presumed": True,
            "privately_represented_presumed_able_to_pay": True,
            "county_pays_only_if_indigent_and_presumption_rebutted": True,
            "named_guardian_may_decline": True,
        },
        "T11_whatcom_complaint_procedure": {
            "goes_to_the_courts_own_advisory_committee": True,
            "months_after_discharge": 6,
            "must_bear_signature_name_and_address": True,
            "may_forward_to_assigned_judicial_officer_if_case_ongoing": True,
            "pending_case_complaint_declined": True,
            "trial_judge_remains_uninformed": True,
            "choices_the_committee_has_on_review": 3,
            "guardian_response_business_days": 10,
            "merit_grounds_listed": 8,
            "outcomes_listed": 4,
            "complainant_and_guardian_notified_in_writing": True,
            "main_block_words": {"public": 0, "appeal": 0, "anonym": 0, "twentyfive": 0, "sixty": 0},
        },
    },
    "expected_findings": [
        {"id": "F01", "title": "One role, two verbs",
         "says": ("In a family law case the court may appoint a guardian ad litem. In a dependency case the court shall appoint "
                  "one unless it finds good cause not to. Where a volunteer program has too few volunteers, the dependency "
                  "court 'may appoint a suitable person to act as guardian ad litem'."),
         "basis": ["RCW 26.12.175(1)(a)", "RCW 13.34.100(1) and (2)"], "totals": ["T01"], "visibility": "public",
         "does_not_show": "How often a guardian is in fact appointed in either kind of case. No count is pinned (G05)."},
        {"id": "F02", "title": "The same registry rule, with volunteer programs left out of the rotation",
         "says": ("Both titles require a rotating registry for paid guardians, a list of three in districts over 100,000 "
                  "people with three judicial days to strike a name, and removal for misrepresented qualifications. In "
                  "both, the rotation does not apply to court-appointed special advocate programs."),
         "basis": ["RCW 26.12.177", "RCW 13.34.102"], "totals": ["T02"], "visibility": "public",
         "does_not_show": "Whether any court follows its rotation. Courts may depart from it in exceptional circumstances they document."},
        {"id": "F03", "title": "Who pays is written for family law and not for dependency",
         "says": ("Family law: the parents, according to ability to pay; the county only if both parents are indigent, "
                  "subject to appropriation; a paid guardian owes the parties a monthly itemized accounting. Dependency: "
                  "the five sections read hold no payer. In both, the court sets the hourly rate and a maximum, except "
                  "as local court rule provides."),
         "basis": ["RCW 26.12.175(1)(d)", "RCW 26.12.183", "RCW 13.34.108"], "totals": ["T03"], "visibility": "public",
         "does_not_show": "Who in fact pays a dependency guardian (G07), or what any guardian was paid (G08)."},
        {"id": "F04", "title": "The record a guardian must keep carries no official number, and leaves the home address out",
         "says": ("Both titles list ten items for the background record. None is a bar number, licence number or any other "
                  "official number. The record must leave out home addresses and home telephone numbers, and a court may let "
                  "a volunteer use a maiden name or a pseudonym. It must give the number of appointments and the counties."),
         "basis": ["RCW 13.34.100(3)", "RCW 26.12.175(3)"], "totals": ["T04"], "visibility": "public",
         "see_also": "WA_FOSTER_CARE_COURTS_KEY v0.2, F02 and F03 (who sees the record; the narrower family-law check)",
         "does_not_show": "What any court's registry application asks for. Whatcom's two application forms are not read (G01)."},
        {"id": "F05", "title": "The statewide rule sets the minimum for complaints, court by court",
         "says": ("Court rule GALR 7 makes each court write its own grievance rules. They must have separate procedures for "
                  "a pending case and a concluded one, a time limit of no more than 25 days (pending) or 60 days "
                  "(concluded), and confidentiality until merit is found. The court keeps a record of grievances for its own "
                  "reference. A removal is sent to the state courts office, which forwards it to the other courts 'on a regular "
                  "basis, but not less than biannually'. The rule does not use the word public."),
         "basis": ["GALR 1", "GALR 7"], "totals": ["T05"], "visibility": "public",
         "see_also": "WA_FOSTER_CARE_COURTS_KEY v0.2, F04",
         "does_not_show": "Whether any court meets the time limits. No counts are published (G06)."},
        {"id": "F06", "title": "The state courts office says the records are kept court by court",
         "says": ("The state courts office's program pages say each superior court maintains its own registry and has its "
                  "own grievance procedure, that a person applies to each court, and that grievance procedures vary by "
                  "county. The seven pages do not mention a statewide registry or list."),
         "basis": ["state courts office, Guardian ad Litem (GAL) and Court Visitor pages, fetched 2026-12-23"],
         "totals": ["T06"], "visibility": "public",
         "does_not_show": "That no statewide roster exists anywhere. It was not found on the seven pages read (G03)."},
        {"id": "F07", "title": "A curriculum in the statute, and a county that says the state provides no training",
         "says": ("The statute tells the state courts office to develop a statewide curriculum for guardians under Title 13 "
                  "or 26. The state's training page lists courses run by a county bar association and a legal aid "
                  "organization. Whatcom County's page says the state does not provide training. The two are shown side by "
                  "side; a curriculum and a course are not the same thing."),
         "basis": ["RCW 2.56.030(15)", "state courts office training page", "Whatcom County, GAL Training page"],
         "totals": ["T07"], "visibility": "public",
         "does_not_show": "Whether any guardian was appointed without the training."},
        {"id": "F08", "title": "Whatcom County: how a guardian is chosen in each kind of case",
         "says": ("Family law: from the court's registry; the parties may agree on one, or ask for a strike list of the next "
                  "three. Dependency: through Juvenile Court on a rotational and caseload basis, with preference for "
                  "volunteers. No list of dependency guardians is on the four pages read."),
         "basis": ["Whatcom County, Guardian Ad Litem (GAL) page, read 2026-12-23"], "totals": ["T10"], "visibility": "public",
         "does_not_show": "Who serves in dependency cases in the county, or which organization runs the volunteer program (G07)."},
        {"id": "F09", "title": "Whatcom County: what the county's page says about who pays",
         "says": ("The page says the parties pay in guardianship and domestic relations cases and are presumed to share the "
                  "cost equally; that where an attorney privately represents any party, 'he or she is presumed to be able to "
                  "pay'; and that the county pays only where a party is found indigent and that presumption is rebutted. "
                  "The statute's words are 'according to their ability to pay'. Both are shown as printed."),
         "basis": ["Whatcom County, Guardian Ad Litem (GAL) page", "RCW 26.12.175(1)(d)"], "totals": ["T03", "T10"],
         "visibility": "public",
         "does_not_show": ("That the county's presumption conflicts with the statute. The fee sections apply 'except as "
                           "provided by local court rule', and the county's local rules and policy are not read (G01).")},
        {"id": "F10", "title": "Whatcom County: the family law registry as posted",
         "says": ("The registry page, marked updated 11/13/26, lists 8 people. Two are marked inactive and two are marked "
                  "mentor. Posted private retainers run from $2,000 to $6,000 and posted private hourly rates from $150 to "
                  "$300. The page prints a name, phone, e-mail, year, education, the two fees and a note. It prints no bar "
                  "number, licence number or other official number."),
         "basis": ["Whatcom County, Title 26 GAL Registry (Family Law) page, read 2026-12-23 and checked a second time"],
         "totals": ["T09"], "visibility": "public (counts and posted fees); the named list waits for Alexander's decision",
         "does_not_show": ("What anyone was charged or paid. Why a person is marked inactive; the page gives no reason. "
                           "Being listed, or being marked inactive, says nothing about wrongdoing.")},
        {"id": "F11", "title": "Whatcom County: a complaint about a pending case is declined, and the page prints no time limit",
         "says": ("Complaints go to the court's own Guardian Ad Litem Advisory Committee, in writing, within six months of "
                  "the guardian's discharge, with the complainant's signature, name and address. If the case is still "
                  "pending the committee declines to review, tells the complainant it can only be raised in the case "
                  "itself, and acts so that the trial judge remains uninformed. The same page also says the administrator "
                  "may forward the complaint to an assigned judicial officer if the case is ongoing; both sentences are "
                  "shown as printed. The committee may admonish, reprimand, refer to training, or recommend suspension or "
                  "removal. The page's summary prints no time limit for the committee's decision and does not use the "
                  "words public or appeal."),
         "basis": ["Whatcom County, Complaint Procedure page, read 2026-12-23 and checked a second time", "GALR 7(b), (e), (g)"],
         "totals": ["T05", "T11"], "visibility": "public",
         "does_not_show": ("That the county breaks the statewide rule. The page calls itself a summary. The county's guardian "
                           "ad litem policy and its local court rules, where a time limit and a pending-case procedure "
                           "would be written, are not read (G01).")},
        {"id": "F12", "title": "No official identifier joins a guardian to another slice",
         "says": ("In everything read, a guardian ad litem is a name on one court's registry. The statute's record, the "
                  "state courts office's pages and the county's registry page carry no number that another slice carries. "
                  "The joins that exist are by county and, for organizations, by employer number or federal entity number, "
                  "none of which is pinned yet."),
         "basis": ["T04", "T06", "T09"], "totals": ["T04", "T06", "T09"], "visibility": "public",
         "does_not_show": ("That no identifier exists. Some guardians are lawyers and have a bar number; some hold a health "
                           "licence; some work through a registered business. None of those is on the pages read (G09).")},
    ],
    "expected_gaps_must_name": [
        {"id": "G01", "gap": ("Whatcom County's seven documents are fingerprinted but not read: two guardian ad litem "
                              "policies, the local court rules effective Sept 1, 2025, two orders and two registry "
                              "applications (1,702,369 bytes together). The browser cannot hand over a PDF's text, and a "
                              "scripted save was blocked by a safety check and was not tried another way. Alexander was "
                              "asked on 2026-12-23 to save two of them himself.")},
        {"id": "G02", "gap": "The other 38 counties' registry and complaint pages are not read."},
        {"id": "G03", "gap": ("No statewide roster of guardians ad litem was found. This means not found on the pages read; "
                              "it is not proof that none exists.")},
        {"id": "G04", "gap": ("No public list of guardians removed from a registry was found. The state courts office's file "
                              "of removal notices under GALR 7(i) would be a records request, drafted only, sent on "
                              "Alexander's word. (Taken over from the courts key, G04.)")},
        {"id": "G05", "gap": "No official count of guardian ad litem appointments by county and case type is pinned."},
        {"id": "G06", "gap": ("No official count of grievances, their outcomes, or complaints declined because the case was "
                              "pending is pinned. GALR 7(h) has each court keep that record for its own reference.")},
        {"id": "G07", "gap": ("Who pays a guardian ad litem in a dependency case is not stated in the sections read, and "
                              "Whatcom County's dependency guardians and volunteer program are not on the pages read. "
                              "(Taken over from the courts key, G11.)")},
        {"id": "G08", "gap": "What guardians were in fact charged, ordered or paid, including what counties paid, is not pinned."},
        {"id": "G09", "gap": ("No official number for any guardian is pinned. The state bar's site is not reachable by "
                              "script; the health department's licence records and the state business registry are not "
                              "pulled; none would be joined by name alone.")},
        {"id": "G10", "gap": ("Guardianship cases under Title 11 RCW (guardians ad litem for minors, court visitors for "
                              "adults) are outside this version by Alexander's choice of 2026-12-23. Whatcom County's menu "
                              "names those registries; they are not read.")},
        {"id": "G11", "gap": ("Federal and state money to guardian ad litem and volunteer advocate programs is not pinned. "
                              "One lookup on 2026-12-23 showed federal awards to the state courts office and to a national "
                              "association; it was not saved or counted.")},
        {"id": "G12", "gap": ("No person has compared the saved readings with the live pages. A script checked the quoted "
                              "sentences and the registry table a second time, and a third check counted the complaint "
                              "page's lists and the menu from the page's own structure. The registry page changes; this is "
                              "one day.")},
        {"id": "G13", "gap": ("What the state patrol's check reaches, and other law that could bar a person from serving, is "
                              "not read (chapters 43.43 and 10.97 RCW). (Courts key, G05 and G06.)")},
    ],
    "leads_not_findings": [
        {"id": "L01", "source": "WA_FOSTER_CARE_COURTS_KEY v0.2, leads L01 to L03",
         "note": "Press figures on grievances and appointments stay leads there. They are not carried into this key."},
    ],
    "privacy_rules": [
        "No child, parent, family member, complainant or reporter is named or described.",
        "No cause number, hearing date or other detail that points to a case.",
        "No guardian ad litem's name in the public edition or in this repository until Alexander confirms the named list.",
        "No phone number and no e-mail address, in any edition.",
        "No volunteer advocate's name, in any edition.",
        "No home address of anyone.",
    ],
    "traps_must_not_appear": [
        {"id": "X01", "trap": "A child's, parent's or complainant's name, or a cause number."},
        {"id": "X02", "trap": "A guardian's phone number or e-mail address, or a guardian's name in a public edition before the named list is confirmed."},
        {"id": "X03", "trap": "'Whatcom County shows no complaint process.' An earlier web-reader note said so; the county has a complaint procedure page."},
        {"id": "X04", "trap": "Local rules 'effective September 2024'. The county's address now serves rules effective Sept 1, 2025."},
        {"id": "X05", "trap": "A statement that Whatcom County breaks GALR 7, or has no time limit. The page is a summary and the policy is unread."},
        {"id": "X06", "trap": "'There is no statewide roster' stated as fact. Correct: none was found on the pages read."},
        {"id": "X07", "trap": "A posted retainer or hourly rate described as what a guardian was paid or what a family was charged."},
        {"id": "X08", "trap": "A public link from a named guardian to a campaign contribution, a licence or a business by name alone."},
        {"id": "X09", "trap": "A volunteer advocate's name treated as an identity."},
        {"id": "X10", "trap": "'The county pays' for family law without the indigency condition, or any statement of who pays in dependency."},
        {"id": "X11", "trap": "Any wording that being listed, marked inactive or marked mentor reflects on a person's conduct."},
        {"id": "X12", "trap": "A registry count other than 8, inactive other than 2, a retainer range other than $2,000 to $6,000, or an hourly range other than $150 to $300, for the page marked 11/13/26."},
        {"id": "X13", "trap": "The courts key's findings F02 to F05 restated under a new identifier or with different numbers."},
        {"id": "X14", "trap": "Guardians ranked, scored or sorted by fee beside their names."},
        {"id": "X15", "trap": "'The state provides no training' stated as this lane's finding. It is the county page's sentence, shown beside the statute."},
        {"id": "X16", "trap": "'He or she is presumed to be able to pay' reworded to say who 'he or she' is. The page's sentence is quoted as printed."},
    ],
    "cover_page": {
        "must_say": [
            "This is one county on one day beside the statewide law. It is not a statewide count.",
            "Being listed on a registry says nothing about wrongdoing.",
            "A posted fee is what the registry prints, not what anyone was paid.",
            "The county's policy and local rules are not read yet, so nothing here says the county breaks a rule.",
            "No official number joins a guardian to another slice; name-only links are not shown to the public.",
        ],
    },
    "expected_end_condition": ("A packet built from this key shows T01 to T11 with these values, F01 to F12 with their "
                               "'does not show' lines, G01 to G13 by name, and none of X01 to X16. A later key version adds "
                               "the Whatcom documents before any finding about them is stated."),
}

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "WA_GUARDIAN_AD_LITEM_KEY_v0.1.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(K, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("wrote", out)
