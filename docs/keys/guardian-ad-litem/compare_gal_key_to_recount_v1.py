#!/usr/bin/env python3
"""Compare WA_GUARDIAN_AD_LITEM_KEY v0.1 with the independent recount output, leaf by leaf.

Run:  python3 -I compare_gal_key_to_recount_v1.py <key.json> <recount_out.json>
Exits 1 if any item differs or any of the recount's own checks is not true.
"""
import hashlib
import json
import os
import sys

KEY = json.load(open(sys.argv[1], encoding="utf-8"))
K = KEY["expected_totals"]
R = json.load(open(sys.argv[2], encoding="utf-8"))
V, C = R["values"], R["checks"]
rows = []

# The key names its input set by fingerprint. The list beside this script must be that list, and the recount
# must have read exactly those files.
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinned_inputs_gal_sha256.txt")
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

bad = [r for r in rows if not r[1]]
for item, ok, k, r in rows:
    print(("ok   " if ok else "DIFF ") + item + ("" if ok else f"\n      key:     {k}\n      recount: {r}"))
print(f"\n{len(rows) - len(bad)} of {len(rows)} items match")
sys.exit(1 if bad else 0)
