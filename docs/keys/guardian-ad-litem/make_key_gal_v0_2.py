#!/usr/bin/env python3
"""Writes WA_GUARDIAN_AD_LITEM_KEY_v0.2.json from v0.1 plus the typed changes below.

Version 0.2 adds two Whatcom County documents that v0.1 had fingerprinted but not read: the guardian ad litem
policy (WCO 9.00 to 9.07) and the local court rules effective September 1, 2025. Every v0.1 total, finding,
gap and trap is carried forward. Rows that change are listed in "changes_from_v0_1"; no row is deleted.

Every new value below was typed from reading the two documents on 2026-12-23. This script opens no source
file; it opens only the v0.1 key beside it. The independent recount reads the documents.

Run:  python3 -I make_key_gal_v0_2.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.1.json"), encoding="utf-8"))
DOCS = "guardian-ad-litem-lane/wa-2026-12-v1/whatcom-documents"


def row(rows, ident):
    hit = [r for r in rows if r["id"] == ident]
    assert len(hit) == 1, ident
    return hit[0]


K["key_version"] = "0.2"
K["status"] = ("answer key for the Washington proof set of the guardian ad litem lane; Whatcom County is the first "
               "county example, now with its guardian ad litem policy and local court rules read; no builder exists "
               "yet and no packet has been built from this key")
K["decided"] += [
    {"when": "2026-12-23T08:46Z", "who": "Alexander (project thread)", "exact_words": "Merge.",
     "what": "Key v0.1 (Atlas pull request 219) merged on his word."},
    {"when": "2026-12-23T08:49Z to 08:50Z", "who": "Alexander (project thread, two attachments, no words)",
     "what": ("He downloaded the county's guardian ad litem policy and local court rules from the county's own links "
              "and attached them. Both match the fingerprints recorded when the pages were first read.")},
]
K["scope"]["this_version"] += ["Whatcom County's local court rules on guardians ad litem and on grievances (WCGAL 7.1 to 7.7, "
                               "WCSPR 94.01, WCJuCR 2.4)",
                               "Whatcom County's guardian ad litem policy (WCO 9.00 to 9.07)"]
K["scope"]["later_versions"][0] = ("Whatcom County's five documents still unread (the older policy, two orders, two "
                                   "applications)")
K["inputs"]["whatcom_documents"] = {
    "folder": DOCS,
    "files": ["whatcom_33851_GAL-POLICY.pdf", "whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "RECEIPT.tsv"],
    "how_they_got_here": ("Downloaded by Alexander from the county's links and attached to the project thread on "
                          "2026-12-23. The county's site refuses the cloud machine, and a scripted save to his computer "
                          "was blocked by a safety check and was not tried another way."),
    "both_match_fingerprints_recorded_at_first_read": True,
    "how_read": ("The policy (14 pages) was read in full. The local rules (81 pages) were read by eye on the pages "
                 "that hold the guardian rules (34, 35, 52 to 55, 71) and the two Title 11 appointment passages; the "
                 "rest was searched by word, not read."),
}
K["inputs"]["pinned_list"] = "pinned_inputs_gal_v0_2_sha256.txt"
K["inputs"]["pinned_files"] = 29
K["inputs"]["pinned_list_sha256"] = "@@LIST_SHA@@"

# ---------------------------------------------------------------- new totals
T = K["expected_totals"]
T["T12_whatcom_local_rules"] = {
    "effective": "September 1, 2025",
    "pages": 81,
    "guardian_rules_WCGALR_rescinded": True,
    "rescinded_page_points_to": ["WCSPR 94.01 (a)", "WCSPR 98.16 (c)", "WCSPR 98.16 (d)(8)", "WCJuCR 2.4"],
    "grievance_rules": ["WCGAL 7.1", "WCGAL 7.2", "WCGAL 7.3", "WCGAL 7.4", "WCGAL 7.5", "WCGAL 7.6", "WCGAL 7.7"],
    "WCGAL_7.2_months_after_discharge": 6,
    "WCGAL_7.2_must_bear_signature_name_and_address": True,
    "WCGAL_7.3_may_forward_to_assigned_judicial_officer_if_case_ongoing": True,
    "WCGAL_7.3_choices_on_review": 3,
    "WCGAL_7.3_pending_case_complaint_declined": True,
    "WCGAL_7.3_trial_judge_remains_uninformed": True,
    "WCGAL_7.3_guardian_response_business_days": 10,
    "WCGAL_7.3_merit_grounds_listed": 8,
    "WCGAL_7.3_bracket": "[Effective 9/1/00; Revised 9/1/19, 9/1/25]",
    "WCGAL_7.4_outcomes_listed": 4,
    "WCGAL_7.4_recommendation_goes_to_the_presiding_judge": True,
    "WCGAL_7.4_complainant_and_guardian_notified_in_writing": True,
    "WCGAL_7.5_confidential_unless_committee_finds_merit": True,
    "WCGAL_7.5_no_merit_records_not_disclosed_except_by_court_order": True,
    "WCGAL_7.6_days_if_case_pending": 25,
    "WCGAL_7.6_days_if_case_concluded": 60,
    "WCGAL_7.6_bracket": "[Effective 9/1/00]",
    "grievance_rule_brackets": {"WCGAL 7.1": "[Effective 9/1/00; Revised 9/1/19]",
                                "WCGAL 7.2": "[Effective 9/1/00; Revised 9/1/19]",
                                "WCGAL 7.3": "[Effective 9/1/00; Revised 9/1/19, 9/1/25]",
                                "WCGAL 7.4": "[Effective 9/1/00]", "WCGAL 7.5": "[Effective 9/1/00]",
                                "WCGAL 7.6": "[Effective 9/1/00]", "WCGAL 7.7": "[Effective 9/1/00]"},
    "WCGAL_7.7_removal_notice_to_state_courts_office": True,
    "WCGAL_7.7_incoming_removal_notice_goes_to_presiding_judge": True,
    "grievance_section_words": {"appeal": 0, "public": 0, "conflict": 0, "fairness": 0, "casa": 0, "volunteer": 0,
                                "sanction": 0, "record": 1},
    "WCSPR_94.01_appointed_from_registry_under_RCW_26.12.175": True,
    "WCSPR_94.01_registry_list_on_the_courts_website": True,
    "WCSPR_94.01_parties_encouraged_to_stipulate": True,
    "WCSPR_94.01_strike_list_of_next": 3,
    "WCSPR_94.01_each_party_may_strike": 1,
    "WCSPR_94.01_monthly_itemized_accounting": True,
    "WCSPR_94.01_payment_due_days_after_billing": 15,
    "WCSPR_94.01_enforced_by_contempt": True,
    "WCSPR_94.01_words_jail_time": 1,
    "WCSPR_94.01_bracket": "[Effective 9/1/24]",
    "WCJuCR_2.4_first_seeks_a_volunteer_from_the_courts_casa_program": True,
    "WCJuCR_2.4_casa_program_managed_by_judicial_GR_29_employees": True,
    "WCJuCR_2.4_otherwise_a_suitable_person_who_may_be_a_judicial_employee": True,
    "WCJuCR_2.4_court_does_not_have_a_guardian_ad_litem_program_as_defined": True,
    "WCJuCR_2.4_definition_cited": "RCW 13.34.030 (13)",
    "WCJuCR_2.4_bracket": "[Effective 9/1/24]",
    "whole_document_words": {"equally share": 0, "presumed to be able to pay": 0, "indigen": 2},
    "county_web_summary_saved_reading_words": {"deemed confidential": 0, "court order": 0,
                                               "Administrative Office of the Courts": 0},
}
T["T13_whatcom_guardian_ad_litem_policy"] = {
    "pages": 14,
    "policies": ["WCO 9.00", "WCO 9.01", "WCO 9.02", "WCO 9.03", "WCO 9.04", "WCO 9.05", "WCO 9.06", "WCO 9.07"],
    "WCO_9.00_committee_composition_items": 4,
    "WCO_9.00_guardians_on_committee_at_least": 2,
    "WCO_9.00_grievances_resolved_pursuant_to_local_rules": True,
    "WCO_9.01_application_lettered_items": 9,
    "WCO_9.01_application_asks_license_or_professional_enrollment_number": True,
    "WCO_9.01_application_statement_of_no_criminal_history": True,
    "WCO_9.01_supporting_documentation_lettered_items": 8,
    "WCO_9.01_state_patrol_forms_including_fingerprinting": True,
    "WCO_9.01_recertification_education_hours_in_prior_12_months": "7.5",
    "WCO_9.01_mentor_years_experience": 5,
    "WCO_9.01_mentor_completed_cases": 4,
    "WCO_9.01_no_one_with_aps_cps_finding_or_criminal_conviction": True,
    "WCO_9.01_no_license_suspension_or_pending_action_within_years": 20,
    "WCO_9.01_cites_RCW_11.88.090": 2,
    "WCO_9.02_registry_kept_under": "RCW Chapters 26.09, 26.10, 26.26, 11.88 and SPR 98.16W",
    "WCO_9.02_registries_shall_not_include_volunteer_or_casa_programs": True,
    "WCO_9.02_adoption_and_minor_settlement_registries_informational_only": True,
    "WCO_9.02_annual_update_deadline": "October 1",
    "WCO_9.02_removed_or_suspended_for_cause_after_committee_review": True,
    "WCO_9.02_emergency_suspension_by_court_administrator": True,
    "WCO_9.02_reapply_no_sooner_than_months": 24,
    "WCO_9.03_title_11_strict_rotation": True,
    "WCO_9.03_court_may_but_is_not_obligated_to_appoint_stipulated_person": True,
    "WCO_9.03_court_employees_not_eligible_for_private_pay_cases": True,
    "WCO_9.04_heading_A": "PUBLIC ACCESS RECORDS",
    "WCO_9.04_application_cv_and_certificates_available_to_parties_on_request": True,
    "WCO_9.04_separate_file_holds_complaints_and_evaluations": True,
    "WCO_9.04_that_file_not_available_for_public_review": True,
    "WCO_9.05_no_guardian_required_to_serve_without_payment": True,
    "WCO_9.05_indigency_bench_may_adopt_a_fee_scale": True,
    "WCO_9.05_order_maximum_wording": "without agreement by the parties or additional court review",
    "WCO_9.05_retainer_replenished_when_balance_falls_to_dollars": 500,
    "WCO_9.05_work_suspended_if_not_replenished_within_days": 10,
    "WCO_9.05_words_jail_time": 1,
    "WCO_9.05_private_pay_governed_by": "RCW 26.12.175(d)",
    "WCO_9.07_access_to_sealed_court_files_within_scope": True,
    "whole_document_words": {"presum": 0, "equal": 0, "indigen": 2, "appeal": 0, "title 13": 0, "13.34": 0, "dependency": 1,
                             "twenty-five": 0, "sixty": 0},
}

# ---------------------------------------------------------------- rows that change
changes = []


def change(kind, ident, field, new, why):
    rows = {"finding": K["expected_findings"], "gap": K["expected_gaps_must_name"], "trap": K["traps_must_not_appear"]}[kind]
    r = row(rows, ident)
    changes.append({"id": ident, "field": field, "was": r[field], "why": why})
    r[field] = new


change("finding", "F09", "does_not_show",
       ("That the county's presumption conflicts with the statute. The county's local rules and its guardian ad litem "
        "policy WCO 9.00 to 9.07 are now read (F18): neither holds the page's sentences on an equal share or on a "
        "privately represented party being presumed able to pay. The policy says private pay cases 'shall be governed "
        "by RCW 26.12.175(d)'. Where the page's presumption comes from is not known: the county's two order forms, its "
        "older policy and its two application forms are not read (G01). The sentence 'except as provided by local court "
        "rule' is not a reason here: it closes the two fee sections on the hourly rate and maximum, and the who-pays "
        "sentence, RCW 26.12.175(1)(d), has no such exception. The county's sentence also covers guardianship cases, "
        "and the law on who pays in those (Title 11 RCW) is not pinned (G14)."),
       "The two documents F09 named as unread are read.")
change("finding", "F11", "does_not_show",
       ("That the county breaks the statewide rule. The page calls itself a summary, and it is one: it follows local "
        "rules WCGAL 7.1 to 7.4 and stops before 7.5 to 7.7, where the local rules print confidentiality, the 25 and 60 "
        "day limits and the removal notice (F13). The saved reading of the summary does not use the words conflict, "
        "fairness, CASA, volunteer, sanction or record; see F14 for the same words in the local rules themselves."),
       "The local rules are read; the time limit the summary leaves out is in WCGAL 7.6.")
change("gap", "G01", "gap",
       ("Five of Whatcom County's seven documents are still fingerprinted but not read: the older guardian ad litem "
        "policy (document 27886), the Title 26 order appointing a guardian ad litem, the Appendix G billing order, and "
        "the two registry application forms. The policy WCO 9.00 to 9.07 and the local court rules effective Sept 1, "
        "2025 were read on 2026-12-23 after Alexander downloaded them himself."),
       "Two of the seven documents are read.")
change("gap", "G07", "gap",
       ("Who pays a guardian ad litem in a dependency case is not stated in the sections read, nor in Whatcom County's "
        "policy or local rules. Local rule WCJuCR 2.4 says whom the court seeks first (F15); no list of who serves is "
        "published, and volunteers are never named here. (Taken over from the courts key, G11.)"),
       "WCJuCR 2.4 is read.")
change("trap", "X05", "trap",
       ("A statement that Whatcom County breaks GALR 7, or has no time limit. The local rules print 25 and 60 days "
        "(WCGAL 7.6); the county's web page is a summary that leaves them out. Whether a rule that declines a "
        "pending-case complaint meets GALR 7 is not this key's to say."),
       "The local rules are read.")
row(K["expected_findings"], "F12")["see_also"] = "F16 (added in v0.2): the court's application asks for a licence or enrollment number"
changes.append({"id": "F12", "field": "see_also", "was": None, "why": "Pointer added; the finding's words are unchanged."})

# ---------------------------------------------------------------- new findings
K["expected_findings"] += [
    {"id": "F13", "title": "Whatcom County: the local rules print the time limits the web page leaves out, and keep the pending-case decline",
     "says": ("The county's web page follows local rules WCGAL 7.1 to 7.4 and stops there. The local rules go on: 7.5 "
              "makes a complaint 'confidential for all purposes unless the committee has determined that it has merit', "
              "and a record of complaints found without merit 'shall not be disclosed except by court order'; 7.6 says "
              "'Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint "
              "if a case is pending' and within sixty (60) days if filed after the case concludes; 7.7 sends a removal "
              "notice to the state courts office, and has the administrator tell the Presiding Judge when another "
              "county removes someone on this registry. Rule 7.3 a) is the same as the web page: for a case 'then "
              "pending in the court' the committee shall 'decline to review the complaint', and act so 'that the trial "
              "judge remains uninformed'. So one rule declines a pending-case complaint and another gives it 25 days. "
              "Both are shown as printed."),
     "basis": ["Whatcom County Superior Court Local Rules effective September 1, 2025, WCGAL 7.1 to 7.7 (pages 53 to 55)",
               "GALR 7(b), (e), (g), (i)"],
     "totals": ["T05", "T11", "T12"], "visibility": "public",
     "does_not_show": ("That the county breaks the statewide rule, or meets it. Whether declining a complaint counts as "
                       "resolving it is not stated in the rules read. Whether any complaint was resolved inside 25 or 60 "
                       "days is not published (G06).")},
    {"id": "F14", "title": "Whatcom County: what the grievance rules do not mention",
     "says": ("In the seven grievance rules the words appeal, public, conflict, fairness, CASA, volunteer and sanction "
              "do not appear. The word record appears once, in the confidentiality rule. The statewide rule says each "
              "court's rules 'shall establish procedures providing for fair treatment of grievances including "
              "appearance-of-fairness and conflict issues'; that 'Where applicable, local rules shall accommodate the "
              "grievance procedures of Court Appointed Special Advocate(s) (CASA) or other volunteer program(s)'; and "
              "that the court 'shall maintain a record of grievances filed and of any sanctions issued'. The county's "
              "policy keeps complaints in a separate file per guardian that 'will not be available for public review'. "
              "The date brackets printed under rules 7.4 to 7.7 read '[Effective 9/1/00]' with no revision; rules 7.1 "
              "to 7.3 show later revisions. The statewide rule prints 'Amended effective December 10, 2024'."),
     "basis": ["Local rules WCGAL 7.1 to 7.7", "Policy WCO 9.04", "GALR 7(c), (d), (h)"],
     "totals": ["T05", "T12", "T13"], "visibility": "public",
     "does_not_show": ("That the county fails GALR 7(c), (d) or (h). A word count shows which words are absent, not what "
                       "the court does. A conflict or a volunteer program's procedure could be handled in practice or "
                       "in a document not read (G01). The rule names no appeal; that is not proof none is possible. "
                       "What the 2024 amendment to the statewide rule changed is not pinned, so the dates do not show "
                       "that the local rules are out of step with it.")},
    {"id": "F15", "title": "Whatcom County: who is appointed in a dependency case",
     "says": ("Local rule WCJuCR 2.4: when a guardian ad litem is appointed under RCW 13.34 'the court will first seek a "
              "volunteer from the court's CASA program, which is managed by judicial (GR 29) employees. If a volunteer "
              "is not available for appointment, the court will appoint a suitable person, who may be a judicial "
              "employee. The court does not have a \"Guardian ad litem program\" as that term is defined in RCW "
              "13.34.030 (13).' The state statute puts the background record on the program: 'Each guardian ad litem "
              "program shall maintain' it, and a guardian who is not in a program gives it to the court. The county's "
              "policy says its Title 11 and Title 26 registries 'shall not include any Voluntary Guardian ad Litem or "
              "CASA programs', which 'will continue to be administered separately by their respective programs'. The "
              "policy lists the law its registry is kept under as 'RCW Chapters 26.09, 26.10, 26.26, 11.88 and SPR "
              "98.16W'; chapter 13.34 is not in that list or anywhere in the policy."),
     "basis": ["Local rules WCJuCR 2.4 (page 71)", "RCW 13.34.100(3)", "Policy WCO 9.02 A and B"],
     "totals": ["T04", "T12", "T13"], "visibility": "public",
     "does_not_show": ("Who keeps the background record for a dependency guardian in this county, or whether one is "
                       "kept. What RCW 13.34.030(13) says, and what GR 29 says: neither is pinned (G16). Who serves, "
                       "how many, or who pays (G07).")},
    {"id": "F16", "title": "Whatcom County: the court's application asks for a licence or enrollment number, and the public page prints none",
     "says": ("The policy says each registry application shall include 'a listing of the professional credentials, with "
              "license or professional enrollment number'. The court's public registry page prints no such number "
              "(F10). Under the heading 'PUBLIC ACCESS RECORDS' the policy says the application form, resume, training "
              "certificates and certificates of qualification 'will be made available to parties upon request'. Under "
              "'CONFIDENTIAL RECORDS' it says a separate file, with any complaints received or performance "
              "evaluations, 'will not be available for public review'."),
     "basis": ["Policy WCO 9.01 B(1)(a)", "Policy WCO 9.04 A and B", "T09"],
     "totals": ["T09", "T13"], "visibility": "public", "see_also": "F12",
     "does_not_show": ("That any guardian's number is public or can be had by a member of the public: the policy says "
                       "parties, on request. What the application forms ask in fact: both forms are unread (G01). "
                       "No number is pinned, so F12 stands: nothing here joins a guardian to another slice.")},
    {"id": "F17", "title": "Whatcom County: the policy's screening is stricter in words than the statute sections read",
     "says": ("The policy says 'No Guardian ad Litem is permitted on the Whatcom County Registry who has a finding on "
              "his/her record from APS/CPS or an out-of-state equivalent agency, or criminal conviction (including any "
              "deferred or no-contest)'. The application, due at the start and 'annually thereafter', includes a "
              "'Statement of no criminal history'; the supporting documents, on the same schedule, include 'Completed "
              "Washington State Patrol (WSP) forms for criminal records checks, including fingerprinting'. A person "
              "removed may reapply 'no sooner than twenty-four (24) months after removal'."),
     "basis": ["Policy WCO 9.01 B, C, F", "Policy WCO 9.02 H"],
     "totals": ["T13"], "visibility": "public",
     "see_also": "WA_FOSTER_CARE_COURTS_KEY v0.2, F02 and F03 (what the statute requires; cited, not restated)",
     "does_not_show": ("That the policy is applied, or how. No record of a check being done is public. The policy covers "
                       "the Title 11 and Title 26 registries and has no rule for guardians in dependency cases (F15); the "
                       "word dependency appears once, as a kind of law an attorney applicant may have practiced. The policy "
                       "cites RCW 11.88.090; whether that section is still in force was not checked (G17).")},
    {"id": "F18", "title": "Whatcom County: what the policy and the local rule say about payment",
     "says": ("Policy: 'No Guardian ad Litem shall be required to provide services without payment.' 'In cases of "
              "indigency, the Superior Court Bench may adopt a fee scale'. Private pay cases 'shall be governed by RCW "
              "26.12.175(d)'. The order language it requires sets a fee per hour 'up to' an amount, 'the maximum the "
              "guardian ad litem may charge without agreement by the parties or additional court review and approval', "
              "or a retainer to be replenished when it falls to $500, with work suspended if it is not replenished in "
              "ten days. Policy and local rule WCSPR 94.01 both require the order to say the obligation to pay 'may be "
              "enforced by contempt proceedings' and that a party 'may be subject to jail time'. The state statute's "
              "words for the maximum are 'without additional court review and approval'; the policy's form adds "
              "'agreement by the parties'. Neither document holds the web page's sentences on an equal share or on a "
              "privately represented party being presumed able to pay."),
     "basis": ["Policy WCO 9.05", "Local rules WCSPR 94.01 b) (page 35)", "RCW 26.12.183", "RCW 26.12.175(1)(d)"],
     "totals": ["T03", "T10", "T12", "T13"], "visibility": "public", "see_also": "F03, F09",
     "does_not_show": ("What any family was charged, or that anyone was jailed. That the order language conflicts with "
                       "the statute: the fee section applies 'except as provided by local court rule'. Whether a fee "
                       "scale for indigent cases was adopted: none was found in the two documents read. The two order "
                       "forms themselves are unread (G01).")},
]
K["expected_gaps_must_name"] += [
    {"id": "G16", "gap": ("RCW 13.34.030 (the definition of 'guardian ad litem program' that local rule WCJuCR 2.4 cites) "
                          "and court rule GR 29 are not pinned or read.")},
    {"id": "G17", "gap": ("The policy cites RCW 11.88.090 for Title 11 guardians ad litem. Whether that section is in "
                          "force was not checked; Title 11 is outside this version (G10).")},
    {"id": "G18", "gap": ("The local rules were read by eye only on the pages that hold guardian rules (34, 35, 52 to 55, "
                          "71) and two Title 11 passages. The other pages of the 81 were searched by word, not read. "
                          "The policy prints no adoption date in its text; its file name says 'Policy update 2019'. One quoted "
                          "sentence, the policy's fee maximum, was checked on the page image because the text extraction "
                          "puts a stray mark inside it. No second reader has read either document yet.")},
]
K["traps_must_not_appear"] += [
    {"id": "X21", "trap": "'Whatcom County has no time limit for complaints', or the 25 and 60 days given as a fact about what happens. They are the rule's words (WCGAL 7.6); no count of outcomes is published."},
    {"id": "X22", "trap": "A statement that a pending-case complaint in Whatcom County is never reviewed, or is always resolved in 25 days. The rules say both 'decline to review' (7.3) and 25 days (7.6); both are shown."},
    {"id": "X23", "trap": "The court's e-mail address for strike list requests, printed in local rule WCSPR 94.01. No e-mail address is carried."},
    {"id": "X24", "trap": "The web page's who-pays presumption attributed to the local rules or to the policy. It is on the county's web page and in neither document read."},
    {"id": "X25", "trap": "'Whatcom County has no CASA program' or 'no guardian ad litem program' without the rule's words. The rule says the court has a CASA program managed by judicial employees and does not have a 'Guardian ad litem program' as RCW 13.34.030 (13) defines the term."},
    {"id": "X26", "trap": "A guardian's licence or enrollment number, or a statement that the public can obtain one. The policy says the application is available to parties on request."},
    {"id": "X27", "trap": "'Parents are jailed for not paying a guardian.' The rule's words are 'may be subject to jail time' after a contempt hearing; nothing read shows it happening."},
]
K["cover_page"]["must_say"][3] = ("The county's policy and local rules are read; five other county documents are not. Nothing here "
                                 "says the county breaks a rule: the county's words are set beside the statewide rule's words.")
changes.append({"id": "cover_page.must_say[3]", "field": "text",
                "was": "The county's policy and local rules are not read yet, so nothing here says the county breaks a rule.",
                "why": "The two documents are read."})
K["changes_from_v0_1"] = {
    "added": {"totals": ["T12", "T13"], "findings": ["F13", "F14", "F15", "F16", "F17", "F18"],
              "gaps": ["G16", "G17", "G18"], "traps": ["X21", "X22", "X23", "X24", "X25", "X26", "X27"]},
    "changed_rows": changes,
    "carried_forward_unchanged": "T01 to T11; every other finding, gap and trap; the privacy rules; the lane rules.",
    "deleted": [],
}
K["expected_end_condition"] = ("A packet built from this key shows T01 to T13 with these values, F01 to F18 with their "
                               "'does not show' lines, G01 to G18 by name, and none of X01 to X27. A later key version adds "
                               "the five county documents still unread and the other counties, each before any finding "
                               "about it is stated.")

out = os.path.join(HERE, "WA_GUARDIAN_AD_LITEM_KEY_v0.2.json")
text = json.dumps(K, indent=1, ensure_ascii=False) + "\n"
LIST = os.path.join(HERE, "pinned_inputs_gal_v0_2_sha256.txt")
if os.path.exists(LIST):
    import hashlib
    text = text.replace("@@LIST_SHA@@", hashlib.sha256(open(LIST, "rb").read()).hexdigest())
with open(out, "w", encoding="utf-8") as f:
    f.write(text)
print("wrote", out)
