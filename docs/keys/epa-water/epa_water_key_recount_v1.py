#!/usr/bin/env python3
"""Independent recount for the EPA water answer key (one state), from the pinned extracts.

Run:  python3 -I epa_water_key_recount_v1.py <STATE> <pinned_state_dir> <permits_as_of YYYY-MM-DD> <out.json>

Reads only the files extract_state_inputs_v1.py wrote. Shares no code with any builder.
Never reads the clock: the permit as-of date is an argument (the date of EPA's ICIS-NPDES file).

Counting rules (each is a trap in the key if broken):
  * A permit's current version is VERSION_NMBR 0 (EPA's ICIS-NPDES download summary).
  * An individual permit is PERMIT_TYPE_CODE NPD. General-permit coverage (GPC) is not counted with it.
  * A drinking water violation is one distinct (PWSID, VIOLATION_ID). The file repeats a violation once per
    linked enforcement action, and holds enforcement-only rows with no VIOLATION_ID: neither is a violation.
  * A state's water systems are those with PRIMACY_AGENCY_CODE = the state. STATE_CODE is a mailing address.
  * Systems under EPA regional primacy (PRIMACY_TYPE Tribal) and permits at tribal facility type (TRB) are
    listed by ID and name as EPA's file prints them, like every other system and permit (Alexander,
    2026-12-21 08:59 UTC: only the Recognition cards wait for council approval; the rest is public).
    From key v0.3 the Region 10 systems that carry Unaddressed or Addressed health-based violations are
    named with them, the same way the state systems are (Alexander's card answer, 2026-12-21 11:49 UTC).

Added 2026-12-21 for key v0.2, nothing removed or changed: P05_continued_tribal_facility_permits,
D09_regional_by_owner_type, D09_regional_systems_listed, D09_regional_systems_listed_sha256.
Added for key v0.3, nothing removed or changed: D09_regional_unaddressed_health_based_active,
D09_regional_addressed_health_based_active (each with by_system), and D10 code meanings for every
rule and violation code those two groups use.
Added for key v0.4 (2026-12-22), nothing removed or changed: D11_federal_orders, from EPA's separate federal
case file (extract_federal_case_inputs_v1.py). It joins on EPA's facility ID only, never on a name.
Added for key v0.5 (2026-12-22), nothing removed or changed: D12_not_listed_as_serving_the_state, the systems EPA
runs directly whose rows do not list the state served (extract_unlisted_region_systems_v1.py). They are counted
on their own and never added into D09.
Added for key v0.6 (2026-12-22), nothing removed or changed: P11_inspections, P12_formal_actions and D13_sanitary_surveys,
from extract_oversight_inputs_v1.py. A visit's date is ACTUAL_END_DATE; visits whose type ends "(IU)" are left out and the
count with them is given beside it. An enforcement action is one ACTIVITY_ID. A survey is a site visit with reason SNSV. The
survey windows end on 2026-06-30: EPA's quarter is a FISCAL year and quarter, so 2026Q3 is April to June 2026.
"""
import collections
import csv
import datetime
import hashlib
import json
import os
import sys

csv.field_size_limit(1 << 30)
STATE, DIR, AS_OF, OUT = sys.argv[1].upper(), sys.argv[2], sys.argv[3], sys.argv[4]
as_of = datetime.date.fromisoformat(AS_OF)


def path(name):
    return os.path.join(DIR, name)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read(name):
    with open(path(name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def mdy(s):
    return datetime.datetime.strptime(s, "%m/%d/%Y").date()


def whole_years(later, earlier):
    return later.year - earlier.year - ((later.month, later.day) < (earlier.month, earlier.day))


def counter(it):
    return dict(sorted(collections.Counter(it).items()))


V, inputs = {}, {}
files = [f"ICIS_PERMITS_{STATE}.csv", f"ICIS_FACILITIES_{STATE}.csv", f"SDWA_PUB_WATER_SYSTEMS_{STATE}.csv",
         f"SDWA_VIOLATIONS_ENFORCEMENT_{STATE}.csv", f"SDWA_SERVICE_AREAS_{STATE}.csv",
         f"SDWA_GEOGRAPHIC_AREAS_{STATE}.csv", f"SDWA_PN_VIOLATION_ASSOC_{STATE}.csv", "SDWA_REF_CODE_VALUES.csv"]
CASE_FILES = [f"{n}_{STATE}.csv" for n in ("SDWA_SYSTEM_SEARCH_IDS", "CASE_FACILITIES", "CASE_ENFORCEMENTS", "CASE_MILESTONES", "CASE_ENFORCEMENT_TYPE")]
UNLISTED_FILES = [f"{n}_{STATE}_UNLISTED.csv" for n in ("SDWA_PUB_WATER_SYSTEMS", "SDWA_GEOGRAPHIC_AREAS", "SDWA_VIOLATIONS_ENFORCEMENT", "SDWA_PN_VIOLATION_ASSOC",
                                                     "SDWA_SYSTEM_SEARCH_IDS", "CASE_FACILITIES")] + [f"SDWA_REF_ANSI_AREAS_{STATE}.csv", "UNLISTED_EXTRACT_MANIFEST.json"]
OVERSIGHT_FILES = [f"{n}_{STATE}.csv" for n in ("NPDES_INSPECTIONS", "NPDES_FORMAL_ENFORCEMENT_ACTIONS", "SDWA_SITE_VISITS")]
files += CASE_FILES + UNLISTED_FILES + OVERSIGHT_FILES
for n in files:
    inputs[n] = {"bytes": os.path.getsize(path(n)), "sha256": sha(path(n))}

# ---------------------------------------------------------------- permits
P = read(files[0])
F = {r["NPDES_ID"]: r for r in read(files[1])}
cur = [r for r in P if r["VERSION_NMBR"] == "0"]
numbers = {r["EXTERNAL_PERMIT_NMBR"] for r in P}
V["P01_rows"] = len(P)
V["P01_permit_numbers"] = len(numbers)
V["P01_current_version_rows"] = len(cur)
V["P01_one_current_version_per_number"] = len(cur) == len(numbers) == len({r["EXTERNAL_PERMIT_NMBR"] for r in cur})
V["P01_current_by_type"] = counter(r["PERMIT_TYPE_CODE"] for r in cur)

npd = [r for r in cur if r["PERMIT_TYPE_CODE"] == "NPD"]
V["P02_individual_permits"] = len(npd)
V["P02_by_status"] = counter(r["PERMIT_STATUS_CODE"] for r in npd)
V["P02_majors_by_status"] = counter(r["PERMIT_STATUS_CODE"] for r in npd if r["MAJOR_MINOR_STATUS_FLAG"] == "M")
adc = [r for r in npd if r["PERMIT_STATUS_CODE"] == "ADC"]
eff = [r for r in npd if r["PERMIT_STATUS_CODE"] == "EFF"]
V["P03_in_force"] = len(adc) + len(eff)
V["P03_continued"] = len(adc)
V["P03_continued_share_pct_1dp"] = round(1000 * len(adc) / (len(adc) + len(eff))) / 10
V["P03_continued_without_end_date"] = sum(1 for r in adc if not r["EXPIRATION_DATE"])


def bucket(r):
    y = whole_years(as_of, mdy(r["EXPIRATION_DATE"]))
    return "under_1" if y < 1 else "1_to_2" if y < 2 else "2_to_5" if y < 5 else "5_to_10" if y < 10 else "over_10"


V["P04_continued_by_years_past_end"] = counter(bucket(r) for r in adc)
V["P04_continued_majors_by_years_past_end"] = counter(bucket(r) for r in adc if r["MAJOR_MINOR_STATUS_FLAG"] == "M")
V["P04_continued_5_years_or_more"] = sum(1 for r in adc if bucket(r) in ("5_to_10", "over_10"))
V["P04_continued_majors_5_years_or_more"] = sum(1 for r in adc if bucket(r) in ("5_to_10", "over_10") and r["MAJOR_MINOR_STATUS_FLAG"] == "M")
V["P05_continued_by_issuer_code"] = counter(r["AGENCY_TYPE_CODE"] for r in adc)
V["P05_continued_by_facility_type_indicator"] = counter(r["FACILITY_TYPE_INDICATOR"] for r in adc)
V["P05_continued_by_facility_type_code"] = counter(F[r["EXTERNAL_PERMIT_NMBR"]]["FACILITY_TYPE_CODE"] for r in adc)
V["P05_continued_tribal_facility_type"] = sum(1 for r in adc if F[r["EXTERNAL_PERMIT_NMBR"]]["FACILITY_TYPE_CODE"] == "TRB")
V["P05_continued_tribal_by_issuer_code"] = counter(r["AGENCY_TYPE_CODE"] for r in adc if F[r["EXTERNAL_PERMIT_NMBR"]]["FACILITY_TYPE_CODE"] == "TRB")
V["P05_continued_tribal_facility_permits"] = sorted(
    ({"permit": r["EXTERNAL_PERMIT_NMBR"], "permit_name": r["PERMIT_NAME"], "end_date": mdy(r["EXPIRATION_DATE"]).isoformat(),
      "major": r["MAJOR_MINOR_STATUS_FLAG"] == "M", "issuer_code": r["AGENCY_TYPE_CODE"]}
     for r in adc if F[r["EXTERNAL_PERMIT_NMBR"]]["FACILITY_TYPE_CODE"] == "TRB"), key=lambda x: x["permit"])
oldest = sorted(adc, key=lambda r: (mdy(r["EXPIRATION_DATE"]), r["EXTERNAL_PERMIT_NMBR"]))
V["P06_oldest_continued"] = [{"permit": r["EXTERNAL_PERMIT_NMBR"], "end_date": mdy(r["EXPIRATION_DATE"]).isoformat(),
                              "major": r["MAJOR_MINOR_STATUS_FLAG"] == "M", "issuer_code": r["AGENCY_TYPE_CODE"],
                              "facility_type_indicator": r["FACILITY_TYPE_INDICATOR"],
                              "facility_type_code": F[r["EXTERNAL_PERMIT_NMBR"]]["FACILITY_TYPE_CODE"],
                              "permit_name": r["PERMIT_NAME"]} for r in oldest[:6]]
# EPA's backlog definition: not reissued by 180 days after the expiration date
late = [r for r in adc if (as_of - mdy(r["EXPIRATION_DATE"])).days > 180]
V["P07_continued_more_than_180_days"] = len(late)
V["P07_in_force_by_issuer_code"] = counter(r["AGENCY_TYPE_CODE"] for r in adc + eff)
V["P07_continued_more_than_180_days_by_issuer_code"] = counter(r["AGENCY_TYPE_CODE"] for r in late)
V["P08_effective_with_end_date_before_as_of"] = sum(1 for r in eff if r["EXPIRATION_DATE"] and mdy(r["EXPIRATION_DATE"]) < as_of)
terms = [(mdy(r["EXPIRATION_DATE"]) - mdy(r["EFFECTIVE_DATE"])).days for r in npd if r["EXPIRATION_DATE"] and r["EFFECTIVE_DATE"]]
V["P08_individual_with_both_dates"] = len(terms)
V["P08_individual_term_longer_than_5_years"] = sum(1 for t in terms if t > 1827)
V["P09_individual_with_facility_row"] = sum(1 for r in npd if r["EXTERNAL_PERMIT_NMBR"] in F)
V["P09_individual_with_registry_id"] = sum(1 for r in npd if F.get(r["EXTERNAL_PERMIT_NMBR"], {}).get("FACILITY_UIN"))
V["P09_individual_facility_state"] = counter(F[r["EXTERNAL_PERMIT_NMBR"]]["STATE_CODE"] for r in npd)
V["P09_all_types_facility_state"] = counter(F[r["EXTERNAL_PERMIT_NMBR"]]["STATE_CODE"] for r in cur if r["EXTERNAL_PERMIT_NMBR"] in F)
V["P09_current_without_facility_row"] = sum(1 for r in cur if r["EXTERNAL_PERMIT_NMBR"] not in F)
V["P10_wrong_count_if_highest_version_taken"] = None
by_num = collections.defaultdict(list)
for r in P:
    by_num[r["EXTERNAL_PERMIT_NMBR"]].append(r)
top = [max(v, key=lambda x: int(x["VERSION_NMBR"])) for v in by_num.values()]
V["P10_wrong_count_if_highest_version_taken"] = sum(1 for r in top if r["PERMIT_TYPE_CODE"] == "NPD" and r["PERMIT_STATUS_CODE"] == "ADC")

# ---------------------------------------------------------------- drinking water
S = {r["PWSID"]: r for r in read(files[2])}
V["D01_systems"] = len(S)
V["D01_submission_quarter"] = counter(r["SUBMISSIONYEARQUARTER"] for r in S.values())
V["D01_by_primacy_code_and_type"] = counter(f'{r["PRIMACY_AGENCY_CODE"]}|{r["PRIMACY_TYPE"]}' for r in S.values())
st = {p for p, r in S.items() if r["PRIMACY_AGENCY_CODE"] == STATE}
st_active = {p for p in st if S[p]["PWS_ACTIVITY_CODE"] == "A"}
V["D02_state_primacy_systems"] = len(st)
V["D02_state_by_activity"] = counter(S[p]["PWS_ACTIVITY_CODE"] for p in st)
V["D02_state_active_by_type"] = counter(S[p]["PWS_TYPE_CODE"] for p in st_active)
V["D02_state_active_by_owner_type"] = counter(S[p]["OWNER_TYPE_CODE"] for p in st_active)
V["D02_state_active_population_estimates_summed"] = sum(int(S[p]["POPULATION_SERVED_COUNT"] or 0) for p in st_active)
V["D02_state_active_mailing_state_not_state"] = sum(1 for p in st_active if S[p]["STATE_CODE"] != STATE)
V["D02_state_owner_type_native_american"] = sum(1 for p in st if S[p]["OWNER_TYPE_CODE"] == "N")

rows = enf_only = 0
vio = {}
enf = collections.defaultdict(set)
with open(path(files[3]), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rows += 1
        if not r["VIOLATION_ID"]:
            enf_only += 1
            continue
        k = (r["PWSID"], r["VIOLATION_ID"])
        if k not in vio:
            vio[k] = r
        if r["ENFORCEMENT_ID"]:
            enf[k].add((r["ENFORCEMENT_DATE"], r["ENFORCEMENT_ACTION_TYPE_CODE"], r["ENF_ACTION_CATEGORY"]))
V["D03_file_rows"] = rows
V["D03_enforcement_only_rows"] = enf_only
V["D03_distinct_violations_all_kept_systems"] = len(vio)
W = {k: v for k, v in vio.items() if k[0] in st}
V["D04_state_violations"] = len(W)
V["D04_state_health_based"] = sum(1 for v in W.values() if v["IS_HEALTH_BASED_IND"] == "Y")
V["D04_state_by_health_and_status"] = counter(f'{v["IS_HEALTH_BASED_IND"]}|{v["VIOLATION_STATUS"]}' for v in W.values())
A = {k: v for k, v in W.items() if k[0] in st_active}
V["D04_state_active_systems_by_health_and_status"] = counter(f'{v["IS_HEALTH_BASED_IND"]}|{v["VIOLATION_STATUS"]}' for v in A.values())

PN = {(r["PWSID"], r["RELATED_VIOLATION_ID"]) for r in read(files[6])}
V["D08_pn_assoc_rows"] = len(read(files[6]))


def group(status, among=None):
    among = A if among is None else among
    hb = {k: v for k, v in among.items() if v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == status}
    systems = sorted({k[0] for k in hb})
    before = 0
    for k, v in hb.items():
        formal = [mdy(d) for d, _, cat in enf[k] if cat == "Formal"]
        if formal and max(formal) < mdy(v["COMPL_PER_BEGIN_DATE"]):
            before += 1
    return {
        "violations": len(hb), "systems": len(systems), "system_ids": systems,
        "population_estimates_summed": sum(int(S[p]["POPULATION_SERVED_COUNT"] or 0) for p in systems),
        "systems_by_type": counter(S[p]["PWS_TYPE_CODE"] for p in systems),
        "systems_by_owner_type": counter(S[p]["OWNER_TYPE_CODE"] for p in systems),
        "by_rule_code": counter(v["RULE_CODE"] for v in hb.values()),
        "by_violation_code": counter(v["VIOLATION_CODE"] for v in hb.values()),
        "by_public_notification_tier": counter(v["PUBLIC_NOTIFICATION_TIER"] for v in hb.values()),
        "by_period_begin_year": counter(v["COMPL_PER_BEGIN_DATE"][-4:] for v in hb.values()),
        "earliest_period_begin": min(mdy(v["COMPL_PER_BEGIN_DATE"]) for v in hb.values()).isoformat() if hb else None,
        "with_any_linked_enforcement": sum(1 for k in hb if enf[k]),
        "with_formal_enforcement": sum(1 for k in hb if any(c == "Formal" for _, _, c in enf[k])),
        "every_formal_action_dated_before_period_began": before,
        "with_linked_public_notice_violation": sum(1 for k in hb if k in PN),
    }


V["D05_unaddressed_health_based_active"] = group("Unaddressed")
V["D06_addressed_health_based_active"] = group("Addressed")
V["D06_systems_in_both_groups"] = len(set(V["D05_unaddressed_health_based_active"]["system_ids"]) & set(V["D06_addressed_health_based_active"]["system_ids"]))
V["D07_archived_health_based_active_systems"] = sum(1 for v in A.values() if v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == "Archived")
V["D07_archived_health_based_all_state_systems"] = sum(1 for v in W.values() if v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == "Archived")

# EPA regional primacy (primacy type Tribal): counts, and the systems listed as EPA's file names them
reg = {p for p, r in S.items() if r["PRIMACY_AGENCY_CODE"] != STATE}
reg_active = {p for p in reg if S[p]["PWS_ACTIVITY_CODE"] == "A"}
T = {k: v for k, v in vio.items() if k[0] in reg_active}
V["D09_regional_primacy_systems"] = len(reg)
V["D09_regional_primacy_types"] = counter(S[p]["PRIMACY_TYPE"] for p in reg)
V["D09_regional_active"] = len(reg_active)
V["D09_regional_active_population_estimates_summed"] = sum(int(S[p]["POPULATION_SERVED_COUNT"] or 0) for p in reg_active)
V["D09_regional_active_health_based_by_status"] = counter(v["VIOLATION_STATUS"] for v in T.values() if v["IS_HEALTH_BASED_IND"] == "Y")
V["D09_regional_active_unaddressed_health_based_systems"] = len({k[0] for k, v in T.items() if v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == "Unaddressed"})
# key v0.3 (Alexander's card, 2026-12-21 11:49 UTC: name them, same as state systems)
def by_system(status):
    g = group(status, T)
    out = []
    for p in g["system_ids"]:
        mine = {k: v for k, v in T.items() if k[0] == p and v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == status}
        out.append({"pwsid": p, "name": S[p]["PWS_NAME"], "pws_type": S[p]["PWS_TYPE_CODE"], "owner_type": S[p]["OWNER_TYPE_CODE"],
                    "population_estimate": int(S[p]["POPULATION_SERVED_COUNT"] or 0), "violations": len(mine),
                    "by_rule_code": counter(v["RULE_CODE"] for v in mine.values()),
                    "by_violation_code": counter(v["VIOLATION_CODE"] for v in mine.values()),
                    "earliest_period_begin": min(mdy(v["COMPL_PER_BEGIN_DATE"]) for v in mine.values()).isoformat(),
                    "latest_period_begin": max(mdy(v["COMPL_PER_BEGIN_DATE"]) for v in mine.values()).isoformat(),
                    "with_any_linked_enforcement": sum(1 for k in mine if enf[k])})
    g["by_system"] = out
    return g


V["D09_regional_unaddressed_health_based_active"] = by_system("Unaddressed")
V["D09_regional_addressed_health_based_active"] = by_system("Addressed")
V["D09_regional_by_owner_type"] = counter(S[p]["OWNER_TYPE_CODE"] for p in reg)
LISTED = ("PWSID", "PWS_NAME", "PWS_ACTIVITY_CODE", "PWS_TYPE_CODE", "OWNER_TYPE_CODE", "POPULATION_SERVED_COUNT")
V["D09_regional_systems_listed"] = [[S[p][c] for c in LISTED] for p in sorted(reg)]
V["D09_regional_systems_listed_sha256"] = hashlib.sha256(
    ("\t".join(LISTED) + "\n" + "".join("\t".join(row) + "\n" for row in V["D09_regional_systems_listed"])).encode("utf-8")).hexdigest()

ref = collections.defaultdict(dict)
for r in read("SDWA_REF_CODE_VALUES.csv"):
    ref[r["VALUE_TYPE"]][r["VALUE_CODE"]] = r["VALUE_DESCRIPTION"]
V["D10_code_meanings"] = {
    "rule": {c: ref["RULE_CODE"].get(c) for c in sorted({"121", "350"} | set(V["D09_regional_unaddressed_health_based_active"]["by_rule_code"]) | set(V["D09_regional_addressed_health_based_active"]["by_rule_code"]))},
    "violation": {c: ref["VIOLATION_CODE"].get(c) for c in sorted({"41", "42", "57", "58"} | set(V["D09_regional_unaddressed_health_based_active"]["by_violation_code"]) | set(V["D09_regional_addressed_health_based_active"]["by_violation_code"]))},
    "enforcement": {c: ref["ENFORCEMENT_ACTION_TYPE_CODE"].get(c) for c in ("SFL", "SFK", "EFJ")},
}

# key v0.4: formal federal cases tied by EPA facility ID to the systems that carry an Unaddressed health-based violation
search = {r["PWSID"]: r["REGISTRY_ID"] for r in read(CASE_FILES[0])}
shared = collections.Counter(v for v in search.values() if v)
case_of = collections.defaultdict(set)
for r in read(CASE_FILES[1]):
    case_of[r["REGISTRY_ID"]].add(r["ACTIVITY_ID"])
case = {r["ACTIVITY_ID"]: r for r in read(CASE_FILES[2])}
final = collections.defaultdict(set)
for r in read(CASE_FILES[3]):
    if r["SUB_ACTIVITY_TYPE_DESC"] == "Final Order Issued":
        final[r["ACTIVITY_ID"]].add(mdy(r["ACTUAL_DATE"]))
etype = collections.defaultdict(set)
for r in read(CASE_FILES[4]):
    etype[r["ACTIVITY_ID"]].add(r["ENF_TYPE_DESC"])
formal_in_sdwis = collections.defaultdict(set)      # every formal action date in the drinking water file, by system
with open(path(files[3]), newline="", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        if r["ENF_ACTION_CATEGORY"] == "Formal":
            formal_in_sdwis[r["PWSID"]].add(mdy(r["ENFORCEMENT_DATE"]))
open_v = {k: v for k, v in list(A.items()) + list(T.items()) if v["IS_HEALTH_BASED_IND"] == "Y" and v["VIOLATION_STATUS"] == "Unaddressed"}
checked = sorted({k[0] for k in open_v})
per_system, other_cases = [], []
for p in checked:
    begins = [mdy(v["COMPL_PER_BEGIN_DATE"]) for k, v in open_v.items() if k[0] == p]
    orders = []
    for c in case_of.get(search.get(p) or "none", ()):
        if case[c]["ACTIVITY_TYPE_DESC"] != "Administrative - Formal" or len(final[c]) != 1:
            other_cases.append(case[c]["CASE_NUMBER"])
            continue
        d1 = min(final[c])
        orders.append({"case_number": case[c]["CASE_NUMBER"], "final_order_date": d1.isoformat(), "case_status": case[c]["ACTIVITY_STATUS_DESC"],
                       "enforcement_type": sorted(etype[c]), "dated_before_every_listed_violation_began": d1 < min(begins),
                       "drinking_water_file_has_a_formal_action_of_that_date_at_the_system": d1 in formal_in_sdwis[p]})
    if orders:
        per_system.append({"pwsid": p, "name": S[p]["PWS_NAME"], "primacy": S[p]["PRIMACY_AGENCY_CODE"], "registry_id": search[p],
                           "systems_sharing_that_registry_id": shared[search[p]], "earliest_listed_period_begin": min(begins).isoformat(),
                           "orders": sorted(orders, key=lambda o: o["final_order_date"])})
V["D11_federal_orders"] = {
    "systems_checked": len(checked), "systems_with_a_registry_id": sum(1 for p in checked if search.get(p)),
    "systems_with_an_order": len(per_system), "state_primacy_systems_with_an_order": sum(1 for x in per_system if x["primacy"] == STATE),
    "region_10_systems_with_an_order": sum(1 for x in per_system if x["primacy"] != STATE),
    "distinct_orders": len({o["case_number"] for x in per_system for o in x["orders"]}),
    "system_and_order_pairs": sum(len(x["orders"]) for x in per_system),
    "pairs_dated_before_every_listed_violation_began": sum(o["dated_before_every_listed_violation_began"] for x in per_system for o in x["orders"]),
    "pairs_also_in_the_drinking_water_file": sum(o["drinking_water_file_has_a_formal_action_of_that_date_at_the_system"] for x in per_system for o in x["orders"]),
    "cases_that_are_not_a_formal_order_with_one_date": sorted(set(other_cases)), "by_system": per_system}
V["D11_order_summaries"] = {case[c]["CASE_NUMBER"]: case[c]["ENF_SUMMARY_TEXT"] for c in case
                            if case[c]["CASE_NUMBER"] in {o["case_number"] for x in per_system for o in x["orders"]}}

# key v0.5: systems under the region's primacy that EPA's file does not list as serving the state, tied to it another way
UNL = {r["PWSID"]: r for r in read(f"SDWA_PUB_WATER_SYSTEMS_{STATE}_UNLISTED.csv")}
assert not set(UNL) & set(S)
prefix = "10" + {r["ANSI_STATE_CODE"] for r in read(f"SDWA_REF_ANSI_AREAS_{STATE}.csv") if r["STATE_CODE"] == STATE}.pop()
unl_tribe, unl_state, unl_county = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
for r in read(f"SDWA_GEOGRAPHIC_AREAS_{STATE}_UNLISTED.csv"):
    if r["TRIBAL_CODE"]:
        unl_tribe[r["PWSID"]].add(r["TRIBAL_CODE"])
    if r["STATE_SERVED"]:
        unl_state[r["PWSID"]].add(r["STATE_SERVED"])
    if r["AREA_TYPE_CODE"] == "CN" and r["ANSI_ENTITY_CODE"]:
        unl_county[r["PWSID"]].add(r["ANSI_ENTITY_CODE"])
by_code = {p for p in UNL if any("washington" in ref["TRIBAL_CODE"][c].lower() for c in unl_tribe[p])}
by_id = set(UNL) - by_code
assert all(p.startswith(prefix) for p in by_id)
unl_v, unl_enf = {}, collections.defaultdict(set)
for r in read(f"SDWA_VIOLATIONS_ENFORCEMENT_{STATE}_UNLISTED.csv"):
    if r["VIOLATION_ID"]:
        k = (r["PWSID"], r["VIOLATION_ID"])
        unl_v.setdefault(k, r)
        if r["ENFORCEMENT_ID"]:
            unl_enf[k].add((r["ENFORCEMENT_DATE"], r["ENFORCEMENT_ACTION_TYPE_CODE"], r["ENF_ACTION_CATEGORY"]))
unl_pn = {(r["PWSID"], r["RELATED_VIOLATION_ID"]) for r in read(f"SDWA_PN_VIOLATION_ASSOC_{STATE}_UNLISTED.csv")}
unl_reg = {r["PWSID"]: r["REGISTRY_ID"] for r in read(f"SDWA_SYSTEM_SEARCH_IDS_{STATE}_UNLISTED.csv")}
unl_case = collections.defaultdict(set)
for r in read(f"CASE_FACILITIES_{STATE}_UNLISTED.csv"):
    unl_case[r["REGISTRY_ID"]].add(r["CASE_NUMBER"])
unl_hb = {k: v for k, v in unl_v.items() if UNL[k[0]]["PWS_ACTIVITY_CODE"] == "A" and v["IS_HEALTH_BASED_IND"] == "Y"}
unl_open = {k: v for k, v in sorted(unl_hb.items()) if v["VIOLATION_STATUS"] == "Unaddressed"}
act = lambda ids, c: sum(1 for p in ids if UNL[p]["PWS_ACTIVITY_CODE"] == c)
listed_as = json.load(open(path("UNLISTED_EXTRACT_MANIFEST.json")))["systems_with_that_id_prefix_by_state_listed"]
V["D12_not_listed_as_serving_the_state"] = {
    "systems": len(UNL), "state_served_blank": sum(1 for p in UNL if not unl_state[p]), "another_state_listed": {p: sorted(unl_state[p]) for p in sorted(UNL) if unl_state[p]},
    "by_activity": counter(r["PWS_ACTIVITY_CODE"] for r in UNL.values()),
    "tied_by_tribe_code": {"systems": len(by_code), "active": act(by_code, "A"), "by_activity": counter(UNL[p]["PWS_ACTIVITY_CODE"] for p in by_code)},
    "tied_by_id_number_only": {"systems": len(by_id), "active": act(by_id, "A"), "by_activity": counter(UNL[p]["PWS_ACTIVITY_CODE"] for p in by_id)},
    "id_prefix": prefix, "systems_with_that_id_prefix_by_state_listed": listed_as,
    "active_health_based_by_status": counter(v["VIOLATION_STATUS"] for v in unl_hb.values()),
    "active_unaddressed": [{"pwsid": k[0], "name": UNL[k[0]]["PWS_NAME"], "basis": "tribe code" if k[0] in by_code else "ID number only", "violation_id": k[1], "rule_code": v["RULE_CODE"],
                            "violation_code": v["VIOLATION_CODE"], "period_begin": mdy(v["COMPL_PER_BEGIN_DATE"]).isoformat(), "owner_type": UNL[k[0]]["OWNER_TYPE_CODE"],
                            "population_estimate": int(UNL[k[0]]["POPULATION_SERVED_COUNT"] or 0), "linked_enforcement_actions": len(unl_enf[k]),
                            "public_notice_violation_linked": k in unl_pn, "registry_id": unl_reg.get(k[0], ""), "federal_cases_on_that_registry_id": len(unl_case[unl_reg[k[0]]]) if unl_reg.get(k[0]) else None}
                           for k, v in unl_open.items()],
    "listed_systems_columns": ["PWSID", "PWS_NAME", "PWS_ACTIVITY_CODE", "OWNER_TYPE_CODE", "TRIBAL_CODE", "STATE_SERVED", "county code (ANSI)", "tied by"],
    "listed_systems": [[p, UNL[p]["PWS_NAME"], UNL[p]["PWS_ACTIVITY_CODE"], UNL[p]["OWNER_TYPE_CODE"], ";".join(sorted(unl_tribe[p])), ";".join(sorted(unl_state[p])), ";".join(sorted(unl_county[p])),
                        "tribe code" if p in by_code else "ID number only"] for p in sorted(UNL)]}
V["D12_tribe_code_words"] = {c: ref["TRIBAL_CODE"][c] for c in sorted({c for p in UNL for c in unl_tribe[p]})}
V["D12_code_words"] = {"rule": {v["RULE_CODE"]: ref["RULE_CODE"].get(v["RULE_CODE"]) for v in unl_open.values()}, "violation": {v["VIOLATION_CODE"]: ref["VIOLATION_CODE"].get(v["VIOLATION_CODE"]) for v in unl_open.values()}}

# key v0.6: permit visits, formal enforcement under the permits, and complete sanitary surveys


def years_before(d, n):
    return datetime.date(d.year - n, d.month, d.day)


force = {r["EXTERNAL_PERMIT_NMBR"]: r for r in adc + eff}
major_ids = sorted(p for p, r in force.items() if r["MAJOR_MINOR_STATUS_FLAG"] == "M")
other_ids = sorted(set(force) - set(major_ids))
visits, visits_with_iu, visit_rows = collections.defaultdict(list), collections.defaultdict(list), []
for r in read(OVERSIGHT_FILES[0]):
    if r["NPDES_ID"] in force:
        visit_rows.append(r)
        when = mdy(r["ACTUAL_END_DATE"])
        assert when <= as_of
        visits_with_iu[r["NPDES_ID"]].append(when)
        if not r["COMP_MONITOR_TYPE_DESC"].endswith("(IU)"):
            visits[r["NPDES_ID"]].append(when)


def visit_counts(ids, table=visits):
    return {"permits": len(ids), **{f"visited_in_last_{n}_years" if n > 1 else "visited_in_last_year": sum(1 for p in ids if table.get(p) and max(table[p]) >= years_before(as_of, n)) for n in (1, 2, 5)},
            "no_visit_recorded": sum(1 for p in ids if not table.get(p))}


ends = {r["EXTERNAL_PERMIT_NMBR"]: mdy(r["EXPIRATION_DATE"]) for r in adc}
formal_rows = [r for r in read(OVERSIGHT_FILES[1]) if r["NPDES_ID"] in force]
formal = collections.defaultdict(list)
for r in formal_rows:
    assert mdy(r["SETTLEMENT_ENTERED_DATE"]) <= as_of
    formal[r["NPDES_ID"]].append(r)
seen_since = {p for p in ends if visits.get(p) and max(visits[p]) > ends[p]}
acted_since = {p for p in ends if any(mdy(r["SETTLEMENT_ENTERED_DATE"]) > ends[p] for r in formal.get(p, []))}
issuer_of = {p: r["AGENCY_TYPE_CODE"] for p, r in force.items()}
V["P11_inspections"] = {
    "rows_at_permits_in_force": len(visit_rows), "distinct_visits": len({r["ACTIVITY_ID"] for r in visit_rows}),
    "rows_by_type": counter(r["COMP_MONITOR_TYPE_DESC"] for r in visit_rows), "rows_by_lead": counter(r["STATE_EPA_FLAG"] for r in visit_rows),
    "latest_visit": max(mdy(r["ACTUAL_END_DATE"]) for r in visit_rows).isoformat(),
    "majors": visit_counts(major_ids), "majors_by_issuer_code": {c: visit_counts([p for p in major_ids if issuer_of[p] == c]) for c in sorted(set(issuer_of.values()))},
    "majors_if_iu_visits_were_counted": visit_counts(major_ids, visits_with_iu), "not_majors": visit_counts(other_ids),
    "continued": {"permits": len(ends), "visited_since_end_date": len(seen_since), "not_visited_since_end_date": len(ends) - len(seen_since),
                  "not_visited_and_under_one_year_past": sum(1 for p in ends if p not in seen_since and whole_years(as_of, ends[p]) < 1),
                  "not_visited_and_five_years_or_more_past": sorted(p for p in ends if p not in seen_since and whole_years(as_of, ends[p]) >= 5),
                  "visited_since_by_issuer_code": counter(issuer_of[p] for p in seen_since)},
    "majors_latest_visit": [[p, force[p]["PERMIT_NAME"], issuer_of[p], max(visits[p]).isoformat() if visits.get(p) else ""] for p in major_ids]}
cents = lambda s: round(float(s or 0) * 100)
once = {r["ACTIVITY_ID"]: r for r in formal_rows}
other_file = collections.defaultdict(set)
all_formal = read(OVERSIGHT_FILES[1])
for r in all_formal:
    other_file[r["ACTIVITY_ID"]].add(r["NPDES_ID"])
once_all = {r["ACTIVITY_ID"]: r for r in all_formal}
V["P12_formal_actions"] = {
    "rows_at_permits_in_force": len(formal_rows), "distinct_actions": len(once), "permits_with_an_action": len(formal),
    "permits_with_an_action_in_last_5_years": sum(1 for v in formal.values() if any(mdy(r["SETTLEMENT_ENTERED_DATE"]) >= years_before(as_of, 5) for r in v)),
    "by_agency": counter(r["AGENCY"] for r in once.values()), "by_type": counter(r["ENF_TYPE_DESC"] for r in once.values()),
    "federal_penalties_each_action_once": sum(cents(r["FED_PENALTY_ASSESSED_AMT"]) for r in once.values()) / 100,
    "state_local_penalties_each_action_once": sum(cents(r["STATE_LOCAL_PENALTY_AMT"]) for r in once.values()) / 100,
    "actions_with_both_amounts": sum(1 for r in once.values() if cents(r["FED_PENALTY_ASSESSED_AMT"]) and cents(r["STATE_LOCAL_PENALTY_AMT"])),
    "actions_that_also_name_another_permit_number": sum(1 for a in once if len(other_file[a]) > 1),
    "continued_with_an_action_since_end_date": len(acted_since), "of_those_also_visited_since": len(acted_since & seen_since),
    "continued_with_neither": len(set(ends) - acted_since - seen_since),
    "actions_since_end_date": [[p, r["ACTIVITY_ID"], mdy(r["SETTLEMENT_ENTERED_DATE"]).isoformat(), r["ENF_TYPE_DESC"], r["AGENCY"], r["FED_PENALTY_ASSESSED_AMT"], r["STATE_LOCAL_PENALTY_AMT"]]
                               for p in sorted(acted_since) for r in sorted(formal[p], key=lambda r: (mdy(r["SETTLEMENT_ENTERED_DATE"]), r["ACTIVITY_ID"])) if mdy(r["SETTLEMENT_ENTERED_DATE"]) > ends[p]],
    "every_wa_number_federal_penalties": {"row_sum": sum(cents(r["FED_PENALTY_ASSESSED_AMT"]) for r in all_formal) / 100, "each_action_once": sum(cents(r["FED_PENALTY_ASSESSED_AMT"]) for r in once_all.values()) / 100}}

QUARTER_END = datetime.date(2026, 6, 30)
site = read(OVERSIGHT_FILES[2])
assert {r["SUBMISSIONYEARQUARTER"] for r in site} == {"2026Q3"}
survey = collections.defaultdict(list)
for r in site:
    if r["VISIT_REASON_CODE"] == "SNSV":
        survey[r["PWSID"]].append(mdy(r["VISIT_DATE"]))


def survey_counts(ids):
    has = lambda p, n: bool(survey.get(p)) and max(survey[p]) >= years_before(QUARTER_END, n)
    return {"systems": len(ids), "in_three_years": sum(has(p, 3) for p in ids), "in_five_years": sum(has(p, 5) for p in ids),
            "latest_is_older_than_five_years": sum(1 for p in ids if survey.get(p) and not has(p, 5)), "none_recorded": sum(1 for p in ids if not survey.get(p))}


ALLSYS = {**S, **UNL}
unl_active = {p for p in UNL if UNL[p]["PWS_ACTIVITY_CODE"] == "A"}
kinds = ("CWS", "NTNCWS", "TNCWS")
of_kind = lambda ids: {k: survey_counts(sorted(p for p in ids if ALLSYS[p]["PWS_TYPE_CODE"] == k)) for k in kinds}
began = collections.defaultdict(list)
for k, v in list(open_v.items()) + list(unl_open.items()):
    began[k[0]].append(mdy(v["COMPL_PER_BEGIN_DATE"]))


def since(ids):
    return [[p, ALLSYS[p]["PWS_NAME"], max(survey[p]).isoformat() if survey.get(p) else "", min(began[p]).isoformat(), bool(survey.get(p)) and max(survey[p]) > min(began[p])] for p in sorted(ids)]


cws = sorted(p for p in st_active if S[p]["PWS_TYPE_CODE"] == "CWS")
V["D13_sanitary_surveys"] = {
    "window_end": QUARTER_END.isoformat(), "site_visit_rows": len(site), "by_reason": counter(r["VISIT_REASON_CODE"] for r in site),
    "reason_words": {c: ref["VISIT_REASON_CODE"][c] for c in sorted({r["VISIT_REASON_CODE"] for r in site})},
    "latest_survey": max(max(v) for v in survey.values()).isoformat(),
    "state_active": of_kind(st_active), "region_10_active": of_kind(reg_active), "not_listed_as_serving_the_state_active": of_kind(unl_active),
    "state_community_none_recorded_first_reported_in_three_years": sum(1 for p in cws if not survey.get(p) and S[p]["FIRST_REPORTED_DATE"] and mdy(S[p]["FIRST_REPORTED_DATE"]) >= years_before(QUARTER_END, 3)),
    "state_community_without_one_in_five_years": [[p, S[p]["PWS_NAME"], max(survey[p]).isoformat() if survey.get(p) else ""] for p in cws if not survey.get(p) or max(survey[p]) < years_before(QUARTER_END, 5)],
    "at_systems_with_an_unaddressed_violation": {"F05": since({k[0] for k in open_v if k[0] in st}), "F08": since({k[0] for k in open_v if k[0] in reg}), "F09": since({k[0] for k in unl_open})},
    "wrong_counts_if_the_quarter_were_read_as_a_calendar_quarter": [sum(1 for p in cws if survey.get(p) and max(survey[p]) >= datetime.date(2026 - n, 9, 30)) for n in (3, 5)]}

with open(OUT, "w") as f:
    json.dump({"state": STATE, "permits_as_of": AS_OF, "inputs": inputs, "values": V}, f, indent=1, sort_keys=True)
    f.write("\n")
print("wrote", OUT)
