#!/usr/bin/env python3
"""Independent recount for the Washington foster care lane answer key, courts part (v0.1).

Courts, guardians ad litem and mandated reporting. Reads only the pinned raw inputs
(see FC-courts-key-README.md beside this file) and writes every value the key states.
It shares no code with any builder.

Run:  python3 -I foster_care_courts_key_recount_v1.py <pinned_inputs_dir> out.json
Needs poppler's pdftotext on PATH. No contributor name, address or employer is written out.
"""
import collections
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import zipfile

ROOT = sys.argv[1]
OUT = sys.argv[2]


def path(*p):
    return os.path.join(ROOT, *p)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def squash(t):
    t = t.replace("\xa0", " ").replace("\u2019", "'").replace("\u2018", "'")
    t = t.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", t).strip()


def htm(*p):
    t = open(path(*p), encoding="utf-8-sig", errors="replace").read()
    t = re.sub(r"<(script|style).*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return squash(html.unescape(t))


def pdf(*p):
    r = subprocess.run(["pdftotext", "-layout", path(*p), "-"], capture_output=True, text=True)
    return squash(r.stdout)


def rcw(cite):
    """Text of one RCW section, from its own heading to the bracketed history note."""
    t = htm("law", "rcw", f"RCW_{cite}.htm")
    i = t.find("RCW " + cite)
    return t[i:] if i >= 0 else t


def has(t, phrase):
    return squash(phrase).lower() in t.lower()


def n(t, pattern):
    return len(re.findall(pattern, t, re.I))


def xlsx_rows(*p):
    z = zipfile.ZipFile(path(*p))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        x = z.read("xl/sharedStrings.xml").decode("utf-8")
        for si in re.findall(r"<si>(.*?)</si>", x, re.S):
            ss.append(html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S))))
    x = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    rows = []
    for r in re.findall(r"<row[^>]*>(.*?)</row>", x, re.S):
        cells = {}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', r, re.S):
            col, attr, body = m.groups()
            v = ""
            if body:
                mv = re.search(r"<v>(.*?)</v>", body, re.S)
                mi = re.search(r"<t[^>]*>(.*?)</t>", body, re.S)
                if mv:
                    v = ss[int(mv.group(1))] if 't="s"' in attr else mv.group(1)
                elif mi:
                    v = html.unescape(mi.group(1))
            cells[col] = v
        rows.append(cells)
    return rows, ss


out = {"inputs": {}, "values": {}, "checks": {}}
for dp, _, fs in os.walk(ROOT):
    for f in sorted(fs):
        full = os.path.join(dp, f)
        out["inputs"][os.path.relpath(full, ROOT)] = {"bytes": os.path.getsize(full), "sha256": sha256(full)}
V = out["values"]
C = out["checks"]

# ------------------------------------------------------------ T01 guardian ad litem background record
dep = rcw("13.34.100")
fam = rcw("26.12.175")
NODISC = ("The portion of the background information record containing the results of the criminal "
          "background check and the criminal history shall not be disclosed to the parties or their attorneys.")
V["T01_background_record"] = {
    "dependency_RCW_13.34.100": {
        "program_shall_maintain_record": has(dep, "Each guardian ad litem program shall maintain a background information record"),
        "state_patrol_check": has(dep, "Washington state patrol criminal identification"),
        "fbi_fingerprint_check": has(dep, "must include a national check from the federal bureau of investigation based on the submission of fingerprints"),
        "criminal_history_years": 10 if has(dep, "for the period covering 10 years prior to the appointment") else None,
        "record_updated_annually": has(dep, "The background information record shall be updated annually"),
        "fingerprint_check_every_three_years": has(dep, "fingerprint-based background checks shall be updated every three years"),
        "made_available_to_court": has(dep, "background information record shall be made available to the court"),
        "parties_get_copy": has(dep, "shall provide the parties or their attorneys with a copy of the background information record"),
        "criminal_part_not_disclosed_to_parties": has(dep, NODISC),
        "must_list_registry_removals": has(dep, "The names of any counties in which the person was removed from a guardian ad litem registry pursuant to a grievance action"),
        "must_list_founded_abuse_or_neglect": has(dep, "Founded allegations of abuse or neglect as defined in RCW 26.44.020"),
        "court_shall_remove_volunteer_removed_elsewhere": has(dep, "The court shall remove any person from serving as a court-appointed special advocate or volunteer guardian ad litem if the court is notified that the person has been removed from another county's registry"),
    },
    "family_law_RCW_26.12.175": {
        "program_shall_maintain_record": has(fam, "shall maintain a background information record for each guardian ad litem in the program"),
        "state_patrol_check": has(fam, "Washington state patrol criminal identification"),
        "fbi_or_fingerprint_words": n(fam, r"federal bureau|fingerprint"),
        "criminal_history_years": 10 if has(fam, "for the period covering ten years prior to the appointment") else None,
        "record_updated_annually": has(fam, "The background information record shall be updated annually"),
        "made_available_to_court": has(fam, "background information record shall be made available to the court"),
        "parties_get_copy": has(fam, "shall provide the parties or their attorneys with a copy of the background information record"),
        "criminal_part_not_disclosed_to_parties": has(fam, NODISC),
        "court_may_order_parents_to_pay": has(fam, "The court may order either or both parents to pay for the costs of the guardian ad litem, according to their ability to pay"),
        "county_pays_if_both_indigent_subject_to_appropriation": has(fam, "If both parents are indigent, the county shall bear the cost of the guardian, subject to appropriation"),
    },
}

# ------------------------------------------------------------ T02 no bar on a criminal history
GAL_SECTIONS = ["13.34.100", "13.34.102", "13.34.105", "13.34.107", "13.34.108",
                "26.12.175", "26.12.177", "26.12.183", "26.12.185", "26.12.187"]
bar_hits = {}
act_hits = {}
for c in GAL_SECTIONS:
    t = rcw(c)
    sents = re.split(r"(?<=[.;:])\s+", t)
    bar_hits[c] = sum(1 for s in sents if re.search(r"criminal|convict", s, re.I)
                      and re.search(r"disqualif|ineligib|not be appointed|not serve|not eligible|shall be removed|shall remove", s, re.I))
    act_hits[c] = n(t, r"public record|publicly|posted|published")
V["T02_no_bar"] = {
    "sections_read": GAL_SECTIONS,
    "sentences_joining_criminal_history_to_a_bar_or_removal": bar_hits,
    "total": sum(bar_hits.values()),
    "words_requiring_a_public_record_of_the_check": sum(act_hits.values()),
}

# ------------------------------------------------------------ T03 grievances (GALR 7)
g7 = pdf("rules", "GALR_7.pdf")
V["T03_grievance_rule"] = {
    "confidential_until_merit": has(g7, "The rules shall provide for confidentiality of complaints until merit has been found"),
    "limit_days_case_pending": 25 if has(g7, "shall not be longer than 25 days for complaints filed while a case is pending") else None,
    "limit_days_after_case": 60 if has(g7, "or 60 days for complaints filed subsequent to the conclusion of a case") else None,
    "record_for_own_reference": has(g7, "For its own reference purposes, the court shall maintain a record of grievances filed"),
    "removal_notice_to_state_court_administrator": has(g7, "the court of that county shall send notice of such removal to the Office of the Administrator of the Courts"),
    "forwarded_not_less_than_biannually": has(g7, "not less than biannually, forward the information to the superior courts of each county"),
    "times_the_word_public_appears": n(g7, r"\bpublic"),
}

# ------------------------------------------------------------ T04 judges (Code of Judicial Conduct, Canon 2)
cj = pdf("rules", "CJC_canon2.pdf")
i = cj.find("RULE 2.15. Responding to Judicial and Lawyer Misconduct")
j = cj.find("Comments", i)
r215 = cj[i:j]
i11 = cj.find("RULE 2.11")
j11 = cj.find("RULE 2.12")
r211 = cj[i11:j11]
V["T04_judicial_conduct"] = {
    "rule_2_15_paragraphs": n(r215, r"\([A-D]\) A judge"),
    "rule_2_15_should": n(r215, r"\bshould\b"),
    "rule_2_15_shall": n(r215, r"\bshall\b"),
    "rule_2_15_comment_not_required": has(cj, "Judges are not required to report the misconduct of other judges or lawyers"),
    "rule_2_15_names_guardians_ad_litem": n(r215, r"guardian"),
    "rule_2_11_A_shall_self_disqualify": has(r211, "(A) A judge shall self-disqualify in any proceeding in which the judge's impartiality* might reasonably be questioned"),
    "rule_2_11_A_4_reserved": has(r211, "(4) [Reserved.]"),
    "rule_2_11_D_may": has(r211, "(D) A judge may self-disqualify if the judge learns by means of a timely motion by a party that an adverse party has provided financial support for any of the judge's judicial election campaigns within the last six years"),
    "rule_2_12_A_shall_require_staff_and_officials": has(cj, "(A) A judge shall require court staff, court officials, and others subject to the judge's direction and control to act with fidelity and in a diligent manner"),
}
C["T04_rule_2_11_first_words"] = r211[:260]

# ------------------------------------------------------------ T05 mandated reporting
mr = rcw("26.44.030")
V["T05_mandated_reporting"] = {
    "report_within_48_hours": has(mr, "The report must be made at the first opportunity, but in no case longer than 48 hours after there is reasonable cause to believe that the child has suffered abuse or neglect"),
    "to_law_enforcement_24_hours": has(mr, "the department shall notify the proper law enforcement agency within 24 hours after a report is received by the department"),
    "to_law_enforcement_72_hours": has(mr, "In all other cases, the department shall notify the law enforcement agency within 72 hours after a report is received by the department"),
    "investigation_90_days": has(mr, "In no case shall the investigation extend longer than 90 days from the date the report is received"),
    "guardians_ad_litem_are_reporters": has(mr, "guardians ad litem"),
    "failure_is_gross_misdemeanor": has(rcw("26.44.080"), "gross misdemeanor"),
}

# ------------------------------------------------------------ T06 hearing deadlines and the courts' own measure
d21 = pdf("aoc", "2021-dependent-children-annual-report.pdf")
m53 = re.search(r"The rate of compliance for 2021 increased (\d+)% from the previous reporting year to (\d+)%", d21)
m69 = re.search(r"fact-finding dropped to (\d+) days in 2021", d21)
V["T06_hearing_deadlines"] = {
    "shelter_care_72_hours": has(rcw("13.34.065"), "the court shall hold a shelter care hearing within 72 hours, excluding Saturdays, Sundays, and holidays"),
    "fact_finding_75_days": has(rcw("13.34.070"), "no later than seventy-five days after the filing of the petition"),
    "aoc_2021_report_quotes_the_75_day_rule": has(d21, "RCW 13.34.070(1): The fact-finding hearing on the petition shall be held no later than seventy- five days after the filing of the petition"),
    "aoc_2021_pct_within_75_days": int(m53.group(2)) if m53 else None,
    "aoc_2021_rise_in_points_from_2020": int(m53.group(1)) if m53 else None,
    "aoc_2021_median_days": int(m69.group(1)) if m69 else None,
    "dashboard_is_on_tableau_public": "public.tableau.com/views/DependencyDashboard" in open(path("aoc", "dependency_dashboard_v4_page.html"), encoding="utf-8", errors="replace").read(),
    "archived_annual_reports_listed": sorted(set(re.findall(r"archived-report/(\d{4})-dependent-children-annual-report\.pdf", open(path("aoc", "dependency_dashboard_about_page.html"), encoding="utf-8", errors="replace").read()))),
}

# ------------------------------------------------------------ T07 dependency filings, 2025 (AOC caseload table)
rows, ss = xlsx_rows("aoc", "caseload_superior_annual_jdpfilyrAnnual.xlsx")
title = [s for s in ss if "Juvenile Dependency Cases Filed" in s][0]
courts = [r for r in rows if r.get("A", "").endswith("SUPERIOR COURT")]
tot = [r for r in rows if r.get("A", "") == "Statewide Total"][0]
wh = [r for r in courts if r["A"].startswith("WHATCOM")][0]
V["T07_dependency_filings"] = {
    "table_title": squash(title),
    "county_court_rows": len(courts),
    "statewide": {"dependency": int(tot["C"]), "termination": int(tot["E"]), "all_juvenile_dependency_types": int(tot["L"])},
    "whatcom": {"dependency": int(wh["C"]), "termination": int(wh["E"]), "all_juvenile_dependency_types": int(wh["L"])},
}
C["T07_counties_sum_to_statewide"] = (sum(int(r["C"]) for r in courts) == int(tot["C"])
                                      and sum(int(r["L"]) for r in courts) == int(tot["L"]))

# ------------------------------------------------------------ T08 how each superior court is staffed
rows, ss = xlsx_rows("aoc", "staffing_superiorCourtStaffing.xlsx")
asof = squash([s for s in ss if "Staffing As of" in s][0])
crt = []
for r in rows:
    a = squash(r.get("A", ""))
    b = r.get("B", "")
    if not a or a.startswith("Superior Court") or a.startswith("Statewide") or a.startswith("\u2206 2023"):
        continue
    if re.fullmatch(r"[\d.]+", b or ""):
        crt.append((a, float(b), float(r["D"]) if re.fullmatch(r"[\d.]+", r.get("D", "") or "") else 0.0))
tot = [r for r in rows if squash(r.get("A", "")) == "Statewide Total"][0]
one = sorted(re.sub(r"\s*\u2206", "", a).strip() for a, j, c in crt if j == 1 and c == 0)
whs = [x for x in crt if x[0].startswith("Whatcom")][0]
V["T08_court_staffing"] = {
    "as_of": asof,
    "court_rows_with_judges": len(crt),
    "statewide_judges": float(tot["B"]),
    "statewide_full_time_commissioners": float(tot["D"]),
    "courts_with_one_judge_and_no_full_time_commissioner": one,
    "courts_marked_survey_not_received": sorted(re.sub(r"\s*\u2206", "", a).strip() for a, j, c in crt if "\u2206" in a),
    "whatcom": {"judges": whs[1], "full_time_commissioners": whs[2]},
}
C["T08_courts_sum_to_statewide_judges"] = (sum(j for a, j, c in crt) == float(tot["B"]))

# ------------------------------------------------------------ T09 judicial campaign contributions (PDC)
COUNTY_LIST = ["ADAMS", "ASOTIN", "BENTON", "CHELAN", "CLALLAM", "CLARK", "COLUMBIA", "COWLITZ", "DOUGLAS", "FERRY", "FRANKLIN",
               "GARFIELD", "GRANT", "GRAYS HARBOR", "ISLAND", "JEFFERSON", "KING", "KITSAP", "KITTITAS", "KLICKITAT", "LEWIS",
               "LINCOLN", "MASON", "OKANOGAN", "PACIFIC", "PEND OREILLE", "PIERCE", "SAN JUAN", "SKAGIT", "SKAMANIA", "SNOHOMISH",
               "SPOKANE", "STEVENS", "THURSTON", "WAHKIAKUM", "WALLA WALLA", "WHATCOM", "WHITMAN", "YAKIMA"]
with open(path("pdc", "pdc_contributions_judge_offices_kv7h-kjye.csv"), newline="", encoding="utf-8") as f:
    P = list(csv.DictReader(f))
sc = [r for r in P if r["office"].strip().upper() == "SUPERIOR COURT JUDGE"]
by_county = collections.Counter(r["jurisdiction_county"].strip().upper() for r in sc)
whp = [r for r in sc if r["jurisdiction_county"].strip().upper() == "WHATCOM"]
cents = sum(int(round(float(r["amount"] or 0) * 100)) for r in sc)
V["T09_judicial_campaign_money"] = {
    "rows_all_judge_offices": len(P),
    "rows_by_office": dict(sorted(collections.Counter(r["office"].strip().upper() for r in P).items())),
    "superior_court_rows": len(sc),
    "superior_court_amount_cents": cents,
    "superior_court_distinct_filers": len(set(r["filer_id"] for r in sc)),
    "superior_court_rows_by_contributor_category": dict(sorted(collections.Counter(r["contributor_category"] for r in sc).items())),
    "superior_court_rows_occupation_says_attorney_or_lawyer": sum(1 for r in sc if re.search(r"ATTORNEY|LAWYER", r["contributor_occupation"], re.I)),
    "superior_court_rows_occupation_blank": sum(1 for r in sc if not r["contributor_occupation"].strip()),
    "superior_court_counties_with_rows": len(by_county),
    "counties_of_39_with_no_superior_court_rows": sorted(c for c in COUNTY_LIST if c not in by_county),
    "county_values_not_in_the_39": sorted(c for c in by_county if c not in COUNTY_LIST),
    "first_receipt_date": min(r["receipt_date"][:10] for r in sc if r["receipt_date"]),
    "last_receipt_date": max(r["receipt_date"][:10] for r in sc if r["receipt_date"]),
    "whatcom": {"rows": len(whp), "distinct_filers": len(set(r["filer_id"] for r in whp)),
                "rows_by_election_year": dict(sorted(collections.Counter(r["election_year"] for r in whp).items()))},
}
C["T09_columns_hold_contributor_names"] = "contributor_name" in P[0]

# ------------------------------------------------------------ T10 who had a lawyer (AOC, 2016)
rt = pdf("aoc", "ResidentialTimeSummaryReport2016.pdf")
m1 = re.search(r"For ([\d.]+)% of cases, both parties were self-represented\. For ([\d.]+)%, one party was self-represented and the other party was represented by an attorney; for ([\d.]+)% of cases, both parties were represented by an attorney", rt)
m2 = re.search(r"Self-representation for both parents was the most common situation for most dissolutions \(([\d.]+)%\)\. Fewer than one in ten cases \(([\d.]+)%\) involved attorneys for both parents\. When one parent had an attorney and the other was self-represented \(([\d.]+)% of cases\)", rt)
m3 = re.search(r"(\d+) of the 3,661 cases were missing information related to the legal representation", rt)
V["T10_who_had_a_lawyer"] = {
    "forms_filed_2016": 3784 if has(rt, "3,784 RTSRs were filed in Washington's superior courts") else None,
    "forms_reported_on": 3661 if has(rt, "Of the 3,661 filings on which we reported") else None,
    "missing_representation": int(m3.group(1)) if m3 else None,
    "body_pct": {"neither": float(m1.group(1)), "one_side": float(m1.group(2)), "both": float(m1.group(3))} if m1 else None,
    "summary_box_pct": {"neither": float(m2.group(1)), "one_side": float(m2.group(3)), "both": float(m2.group(2))} if m2 else None,
    "report_says_not_verified": has(rt, "the degree to which RTSR filings represent complete and accurate information is unknown"),
    "report_says_lawyer_side_got_more_time": has(rt, "when either side had a lawyer, they were likely to get more residential time than when both parties were self-represented"),
    "law_parties_shall_file": has(rcw("26.09.231"), "shall file with the clerk of the court the residential time summary report"),
    "law_form_must_record_representation": has(rcw("26.18.230"), "representation status of the parties"),
}

# ------------------------------------------------------------ T11 right to a lawyer, and fees
V["T11_right_to_a_lawyer"] = {
    "dependency_parent_right_RCW_13.34.090": has(rcw("13.34.090"), "has the right to be represented by counsel, and if indigent, to have counsel appointed"),
    "private_custody_fee_shift_is_may_RCW_26.09.140": has(rcw("26.09.140"), "The court from time to time after considering the financial resources of both parties may order a party to pay a reasonable amount"),
    "words_appoint_counsel_in_RCW_26.09.140": n(rcw("26.09.140"), r"appoint"),
}

# ------------------------------------------------------------ T12 lawyers' fees and withdrawal
r15 = pdf("rules", "RPC_1.5.pdf")
r116 = pdf("rules", "RPC_1.16.pdf")
c71 = pdf("rules", "CR_71.pdf")
V["T12_lawyer_fees"] = {
    "rpc_1_5_b_rate_communicated_preferably_in_writing": has(r15, "shall be communicated to the client, preferably in writing, before or within a reasonable time after commencing the representation"),
    "rpc_1_5_b_changes_communicated": has(r15, "Any changes in the basis or rate of the fee or expenses shall also be communicated to the client"),
    "rpc_1_5_d_no_contingent_fee_domestic_relations": has(r15, "any fee in a domestic relations matter, the payment or amount of which is contingent upon the securing of a dissolution"),
    "rpc_1_16_b_5_reasonable_warning": has(r116, "has been given reasonable warning that the lawyer will withdraw unless the obligation is fulfilled"),
    "rpc_1_16_c_continue_if_ordered": has(r116, "When ordered to do so by a tribunal, a lawyer shall continue representation notwithstanding good cause for terminating the representation"),
    "rpc_1_16_d_refund_unearned": has(r116, "refunding any advance payment of fee or expense that has not been earned or incurred"),
    "cr_71_notice_days": 10 if has(c71, "which date shall be at least 10 days after the service of the Notice of Intent To Withdraw") else None,
    "cr_71_objection_needs_court_order": has(c71, "If a timely written objection is served, withdrawal may be obtained only by order of the court"),
    "cr_71_does_not_define_denial": has(c71, "Nothing in this rule defines the circumstances under which a withdrawal might be denied by the court"),
}

# ------------------------------------------------------------ T13 change of judge, evidence, open hearings
e103 = pdf("rules", "ER_103.pdf")
c63 = pdf("rules", "CR_63.pdf")
V["T13_judge_change_and_record"] = {
    "er_103_court_may_add_statement": has(e103, "The court may add any other or further statement which shows the character of the evidence"),
    "cr_63_words": {"reassign": n(c63, r"reassign"), "notice": n(c63, r"\bnotice\b"), "disab": n(c63, r"disab")},
    "rcw_4_12_050_notice_of_disqualification": has(rcw("4.12.050"), "notice of disqualification"),
    "rcw_13_34_115_hearings_public": has(rcw("13.34.115"), "All hearings shall be public"),
    "rcw_13_50_100_records_confidential": has(rcw("13.50.100"), "confidential"),
    "rcw_2_56_230_exists": len(rcw("2.56.230")) > 200,
}
C["T13_rcw_13_34_115_first_words"] = rcw("13.34.115")[:420]
C["T13_cr_63_first_words"] = c63[:420]

# ------------------------------------------------------------ T14 ombuds 2026
o26 = pdf("ofco", "OFCO_Annual_Report_2026.pdf")
m = re.search(r"Between September 1, 2025, and August 31, 2026, OFCO received (\d+) child welfare related complaints", o26)
mp = re.search(r"OFCO received notice of (\d+) placement exception events", o26)
mc = re.search(r"experiencing a placement exception also declined from (\d+) in 2025 to (\d+) in 2026", o26)
mr_ = re.search(r"Children's legal rights and court-related concerns (\d+) (\d+) (\d+)", o26)
V["T14_ombuds_2026"] = {
    "child_welfare_complaints": int(m.group(1)) if m else None,
    "placement_exception_events": int(mp.group(1)) if mp else None,
    "children_with_a_placement_exception": {"2025": int(mc.group(1)), "2026": int(mc.group(2))} if mc else None,
    "court_related_concerns_row": [int(x) for x in mr_.groups()] if mr_ else None,
    "report_suppresses_small_region_cells": "*" in o26 and has(o26, "Number of Children"),
}

# ------------------------------------------------------------ T15 judicial conduct commission docket, 2025
dk = htm("cjc", "cjc_docket.html")


def dkn(label):
    mm = re.search(re.escape(label) + r"\s+(\d+)", dk)
    return int(mm.group(1)) if mm else None


V["T15_conduct_commission_2025"] = {
    "year_shown": 2025 if has(dk, "Activity - Docket 2025") else None,
    "complaints_filed": dkn("Complaints filed"),
    "total_complaints_disposed": dkn("Total Complaints Disposed"),
    "dismissed_legal_issues_not_ethics": dkn("Legal issues not involving ethics violations"),
    "dismissed_unsubstantiated": dkn("Unsubstantiated"),
    "public_admonishment": dkn("Admonishment"),
    "public_reprimand": dkn("Reprimand"),
    "public_recommended_removal": dkn("Recommended removal to Supreme Court"),
    "pending_dec_31": dkn("Matters Pending on December 31, 2025"),
    "note_one_disposition_can_close_several": has(dk, "A single disposition by the Commission can sometimes close more than one complaint"),
    "commission_files_exempt_RCW_2.64.111": has(rcw("2.64.111"), "including complaints and the identity of complainants"),
}

# ------------------------------------------------------------ T16 the courts' own 2021 study, chapter 7
gj = pdf("gjc", "20_GJS_Chapter7.pdf")
gr = pdf("gjc", "21_GJS_Chapter7Recommendations.pdf")
V["T16_gender_justice_study_2021"] = {
    "vary_widely_by_county": has(gj, "GAL programs and training vary widely by county"),
    "guidebook_dates_from_2008": has(gj, "currently on the AOC website dates from 2008"),
    "no_bias_training_required": has(gj, "The statute does not require that GALs receive training on gender bias or any other form of bias"),
    "last_report_available_is_2016": has(gj, "The 2016 Residential Time Summary Report by the Administrative Office of the Courts (the last report available)"),
    "substantial_non_compliance": has(gj, "substantial non-compliance with reporting requirements"),
    "recommends_repeal_and_sampled_review": has(gr, "repealing requirements related to the filing of \"residential time summary reports\"") and has(gr, "an annual record review based on a sample of cases"),
}

# ------------------------------------------------------------ T17 local court rules, county by county
idx = open(path("lcr", "local_superior_court_rules_index_page.html"), encoding="utf-8", errors="replace").read()
links = re.findall(r'href="([^"]+)"[^>]*>\s*([^<]*?(?:Superior|County|Court)[^<]*)', idx)
off = sorted(set(squash(nm) for u, nm in links if u.startswith("http") and "courts.wa.gov" not in u))
files = sorted(f for f in os.listdir(path("lcr")) if f.endswith(".pdf"))
per = {}
for f in files:
    t = pdf("lcr", f)
    gal = n(t, r"guardians? ad litem")
    near = 0
    for mm in re.finditer(r"guardians? ad litem", t, re.I):
        if re.search(r"grievance|complaint", t[max(0, mm.start() - 300):mm.end() + 300], re.I):
            near += 1
    per[f] = {"text_chars": len(t), "guardian_ad_litem_mentions": gal,
              "mentions_within_300_chars_of_grievance_or_complaint": near,
              "names_GALR": n(t, r"GALR")}
names = [re.sub(r"^LCR_\d+_|_SUP\.pdf$", "", f) for f in files]
JOINT = {"Asotin_Garfield_Columbia": 3, "Ferry_Pend_Oreille_Stevens": 3, "Klickitat_Skamania": 2, "Pacific_Wahkiakum": 2}
V["T17_local_rules"] = {
    "rule_files_on_state_site": len(files),
    "counties_those_files_cover": sum(JOINT.get(x, 1) for x in names),
    "courts_linked_to_a_county_site_instead": off,
    "files_with_no_readable_text": sorted(f for f, d in per.items() if d["text_chars"] < 1000),
    "files_mentioning_guardian_ad_litem": sum(1 for d in per.values() if d["guardian_ad_litem_mentions"] > 0),
    "files_with_guardian_ad_litem_near_grievance_or_complaint": sum(1 for d in per.values() if d["mentions_within_300_chars_of_grievance_or_complaint"] > 0),
    "files_without_that": sorted(f for f, d in per.items() if d["mentions_within_300_chars_of_grievance_or_complaint"] == 0),
    "per_file": per,
}

# ------------------------------------------------------------ T18 federal floor
capta = htm("federal", "USCODE-2023-title42-sec5106a.htm")
s671 = htm("federal", "USCODE-2023-title42-sec671.htm")
V["T18_federal"] = {
    "capta_guardian_ad_litem_in_every_case": has(capta, "in every case involving a victim of child abuse or neglect which results in a judicial proceeding, a guardian ad litem"),
    "sec_671_report_missing_child_24_hours": has(s671, "the State agency shall report immediately, and in no case later than 24 hours after receiving, information on missing or abducted children or youth to the law enforcement authorities"),
}

with open(OUT, "w") as f:
    json.dump(out, f, indent=1, sort_keys=True)
print("inputs", len(out["inputs"]), "values", len(V), "checks", len(C))
