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
           "may_appoint_a_suitable_person_to_act_as_guardian_ad_litem": t.count("may appoint a suitable person to act as guardian ad litem")}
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
        "monthly_itemized_accounting": "shall provide the parties with an itemized accounting of their time and billing for services each month" in s175},
    "dependency_sections_read": dep_names,
    "dependency_word_counts": {w: sum(t.lower().count(w) for t in dep.values())
                               for w in ("indigent", "ability to pay", "county shall bear", "shall pay")},
    "court_sets_hourly_rate_and_maximum": {n: ("shall specify the hourly rate" in t and "shall specify the maximum amount" in t) for n, t in fee.items()},
    "except_as_provided_by_local_court_rule": {n: "This section shall apply except as provided by local court rule" in t for n, t in fee.items()}}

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
    "words_for_an_official_number": {n: {w: t.lower().count(w) for w in ("bar number", "license", "identification number")} for n, t in rec.items()},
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
    "GALR_7_word_public": len(re.findall(r"\bpublic", g7.lower()))}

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
    "whatcom_page_says_state_does_not_provide_training": "the state does not provide training" in squash(r456)}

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
                         "sixty": len(re.findall(r"\b60\b|sixty", c, re.I))}}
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
