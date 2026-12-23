#!/usr/bin/env python3
"""Independent recount for WA_GUARDIAN_AD_LITEM_KEY v0.5.

T01 to T17 are recounted by running gal_key_recount_v4.py unchanged (which runs v3, v2 and v1 unchanged). T18 to
T21 are derived here: the four superior courts whose rules were saved from their own county sites (Benton/Franklin,
Lewis, Thurston, Whitman), put through the same word tests, and the groups across every court read. T21 finds each
sentence quoted after the second reading and gives the PDF pages it stands on.
Shares no code with the key writer or any builder. Writes no person's name, phone number or e-mail address.

Run (same arguments as v4):
  python3 -I gal_key_recount_v5.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> \
      <whatcom_documents_dir> <wa_counties_dir> out.json

Needs poppler (pdftotext, pdfinfo).
"""
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile

COURTS, GAL, WHATCOM, SECOND, DOCS, COUNTIES, OUT = sys.argv[1:8]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.commonpath([COURTS, GAL, WHATCOM, os.path.dirname(SECOND), DOCS, COUNTIES])
SITE = os.path.join(COUNTIES, "inputs", "county-sites")
FILES = {"Benton_Franklin": "LCR_Benton_Franklin_SUP_2026_full_set.pdf", "Lewis": "LCR_Lewis_SUP_effective_2026-09-01.pdf",
         "Thurston": "LCR_Thurston_SUP_effective_2026-09-01.pdf", "Whitman": "LCR_Whitman_SUP_county_site.pdf"}
PAGES = {"Benton_Franklin": "page_benton_franklin_local_rules.html", "Lewis": "page_lewis_local_court_rules.html",
         "Thurston": "page_thurston_court_rules.html", "Whitman": "page_whitman_superior_court.html"}

with tempfile.TemporaryDirectory() as tmp:
    before = os.path.join(tmp, "v4.json")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "gal_key_recount_v4.py"), COURTS, GAL, WHATCOM, SECOND, DOCS, COUNTIES, before],
                   check=True, stdout=subprocess.DEVNULL)
    R4 = json.load(open(before, encoding="utf-8"))
INPUTS, V, C = dict(R4["inputs"]), dict(R4["values"]), dict(R4["checks"])


def pin(path):
    b = open(path, "rb").read()
    INPUTS[os.path.relpath(path, ROOT)] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    return b


def squash(t):
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"),
                 ("\u00a0", " "), ("\u200b", ""), ("\u00ad", "")):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


# ------------------------------------------------------------------ T18: what was saved from the county sites
receipt = list(csv.DictReader(pin(os.path.join(SITE, "RECEIPT.tsv")).decode("utf-8").splitlines(), delimiter="\t"))
by_file = {r["file"]: r for r in receipt}
page_text = {k: squash(html.unescape(re.sub(r"<[^>]+>", " ", pin(os.path.join(SITE, f)).decode("utf-8", errors="replace")))) for k, f in PAGES.items()}
page_raw = {k: open(os.path.join(SITE, f), encoding="utf-8", errors="replace").read() for k, f in PAGES.items()}
refused = [r for r in receipt if r["file"].startswith("REFUSED_")]
V["T18_county_sites_for_the_link_out_courts"] = {
    "rules_files_saved_from_a_county_site": sorted(FILES),
    "every_saved_file_answered_http_200": all(by_file[f]["http"] == "200" for f in list(FILES.values()) + list(PAGES.values())),
    "courts_whose_county_site_refused": sorted(re.match(r"REFUSED_([a-z]+)_", r["file"]).group(1).capitalize() for r in refused),
    "refusal_http_code": sorted(r["http"] for r in refused),
    "benton_franklin_page_says_complete_set_effective_9_1_2026": "2026 Local Court Rules Complete Set Effective 9.1.2026" in page_text["Benton_Franklin"],
    "lewis_page_links_file_named_effective_september_1_2026": "Local_Court_Rules_-_Effective_September_1_2026.pdf" in page_raw["Lewis"],
    "thurston_page_names_rules_eff_9_1_2026": "2026 Thurston County Superior Court Local Court Rules eff 9.1.2026" in page_text["Thurston"],
    "whitman_page_links_local_court_rules_document_number": re.search(r"/DocumentCenter/View/(\d+)/Local-Court-Rules---Whitman-County-Superior-Court", page_raw["Whitman"]).group(1),
}

# ------------------------------------------------------------------ T19: the same tests as T16 on the four files
DAYS = r"(?: \((?:25|60)\))?(?: calendar| business| court)? days"
TESTS_25 = re.compile(r"(?:twenty-?\s?five|\b25\b)" + DAYS, re.I)
TESTS_60 = re.compile(r"(?:sixty|\b60\b)" + DAYS, re.I)


def near_complaint(text, pattern):
    return sum(1 for m in pattern.finditer(text)
               if re.search(r"complaint|grievance", text[max(0, m.start() - 200):m.end() + 200], re.I))


TEXT = {}


def tests(path):
    b = pin(path)
    C.setdefault("T19_files_match_the_receipt", []).append(
        by_file[os.path.basename(path)]["sha256"] == hashlib.sha256(b).hexdigest() and int(by_file[os.path.basename(path)]["bytes"]) == len(b))
    pages = int(re.search(r"^Pages:\s+(\d+)", subprocess.run(["pdfinfo", path], capture_output=True, text=True, check=True).stdout, re.M).group(1))
    t = squash(" ".join(subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), path, "-"], capture_output=True, text=True, check=True).stdout
                        for i in range(1, pages + 1)))
    TEXT[os.path.basename(path)] = t
    return {
        "pages": pages,
        "words_from": "text layer" if len(t) >= 500 else "no text layer",
        "guardian_ad_litem": len(re.findall(r"guardians? ad litem", t, re.I)),
        "grievance": len(re.findall(r"grievance", t, re.I)),
        "court_visitor": len(re.findall(r"court visitor", t, re.I)),
        "then_pending_and_decline_to_review": len(re.findall(r"then pending in the court and decline to review", t)),
        "then_pending_and_either_decline_to_review": len(re.findall(r"then pending in the court and either decline to review", t)),
        "case_at_bar": len(re.findall(r"case at bar", t, re.I)),
        "judge_remains_uninformed": len(re.findall(r"remains uninformed (?:as to|of) the complaint", t)),
        "days_25_near_complaint_or_grievance": near_complaint(t, TESTS_25),
        "days_60_near_complaint_or_grievance": near_complaint(t, TESTS_60),
    }


T19 = {k: tests(os.path.join(SITE, f)) for k, f in sorted(FILES.items())}
C["T19_files_match_the_receipt"] = all(C["T19_files_match_the_receipt"])
V["T19_same_tests_on_the_four_county_site_files"] = T19

# ------------------------------------------------------------------ T20: the groups across every court read
courts = {k: v for k, v in V["T16_same_tests_on_every_court_file"].items() if not k.startswith("King_ER")}
C["T20_no_court_in_both_tables"] = not (set(courts) & set(T19))
courts.update(T19)
MORE_THAN_ONE = {"Asotin_Garfield_Columbia": 3, "Ferry_Pend_Oreille_Stevens": 3, "Klickitat_Skamania": 2, "Pacific_Wahkiakum": 2, "Benton_Franklin": 2}
listed = V["T15_state_courts_site_list_of_local_rules"]


def names(test):
    return sorted(k for k, v in courts.items() if test(v))


V["T20_groups_across_all_courts_read"] = {
    "courts_tested": len(courts),
    "counties_in_the_courts_tested": sum(MORE_THAN_ONE.get(k, 1) for k in courts),
    "courts_not_read": listed["superior_courts_listed"] - len(courts),
    "counties_in_the_courts_not_read": listed["counties_named_in_the_list"] - sum(MORE_THAN_ONE.get(k, 1) for k in courts),
    "rules_files_tested": len(V["T16_same_tests_on_every_court_file"]) + len(T19),
    "pages_in_the_files_tested": sum(v["pages"] for v in V["T16_same_tests_on_every_court_file"].values()) + sum(v["pages"] for v in T19.values()),
    "prints_then_pending_and_decline_to_review": names(lambda v: v["then_pending_and_decline_to_review"] > 0),
    "prints_decline_and_a_25_day_sentence": names(lambda v: v["then_pending_and_decline_to_review"] > 0 and v["days_25_near_complaint_or_grievance"] > 0),
    "prints_decline_and_no_25_day_sentence": names(lambda v: v["then_pending_and_decline_to_review"] > 0 and v["days_25_near_complaint_or_grievance"] == 0),
    "prints_judge_remains_uninformed": names(lambda v: v["judge_remains_uninformed"] > 0),
    "prints_a_25_day_sentence": names(lambda v: v["days_25_near_complaint_or_grievance"] > 0),
    "prints_no_25_day_sentence": names(lambda v: v["days_25_near_complaint_or_grievance"] == 0),
    "guardian_named_and_neither_25_nor_60_found": names(lambda v: v["guardian_ad_litem"] > 0 and v["days_60_near_complaint_or_grievance"] == 0 and v["days_25_near_complaint_or_grievance"] == 0),
}

# ------------------------------------------------------------------ the sentences the new finding quotes
D = "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."
CAB = "may only be addressed in the context of the case at bar"
QUOTES = [
    ("Lewis", D), ("Lewis", CAB),
    ("Lewis", "assure that the trial judge or court commissioner remains uninformed as to the complaint"),
    ("Lewis", "Complaint shall be resolved within twenty five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("Whitman", D), ("Whitman", CAB),
    ("Whitman", "Complaints shall be resolved within 25 days of the date of receipt of the written complaint if a case is pending."),
    ("Benton_Franklin", "If a grievance is not dismissed as outlined above and pertains to a pending case or a case in trial, the Court Administrator shall forward it within three (3) business days to the Administrative Presiding Judge or, if trial is underway, to the judicial officer hearing the trial."),
    ("Benton_Franklin", "The judicial officer will endeavor to issue the final decision no later than forty-five (45) days after filing."),
    ("Benton_Franklin", "Grievances Filed During the Pendency of a Case."),
    ("Thurston", "the Superior Court Administrator shall refer the complaint to the Family Court Chief Judge in Title 11, 13 and 26 RCW cases, and shall so inform the complaining person in writing"),
    ("Benton_Franklin", "The Administrative Presiding Judge shall endeavor to complete initial screening within fourteen (14) days."),
    ("Benton_Franklin", "Grievances Filed After Conclusion of the Case or After Discharge."),
    ("Thurston", "Within 10 court days after the Superior Court Administrator receives the written complaint, the Board shall review the complaint"),
    ("Thurston", "the Board shall issue its final decision within 10 court days following receipt of the guardian ad litem's or DGAL's response or passage of the time allowed for response"),
]
V["T18_county_sites_for_the_link_out_courts"]["file_prints_effective_date"] = {
    k: sorted(set(re.findall(r"effective (september 1, 20\d\d)", TEXT[FILES[k]][:1500], re.I))) or ["(none in the first 1,500 characters)"] for k in sorted(FILES)}
missing = [k + ": " + w[:60] for k, w in QUOTES if w not in TEXT[FILES[k]]]
C["T20_quoted_sentences_found"] = True if not missing else missing
V["T20_groups_across_all_courts_read"]["quoted_sentences_checked_for_the_four_courts"] = len(QUOTES)

# ------------------------------------------------------------------ T21: sentences quoted after the second reading, by PDF page
ADDED = [
    ("Skagit", "In pending cases where a guardian ad litem is removed by the trial court, a complaint and the order of removal may be submitted for consideration by this Committee under sections 7.4(b) and (c) of this rule."),
    ("Yakima", "must be brought to the attention of the Court in the form of a motion"),
    ("Yakima", "In a case assigned to a particular judge, the motion must be noted for hearing before that judge."),
    ("Snohomish", "that judicial officer shall be deemed recused. The judicial officer shall not be informed as to the content of the complaint."),
    ("Kitsap", "Grievances determined to have merit may also be forwarded to the Guardian ad Litem/Court Visitor Committee."),
    ("Mason", "The Court may also refer the Complaint to the Court Administrator to be forwarded to the Committee"),
    ("Pacific_Wahkiakum", "the procedures outlined in sections (A) and (B) above"),
    ("Grant", "Unless otherwise directed by the Presiding Judge for good cause, investigations under this rule shall be completed within 60 days of receipt of a grievance"),
    ("Pierce", "Administrative Policy 1 re: Guardian ad Litem Registry"),
    ("Pierce", "Administrative Policy 2"),
    ("Pierce", "Code of Conduct can be found on the Pierce County Superior Court website"),
    ("Benton_Franklin", "Timelines may be modified for good cause by the Administrative Presiding Judge or judicial officer for the grievance."),
    ("Thurston", "Timelines stated herein can be extended by the Superior Court Administrator or by a judicial officer for good cause."),
    ("Thurston", "At any time, a party may bring a motion in court to address the issues raised by a complaint"),
    ("Thurston", "Such a motion shall be heard by a judicial officer other than the one making rulings in the underlying case(s) at issue in the complaint."),
    ("Asotin_Garfield_Columbia", "the grievance resolution procedure set forth by the WACAP association may be substituted by order of the Court provided that the resolution can occur within the time frame set forth in subsection (3) below"),
    ("Clallam", "All grievances involving Juvenile Service volunteers shall be handled as set forth by the Juvenile Services as long as that program continues to be accredited"),
    ("Cowlitz", "complaints made regarding the guardian ad litem services provided by CCCA staff/volunteers"),
    ("Cowlitz", "subject to the disciplinary procedures in CCLGALR 8"),
    ("Island", "shall be handled as set forth in the Island County VGAL Volunteer Policies and Procedures, a copy of which is available from the VGAL director upon request"),
    ("Jefferson", "either the Judge or Director shall decide any grievance that concerns"),
    ("Jefferson", "A case that is open, and the complaint is brought by a party or his/her attorney, but the complaining party has not moved the court to decide the matter."),
    ("Jefferson", "Any party can file a complaint against a volunteer Guardian ad Litem."),
    ("King", "Court Appointed Special Advocates (CASA) with respect to whom other grievance procedures apply"),
    ("Klickitat_Skamania", "Complaints involving Title 13 GALs"),
    ("Chelan", "will follow the complaint procedure outlined in LGALR 98.10(F)"),
]
STATE = os.path.join(COUNTIES, "inputs", "state-courts-site")
page_cache = {}


def by_page(court):
    if court not in page_cache:
        path = os.path.join(SITE, FILES[court]) if court in FILES else os.path.join(STATE, f"LCR_{court}_SUP.pdf")
        parts = [squash(p) for p in subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True, check=True).stdout.split("\f")]
        if len(" ".join(parts)) < 500:
            with open(os.path.join(COUNTIES, "derived", "ocr", f"OCR_LCR_{court}_SUP.txt"), encoding="utf-8", errors="replace") as f:
                parts = [squash(p) for p in f.read().split("\f")]
        page_cache[court] = parts
    return page_cache[court]


found, lost = {}, []
for court, words in ADDED:
    on = [i for i, p in enumerate(by_page(court), 1) if words in p]
    if len(on) != 1:
        lost.append(f"{court}: on pages {on}: {words[:60]}")
    found.setdefault(court, set()).update(on)
C["T21_each_sentence_stands_on_exactly_one_page"] = True if not lost else lost
V["T21_sentences_added_after_the_second_reading"] = {k: sorted(v) for k, v in sorted(found.items())}

json.dump({"recount": "gal_key_recount_v5", "inputs": dict(sorted(INPUTS.items())), "values": V, "checks": C},
          open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
print("inputs", len(INPUTS), "| totals", len(V), "| checks", len(C), "| all checks true:", all(v is True for v in C.values()))
