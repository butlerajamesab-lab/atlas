#!/usr/bin/env python3
"""Writes DEA_ARCOS_RETAIL_KEY_v0.1.json from the independent recount's output plus the definitions, decisions and traps.
Usage: python3 -I make_dea_arcos_key_v0_1.py <recount output json> <out key json>"""
import hashlib, json, sys

R = json.load(open(sys.argv[1], encoding='utf-8'))
BUNDLE_STATES = ['AK', 'AL', 'AR', 'AZ', 'CA', 'CO', 'CT', 'DC', 'DE', 'FL', 'GA', 'GU', 'HI', 'IA', 'ID', 'IL', 'IN', 'KS', 'KY', 'LA', 'MA', 'MD',
                 'ME', 'MI', 'MN', 'MO', 'MS', 'MT', 'NC', 'ND', 'NE', 'NH', 'NJ', 'NM', 'NV', 'NY', 'OH', 'OK', 'OR', 'PA', 'PR', 'RI', 'SC', 'SD',
                 'TN', 'TX', 'UT', 'VA', 'VT', 'WA', 'WI', 'WV', 'WY']
K = {
    'key': 'DEA_ARCOS_RETAIL_KEY_v0.1',
    'written': '2026-12-21, before any ARCOS release builder or bundle change',
    'why': ("Alexander said yes to DEA's opioid shipment reports (ARCOS) on 2026-12-21 at 00:27 UTC and allowed www.deadiversion.usdoj.gov; "
            'the coordinator relayed it for the national pharmacy build. Under his every-state rule, every state bundle carries it.'),
    'decided': [
        "Alexander, 2026-12-21 00:27 UTC: add DEA's ARCOS shipment reports to the pharmacy lane; allow DEA's site.",
        'Alexander, standing: every state gets what WA gets; official numbers side by side; no scores, ranks, per-capita figures or ratios without him.',
        "Mine, his to change: both published years (2024, the year of Part D, Open Payments and Medicaid in the lane, and 2025, DEA's newest); reports 01, 02, 05 and 07.",
        "Mine, his to change: DEA's reports 03 and 04 (grams per 100,000 people) and the AVG GRAMS column of reports 05 and 07 are left out of every release file, because they are ratios; the PDFs holding them stay in the raw inputs.",
        'Mine, his to change: grams are never added across drugs (a gram of fentanyl and a gram of codeine are not alike); every total is per drug.',
    ],
    'definitions': {
        'source': 'DEA Diversion Control Division, ARCOS Retail Drug Summary Reports, https://www.deadiversion.usdoj.gov/arcos/retail_drug_summary/',
        'what_arcos_is': ('manufacturers and distributors report their controlled-substance transactions to DEA (21 U.S.C. 827(d)(1), 21 CFR 1304.33); '
                          'the retail summary reports total the grams of each drug sold to DEA registrants who dispense or use it, by where the registrant is'),
        'years': ['2024', '2025'],
        'drugs': {'1100': 'AMPHETAMINE', '1105': 'METHAMPHETAMINE', '1205': 'LISDEXAMFETAMINE', '1724': 'METHYLPHENIDATE (DL;D;L;ISOMERS)',
                  '9050': 'CODEINE', '9143': 'OXYCODONE', '9150': 'HYDROMORPHONE', '9193': 'HYDROCODONE', '9230': 'MEPERIDINE (PETHIDINE)',
                  '9250': 'METHADONE', '9300': 'MORPHINE', '9652': 'OXYMORPHONE', '9780': 'TAPENTADOL; TAPENTADOL EP IMPURITY B; (1R,2S)-TAPENTADOL',
                  '9801': 'FENTANYL BASE'},
        'drug_groups': {'opioids (DEA drug codes 9050 to 9801)': ['9050', '9143', '9150', '9193', '9230', '9250', '9300', '9652', '9780', '9801'],
                        'stimulants (DEA drug codes 1100 to 1724)': ['1100', '1105', '1205', '1724']},
        'business_activities': {'A': 'PHARMACIES', 'B': 'HOSPITALS', 'C': 'PRACTITIONERS', 'D': 'TEACHING INSTITUTIONS', 'M': 'MID-LEVEL PRACTITIONERS',
                                'NTP': 'NARCOTIC TREATMENT PROGRAMS'},
        'jurisdictions': {'bundles': BUNDLE_STATES, 'national_files_only': ['AS', 'VI']},
        'release_folder': 'pharmacy-lane/dea-arcos-2026-12-v1/',
        'files': {
            '<st>/<st>-dea-arcos-retail-grams-by-zip3.csv': ('one row per year, drug and 3-digit registrant ZIP, from Report 01: year, drug_code, drug_name, '
                                                            'registrant_zip3, grams_q1, grams_q2, grams_q3, grams_q4, grams_total, as DEA prints them'),
            '<st>/<st>-dea-arcos-state-grams.csv': "one row per year and drug: DEA's state total line from Report 01 (equal to the state's row in Report 02)",
            '<st>/<st>-dea-arcos-registrants-by-business-activity.csv': ('one row per year, business activity and drug, from Report 05: year, business_activity_code, '
                                                                        'business_activity, drug_code, drug_name, registrants_sold_to, grams_total'),
            'national/us-dea-arcos-by-business-activity.csv': 'Report 07 for each year: business activity, drug, registrants sold to, grams',
            'national/us-dea-arcos-drug-totals.csv': "Report 02's drug total line for each year",
            'national/us-dea-arcos-codes-without-a-bundle.csv': 'the Report 01 and 05 rows for AS and VI',
        },
    },
    'inputs': {y: {'file': f'raw-inputs/2026-12-national/dea-arcos/report_yr_{y}.pdf', 'sha256': R['years'][y]['pdf_sha256'],
                   'run_date': R['years'][y]['run_dates'][0], 'date_range': R['years'][y]['date_ranges'][0]} for y in ('2024', '2025')},
    'expected': {
        'how_read': R['what'] + "; DEA's Report 02 only. The release builder reads Report 01 with poppler pdftotext -layout.",
        'years': {y: {'drugs_present': sorted(R['years'][y]['drugs']),
                      'state_rows': sum(len(v['states']) for v in R['years'][y]['drugs'].values()),
                      'us_total_line': {c: v['total_line'] for c, v in sorted(R['years'][y]['drugs'].items())},
                      'per_state': {st: {c: v['states'][st] for c, v in sorted(R['years'][y]['drugs'].items()) if st in v['states']}
                                    for st in sorted({s for v in R['years'][y]['drugs'].values() for s in v['states']})}}
                  for y in ('2024', '2025')},
    },
    'checks': [
        "A01 every state's Report 01 total line, per year and drug, equals that state's Report 02 row in this key, all five numbers exactly",
        'A02 the 3-digit-ZIP rows of Report 01 add to their state total line within 0.10 g per quarter (DEA rounds each row); the differences are recorded',
        'A03 every Report 01 row is written once: rows in = rows out, per state, year and drug',
        "A04 the sum over business activities of a state's Report 05 grams is recorded beside its Report 01 total, per year and drug; differences above 0.10 g are listed, not hidden",
        'A05 Report 07 is recorded beside the sum of Report 05 over states, per year, activity and drug; differences are listed',
        'A06 the drug names in every release file are the definitions above',
        'A07 the 53 bundle states each have a folder; AS and VI rows are in the national file only',
    ],
    'traps': [
        'T1 no column named or holding a per-100,000 value, an average, a rank, a score or a ratio, in any release file',
        'T2 no total added across drugs anywhere',
        'T3 no registrant name or DEA number: the summary reports carry none, and none may be joined in',
        'T4 a state with no row for a drug in a year has no row in that file (never a zero row written by the lane)',
    ],
    'recount': {'script': 'docs/keys/pharmacy-lane/dea_arcos_recount_v1.py', 'output_sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest()},
}
json.dump(K, open(sys.argv[2], 'w'), indent=1, sort_keys=False)
print(K['key'], {y: (len(v['drugs_present']), v['state_rows'], len(v['per_state'])) for y, v in K['expected']['years'].items()})
