#!/usr/bin/env python3
"""Independent recount for WA mental health key v0.2 and the pharmacy lane key v0.1.

Written BEFORE any v2 builder code. Reads the official files directly; shares no
code with the builder. Usage:
  python3 -I key_recount_v2.py <v1_inputs_dir> <v2raw_dir> <out.json>
"""
import csv, json, sys, collections

V1, RAW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
out = {}

# ---- IPF quality: measures already held (v1 input file) ----
ipf = list(csv.DictReader(open(f"{RAW}/../raw/pdc/ipf_quality_by_facility__q9vs-r7wp__2026-10-19.csv", encoding="utf-8-sig")))
wa = [r for r in ipf if r["State"] == "WA"]
MEAS = ["SMD %", "SUB-2 %", "SUB-3 %", "TOB-3 %", "TR-1 %", "FAPH-7 %", "FAPH-30 %", "MedCont %", "IMM-2 %"]
def num(v):
    try:
        float(v); return True
    except Exception:
        return False
out["N01_wa_ipf_rows"] = len(wa)
out["N02_measure_rows_with_value"] = {m: sum(1 for r in wa if num(r[m])) for m in MEAS}
st = [r for r in csv.DictReader(open(f"{RAW}/../raw/pdc/ipf_quality_by_state__dc76-gh7x__2026-10-19.csv", encoding="utf-8-sig")) if r["State"] == "WA"][0]
hv = [r for r in wa if r["Facility ID"] == "500064"][0]
es = [r for r in wa if r["Facility ID"] == "504004"][0]
out["N03_hours"] = {
    "wa_state_restraint_hours": st["S HBIPS-2 Overall Num"],
    "wa_state_seclusion_hours": st["S HBIPS-3 Overall Num"],
    "sum_wa_facility_restraint_hours": f'{sum(float(r["HBIPS-2 Overall Num"] or 0) for r in wa):.2f}',
    "sum_wa_facility_seclusion_hours": f'{sum(float(r["HBIPS-3 Overall Num"] or 0) for r in wa):.2f}',
    "500064_restraint_hours": hv["HBIPS-2 Overall Num"],
    "500064_seclusion_hours": hv["HBIPS-3 Overall Num"],
    "504004_seclusion_hours": es["HBIPS-3 Overall Num"],
}

# ---- T21 WA CCN (POS Q3 2026, v1 input) ----
pos = list(csv.DictReader(open(f"{V1}/cms/pos_qies_hospital_and_other_Q3_2026.csv", encoding="latin-1")))
waps = [r for r in pos if r["STATE_CD"] == "WA" and r["PRVDR_CTGRY_CD"] == "01" and r["PRVDR_CTGRY_SBTYP_CD"] == "04"
        and r["PGM_TRMNTN_CD"] == "00" and r["ACRDTN_TYPE_CD"] in ("1", "2", "3", "7", "9")]
stale = sorted((r["PRVDR_NUM"], r["ACRDTN_EXPRTN_DT"]) for r in waps if r["ACRDTN_EXPRTN_DT"] and r["ACRDTN_EXPRTN_DT"] < "20261001")
out["N04_wa_t21_ccn"] = stale

# ---- HCRIS helpers ----
def hcris(prefix, ccns, lines):
    rpt = {}
    for row in csv.reader(open(f"{prefix}_rpt.csv", encoding="latin-1")):
        if row[2] in ccns:
            rpt[row[0]] = {"ccn": row[2], "status": row[4], "fy_bgn": row[5], "fy_end": row[6]}
    vals = collections.defaultdict(dict)
    for row in csv.reader(open(f"{prefix}_nmrc.csv", encoding="latin-1")):
        if row[0] in rpt and row[1] == "A000000" and row[2] in lines and row[3] == "00700":
            vals[row[0]][row[2]] = row[4]
    return rpt, vals

# hospital FY2024, WA psych CCNs
psy = sorted(r["PRVDR_NUM"] for r in pos if r["STATE_CD"] == "WA" and r["PRVDR_CTGRY_CD"] == "01" and r["PRVDR_CTGRY_SBTYP_CD"] == "04")
rpt, vals = hcris(f"{RAW}/hcris/HOSP10_2024", set(psy), {"01500", "07300"})
out["N05_hosp_reports"] = sorted((v["ccn"], v["fy_bgn"], v["fy_end"], v["status"], vals[k].get("01500"), vals[k].get("07300")) for k, v in rpt.items())
out["N05_hosp_ccns_with_report"] = len({v["ccn"] for v in rpt.values()})
out["N05_hosp_ccns_without_report"] = sorted(set(psy) - {v["ccn"] for v in rpt.values()})

# ---- Pharmacy lane, elder side ----
prov = [r for r in csv.DictReader(open(f"{RAW}/nh/NH_ProviderInfo_Nov2026.csv", encoding="utf-8-sig"))]
wah = {r["CMS Certification Number (CCN)"] for r in prov if r["State"] == "WA"}
out["P01_wa_homes"] = len(wah)
TAGS = ("0605", "0756", "0757", "0758")
cit = [r for r in csv.DictReader(open(f"{RAW}/nh/NH_HealthCitations_Nov2026.csv", encoding="utf-8-sig")) if r["Deficiency Tag Number"] in TAGS]
def summary(rows):
    return {
        "citations": len(rows),
        "homes": len({r["CMS Certification Number (CCN)"] for r in rows}),
        "by_tag": {t: [sum(1 for r in rows if r["Deficiency Tag Number"] == t),
                       len({r["CMS Certification Number (CCN)"] for r in rows if r["Deficiency Tag Number"] == t})] for t in TAGS},
        "by_tag_year": {f'{t}:{y}': n for (t, y), n in sorted(collections.Counter((r["Deficiency Tag Number"], r["Survey Date"][:4]) for r in rows).items())},
        "harm_or_worse_G_to_L": sum(1 for r in rows if r["Scope Severity Code"] in tuple("GHIJKL")),
    }
out["P02_wa"] = summary([r for r in cit if r["State"] == "WA"])
out["P03_national"] = summary(cit)
out["P02_wa_not_in_provider_file"] = sorted({r["CMS Certification Number (CCN)"] for r in cit if r["State"] == "WA"} - wah)
srpt, svals = hcris(f"{RAW}/snf/SNF10_2024", wah, {"01100", "04900"})
out["P04_snf_reports"] = len(srpt)
out["P04_snf_ccns_with_report"] = len({v["ccn"] for v in srpt.values()})
l11 = [float(svals[k]["01100"]) for k in srpt if "01100" in svals[k]]
l49 = [float(svals[k]["04900"]) for k in srpt if "04900" in svals[k]]
out["P04_snf_line11_reports_with_value"] = len(l11)
out["P04_snf_line11_sum"] = round(sum(l11), 2)
out["P04_snf_line49_reports_with_value"] = len(l49)
out["P04_snf_line49_sum"] = round(sum(l49), 2)

json.dump(out, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True)[:6000])
