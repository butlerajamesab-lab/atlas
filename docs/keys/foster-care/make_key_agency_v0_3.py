#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_AGENCY_KEY_v0.3.json from v0.2 and the changes typed below.

v0.2 was merged on Alexander's word on 2026-12-23 (09:50 UTC). It gives the first contact rates as the department's
open data file prints them. On 2026-12-23 the lane went back to the department's yearly reports to the Legislature
and found lower rates there for the same measure and the same years. Alexander said yes to correcting those numbers
in the key while the rest of the lane stays paused (2026-12-24, 03:59 UTC). That is the only thing v0.3 changes.

No count in v0.2 changes. Nothing in v0.2 is removed; v0.2 stays in this folder as merged. Where a line of v0.2 is
reworded, the old line is replaced here and the change is listed under changed_since_v0_2.

A second reader read the six reports before opening the first draft of this version and found eight points of wording
or missing text. Each was checked against the pages and each one held; they are in this version, listed under
second_reading_of_v0_3.

This script reads no source file: every value is typed. The rates in the five yearly reports were read from the
pages' text and again by eye from pictures of the pages.
The second count is foster_care_agency_key_recount_v3_additions.py, which shares no code with this file.

Run:  python3 -I make_key_agency_v0_3.py <out.json>
"""
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(here, "WA_FOSTER_CARE_AGENCY_KEY_v0.2.json"), encoding="utf-8"))


def by_id(rows, rid):
    hits = [r for r in rows if r["id"] == rid]
    assert len(hits) == 1, (rid, len(hits))
    return hits[0]


def swap(lines, starts_with, new):
    """Replace the one line that starts with the given words."""
    hits = [i for i, line in enumerate(lines) if line.startswith(starts_with)]
    assert len(hits) == 1, (starts_with, len(hits))
    lines[hits[0]] = new


K["key_version"] = "0.3"
K["written_v0_3"] = "2026-12-24"
K["status"] = ("answer key for the Washington proof set of the foster care lane, agency part: the department's own published performance record, "
               "set beside the law, the rule and the department's policies. v0.2 was merged on Alexander's word on 2026-12-23 (09:50 UTC). "
               "v0.3 corrects one thing: first contact. The department's yearly reports to the Legislature print lower first contact rates than its "
               "data file for the same years, and v0.2 gave the file's rates alone. No count in v0.2 changes. "
               "A packet was built from v0.2 and never placed; it is to be built again from this key before it is used. "
               "It does not change the courts key (v0.2) or the facilities and money key (v0.2).")
K["decided"] += [
    {"when": "2026-12-23T09:49Z", "who": "Alexander (in the thread)",
     "what": "Merge the agency answer key v0.2 (Atlas pull request 226).", "his_words": "Merge."},
    {"when": "2026-12-23T10:16Z", "who": "Alexander (project chat)",
     "what": "All work in this lane is paused until every thread is aligned.", "paraphrase": True},
    {"when": "2026-12-24T03:59Z", "who": "Alexander (in the thread)",
     "what": "Yes to the lane's question: may it correct the first contact numbers in the key while the rest of the lane stays paused, "
             "with the change shown to him before any merge.", "his_words": "Of course."},
]

# ---------------------------------------------------------------- sources
K["pinned_inputs"]["first_contact_reports"] = {
    "folder": "foster-care-lane/wa-agency-2026-12-v1/first-contact-reports/",
    "files": 6,
    "what": "five yearly quality assurance reports (fiscal years 2021 to 2025) and the department's 2025 Annual Progress and Services Report, all from dcyf.wa.gov",
    "receipt": "RECEIPT-first-contact-reports.tsv",
    "fetched": "2026-12-24 at 04:01 to 04:03 UTC, after key v0.2 was merged",
}
K["scope"]["this_version"] += ("; and, for first contact only, the department's five yearly quality assurance reports for fiscal years 2021 to 2025 "
                               "and one section of its 2025 Annual Progress and Services Report")
K["scope"]["later_versions"] += "; the other measures the yearly reports print, set beside the file"

# ---------------------------------------------------------------- totals
T = K["expected_totals"]
T["T19_first_contact_in_the_yearly_reports_and_the_file"] = {
    "by_fiscal_year": {
        # report rate, file rate, file rate less report rate in points
        "2021": {"24 Hours": ["98.1", "98.1", "0.0"], "72 Hours": ["98.5", "98.4", "-0.1"]},
        "2022": {"24 Hours": ["96.5", "96.6", "0.1"], "72 Hours": ["97.8", "97.9", "0.1"]},
        "2023": {"24 Hours": ["81.3", "94.6", "13.3"], "72 Hours": ["89.4", "96.8", "7.4"]},
        "2024": {"24 Hours": ["80.4", "95.0", "14.6"], "72 Hours": ["90.3", "97.5", "7.2"]},
        "2025": {"24 Hours": ["80.8", "95.8", "15.0"], "72 Hours": ["91.2", "98.0", "6.8"]},
    },
    "state_target_as_printed": {
        "2021": ["> 98.5%", "> 97%"], "2022": ["> 98.5%", "> 97%"],
        "2023": ["> 95%", "> 95%"], "2024": ["> 95%", "> 95%"], "2025": ["> 95%", "> 95%"],
    },
    "times_the_counting_note_appears": {"2021": 0, "2022": 0, "2023": 1, "2024": 1, "2025": 1},
    "pages_in_each_report": {"2021": 8, "2022": 6, "2023": 7, "2024": 7, "2025": 7},
    "yearly_report_rates_for_2023_to_2025_and_how_many_are_under_95": [6, 6],
    "file_total_rate": {"2023": "96.0", "2024": "96.7"},
}
T["T20_first_contact_calendar_2023_in_the_2025_federal_report"] = {
    # State column only: count, percent as printed
    "CPS-FAR": {"total": 27431, "within": [24282, "88.5"], "attempted": [2229, "8.1"], "late_or_none": [912, "3.3"]},
    "CPS-Investigation": {"total": 21159, "within": [17728, "83.8"], "attempted": [2513, "11.9"], "late_or_none": [905, "4.3"]},
    "CPS-Risk Only": {"total": 6937, "within": [5197, "74.9"], "attempted": [1162, "16.8"], "late_or_none": [573, "8.3"]},
    "three_types_added": {"total": 55527, "within": 47207, "attempted": 5904, "late_or_none": 2390,
                          "total_less_the_three_rows": 26},
    "worked_out_percent_of_total": {"within": "85.0", "attempted": "10.6", "within_and_attempted": "95.6"},
    "case_review_calendar_2023": [101, 116, "87"],
    "case_review_percent_of_delays_beyond_the_agencys_control": "32",
    "within_timeframe_as_printed_on_pdf_page_274": {"FAR": "92.2", "Investigation": "89.7", "Risk Only": "84.9"},
    "rate_of_incomplete_timely_iffs_as_printed_on_pdf_page_16": {"Investigations": "9.6", "Risk-Only": "14.1"},
    "pages_in_the_report": 412,
}
T["T21_first_contact_report_files"] = {
    "files": 6,
    "receipt_sha256": "e7cacc0fae7c46196c755820b459b49bc237df1f029b02afc7a59dd87d9c9a6b",
    "bytes_and_sha256": {
        "2020cw-qa.pdf": [505178, "d169ac9bfc3ce84da80720cd74e0fdef8d325c4159b2d9b36e59c9f7cc57a8e3"],
        "2025APSR.pdf": [9184331, "5737e39fcad708b23b98f4e52090cba7e100b8d56e3ec1a7b4a8817485b2b969"],
        "CW-QualityAssurance-2025.pdf": [574944, "322e77ff8b44755de04c9dd4425235fe4dba3e90e309f78ce4c47eeb88fee2ab"],
        "CWAnnualQAReport-2023.pdf": [545938, "cbe945fb4a629e7d8537b883d41263c6d75dc17a508bc8ac60305d7cb36844de"],
        "CWQualityAssurance-FY24.pdf": [634479, "e371e36dd1c87bd2d8a4eb7188bd14312d3f33d129cddbd2b25d123fc9298592"],
        "QualityAssuranceLegislativeReportFY2022.pdf": [496538, "596854c338abe800044a528cb10530c72aba7f128d5cb7d4260da9c1efa4b79c"],
    },
}

# ---------------------------------------------------------------- F01
F = K["expected_findings"]
f01 = by_id(F, "F01")
f01["title"] = ("After a report: the rule says 24 hours and 72 hours; the department's file counts what it calls compliant, "
                "and its yearly reports print lower rates")
swap(f01["must_say"], "the file does not define 'Compliant'",
     "the file does not define 'Compliant' or 'Total Required'; it does not say whether one unit is a report, a child or a visit, or whether an attempt, an extension "
     "or an exception counts as compliant; the department's yearly reports to the Legislature print lower first contact rates for fiscal years 2023, 2024 and 2025, "
     "and their 24-hour line carries a note that extensions and attempted contacts are no longer counted as compliant (F12)")
swap(f01["must_say"], "the same picture draws a line labeled 'State Target 95% or greater'",
     "the same picture draws a line labeled 'State Target 95% or greater' on both of its charts, across all ten fiscal years; the picture does not say where that target "
     "comes from or for which years it applied, and it is not in the rule, the statute, policy 2310 or the data file as read; the department's yearly reports print it as "
     "'> 95%' for fiscal years 2023, 2024 and 2025, and print other targets for 2021 and 2022: '> 98.5%' for emergent and '> 97%' for non-emergent referrals")
swap(f01["must_say"], "the file's State Wide rate for 24 Hours reads 94.6",
     "the file's State Wide rate for 24 Hours reads 94.6 for fiscal year 2023 (19,149 of 20,247), which is under 95; the other 29 State Wide first contact rates in the "
     "file, three labels over 10 years, read 95.0 or more; that is the file's count only: the department's yearly reports print rates under 95 on both measures in each of fiscal years 2023, 2024 and 2025, "
     "81.3, 80.4 and 80.8 for 24 hours and 89.4, 90.3 and 91.2 for 72 hours (F12)")
swap(f01["must_say"], "that count is of State Wide rows only",
     "that count is of State Wide rows only; the file's 180 region rows for first contact hold 11 that read under 95.0: 9 under the 24 Hours label, in fiscal years 2023 to 2026 "
     "(2 of them in 2026), and 2 under Total, both in 2023; no region is named here; this too is the file's count, and the yearly reports print no region rates to set beside it")
f01["must_say"].append(
    "every first contact rate from the file is printed as the file's 'Compliant Rate'; for fiscal years 2021 to 2025 the yearly report's rate for the same year is printed beside it; "
    "for fiscal years 2017 to 2020 and 2026 no yearly report was read, and the page says so")

# ---------------------------------------------------------------- F12
F.append({
    "id": "F12",
    "title": "Since fiscal year 2023 the department has published two different first contact rates for the same years",
    "kind": "the department's record against its own record",
    "edition": "public",
    "duty_holder": "Department of Children, Youth, and Families",
    "law": ["WAC 110-30-0070(1)(a)(ii)"],
    "facts": {
        "24 hours, yearly report then data file: 2021, 2022, 2023, 2024, 2025": [["98.1", "98.1"], ["96.5", "96.6"], ["81.3", "94.6"], ["80.4", "95.0"], ["80.8", "95.8"]],
        "72 hours, yearly report then data file: 2021, 2022, 2023, 2024, 2025": [["98.5", "98.4"], ["97.8", "97.9"], ["89.4", "96.8"], ["90.3", "97.5"], ["91.2", "98.0"]],
        "data file, 24 Hours, compliant and total required: 2023, 2024, 2025": [[19149, 20247], [18263, 19224], [19763, 20640]],
        "data file, 72 Hours, compliant and total required: 2023, 2024, 2025": [[36657, 37877], [35894, 36804], [37478, 38249]],
        "calendar year 2023, federal report, three kinds of case added: total, within timeframe, attempted within timeframe, late or none or attempted": [55527, 47207, 5904, 2390],
        "calendar year 2023, worked out from those counts: within timeframe; within and attempted together": ["85.0", "95.6"],
        "calendar year 2023, case review: timely, reviewed, percent as printed": [101, 116, "87"],
    },
    "must_say": [
        "the rule read is the text in effect on the day it was saved, effective June 5, 2026; fiscal years 2021 to 2025 fall under earlier text, which was not read",
        "the yearly rates are from the department's Annual Quality Assurance Reports for fiscal years 2021 to 2025, which cite RCW 43.216.022 and RCW 74.13.260; "
        "the file's rates are its State Wide 'Compliant Rate' rows; both rates are printed for every year, side by side, in the same size",
        "for fiscal years 2021 and 2022 the two sources are within 0.1 of a point of each other on both measures; for 2023, 2024 and 2025 the file reads higher by "
        "13.3, 14.6 and 15.0 points for 24 hours and by 7.4, 7.2 and 6.8 points for 72 hours",
        "from the report for fiscal year 2023 on, the 24-hour line reads 'Children in emergent reports seen within 24 hours' and carries the note '(As of 12/2022, time extensions and "
        "attempted contacts are no longer counted as compliant)'; the 72-hour line reads 'Children in non-emergent reports seen within 72 hours' and carries no such note; "
        "the reports for 2021 and 2022 call the lines 'Timely response in emergent referrals' and 'Timely response in non-emergent referrals'",
        "the yearly report's 24-hour rate goes from 96.5 for fiscal year 2022 to 81.3 for 2023, the year the counting changed; the two are not counted the same way, "
        "so the change between them is not a measure of how practice changed; the same holds for 72 hours, "
        "which goes from 97.8 to 89.4; fiscal year 2023 began in July 2022, five months before the change, and the report does not say how those months were counted",
        "the state target the reports print also changes with fiscal year 2023, from '> 98.5%' for emergent and '> 97%' for non-emergent to '> 95%' for both; the reports do not say why",
        "the department's 2025 Annual Progress and Services Report, dated June 30, 2024, says of January to May 2023 that 'the data appears to show that timeliness of IFF's was "
        "significantly reduced. This is erroneous as prior to the elimination of extensions the data showed children who were seen within the timeframes and cases where an extension "
        "was entered as compliant. The data now shows the children who were seen within the timeframe.' IFF is the initial face-to-face contact",
        "the same report compares case reviews with 'administrative data from FamLink', the department's case system, before extensions were removed: 'without the extensions factored in, the data looked "
        "nearly identical. When extensions were included, the data looked very different which was deceiving to staff and leadership. "
        "This led staff and leadership to believe there were a higher percentage of timely face-to-face visits with alleged victims happening than what was occurring'; and that "
        "'In December 2022, a policy memo was issued that eliminated IFF extensions for CW staff'. CW is child welfare. Those words are about extensions, not attempts, and the page does not mention the public data file",
        "the same report lists the 'CW Management Dashboard' as modified in Apr-23: 'Update IFF performance measure to not include extensions or attempted IFFs as compliance as of December 2022, "
        "per new memo on practice change'; that is one named internal dashboard, and nothing read says whether the public data file was changed the same way",
        "the same report has a table for calendar year 2023, 'Timeliness of IFF's by Case Type and Region'; for the State it prints, for CPS-FAR, 27,431 with 24,282 (88.5%) within timeframe, "
        "2,229 (8.1%) attempted within timeframe and 912 (3.3%) under 'Late IFF/No or Attempted IFF'; for CPS-Investigation, 21,159 with 17,728 (83.8%), 2,513 (11.9%) and 905 (4.3%); "
        "for CPS-Risk Only, 6,937 with 5,197 (74.9%), 1,162 (16.8%) and 573 (8.3%)",
        "added together by the lane, that is 47,207 within timeframe and 5,904 attempted within timeframe, of 55,527: 85.0 percent, and 95.6 percent with the attempts; "
        "the three rows add to 26 fewer than the totals, and the report does not say why; it does not say whether one unit is a report, a child or a visit",
        "that table is split by kind of case, not by 24 and 72 hours, so neither figure can be set against one line of the yearly report; the nearest rates in the data file are its Total rows, "
        "96.0 for fiscal year 2023 and 96.7 for 2024, which are near 95.6 and not equal to it; that the file's 24 Hours rate for fiscal year 2026 also reads 95.6 is a coincidence",
        "the same report prints other calendar year 2023 figures, naming the same source: 'FAR intakes were completed within timeframes at 92.2%, Investigation intakes at 89.7% and Risk Only "
        "Intakes at 84.9%', where its table prints 88.5, 83.8 and 74.9; the report does not say why they differ (G23)",
        "the same report prints a separate review of case files for calendar year 2023: 101 of 116, 87%, for 'Timeliness of Initiating Investigations of Reports of Maltreatment'; "
        "it says the data after the change 'is more consistent with the CCRT sample data'; that review is a sample of cases, not all of them",
        "on why contact was late, the same report says that in 32% of the delayed cases in that review the reason was beyond the agency's control, which 'can include an inability to locate the "
        "alleged victim or victims despite multiple attempts at various locations'; it also says of 24-hour intakes that 'the caseworker made multiple attempts in the first 24 hours, however, "
        "did not continue these attempts'; that 32% is a share of a small number of cases, and the count is left out because this packet prints no number under 10; the two statements are printed together",
        "the lane's reading, which the department has not stated: since December 2022 the data file appears to go on counting as compliant contacts the yearly report no longer counts, "
        "such as attempts; it rests on the two sources agreeing before the change and not after it, on the report's own note, and on the calendar year 2023 table, where seen and attempted "
        "together come near the file's rates; other explanations are possible, and the department can say which is right",
        "the yearly reports name the department's Agency Performance Page (the 2021 report calls it the Agency Performance Dashboard), whose metrics they say are updated annually, so that 'results may vary slightly'; the data file is titled 'CW Agency Performance Dashboard Summary Data'; "
        "none of the publications read explains a difference of 6.8 to 15.0 points",
        "the dashboard picture saved on 2026-12-23 labels its axis 'Percent Seen in Timeframe', and its six region rates for fiscal year 2026 are the data file's; "
        "no yearly report for fiscal year 2026 was found to set beside them",
        "a rate of 80.8 does not mean the other children were never seen: the measure is whether contact was made within 24 hours, and the yearly reports do not say what happened after that",
        "nothing here says which rate is right, why both are published, or that anyone meant to mislead",
    ],
})

# ---------------------------------------------------------------- gaps
G = K["expected_gaps_must_name"]
by_id(G, "G01")["gap"] = (
    "The definitions of the measures are in the department's two dashboards on public.tableau.com. A script could reach one picture of each, the first tab only: "
    "'Timely CPS Response' and 'CPS Response Rate'. The other tabs, each dashboard's Notes tab and the page behind each 'Info' button, which the pictures say holds "
    "how the measure is calculated, were not read. The first picture's map scale is labeled 'Compliance'. What the data file counts as compliant was not read anywhere; "
    "what the yearly reports count is in F12. What 'Months Required', a placement move, recurrence and maltreatment in out-of-home care mean was not read.")
by_id(G, "G02")["gap"] = (
    "The procedures for policies 2310, 4420, 2200 and 4260 are on the department's intranet, as each policy page says. The yearly reports say extensions and attempted "
    "contacts stopped counting as compliant as of 12/2022, and the 2025 Annual Progress and Services Report says a policy memo discontinued extensions for its child welfare "
    "CPS cases while its licensing division kept some. It dates the memo to December 2022. The memo itself was not found or read, and neither were the rules for what counts as an attempt or an exception.")
by_id(G, "G07")["gap"] = (
    "The file does not say what happened where a first contact or a monthly visit was not counted, or why. For first contact in calendar year 2023 only, "
    "the 2025 Annual Progress and Services Report splits the count into within timeframe, attempted within timeframe, and late, none or attempted (F12).")
by_id(G, "G18")["gap"] = (
    "What document set the 95 percent state target for first contact, and when. The yearly reports say 'State targets are established by DCYF to set a standard for performance' "
    "and print '> 95%' for fiscal years 2023 to 2025, after '> 98.5%' and '> 97%' for 2021 and 2022; the dashboard's line reads '95% or greater'. "
    "The target is not in the rule, the statute, policy 2310 or the data file, and why it changed is not said in what was read.")
G += [
    {"id": "G20", "gap": "No publication read says how the data file counts an attempted contact or an extension after December 2022, or why its rates and the yearly reports' "
                         "rates part from fiscal year 2023 on. The 2025 Annual Progress and Services Report says one internal dashboard, the CW Management Dashboard, stopped counting them, and that 'Administrative data reports were updated to indicate if the child had been seen or not seen'; "
                         "it does not mention the public file. The department holds that answer."},
    {"id": "G21", "gap": "The yearly reports print first contact as rates only, with no counts behind them, so they cannot be recounted. Reports for fiscal years 2017 to 2020 were not looked for, "
                         "none was found for 2026, and RCW 43.216.022 and RCW 74.13.260, which the reports cite, were not read for this key."},
    {"id": "G22", "gap": "The yearly reports print seven more measures. They were not set beside the file in this version, so nothing here says the file and the reports agree on them."},
    {"id": "G23", "gap": "The 2025 Annual Progress and Services Report prints two sets of calendar year 2023 figures from the same named source: 88.5, 83.8 and 74.9 percent within timeframe in its table, "
                         "and 92.2, 89.7 and 84.9 in its progress update; its text also gives 'incomplete timely' rates of 9.6 and 14.1 that the table does not show. "
                         "Why they differ is not said. Most of that 412-page report was searched by word and not read."},
]

# ---------------------------------------------------------------- traps
X = K["traps_must_not_appear"]
by_id(X, "X24")["trap"] = (
    "a word of judgment about a state target, the 94.6 or any rate in the yearly reports: missed, failed, violated, fell short, out of compliance, noncompliant, met, achieved, exceeded")
X += [
    {"id": "X28", "trap": "a first contact rate from the data file for fiscal years 2021 to 2025 printed anywhere, a table, a cover or a summary included, without the yearly report's rate for the same year beside it"},
    {"id": "X29", "trap": "a rate from the data file called the share of children seen, or seen in time, in this packet's own words"},
    {"id": "X30", "trap": "the lane's reading that the file counts attempts given as something the department said, or given without the word 'appears' and what it rests on"},
    {"id": "X31", "trap": "a motive or a verdict about the two rates: inflated, hidden, concealed, misled, false, misreported, manipulated, wrong, or either rate called the true one. The department's own word 'deceiving' may be printed only as the quotation in F12, "
                          "with the statement that it is about administrative data from FamLink before extensions were removed and that the page does not mention the public data file"},
    {"id": "X32", "trap": "the fall from 96.5 to 81.3, or from 97.8 to 89.4, given as children being seen less often, or without saying the counting changed that year"},
    {"id": "X33", "trap": "100 less a yearly report's rate given as children never seen, left unseen or harmed; or 'Late IFF/No or Attempted IFF' given as no contact"},
    {"id": "X34", "trap": "the calendar year 2023 table run together with a fiscal year, or its 85.0 or 95.6 given as the department's own figure, set against a 24-hour or 72-hour rate, or matched to the file's 95.6 for 24 Hours in fiscal year 2026"},
    {"id": "X35", "trap": "a region's number from the 2025 Annual Progress and Services Report, or a person's name from any of the six reports"},
    {"id": "X36", "trap": "the count of the file's rates at 95.0 or more printed without saying that the yearly reports print rates under 95 for 2023, 2024 and 2025"},
]

# ---------------------------------------------------------------- privacy, choices, cover, end
P = K["privacy_rules"]
assert P[1].startswith("Statewide rows only")
P[1] += " From the 2025 Annual Progress and Services Report only the State column is used."
K["choices_made_by_the_lane_for_alexander_to_change"] += [
    "Where the file and the yearly report give different first contact rates, both are printed and neither is called right. The lane's reading of why is printed, marked as the lane's.",
    "F12 comes directly after F01 in the packet, so the file's rates are never read alone.",
    "The other measures in the yearly reports are named as a gap (G22) and not worked, because the go-ahead was for first contact.",
]
K["cover_page"]["must_show"] += [
    "that for fiscal years 2023 to 2025 the department has published two different first contact rates, with both rates wherever one is shown",
]
K["expected_end_condition"] = (
    "A builder run on the same pinned inputs reproduces every T value, prints F01 to F12 in both editions with their law, their policy and their must-say lines, F12 directly after F01, "
    "names G01 to G23, and shows none of X01 to X36. Every test of whether a value is printed compares the whole value, not a part of it. "
    "Every rate is printed as its source prints it. Every dashboard reading is marked as read by eye from a picture.")

K["second_reading_of_v0_3"] = {
    "who": "the same second reader, who read the six reports and wrote down their own answers before opening the first draft of v0.3",
    "report": "project files, second-reader/foster-care-key-v0.3-check-2026-12-24.md",
    "read": "the first draft of v0.3 (sha256 413f94b3...37e0), before any merge was asked for",
    "what_held": "every rate, count, gap and quotation; that the lane's reading is marked as the lane's; that calendar year 2023 is kept apart from fiscal years",
    "differences_and_what_was_done": [
        "1. The federal report says more, on pages the lane had not read: one internal dashboard stopped counting attempts and extensions, and the department says its FamLink data with extensions included was 'deceiving to staff and leadership'. Held. F12, G02, G20, X31.",
        "2. 'The other 29 read 95.0 or more' let 2024 and 2025 look settled. Held. F01 says the yearly reports' six rates are all under 95; X36.",
        "3. The calendar 2023 table is by kind of case, not by 24 and 72 hours; the nearest file rates were not named; 95.6 also appears in F01 by chance. Held. F12, X34.",
        "4. The same report prints other calendar 2023 figures. Held. F12, G23.",
        "5. One side of the reasons for late contact was quoted. Held. Both are now printed together.",
        "6. 'The same measure' was too much, and the note is on the 24-hour line only. Held. F01.",
        "7. The 72-hour fall, the changed target and the months before December 2022 were not covered. Held. F12, X32.",
        "8. F12 did not say the rule's earlier text was not read. Held.",
        "The changed lines were read once more. One phrase went past the page ('not about the public data file'; the page does not mention that file) and is corrected; "
        "the sentence before the quotation, the note on the 32% and a line in G20 were added.",
    ],
    "limit": "Most of the 412-page federal report was searched by word and not read. A second reading tests wording against the saved sources; it does not show either rate is right.",
}
K["changed_since_v0_2"] = [
    "No count in T01 to T18 changes.",
    "Three groups of totals added: T19 (first contact in the yearly reports beside the file), T20 (calendar year 2023 in the federal report), T21 (the six saved reports).",
    "F01: title and four lines reworded, one line added. v0.2 said 'nothing read says 95 was the target in fiscal year 2023'; the yearly report for 2023 prints '> 95%', so that is gone.",
    "F12 added.",
    "Gaps G01, G02, G07 and G18 reworded. G20 to G23 added.",
    "Trap X24 reworded. X28 to X36 added.",
    "Status, decided entries, scope, pinned inputs, privacy rule 2, the lane's choices, the cover page and the end condition updated to match.",
]

out = sys.argv[1]
with open(out, "w", encoding="utf-8") as fh:
    json.dump(K, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
print("wrote", out, "findings", len(F), "gaps", len(G), "traps", len(X), "total groups", len(T))
