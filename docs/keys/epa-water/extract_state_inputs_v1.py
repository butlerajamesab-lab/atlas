#!/usr/bin/env python3
"""Cut one state's rows out of EPA's dated ECHO bulk files, so they can be pinned.

Run:  python3 -I extract_state_inputs_v1.py <STATE> <npdes_downloads.zip> <SDWA_latest_downloads.zip> <out_dir>

Sources (EPA ECHO data downloads, https://echo.epa.gov/tools/data-downloads):
  npdes_downloads.zip        ICIS-NPDES (water discharge permits)
  SDWA_latest_downloads.zip  SDWIS (public drinking water systems)

What is kept:
  ICIS_PERMITS.csv              rows whose EXTERNAL_PERMIT_NMBR begins with the state code
  ICIS_FACILITIES.csv           rows whose NPDES_ID begins with the state code
  SDWA_PUB_WATER_SYSTEMS.csv    rows whose PRIMACY_AGENCY_CODE is the state, or whose PWSID begins with
                                the state code, or whose PWSID is listed with STATE_SERVED = the state
                                in SDWA_GEOGRAPHIC_AREAS.csv (this is how EPA-overseen systems in the
                                state are found; STATE_CODE is a mailing address and is never used)
  SDWA_VIOLATIONS_ENFORCEMENT.csv, SDWA_SERVICE_AREAS.csv, SDWA_GEOGRAPHIC_AREAS.csv,
  SDWA_PN_VIOLATION_ASSOC.csv   rows for those water systems
  SDWA_REF_CODE_VALUES.csv      whole file (EPA's code list)

Rows are written with every field quoted and "\n" line ends. Nothing is changed inside a field.
A manifest (EXTRACT_MANIFEST.json) records the source zips' sha256, each member's size as listed in the
zip, rows read, rows kept and the sha256 of each extract. The script never reads the clock.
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


def cut(zf, member, out_path, keep):
    """Copy the header and every row for which keep(row_dict_by_index, header_index) is true."""
    read = kept = 0
    with zf.open(member) as raw, open(out_path, "w", newline="", encoding="utf-8") as out:
        rdr = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="strict", newline=""))
        wtr = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
        header = next(rdr)
        ix = {name: i for i, name in enumerate(header)}
        wtr.writerow(header)
        for row in rdr:
            read += 1
            if keep(row, ix):
                wtr.writerow(row)
                kept += 1
    return {"member": member, "member_bytes_in_zip_listing": zf.getinfo(member).file_size,
            "rows_read": read, "rows_kept": kept, "extract_bytes": os.path.getsize(out_path),
            "extract_sha256": sha256_file(out_path)}


def main():
    state, npdes_zip, sdwa_zip, out_dir = sys.argv[1:5]
    state = state.upper()
    assert len(state) == 2 and state.isalpha()
    os.makedirs(out_dir, exist_ok=True)
    manifest = {"state": state, "sources": {}, "extracts": []}

    with zipfile.ZipFile(npdes_zip) as zf:
        manifest["sources"]["npdes_downloads.zip"] = {
            "sha256": sha256_file(npdes_zip), "bytes": os.path.getsize(npdes_zip),
            "members_dated": sorted({"%04d-%02d-%02d" % i.date_time[:3] for i in zf.infolist()})}
        manifest["extracts"].append(cut(zf, "ICIS_PERMITS.csv", os.path.join(out_dir, f"ICIS_PERMITS_{state}.csv"),
                                        lambda r, ix: r[ix["EXTERNAL_PERMIT_NMBR"]].startswith(state)))
        manifest["extracts"].append(cut(zf, "ICIS_FACILITIES.csv", os.path.join(out_dir, f"ICIS_FACILITIES_{state}.csv"),
                                        lambda r, ix: r[ix["NPDES_ID"]].startswith(state)))

    with zipfile.ZipFile(sdwa_zip) as zf:
        manifest["sources"]["SDWA_latest_downloads.zip"] = {
            "sha256": sha256_file(sdwa_zip), "bytes": os.path.getsize(sdwa_zip),
            "members_dated": sorted({"%04d-%02d-%02d" % i.date_time[:3] for i in zf.infolist()})}
        # pass 1: water systems EPA lists as serving the state
        served = set()
        with zf.open("SDWA_GEOGRAPHIC_AREAS.csv") as raw:
            rdr = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            h = next(rdr)
            p, s = h.index("PWSID"), h.index("STATE_SERVED")
            for row in rdr:
                if row[s] == state:
                    served.add(row[p])
        ids = set()

        def keep_system(r, ix):
            if r[ix["PRIMACY_AGENCY_CODE"]] == state or r[ix["PWSID"]].startswith(state) or r[ix["PWSID"]] in served:
                ids.add(r[ix["PWSID"]])
                return True
            return False

        manifest["extracts"].append(cut(zf, "SDWA_PUB_WATER_SYSTEMS.csv",
                                        os.path.join(out_dir, f"SDWA_PUB_WATER_SYSTEMS_{state}.csv"), keep_system))
        for member in ("SDWA_VIOLATIONS_ENFORCEMENT.csv", "SDWA_SERVICE_AREAS.csv", "SDWA_GEOGRAPHIC_AREAS.csv",
                       "SDWA_PN_VIOLATION_ASSOC.csv"):
            manifest["extracts"].append(cut(zf, member, os.path.join(out_dir, member[:-4] + f"_{state}.csv"),
                                            lambda r, ix: r[ix["PWSID"]] in ids))
        manifest["extracts"].append(cut(zf, "SDWA_REF_CODE_VALUES.csv", os.path.join(out_dir, "SDWA_REF_CODE_VALUES.csv"),
                                        lambda r, ix: True))
        manifest["water_systems_kept"] = len(ids)

    with open(os.path.join(out_dir, "EXTRACT_MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
