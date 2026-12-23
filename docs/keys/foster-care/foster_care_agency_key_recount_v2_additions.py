#!/usr/bin/env python3
"""Second count for key v0.2 of the agency part: the four groups of totals it adds (T15 to T18).

It takes the v1 second count's output as it stands and adds the four groups. It reads the pinned pages with its
own reader (tags cut by pattern, not the parser the v1 count uses), reads the data file by column position, opens
the two dashboard pictures from inside their .zip files, and shares no code with the key's own file.

It cannot read words out of a picture. For the pictures it checks bytes, fingerprints and size, and works out from
the data file the six region rates that the key says are printed on each picture's map.

Run:  python3 -I foster_care_agency_key_recount_v2_additions.py <pinned_inputs_dir> <dashboard_read_dir> <recount_v1_output.json> <out.json>
"""
import csv
import hashlib
import html
import json
import os
import re
import struct
import sys
import zipfile
from decimal import Decimal

IN, DASH, V1, OUT = sys.argv[1:5]
R = json.load(open(V1, encoding="utf-8"))


def words(rel):
    """A page's text: scripts and styles out, tags cut, entities read, whitespace made single."""
    raw = open(os.path.join(IN, rel), encoding="utf-8", errors="replace").read()
    raw = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", raw)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).replace("\u00a0", " ").split())


def times(text, phrase):
    return len(re.findall(re.escape(phrase), text))


# ------------------------------------------------------------------ T15
ASKED = {
    "law/wac_110-30-0070.html": [
        "but not exceed beyond 90 calendar days unless",
        "The investigation is being conducted under local county protocol, per chapter 26.44 RCW; or",
        "A law enforcement agency or prosecuting attorney has determined a longer investigation period is necessary",
        "filed 4/14/26, effective 6/5/26",
        "emergent",
        "Provide an in-person response to",
        "using a risk assessment process to determine program type, risk level, and response time",
    ],
    "law/rcw_26.44.030.htm": [
        "accepted for investigation by the department",
        "under a written protocol pursuant to",
        "and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary",
        "screened in and accepted for departmental response",
        "Complete the family assessment response within 45 days of receiving the report",
        "shall notify the proper law enforcement agency within 24 hours",
        "shall notify the law enforcement agency within 72 hours",
        "face-to-face",
        "in-person",
        "in person",
        "anonymous",
        "In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency",
        "May interview children",
        "shall make reasonable efforts to learn the name, address, and telephone number of each person making a report",
        "If the department is unable to learn the information required under this subsection, the department shall only investigate cases in which",
        "The department believes there is a serious threat of substantial harm to the child",
        "The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim",
        "The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral",
        "Imminent danger, level of risk, number of previous child abuse or neglect reports",
    ],
    "law/wac_110-30_chapter.html": [
        "seventy-two hours",
        "CPS must record a report from any source alleging child abuse or neglect",
        "CPS must assess or investigate all reports of alleged child abuse or neglect that meet the definitions",
        "CPS must maintain a record of reports received that are not investigated because they do not meet the definitions",
        "CPS must investigate anonymous reports only as provided in",
        "emergent",
    ],
    "law/rcw_74.13.031.htm": [
        "quality of care being provided is within the scope of the intent of the legislature as defined in",
        "No caregiver will receive an unannounced visit through the random selection process for two consecutive years",
        "visit to that caregiver need not be unannounced",
        "The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services",
        "Within available resources, the department shall recruit",
        "providing supports to kinship caregivers including guardianship assistance payments",
        "meeting the need for nonrelative family foster homes when children cannot be placed with relatives",
    ],
    "law/usc_42_624.htm": [
        "under the responsibility of the State during a fiscal year",
        "if each such child were so visited once every month while in such care",
        "then the percentage that would otherwise apply for purposes of subsection (a) for the fiscal year shall be reduced by",
    ],
    "dcyf/policy_2310.html": [
        "within the following timeframes once intakes are received",
        "Meet with the alleged victims or identified children or youth in-person for an IFF and assess for present danger",
        "emergent",
    ],
    "dcyf/policy_4420.html": [
        "Private individual face-to-face health and safety visits at a minimum of every calendar month",
        "The first health and safety visit within seven calendar days of a child or youth",
        "initial placement or any change of placement",
        "must not conduct more than four visits per year, with no two visits occurring consecutively",
    ],
    "dcyf/policy_4260.html": [
        "Effective Date: July 1, 2024",
        "Revised Date: July 1, 2024",
        "Review Date: July 31, 2024",
    ],
    "dcyf/cw-supplemental-dashboard.html": [
        "Data Source: DCYF. (October 2026). [July 2017-June 2026]. FamLink.",
    ],
}
T15 = {}
for rel, phrases in ASKED.items():
    text = words(rel)
    T15[rel] = {q: times(text, q) for q in phrases}

chapter = words("law/wac_110-30_chapter.html")
named = re.findall(r"CPS must investigate anonymous reports only as provided in RCW 26\.44\.030\s*\((\d+)\)", chapter)
assert len(named) == 1, named
T15["the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names"] = named[0]

uses = [m.start() for m in re.finditer("emergent", chapter)]
T15["both_uses_of_emergent_in_the_chapter_are_in_the_sentence_on_time_frames"] = (
    len(uses) == 2 and all("time frames from the date and time the report was received" in chapter[max(0, u - 140):u] for u in uses))

# the body of section 0120 runs from its last heading (the first is in the list of sections) to the close of its history note
start = chapter.rfind("110-30-0120 When will CPS involve the juvenile court?")
note = chapter.find("[Statutory Authority", start)
end = chapter.find("]", note)
assert 0 <= start < note < end
T15["times_seventy_two_hours_sits_under_the_heading_of_wac_110_30_0120"] = times(chapter[start:end], "seventy-two hours")

T15["times_seventy_two_hours_appears_in_the_chapter_whatever_the_case"] = len(re.findall(r"(?i)seventy-two hours", chapter))

# which numbered subsection of the statute holds the words on being unable to learn who reported: the last "(n)" at the start of a subsection before them
statute = words("law/rcw_26.44.030.htm")
at = statute.find("If the department is unable to learn the information required under this subsection")
assert at > 0
T15["the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information"] = re.findall(r"\((\d+)\)(?:\([a-z]\))? [A-Z]", statute[:at])[-1]

T15["times_state_target_or_the_whole_word_target_appears"] = {}
for rel in ("law/wac_110-30-0070.html", "law/rcw_26.44.030.htm", "dcyf/policy_2310.html"):
    T15["times_state_target_or_the_whole_word_target_appears"][rel] = len(re.findall(r"(?i)state target|\btarget\b", words(rel)))
for rel in ("opendata/642c-ux29_rows.csv", "opendata/642c-ux29_view.json"):
    raw = open(os.path.join(IN, rel), encoding="utf-8", errors="replace").read()
    T15["times_state_target_or_the_whole_word_target_appears"][rel] = len(re.findall(r"(?i)state target|\btarget\b", raw))
R["T15_words_read_after_the_second_reading"] = T15

# ------------------------------------------------------------------ the data file, by column position
with open(os.path.join(IN, "opendata", "642c-ux29_rows.csv"), encoding="utf-8-sig", newline="") as fh:
    table = list(csv.reader(fh))
head, table = table[0], table[1:]
YEAR, MEASURE, PLACE, NUM, DEN, RATE = 0, 1, 2, 4, 6, 8
assert head[YEAR] == "year" and head[MEASURE] == "metric" and head[PLACE] == "category" and head[RATE] == "rate", head


def statewide(place):
    return not re.search(r"\d", place)


def region(place):
    return re.fullmatch(r"(?:Region )?[1-6]", place) is not None


def pick(measure, year, test):
    return [r for r in table if r[MEASURE] == measure and r[YEAR] == year and test(r[PLACE])]


def whole(cell):
    return int(Decimal(cell))


# ------------------------------------------------------------------ T16
FIRST = ["Initial Face to Face: 24 Hours", "Initial Face to Face: 72 Hours", "Initial Face to Face: Total"]
years = sorted({r[YEAR] for r in table if r[MEASURE] == FIRST[2]})
state_rows = []
for measure in FIRST:
    for y in years:
        rows = pick(measure, y, statewide)
        assert len(rows) == 1, (measure, y, len(rows))
        state_rows.append(rows[0])
under = [[r[YEAR], r[MEASURE], r[RATE]] for r in state_rows if Decimal(r[RATE]) < Decimal("95.0")]
assert len(under) == 1, under

places = sorted({r[PLACE] for r in table if r[MEASURE] == FIRST[2] and region(r[PLACE])})
assert len(places) == 6, places
adds_c = adds_r = region_years = 0
for y in years:
    for place in places:
        a, b, t = (pick(m, y, lambda p, place=place: p == place) for m in FIRST)
        assert len(a) == len(b) == len(t) == 1
        region_years += 1
        adds_c += whole(a[0][NUM]) + whole(b[0][NUM]) == whole(t[0][NUM])
        adds_r += whole(a[0][DEN]) + whole(b[0][DEN]) == whole(t[0][DEN])
left_c, left_r = [], []
for y in years:
    a, b, t = (pick(m, y, statewide)[0] for m in FIRST)
    left_c.append(whole(t[NUM]) - whole(a[NUM]) - whole(b[NUM]))
    left_r.append(whole(t[DEN]) - whole(a[DEN]) - whole(b[DEN]))
R["T16_first_contact_rows_in_detail"] = {
    "statewide_24_hours_rate_by_fiscal_year_2017_to_2026": [pick(FIRST[0], y, statewide)[0][RATE] for y in years],
    "statewide_first_contact_rate_rows": len(state_rows),
    "of_those_under_95_0": len(under),
    "the_row_under_95_0": under[0],
    "region_years": region_years,
    "region_years_where_24_hours_and_72_hours_add_to_total_compliant": adds_c,
    "region_years_where_24_hours_and_72_hours_add_to_total_required": adds_r,
    "statewide_total_less_the_two_rows_added_compliant_by_fiscal_year": left_c,
    "statewide_total_less_the_two_rows_added_required_by_fiscal_year": left_r,
    "measures_whose_name_holds_investigat": len({r[MEASURE] for r in table if "investigat" in r[MEASURE].lower()}),
}
T16 = R["T16_first_contact_rows_in_detail"]
row_2023 = pick(FIRST[0], "2023", statewide)[0]
T16["fy2023_statewide_24_hours_compliant_and_total_required"] = [whole(row_2023[NUM]), whole(row_2023[DEN])]
region_rows = [r for r in table if r[MEASURE] in FIRST and region(r[PLACE])]
low = [r for r in region_rows if Decimal(r[RATE]) < Decimal("95.0")]
T16["region_first_contact_rate_rows"] = len(region_rows)
T16["region_rows_under_95_0"] = len(low)
T16["region_rows_under_95_0_by_label"] = {m.split(": ")[1]: len([r for r in low if r[MEASURE] == m]) for m in FIRST}
T16["fiscal_years_that_hold_a_region_row_under_95_0"] = sorted({r[YEAR] for r in low})
T16["region_rows_under_95_0_in_fy2026"] = len([r for r in low if r[YEAR] == "2026"])
under_total = {}
for r in low:
    if r[MEASURE] == FIRST[2]:
        under_total[r[YEAR]] = under_total.get(r[YEAR], 0) + 1
T16["region_rows_under_95_0_under_total_by_fiscal_year"] = dict(sorted(under_total.items()))
T16["smallest_numerator_or_denominator_in_those_region_rows_is_10_or_more"] = min(min(whole(r[NUM]), whole(r[DEN])) for r in low) >= 10

# ------------------------------------------------------------------ T17
MOVES = "Placement Moves Per 1000 days in Placement:"
NAMED = ["Congregate Care", "Kinship Care", "Non-Kinship Foster Care"]
move_years = sorted({r[YEAR] for r in table if r[MEASURE] == MOVES + "All Placements"})
three, everything = {}, {}
for y in move_years:
    three[y] = sum(whole(pick(MOVES + s, y, statewide)[0][NUM]) for s in NAMED)
    everything[y] = whole(pick(MOVES + "All Placements", y, statewide)[0][NUM])
R["T17_placement_moves_against_all_placements"] = {
    "fiscal_years": len(move_years),
    "years_in_which_the_three_named_settings_moves_add_to_all_placements": len([y for y in move_years if three[y] == everything[y]]),
    "fy2025_moves_of_the_three_named_settings_added": three["2025"],
    "fy2025_moves_all_placements": everything["2025"],
}


# ------------------------------------------------------------------ T18
def picture(zip_name):
    blob = open(os.path.join(DASH, zip_name), "rb").read()
    z = zipfile.ZipFile(os.path.join(DASH, zip_name))
    names = z.namelist()
    png = z.read(names[0])
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR"
    w, h = struct.unpack(">II", png[16:24])
    return {"zip_bytes": len(blob), "zip_sha256": hashlib.sha256(blob).hexdigest(), "files_inside": len(names),
            "picture_bytes": len(png), "picture_sha256": hashlib.sha256(png).hexdigest(), "picture_width_and_height": [w, h]}


def six_rates(measure):
    rows = pick(measure, "2026", region)
    assert len(rows) == 6, (measure, len(rows))
    return sorted((r[RATE] for r in rows), key=Decimal)


one = picture("supplemental-dashboard-IFF-static-image-as-fetched.zip")
one["the_files_six_region_rates_for_first_contact_total_fy2026_sorted"] = six_rates(FIRST[2])
two = picture("agency-performance-dashboard-RateofCPSResponse-static-image-as-fetched.zip")
two["the_files_six_region_rates_for_cps_response_rate_fy2026_sorted"] = six_rates("CPS Response Rate by Population per 1000")
R["T18_dashboard_pictures"] = {"timely_cps_response": one, "cps_response_rate": two}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(R, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
print("wrote", OUT)
