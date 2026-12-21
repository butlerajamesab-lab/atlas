#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.1.json from the recount output and the decisions below.
Usage: python3 -I make_us_pharmacy_key_v0_1.py <recount output json> <out key json>"""
import json, sys

R = json.load(open(sys.argv[1]))
ST = R['jurisdictions']
key = {
    'key_id': 'US_PHARMACY_STATE_BUNDLES_KEY',
    'key_version': '0.1',
    'written': '2026-12-21',
    'written_before_run': 'yes: before the national release builder and the state bundle builder exist; committed first',
    'status': 'answer key for the national pharmacy releases and the 53 state bundles plus the national roll-up',
    'decided': [
        {'by': 'Alexander', 'when': '2026-12-20 03:23 UTC', 'what': 'every-state rule: WA is the proof set; whatever WA gets, every state gets'},
        {'by': 'Alexander', 'when': '2026-12-20 18:31 UTC', 'what': '"All lanes should be like this" (the WA elder-care v24 packet): every state bundle has the v24 shape'},
        {'by': 'Alexander', 'when': '2026-12-20 23:32 UTC', 'what': '"Is this statewide or is this nationwide?": answered by building every state, key first'},
        {'by': 'Alexander', 'when': '2026-12-18 19:41 UTC', 'what': 'every prescriber named and visible, owner or not, with their own rates beside the median for their specialty'},
        {'by': 'Alexander', 'when': '2026-12-20 09:21 UTC (project rule)', 'what': 'public by default; admin only where an item rests on a single piece of evidence (one row or document, a name-only match, an OCR-only quote)'},
        {'by': 'Claude (pharmacy lane), his call to change', 'when': '2026-12-21', 'what': "every state's nursing-home inspector words come from CMS's Full Statement of Deficiencies (CMS's own public text, so the public edition prints them); WA keeps its DSHS report copies beside them"},
        {'by': 'Claude (pharmacy lane), his call to change', 'when': '2026-12-21', 'what': 'state dispensing (PMP) findings exist only for WA, the one state that publishes PMP data openly; every other state carries a labeled gap'},
        {'by': 'Claude (pharmacy lane), his call to change', 'when': '2026-12-21', 'what': 'the synopsis names the prescribers in both F04 and F05 inline when there are 50 or fewer; above 50 it gives the count and points to the full list in report 02 (WA: 24, unchanged)'},
    ],
    'inputs': {
        'raw_2026_12': 'pharmacy-lane/raw-inputs/2026-12/manifest-sha256.txt (pinned files: Part D by provider 2024 57f3d5dc...; NH Health Citations Nov 2026 3453fd86...; NH Provider Info Nov 2026 7f7cbd6f...; PPEF 2026-09-29 c80bda03...; six owner files and enrollments as pinned in OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1)',
        'raw_2026_12_national': 'pharmacy-lane/raw-inputs/2026-12-national/manifest-sha256.txt (CMS FSOD Nov 2026 zip 4c9f0e6c4ebfd6602dd6d891a59efeab7724ce4be5128699074fdb7729001689)',
        'open_payments_zip_sha256': '6d73c39493ef70ef5655921526cb9f9888101b7543c0d9d807202a9511a7dbd5 (the three .part files put back together)',
        'hospital_enrollments': 'atlas-mental-health/wa-2026-q3-v1/inputs/cms/hospital_enrollments_2026.11.12.csv d7ce302f73195b3ce6018291f3ee82af0ec026e51a3145bb9af41be8fbaa194e',
        'qcor_xlsx': 'atlas-mental-health/qcor-hospital-2567/release-2026-12-16/Hospital_2567s_2010_to_2026YTD.xlsx (sha as pinned in HOSPITAL_DRUG_CITATIONS_KEY_v0.1)',
        'hospital_drug_provisions': 'HOSPITAL_DRUG_CITATIONS_KEY_v0.1 definitions.drug_provisions, unchanged',
        'medicaid_state_totals': 'pharmacy-lane/wa-2026-12-v1/medicaid-sdud/medicaid-sdud-2024-state-totals.csv cfced68fd2b3931a59b3896c6fc1a812d313b9bc8e62a7e0b7793eff72c76913',
        'wa_v2_bundle': 'export-format/bundles/wa-pharmacy-lane-2026-12-v2 (seal 1a668c3fd292a55bc6b892d78beff494799b1b2d77b82872fc0d4f5360f499c6)',
        'recount': 'us_pharmacy_national_recount_v1.py and its output, committed with this key',
    },
    'definitions': {
        'jurisdictions': ST,
        'jurisdiction_rule': 'one bundle per state code in the CMS Nursing Home Provider Information file (50 states, DC, GU, PR); the same 53 as the elder-care slices',
        'codes_without_a_bundle': 'Part D prescribers in AA, AE, AP, AS, FM, MP, VI, XX, ZZ and QCOR hospitals in MP and VI are carried in the national release and the roll-up, named as a group, with no state bundle',
        'prescribers': "CMS Medicare Part D Prescribers by Provider 2024, individuals (Prscrbr_Ent_Cd I), state = Prscrbr_State_Abrvtn; names only from here",
        'measures': {'opioid_prescribing_rate_cms': 'Opioid_Prscrbr_Rate as printed', 'opioid_claims_per_opioid_patient': 'Opioid_Tot_Clms / Opioid_Tot_Benes',
                     'antipsychotic_ge65_claims_per_patient': 'Antpsyct_GE65_Tot_Clms / Antpsyct_GE65_Tot_Benes'},
        'median_rule': 'median of the same measure for the same Prscrbr_Type in the same state; printed (2 places, half up) only when 11 or more prescribers have a value; beside the prescriber value, never a difference, ratio, rank or flag',
        'payments': 'CMS Open Payments PY2024 general, research and ownership files, joined by NPI only (Covered_Recipient_NPI; Principal_Investigator_1..5_NPI; Physician_NPI) to a Part D prescriber; the state is the prescriber Part D state; no record means 0 records and blank money, never proof that no money moved',
        'owner_roles': 'six CMS owner files, individual owners (TYPE - OWNER I), owner PAC ID to NPI through the Medicare enrollment extract (PECOS_ASCT_CNTL_ID), NPI a Part D prescriber; the state is the prescriber Part D state; facility anywhere; never by name',
        'nursing_home_citations': "CMS NH Health Citations Nov 2026, prefix F, tags 0605 and 0755-0761 (printed F605, F755-F761); state = the citations file's State",
        'cms_statement_text': "CMS FSOD Nov 2026 inspection_text for the same CCN, survey date and tag, carried exactly as CMS publishes it (its bracketed edits, line-break markup and [TRUNCATED] marks kept); one FSOD row per citation",
        'name_screen': 'the lane screen \\b(Mr|Mrs|Ms|Miss|Dr)\\.?\\s+[A-Z][a-z]+ on each statement; a hit holds the text (row kept and counted, text blank, printed nowhere) until a person reads it',
        'hospital_citations': "QCOR hospital CMS-2567 2010-2026 YTD, tags in the hospital key's drug provisions; state = State/Territory; psychiatric = Hospital Subtype 'Psychiatric'; statement = Parts 1-4 joined; the same name screen",
        'medicaid': 'FFSU + MCOU, quarters 1-4, drug_group all_drugs, from the state totals release; GU has no SDUD rows (a labeled gap)',
        'findings': {
            'F01': 'nursing-home drug citations CMS graded G to L: [homes, citations]',
            'F02': 'F605 or F758 citations CMS graded A to F: [homes, citations]',
            'F03': 'hospital drug citations: [hospitals, citations]',
            'F04': 'prescribers with an owner role (official ID) and at least one general payment record',
            'F05': 'prescribers with an owner role at a facility that has a nursing-home or hospital drug citation in the same state bundle: [prescribers, roles there, facilities]',
            'F07_F08': 'WA only (the PMP): carried from WA v2 unchanged',
            'both': 'prescribers in F04 and F05',
        },
        'visibility': 'CMS statement text public (CMS publishes it); held name-screen rows printed nowhere; WA DSHS copy words read by OCR (wholly or partly) admin, as in WA v2',
        'outputs': {
            'releases': 'pharmacy-lane/national-2026-12-v1/<st>/ for each jurisdiction, plus national files and a lane-result.json',
            'state_bundles': '<st>-pharmacy-lane-2026-12-v1 for each jurisdiction except WA; WA is wa-pharmacy-lane-2026-12-v3 (supersedes v2 seal 1a668c3f...)',
            'rollup': 'us-pharmacy-lane-2026-12-v1, pinning every state bundle seal',
        },
    },
    'expected': {
        'fsod_join': R['fsod_join'],
        'extra_codes_prescribers': R['extra_codes'],
        'wa_medians_equal_prescriber_v3': R['wa_medians_equal_prescriber_v3'],
        'wa_equal_to_v2': {k: v['wa_v2'] for k, v in R['wa_v2_check'].items()},
        'per_state': {st: {'partd': R['partd'][st], 'open_payments': R['open_payments'][st], 'owner_roles': R['owner_roles'][st],
                           'nursing_homes': R['nursing_homes'][st], 'hospitals': R['hospitals'][st],
                           'medicaid': R['medicaid'].get(st), 'findings': R['findings'][st]} for st in ST},
        'hospitals_outside_the_53': {k: v for k, v in R['hospitals'].items() if k not in ST},
        'wa_findings_v2': {'F01': [22, 23], 'F02': [127, 193], 'F03': [74, 242], 'F04': 47, 'F05': [67, 251, 121], 'F07_quarters': 57, 'F08_ndc_quarters': 223, 'both': 24},
    },
    'traps': [
        'no rank, score, rating, percentile, ratio-to-median, outlier or flag word anywhere outside verbatim quotes and CMS name columns',
        'every list in ID order (CCN, NPI, NDC), never by size',
        'no patient, resident, family, witness or reporter named; CMS report labels (Resident 1, Staff A) never joined to a person',
        'no median printed from fewer than 11 prescribers',
        'CMS statement text byte-equal to the FSOD cell (no rewording, no edit removed); held rows blank',
        'every WA v2 total and finding carried into WA v3 with the same value; WA v3 adds CMS statement text only',
        'a state without a PMP says so as a gap and states no PMP finding',
        'two builds of every bundle byte-identical; every bundle passes the shared end checks',
    ],
}
json.dump(key, open(sys.argv[2], 'w'), indent=1, sort_keys=False)
print('written', sys.argv[2], 'states', len(ST))
