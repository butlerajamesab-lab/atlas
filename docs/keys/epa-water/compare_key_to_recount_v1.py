#!/usr/bin/env python3
"""Compare an EPA water answer key with the independent recount, item by item, and check that every law
quote, EPA definition and reference figure THE KEY STATES is present in the pinned source files.

The quotes and rule names checked are read from the key file given, never from this script. A key entry
that offers no exact quote cannot be checked against its source and is reported as a difference.
(Until 2026-12-21 this script searched for sentences typed into the script itself and compared drinking
water rule counts without their rule codes; an automated review of pull request 183 caught both.)

Run:  python3 -I compare_key_to_recount_v1.py <key.json> <recount_out.json> <pinned_dir>
      (<pinned_dir> holds law/, dict/ and ref/; pdftotext from poppler is needed for ref/)
Exits 1 if any item differs.
"""
import hashlib
import html
import json
import os
import re
import subprocess
import sys

KEY = json.load(open(sys.argv[1]))
K = KEY["expected_totals"]
V = json.load(open(sys.argv[2]))["values"]
PIN = sys.argv[3]
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


def text_of(rel):
    p = os.path.join(PIN, rel)
    if rel.endswith(".pdf"):
        t = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True, check=True).stdout
    else:
        t = open(p, encoding="utf-8", errors="replace").read()
        t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
        t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t).replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')


def has(item, rel, needles):
    t = text_of(rel)
    for n in needles:
        found = re.sub(r"\s+", " ", n).strip() in t
        rows.append((f"{item}: {n[:60]}", found, "present in " + rel, "present" if found else "ABSENT"))


# where each cited source is pinned, used when a key entry does not name its own source file
SOURCE_OF = {
    "33 U.S.C. 1342(b)(1)(B)": "law/usc-33-1342.htm",
    "40 CFR 122.46(a)": "law/t40-122.46-2026-12-17.xml",
    "40 CFR 122.6(a)": "law/t40-122.6-2026-12-17.xml",
    "40 CFR 122.6(d)": "law/t40-122.6-2026-12-17.xml",
    "40 CFR 122.21(d)": "law/t40-122.21-2026-12-17.xml",
    "WAC 173-220-180(5)": "law/wac-173-220-180.html",
    "42 U.S.C. 300g-3(a)(1)": "law/usc-42-300g-3.htm",
    "42 U.S.C. 300g-3(a)(2)": "law/usc-42-300g-3.htm",
    "40 CFR 141.203(b)": "law/t40-141.203-2026-12-17.xml",
    "VERSION_NMBR": "dict/icis-npdes-download-summary.html",
    "PERMIT_STATUS_CODE": "dict/icis-npdes-download-summary.html",
    "VIOLATION_STATUS": "dict/sdwa-download-summary.html",
    "backlog": "ref/permit-status-reports.html",
}


def quotes_in(entry):
    """The exact quotes a key entry offers. v0.2 entries list them; v0.1 entries are one string, and
    only the parts inside quotation marks are exact."""
    if isinstance(entry, dict):
        return list(entry.get("quotes", []))
    e = entry.strip()
    if len(e) > 2 and e[0] == '"' and e[-1] == '"':
        return [e[1:-1]]
    return re.findall(r'"([^"]{8,})"', e)


def check_sources(kind, section):
    for cite, entry in section.items():
        rel = (entry.get("source") if isinstance(entry, dict) else None) or SOURCE_OF.get(cite)
        qs = quotes_in(entry)
        if not rel or not os.path.exists(os.path.join(PIN, rel)):
            rows.append((f"{kind} {cite}: pinned source", False, rel, "no pinned file"))
        elif not qs:
            rows.append((f"{kind} {cite}: exact quote", False, "an exact quote in the key", "none: paraphrase only, cannot be checked"))
        else:
            has(f"{kind} {cite}", rel, qs)


def rules_by_code(by_rule):
    """{"Lead and Copper Rule (350)": 6} -> ({"350": 6}, {"350": "Lead and Copper Rule"})"""
    counts, names = {}, {}
    for label, n in by_rule.items():
        m = re.fullmatch(r"(.+?) \((\w+)\)", label)
        code, name = (m.group(2), m.group(1)) if m else (label, None)
        counts[code], names[code] = n, name
    return counts, names


p = K["P01_permit_records"]
eq("P01 rows", p["rows"], V["P01_rows"])
eq("P01 permit numbers", p["permit_numbers"], V["P01_permit_numbers"])
eq("P01 current rows", p["current_version_rows"], V["P01_current_version_rows"])
eq("P01 one current version each", p["one_current_version_per_number"], V["P01_one_current_version_per_number"])
eq("P01 by type", p["current_by_type"], V["P01_current_by_type"])
p = K["P02_individual_permits"]
eq("P02 count", p["count"], V["P02_individual_permits"])
eq("P02 by status", p["by_status"], V["P02_by_status"])
eq("P02 majors", p["majors_by_status"], V["P02_majors_by_status"])
p = K["P03_in_force"]
eq("P03 in force", p["in_force"], V["P03_in_force"])
eq("P03 continued", p["continued"], V["P03_continued"])
eq("P03 share", p["continued_share_pct"], V["P03_continued_share_pct_1dp"])
eq("P03 no end date", p["continued_without_end_date"], V["P03_continued_without_end_date"])
p = K["P04_continued_by_years_past_end_date"]
eq("P04 buckets", p["all"], V["P04_continued_by_years_past_end"])
eq("P04 major buckets", p["majors"], V["P04_continued_majors_by_years_past_end"])
eq("P04 five or more", p["five_years_or_more"], V["P04_continued_5_years_or_more"])
eq("P04 majors five or more", p["majors_five_years_or_more"], V["P04_continued_majors_5_years_or_more"])
eq("P04 buckets add to continued", sum(p["all"].values()), K["P03_in_force"]["continued"])
p = K["P05_continued_by_issuer"]
eq("P05 issuer", p["by_issuer_code"], V["P05_continued_by_issuer_code"])
eq("P05 facility indicator", p["by_facility_type_indicator"], V["P05_continued_by_facility_type_indicator"])
eq("P05 tribal", p["tribal_facility_type"], V["P05_continued_tribal_facility_type"])
eq("P05 tribal issuer", p["tribal_by_issuer_code"], V["P05_continued_tribal_by_issuer_code"])
keys = ("permit", "end_date", "major", "issuer_code", "facility_type_indicator", "permit_name")
eq("P06 two oldest", K["P06_oldest_continued"], [{k: r[k] for k in keys} for r in V["P06_oldest_continued"][:2]])
p = K["P07_epa_backlog_definition"]
eq("P07 over 180 days", p["continued_more_than_180_days"], V["P07_continued_more_than_180_days"])
eq("P07 by issuer", p["by_issuer_code"], V["P07_continued_more_than_180_days_by_issuer_code"])
eq("P07 in force by issuer", p["in_force_by_issuer_code"], V["P07_in_force_by_issuer_code"])
p = K["P08_terms"]
eq("P08 effective past end", p["effective_with_end_date_before_as_of"], V["P08_effective_with_end_date_before_as_of"])
eq("P08 both dates", p["individual_with_both_dates"], V["P08_individual_with_both_dates"])
eq("P08 long terms", p["term_longer_than_5_years"], V["P08_individual_term_longer_than_5_years"])
p = K["P09_facility_link"]
eq("P09 facility row", p["individual_with_facility_row"], V["P09_individual_with_facility_row"])
eq("P09 registry id", p["individual_with_registry_id"], V["P09_individual_with_registry_id"])
eq("P09 individual state", p["individual_facility_state"], V["P09_individual_facility_state"])
eq("P09 all types state", p["all_types_facility_state"], V["P09_all_types_facility_state"])
eq("P09 no facility row", p["current_without_facility_row"], V["P09_current_without_facility_row"])
eq("X01 trap value", 342, V["P10_wrong_count_if_highest_version_taken"])

d = K["D01_water_systems"]
eq("D01 systems", d["systems"], V["D01_systems"])
eq("D01 quarter", {d["submission_quarter"]: d["systems"]}, V["D01_submission_quarter"])
eq("D01 primacy", {"10|Tribal": d["epa_region_10_primacy"], "WA|State": d["state_primacy"]}, V["D01_by_primacy_code_and_type"])
d = K["D02_state_systems"]
eq("D02 activity", {"A": d["active"], "I": d["inactive"]}, V["D02_state_by_activity"])
eq("D02 type", d["active_by_type"], V["D02_state_active_by_type"])
eq("D02 owner", d["active_by_owner_type"], V["D02_state_active_by_owner_type"])
eq("D02 population", d["active_population_estimates_summed"], V["D02_state_active_population_estimates_summed"])
eq("D02 mailing state", d["active_with_mailing_state_not_wa"], V["D02_state_active_mailing_state_not_state"])
eq("D02 owner N", d["owner_type_native_american"], V["D02_state_owner_type_native_american"])
d = K["D03_violation_file"]
eq("D03 rows", d["rows"], V["D03_file_rows"])
eq("D03 enforcement-only", d["enforcement_only_rows"], V["D03_enforcement_only_rows"])
eq("D03 distinct", d["distinct_violations_all_kept_systems"], V["D03_distinct_violations_all_kept_systems"])
d = K["D04_state_violations"]
eq("D04 distinct", d["distinct"], V["D04_state_violations"])
eq("D04 health-based", d["health_based"], V["D04_state_health_based"])
got = V["D04_state_by_health_and_status"]
eq("D04 health by status", d["health_based_by_status"], {k[2:]: v for k, v in got.items() if k.startswith("Y|")})
eq("D04 other by status", d["not_health_based_by_status"], {k[2:]: v for k, v in got.items() if k.startswith("N|")})
eq("D04 active health by status", d["health_based_on_active_systems_by_status"],
   {k[2:]: v for k, v in V["D04_state_active_systems_by_health_and_status"].items() if k.startswith("Y|")})
eq("D04 parts add up", sum(d["health_based_by_status"].values()) + sum(d["not_health_based_by_status"].values()), d["distinct"])
for name, kk, vv in (("D05", "D05_unaddressed_health_based_active", "D05_unaddressed_health_based_active"),
                     ("D06", "D06_addressed_health_based_active", "D06_addressed_health_based_active")):
    d, g = K[kk], V[vv]
    eq(f"{name} violations", d["violations"], g["violations"])
    eq(f"{name} systems", d["systems"], g["systems"])
    eq(f"{name} system ids", d["system_ids"], g["system_ids"])
    eq(f"{name} population", d["population_estimates_summed"], g["population_estimates_summed"])
    counts, names = rules_by_code(d["by_rule"])
    eq(f"{name} rules by code", counts, g["by_rule_code"])
    eq(f"{name} rule names as EPA's code file gives them", names, {c: V["D10_code_meanings"]["rule"].get(c) for c in counts})
    eq(f"{name} violation codes", d["by_violation_code"], g["by_violation_code"])
    eq(f"{name} tier 2", {"2": d["tier_2"]}, g["by_public_notification_tier"])
    eq(f"{name} earliest", d["earliest_period_begin"], g["earliest_period_begin"])
d, g = K["D05_unaddressed_health_based_active"], V["D05_unaddressed_health_based_active"]
eq("D05 linked enforcement", d["with_any_linked_enforcement"], g["with_any_linked_enforcement"])
eq("D05 linked PN", d["with_linked_public_notice_violation"], g["with_linked_public_notice_violation"])
eq("D05 types", d["systems_by_type"], g["systems_by_type"])
eq("D05 owners", d["systems_by_owner_type"], g["systems_by_owner_type"])
d, g = K["D06_addressed_health_based_active"], V["D06_addressed_health_based_active"]
eq("D06 formal", d["with_formal_enforcement"], g["with_formal_enforcement"])
eq("D06 order before violation", d["every_formal_action_dated_before_period_began"], g["every_formal_action_dated_before_period_began"])
eq("D06 both groups", d["systems_in_both_groups"], V["D06_systems_in_both_groups"])
d = K["D07_archived_health_based"]
eq("D07 all", d["all_state_systems"], V["D07_archived_health_based_all_state_systems"])
eq("D07 active", d["active_systems"], V["D07_archived_health_based_active_systems"])
d = K["D08_public_notice"]
eq("D08 rows", d["pn_assoc_rows"], V["D08_pn_assoc_rows"])
eq("D08 linked", d["of_the_26_with_linked_public_notice_violation"],
   V["D05_unaddressed_health_based_active"]["with_linked_public_notice_violation"] + V["D06_addressed_health_based_active"]["with_linked_public_notice_violation"])
d = K["D09_epa_region_10_systems"]
eq("D09 systems", d["systems"], V["D09_regional_primacy_systems"])
eq("D09 all tribal type", {"Tribal": d["systems"]}, V["D09_regional_primacy_types"])
eq("D09 active", d["active"], V["D09_regional_active"])
eq("D09 population", d["active_population_estimates_summed"], V["D09_regional_active_population_estimates_summed"])
eq("D09 health by status", d["active_health_based_by_status"], V["D09_regional_active_health_based_by_status"])
eq("D09 systems unaddressed", d["active_unaddressed_health_based_systems"], V["D09_regional_active_unaddressed_health_based_systems"])

# listed items (key v0.2 on): permits at tribal facility type and the systems under EPA regional primacy,
# named as EPA's file prints them. A v0.1 key has none of these and is not asked for them.
if "tribal_facility_permits" in K["P05_continued_by_issuer"]:
    eq("P05 tribal facility permits listed", K["P05_continued_by_issuer"]["tribal_facility_permits"], V["P05_continued_tribal_facility_permits"])
    eq("P05 listed permits = count", len(K["P05_continued_by_issuer"]["tribal_facility_permits"]), K["P05_continued_by_issuer"]["tribal_facility_type"])
d = K["D09_epa_region_10_systems"]
if "listed_systems_file" in d:
    raw = open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), d["listed_systems_file"]), "rb").read()
    lines = raw.decode("utf-8").split("\n")
    eq("D09 list file sha256 = key", hashlib.sha256(raw).hexdigest(), d["listed_systems_sha256"])
    eq("D09 list file sha256 = recount", hashlib.sha256(raw).hexdigest(), V["D09_regional_systems_listed_sha256"])
    eq("D09 list columns", lines[0].split("\t"), d["listed_systems_columns"])
    eq("D09 list rows = recount", [ln.split("\t") for ln in lines[1:] if ln], V["D09_regional_systems_listed"])
    eq("D09 list rows = systems", d["listed_systems_rows"], d["systems"])
    eq("D09 owner types", d["by_owner_type"], V["D09_regional_by_owner_type"])
    eq("D09 owner types add up", sum(d["by_owner_type"].values()), d["systems"])

# key v0.3 on: the Region 10 systems with Unaddressed or Addressed health-based violations, named
for kk, vv in (("unaddressed_health_based_active", "D09_regional_unaddressed_health_based_active"),
               ("addressed_health_based_active", "D09_regional_addressed_health_based_active")):
    if kk not in d:
        continue
    g9, r9 = d[kk], V[vv]
    counts, names = rules_by_code(g9["by_rule"])
    eq(f"D09 {kk} rules by code", counts, r9["by_rule_code"])
    eq(f"D09 {kk} rule names as EPA's code file gives them", names, {c: V["D10_code_meanings"]["rule"].get(c) for c in counts})
    for f in ("violations", "systems", "system_ids", "population_estimates_summed", "by_violation_code", "by_public_notification_tier",
              "earliest_period_begin", "by_period_begin_year", "with_any_linked_enforcement", "with_formal_enforcement",
              "with_linked_public_notice_violation", "systems_by_type", "systems_by_owner_type", "by_system"):
        eq(f"D09 {kk} {f}", g9[f], r9[f])
    eq(f"D09 {kk} systems add up", sum(x["violations"] for x in g9["by_system"]), g9["violations"])
    eq(f"D09 {kk} every named system is in the list file", sorted(x["pwsid"] for x in g9["by_system"] if [x["pwsid"], x["name"]] in [r[:2] for r in V["D09_regional_systems_listed"]]), g9["system_ids"])
if "unaddressed_health_based_active" in d:
    u9 = d["unaddressed_health_based_active"]
    eq("D09 unaddressed = status count", u9["violations"], d["active_health_based_by_status"]["Unaddressed"])
    eq("D09 unaddressed systems = count", u9["systems"], d["active_unaddressed_health_based_systems"])
    eq("D09 addressed = status count", d["addressed_health_based_active"]["violations"], d["active_health_based_by_status"]["Addressed"])
    eq("D09 violation code meanings", d["violation_code_meanings"], {c: V["D10_code_meanings"]["violation"].get(c) for c in d["violation_code_meanings"]})
    f8 = {f["id"]: f["facts"] for f in KEY["expected_findings"]}["F08"]
    r8 = V["D09_regional_unaddressed_health_based_active"]
    eq("F08 repeats (v0.3)", [f8["unaddressed_population_estimates_summed"], f8["ground_water_rule"], f8["lead_and_copper_rule_revisions"], f8["revised_total_coliform_rule"],
                              f8["with_formal_enforcement"], f8["with_any_linked_enforcement"], f8["linked_to_a_public_notice_violation"],
                              f8["systems_owner_type_native_american"], f8["systems_owner_type_private"], f8["systems_owner_type_state"]],
       [r8["population_estimates_summed"], r8["by_rule_code"]["140"], r8["by_rule_code"]["351"], r8["by_rule_code"]["111"], r8["with_formal_enforcement"],
        r8["with_any_linked_enforcement"], r8["with_linked_public_notice_violation"], r8["systems_by_owner_type"]["N"], r8["systems_by_owner_type"]["P"], r8["systems_by_owner_type"]["S"]])

# key v0.4: federal orders from EPA's case file
d11 = K.get("D11_federal_orders")
if d11:
    r11 = V["D11_federal_orders"]
    for f in r11:
        eq(f"D11 {f}", d11.get(f), r11[f])
    eq("D11 systems checked = D05 + D09 systems", d11["systems_checked"], V["D05_unaddressed_health_based_active"]["systems"] + V["D09_regional_unaddressed_health_based_active"]["systems"])
    eq("D11 words given for every order and no other", sorted(d11["epa_words_on_each_order"]), sorted(V["D11_order_summaries"]))
    for c, words in d11["epa_words_on_each_order"].items():
        summary = re.sub(r"\s+", " ", V["D11_order_summaries"].get(c, ""))
        rows.append((f"D11 {c} has words", bool(words), "at least one quote", words))
        for w in words:
            rows.append((f"D11 EPA's words on {c}: {w[:50]}", w in summary, "in EPA's case summary", "present" if w in summary else "ABSENT"))
    FF = {f["id"]: f for f in KEY["expected_findings"]}
    name = "systems_with_a_federal_order_in_the_case_file"
    eq("F05 and F08 repeat D11", [FF["F05"]["facts"].get(name), FF["F08"]["facts"].get(name)], [r11["state_primacy_systems_with_an_order"], r11["region_10_systems_with_an_order"]])
    eq("every order is dated before the listed violations (F05 and F08 say so)", r11["pairs_dated_before_every_listed_violation_began"], r11["system_and_order_pairs"])
    said = " ".join(s for f in KEY["expected_findings"] for s in f["must_say"])
    rows.append(("no finding says EPA's record holds no formal action", "record holds no formal action" not in said, "absent", "see must_say"))
    rows.append(("F05 and F08 print the counts of D11", f"a formal order at {r11['state_primacy_systems_with_an_order']} of these {FF['F05']['facts']['systems']} systems" in said
                 and f"formal orders at {r11['region_10_systems_with_an_order']} of these {FF['F08']['facts']['at_systems']} systems" in said, "counts in words", "see must_say"))

# key v0.5: Region 10 systems EPA's file does not list as serving the state
d12 = K.get("D12_not_listed_as_serving_the_state")
if d12:
    r12 = V["D12_not_listed_as_serving_the_state"]
    for f in r12:
        eq(f"D12 {f}", d12.get(f), r12[f])
    eq("D12 rule and violation words as EPA's code file gives them", d12["active_unaddressed_code_words"], V["D12_code_words"])
    eq("D12 tribe code words as EPA's code file gives them", d12["tribe_code_words"], V["D12_tribe_code_words"])
    eq("D12 none is also in the D09 list", sorted({r[0] for r in d12["listed_systems"]} & {r[0] for r in V["D09_regional_systems_listed"]}), [])
    eq("D12 parts add up", d12["tied_by_tribe_code"]["systems"] + d12["tied_by_id_number_only"]["systems"], d12["systems"])
    u12 = r12["active_unaddressed"]
    f9 = {f["id"]: f for f in KEY["expected_findings"]}["F09"]
    eq("F09 repeats", {n: x for n, x in f9["facts"].items() if n != "systems_surveyed_since_the_earliest_listed_violation_began"}, {"systems": r12["systems"], "state_served_blank": r12["state_served_blank"], "active": r12["by_activity"]["A"],
        "active_tied_by_tribe_code": r12["tied_by_tribe_code"]["active"], "active_tied_by_id_number_only": r12["tied_by_id_number_only"]["active"],
        "active_unaddressed_health_based": len(u12), "at_systems": len({x["pwsid"] for x in u12}), "with_any_linked_enforcement": sum(1 for x in u12 if x["linked_enforcement_actions"]),
        "linked_to_a_public_notice_violation": sum(1 for x in u12 if x["public_notice_violation_linked"]), "federal_cases_tied_to_the_two_systems": sum(x["federal_cases_on_that_registry_id"] for x in u12)})
    said9 = " ".join(f9["must_say"]).lower()
    eq("F09 names the systems with an Unaddressed violation and the active ones tied by ID number only", [x for x in [x["name"] for x in u12] + [r[1] for r in r12["listed_systems"] if r[2] == "A" and r[7] == "ID number only"] if x.lower() not in said9], [])
    eq("both systems with an Unaddressed violation are tied by tribe code (F09 says so)", {x["basis"] for x in u12}, {"tribe code"})
    eq("both have an EPA facility ID, so the case lookup was possible", all(x["registry_id"] for x in u12), True)

# key v0.6: permit visits, formal actions under permits, sanitary surveys
if "P11_inspections" in K:
    FN = {f["id"]: f for f in KEY["expected_findings"]}
    for name in ("P11_inspections", "P12_formal_actions", "D13_sanitary_surveys"):
        for f in V[name]:
            eq(f"{name[:3]} {f}", K[name].get(f, "<absent>"), V[name][f])
        eq(f"{name[:3]} no field the recount lacks", sorted(set(K[name]) - set(V[name])), ["rule"])
    a11, a12, a13 = V["P11_inspections"], V["P12_formal_actions"], V["D13_sanitary_surveys"]
    eq("P11 permits in force add up", a11["majors"]["permits"] + a11["not_majors"]["permits"], V["P03_in_force"])
    eq("P11 majors = P02 majors in force", a11["majors"]["permits"], V["P02_majors_by_status"]["ADC"] + V["P02_majors_by_status"]["EFF"])
    eq("P11 continued = P03 continued", a11["continued"]["permits"], V["P03_continued"])
    eq("D13 systems by kind = D02 active by type", {k: a13["state_active"][k]["systems"] for k in a13["state_active"]}, V["D02_state_active_by_type"])
    eq("D13 region systems add up to D09 active", sum(x["systems"] for x in a13["region_10_active"].values()), V["D09_regional_active"])
    m, st6, ep6, c = a11["majors"], a11["majors_by_issuer_code"]["ST6"], a11["majors_by_issuer_code"]["EP6"], a11["continued"]
    eq("F10 repeats", FN["F10"]["facts"], {"major_permits_in_force": m["permits"], "visited_in_last_year": m["visited_in_last_year"], "visited_in_last_two_years": m["visited_in_last_2_years"],
        "visited_in_last_five_years": m["visited_in_last_5_years"], "no_visit_recorded": m["no_visit_recorded"], "state_issued": st6["permits"], "state_issued_visited_in_last_year": st6["visited_in_last_year"],
        "state_issued_visited_in_last_two_years": st6["visited_in_last_2_years"], "epa_issued": ep6["permits"], "epa_issued_visited_in_last_year": ep6["visited_in_last_year"]})
    eq("F11 repeats", FN["F11"]["facts"], {"continued": c["permits"], "visited_since_end_date": c["visited_since_end_date"], "not_visited_since_end_date": c["not_visited_since_end_date"],
        "not_visited_and_under_one_year_past": c["not_visited_and_under_one_year_past"], "not_visited_and_five_years_or_more_past": len(c["not_visited_and_five_years_or_more_past"]),
        "with_a_formal_action_since_end_date": a12["continued_with_an_action_since_end_date"], "of_those_also_visited_since": a12["of_those_also_visited_since"], "with_neither": a12["continued_with_neither"],
        "formal_actions_since_end_date": len(a12["actions_since_end_date"])})
    q, n1, n2 = a13["state_active"]["CWS"], a13["state_active"]["NTNCWS"], a13["state_active"]["TNCWS"]
    eq("F12 repeats", FN["F12"]["facts"], {"community_systems": q["systems"], "surveyed_in_three_years": q["in_three_years"], "surveyed_in_five_years": q["in_five_years"],
        "not_in_five_years": len(a13["state_community_without_one_in_five_years"]), "latest_is_older_than_five_years": q["latest_is_older_than_five_years"], "none_recorded": q["none_recorded"],
        "none_recorded_and_first_reported_in_three_years": a13["state_community_none_recorded_first_reported_in_three_years"], "noncommunity_systems": n1["systems"] + n2["systems"],
        "noncommunity_surveyed_in_five_years": n1["in_five_years"] + n2["in_five_years"]})
    for g in ("F05", "F08", "F09"):
        rows_ = a13["at_systems_with_an_unaddressed_violation"][g]
        hit = sum(1 for r in rows_ if r[4])
        eq(f"{g} surveys since the violation", FN[g]["facts"].get("systems_surveyed_since_the_earliest_listed_violation_began"), hit)
        words = f"at {hit} of these {len(rows_)} systems after" if hit else f"at neither of these {len(rows_)} systems after"
        rows.append((f"{g} says it", any(words in s for s in FN[g]["must_say"]), words, "see must_say"))
    said = {i: " ".join([FN[i]["title"], FN[i]["duty_holder"]] + FN[i]["must_say"]) for i in ("F10", "F11", "F12")}
    for i, nums in (("F10", [f"at {m['visited_in_last_year']} of the {m['permits']} major", f"the {st6['permits']} state-issued", f"the {ep6['permits']} EPA-issued", f"every one of the {m['permits']} has"]),
                    ("F11", [f"the {c['permits']} continued", f"for {c['not_visited_and_under_one_year_past']} of the {c['not_visited_since_end_date']} with no visit"]),
                    ("F12", [f"at {len(a13['state_community_without_one_in_five_years'])} of {q['systems']:,} community"])):
        for w in nums:
            rows.append((f"{i} words carry the count: {w}", w in said[i], w, "see title and must_say"))
    eq("X26 trap value", a11["majors_if_iu_visits_were_counted"]["visited_in_last_year"], 44)
    eq("X28 trap values", a13["wrong_counts_if_the_quarter_were_read_as_a_calendar_quarter"], [1053, 1980])
    eq("X25 trap value", round(a12["federal_penalties_each_action_once"] + a12["state_local_penalties_each_action_once"], 2), 8070058.03)

# findings repeat totals: check the repeats agree inside the key
F = {f["id"]: f["facts"] for f in KEY["expected_findings"]}
eq("F01 repeats", [F["F01"]["in_force"], F["F01"]["continued_past_end_date"], F["F01"]["share_pct"], F["F01"]["major_facilities_continued"], F["F01"]["major_facilities_in_force"]],
   [V["P03_in_force"], V["P03_continued"], V["P03_continued_share_pct_1dp"], V["P02_majors_by_status"]["ADC"], V["P02_majors_by_status"]["ADC"] + V["P02_majors_by_status"]["EFF"]])
eq("F02 repeats", [F["F02"]["five_to_ten_years"], F["F02"]["over_ten_years"], F["F02"]["majors_five_years_or_more"]],
   [V["P04_continued_by_years_past_end"]["5_to_10"], V["P04_continued_by_years_past_end"]["over_10"], V["P04_continued_majors_5_years_or_more"]])
eq("F03 repeats", [F["F03"]["epa_issued_in_force"], F["F03"]["epa_issued_continued"], F["F03"]["of_which_tribal_facility_type"], F["F03"]["oldest_end_date"], F["F03"]["second_oldest_end_date"]],
   [V["P07_in_force_by_issuer_code"]["EP6"], V["P05_continued_by_issuer_code"]["EP6"], V["P05_continued_tribal_facility_type"], V["P06_oldest_continued"][0]["end_date"], V["P06_oldest_continued"][1]["end_date"]])
eq("F05 repeats", [F["F05"]["violations"], F["F05"]["systems"], F["F05"]["population_estimates_summed"], F["F05"]["lead_and_copper_rule"], F["F05"]["surface_water_treatment_rule"]],
   [g5 := V["D05_unaddressed_health_based_active"]["violations"], V["D05_unaddressed_health_based_active"]["systems"], V["D05_unaddressed_health_based_active"]["population_estimates_summed"], V["D05_unaddressed_health_based_active"]["by_rule_code"]["350"], V["D05_unaddressed_health_based_active"]["by_rule_code"]["121"]])
eq("F06 repeats", [F["F06"]["violations"], F["F06"]["systems"], F["F06"]["population_estimates_summed"], F["F06"]["every_formal_action_dated_before_period_began"]],
   [V["D06_addressed_health_based_active"][k] for k in ("violations", "systems", "population_estimates_summed", "every_formal_action_dated_before_period_began")])
eq("F07 repeats", [F["F07"]["archived_health_based_active_systems"], F["F07"]["archived_health_based_all_state_systems"], F["F07"]["resolved_health_based_active_systems"]],
   [V["D07_archived_health_based_active_systems"], V["D07_archived_health_based_all_state_systems"], V["D04_state_active_systems_by_health_and_status"]["Y|Resolved"]])
eq("F08 repeats", [F["F08"]["systems"], F["F08"]["active"], F["F08"]["active_unaddressed_health_based"], F["F08"]["at_systems"], F["F08"]["active_addressed_health_based"]],
   [V["D09_regional_primacy_systems"], V["D09_regional_active"], V["D09_regional_active_health_based_by_status"]["Unaddressed"], V["D09_regional_active_unaddressed_health_based_systems"], V["D09_regional_active_health_based_by_status"]["Addressed"]])

# law, definitions and references against the pinned files: the quotes come from the key
check_sources("law", KEY["expected_law"])
check_sources("def", KEY["expected_definitions_from_epa"])
t = text_of("ref/npdes-state-individual-permit-backlog_0.pdf")
r1 = KEY["references_checked"][0]["washington"]
rows.append(("R01 WA line in EPA state report", bool(re.search(r"10 WA %d %d %s" % (r1["universe"], r1["backlogged"], re.escape(r1["percent"])), t)), r1, "see pdf"))
rows.append(("R01 report date", "as of October 1, 2025" in t, "2025-10-01", "see pdf"))
t = text_of("ref/npdes-epa-existing-individual-permit-backlog.pdf")
r2 = KEY["references_checked"][1]["washington"]
rows.append(("R02 WA line in EPA report", bool(re.search(r"10 WA %d %d %s" % (r2["universe"], r2["backlogged"], re.escape(r2["percent"])), t)), r2, "see pdf"))

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(("ok   " if ok else "DIFF ") + item + ("" if ok else f"\n      key:     {a}\n      recount: {b}"))
print(f"\n{len(rows) - len(bad)} of {len(rows)} items match")
sys.exit(1 if bad else 0)
