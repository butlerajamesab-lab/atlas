#!/usr/bin/env python3
"""Cut the water systems EPA runs directly that its file does not list as serving a state, but that are tied
to that state another way.

Run:  python3 -I extract_unlisted_region_systems_v1.py <STATE> <EPA region> <pinned_state_dir> <SDWA_latest_downloads.zip>
                 <SDWA_system_search_download.zip> <case_downloads.zip>

Added 2026-12-22 for key v0.5. extract_state_inputs_v1.py finds EPA-run systems by STATE_SERVED only. EPA leaves
that field blank on some systems, so they were missed. This script does not change the first cut. It writes, beside it:

  SDWA_PUB_WATER_SYSTEMS_<STATE>_UNLISTED.csv       systems under the region's primacy that the first cut does not hold and that
                                                    (a) carry a TRIBAL_CODE whose description in EPA's code list names the state, or
                                                    (b) have an ID beginning with the region and the state's ANSI number
  SDWA_GEOGRAPHIC_AREAS_, SDWA_VIOLATIONS_ENFORCEMENT_, SDWA_PN_VIOLATION_ASSOC_<STATE>_UNLISTED.csv   rows of those systems
  SDWA_SYSTEM_SEARCH_IDS_<STATE>_UNLISTED.csv       their EPA facility IDs
  CASE_FACILITIES_<STATE>_UNLISTED.csv              federal case rows whose REGISTRY_ID is one of theirs
  SDWA_REF_ANSI_AREAS_<STATE>.csv                   EPA's area list for the state (this is where its ANSI number is read)
  UNLISTED_EXTRACT_MANIFEST.json                    source sha256, rows read and kept, and how systems with an ID beginning
                                                    the same way list their state, over EPA's whole file

(b) is a pattern, not an EPA definition: EPA's dictionary says only that an ID is a two-letter state or region code and
seven digits. The key and the packet label it so. Nothing is changed inside a field. The script never reads the clock.
"""
import collections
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


def rows(zf, member):
    with zf.open(member) as raw:
        yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="strict", newline=""))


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
    state, region, d, sdwa_zip, search_zip, case_zip = sys.argv[1].upper(), *sys.argv[2:7]
    out = lambda stem: os.path.join(d, f"{stem}_{state}_UNLISTED.csv")
    first_cut = os.path.join(d, f"SDWA_PUB_WATER_SYSTEMS_{state}.csv")
    with open(first_cut, newline="", encoding="utf-8") as f:
        held = {r["PWSID"] for r in csv.DictReader(f)}
    man = {"state": state, "epa_region": region, "sources": {}, "extracts": [],
           "first_cut": {"file": os.path.basename(first_cut), "sha256": sha256_file(first_cut), "systems": len(held)}}
    for p in (sdwa_zip, search_zip, case_zip):
        with zipfile.ZipFile(p) as zf:
            man["sources"][os.path.basename(p)] = {"sha256": sha256_file(p), "bytes": os.path.getsize(p),
                                                   "members_dated": sorted({"%04d-%02d-%02d" % i.date_time[:3] for i in zf.infolist()})}
    with zipfile.ZipFile(sdwa_zip) as zf:
        ansi_out = os.path.join(d, f"SDWA_REF_ANSI_AREAS_{state}.csv")
        man["extracts"].append(cut(zf, "SDWA_REF_ANSI_AREAS.csv", ansi_out, lambda r, ix: r[ix["STATE_CODE"]] == state))
        with open(ansi_out, newline="", encoding="utf-8") as f:
            numbers = {r["ANSI_STATE_CODE"] for r in csv.DictReader(f)}
        assert len(numbers) == 1, numbers
        prefix = region + numbers.pop()
        names = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in rows(zf, "SDWA_REF_CODE_VALUES.csv") if r["VALUE_TYPE"] == "STATE_CODE"}
        state_name = names.get(state) or {"WA": "Washington"}[state]
        tribes = {r["VALUE_CODE"] for r in rows(zf, "SDWA_REF_CODE_VALUES.csv")
                  if r["VALUE_TYPE"] == "TRIBAL_CODE" and state_name.lower() in r["VALUE_DESCRIPTION"].lower()}
        coded, lists = set(), collections.defaultdict(set)
        for r in rows(zf, "SDWA_GEOGRAPHIC_AREAS.csv"):
            if r["TRIBAL_CODE"] in tribes:
                coded.add(r["PWSID"])
            if r["PWSID"].startswith(prefix) and r["STATE_SERVED"]:
                lists[r["STATE_SERVED"]].add(r["PWSID"])
        ids = set()

        def keep_system(r, ix):
            p = r[ix["PWSID"]]
            if r[ix["PRIMACY_AGENCY_CODE"]] == region and p not in held and (p in coded or p.startswith(prefix)):
                ids.add(p)
                return True
            return False

        man["extracts"].append(cut(zf, "SDWA_PUB_WATER_SYSTEMS.csv", out("SDWA_PUB_WATER_SYSTEMS"), keep_system))
        for stem in ("SDWA_GEOGRAPHIC_AREAS", "SDWA_VIOLATIONS_ENFORCEMENT", "SDWA_PN_VIOLATION_ASSOC"):
            man["extracts"].append(cut(zf, stem + ".csv", out(stem), lambda r, ix: r[ix["PWSID"]] in ids))
    man.update({"state_name_looked_for_in_tribe_descriptions": state_name, "tribe_codes_naming_the_state": sorted(tribes), "id_prefix": prefix,
                "systems_with_that_id_prefix_by_state_listed": {s: len(v) for s, v in sorted(lists.items())}, "systems_kept": len(ids)})
    with zipfile.ZipFile(search_zip) as zf:
        man["extracts"].append(cut(zf, "SDWA_SYSTEM_SEARCH.csv", out("SDWA_SYSTEM_SEARCH_IDS"), lambda r, ix: r[ix["PWSID"]] in ids,
                                   ["PWSID", "PWS_NAME", "REGISTRY_ID"]))
    with open(out("SDWA_SYSTEM_SEARCH_IDS"), newline="", encoding="utf-8") as f:
        registry = {r["REGISTRY_ID"] for r in csv.DictReader(f)} - {""}
    with zipfile.ZipFile(case_zip) as zf:
        man["extracts"].append(cut(zf, "CASE_FACILITIES.csv", out("CASE_FACILITIES"), lambda r, ix: r[ix["REGISTRY_ID"]] in registry))
    with open(os.path.join(d, "UNLISTED_EXTRACT_MANIFEST.json"), "w") as f:
        json.dump(man, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(man, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
