#!/usr/bin/env python3
"""Compare WA_FOSTER_CARE_COURTS_KEY v0.1 with the independent recount output, item by item.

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


def walk(prefix, kv, rv):
    """Every leaf the key states must equal the recount's leaf at the same place."""
    if isinstance(kv, dict):
        for k, v in kv.items():
            if not isinstance(rv, dict) or k not in rv:
                rows.append((f"{prefix}.{k}", False, v, "(not in recount)"))
            else:
                walk(f"{prefix}.{k}", v, rv[k])
    else:
        eq(prefix, kv, rv)


JOINT = {"Asotin, Garfield and Columbia": 3, "Klickitat/Skamania": 2, "Pacific/Wahkiakum": 2}
for t, kv in K.items():
    kv = dict(kv)
    if t == "T07_dependency_filings":
        eq("T07.counties_sum_to_statewide", kv.pop("counties_sum_to_statewide"), C["T07_counties_sum_to_statewide"])
    if t == "T08_court_staffing":
        eq("T08.courts_sum_to_statewide_judges", kv.pop("courts_sum_to_statewide_judges"), C["T08_courts_sum_to_statewide_judges"])
        eq("T08.counties_those_nine_courts_cover", kv.pop("counties_those_nine_courts_cover"),
           sum(JOINT.get(c, 1) for c in V[t]["courts_with_one_judge_and_no_full_time_commissioner"]))
    if t == "T17_local_rules":
        per = V[t]["per_file"]
        eq("T17.readable_files", kv.pop("readable_files"), sum(1 for d in per.values() if d["text_chars"] >= 1000))
        eq("T17.readable_files_without_that", kv.pop("readable_files_without_that"),
           sorted(f for f, d in per.items() if d["text_chars"] >= 1000 and d["mentions_within_300_chars_of_grievance_or_complaint"] == 0))
    walk(t.split("_")[0], kv, V[t])

eq("T02 every section is 0", [0] * 10, [V["T02_no_bar"]["sentences_joining_criminal_history_to_a_bar_or_removal"][c] for c in K["T02_no_bar"]["sections_read"]])
eq("T09 contributor columns exist (so names must be kept out)", True, C["T09_columns_hold_contributor_names"])
eq("T09 no county value outside the 39", [], V["T09_judicial_campaign_money"]["county_values_not_in_the_39"])
eq("T09 offices sum to all rows", K["T09_judicial_campaign_money"]["rows_all_judge_offices"], sum(V["T09_judicial_campaign_money"]["rows_by_office"].values()))
eq("T09 counties with and without rows make 39", 39, V["T09_judicial_campaign_money"]["superior_court_counties_with_rows"] + len(V["T09_judicial_campaign_money"]["counties_of_39_with_no_superior_court_rows"]))
eq("T10 body percentages sum to 100", 100.0, round(sum(V["T10_who_had_a_lawyer"]["body_pct"].values()), 1))
eq("T10 summary box percentages sum to 100", 100.0, round(sum(V["T10_who_had_a_lawyer"]["summary_box_pct"].values()), 1))
eq("T10 the two sets differ", True, V["T10_who_had_a_lawyer"]["body_pct"] != V["T10_who_had_a_lawyer"]["summary_box_pct"])
eq("T17 files cover 32 counties and 6 courts are off-site", (32, 6), (V["T17_local_rules"]["counties_those_files_cover"], len(V["T17_local_rules"]["courts_linked_to_a_county_site_instead"])))

bad = [r for r in rows if not r[1]]
for item, ok, k, r in rows:
    print(("ok   " if ok else "DIFF ") + item + ("" if ok else f"\n      key:     {k}\n      recount: {r}"))
print(f"\n{len(rows) - len(bad)} of {len(rows)} items match")
sys.exit(1 if bad else 0)
