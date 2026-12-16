"""Extract the TSA Federal Air Marshal Service misconduct release to JSON.

Reads the original .xlsx (TSA FOIA release, published by ProPublica on
2016-02-24) and writes one JSON row per sheet row, with every cell as
written. Nothing is cleaned here: trailing spaces and letter case stay,
so the lane code (src/lanes/famsMisconduct.js) does any folding in the
open and the folding can be checked.

Only one conversion is made: the "Date Case Opened" cell is an Excel
date, written out as YYYY-MM-DD. If any date cell carries a time other
than midnight, or is not a date, the script stops.

Usage (run with -I, the file is untrusted input):
  python3 -I scripts/extract-fams-rows.py "<path to FAMS Misconduct Database.xlsx>" docs/lanes/tsa-fams-misconduct-2002-2012.rows.json

Needs openpyxl.
"""
import datetime
import hashlib
import json
import sys

import openpyxl

EXPECTED_SHA256 = "079a297ec1028f1d53bc4ffc562f2717a7c19df54bfe158aeb9a902fa806c265"
EXPECTED_HEADER = ("Record #", "Field Office ", "Allegation ", "Date Case Opened", "Year", "Final Disposition")


def main(source_path, out_path):
    with open(source_path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    if digest != EXPECTED_SHA256:
        sys.exit(f"source sha256 {digest} is not the pinned release {EXPECTED_SHA256}")
    workbook = openpyxl.load_workbook(source_path, read_only=True)
    if workbook.sheetnames != ["FAMS Misconduct Data"]:
        sys.exit(f"unexpected sheets {workbook.sheetnames}")
    rows = []
    for number, cells in enumerate(workbook.worksheets[0].iter_rows(values_only=True), start=1):
        if number == 1:
            if tuple(cells) != EXPECTED_HEADER:
                sys.exit(f"unexpected header {cells}")
            continue
        if not any(cell not in (None, "") for cell in cells):
            continue
        record_number, office, allegation, opened, year, disposition = cells
        if opened is not None:
            if not isinstance(opened, datetime.datetime) or opened.time() != datetime.time(0, 0):
                sys.exit(f"sheet row {number}: date cell {opened!r} is not a plain date")
            opened = opened.date().isoformat()
        rows.append({
            "sheet_row": number,
            "record_number": None if record_number is None else str(record_number),
            "field_office": office,
            "allegation": allegation,
            "date_case_opened": opened,
            "year": year,
            "final_disposition": disposition,
        })
    document = {
        "source": {
            "file": "FAMS Misconduct Database.xlsx",
            "sha256": digest,
            "sheet": "FAMS Misconduct Data",
            "issued_by": "Transportation Security Administration (FOIA release)",
            "published_by": "ProPublica, 2016-02-24",
            "header_as_written": list(EXPECTED_HEADER),
        },
        "row_count": len(rows),
        "rows": rows,
    }
    with open(out_path, "w", encoding="utf-8") as handle:
        # One row per line, so a change to any row shows as one changed line.
        head = {key: value for key, value in document.items() if key != "rows"}
        handle.write(json.dumps(head, ensure_ascii=False)[:-1] + ', "rows": [\n')
        handle.write(",\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows))
        handle.write("\n]}\n")
    print(f"{len(rows)} rows written to {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
