#!/usr/bin/env python3
"""Cut one state's permit inspections, formal enforcement actions and water system site visits.

Run:  python3 -I extract_oversight_inputs_v1.py <STATE> <npdes_downloads.zip> <SDWA_latest_downloads.zip> <pinned_state_dir>

Reads the same two EPA zips the first cut read, and writes beside it:
  NPDES_INSPECTIONS_<ST>.csv                  rows whose NPDES_ID begins with the state code
  NPDES_FORMAL_ENFORCEMENT_ACTIONS_<ST>.csv   rows whose NPDES_ID begins with the state code
  SDWA_SITE_VISITS_<ST>.csv                   rows for every water system already pinned for the state
                                              (the first cut and the systems EPA does not list as serving it)
  OVERSIGHT_EXTRACT_MANIFEST.json

Two columns of the site visit file are left out and the manifest says so: VISIT_COMMENTS (inspectors' free text,
which names private people and describes specific wells) and SECURITY_EVAL_CODE. Alexander decided on 2026-12-22
that the comments stay out, so they are never pinned. No other field is changed. Every field is quoted, with
"\\n" line ends. The script never reads the clock.
"""
import csv
import hashlib
import io
import json
import os
import sys
import zipfile

csv.field_size_limit(1 << 30)
LEFT_OUT = ("VISIT_COMMENTS", "SECURITY_EVAL_CODE")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def cut(zf, member, out_path, key_column, wanted, left_out=()):
    read = kept = 0
    with zf.open(member) as raw, open(out_path, "w", newline="", encoding="utf-8") as out:
        rdr = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="strict", newline=""))
        wtr = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
        header = next(rdr)
        missing = [c for c in left_out if c not in header]
        if missing:
            raise SystemExit(f"{member}: column(s) to leave out not found: {missing}")
        keep = [i for i, name in enumerate(header) if name not in left_out]
        key = header.index(key_column)
        wtr.writerow([header[i] for i in keep])
        for row in rdr:
            read += 1
            if len(row) != len(header):
                raise SystemExit(f"{member}: row {read} has {len(row)} fields, header has {len(header)}")
            if wanted(row[key]):
                wtr.writerow([row[i] for i in keep])
                kept += 1
    return {"member": member, "member_bytes_in_zip_listing": zf.getinfo(member).file_size, "rows_read": read,
            "rows_kept": kept, "columns_left_out": list(left_out), "extract": os.path.basename(out_path),
            "extract_bytes": os.path.getsize(out_path), "extract_sha256": sha256_file(out_path)}


def main():
    state, npdes_zip, sdwa_zip, out_dir = sys.argv[1:5]
    state = state.upper()
    assert len(state) == 2 and state.isalpha()
    systems = set()
    for name in (f"SDWA_PUB_WATER_SYSTEMS_{state}.csv", f"SDWA_PUB_WATER_SYSTEMS_{state}_UNLISTED.csv"):
        path = os.path.join(out_dir, name)
        if os.path.exists(path):
            with open(path, newline="", encoding="utf-8") as f:
                systems.update(r["PWSID"] for r in csv.DictReader(f))
    if not systems:
        raise SystemExit("run the first cut before this one: no pinned water systems found")
    manifest = {"state": state, "sources": {}, "extracts": [], "water_systems_looked_for": len(systems)}
    for zip_path, name in ((npdes_zip, "npdes_downloads.zip"), (sdwa_zip, "SDWA_latest_downloads.zip")):
        with zipfile.ZipFile(zip_path) as zf:
            manifest["sources"][name] = {
                "sha256": sha256_file(zip_path), "bytes": os.path.getsize(zip_path),
                "members_dated": sorted({"%04d-%02d-%02d" % i.date_time[:3] for i in zf.infolist()})}
            if name == "npdes_downloads.zip":
                for member in ("NPDES_INSPECTIONS.csv", "NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv"):
                    manifest["extracts"].append(cut(zf, member, os.path.join(out_dir, f"{member[:-4]}_{state}.csv"),
                                                    "NPDES_ID", lambda v: v.startswith(state)))
            else:
                manifest["extracts"].append(cut(zf, "SDWA_SITE_VISITS.csv",
                                                os.path.join(out_dir, f"SDWA_SITE_VISITS_{state}.csv"),
                                                "PWSID", systems.__contains__, LEFT_OUT))
    with open(os.path.join(out_dir, "OVERSIGHT_EXTRACT_MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
