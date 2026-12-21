#!/usr/bin/env python3
"""Independent recount for the Washington tribal health and ICWA answer key (v0.1).

Reads only the pinned raw inputs (see the README beside this file) and writes every
value the key states. It shares no code with any builder.

Run:  python3 -I tribal_icwa_key_recount_v1.py <pinned_inputs_dir> out.json
Needs poppler's pdftotext and pdfimages on PATH.
"""
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys

ROOT = sys.argv[1]
OUT = sys.argv[2]


def path(*p):
    return os.path.join(ROOT, *p)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pdftext(p):
    return subprocess.run(["pdftotext", "-layout", p, "-"], check=True,
                          capture_output=True, text=True).stdout


out = {"inputs": {}, "values": {}, "checks": {}}
for dp, _, fs in os.walk(ROOT):
    for f in sorted(fs):
        full = os.path.join(dp, f)
        out["inputs"][os.path.relpath(full, ROOT)] = {"bytes": os.path.getsize(full), "sha256": sha256(full)}
V = out["values"]
C = out["checks"]

# ---------------------------------------------------------------- DCYF statewide review
st = pdftext(path("dcyf", "2025-Statewide-ICWCaseReviewReport.pdf"))
st_clean = re.sub(r"\n[^\n]*(Original Date|Office of Tribal Relations \|)[^\n]*", "\n", st)

m = re.search(r"Region 1\s+(\d+)\s+(\d+)\s+(\d+).*?Region 2\s+(\d+)\s+(\d+)\s+(\d+).*?Region 3\s+(\d+)\s+(\d+)\s+(\d+)"
              r".*?Region 4\s+(\d+)\s+(\d+)\s+(\d+).*?Region 5\s+(\d+)\s+(\d+)\s+(\d+).*?Region 6\s+(\d+)\s+(\d+)\s+(\d+)"
              r".*?Statewide\s+(\d+)\s+(\d+)\s+(\d+)", st_clean, re.S)
g = list(map(int, m.groups()))
V["T01_sample"] = {
    "regions": {f"R{i+1}": {"cps": g[i*3], "cfws": g[i*3+1], "total": g[i*3+2]} for i in range(6)},
    "statewide": {"cps": g[18], "cfws": g[19], "total": g[20]},
}
C["T01_regions_sum_to_statewide"] = (sum(g[i*3+2] for i in range(6)) == g[20]
                                     and sum(g[i*3] for i in range(6)) == g[18]
                                     and sum(g[i*3+1] for i in range(6)) == g[19])
V["T01_review_window"] = {
    "practice_from": "2024-07-01" if "beginning on July 1, 2024" in re.sub(r"\s+", " ", st_clean) else None,
    "reviewed": "August 2025 to December 2025" if re.search(r"began in August 2025 and was\s+completed in December 2025", st_clean) else None,
    "report_original_date": "2026-01-16" if "Original Date: Jan. 16, 2026" in st else None,
}
flat = re.sub(r"\s+", " ", st_clean)
yrs = re.search(r"The first review occurred in (\d{4}), followed by subsequent reviews in ([\d, and]+)\.", flat)
V["T04_review_years"] = sorted(set([int(yrs.group(1))] + [int(y) for y in re.findall(r"\d{4}", yrs.group(2))] + [2025]))
V["T04_not_comparable_statement"] = ("results of the current review are not comparable to those of prior reviews" in flat)
V["T04_cites_rcw_13_38_190"] = ("in accordance with RCW 13.38.190" in flat)

# Table 1 exists (per-tribe child counts). Only its existence and smallest cells are recorded,
# never the per-tribe figures, which stay out of every edition (trap X01).
t1_start = st_clean.find("Tribe/Nation/Bands")
t1 = st_clean[t1_start:st_clean.find("Statewide Practice Themes", t1_start)]
cells = [int(x) for x in re.findall(r"[ \t](\d{1,3})[ \t]*$", t1, re.M)]
V["T01_table1_rows"] = len(cells)
V["T01_table1_rows_with_1_to_3"] = sum(1 for c in cells if 1 <= c <= 3)

# Question tables: statewide + six regions, "X of Y" or "--" / "N/A".
qs = {}
b_start = st_clean.find("Strengths (Areas receiving a review rating of 70% or above):\nQuestion")
if b_start < 0:
    b_start = st_clean.rfind("Strengths (Areas receiving")
body = st_clean[b_start:st_clean.find("Summary of Statewide Results", b_start)]
for qm in re.finditer(r"Question (\d+):(.*?)(?=Question \d+:|\Z)", body, re.S):
    q = int(qm.group(1))
    blk = qm.group(2)
    lines = blk.split("\n")
    idx = next((i for i, l in enumerate(lines) if "Count of Fully" in l), None)
    if idx is None:
        continue
    row = lines[idx].split("Count of Fully", 1)[1]
    nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
    toks = re.findall(r"(\d+) of {1,2}(\d+)|(\d+) of(?! {1,2}\d)|(--|N/A)", row)
    spill = re.findall(r"\b(\d+)\b", nxt)
    vals = []
    for a, b, dangling, na in toks:
        if na:
            vals.append(None)
        elif dangling:
            vals.append([int(dangling), int(spill.pop(0))])
        else:
            vals.append([int(a), int(b)])
    pct = re.search(r"% Fully\s*(?:Achieved)?\s+([\d.]+%|N/A)", blk)
    qs[q] = {"statewide": vals[0] if vals else None, "regions": vals[1:7],
             "statewide_pct_printed": pct.group(1) if pct else None,
             "text": re.sub(r"\s+", " ", lines[0]).strip()}
V["T02_questions"] = {str(k): qs[k] for k in sorted(qs)}
V["T02_question_count"] = len(qs)
sum_ok = {}
for q, d in qs.items():
    if d["statewide"] is None:
        continue
    regs = [r for r in d["regions"] if r]
    sum_ok[q] = (sum(r[0] for r in regs) == d["statewide"][0] and sum(r[1] for r in regs) == d["statewide"][1])
C["T02_regions_sum_to_statewide"] = sum_ok
# A question whose six regional cells do not add up to DCYF's own statewide cell is an
# inconsistency inside DCYF's published table, not a parse failure: it is recorded with both
# figures and printed as DCYF's own numbers, never corrected by us.
V["T02_source_inconsistencies"] = [
    {"question": q, "statewide_printed": qs[q]["statewide"],
     "regions_sum": [sum(r[0] for r in qs[q]["regions"] if r), sum(r[1] for r in qs[q]["regions"] if r)]}
    for q in sorted(sum_ok) if not sum_ok[q]]
C["T02_every_question_has_7_cells"] = all(len([qs[q]["statewide"]] + qs[q]["regions"]) == 7 for q in qs)
pct_ok = {}
for q, d in qs.items():
    if d["statewide"] and d["statewide_pct_printed"] not in (None, "N/A"):
        x, y = d["statewide"]
        printed = float(d["statewide_pct_printed"].rstrip("%"))
        decimals = len(d["statewide_pct_printed"].rstrip("%").partition(".")[2])
        pct_ok[q] = abs(round(100 * x / y, decimals) - printed) < 1e-9
C["T02_printed_pct_matches_counts"] = all(pct_ok.values())
V["T02_printed_pct_mismatch"] = sorted(q for q in pct_ok if not pct_ok[q])
for item in V["T02_source_inconsistencies"]:
    d = qs[item["question"]]
    x, y = item["regions_sum"]
    item["printed_pct"] = d["statewide_pct_printed"]
    item["printed_pct_matches_regions_sum"] = d["statewide_pct_printed"] == f"{round(100 * x / y)}%"
    item["printed_pct_matches_statewide_cell"] = d["statewide_pct_printed"] == f"{round(100 * d['statewide'][0] / d['statewide'][1])}%"
C["T02_only_known_inconsistencies"] = sorted(q for q in sum_ok if not sum_ok[q]) == [6, 14]
V["T02_single_case_cells"] = sorted(
    [f"Q{q} statewide" for q, d in qs.items() if d["statewide"] and d["statewide"][1] == 1] +
    [f"Q{q} R{i+1}" for q, d in qs.items() for i, r in enumerate(d["regions"]) if r and r[1] == 1])

# ---------------------------------------------------------------- DCYF guide: authority per question
gd_raw = pdftext(path("dcyf", "ICW-CaseReview-Guide.pdf"))
gd = re.sub(r"\n[^\n]*(Original Date|Office of Tribal Relations \||REVIEWER.S GUIDE)[^\n]*", "\n", gd_raw)
gbody = gd[gd.find("Reviewer Resources"):]
gstart = gd.rfind("\n", 0, gd.find("Reviewer Resources"))
gbody = gd[gd.rfind("1. Was the father", 0, gd.find("Reviewer Resources")):]
auth = {}
parts = re.split(r"\n\s{0,8}(\d{1,2})\.\s+(?=[A-Z])", "\n" + gbody)
for i in range(1, len(parts), 2):
    q = int(parts[i])
    if q in auth or q > 28:
        continue
    txt = parts[i + 1]
    rcw = sorted(set(re.findall(r"RCW (13\.3\d\.\d{3})", txt)))
    cfr = sorted(set(re.findall(r"25 C\.?F\.?R\.? ?§? ?(23\.\d+)", txt)))
    usc = sorted(set(re.findall(r"25 U\.?S\.?C\.? ?§? ?(\d{4})", txt)))
    pol = sorted(set(re.findall(r"Policies (?:and|&) Procedures (2\.\d+\.\d+)", txt)))
    auth[q] = {"rcw_cited": rcw, "cfr_cited": cfr, "usc_cited": usc, "dcyf_policy_cited": pol,
               "label": "law cited by DCYF" if (rcw or cfr or usc) else "DCYF policy only"}
V["T03_authority"] = {str(k): auth[k] for k in sorted(auth)}
V["T03_law_cited_questions"] = sorted(q for q, a in auth.items() if a["label"] == "law cited by DCYF")
V["T12_guide_cites_rcw_13_39_130"] = len(re.findall(r"RCW 13\.39\.130", gd))
V["T12_guide_revised"] = "2025-03-12" if "Revised Date: March 12, 2025" in gd_raw else None

# ---------------------------------------------------------------- Law texts
rcw = pdftext(path("law", "RCW_13.38_combined.pdf"))
rflat = re.sub(r"\s+", " ", re.sub(r"\n[^\n]*Certified on[^\n]*", "\n", rcw))
V["T11_rcw_070_agent_as_published_in_fr"] = ("addressed to the tribal agent designated by the Indian child's tribe or tribes for receipt of Indian child welfare act notice, as published by the bureau of Indian affairs in the federal register" in rflat)
V["T11_rcw_070_ten_days"] = ("No foster care placement or termination of parental rights proceeding shall be held until at least ten days after receipt of notice" in rflat)
V["T11_rcw_190_monitoring"] = ("shall establish standards and procedures for the department's review of cases subject to this chapter and methods for monitoring the department's compliance" in rflat)
V["T11_rcw_130_is_qew_section"] = ("13.38.130 Involuntary foster care placement, termination of parental rights—Determination—Qualified expert witness" in rflat)
V["T11_rcw_180_4_tribe_order"] = bool(re.search(r"\(4\) Notwithstanding the placement preferences listed in subsections \(2\) and \(3\) of this section, if a different order of placement preference is established by the child's tribe", rflat))
t13 = open(path("law", "RCW_title13_chapter_list_2026-12-21.html"), encoding="utf-8", errors="replace").read()
t13_chapters = sorted(set(re.findall(r"cite=(13\.\d+[A-Z]?)'", t13)))
V["T12_title13_chapters"] = t13_chapters
V["T12_rcw_13_39_exists"] = "13.39" in t13_chapters
V["T11_rcw_certified"] = re.search(r"Certified on (\d+/\d+/\d{4})", rcw).group(1)
V["T11_rcw_has_24_hours"] = bool(re.search(r"24 hours|twenty-four hours", rflat))

cfr = open(path("law", "25CFR23.xml"), encoding="utf-8").read()
def cfr_sec(n):
    mm = re.search(r'<DIV8 N="%s".*?</DIV8>' % re.escape(n), cfr, re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", mm.group(0))))
s11 = cfr_sec("23.11")
p11 = s11[s11.find("(11) For"):s11.find("(12) For")]
V["T06_wa_copy_to"] = {
    "paragraph": "25 CFR 23.11(b)(11)",
    "states": re.search(r"proceedings in ([^,]+, [^,]+, or \w+)", p11).group(1),
    "office": "Portland Regional Director, Bureau of Indian Affairs" if "Portland Regional Director, Bureau of Indian Affairs" in p11 else None,
    "address": "911 NE 11th Avenue, Portland, Oregon 97232" if "911 NE 11th Avenue, Portland, Oregon 97232" in p11 else None,
}
V["T06_cfr_23_11a_registered_or_certified"] = ("by registered or certified mail with return receipt requested" in s11)
V["T11_cfr_23_122_is_qew"] = "qualified expert witness" in cfr_sec("23.122").lower()
V["T11_cfr_has_24_hours"] = bool(re.search(r"24 hours|twenty-four hours", cfr))

usc = html.unescape(re.sub(r"<[^>]+>", " ", open(path("law", "USCODE-25-chap21.htm"), encoding="utf-8", errors="replace").read()))
uflat = re.sub(r"\s+", " ", usc)
V["T11_usc_1912a_ten_days"] = ("No foster care placement or termination of parental rights proceeding shall be held until at least ten days after receipt of notice" in uflat)
e_part = uflat[uflat.find("(e) Foster care placement orders"):uflat.find("(f) Parental rights termination orders")]
V["T11_usc_1912e_qew"] = "testimony of qualified expert witnesses" in e_part
V["T11_usc_1915c_tribe_order"] = ("if the Indian child's tribe shall establish a different order of preference by resolution" in uflat)

# ---------------------------------------------------------------- Federal Register
frj = json.load(open(path("fr", "fr_2026-10420.json")))
V["T09_agent_list"] = {"citation": frj["citation"], "publication_date": frj["publication_date"],
                      "pages": f'{frj["start_page"]}-{frj["end_page"]}'}
imgs = subprocess.run(["pdfimages", "-list", path("fr", "fr_2026-10420.pdf")], capture_output=True, text=True).stdout
img_pages = sorted({int(l.split()[0]) for l in imgs.splitlines()[2:] if l.strip()})
V["T09_agent_list_image_pages"] = len(img_pages)
info = subprocess.run(["pdfinfo", path("fr", "fr_2026-10420.pdf")], capture_output=True, text=True).stdout
V["T09_agent_list_pdf_pages"] = int(re.search(r"Pages:\s+(\d+)", info).group(1))
fr25 = open(path("fr", "fr_2025-13018.htm"), encoding="utf-8", errors="replace").read()
V["T09_2025_list_is_text"] = ("Lummi Tribe of the Lummi Reservation" in fr25)
fr01899 = pdftext(path("fr", "fr_2026-01899.pdf"))
V["T09_tribal_entities_list_cite"] = "91 FR 4102" if re.search(r"91\s+FR\s+4102|Federal Register\s*/\s*Vol\. 91, No\. 20", fr01899) or "4102" in fr01899[:3000] else None

# ---------------------------------------------------------------- CMS
hgi = list(csv.DictReader(open(path("cms", "hospital_general_information_xubh-q36u_2026-10-26.csv"), encoding="utf-8-sig")))
pos = list(csv.DictReader(open(path("cms", "pos_qies_hospital_and_other_Q3_2026.csv"), encoding="latin-1")))
hgi_tribal = {r["Facility ID"] for r in hgi if r["Hospital Ownership"] == "Tribal"}
pos_t = {r["PRVDR_NUM"]: r for r in pos if r["GNRL_CNTL_TYPE_CD"] == "10" and r["PGM_TRMNTN_CD"] == "00"}
V["T05_hgi_rows"] = len(hgi)
V["T05_hgi_tribal_national"] = len(hgi_tribal)
V["T05_pos_active_control_10_national"] = len(pos_t)
V["T05_pos_minus_hgi"] = sorted((c, pos_t[c]["FAC_NAME"].strip(), pos_t[c]["STATE_CD"]) for c in set(pos_t) - hgi_tribal)
V["T05_hgi_minus_pos"] = sorted(hgi_tribal - set(pos_t))
V["T05_wa_hgi_tribal"] = sum(1 for r in hgi if r["State"] == "WA" and r["Hospital Ownership"] == "Tribal")
V["T05_wa_pos_control_05_or_10_active"] = sum(1 for r in pos if r["STATE_CD"] == "WA" and r["GNRL_CNTL_TYPE_CD"] in ("05", "10") and r["PGM_TRMNTN_CD"] == "00")
V["T05_wa_hgi_federal"] = sum(1 for r in hgi if r["State"] == "WA" and r["Hospital Ownership"] == "Government - Federal")

# ---------------------------------------------------------------- HCA map (labels only; the operator type is a colour read by eye)
hca = pdftext(path("hca", "wa-tribes-and-tribal-clinics_82-329_2025-09.pdf"))
hflat = re.sub(r"\s+", " ", hca)
V["T07_hca_form"] = "82-329 (9/25)" if "82-329 (9/25)" in hca else None
V["T07_hca_labels_present"] = {k: (k in hflat) for k in ["Colville Service", "Unit-Omak", "Unit-Nespelem", "Wellpinit", "Yakama", "SIHB", "NATIVE", "Tribal Clinic - Indian Health Service", "Urban Indian Health Programs", "No Clinic - Purchased and Referred Care Only"]}

# ---------------------------------------------------------------- Lighthouse snapshot (a recorded read-only query, not a live call)
lh = json.load(open(path("lighthouse", "icwa_contact_points_snapshot_2026-12-21.json")))
V["T08_lighthouse_icwa_points"] = {r["rule"].split(":")[0]: r["icwa_contact_points"] for r in lh["rules"]}
V["T08_lighthouse_wa_or_id_points_every_rule"] = sorted({r["in_wa_or_id"] for r in lh["rules"]})
V["T08_lighthouse_portland_points_every_rule"] = sorted({r["mention_portland"] for r in lh["rules"]})
C["T08_zero_under_every_rule"] = V["T08_lighthouse_wa_or_id_points_every_rule"] == [0] and V["T08_lighthouse_portland_points_every_rule"] == [0]
C["T08_by_state_sums"] = all(sum(r["by_state"].values()) == r["icwa_contact_points"] for r in lh["rules"])

json.dump(out, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps({k: out["checks"][k] for k in out["checks"] if not isinstance(out["checks"][k], dict)}))
