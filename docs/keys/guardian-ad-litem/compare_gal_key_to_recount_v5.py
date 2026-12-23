#!/usr/bin/env python3
"""Compare WA_GUARDIAN_AD_LITEM_KEY v0.5 with the independent recount output, leaf by leaf, and check that
v0.5 carries every v0.4 row forward.

Run:  python3 -I compare_gal_key_to_recount_v5.py <key_v0.5.json> <recount_v5_out.json> <key_v0.4.json>
Exits 1 if any item differs, any of the recount's own checks is not true, or a v0.4 row or part is missing or changed
without being listed in the key's "changes_from_v0_4".
"""
import hashlib
import json
import os
import sys

KEY = json.load(open(sys.argv[1], encoding="utf-8"))
K = KEY["expected_totals"]
R = json.load(open(sys.argv[2], encoding="utf-8"))
OLD = json.load(open(sys.argv[3], encoding="utf-8"))
V, C = R["values"], R["checks"]
rows = []

LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinned_inputs_gal_v0_5_sha256.txt")
raw = open(LIST, "rb").read()
listed = {l.split("\t")[0]: (l.split("\t")[1], int(l.split("\t")[2])) for l in raw.decode("utf-8").splitlines()[1:]}
rows.append(("inputs.pinned_list_sha256", hashlib.sha256(raw).hexdigest() == KEY["inputs"]["pinned_list_sha256"],
             KEY["inputs"]["pinned_list_sha256"], hashlib.sha256(raw).hexdigest()))
rows.append(("inputs.pinned_files", KEY["inputs"]["pinned_files"] == len(listed) == len(R["inputs"]),
             KEY["inputs"]["pinned_files"], (len(listed), len(R["inputs"]))))
rows.append(("inputs.recount_read_exactly_the_listed_files",
             listed == {p: (d["sha256"], d["bytes"]) for p, d in R["inputs"].items()}, True, "see the two lists"))


def walk(prefix, kv, rv):
    """Every leaf the key states must equal the recount's leaf at the same place, and the whole cell is compared."""
    if isinstance(kv, dict):
        if not isinstance(rv, dict):
            rows.append((prefix, False, kv, rv))
            return
        for k, v in kv.items():
            if k not in rv:
                rows.append((f"{prefix}.{k}", False, v, "(not in recount)"))
            else:
                walk(f"{prefix}.{k}", v, rv[k])
        for k in rv:
            if k not in kv:
                rows.append((f"{prefix}.{k}", False, "(not in key)", rv[k]))
    else:
        rows.append((prefix, type(kv) is type(rv) and kv == rv, kv, rv))


for t, kv in K.items():
    if t not in V:
        rows.append((t, False, "(in key)", "(not in recount)"))
    else:
        walk(t.split("_")[0], kv, V[t])
for t in V:
    if t not in K:
        rows.append((t, False, "(not in key)", "(in recount)"))
for name, val in sorted(C.items()):
    rows.append(("check " + name, val is True, True, val))

# ---- nothing from v0.4 is lost: totals identical, every row present and unchanged unless the key lists it as changed
CH = KEY["changes_from_v0_4"]
for t, ov in OLD["expected_totals"].items():
    rows.append((f"carried forward {t.split('_')[0]}", K.get(t) == ov, "same as v0.4", "differs" if K.get(t) != ov else "same"))
said = {c["id"] for c in CH["changed_rows"]}
for part in ("expected_findings", "expected_gaps_must_name", "traps_must_not_appear"):
    new = {r["id"]: r for r in KEY[part]}
    for r in OLD[part]:
        if r["id"] not in new:
            rows.append((f"carried forward {r['id']}", False, "present", "missing"))
        elif new[r["id"]] != r and r["id"] not in said:
            rows.append((f"carried forward {r['id']}", False, "unchanged or listed as changed", "changed without being listed"))
        else:
            rows.append((f"carried forward {r['id']}", True, "", ""))
    added = [r["id"] for r in KEY[part] if r["id"] not in {o["id"] for o in OLD[part]}]
    rows.append((f"added rows listed {part}", sorted(added) in [sorted(v) for v in CH["added"].values()], "listed in changes_from_v0_4", added))
for part in ("privacy_rules", "lane_rules", "leads_not_findings", "builds_on", "corrected_before_merge", "changes_from_v0_1",
             "corrected_after_second_reading", "changes_from_v0_2", "changes_from_v0_3", "scope", "key_id", "written", "written_before_run"):
    rows.append((f"carried forward {part}", KEY.get(part) == OLD.get(part), "same as v0.4", "differs" if KEY.get(part) != OLD.get(part) else "same"))
was = {c["part"]: c.get("was") for c in CH["changed_parts"]}
moved = ("pinned_list", "pinned_files", "pinned_list_sha256")
rows.append(("inputs: earlier entries unchanged", all(KEY["inputs"][k] == v for k, v in OLD["inputs"].items() if k not in moved), True, "an earlier input entry differs"))
rows.append(("inputs: old pinned list recorded", was.get("inputs") == {k: OLD["inputs"][k] for k in moved}, "old values kept", was.get("inputs")))
new_cover, old_cover = KEY["cover_page"]["must_say"], OLD["cover_page"]["must_say"]
rows.append(("cover page: only the line that counts courts differs", was.get("cover_page") == OLD["cover_page"] and len(new_cover) == len(old_cover)
             and [o for n, o in zip(new_cover, old_cover) if n != o] == [o for o in old_cover if o.startswith("The wider look tests the words of 27 courts'")],
             True, "another cover line differs"))
rows.append(("decided: earlier entries unchanged", KEY["decided"][:len(OLD["decided"])] == OLD["decided"], True, "an earlier entry differs"))
rows.append(("status: old text recorded", was.get("status") == OLD["status"], True, was.get("status")))
rows.append(("end condition: old text recorded", was.get("expected_end_condition") == OLD["expected_end_condition"], True, "not recorded"))
rows.append(("nothing deleted", CH["deleted"] == [], [], CH["deleted"]))

# the old text recorded for a changed field must be the text v0.4 really had, for the first change made to that field
seen = set()
for c in CH["changed_rows"]:
    if (c["id"], c["field"]) in seen:
        continue
    seen.add((c["id"], c["field"]))
    old = [r for part in ("expected_findings", "expected_gaps_must_name", "traps_must_not_appear") for r in OLD[part] if r["id"] == c["id"]]
    rows.append((f"old text recorded {c['id']}.{c['field']}", len(old) == 1 and old[0].get(c["field"]) == c["was"], "v0.4's text", c["was"]))

bad = [r for r in rows if not r[1]]
for item, ok, k, r in rows:
    print(("ok   " if ok else "DIFF ") + item + ("" if ok else f"\n      key:     {k}\n      recount: {r}"))
print(f"\n{len(rows) - len(bad)} of {len(rows)} items match")
sys.exit(1 if bad else 0)
