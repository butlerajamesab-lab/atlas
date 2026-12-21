#!/usr/bin/env python3
"""Compare WA_TRIBAL_HEALTH_ICWA_KEY v0.1 with the independent recount output, item by item.

Run:  python3 -I compare_key_to_recount_v1.py <key.json> <recount_out.json>
Exits 1 if any item differs.
"""
import json
import sys

K = json.load(open(sys.argv[1]))["expected_totals"]
R = json.load(open(sys.argv[2]))
V, C = R["values"], R["checks"]
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


t1 = K["T01_sample"]
eq("T01 statewide", t1["statewide"], V["T01_sample"]["statewide"])
eq("T01 regions", t1["regions"], {r: v["total"] for r, v in V["T01_sample"]["regions"].items()})
eq("T01 regions sum", t1["regions_sum_to_statewide"], C["T01_regions_sum_to_statewide"])
eq("T01 window", t1["review_window"], V["T01_review_window"])
eq("T01 table1 rows", t1["table1_rows"], V["T01_table1_rows"])
eq("T01 table1 small rows", t1["table1_rows_with_1_to_3_children"], V["T01_table1_rows_with_1_to_3"])

t2 = K["T02_questions"]
eq("T02 question count", t2["question_count"], V["T02_question_count"])
eq("T02 Q18 N/A", V["T02_questions"]["18"]["statewide"] is None and all(r is None for r in V["T02_questions"]["18"]["regions"]), True)
eq("T02 statewide cells", t2["statewide"], {f"Q{q}": d["statewide"] for q, d in V["T02_questions"].items() if d["statewide"] is not None})
eq("T02 single-case cells", sorted(t2["single_case_cells"]), V["T02_single_case_cells"])
eq("T02 inconsistencies", [(i["question"], i["statewide_printed"], i["regions_sum"], i["printed_pct"]) for i in t2["source_inconsistencies"]],
   [(i["question"], i["statewide_printed"], i["regions_sum"], i["printed_pct"]) for i in V["T02_source_inconsistencies"]])
eq("T02 printed pct follows regions sum", [True, True], [i["printed_pct_matches_regions_sum"] for i in V["T02_source_inconsistencies"]])
eq("T02 no other pct mismatch", [6, 14], V["T02_printed_pct_mismatch"])

t3 = K["T03_authority"]
eq("T03 law-cited questions", sorted(int(q[1:]) for q in t3["law_cited_by_dcyf"]), V["T03_law_cited_questions"])
eq("T03 law cited per question", {q: v.split(" ")[0] + " " + v.split(" ")[1] for q, v in t3["law_cited_by_dcyf"].items()},
   {f"Q{q}": "RCW " + V["T03_authority"][str(q)]["rcw_cited"][0] for q in V["T03_law_cited_questions"]})
eq("T03 policy-only questions", sorted(int(q[1:]) for q in t3["dcyf_policy_only"]),
   sorted(set(range(1, 29)) - set(V["T03_law_cited_questions"])))

t4 = K["T04_review_record"]
yrs = V["T04_review_years"]
eq("T04 years", t4["review_years"], yrs)
eq("T04 longest gap", t4["longest_gap_years"], max(b - a for a, b in zip(yrs, yrs[1:])))
eq("T04 not comparable", t4["dcyf_says_not_comparable"], V["T04_not_comparable_statement"])
eq("T04 cites 13.38.190", t4["dcyf_cites_rcw_13_38_190"], V["T04_cites_rcw_13_38_190"])

t5 = K["T05_cms"]
for a, b in [("hgi_rows", "T05_hgi_rows"), ("hgi_tribal_national", "T05_hgi_tribal_national"),
             ("pos_active_control_10_national", "T05_pos_active_control_10_national"), ("hgi_only", "T05_hgi_minus_pos"),
             ("wa_hgi_tribal", "T05_wa_hgi_tribal"), ("wa_hgi_federal", "T05_wa_hgi_federal"),
             ("wa_pos_control_05_or_10_active", "T05_wa_pos_control_05_or_10_active")]:
    eq(f"T05 {a}", t5[a], V[b])
eq("T05 pos_only", t5["pos_only"], V["T05_pos_minus_hgi"])

t6 = K["T06_bia_copy_office_for_wa"]
eq("T06 copy office", {k: t6[k] for k in ("paragraph", "states", "office", "address")}, V["T06_wa_copy_to"])
eq("T06 registered or certified", True, V["T06_cfr_23_11a_registered_or_certified"])

eq("T07 form", K["T07_hca_map"]["form"], V["T07_hca_form"])
eq("T07 labels present", True, all(V["T07_hca_labels_present"].values()))

t8 = K["T08_lighthouse_icwa_points"]
eq("T08 points by rule", {"narrow": t8["narrow_rule"], "wide": t8["wide_rule"]}, V["T08_lighthouse_icwa_points"])
eq("T08 WA/OR/ID zero", [t8["in_wa_or_id_every_rule"]], V["T08_lighthouse_wa_or_id_points_every_rule"])
eq("T08 Portland zero", [t8["mention_portland_every_rule"]], V["T08_lighthouse_portland_points_every_rule"])

t9 = K["T09_federal_register"]
fr = V["T09_agent_list"]
eq("T09 agent list", t9["agent_list"], f'{fr["citation"]} ({fr["publication_date"]}, pp. {fr["pages"]})')
eq("T09 pdf pages", t9["agent_list_pdf_pages"], V["T09_agent_list_pdf_pages"])
eq("T09 image pages", t9["agent_list_image_pages"], V["T09_agent_list_image_pages"])
eq("T09 2025 list is text", True, V["T09_2025_list_is_text"])
eq("T09 tribal entities list", t9["tribal_entities_list"], V["T09_tribal_entities_list_cite"])

t11 = K["T11_law_text"]
for a, b in [("rcw_13_38_certified", "T11_rcw_certified"), ("rcw_070_agent_as_published_in_fr", "T11_rcw_070_agent_as_published_in_fr"),
             ("rcw_070_ten_days", "T11_rcw_070_ten_days"), ("usc_1912a_ten_days", "T11_usc_1912a_ten_days"),
             ("usc_1915c_tribe_order", "T11_usc_1915c_tribe_order"), ("rcw_180_4_tribe_order", "T11_rcw_180_4_tribe_order"),
             ("rcw_130_is_qew_section", "T11_rcw_130_is_qew_section"), ("rcw_190_monitoring_duty", "T11_rcw_190_monitoring"),
             ("rcw_has_24_hours", "T11_rcw_has_24_hours"), ("cfr_has_24_hours", "T11_cfr_has_24_hours")]:
    eq(f"T11 {a}", t11[a], V[b])
eq("T11 key's QEW references exist (1912(e), 23.122)", True, V["T11_usc_1912e_qew"] and V["T11_cfr_23_122_is_qew"])

t12 = K["T12_dcyf_citation_error"]
eq("T12 13.39.130 times", t12["guide_cites_rcw_13_39_130_times"], V["T12_guide_cites_rcw_13_39_130"])
eq("T12 chapter 13.39 exists", t12["rcw_13_39_exists"], V["T12_rcw_13_39_exists"])
eq("T12 guide revised", t12["guide_revised"], V["T12_guide_revised"])

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(("PASS " if ok else "FAIL ") + item + ("" if ok else f"\n   key:     {a}\n   recount: {b}"))
print(f"{len(rows) - len(bad)} of {len(rows)} items match")
sys.exit(1 if bad else 0)
