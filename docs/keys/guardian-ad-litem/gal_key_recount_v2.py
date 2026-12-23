#!/usr/bin/env python3
"""Independent recount for WA_GUARDIAN_AD_LITEM_KEY v0.2.

T01 to T11 are recounted by running gal_key_recount_v1.py unchanged (the v0.1 recount is kept, not rewritten).
T12 and T13 are derived here from the two Whatcom County documents with pdftotext. This script shares no code
with the key writer or with any builder. It writes no person's name, phone number or e-mail address.

Run:
  python3 -I gal_key_recount_v2.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> <whatcom_documents_dir> out.json

  the first four arguments are the v1 recount's; whatcom_documents_dir is project files
  guardian-ad-litem-lane/wa-2026-12-v1/whatcom-documents (the two PDFs and their receipt)

Needs poppler (pdftotext).
"""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

COURTS, GAL, WHATCOM, SECOND, DOCS, OUT = sys.argv[1:7]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.commonpath([COURTS, GAL, WHATCOM, os.path.dirname(SECOND), DOCS])
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10}
POLICY = os.path.join(DOCS, "whatcom_33851_GAL-POLICY.pdf")
RULES = os.path.join(DOCS, "whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf")
RECEIPT = os.path.join(DOCS, "RECEIPT.tsv")

# ---- T01 to T11: the v0.1 recount, run as it is
with tempfile.TemporaryDirectory() as tmp:
    first = os.path.join(tmp, "v1.json")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "gal_key_recount_v1.py"), COURTS, GAL, WHATCOM, SECOND, first],
                   check=True, stdout=subprocess.DEVNULL)
    R1 = json.load(open(first, encoding="utf-8"))
INPUTS, V, C = dict(R1["inputs"]), dict(R1["values"]), dict(R1["checks"])


def note(path):
    b = open(path, "rb").read()
    INPUTS[os.path.relpath(path, ROOT)] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    return b


def squash(t):
    t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').replace("\u200b", "")
    return re.sub(r"\s+", " ", t).strip()


def pages(path):
    """One string per PDF page, with the printed page number at the foot taken off and kept beside it."""
    note(path)
    raw = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    out = []
    for pg in raw.split("\f"):
        lines = pg.rstrip().split("\n")
        printed = None
        if lines and re.fullmatch(r"\s*\d+\s*", lines[-1]):
            printed = int(lines.pop())
        out.append(("\n".join(lines), printed))
    while out and not out[-1][0].strip():
        out.pop()
    return out


def one(pattern, text, flags=0):
    m = re.search(pattern, text, flags)
    if not m:
        raise SystemExit("pattern not found: " + pattern)
    return m


def num(word):
    return int(word) if word.isdigit() else WORDNUM[word.lower()]


def count(word, text):
    return len(re.findall(re.escape(word), text, re.I))


def lettered(block):
    """How far a run of (a), (b), (c) ... goes at the start of lines; sub-items (i), (ii) do not restart it."""
    want, n = "a", 0
    for line in block.split("\n"):
        m = re.match(r"\s*\(([a-z])\)\s", line)
        if m and m.group(1) == want:
            n, want = n + 1, chr(ord(want) + 1)
    return n


def last_bracket(text):
    return re.findall(r"\[Effective[^\]]+\]", text)[-1]


# ================================================================== T12: the local court rules
rp = pages(RULES)
whole = squash(" ".join(p for p, _ in rp))
p52 = squash(rp[51][0])
grv_raw = "\n".join(p for p, _ in rp[52:55])                       # PDF pages 53 to 55
heads = list(re.finditer(r"^\s*(WCGAL 7\.\d)\b", grv_raw, re.M))
sec_raw = {h.group(1): grv_raw[h.start():(heads[i + 1].start() if i + 1 < len(heads) else len(grv_raw))]
           for i, h in enumerate(heads)}
sec = {k: squash(v) for k, v in sec_raw.items()}
grv = squash(grv_raw)
s2, s3, s4, s5, s6, s7 = (sec["WCGAL 7.%d" % i] for i in range(2, 8))
powers = one(r"shall have the authority to (.+?) from the registry\.", s4).group(1)
grounds = sec_raw["WCGAL 7.3"].split("alleges the Guardian ad Litem", 1)[1]

f94 = squash(rp[33][0] + "\n" + rp[34][0])
f94 = f94[f94.index("WCSPR 94.01"):f94.index("WCSPR 94.04")]
p71 = squash(rp[70][0])
j24 = p71[p71.index("WCJuCR 2.4"):p71.index("WCJuCR 6.0")]

web = open(os.path.join(WHATCOM, "read-in-browser", "460_Complaint-Procedure.txt"), encoding="utf-8").read()
web = squash(web.split("\n---\n", 1)[1].split("\nComplaint Procedure\nGAL Training\n", 1)[0])

V["T12_whatcom_local_rules"] = {
    "effective": one(r"Local Rules Effective (\w+ \d+, \d{4})", squash(rp[0][0])).group(1),
    "pages": len(rp),
    "guardian_rules_WCGALR_rescinded": bool(re.search(r"GUARDIAN AD LITEM RULES \(WCGALR . RESCINDED\)", p52)),
    "rescinded_page_points_to": re.findall(r"See (WC\w+ \d+\.\d+(?: \([a-z]\)(?:\(\d+\))?)?) for Title", p52),
    "grievance_rules": [h.group(1) for h in heads],
    "WCGAL_7.2_months_after_discharge": int(one(r"within \w+ \((\d+)\) months of the court's discharge of the Guardian ad Litem", s2).group(1)),
    "WCGAL_7.2_must_bear_signature_name_and_address": "All complaints must bear the signature, name and address of the person filing the complaint" in s2,
    "WCGAL_7.3_may_forward_to_assigned_judicial_officer_if_case_ongoing": "may forward the complaint to an assigned judicial officer if proceedings in the GAL/CV involved case are ongoing" in s3,
    "WCGAL_7.3_choices_on_review": len(re.findall(r"^\s*[a-z]\) Make a finding", sec_raw["WCGAL 7.3"], re.M)),
    "WCGAL_7.3_pending_case_complaint_declined": "the complaint is with regard to a case then pending in the court and decline to review the complaint" in s3,
    "WCGAL_7.3_trial_judge_remains_uninformed": "assure that the trial judge remains uninformed as to the complaint" in s3,
    "WCGAL_7.3_guardian_response_business_days": int(one(r"within \w+ \((\d+)\) business days", s3).group(1)),
    "WCGAL_7.3_merit_grounds_listed": len(re.findall(r"^\s*\d\) ", grounds, re.M)),
    "WCGAL_7.3_bracket": last_bracket(s3),
    "WCGAL_7.4_outcomes_listed": len([x for x in re.split(r", (?:or )?", powers) if x.strip()]),
    "WCGAL_7.4_recommendation_goes_to_the_presiding_judge": "recommend to the Presiding Judge that the court suspend or remove the Guardian ad Litem" in s4,
    "WCGAL_7.4_complainant_and_guardian_notified_in_writing": "The complainant and the Guardian ad Litem shall be notified in writing of the Committee's decision" in s4,
    "WCGAL_7.5_confidential_unless_committee_finds_merit": "A complaint shall be deemed confidential for all purposes unless the committee has determined that it has merit" in s5,
    "WCGAL_7.5_no_merit_records_not_disclosed_except_by_court_order": "shall be confidential and shall not be disclosed except by court order" in s5,
    "WCGAL_7.6_days_if_case_pending": int(one(r"resolved within [\w-]+ \((\d+)\) days of the date of receipt of the written complaint if a case is pending", s6).group(1)),
    "WCGAL_7.6_days_if_case_concluded": int(one(r"resolved within [\w-]+ \((\d+)\) days of the date of receipt of the written complaint if the complaint is filed subsequent to the conclusion of a case", s6).group(1)),
    "WCGAL_7.6_bracket": last_bracket(s6),
    # one bracket per rule is expected; if a rule prints more than one, the whole list is written and the compare fails
    "grievance_rule_brackets": {k: (lambda b: b[0] if len(b) == 1 else b)(re.findall(r"\[Effective[^\]]+\]", v))
                                for k, v in sec.items()},
    "WCGAL_7.7_removal_notice_to_state_courts_office": "shall send a notice of such removal to the Administrative Office of the Courts" in s7,
    "WCGAL_7.7_incoming_removal_notice_goes_to_presiding_judge": "the Administrator shall advise the Presiding Judge of such removal" in s7,
    "grievance_section_words": {w: count(w, grv) for w in ("appeal", "public", "conflict", "fairness", "casa", "volunteer", "sanction", "record")},
    "WCSPR_94.01_appointed_from_registry_under_RCW_26.12.175": "appointed pursuant to RCW 26.12.175 will be appointed from the registry" in f94,
    "WCSPR_94.01_registry_list_on_the_courts_website": "The list is available on the court's website" in f94,
    "WCSPR_94.01_parties_encouraged_to_stipulate": "Parties are encouraged to stipulate to the appointment" in f94,
    "WCSPR_94.01_strike_list_of_next": num(one(r"names of the next (\w+) eligible GALs", f94).group(1)),
    "WCSPR_94.01_each_party_may_strike": num(one(r"Each party may strike (\w+) GAL from the list", f94).group(1)),
    "WCSPR_94.01_monthly_itemized_accounting": "itemized accounting of time, billing, and costs for services each month" in f94,
    "WCSPR_94.01_payment_due_days_after_billing": int(one(r"Payment is due \w+ \((\d+)\) days after billing", f94).group(1)),
    "WCSPR_94.01_enforced_by_contempt": "may be enforced by contempt proceedings" in f94,
    "WCSPR_94.01_words_jail_time": count("jail time", f94),
    "WCSPR_94.01_bracket": last_bracket(f94),
    "WCJuCR_2.4_first_seeks_a_volunteer_from_the_courts_casa_program": "the court will first seek a volunteer from the court's CASA program" in j24,
    "WCJuCR_2.4_casa_program_managed_by_judicial_GR_29_employees": "which is managed by judicial (GR 29) employees" in j24,
    "WCJuCR_2.4_otherwise_a_suitable_person_who_may_be_a_judicial_employee": "the court will appoint a suitable person, who may be a judicial employee" in j24,
    "WCJuCR_2.4_court_does_not_have_a_guardian_ad_litem_program_as_defined": 'The court does not have a "Guardian ad litem program" as that term is defined in' in j24,
    "WCJuCR_2.4_definition_cited": one(r"defined in (RCW [\d.]+ \(\d+\))", j24).group(1),
    "WCJuCR_2.4_bracket": last_bracket(j24),
    "whole_document_words": {w: count(w, whole) for w in ("equally share", "presumed to be able to pay", "indigen")},
    "county_web_summary_saved_reading_words": {w: count(w, web) for w in ("deemed confidential", "court order", "Administrative Office of the Courts")},
}
C["T12_printed_page_numbers_equal_pdf_pages"] = all(rp[i - 1][1] == i for i in (34, 35, 52, 53, 54, 55, 71))
C["T12_grievance_rules_run_7_1_to_7_7_in_order"] = [h.group(1) for h in heads] == ["WCGAL 7.%d" % i for i in range(1, 8)]
# the county's web summary and the local rule print the same pending-case sentences (F13 rests on this)
C["T12_web_summary_and_rule_share_the_pending_case_sentences"] = all(
    s in web and s in s3 for s in (
        "the complaint is with regard to a case then pending in the court and decline to review the complaint",
        "assure that the trial judge remains uninformed as to the complaint",
        "may forward the complaint to an assigned judicial officer if proceedings in the GAL/CV involved case are ongoing"))
C["T12_rule_outcomes_equal_web_summary_outcomes"] = (
    V["T12_whatcom_local_rules"]["WCGAL_7.4_outcomes_listed"] == V["T11_whatcom_complaint_procedure"]["outcomes_listed"]
    and V["T12_whatcom_local_rules"]["WCGAL_7.3_merit_grounds_listed"] == V["T11_whatcom_complaint_procedure"]["merit_grounds_listed"])

# ================================================================== T13: the guardian ad litem policy
pp = pages(POLICY)
ptext_raw = "\n".join(p for p, _ in pp)
ptext = squash(ptext_raw)
pheads = list(re.finditer(r"POLICY: (WCO 9\.\d\d)", ptext_raw))
praw = {h.group(1): ptext_raw[h.start():(pheads[i + 1].start() if i + 1 < len(pheads) else len(ptext_raw))]
        for i, h in enumerate(pheads)}
P = {k: squash(v) for k, v in praw.items()}
comp = praw["WCO 9.00"].split("Composition of the Guardian ad Litem Committee:", 1)[1].split("B. Committee Responsibilities", 1)[0]
app = praw["WCO 9.01"].split("which shall include:", 1)[1].split("(2) Certification", 1)[0]
sup = praw["WCO 9.01"].split("submit the following supporting documentation:", 1)[1].split("D. EDUCATION", 1)[0]
mentor = one(r"Have \w+ \((\d+)\) years experience as a GAL with (\d+) completed cases", P["WCO 9.01"])

V["T13_whatcom_guardian_ad_litem_policy"] = {
    "pages": len(pp),
    "policies": [h.group(1) for h in pheads],
    "WCO_9.00_committee_composition_items": len(re.findall(r"^\s*[a-z]\.\s", comp, re.M)),
    "WCO_9.00_guardians_on_committee_at_least": int(one(r"At least \w+ \((\d+)\) Guardians ad Litem practicing in Whatcom County", P["WCO 9.00"]).group(1)),
    "WCO_9.00_grievances_resolved_pursuant_to_local_rules": "shall cause complaints or grievances to be investigated and resolved pursuant to Whatcom County Superior Court Local Rules" in P["WCO 9.00"],
    "WCO_9.01_application_lettered_items": lettered(app),
    "WCO_9.01_application_asks_license_or_professional_enrollment_number": "a listing of the professional credentials, with license or professional enrollment number" in squash(app),
    "WCO_9.01_application_statement_of_no_criminal_history": "Statement of no criminal history" in squash(app),
    "WCO_9.01_supporting_documentation_lettered_items": lettered(sup),
    "WCO_9.01_state_patrol_forms_including_fingerprinting": "Completed Washington State Patrol (WSP) forms for criminal records checks, including fingerprinting" in squash(sup),
    "WCO_9.01_recertification_education_hours_in_prior_12_months": one(r"minimum of ([\d.]+) related CEs in the prior 12 months", P["WCO 9.01"]).group(1),
    "WCO_9.01_mentor_years_experience": int(mentor.group(1)),
    "WCO_9.01_mentor_completed_cases": int(mentor.group(2)),
    "WCO_9.01_no_one_with_aps_cps_finding_or_criminal_conviction": "No Guardian ad Litem is permitted on the Whatcom County Registry who has a finding on his/her record from APS/CPS or an out-of-state equivalent agency, or criminal conviction (including any deferred or no-contest)" in P["WCO 9.01"],
    "WCO_9.01_no_license_suspension_or_pending_action_within_years": int(one(r"shall not have any of the following within the last \w+ \((\d+)\) years", P["WCO 9.01"]).group(1)),
    "WCO_9.01_cites_RCW_11.88.090": count("RCW 11.88.090", P["WCO 9.01"]),
    "WCO_9.02_registry_kept_under": one(r"list of Guardians ad Litem under (RCW Chapters .+? SPR 98\.16W)\.", P["WCO 9.02"]).group(1),
    "WCO_9.02_registries_shall_not_include_volunteer_or_casa_programs": "The Title 11 and Title 26 registries shall not include any Voluntary Guardian ad Litem or CASA programs" in P["WCO 9.02"],
    "WCO_9.02_adoption_and_minor_settlement_registries_informational_only": "minor settlement registries will be maintained principally for informational purposes" in P["WCO 9.02"],
    "WCO_9.02_annual_update_deadline": one(r"submitted to the Court Administrator is (\w+ \d+) of each year", P["WCO 9.02"]).group(1),
    "WCO_9.02_removed_or_suspended_for_cause_after_committee_review": "may be removed or suspended for cause after a review by the Guardian ad Litem Advisory Committee" in P["WCO 9.02"],
    "WCO_9.02_emergency_suspension_by_court_administrator": "immediately suspended by the Superior Court Administrator in case of emergency" in P["WCO 9.02"],
    "WCO_9.02_reapply_no_sooner_than_months": int(one(r"no sooner than [\w-]+ \((\d+)\) months after removal", P["WCO 9.02"]).group(1)),
    "WCO_9.03_title_11_strict_rotation": "Title 11 GALs shall be appointed in strict rotation from the registry list" in P["WCO 9.03"],
    "WCO_9.03_court_may_but_is_not_obligated_to_appoint_stipulated_person": "The court may, but is not obligated to, appoint a person whom all the parties have stipulated" in P["WCO 9.03"],
    "WCO_9.03_court_employees_not_eligible_for_private_pay_cases": "employees of Whatcom County Superior Court are not eligible to take private-pay" in P["WCO 9.03"],
    "WCO_9.04_heading_A": one(r"A\. ([A-Z ]+?) The Superior Court Administrator shall maintain an application form", P["WCO 9.04"]).group(1),
    "WCO_9.04_application_cv_and_certificates_available_to_parties_on_request": "for each person listed on a registry will be made available to parties upon request" in P["WCO 9.04"],
    "WCO_9.04_separate_file_holds_complaints_and_evaluations": "including any complaints received or performance evaluations" in P["WCO 9.04"],
    "WCO_9.04_that_file_not_available_for_public_review": "This file will not be available for public review" in P["WCO 9.04"],
    "WCO_9.05_no_guardian_required_to_serve_without_payment": "No Guardian ad Litem shall be required to provide services without payment" in P["WCO 9.05"],
    "WCO_9.05_indigency_bench_may_adopt_a_fee_scale": "In cases of indigency, the Superior Court Bench may adopt a fee scale" in P["WCO 9.05"],
    "WCO_9.05_order_maximum_wording": one(r"the maximum the guardian ad litem may charge (without [a-z ]+? court review)", P["WCO 9.05"]).group(1),
    "WCO_9.05_retainer_replenished_when_balance_falls_to_dollars": int(one(r"When the retainer balance falls to \$(\d+)", P["WCO 9.05"]).group(1)),
    "WCO_9.05_work_suspended_if_not_replenished_within_days": int(one(r"not replenished within \w+ \((\d+)\) days", P["WCO 9.05"]).group(1)),
    "WCO_9.05_words_jail_time": count("jail time", P["WCO 9.05"]),
    "WCO_9.05_private_pay_governed_by": one(r"Private pay Guardian ad Litem cases shall be governed by (RCW [\d.]+\([a-z]\))", P["WCO 9.05"]).group(1),
    "WCO_9.07_access_to_sealed_court_files_within_scope": "shall have access to all Municipal Court, District Court, Superior Court and Juvenile Court files, including any sealed/confidential portions thereof" in P["WCO 9.07"],
    "whole_document_words": {w: count(w, ptext) for w in ("presum", "equal", "indigen", "appeal", "title 13", "13.34", "dependency", "twenty-five", "sixty")},
}
C["T13_printed_page_numbers_run_1_to_14"] = [n for _, n in pp] == list(range(1, 15))
C["T13_policies_run_9_00_to_9_07_in_order"] = [h.group(1) for h in pheads] == ["WCO 9.0%d" % i for i in range(8)]

# ---- the two documents are the ones fingerprinted at the first read, and the receipt beside them is true
note(RECEIPT)
rec = {r["path"]: r for r in csv.DictReader(open(RECEIPT, encoding="utf-8", newline=""), delimiter="\t")}
C["T12_T13_receipt_matches_files"] = all(
    rec[os.path.basename(p)]["sha256"] == INPUTS[os.path.relpath(p, ROOT)]["sha256"]
    and int(rec[os.path.basename(p)]["bytes"]) == INPUTS[os.path.relpath(p, ROOT)]["bytes"] for p in (POLICY, RULES))
firstread = {(r["page_sha256_at_read"], r["page_bytes_at_read"])
             for r in csv.DictReader(open(os.path.join(WHATCOM, "RECEIPT-read-in-browser.tsv"), encoding="utf-8", newline=""), delimiter="\t")}
C["T12_T13_fingerprints_equal_the_first_read"] = all(
    (INPUTS[os.path.relpath(p, ROOT)]["sha256"], str(INPUTS[os.path.relpath(p, ROOT)]["bytes"])) in firstread for p in (POLICY, RULES))
C["no_email_address_in_the_recount_values"] = "@" not in json.dumps(V)

json.dump({"recount": "gal_key_recount_v2", "inputs": dict(sorted(INPUTS.items())), "values": V, "checks": C},
          open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
print("inputs", len(INPUTS), "| totals", len(V), "| checks", len(C), "| all checks true:", all(v is True for v in C.values()))
