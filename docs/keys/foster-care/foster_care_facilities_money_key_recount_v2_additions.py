#!/usr/bin/env python3
"""Second count for key v0.2 of the facilities and money part: the six items added to T03.

It reads the 39 pinned sections of chapter 74.15 RCW with its own reader, takes the v1 second count's output as it
stands, adds the six items, and writes the v2 output. It shares no code with the key's own file.

Run:  python3 -I foster_care_facilities_money_key_recount_v2_additions.py <pinned_inputs_dir> <recount_v1_output.json> <out.json>
"""
import glob
import html
import json
import os
import re
import sys

IN, V1, OUT = sys.argv[1:4]
R = json.load(open(V1, encoding="utf-8"))


def own_words(path):
    """The section's own text: tags out, entities read, whitespace made single, cut where the notes begin."""
    raw = open(path, encoding="utf-8", errors="replace").read()
    raw = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", raw)
    plain = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return " ".join(plain.split()).split(" NOTES:")[0]


sections = {}
for p in sorted(glob.glob(os.path.join(IN, "law", "rcw_74.15.*.htm"))):
    sec = os.path.basename(p)[len("rcw_74.15."):-len(".htm")]
    if sec.isdigit():
        sections[sec] = own_words(p)
assert len(sections) == R["T03_licensing_chapter"]["of_those_pinned"], len(sections)


def times(word):
    return sum(len(re.findall(r"(?i)\b" + word, t)) for t in sections.values())


def where(word):
    return sorted(s for s, t in sections.items() if re.search(r"(?i)\b" + word, t))


T = R["T03_licensing_chapter"]
T["word_list"] = times("list")
T["sections_with_list"] = where("list")
T["s040_list_is_a_list_of_applicants"] = "The department shall maintain a list of applicants through which placement may be undertaken" in sections["040"]
T["s325_listed_is_about_criteria"] = "criteria as listed in subsection (2) of this section" in sections["325"]
T["word_public"] = times("public")
T["sections_with_public"] = where("public")
open(OUT, "w", encoding="utf-8").write(json.dumps(R, indent=1, ensure_ascii=False) + "\n")
