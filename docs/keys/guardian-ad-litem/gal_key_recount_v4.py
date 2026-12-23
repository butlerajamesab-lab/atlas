#!/usr/bin/env python3
"""Independent recount for WA_GUARDIAN_AD_LITEM_KEY v0.4.

T01 to T14 are recounted by running gal_key_recount_v3.py unchanged (which runs v2 and v1 unchanged). T15 to T17,
the wider look at every superior court's local rules as the state courts site hosts them, are derived here.
Shares no code with the key writer or any builder. Writes no person's name, phone number or e-mail address.

Run (v3's first five arguments, then the counties folder, then the output):
  python3 -I gal_key_recount_v4.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> \
      <whatcom_documents_dir> <wa_counties_dir> out.json

Words are taken page by page with pdftotext in its plain mode (not the layout mode the first survey used). The
four files that are page pictures with no text layer are read from the saved machine reading in derived/ocr.

Needs poppler (pdftotext, pdfinfo).
"""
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
SITE = os.path.join(COUNTIES, "inputs", "state-courts-site")
OCR = os.path.join(COUNTIES, "derived", "ocr")
WHATCOM_RULES = os.path.join(DOCS, "whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf")

with tempfile.TemporaryDirectory() as tmp:
    before = os.path.join(tmp, "v3.json")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "gal_key_recount_v3.py"), COURTS, GAL, WHATCOM, SECOND, DOCS, before],
                   check=True, stdout=subprocess.DEVNULL)
    R3 = json.load(open(before, encoding="utf-8"))
INPUTS, V, C = dict(R3["inputs"]), dict(R3["values"]), dict(R3["checks"])


def pin(path):
    b = open(path, "rb").read()
    INPUTS[os.path.relpath(path, ROOT)] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    return b


def squash(t):
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"),
                 ("\u00a0", " "), ("\u200b", ""), ("\u00ad", "")):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


# ------------------------------------------------------------------ T15: the state courts site's own list
page = pin(os.path.join(SITE, "localsupbycrt.html")).decode("utf-8", errors="replace")
king = pin(os.path.join(SITE, "localsupbycrt_king.html")).decode("utf-8", errors="replace")
body = page[page.index("<H2>Superior Court Rules</H2>"):]
body = body[:body.index("About Local Court Rules")]
cells = re.split(r"<td[^>]*nowrap[^>]*>", body, flags=re.I)[1:]
listed = []
for cell in cells:
    m = re.search(r'<a\s+href="([^"]+)"\s*>(.*?)</a>', cell, flags=re.S | re.I)
    name = squash(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))))
    listed.append({"name": name, "href": html.unescape(m.group(1)), "link_out": "Link to Local Court" in cell})
plain = squash(html.unescape(re.sub(r"<[^>]+>", " ", page)))


def counties_in(name):
    short = re.sub(r"\s*(County )?Superior Courts?$", "", name).strip()
    return [c.strip() for c in re.split(r"[/-]", short) if c.strip()]


hosted = [r for r in listed if not r["link_out"]]
outs = [r for r in listed if r["link_out"]]
king_pdfs = re.findall(r'href="[^"]*/(LCR_King_SUP[^"/]*\.pdf)"', king)
whatcom_href = [r["href"] for r in outs if r["name"].startswith("Whatcom")][0]
spokane_href = [r["href"] for r in outs if r["name"].startswith("Spokane")][0]
V["T15_state_courts_site_list_of_local_rules"] = {
    "superior_courts_listed": len(listed),
    "counties_named_in_the_list": sum(len(counties_in(r["name"])) for r in listed),
    "courts_with_rules_hosted_on_the_state_site": len(hosted),
    "courts_marked_link_to_local_court": len(outs),
    "courts_marked_link_to_local_court_names": sorted(re.sub(r"\s*(County )?Superior Courts?$", "", r["name"]) for r in outs),
    "counties_in_the_link_out_courts": sum(len(counties_in(r["name"])) for r in outs),
    "courts_listed_as_more_than_one_county": sorted(re.sub(r"\s*(County )?Superior Courts?$", "", r["name"]) for r in listed if len(counties_in(r["name"])) > 1),
    "king_sub_page_rules_files": len(king_pdfs),
    "page_says_questions_go_to_the_local_court": "Questions about rule accuracy or whether the rules are current and complete should be directed to the local court." in plain,
    "page_says_not_always_made_aware_of_local_changes": "While an effort is made to keep the links current, this site is not always made aware of local changes." in plain,
    "whatcom_link_on_the_list_ends": whatcom_href.rsplit("/", 1)[-1],
    "whatcom_link_on_the_list_is_document_number": re.search(r"/View/(\d+)/", whatcom_href).group(1),
    "spokane_link_on_the_list_ends": spokane_href.rsplit("/", 1)[-1].split("?")[0],
}

# ------------------------------------------------------------------ T16: the same tests on every court's file
DAYS = r"(?: \((?:25|60)\))?(?: calendar| business| court)? days"
TESTS_25 = re.compile(r"(?:twenty-?\s?five|\b25\b)" + DAYS, re.I)
TESTS_60 = re.compile(r"(?:sixty|\b60\b)" + DAYS, re.I)


def near_complaint(text, pattern):
    """Matches of the day pattern that have 'complaint' or 'grievance' within 200 characters on either side."""
    return sum(1 for m in pattern.finditer(text)
               if re.search(r"complaint|grievance", text[max(0, m.start() - 200):m.end() + 200], re.I))


def read_file(path):
    """Returns (pages, words_from, text). A file whose pages hold fewer than 500 characters in all is a picture file."""
    pin(path)
    pages = int(re.search(r"^Pages:\s+(\d+)", subprocess.run(["pdfinfo", path], capture_output=True, text=True, check=True).stdout, re.M).group(1))
    parts = []
    for i in range(1, pages + 1):
        parts.append(subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), path, "-"], capture_output=True, text=True, check=True).stdout)
    text = squash(" ".join(parts))
    if len(text) >= 500:
        return pages, "text layer", text
    saved = os.path.join(OCR, "OCR_" + os.path.basename(path)[:-4] + ".txt")
    raw = pin(saved).decode("utf-8", errors="replace")
    C.setdefault("T16_machine_reading_has_one_part_per_page", []).append(len(raw.split("\f")) == pages)
    return pages, "machine reading of page pictures", squash(raw)


def tests(path):
    pages, source, t = read_file(path)
    TEXT[os.path.basename(path)], SOURCE[os.path.basename(path)] = t, source
    return {
        "pages": pages,
        "words_from": source,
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


TEXT, SOURCE = {}, {}
files = sorted(f for f in os.listdir(SITE) if f.startswith("LCR_") and f.endswith(".pdf"))
T16 = {}
for f in files:
    T16[f[4:-8] if f.endswith("_SUP.pdf") else f[4:-4].replace("_SUP_", "_")] = tests(os.path.join(SITE, f))
T16["Whatcom"] = tests(WHATCOM_RULES)   # already pinned and read for key v0.2; the same tests, for one table
C["T16_machine_reading_has_one_part_per_page"] = all(C.get("T16_machine_reading_has_one_part_per_page", [True]))
V["T16_same_tests_on_every_court_file"] = T16

# ------------------------------------------------------------------ T17: the groups the findings rest on
courts = {k: v for k, v in T16.items() if not k.startswith("King_ER")}


def names(test):
    return sorted(k for k, v in courts.items() if test(v))


MORE_THAN_ONE = {"Asotin_Garfield_Columbia": 3, "Ferry_Pend_Oreille_Stevens": 3, "Klickitat_Skamania": 2, "Pacific_Wahkiakum": 2}
COUNTIES_OF = {k: MORE_THAN_ONE.get(k, 1) for k in courts}
V["T17_groups_across_the_courts_read"] = {
    "rules_files_tested": len(T16),
    "courts_tested": len(courts),
    "counties_in_the_courts_tested": sum(COUNTIES_OF.values()),
    "courts_not_read": len(listed) - len(courts),
    "counties_in_the_courts_not_read": sum(len(counties_in(r["name"])) for r in listed) - sum(COUNTIES_OF.values()),
    "pages_in_the_files_tested": sum(v["pages"] for v in T16.values()),
    "files_that_are_page_pictures": names(lambda v: v["words_from"] != "text layer"),
    "no_mention_of_guardian_ad_litem": names(lambda v: v["guardian_ad_litem"] == 0),
    "guardian_ad_litem_named_but_word_grievance_absent": names(lambda v: v["guardian_ad_litem"] > 0 and v["grievance"] == 0),
    "prints_then_pending_and_decline_to_review": names(lambda v: v["then_pending_and_decline_to_review"] > 0),
    "prints_then_pending_and_either_decline": names(lambda v: v["then_pending_and_either_decline_to_review"] > 0),
    "prints_decline_and_a_25_day_sentence": names(lambda v: v["then_pending_and_decline_to_review"] > 0 and v["days_25_near_complaint_or_grievance"] > 0),
    "prints_decline_and_no_25_day_sentence": names(lambda v: v["then_pending_and_decline_to_review"] > 0 and v["days_25_near_complaint_or_grievance"] == 0),
    "prints_judge_remains_uninformed": names(lambda v: v["judge_remains_uninformed"] > 0),
    "prints_a_25_day_sentence": names(lambda v: v["days_25_near_complaint_or_grievance"] > 0),
    "prints_a_60_day_sentence": names(lambda v: v["days_60_near_complaint_or_grievance"] > 0),
    "prints_60_but_no_25": names(lambda v: v["days_60_near_complaint_or_grievance"] > 0 and v["days_25_near_complaint_or_grievance"] == 0),
    "guardian_named_and_neither_25_nor_60_found": names(lambda v: v["guardian_ad_litem"] > 0 and v["days_60_near_complaint_or_grievance"] == 0 and v["days_25_near_complaint_or_grievance"] == 0),
}

# ------------------------------------------------------------------ the sentences the findings quote
galr7 = squash(subprocess.run(["pdftotext", os.path.join(COURTS, "rules", "GALR_7.pdf"), "-"], capture_output=True, text=True, check=True).stdout)
TEXT["GALR_7.pdf"], SOURCE["GALR_7.pdf"] = galr7, "text layer"
QUOTES = [
    ("GALR_7.pdf", "Each court shall promulgate rules that set out or refer to policies and procedures establishing and governing the filing, investigating, and adjudicating grievances made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW."),
    ("GALR_7.pdf", "The rules shall establish separate procedures addressing grievances or complaints filed during the pendency of a case, and grievances or complaints filed subsequent to the conclusion of a case."),
    ("GALR_7.pdf", "The limit shall not be longer than 25 days for complaints filed while a case is pending or 60 days for complaints filed subsequent to the conclusion of a case."),
    ("GALR_7.pdf", "The rules shall provide for confidentiality of complaints until merit has been found."),
    ("LCR_Adams_SUP.pdf", "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_Adams_SUP.pdf", "Complaints shall be resolved within 25 days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Cowlitz_SUP.pdf", "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_Cowlitz_SUP.pdf", "Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Cowlitz_SUP.pdf", "assure that the trial judge remains uninformed as to the complaint"),
    ("LCR_Ferry_Pend_Oreille_Stevens_SUP.pdf", "Make a finding that the complaint concerns a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_Ferry_Pend_Oreille_Stevens_SUP.pdf", "Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Ferry_Pend_Oreille_Stevens_SUP.pdf", "assure that the trial judge or court commissioner remains uninformed as to the complaint"),
    ("LCR_San_Juan_SUP.pdf", "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_San_Juan_SUP.pdf", "Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Skagit_SUP.pdf", "Making a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_Skagit_SUP.pdf", "Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Skagit_SUP.pdf", "assure that the trial judge remains uninformed as to the complaint"),
    ("whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "then pending in the court and decline to review the complaint and so inform the complainant"),
    ("whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "Complaints shall be resolved within twenty-five (25) days of the date of receipt of the written complaint if a case is pending."),
    ("LCR_Chelan_SUP.pdf", "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("LCR_Snohomish_SUP.pdf", "Make a finding that the complaint/grievance is with regard to a case then pending in the court and either decline to review the complaint/grievance, and so inform the complainant or process the complaint/grievance pursuant to (2) or (3)."),
    ("LCR_Snohomish_SUP.pdf", "If the grievance or complaint relates to a pending case then it shall be resolved within 25 days of the receipt of the complaint."),
    ("LCR_Yakima_SUP.pdf", "If the complaint related to an on-going case, the complainant shall be advised that the complaint may be addressed only in the case at bar"),
    ("LCR_Yakima_SUP.pdf", "Such complaints shall be processed in a manner which assures that the trial judge remains uninformed of the complaint."),
    ("LCR_Yakima_SUP.pdf", "This process shall be completed in 25 days."),
    ("LCR_Clallam_SUP.pdf", "Upon the filing of a grievance for a case that is pending, the judicial officer handling the underlying case will be assigned to resolve the grievance."),
    ("LCR_Clallam_SUP.pdf", "The judicial officer will then rule on the grievance within twenty-five days of the grievance being filed."),
    ("LCR_Grays_Harbor_SUP.pdf", "If the grievance pertains to a pending case or if trial in the pending case is underway, the Court Administrator shall, within three business days of receipt, forward the grievance to the presiding or assigned judicial officer to handle the grievance"),
    ("LCR_Grays_Harbor_SUP.pdf", "no later than twenty-five days following the filing of the grievance"),
    ("LCR_Grays_Harbor_SUP.pdf", "five additional business days shall be added to each subsequent deadline indicated in that section"),
    ("LCR_Pacific_Wahkiakum_SUP.pdf", "forward the grievance to the presiding judge to handle the grievance"),
    ("LCR_Pacific_Wahkiakum_SUP.pdf", "no later than twenty-five days after filing the grievance"),
    ("LCR_Pacific_Wahkiakum_SUP.pdf", "five additional business days shall be added to each subsequent deadline indicated in that section"),
    ("LCR_Walla_Walla_SUP.pdf", "If the complaint involves a pending case, the matter shall then be referred to and considered by the judge hearing the case."),
    ("LCR_Walla_Walla_SUP.pdf", "Complaints filed while a case is pending shall be resolved within twenty-five (25) days."),
    ("LCR_Kitsap_SUP.pdf", "A grievance concerning the conduct of a guardian ad litem, court visitor, or VGAL in an ongoing case must be brought to the attention of the judge or commissioner hearing that case."),
    ("LCR_Kitsap_SUP.pdf", "the Committee shall issue a decision no later than 25 days after the Court renders a decision on the aggrieved party's motion"),
    ("LCR_Kitsap_SUP.pdf", "Grievances in ongoing cases become part of the court record and are therefore not confidential."),
    ("LCR_Mason_SUP.pdf", "It shall be brought before the Court as a written motion filed by a party to the case or his or her attorney"),
    ("LCR_Mason_SUP.pdf", "the Committee shall issue a decision no later than 25 days from the date the Grievance is forwarded by the Court Administrator"),
    ("LCR_King_SUP.pdf", "If the complaint relates to a pending case the complaint shall be resolved within 25 days of the receipt of the complaint."),
    ("LCR_Asotin_Garfield_Columbia_SUP.pdf", "The complaint must be resolved within 25 days for any complaint filed while a case is pending or 60 days for any complaint filed subsequent to the conclusion of a case."),
    ("LCR_Klickitat_Skamania_SUP.pdf", "A complaint involving a pending case shall be resolved within 25 days of receipt of complaint."),
    ("LCR_Grant_SUP.pdf", "investigations under this rule shall be completed within 60 days of receipt of a grievance"),
    ("LCR_Grant_SUP.pdf", "whether or not said officer is otherwise involved in a pending case from which the grievance arises"),
    ("LCR_Island_SUP.pdf", "advising the complainant that the matter must be handled in context of the pending case"),
    ("LCR_Island_SUP.pdf", "Complaints or grievance filed subsequent to the conclusion of a case shall be resolved within sixty (60) calendar days of the date of receipt of the written complaint or grievance."),
    ("LCR_Jefferson_SUP.pdf", "A grievance concerning pending or not completed case shall be directed to the judicial officer presiding over the case."),
    ("LCR_Douglas_SUP.pdf", "Make a finding that the complaint has no merit on it's face, and decline to review the complaint and so inform the complainant"),
    ("LCR_Okanogan_SUP.pdf", "Make a finding that the grievance has no merit on its face, and decline to review the grievance and so inform the complainant"),
    ("LCR_Pierce_SUP.pdf", "Family Law Guardian ad Litem/Parenting Investigator Grievance Committee"),
    ("LCR_Clark_SUP.pdf", "Has been removed pursuant to action by the court under LGALR 7."),
    ("LCR_Kittitas_SUP.pdf", "The Court Administrator maintains and administers the Title 11 and 26 Guardian Ad Litem Registry."),
    ("LCR_Adams_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("LCR_Chelan_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("LCR_Cowlitz_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("LCR_Ferry_Pend_Oreille_Stevens_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("LCR_San_Juan_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("LCR_Skagit_SUP.pdf", "may only be addressed in the context of the case at bar"),
    ("whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "may only be addressed in the context of the case at bar"),
    ("whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "Make a finding that the complaint is with regard to a case then pending in the court and decline to review the complaint and so inform the complainant."),
    ("whatcom_87342_Local-Court-Rules-Effective-Sept-1-2025.pdf", "assure that the trial judge remains uninformed as to the complaint"),
    ("LCR_Snohomish_SUP.pdf", "assure that the trial judge remains uninformed as to the complaint/grievance"),
    ("LCR_Snohomish_SUP.pdf", "the Chair of the Superior Court VGAL Committee or his/her designee"),
    ("LCR_Snohomish_SUP.pdf", "of the date of receipt of the written complaint if a case is pending"),
    ("LCR_King_SUP.pdf", "The Registry Manager shall immediately deliver the complaint to the presiding judge or to such person designated by the presiding judge to resolve such complaints"),
    ("LCR_Clark_SUP.pdf", "RULE 2.0 GENERAL RESPONSIBILITIES [Rescinded September 1, 2026]"),
    ("LCR_Clark_SUP.pdf", "GUARDIAN AD LITEM RULES - LGALR"),
    ("LCR_Island_SUP.pdf", "no later than fourteen (14) days after receiving the complaint or grievance advising the complainant that the matter must be handled in context of the pending case"),
    ("LCR_Okanogan_SUP.pdf", "within ten (10) business days"),
    ("LCR_Douglas_SUP.pdf", "within 10 business days"),
    ("LCR_Chelan_SUP.pdf", "within 10 business days"),
    ("GALR_7.pdf", "The rules shall include a time limit during which a complaint must be resolved."),
]
missing = [f + ": " + w[:60] for f, w in QUOTES if w not in TEXT[f]]
C["T17_quoted_sentences_found"] = True if not missing else missing
V["T17_groups_across_the_courts_read"]["quoted_sentences_checked"] = len(QUOTES)
V["T17_groups_across_the_courts_read"]["quoted_sentences_from_machine_reading"] = sum(1 for f, w in QUOTES if SOURCE[f] != "text layer")

json.dump({"recount": "gal_key_recount_v4", "inputs": dict(sorted(INPUTS.items())), "values": V, "checks": C},
          open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
print("inputs", len(INPUTS), "| totals", len(V), "| checks", len(C), "| all checks true:", all(v is True for v in C.values()))
