#!/usr/bin/env python3
"""Second count for key v0.3 of the agency part: the three groups of totals it adds (T19 to T21).

It takes the v2 second count's output as it stands and adds the three groups. The key's values were typed after
reading the reports' pages as laid-out text and as pictures. This count works another way: it finds each table on
the page by its ruled lines (pdfplumber), takes the row by the words in its first cell, and works out the
differences, the sums and the shares itself. It shares no code with the key's own file.

Two checks the key does not state are made on the way and stop the run if they fail:
  - each 'State' percent in the federal report's table is the State count over the State total, to one decimal;
  - each file rate used is numerator over denominator, to one decimal.

Run:  python3 -I foster_care_agency_key_recount_v3_additions.py <pinned_inputs_dir> <first_contact_reports_dir> <recount_v2_output.json> <out.json>
"""
import csv
import hashlib
import json
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

import pdfplumber
from pypdf import PdfReader

IN, REP, V2, OUT = sys.argv[1:5]
R = json.load(open(V2, encoding="utf-8"))
YEARLY = {"2021": "2020cw-qa.pdf", "2022": "QualityAssuranceLegislativeReportFY2022.pdf", "2023": "CWAnnualQAReport-2023.pdf",
          "2024": "CWQualityAssurance-FY24.pdf", "2025": "CW-QualityAssurance-2025.pdf"}
FEDERAL = "2025APSR.pdf"
NOTE = "time extensions and attempted contacts are no longer counted as compliant"


def flat(s):
    return " ".join((s or "").split())


def one_decimal(num, den):
    return (Decimal(100) * num / den).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


# ------------------------------------------------------------------ the data file's State Wide rows
with open(os.path.join(IN, "opendata/642c-ux29_rows.csv"), encoding="utf-8-sig", newline="") as fh:
    rows = list(csv.DictReader(fh))


def file_rate(year, hours):
    hit = [r for r in rows if r["year"] == year and r["metric"] == f"Initial Face to Face: {hours}" and r["category"] == "State Wide"]
    assert len(hit) == 1, (year, hours, len(hit))
    n, d = int(hit[0]["numerator"]), int(hit[0]["denominator"])
    assert abs(one_decimal(n, d) - Decimal(hit[0]["rate"])) <= Decimal("0.1"), hit[0]
    return hit[0]["rate"]


# ------------------------------------------------------------------ the five yearly reports
by_year, targets, notes, pages = {}, {}, {}, {}
for year, name in YEARLY.items():
    path = os.path.join(REP, name)
    reader = PdfReader(path)
    text = [flat(p.extract_text()) for p in reader.pages]
    pages[year] = len(text)
    # the report must say, on its own pages, that its state measures run through this fiscal year
    assert f"State measures report performance through SFY {year}" in " ".join(text), (name, year)
    notes[year] = " ".join(text).count(NOTE)
    found = {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    cells = [flat(c) for c in row if flat(c)]
                    if len(cells) < 3:
                        continue
                    first = cells[0].lower()
                    if "non-emergent" in first:
                        which = "72 Hours"
                    elif "emergent" in first:
                        which = "24 Hours"
                    else:
                        continue
                    assert which not in found, (name, which)
                    # a cell can come off the page twice; the target is the second cell and the performance figure the last
                    found[which] = (cells[1].rstrip("*").strip(), re.fullmatch(r"(\d+\.\d)%", cells[-1]).group(1))
    assert set(found) == {"24 Hours", "72 Hours"}, (name, found)
    targets[year] = [found["24 Hours"][0], found["72 Hours"][0]]
    by_year[year] = {}
    for hours in ("24 Hours", "72 Hours"):
        mine, theirs = found[hours][1], file_rate(year, hours)
        by_year[year][hours] = [mine, theirs, str(Decimal(theirs) - Decimal(mine))]
R["T19_first_contact_in_the_yearly_reports_and_the_file"] = {
    "by_fiscal_year": by_year, "state_target_as_printed": targets,
    "times_the_counting_note_appears": notes, "pages_in_each_report": pages,
    "yearly_report_rates_for_2023_to_2025_and_how_many_are_under_95": [
        len(late := [Decimal(v[0]) for y in ("2023", "2024", "2025") for v in by_year[y].values()]), len([x for x in late if x < 95])],
    "file_total_rate": {y: file_rate(y, "Total") for y in ("2023", "2024")},
}

# ------------------------------------------------------------------ the federal report
path = os.path.join(REP, FEDERAL)
reader = PdfReader(path)
where = [i for i in range(5, 30) if "Timeliness of IFF" in (reader.pages[i].extract_text() or "")]
review_page = [i for i in range(5, 30) if "Timeliness of Initiating Investigations of Reports of Maltreatment" in flat(reader.pages[i].extract_text())]
assert len(where) == 1 and len(review_page) >= 1, (where, review_page)
kinds, now = {}, None
LABEL = {"IFF Within Timeframe": "within", "Attempted IFF Within Timeframe": "attempted", "Late IFF/No or Attempted IFF": "late_or_none"}
with pdfplumber.open(path) as pdf:
    # rows of the table as ruled; the State column is the last cell
    for table in pdf.pages[where[0]].extract_tables():
        for row in table:
            cells = [flat(c) for c in row if flat(c)]
            if len(cells) < 2:
                continue
            head, last = cells[0], cells[-1]
            if head == "R1":
                assert last == "State", cells
            if head.startswith("CPS-"):
                now = head
                kinds[now] = {"total": int(last.replace(",", ""))}
            elif head in LABEL and now:
                count, pct = re.fullmatch(r"([\d,]+) \((\d+(?:\.\d)?)%\)", last).groups()
                count = int(count.replace(",", ""))
                assert abs(one_decimal(count, kinds[now]["total"]) - Decimal(pct)) <= Decimal("0.1"), (now, head)
                kinds[now][LABEL[head]] = [count, pct]
    cy = re.search(r"CY 2023 (\d+)%.*?\((\d+) of (\d+)\)", flat(pdf.pages[review_page[0]].extract_text()))
fed = {n: flat(reader.pages[n - 1].extract_text()).replace("\u2019", "'") for n in (13, 14, 16, 274, 275, 295)}
beyond = re.search(r"beyond the control of the agency in (\d+)%", fed[13]).group(1)
other = re.search(r"FAR intakes were completed within timeframes at ([\d.]+)%, Investigation intakes at ([\d.]+)% and Risk Only Intakes at ([\d.]+)%", fed[274]).groups()
incomplete = re.search(r"incomplete timely IFF's with Investigations of ([\d.]+)% and the lower rate of incomplete timely IFF's with Risk-Only intakes of ([\d.]+)%", fed[16]).groups()
# the words F12 quotes must stand on the pages it takes them from
for n, words in ((14, "the caseworker made multiple attempts in the first 24 hours, however, did not continue these attempts"),
                 (275, "Administrative data reports were updated to indicate if the child had been seen or not seen"),
                 (275, "administrative data from FamLink"),
                 (275, "without the extensions factored in, the data looked nearly identical. When extensions were included, the data looked very different which was deceiving to staff and leadership. This led staff and leadership to believe there were a higher percentage of timely "
                       "face-to-face visits with alleged victims happening than what was occurring"),
                 (275, "In December 2022, a policy memo was issued that eliminated IFF extensions for CW staff")):
    assert words in fed[n], (n, words)
for words in ("CW Management", "extensions or attempted IFFs as compliance as of", "per new memo on practice change"):
    assert words in fed[295], words
assert set(kinds) == {"CPS-FAR", "CPS-Investigation", "CPS-Risk Only"}, list(kinds)
add = {"total": sum(k["total"] for k in kinds.values())}
for part in ("within", "attempted", "late_or_none"):
    add[part] = sum(k[part][0] for k in kinds.values())
add["total_less_the_three_rows"] = add["total"] - add["within"] - add["attempted"] - add["late_or_none"]
R["T20_first_contact_calendar_2023_in_the_2025_federal_report"] = {
    **kinds, "three_types_added": add,
    "worked_out_percent_of_total": {
        "within": str(one_decimal(add["within"], add["total"])),
        "attempted": str(one_decimal(add["attempted"], add["total"])),
        "within_and_attempted": str(one_decimal(add["within"] + add["attempted"], add["total"])),
    },
    "case_review_calendar_2023": [int(cy.group(2)), int(cy.group(3)), cy.group(1)],
    "case_review_percent_of_delays_beyond_the_agencys_control": beyond,
    "within_timeframe_as_printed_on_pdf_page_274": dict(zip(("FAR", "Investigation", "Risk Only"), other)),
    "rate_of_incomplete_timely_iffs_as_printed_on_pdf_page_16": dict(zip(("Investigations", "Risk-Only"), incomplete)),
    "pages_in_the_report": len(reader.pages),
}

# ------------------------------------------------------------------ the saved files
RECEIPT = "RECEIPT-first-contact-reports.tsv"
names = sorted(n for n in os.listdir(REP) if n != RECEIPT)
blobs = {n: open(os.path.join(REP, n), "rb").read() for n in names}
receipt = open(os.path.join(REP, RECEIPT), "rb").read()
listed = {line.split("\t")[0]: line.split("\t") for line in receipt.decode("utf-8").splitlines()[1:]}
assert sorted(listed) == names, "the receipt and the folder list different files"
for n in names:
    assert listed[n][1] == hashlib.sha256(blobs[n]).hexdigest() and int(listed[n][2]) == len(blobs[n]), n
R["T21_first_contact_report_files"] = {
    "files": len(names), "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
    "bytes_and_sha256": {n: [len(blobs[n]), hashlib.sha256(blobs[n]).hexdigest()] for n in names},
}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(R, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
print("wrote", OUT)
