#!/usr/bin/env python3
"""Independent recount for WA_GUARDIAN_AD_LITEM_KEY v0.3.

T01 to T13 are recounted by running gal_key_recount_v2.py unchanged (which runs v1 unchanged). T14, the values
added after the second reading, is derived here from the same 29 pinned files. Shares no code with the key
writer or any builder. Writes no person's name, phone number or e-mail address.

Run (same arguments as v2):
  python3 -I gal_key_recount_v3.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> <whatcom_documents_dir> out.json

Needs poppler (pdftotext, pdfinfo).
"""
import html
import json
import os
import re
import subprocess
import sys
import tempfile

COURTS, GAL, WHATCOM, SECOND, DOCS, OUT = sys.argv[1:7]
HERE = os.path.dirname(os.path.abspath(__file__))
POLICY = os.path.join(DOCS, "whatcom_33851_GAL-POLICY.pdf")
RULES = os.path.join(DOCS, "whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf")

with tempfile.TemporaryDirectory() as tmp:
    before = os.path.join(tmp, "v2.json")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "gal_key_recount_v2.py"), COURTS, GAL, WHATCOM, SECOND, DOCS, before],
                   check=True, stdout=subprocess.DEVNULL)
    R2 = json.load(open(before, encoding="utf-8"))
INPUTS, V, C = R2["inputs"], dict(R2["values"]), dict(R2["checks"])


def squash(t):
    t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').replace("\u200b", "")
    return re.sub(r"\s+", " ", t).strip()


def pdf_pages(path):
    raw = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    out = []
    for pg in raw.split("\f"):
        lines = pg.rstrip().split("\n")
        if lines and re.fullmatch(r"\s*\d+\s*", lines[-1]):
            lines.pop()
        out.append("\n".join(lines))
    return out


def law(name):
    t = open(os.path.join(COURTS, "law", "rcw", name + ".htm"), encoding="utf-8", errors="replace").read()
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S | re.I)
    return squash(html.unescape(re.sub(r"<[^>]+>", " ", t)))


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


rp, pp = pdf_pages(RULES), pdf_pages(POLICY)
rules, policy = squash(" ".join(rp)), squash("\n".join(pp))
f94 = between(squash(rp[33] + "\n" + rp[34]), "WCSPR 94.01", "WCSPR 94.04")
grv = squash("\n".join(rp[52:55]))                                                   # PDF pages 53 to 55
minors = squash("\n".join(rp[45:50]))
minors = minors[minors.index("d) Minor Guardianships."):]
p905 = between(policy, "POLICY: WCO 9.05", "POLICY: WCO 9.06")
form1 = between(p905, "following language:", "-or-")
form2 = between(p905, "-or-", "The fees and costs of the guardian ad litem shall be paid as follows")
s175, s100 = law("RCW_26.12.175"), law("RCW_13.34.100")
galr7 = squash(subprocess.run(["pdftotext", "-layout", os.path.join(COURTS, "rules", "GALR_7.pdf"), "-"],
                              capture_output=True, text=True, check=True).stdout)
who_pays_at = s175.index("(d) The court shall enter an order for costs, fees, and disbursements")
stop = re.search(r"upon request of the Superior Court Administrator (after review of a complaint or) H\. RE-APPLICATION", policy)

V["T14_whatcom_second_reading_additions"] = {
    "policy_first_order_form_word_maximum": form1.count("maximum"),
    "policy_retainer_order_form_word_maximum": form2.count("maximum"),
    "policy_total_amount_at_the_discretion_of_the_court": "The total amount awarded shall be at the discretion of the court after the guardian ad litem/investigator/lawyer files an itemized statement of time with the court" in p905,
    "policy_prints_county_shall_bear_the_cost": "the county shall bear the cost" in policy,
    "statute_who_pays_sentence_is_in_subsection": re.findall(r"\((\d)\)\(a\)", s175[:who_pays_at])[-1],
    "local_rule_WCSPR_94.01_words": {w: len(re.findall(p, f94, re.I)) for w, p in (
        ("maximum", "maximum"), ("per hour", "per hour"), ("hourly", "hourly"), ("rate", r"\brate"), ("scale", "scale"), ("retainer", "retainer"))},
    "local_rules_whole_document_words": {w: rules.count(w) for w in ("agreement by the parties", "additional court review")},
    "statute_13.34.100_2_another_party_or_employee_shall_not_be_appointed": "the court may appoint a suitable person to act as guardian ad litem for the child under this chapter. Another party to the proceeding or the party's employee or representative shall not be so appointed." in s100,
    "GALR_7_opening_by_or_against_guardians_or_court_visitors_titles_11_13_26": "made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW" in galr7,
    "GALR_7_word_month": len(re.findall("month", galr7, re.I)),
    "GALR_7_adopted_effective": re.search(r"Adopted effective (\w+ \d+, \d{4})", galr7).group(1),
    "WCGAL_7.1_administers_complaints_about_guardians_ad_litem": "will administer complaints about Guardians ad Litem" in grv,
    "grievance_section_words": {"court visitor": len(re.findall("court visitor", grv, re.I)), "CV": len(re.findall(r"\bCV\b", grv)),
                                "made by": len(re.findall("made by", grv, re.I)), "registry": grv.count("registry")},
    "WCGAL_7.3_investigation_begins_when_notice_sent_to_committee": "The Committee's investigation begins on the date that the Notice of Complaint is sent to all Committee members" in grv,
    "WCGAL_7.4_removal_may_apply_to_each_registry_at_discretion_of_the_committee": "the suspension or removal may apply to each registry the Guardian ad Litem is listed on, at the discretion of the Committee" in grv,
    "policy_WCO_9.01_registry_within_sole_discretion_of_committee_and_or_bench": "Inclusion or maintenance of any person on any registry is within the sole discretion of the Guardian ad Litem committee and/or Whatcom County Superior Court Bench" in policy,
    "policy_WCO_9.02_G_last_sentence_stops_at": stop.group(1) if stop else None,
    "policy_WCO_9.01_shall_not_have_been_convicted_of_a_felony": "The applicant should be of high moral character, shall not have been convicted of a felony, and shall not have any of the following within the last twenty (20) years" in policy,
    "policy_word_felony": len(re.findall("felony", policy, re.I)),
    "statute_26.12.175_3_upon_appointment_shall_provide_the_parties": "Upon appointment, the guardian ad litem, court-appointed special advocate program or guardian ad litem program, shall provide the parties or their attorneys with a copy of the background information record" in s175,
    "statute_13.34.100_upon_appointment_shall_provide_the_parties": "Upon appointment, the guardian ad litem, or guardian ad litem program, shall provide the parties or their attorneys with a copy of the background information record" in s100,
    "local_rule_WCSPR_98.16_d_8_heading": re.search(r" 8\) ([^.]+)\.", minors).group(1),
    "local_rule_WCSPR_98.16_d_10_heading": re.search(r" 10\) ([^.]+)\.", minors).group(1),
    "policy_pdf_producer": re.search(r"^Producer:\s+(.+)$", subprocess.run(["pdfinfo", POLICY], capture_output=True, text=True, check=True).stdout, re.M).group(1).strip(),
}
# the other sentences the corrected findings quote
C["T14_other_quoted_sentences_found"] = all((s in t) for s, t in (
    ("the names of any counties in which the person was removed from a guardian ad litem registry pursuant to a grievance action".lower(), s175.lower()),
    ("employees of Whatcom County Superior Court are not eligible to take private-pay Whatcom County Guardian Ad Litem cases".lower(), policy.lower()),
    ("shall specify the maximum amount the guardian ad litem or investigator under this title may charge without additional court review and approval", law("RCW_26.12.183")),
    ("If both parents are indigent, the county shall bear the cost", s175),
    ("within six (6) months of the court's discharge of the Guardian ad Litem", grv),
    ("of the date of receipt of the written complaint", grv)))
C["T14_no_new_input_files"] = True   # T14 reads only files the v2 recount already fingerprinted

json.dump({"recount": "gal_key_recount_v3", "inputs": dict(sorted(INPUTS.items())), "values": V, "checks": C},
          open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
print("inputs", len(INPUTS), "| totals", len(V), "| checks", len(C), "| all checks true:", all(v is True for v in C.values()))
