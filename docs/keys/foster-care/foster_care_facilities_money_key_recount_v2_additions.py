#!/usr/bin/env python3
"""Second count for key v0.2 of the facilities and money part: the six items added to T03, and T01 and T06 restated.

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
# ---- T01 restated: the contact page, counted from the page's own headings.
# v0.1 took "the line before a Contact: line" as an entry. That rule missed entries with no "Contact:" label and
# counted a second contact line as an entry. Here the page's h3 and h4 headings are read in order: a heading that
# names a region opens a section, and every other heading under it is one entry.
import collections
import csv
from html.parser import HTMLParser


class Headings(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.open, self.text, self.found = None, "", []

    def handle_starttag(self, tag, attrs):
        if tag in ("h3", "h4"):
            self.open, self.text = tag, ""

    def handle_endtag(self, tag):
        if tag == self.open:
            self.found.append(" ".join(self.text.replace("\xa0", " ").split()))
            self.open = None

    def handle_data(self, data):
        if self.open:
            self.text += data


hp = Headings()
hp.feed(open(os.path.join(IN, "dcyf", "cpa-contacts.html"), encoding="utf-8", errors="replace").read())
REGION = re.compile(r"^(Adoption-Only )?Child Placing Agencies Serving Region (\d)$")
by_section, here = collections.OrderedDict(), None
for h in hp.found:
    m = REGION.match(h)
    if m:
        here = ("adoption_only" if m.group(1) else "foster") + "_region_" + m.group(2)
        by_section[here] = []
    elif here and h:
        by_section[here].append(h)
plain = lambda n: " ".join(re.sub(r"\(.*?\)", "", n).split()).upper()
fos = [n for k, v in by_section.items() if k.startswith("foster") for n in v]
ado = [n for k, v in by_section.items() if k.startswith("adoption") for n in v]
tribal = [n for n in fos + ado if re.search(r"\([^)]*tribal[^)]*\)", n, re.I)]
page_text = re.sub(r"<[^>]+>", " ", open(os.path.join(IN, "dcyf", "cpa-contacts.html"), encoding="utf-8", errors="replace").read())
R["T01_placing_agency_contact_page"] = collections.OrderedDict([
    ("region_headings", sorted({k[-1] for k in by_section})),
    ("entries_by_section", collections.OrderedDict((k, len(v)) for k, v in by_section.items())),
    ("entries_foster_sections", len(fos)),
    ("entries_adoption_only_sections", len(ado)),
    ("distinct_names_foster_sections", len({plain(n) for n in fos})),
    ("distinct_names_adoption_only_sections", len({plain(n) for n in ado})),
    ("distinct_names_whole_page", len({plain(n) for n in fos + ado})),
    ("entries_marked_tribal_cpa", sum(1 for n in fos + ado if "(TRIBAL CPA)" in n.upper())),
    ("distinct_names_marked_tribal_cpa", len({plain(n) for n in fos + ado if "(TRIBAL CPA)" in n.upper()})),
    ("entries_whose_brackets_hold_the_word_tribal", len(tribal)),
    ("distinct_names_whose_brackets_hold_the_word_tribal", len({plain(n) for n in tribal})),
    ("times_license_number_or_capacity_appear", len(re.findall(r"(?i)license number|license #|capacity", page_text))),
])

# ---- T06 restated with the page names counted above
SEVEN = ["Behavior Rehabilitation Services", "Child Placing Agency (CPA)", "Special CPA Group Receiving Care", "Emergent Placement Services",
         "In-State Intensive Residential Child Specific", "Out of State Intensive Residential Child Specific", "Medically Fragile Youth Services"]
DROP = {"INC", "LLC", "THE", "SPC", "PS"}


def simple(n):
    n = re.sub(r"\(.*?\)", "", n).upper().replace("&", " AND ")
    return " ".join(w for w in re.sub(r"[^A-Z0-9 ]", "", n).split() if w not in DROP)


f24 = [p for p in glob.glob(os.path.join(IN, "des", "agency_contracts_fy2024_*_agency307.csv"))]
assert len(f24) == 1
rows = [r for r in csv.DictReader(open(f24[0], encoding="utf-8"))
        if r["purpose_of_the_contract"].startswith("NB ") and r["purpose_of_the_contract_1"].strip() in SEVEN]
pn, rn = {simple(n) for n in fos + ado}, {simple(r["contractor_name_search_for"]) for r in rows}
R["T06_name_only_matches"] = collections.OrderedDict([
    ("contact_page_names_after_simplifying", len(pn)),
    ("fy2024_placement_contractor_names_after_simplifying", len(rn)),
    ("names_on_both", len(pn & rn)),
    ("rule", R["T06_name_only_matches"]["rule"]),
])
open(OUT, "w", encoding="utf-8").write(json.dumps(R, indent=1, ensure_ascii=False) + "\n")
