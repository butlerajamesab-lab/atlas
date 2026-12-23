#!/usr/bin/env python3
"""Independent recount for WA_GUARDIAN_AD_LITEM_KEY v0.1.

Reads the pinned sources and derives every total a second way. It shares no code with the key writer or with
any builder. It writes no person's name, phone number or e-mail address.

Run:
  python3 -I gal_key_recount_v1.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> out.json

  courts_inputs_dir  project files foster-care-lane/wa-courts-2026-12-v1/inputs      (law and court rules)
  gal_inputs_dir     project files guardian-ad-litem-lane/wa-2026-12-v1/inputs       (state courts office pages)
  whatcom_dir        project files foster-care-lane/wa-whatcom-2026-12-v1            (page readings and receipt)
  second_read.json   project files guardian-ad-litem-lane/wa-2026-12-v1/whatcom-second-read/second-read-2026-12-23.json

Needs poppler (pdftotext) for the two court rule files.
"""
import csv
import glob
import hashlib
import html
import json
import os
import re
import subprocess
import sys

COURTS, GAL, WHATCOM, SECOND, OUT = sys.argv[1:6]
INPUTS = {}
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10}


def note(path):
    b = open(path, "rb").read()
    INPUTS[os.path.relpath(path, os.path.commonpath([COURTS, GAL, WHATCOM, os.path.dirname(SECOND)]))] = {
        "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    return b


def squash(t):
    t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", t).strip()


def page_text(path):
    t = note(path).decode("utf-8", "replace")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S | re.I)
    return squash(html.unescape(re.sub(r"<[^>]+>", " ", t)))


def rcw(name):
    return page_text(os.path.join(COURTS, "law", "rcw", name + ".htm"))


def rule(name):
    p = os.path.join(COURTS, "rules", name + ".pdf")
    note(p)
    return squash(subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True, check=True).stdout)


def num(word):
    return int(word) if word.isdigit() else WORDNUM[word.lower()]


def one(pattern, text, flags=0):
    m = re.search(pattern, text, flags)
    if not m:
        raise SystemExit("pattern not found: " + pattern)
    return m


V, C = {}, {}

# ---- T01 two case types
s175, s100 = rcw("RCW_26.12.175"), rcw("RCW_13.34.100")
V["T01_two_case_types"] = {
    name: {"may_appoint_a_guardian_ad_litem": t.count("may appoint a guardian ad litem"),
           "shall_appoint_a_guardian_ad_litem": t.count("shall appoint a guardian ad litem"),
           "unless_good_cause": t.count("unless a court for good cause finds the appointment unnecessary"),
           "may_appoint_a_suitable_person_to_act_as_guardian_ad_litem": t.count("may appoint a suitable person to act as guardian ad litem"),
           "requirement_may_be_deemed_satisfied_by_an_independent_attorney": t.count(
               "may be deemed satisfied if the child is represented by an independent attorney in the proceedings"),
           "shall_immediately_appoint_the_person_recommended_by_the_program": t.count(
               "The court shall immediately appoint the person recommended by the program")}
    for name, t in (("family_law_RCW_26.12.175", s175), ("dependency_RCW_13.34.100", s100))}

# ---- T02 registry rule
s177, s102 = rcw("RCW_26.12.177"), rcw("RCW_13.34.102")


def registry(t):
    return {
        "rotational_registry_system": "shall establish a rotational registry system" in t,
        "list_of_three_over_100000_population": bool(re.search(r"population over one hundred thousand, a list of three names", t)),
        "judicial_days_to_strike": num(one(r"within (\w+) judicial days, strike one name", t).group(1)),
        "judicial_days_to_move_for_substitution": num(one(r"within (\w+) judicial days from the appointment, move for substitution", t).group(1)),
        "rotation_does_not_apply_to_casa_programs": "The rotational registry system shall not apply to court-appointed special advocate programs" in t,
        "shall_remove_for_misrepresented_qualifications": bool(re.search(
            r"superior court shall remove any person from the guardian ad litem registry who (has been found to have misrepresented|misrepresents) his or her qualifications", t)),
        "removal_wording": one(r"shall remove any person from the guardian ad litem registry who (.+?)\. \(", t).group(1),
        "substitution_grounds": list(one(
            r"reasonably believes that the appointed guardian ad litem (.+?), (charges .+?), or (has a conflict of interest), the party may", t).groups()),
        "list_of_three_given_with_background_record_and_hourly_rate": bool(re.search(
            r"given to the parties along with the background information (record )?as specified in RCW [\d.]+ ?\(3\), including their hourly rate for services", t)),
        "child_support_subregistry": "subregistry" in t.lower()}


V["T02_registry_rule"] = {"family_law_RCW_26.12.177": registry(s177), "dependency_RCW_13.34.102": registry(s102)}

# ---- T03 who pays
dep_names = ["RCW_13.34.100", "RCW_13.34.102", "RCW_13.34.105", "RCW_13.34.107", "RCW_13.34.108"]
dep = {n: (s100 if n == "RCW_13.34.100" else s102 if n == "RCW_13.34.102" else rcw(n)) for n in dep_names}
s183 = rcw("RCW_26.12.183")
fee = {"RCW_13.34.108": dep["RCW_13.34.108"], "RCW_26.12.183": s183}
V["T03_who_pays"] = {
    "family_law_RCW_26.12.175": {
        "parents_according_to_ability_to_pay": "may order either or both parents to pay for the costs of the guardian ad litem, according to their ability to pay" in s175,
        "county_if_both_parents_indigent": "If both parents are indigent, the county shall bear the cost of the guardian" in s175,
        "subject_to_appropriation": "subject to appropriation for guardians' ad litem services by the county legislative authority" in s175,
        "monthly_itemized_accounting": "shall provide the parties with an itemized accounting of their time and billing for services each month" in s175,
        "court_may_order_either_or_both_parents": "The court may order either or both parents to pay" in s175,
        "word_only_in_subsection_1_d": len(re.findall(r"\bonly\b", one(r"\(d\) The court shall enter an order for costs.+?\(2\)\(a\)", s175).group(0), re.I)),
        "words_local_court_rule_in_the_section": s175.lower().count("local court rule")},
    "dependency_sections_read": dep_names,
    "dependency_word_counts": {w: sum(t.lower().count(w) for t in dep.values())
                               for w in ("indigent", "ability to pay", "county shall bear", "shall pay")},
    "court_sets_hourly_rate_and_maximum": {n: ("shall specify the hourly rate" in t and "shall specify the maximum amount" in t) for n, t in fee.items()},
    "except_as_provided_by_local_court_rule": {n: "This section shall apply except as provided by local court rule" in t for n, t in fee.items()},
    "maximum_is_the_amount_chargeable_without_additional_court_review_and_approval": {
        n: bool(re.search(r"shall specify the maximum amount the guardian ad litem (or investigator under this title )?may charge without additional court review and approval", t))
        for n, t in fee.items()},
    "rates_set_in_the_order_of_appointment_or_earliest_date_and_before_billing": {
        n: ("in the order of appointment or at the earliest date the court is able to determine the appropriate rates and fees "
            "and prior to the guardian ad litem billing for his or her services") in t for n, t in fee.items()},
    "opens_with_an_exception_for_the_subregistry": {
        n: bool(re.search(r"Except for guardians ad litem appointed by the court from the subregistry created under RCW 26\.12\.177 ?\(2\)\(d\)", t))
        for n, t in fee.items()},
    "covers_an_investigator": {n: "investigator" in t.lower() for n, t in fee.items()}}

# ---- T04 background record
rec = {"RCW_13.34.100": s100, "RCW_26.12.175": s175}


def letters(t):
    seg = t[t.index("background information record shall include"):t.index("The background information record shall be updated")]
    found = re.findall(r"\(([a-z])\) ", seg)
    C.setdefault("T04_letters_run_a_to_j", []).append(found == list("abcdefghij"))
    return len(found)


V["T04_background_record"] = {
    "lettered_items": {n: letters(t) for n, t in rec.items()},
    "home_address_and_home_telephone_left_out": {
        n: "shall not include identifying information that may be used to harm a guardian ad litem, such as home addresses and home telephone numbers" in t
        for n, t in rec.items()},
    "volunteer_may_use_maiden_name_or_pseudonym": {n: "maiden names or pseudonyms" in t for n, t in rec.items()},
    "words_for_an_official_number": {n: {w: t.lower().count(w) for w in ("bar number", "license", "identification number", "cause number")}
                                     for n, t in rec.items()},
    "item_g_court_and_cause_number_of_a_removal_for_cause": {
        n: "(g) The names of any counties in which the person was removed from a guardian ad litem registry pursuant to a grievance action, "
           "and the name of the court and the cause number of any case in which the court has removed the person for cause" in t
        for n, t in rec.items()},
    "program_shall_maintain_the_record": {
        n: "program shall maintain a background information record for each guardian ad litem in the program" in t for n, t in rec.items()},
    "guardian_outside_a_program_provides_the_record_to_the_court": {
        n: bool(re.search(r"is not a member of a guardian ad litem program .{0,80}shall provide the background information record to the court", t))
        for n, t in rec.items()},
    "must_list_number_of_appointments_and_counties": {
        n: bool(re.search(r"Number of appointments as a guardian ad litem and (the )?county or counties of appointment", t)) for n, t in rec.items()}}
C["T04_letters_run_a_to_j"] = all(C["T04_letters_run_a_to_j"])

# ---- T05 statewide grievance rule
g1, g7 = rule("GALR_1"), rule("GALR_7")
m = one(r"not be longer than (\d+) days for complaints filed while a case is pending or (\d+) days for complaints filed subsequent to the conclusion", g7)
g7_letters = re.findall(r"\(([a-j])\) [A-Z][^.()]{2,60}\. ", g7)
C["T05_GALR_7_letters_run_a_to_j"] = g7_letters == list("abcdefghij")
V["T05_statewide_grievance_rule"] = {
    "GALR_1_titles_covered": [int(x) for x in one(r"pursuant to Title (\d+), (\d+), or (\d+) RCW", g1).groups()],
    "GALR_1_defines_registry": "Registry shall mean the list of people authorized by the court" in g1,
    "GALR_7_lettered_minimums": len(g7_letters),
    "GALR_7_limit_days_case_pending": int(m.group(1)),
    "GALR_7_limit_days_case_concluded": int(m.group(2)),
    "GALR_7_separate_procedures_pending_and_concluded": "shall establish separate procedures addressing grievances or complaints filed during the pendency of a case" in g7,
    "GALR_7_confidential_until_merit_found": "shall provide for confidentiality of complaints until merit has been found" in g7,
    "GALR_7_record_kept_for_courts_own_reference": "For its own reference purposes, the court shall maintain a record of grievances filed" in g7,
    "GALR_7_removal_notice_to_state_courts_office": "shall send notice of such removal to the Office of the Administrator of the Courts" in g7,
    "GALR_7_forwarded_not_less_than": one(r"but not less than (\w+),", g7).group(1),
    "GALR_7_word_public": len(re.findall(r"\bpublic", g7.lower())),
    "GALR_7_fair_treatment_appearance_of_fairness_and_conflict":
        "shall establish procedures providing for fair treatment of grievances including appearance-of-fairness and conflict issues" in g7,
    "GALR_7_accommodates_volunteer_program_grievance_procedures":
        "local rules shall accommodate the grievance procedures of Court Appointed Special Advocate(s) (CASA) or other volunteer program(s)" in g7,
    "GALR_7_guardian_may_respond_to_the_complaint":
        "shall provide a procedure for any guardian ad litem or court visitor who is the subject of a complaint to respond to the complaint" in g7,
    "GALR_7_record_includes_sanctions_issued":
        "a record of grievances filed and of any sanctions issued pursuant to local court grievance procedure" in g7,
    "GALR_1_also_reaches_RCW_4.08.050_and_4.08.060":
        "These rules shall also apply to guardians ad litem appointed pursuant to RCW 4.08.050 and RCW 4.08.060" in g1,
    "GALR_1_leaves_out_SPR_98.16W_and_chapter_11.96A":
        "shall not be applicable to guardians ad litem appointed pursuant to Special Proceedings Rule (SPR) 98.16W and chapter 11.96A RCW" in g1,
    "GALR_1_amended_effective": one(r"\[Adopted effective [A-Za-z]+ \d+, \d{4}; Amended effective ([A-Za-z]+ \d+, \d{4})\.\]", g1).group(1),
    "GALR_7_amended_effective": one(r"\[Adopted effective [A-Za-z]+ \d+, \d{4}; Amended effective ([A-Za-z]+ \d+, \d{4})\.\]", g7).group(1),
    "statute_note_2000_c_124_s_16_each_superior_court_shall_adopt_grievance_rules": bool(re.search(
        r"Each superior court shall adopt rules establishing and governing procedures for filing, investigating, and adjudicating "
        r"grievances made by or against guardians ad litem under Titles 11 ?, 13 ?, and 26 RCW\.\" \[ ?2000 c 124 s 16 ?\.\]", s100))}

# ---- T06 state courts office pages
aoc_files = sorted(glob.glob(os.path.join(GAL, "aoc-gal-program", "*.html")))
aoc = {os.path.basename(p): page_text(p) for p in aoc_files}
every = " ".join(aoc.values())
V["T06_state_courts_office_pages"] = {
    "pages_pinned": len(aoc_files),
    "each_superior_court_maintains_a_registry": "Each superior court maintains a list, or registry, of individuals who are qualified to serve as GALs" in every,
    "each_superior_court_has_a_grievance_procedure": "Each superior court has a procedure for filing a grievance against a GAL" in every,
    "application_to_each_superior_court": "Application must be made to each superior court in which you wish to serve" in every,
    "training_does_not_place_a_name_on_a_registry": "does not automatically place your name on a county's GAL or court visitor registry" in every,
    "grievance_procedures_vary_by_county": "Grievance procedures vary by county" in every,
    "words_statewide_registry_or_statewide_list": every.lower().count("statewide registry") + every.lower().count("statewide list"),
    "larger_courts_linked": one(r"larger courts are provided? below: (.+?) Governing statutes", every).group(1).split(),
    "volunteer_program_pointed_to": one(r"www\.(washingtonstatecasa\.org)", every).group(1)}
C["T06_receipt_matches_files"] = True
with open(os.path.join(GAL, "RECEIPT.tsv"), encoding="utf-8") as f:
    note(os.path.join(GAL, "RECEIPT.tsv"))
    for row in csv.DictReader(f, delimiter="\t"):
        b = open(os.path.join(GAL, row["path"]), "rb").read()
        if hashlib.sha256(b).hexdigest() != row["sha256"] or len(b) != int(row["bytes"]):
            C["T06_receipt_matches_files"] = False

# ---- Whatcom readings
note(os.path.join(WHATCOM, "RECEIPT-read-in-browser.tsv"))
with open(os.path.join(WHATCOM, "RECEIPT-read-in-browser.tsv"), encoding="utf-8") as f:
    receipt = list(csv.DictReader(f, delimiter="\t"))
second = json.loads(note(SECOND))
structure = json.loads(note(os.path.join(os.path.dirname(SECOND), "structure-read-2026-12-23.json")))


def reading(prefix):
    p = glob.glob(os.path.join(WHATCOM, "read-in-browser", prefix + "_*.txt"))
    assert len(p) == 1, prefix
    raw = note(p[0]).decode("utf-8")
    row = [r for r in receipt if r["saved_reading"].endswith(os.path.basename(p[0]))][0]
    C.setdefault("whatcom_readings_match_receipt", []).append(hashlib.sha256(raw.encode("utf-8")).hexdigest() == row["saved_reading_sha256"])
    return raw.split("\n---\n", 1)[1]


r455, r460, r456, r4432 = (reading(x) for x in ("455", "460", "456", "4432"))
C["whatcom_readings_match_receipt"] = all(C["whatcom_readings_match_receipt"])

# ---- T07 training
train = aoc["aoc_gal_program_item_2622.html"]
V["T07_training"] = {
    "statute_RCW_2.56.030_15_statewide_curriculum": "a comprehensive statewide curriculum for persons who act as guardians ad litem" in rcw("RCW_2.56.030"),
    "statute_names_titles": one(r"persons who act as guardians ad litem under (Title [\d or]+ RCW)", rcw("RCW_2.56.030")).group(1),
    "state_page_names_trainers": {n: n in train for n in ("King County Bar Association", "Kitsap Legal Aid Services")},
    "state_page_title_11_model_training_by_dshs": "the Department of Social and Health Services is tasked with developing model training for court visitors and guardians ad litem" in train,
    "whatcom_page_says_state_does_not_provide_training": "the state does not provide training" in squash(r456),
    "training_required_prior_to_appointment": {
        n: bool(re.search(r"must comply with the training requirements established under RCW 2\.56\.030 ?\(15\), prior to their appointment in cases under Title " + ttl + " RCW", t))
        for n, t, ttl in (("RCW_13.34.102", s102, "13"), ("RCW_26.12.177", s177, "26"))},
    "volunteers_may_use_alternative_training_approved_by_state_courts_office": {
        n: "may comply with alternative training requirements approved by the administrative office of the courts that meet or exceed the statewide requirements" in t
        for n, t in (("RCW_13.34.102", s102), ("RCW_26.12.177", s177))},
    "curriculum_shall_be_made_available_date": one(r"The curriculum shall be made available (\w+ \d+, \d{4}),", rcw("RCW_2.56.030")).group(1),
    "curriculum_shall_be_made_available_to_judges_court_personnel_and_guardians":
        "The curriculum shall be made available to all superior court judges, court personnel, and all persons who act as guardians ad litem" in rcw("RCW_2.56.030"),
    "family_law_additional_training_when_it_is_available": bool(re.search(
        r"must have additional relevant training under RCW 2\.56\.030 ?\(15\) when it is available", s177))}

# ---- T08 the Whatcom pages and the second read
pages = [r for r in receipt if r["kind"].startswith("page text")]
pdfs = [r for r in receipt if r["kind"].startswith("PDF")]
by_url = {"/" + r["url"].split("whatcomcounty.us/")[1]: r for r in pages}
sec_pages = [second[k] for k in ("p455", "p460", "p456", "p4432")]
V["T08_whatcom_pages"] = {
    "pages_read": len(pages),
    "documents_fingerprinted_not_read": len(pdfs),
    "documents_bytes_together": sum(int(r["page_bytes_at_read"]) for r in pdfs),
    "second_read_sentences_asked": sum(p["asked"] for p in sec_pages),
    "second_read_sentences_found": sum(p["found"] for p in sec_pages),
    "second_read_pages_with_same_sha256_as_first": sum(p["sha256"] == by_url[p["url"]]["page_sha256_at_read"] for p in sec_pages),
    "second_read_pages_with_same_bytes_as_first": sum(p["bytes"] == int(by_url[p["url"]]["page_bytes_at_read"]) for p in sec_pages)}
C["T08_second_read_nothing_missing"] = all(p["not_found"] == [] and p["status"] == 200 for p in sec_pages)

# ---- T09 the family law registry, parsed from the saved reading (cells only, no names kept)
head, rest = r4432.split("Other Information", 1)
table, menu = rest.split("\nComplaint Procedure\n", 1)
cells = [c.strip() for c in re.split(r"[\t\n]", table) if c.strip()]
dollar = re.compile(r"^\$[\d,]+$")
pairs = [i for i in range(len(cells) - 1) if dollar.match(cells[i]) and dollar.match(cells[i + 1])]
money = lambda s: int(s.replace("$", "").replace(",", ""))
retainer = [money(cells[i]) for i in pairs]
hourly = [money(cells[i + 1]) for i in pairs]
education = [cells[i - 1] for i in pairs]
edu_counts = {}
for e in education:
    edu_counts[e] = edu_counts.get(e, 0) + 1
columns = [c.strip() for c in re.split(r"\(Updated [\d/]+\)", head, maxsplit=1)[1].split("\n") if c.strip()] + ["Other Information"]
menu_lines = ["Complaint Procedure"] + [x.strip() for x in menu.split("\n") if x.strip()]
V["T09_whatcom_family_law_registry"] = {
    "page_marked_updated": one(r"\(Updated ([\d/]+)\)", r4432).group(1),
    "people_listed": len(pairs),
    "columns": columns,
    "columns_holding_an_official_number": sum(bool(re.search(r"number|bar|licen|ubi|npi|\bid\b", c, re.I)) for c in columns),
    "marked_inactive": sum(c.startswith("Inactive") for c in cells),
    "marked_mentor": sum(c == "Mentor" for c in cells),
    "education": edu_counts,
    "posted_retainer_dollars_sorted": sorted(retainer), "posted_retainer_min": min(retainer), "posted_retainer_max": max(retainer),
    "posted_hourly_dollars_sorted": sorted(hourly), "posted_hourly_min": min(hourly), "posted_hourly_max": max(hourly),
    "other_registries_named_in_the_page_menu": [x for x in menu_lines if re.search(r"Title 11|Adoption|Minor Settlement", x)]}
dom = second["p4432"]
C["T09_page_structure_read_agrees_with_saved_reading"] = (
    dom["data_rows"] == len(pairs) and dom["header"] == columns
    and [money(x) for x in dom["retainer"]] == retainer and [money(x) for x in dom["hourly"]] == hourly
    and dom["education"] == education
    and sum(x.startswith("Inactive") for x in dom["other"]) == V["T09_whatcom_family_law_registry"]["marked_inactive"]
    and sum(x == "Mentor" for x in dom["other"]) == V["T09_whatcom_family_law_registry"]["marked_mentor"])
C["T09_every_row_has_a_phone_in_both_reads"] = (
    sum(bool(re.match(r"^\(\d{3}\) \d{3}-\d{4}$", c)) for c in cells) == len(pairs) == dom["has_phone"])
C["T09_every_row_has_an_email_in_the_saved_reading"] = sum("@" in c for c in cells) == len(pairs)

# ---- T10 appointment and fees
a = squash(r455)
V["T10_whatcom_appointment_and_fees"] = {
    "family_law_from_registry": "domestic relations, guardians ad litem will be appointed from the registry of those individuals pre-approved to serve in such cases" in a,
    "parties_may_stipulate": "the parties may stipulate to the appointment of one of the pre-approved guardians ad litem" in a,
    "strike_list_of_next": num(one(r"strike list of the next (\w+) eligible domestic relations guardians ad litem", a).group(1)),
    "dependency_rotational_and_caseload_through_juvenile_court": "guardians ad litem will continue to be appointed on a rotational and caseload basis through Juvenile Court" in a,
    "dependency_preference_for_volunteers": "Preference will be given for Volunteer Guardian Ad Litems when available" in a,
    "parties_pay_equal_share_presumed": "the presumption is that the parties will equally share the cost of the guardian ad litem" in a,
    "privately_represented_presumed_able_to_pay": "If an attorney privately represents any party, he or she is presumed to be able to pay a GAL/Court Visitor fee" in a,
    "county_pays_only_if_indigent_and_presumption_rebutted": "Only if a party is found to be indigent and any presumption arising from the employment of counsel is rebutted will the county pay the guardian ad litem fee" in a,
    "named_guardian_may_decline": "The named GAL may decline to accept a case" in a}

# ---- T11 complaint procedure
body = r460.split("\nComplaint Procedure\nGAL Training\n", 1)[0]          # the page's main block, before its menu
c = squash(body)
grounds = body.split("alleges the Guardian ad Litem has:", 1)[1].split("Upon receipt of a written response", 1)[0]
powers = one(r"shall have the authority to (.+?) from the registry\.", c).group(1)
V["T11_whatcom_complaint_procedure"] = {
    "goes_to_the_courts_own_advisory_committee": bool(re.search(r"The Court's Guardian Ad Litem Advisory Committee, .{0,60}will administer complaints about guardians ad litem", c)),
    "months_after_discharge": int(one(r"within \w+ \((\d+)\) months of the court's discharge of the Guardian ad Litem", c).group(1)),
    "must_bear_signature_name_and_address": "All complaints must bear the signature, name and address of the person filing the complaint" in c,
    "may_forward_to_assigned_judicial_officer_if_case_ongoing": "may forward the complaint to an assigned judicial officer if proceedings in the GAL/CV involved case are ongoing" in c,
    "pending_case_complaint_declined": "the complaint is with regard to a case then pending in the court and decline to review the complaint" in c,
    "trial_judge_remains_uninformed": "assure that the trial judge remains uninformed as to the complaint" in c,
    "choices_the_committee_has_on_review": len(re.findall(r"^Make a finding", body, re.M)),
    "guardian_response_business_days": int(one(r"written response from the Guardian ad Litem within (\d+) business days", c).group(1)),
    "merit_grounds_listed": len([x for x in grounds.split("\n") if x.strip()]),
    "outcomes_listed": len([x for x in re.split(r", (?:or )?", powers) if x.strip()]),
    "complainant_and_guardian_notified_in_writing": "The complainant and the Guardian ad Litem shall be notified in writing of the Committee's decision" in c,
    "main_block_words": {"public": len(re.findall(r"\bpublic", c, re.I)), "appeal": len(re.findall(r"appeal", c, re.I)),
                         "anonym": len(re.findall(r"anonym", c, re.I)),
                         "twentyfive": len(re.findall(r"\b25\b|twenty-five", c, re.I)),
                         "sixty": len(re.findall(r"\b60\b|sixty", c, re.I))},
    "saved_reading_main_block_words": {w: len(re.findall(w, c, re.I))
                                       for w in ("response", "conflict", "fairness", "casa", "volunteer", "sanction", "record")}}
w2 = second["p460"]["word_counts"]
C["T11_word_counts_agree_with_second_read"] = all(V["T11_whatcom_complaint_procedure"]["main_block_words"][k] == w2[k]
                                                  for k in ("public", "appeal", "anonym", "twentyfive", "sixty"))

# ---- the page's own list structure (third check): a different rule from splitting the saved reading into lines
st = structure["p460_complaint_procedure"]
T11 = V["T11_whatcom_complaint_procedure"]
C["T11_page_structure_agrees_with_saved_reading"] = (
    st["merit_grounds_items"] == T11["merit_grounds_listed"]
    and st["shall_either_options"] == T11["choices_the_committee_has_on_review"]
    and len([x for x in re.split(r", (?:or )?", st["authority_sentence"]) if x.strip()]) == T11["outcomes_listed"]
    and st["authority_sentence"] == powers)
C["T09_menu_agrees_with_page_structure"] = (
    structure["p4432_registry_menu"]["menu"] == menu_lines
    and structure["p4432_registry_menu"]["menu_title11_adoption_settlement"] == V["T09_whatcom_family_law_registry"]["other_registries_named_in_the_page_menu"])

json.dump({"recount": "gal_key_recount_v1", "inputs": dict(sorted(INPUTS.items())), "values": V, "checks": C},
          open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
print("inputs", len(INPUTS), "| totals", len(V), "| checks", len(C), "| all checks true:", all(v is True for v in C.values()))
