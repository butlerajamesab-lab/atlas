#!/usr/bin/env python3
"""Second count of the four items key v0.2 adds, from the pinned files alone.

Reads RCW 13.34.100, 26.09.231 and 26.18.230 and the conduct commission's docket page as pinned, adds the three values to the output of
foster_care_courts_key_recount_v1.py, and writes the merged file, so that compare_key_to_recount_v1.py
can set key v0.2 beside it leaf by leaf. It shares no code with any builder.

Run:  python3 -I foster_care_courts_key_recount_v2_additions.py <pinned_inputs_dir> <recount_v1_out.json> <out_v2.json>
"""
import html
import json
import os
import re
import sys

ROOT, V1, OUT = sys.argv[1], sys.argv[2], sys.argv[3]


def squash(t):
    t = t.replace("\xa0", " ").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", t).strip()


def rcw(cite):
    t = open(os.path.join(ROOT, "law", "rcw", f"RCW_{cite}.htm"), encoding="utf-8-sig", errors="replace").read()
    t = re.sub(r"<(script|style).*?</\1>", " ", t, flags=re.S | re.I)
    t = squash(html.unescape(re.sub(r"<[^>]+>", " ", t)))
    i = t.find("RCW " + cite)
    return t[i:] if i >= 0 else t


def body(t):
    """The section's own text: from its heading to the bracketed history note that closes it."""
    m = re.search(r"\[ (?:19|20)\d\d ", t)
    return t[:m.start()] if m else t


out = json.load(open(V1))
dep = rcw("13.34.100")
notes = dep[len(body(dep)):]
out["values"]["T01_background_record"]["dependency_RCW_13.34.100"]["legislature_2017_finding_says_no_requirement_that_a_county_act"] = (
    "Although courts must be notified regarding the removal of a guardian ad litem from a county's registry pursuant to a grievance, "
    "there is no requirement that a county must act on that information" in notes and "[ 2017 c 99 s 1 .]" in notes)
a, b = body(rcw("26.09.231")), body(rcw("26.18.230"))
out["values"]["T10_who_had_a_lawyer"]["law_form_developed_by_the_administrative_office_of_the_courts"] = (
    "The administrative office of the courts in consultation with the department of social and health services, division of child support, "
    "shall develop a residential time summary report form" in b)
out["values"]["T10_who_had_a_lawyer"]["words_about_publishing_a_count_in_the_two_sections"] = len(
    re.findall(r"annual|publish|legislature|compile|transmit", a + " " + b, re.I))
dk = open(os.path.join(ROOT, "cjc", "cjc_docket.html"), encoding="utf-8-sig", errors="replace").read()
dk = squash(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", dk, flags=re.S | re.I))))
DISMISSED = ["Complaint withdrawn by complainant", "Insufficient evidence to proceed", "Lack of jurisdiction", "Left office unrelated to CJC action",
             "Legal issues not involving ethics violations", "No basis to reopen", "No Code violation found", "Unsubstantiated"]
PUBLIC = ["Admonishment", "Recommended removal to Supreme Court", "Reprimand"]
num = lambda label: int(re.search(re.escape(label) + r"\s+(\d+)", dk).group(1))
out["values"]["T15_conduct_commission_2025"]["dismissed_rows_plus_public_rows_equal_total_disposed"] = (
    sum(num(x) for x in DISMISSED + PUBLIC) == num("Total Complaints Disposed"))
out["checks"]["v2_docket_rows"] = {"dismissed": sum(num(x) for x in DISMISSED), "public": sum(num(x) for x in PUBLIC), "total_disposed": num("Total Complaints Disposed")}
out["checks"]["v2_section_text_chars"] = {"RCW 26.09.231": len(a), "RCW 26.18.230": len(b)}
with open(OUT, "w") as f:
    json.dump(out, f, indent=1, sort_keys=True)
print("added 4 values")
