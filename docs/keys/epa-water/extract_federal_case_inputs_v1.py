#!/usr/bin/env python3
"""Cut the federal enforcement cases tied to one state's water systems out of EPA's dated ECHO files.

Run:  python3 -I extract_federal_case_inputs_v1.py <STATE> <pinned_state_dir> <case_downloads.zip> <SDWA_system_search_download.zip>

Added 2026-12-22 for key v0.4. Reads SDWA_PUB_WATER_SYSTEMS_<STATE>.csv from <pinned_state_dir> (which systems)
and writes beside it, from EPA's two zips:

  SDWA_SYSTEM_SEARCH_IDS_<STATE>.csv  PWSID, PWS_NAME, REGISTRY_ID for those systems (three columns of EPA's
                                      SDWA_SYSTEM_SEARCH.csv; the other columns are not kept)
  CASE_FACILITIES_<STATE>.csv         rows whose REGISTRY_ID (EPA's facility ID) is one of theirs
  CASE_ENFORCEMENTS_<STATE>.csv       the cases those rows name, whole rows
  CASE_MILESTONES_<STATE>.csv         the milestone rows of those cases
  CASE_ENFORCEMENT_TYPE_<STATE>.csv   the enforcement type rows of those cases
  CASE_EXTRACT_MANIFEST.json          source sha256 and member dates, rows read and kept, sha256 of each cut

The join is EPA's facility ID only, never a name. Rows are written with every field quoted and "\\n" line ends;
nothing is changed inside a field. The script never reads the clock.
"""
import csv
import hashlib
import io
import json
import os
import sys
import zipfile

csv.field_size_limit(1 << 30)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def cut(zf, member, out_path, keep, columns=None):
    read = kept = 0
    with zf.open(member) as raw, open(out_path, "w", newline="", encoding="utf-8") as out:
        rdr = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="strict", newline=""))
        wtr = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
        header = next(rdr)
        ix = {name: i for i, name in enumerate(header)}
        cols = [ix[c] for c in (columns or header)]
        wtr.writerow([header[i] for i in cols])
        for row in rdr:
            read += 1
            if keep(row, ix):
                wtr.writerow([row[i] for i in cols])
                kept += 1
    return {"member": member, "columns_kept": columns or "all", "member_bytes_in_zip_listing": zf.getinfo(member).file_size,
            "rows_read": read, "rows_kept": kept, "extract": os.path.basename(out_path),
            "extract_bytes": os.path.getsize(out_path), "extract_sha256": sha256_file(out_path)}


def main():
    state, d, case_zip, search_zip = sys.argv[1].upper(), sys.argv[2], sys.argv[3], sys.argv[4]
    out = lambda stem: os.path.join(d, f"{stem}_{state}.csv")
    systems_file = os.path.join(d, f"SDWA_PUB_WATER_SYSTEMS_{state}.csv")
    with open(systems_file, newline="", encoding="utf-8") as f:
        systems = {r["PWSID"] for r in csv.DictReader(f)}
    man = {"state": state, "systems_from": {"file": os.path.basename(systems_file), "sha256": sha256_file(systems_file), "systems": len(systems)},
           "sources": {}, "extracts": []}
    for p in (case_zip, search_zip):
        with zipfile.ZipFile(p) as zf:
            man["sources"][os.path.basename(p)] = {"sha256": sha256_file(p), "bytes": os.path.getsize(p),
                                                   "members_dated": sorted({"%04d-%02d-%02d" % i.date_time[:3] for i in zf.infolist()})}
    with zipfile.ZipFile(search_zip) as zf:
        man["extracts"].append(cut(zf, "SDWA_SYSTEM_SEARCH.csv", out("SDWA_SYSTEM_SEARCH_IDS"),
                                   lambda r, ix: r[ix["PWSID"]] in systems, ["PWSID", "PWS_NAME", "REGISTRY_ID"]))
    with open(out("SDWA_SYSTEM_SEARCH_IDS"), newline="", encoding="utf-8") as f:
        registry = {r["REGISTRY_ID"] for r in csv.DictReader(f)} - {""}
    man["distinct_registry_ids"] = len(registry)
    cases = set()

    def keep_facility(r, ix):
        if r[ix["REGISTRY_ID"]] in registry:
            cases.add(r[ix["ACTIVITY_ID"]])
            return True
        return False

    with zipfile.ZipFile(case_zip) as zf:
        man["extracts"].append(cut(zf, "CASE_FACILITIES.csv", out("CASE_FACILITIES"), keep_facility))
        for stem in ("CASE_ENFORCEMENTS", "CASE_MILESTONES", "CASE_ENFORCEMENT_TYPE"):
            man["extracts"].append(cut(zf, stem + ".csv", out(stem), lambda r, ix: r[ix["ACTIVITY_ID"]] in cases))
    man["cases_kept"] = len(cases)
    with open(os.path.join(d, "CASE_EXTRACT_MANIFEST.json"), "w") as f:
        json.dump(man, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(man, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
