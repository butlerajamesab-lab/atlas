#!/usr/bin/env python3
"""Sealed bundle of the EPA water lane for one state (export format 0.1-DRAFT), built with the shared bundle core.

Subjects: individual discharge permits (EPA's ICIS-NPDES file) and public drinking water systems (EPA's SDWIS file).
The two have different as-of dates and are never added together or dated the same.

Shape: the elder-care v24 packet (Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").
Key: docs/keys/epa-water/WA_EPA_WATER_KEY_v0.7.json. Key v0.3 was committed before this builder was written; v0.4 (the formal-action sentence
corrected, the federal orders added) was committed before this builder was changed to match it.
v0.5 (the EPA-run systems EPA does not list as serving the state, shown apart) was also committed before this builder was changed to match it.
v0.6 (permit visits, formal enforcement under the permits, sanitary surveys) likewise. Everything version 2 of the packet held is kept.
v0.7 (the names of two water systems left out, no count changed) likewise.
This builder shares no code with the key's recount (epa_water_key_recount_v1.py) and does not read the key file:
it reads the same pinned public inputs with its own code. The sentences the key requires are typed in here.

Decided by Alexander:
  2026-12-21 08:59 UTC  only the Recognition cards wait for a tribal council; the rest of the tribal material is public.
  2026-12-21 09:13 UTC  names an official record prints for system-side people and bodies are not hidden.
  2026-12-21 11:49 UTC  the Region 10 systems that carry Unaddressed violations are named, the same as state systems.
  2026-12-22 12:19 UTC  the sentence about formal action is corrected and the federal orders at the named systems are shown.
  2026-12-22 18:05 UTC  inspections, enforcement and water system surveys are added, Washington first; inspectors' free-text comments stay out.
So every permit and water system EPA marks as tribal is listed like every other, as EPA's file prints it.
A water system contact's e-mail, phone, fax and street address are never read into a record (lane choice, his to change).

The state is a parameter from the start. Only WA has a state table so far; any other state stops with a plain error.
The script never reads the clock: the permit file's date is an argument and must equal the date in the extract manifest.

Usage: python3 -I build_epa_water_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <out_dir> <permits_as_of YYYY-MM-DD>
       <pinned inputs dir> holds <STATE>/, law/, dict/ and ref/ (docs/keys/epa-water/pinned_inputs_sha256.txt lists them)
Needs poppler (pdftotext) on PATH.
"""
import collections, csv, datetime, html, json, os, re, subprocess, sys

STATE, IN, TOOLS, OUT, AS_OF = sys.argv[1].upper(), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402
import slice_parts as sp  # noqa: E402

csv.field_size_limit(1 << 30)
BUILDER_VERSION = '0.4.0'
STATE_TABLE = {
    'WA': {'name': 'Washington', 'bundle': 'wa-epa-water-2026-12-v4', 'epa_region': '10',
           'permit_agency': 'Washington Department of Ecology', 'water_agency': 'Washington Department of Health, Office of Drinking Water',
           'state_issuer_code': 'ST6', 'epa_issuer_code': 'EP6', 'quarter': '2026Q3', 'quarter_words': 'fiscal 2026 third quarter',
           'quarter_months': 'April to June 2026', 'quarter_end': '2026-06-30',
           'state_law': ('WAC 173-220-180(5)', 'wac', 'subsection (5)',
                         'When a permittee has made timely and sufficient application for the renewal of a permit, an expiring permit remains in effect and enforceable until the application has been denied or a replacement permit has been issued by the department.')}}
if STATE not in STATE_TABLE:
    raise SystemExit(f'no state table for {STATE} yet: only WA is built (each state needs its own continuation law, agency names and EPA report lines)')
ST = STATE_TABLE[STATE]
NAME, REGION = ST['bundle'], ST['epa_region']
READ = '2026-12-21'
READ_CASES, CASES_AS_OF, SEARCH_AS_OF = '2026-12-22', '2026-12-19', '2026-10-23'
READ_OVERSIGHT = '2026-12-22'
P = lambda *a: os.path.join(IN, *a)
b = bc.Bundle(NAME, os.path.abspath(__file__), 'epa.water_state_bundle', BUILDER_VERSION,
              {'state': STATE, 'domain': 'environment_water',
               'what': "Individual discharge permits with permit numbers beginning " + STATE + ", and public drinking water systems under " + ST['name'] +
                       " primacy and under EPA Region " + REGION + " primacy (those EPA lists as serving " + ST['name'] + ", and, shown apart, those tied to it another way), as EPA's own bulk files record them",
               'as_of': {'permits': AS_OF, 'drinking_water': ST['quarter'], 'federal_cases': CASES_AS_OF}})
S = bc.S

# documents ------------------------------------------------------------------
EPA_ECHO = 'U.S. Environmental Protection Agency, Enforcement and Compliance History Online (ECHO)'
NPDES_ZIP, SDWA_ZIP = 'https://echo.epa.gov/files/echodownloads/npdes_downloads.zip', 'https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip'
REL_P = f'ICIS-NPDES download, every member dated {AS_OF}'
REL_D = f"SDWIS download for {ST['quarter']}, EPA's fiscal quarter, {ST['quarter_months']} (members dated 2026-10-13)"
CASE_ZIP, SEARCH_ZIP = 'https://echo.epa.gov/files/echodownloads/case_downloads.zip', 'https://echo.epa.gov/files/echodownloads/SDWA_system_search_download.zip'
REL_C, REL_S = f'ICIS federal enforcement and compliance download, every member dated {CASES_AS_OF}', f'SDWA water system search download, dated {SEARCH_AS_OF}'
CUT_C = "; rows tied to this state's water systems by EPA facility ID, cut out by extract_federal_case_inputs_v1.py, nothing changed inside a field"
CUT = f"; this state's rows cut out by extract_state_inputs_v1.py, nothing changed inside a field"
CUT_U = '; rows cut out by extract_unlisted_region_systems_v1.py, nothing changed inside a field'
CUT_O = "; this state's rows cut out by extract_oversight_inputs_v1.py, nothing changed inside a field"
ECFR = lambda sec: f'https://www.ecfr.gov/api/versioner/v1/full/2026-12-17/title-40.xml?section={sec}'
DOCS = [
    ('permits', f'{STATE}/ICIS_PERMITS_{STATE}.csv', '7a8bcb0799b63f1e41c83532aa5a0a98c102f2f7ffb54aafd5ae5fe0475b2e97', "ICIS_PERMITS.csv (EPA's permit records)" + CUT, EPA_ECHO, NPDES_ZIP, REL_P),
    ('facilities', f'{STATE}/ICIS_FACILITIES_{STATE}.csv', '16148b22dc27222657b191e8868e99a53cdcb41926c7b3ab312d2219415e192c', "ICIS_FACILITIES.csv (EPA's facility row for each permit)" + CUT, EPA_ECHO, NPDES_ZIP, REL_P),
    ('systems', f'{STATE}/SDWA_PUB_WATER_SYSTEMS_{STATE}.csv', 'f77b0c055623e5c5d3f56850e62f37476336992d36892ed5c33fa14994d42dea', "SDWA_PUB_WATER_SYSTEMS.csv (EPA's public water system inventory)" + CUT, EPA_ECHO, SDWA_ZIP, REL_D),
    ('violations', f'{STATE}/SDWA_VIOLATIONS_ENFORCEMENT_{STATE}.csv', 'f63c5e54004aa408e8f4d9010121a78a27ded251a9be6f11cb776af2e9e17af2', "SDWA_VIOLATIONS_ENFORCEMENT.csv (violations and the enforcement actions linked to them)" + CUT, EPA_ECHO, SDWA_ZIP, REL_D),
    ('geo', f'{STATE}/SDWA_GEOGRAPHIC_AREAS_{STATE}.csv', '2f7de6c451fea25e753e54dfe4449e9733c8242457f382551e00ae4e6eb205ee', 'SDWA_GEOGRAPHIC_AREAS.csv (counties and cities each system serves)' + CUT, EPA_ECHO, SDWA_ZIP, REL_D),
    ('service', f'{STATE}/SDWA_SERVICE_AREAS_{STATE}.csv', '5cf36e5d251d2c9cf982fdbeb3d1d5c1b14490d09b953221aabb52891ebe821c', 'SDWA_SERVICE_AREAS.csv' + CUT + ' (pinned; not read by this version)', EPA_ECHO, SDWA_ZIP, REL_D),
    ('pn', f'{STATE}/SDWA_PN_VIOLATION_ASSOC_{STATE}.csv', 'f769f2833d5de73ddf49e4ed1063578d5b42df231bf12e53e20306d9a0460096', 'SDWA_PN_VIOLATION_ASSOC.csv (public-notice violations and the violations they relate to)' + CUT, EPA_ECHO, SDWA_ZIP, REL_D),
    ('codes', f'{STATE}/SDWA_REF_CODE_VALUES.csv', '3dc9c4bc8488c304607e7d128ca55b0039378ca0b50b55dc157ffbb3776ba5dc', "SDWA_REF_CODE_VALUES.csv (EPA's code list, whole file)", EPA_ECHO, SDWA_ZIP, REL_D),
    ('extract', f'{STATE}/EXTRACT_MANIFEST.json', '7d04c1950edec651f7dc95969d5bdeb9d7d8eee9dcf891dc40edbd879c085daf', "Record of the cut: the two EPA zips' sha256, rows read and rows kept per file", 'Luminari (EPA water lane)', 'docs/keys/epa-water/extract_state_inputs_v1.py in the Atlas repository', f'cut made {READ}'),
    ('search_ids', f'{STATE}/SDWA_SYSTEM_SEARCH_IDS_{STATE}.csv', 'fa4cc41e1aa3a6cb1a4d1213664fac6b8669f012209b6f837b297d20cd1d0dd2', "SDWA_SYSTEM_SEARCH.csv, three columns (system ID, name, EPA facility ID)" + CUT_C, EPA_ECHO, SEARCH_ZIP, REL_S),
    ('case_facilities', f'{STATE}/CASE_FACILITIES_{STATE}.csv', '75581cb8a271b8e43cc4d8f467009eb155d75a61094c95a223172fd2ca6df7de', "CASE_FACILITIES.csv (the facilities each federal case names)" + CUT_C, EPA_ECHO, CASE_ZIP, REL_C),
    ('cases', f'{STATE}/CASE_ENFORCEMENTS_{STATE}.csv', '4d2679ef42aedf3bf09a41f00f2880db3e7fad7ad4303c91429b5c6f477dc219', "CASE_ENFORCEMENTS.csv (EPA's federal enforcement cases)" + CUT_C, EPA_ECHO, CASE_ZIP, REL_C),
    ('case_milestones', f'{STATE}/CASE_MILESTONES_{STATE}.csv', 'ba2c5d3ff3e416ec8bfe238c9da38a6a84733f8b17a1a7a12758dceb601018ad', "CASE_MILESTONES.csv (dated steps of each case)" + CUT_C, EPA_ECHO, CASE_ZIP, REL_C),
    ('case_types', f'{STATE}/CASE_ENFORCEMENT_TYPE_{STATE}.csv', 'd0f2edad29e5f63943e62224e4cf68f25a32f0b9c527aea82146974df1c92190', "CASE_ENFORCEMENT_TYPE.csv (the kind of action each case is)" + CUT_C, EPA_ECHO, CASE_ZIP, REL_C),
    ('case_extract', f'{STATE}/CASE_EXTRACT_MANIFEST.json', '53fb225da0f260049ff558dd87a4c9cd6d5b2d06fdf1448b91e4f464081b8eb9', "Record of the second cut: the two EPA zips' sha256, rows read and rows kept per file", 'Luminari (EPA water lane)', 'docs/keys/epa-water/extract_federal_case_inputs_v1.py in the Atlas repository', f'cut made {READ_CASES}'),
    ('unl_systems', f'{STATE}/SDWA_PUB_WATER_SYSTEMS_{STATE}_UNLISTED.csv', '8f30cd4062cf120cd59833c927ee3e77861d08ca2238cd1ea52700c20b2b0ebc', "SDWA_PUB_WATER_SYSTEMS.csv, the EPA-run systems EPA's file does not list as serving the state" + CUT_U, EPA_ECHO, SDWA_ZIP, REL_D),
    ('unl_geo', f'{STATE}/SDWA_GEOGRAPHIC_AREAS_{STATE}_UNLISTED.csv', '05a792056236bc434f3c7bff3c1348b30cf7a02cd139a840681f6b83ed4eaa77', "SDWA_GEOGRAPHIC_AREAS.csv for those systems (tribe code, state served, county code)" + CUT_U, EPA_ECHO, SDWA_ZIP, REL_D),
    ('unl_violations', f'{STATE}/SDWA_VIOLATIONS_ENFORCEMENT_{STATE}_UNLISTED.csv', 'f9b0112b7cd89adfc8e42fecc6d15fe28d78e3939bcf9b612a248c0ca66d8fee', "SDWA_VIOLATIONS_ENFORCEMENT.csv for those systems" + CUT_U, EPA_ECHO, SDWA_ZIP, REL_D),
    ('unl_pn', f'{STATE}/SDWA_PN_VIOLATION_ASSOC_{STATE}_UNLISTED.csv', '7d39cf0cce1bae651f36d9b0df3b53655a7df2cd3f671421dd928da66214f1f1', "SDWA_PN_VIOLATION_ASSOC.csv for those systems" + CUT_U, EPA_ECHO, SDWA_ZIP, REL_D),
    ('unl_search', f'{STATE}/SDWA_SYSTEM_SEARCH_IDS_{STATE}_UNLISTED.csv', '01054b4096fe0f687e1b75cb4152968f9fb7a60c95a2341259d0810c65734d09', "SDWA_SYSTEM_SEARCH.csv for those systems, three columns (system ID, name, EPA facility ID)" + CUT_U, EPA_ECHO, SEARCH_ZIP, REL_S),
    ('unl_cases', f'{STATE}/CASE_FACILITIES_{STATE}_UNLISTED.csv', 'ecb70d968b96010ca0a093a9fe6fa4ad9d105fad33932a3e65a5839ef02a6785', "CASE_FACILITIES.csv rows on those systems' EPA facility IDs" + CUT_U, EPA_ECHO, CASE_ZIP, REL_C),
    ('ansi', f'{STATE}/SDWA_REF_ANSI_AREAS_{STATE}.csv', '7e4ac031958ffb0bfbe1ec9806c5458cb7796727c14b530af98cace76d435a37', "SDWA_REF_ANSI_AREAS.csv (EPA's list of area codes), this state's rows" + CUT_U, EPA_ECHO, SDWA_ZIP, REL_D),
    ('unl_extract', f'{STATE}/UNLISTED_EXTRACT_MANIFEST.json', '9325f540f240c8977455bbda33ef9589e25d2c312f2ae094ba7d58aa4bfc768d', "Record of the third cut: the EPA zips' sha256, rows read and rows kept, and how systems with the same ID prefix list their state", 'Luminari (EPA water lane)', 'docs/keys/epa-water/extract_unlisted_region_systems_v1.py in the Atlas repository', f'cut made {READ_CASES}'),
    ('inspections', f'{STATE}/NPDES_INSPECTIONS_{STATE}.csv', '6b6828a1e5945dfa688ca89135c936f1675a6de4b7e4e19f4b53a9e9d25c9d13', "NPDES_INSPECTIONS.csv (visits EPA's permit file records, by permit number)" + CUT_O, EPA_ECHO, NPDES_ZIP, REL_P),
    ('formal_actions', f'{STATE}/NPDES_FORMAL_ENFORCEMENT_ACTIONS_{STATE}.csv', '5f43bada93b0440233a0ed703b46b3d5964900bcadf6f91ae88e51219d003f9a', "NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv (formal enforcement actions, by permit number)" + CUT_O, EPA_ECHO, NPDES_ZIP, REL_P),
    ('site_visits', f'{STATE}/SDWA_SITE_VISITS_{STATE}.csv', 'dea1ba80cd58e494bd734671caeeadb8ef63c9f0cfb56bd9b375615cc8ab5bbe', "SDWA_SITE_VISITS.csv (site visits at water systems)" + CUT_O + "; two columns left out at the cut: the inspectors' free-text comments and the security evaluation code", EPA_ECHO, SDWA_ZIP, REL_D),
    ('oversight_extract', f'{STATE}/OVERSIGHT_EXTRACT_MANIFEST.json', '050bda406e9a517b9527269cd0db9120e3350a59a227c9b745af5db8abb85417', "Record of the fourth cut: the two EPA zips' sha256, rows read and rows kept per file, and the columns left out", 'Luminari (EPA water lane)', 'docs/keys/epa-water/extract_oversight_inputs_v1.py in the Atlas repository', f'cut made {READ_OVERSIGHT}'),
    ('dict_npdes', 'dict/icis-npdes-download-summary.html', 'aaa56e941c52b208c41507547de6d4e30122565384d83c7edfaeb9bf02211e55', "EPA's ICIS-NPDES download summary and data element dictionary", EPA_ECHO, 'https://echo.epa.gov/tools/data-downloads/icis-npdes-download-summary', f'page as read {READ}'),
    ('dict_sdwa', 'dict/sdwa-download-summary.html', 'a992a1bc01190d21797a580ac8c7edc1e9c8aa6447a759ac7b3c17c1ebeb6abd', "EPA's SDWA download summary and data element dictionary", EPA_ECHO, 'https://echo.epa.gov/tools/data-downloads/sdwis-download-summary', f'page as read {READ}'),
    ('cfr_122_21', 'law/t40-122.21-2026-12-17.xml', 'd07736e78091787abb715205e61651e795aa483138b56790eb4225fa499efe4a', '40 CFR 122.21 (application for a permit)', 'eCFR (Office of the Federal Register and GPO)', ECFR('122.21'), 'eCFR point in time 2026-12-17'),
    ('cfr_122_46', 'law/t40-122.46-2026-12-17.xml', 'd8a51bdc4b2c29c9371f1aa1411d2eb59f12edcabff63047f23be68ca99b2272', '40 CFR 122.46 (duration of permits)', 'eCFR (Office of the Federal Register and GPO)', ECFR('122.46'), 'eCFR point in time 2026-12-17'),
    ('cfr_122_6', 'law/t40-122.6-2026-12-17.xml', 'b2fb0b599618179580acc40ca233aa538a7abad8544e7814e72c4242e376f86c', '40 CFR 122.6 (continuation of expiring permits)', 'eCFR (Office of the Federal Register and GPO)', ECFR('122.6'), 'eCFR point in time 2026-12-17'),
    ('cfr_141_203', 'law/t40-141.203-2026-12-17.xml', '60bbfe50219aa588bbc31949c8c8426059a460123eca456e84bf1e069b672cf5', '40 CFR 141.203 (Tier 2 public notice)', 'eCFR (Office of the Federal Register and GPO)', ECFR('141.203'), 'eCFR point in time 2026-12-17'),
    ('cfr_123_26', 'law/t40-123.26-2026-12-17.xml', '806d3478646d89de91669c3d6d3f1d1494b0b40bebcb4f2bb90bd25cb71a98d4', '40 CFR 123.26 (requirements for compliance evaluation programs)', 'eCFR (Office of the Federal Register and GPO)', ECFR('123.26'), 'eCFR point in time 2026-12-17'),
    ('cfr_142_16', 'law/t40-142.16-2026-12-17.xml', '29e83572c1ed69342c08a4fe545f6d3a57f3749adab1daa7b4d128f2301d6465', '40 CFR 142.16 (special primacy requirements)', 'eCFR (Office of the Federal Register and GPO)', ECFR('142.16'), 'eCFR point in time 2026-12-17'),
    ('usc_1342', 'law/usc-33-1342.htm', '80f485f8b65b15811a42e4b18a98d53067c1dbe16e5ce85dddc36156b4506453', '33 U.S.C. 1342 (National pollutant discharge elimination system)', 'U.S. Government Publishing Office (govinfo)',
     'https://www.govinfo.gov/content/pkg/USCODE-2024-title33/html/USCODE-2024-title33-chap26-subchapIV-sec1342.htm', 'United States Code, 2024 edition'),
    ('usc_300g3', 'law/usc-42-300g-3.htm', '918b463ec005640b4d043c64a6e872ea29a01e063316b9bcb1dd2f2a60231890', '42 U.S.C. 300g-3 (Enforcement of drinking water regulations)', 'U.S. Government Publishing Office (govinfo)',
     'https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap6A-subchapXII-partB-sec300g-3.htm', 'United States Code, 2024 edition'),
    ('wac', 'law/wac-173-220-180.html', 'cf7f421c40d237856023702da91638cdbe8e94ad5d67fc8e41430664586b801e', 'WAC 173-220-180 (duration and replacement of permits)', 'Washington State Legislature, Office of the Code Reviser',
     'https://app.leg.wa.gov/WAC/default.aspx?cite=173-220-180', f'page as read {READ}'),
    ('backlog_state', 'ref/npdes-state-individual-permit-backlog_0.pdf', '6c0fab638055147ca058ce6350a23cc96c8f88eeecb3d6243a821ee53c1b17d0', 'FY 2025 End of Year NPDES State-Issued Existing Individual Permit Backlog', 'U.S. Environmental Protection Agency, Office of Water',
     'https://www.epa.gov/system/files/documents/2024-12/npdes-state-individual-permit-backlog_0.pdf', 'based on ICIS-NPDES data as of 2025-10-01'),
    ('backlog_epa', 'ref/npdes-epa-existing-individual-permit-backlog.pdf', '1a8c9be203b07133f89e92ede8fcf9de450c82f62737d70f381df08f73ef833f', 'FY 2025 End of Year NPDES EPA-Issued Existing Individual Permit Backlog', 'U.S. Environmental Protection Agency, Office of Water',
     'https://www.epa.gov/system/files/documents/2024-12/npdes-epa-existing-individual-permit-backlog.pdf', 'based on ICIS-NPDES data as of 2025-10-01'),
    ('backlog_tribal', 'ref/npdes-existing-tribal-individual-permit-backlog.pdf', 'f486b899eba00546197b244655286ce73fcbe814bd3db2c047864bd21cf12bec', 'FY 2025 End of Year NPDES Existing Individual Tribal Permit Backlog', 'U.S. Environmental Protection Agency, Office of Water',
     'https://www.epa.gov/system/files/documents/2024-12/npdes-existing-tribal-individual-permit-backlog.pdf', 'based on ICIS-NPDES data as of 2025-10-01'),
    ('status_page', 'ref/permit-status-reports.html', '3b55c79066a4ead3e1e56456fd6547f83c9beb741d221fe90ba899de96bdff82', "EPA's NPDES Permit Status Reports page (states EPA's backlog rule)", 'U.S. Environmental Protection Agency, Office of Water',
     'https://www.epa.gov/npdes/npdes-permit-status-reports', f'page as read {READ}'),
    ('strategy', 'ref/epa-cwa-npdes-compliance-monitoring-strategy.pdf', '861fb59a16f35791929f9bedae8a581e76dcdfbf603d73dd91386a208c257737', "EPA's Clean Water Act NPDES Compliance Monitoring Strategy (issued 2014)", 'U.S. Environmental Protection Agency, Office of Enforcement and Compliance Assurance',
     'https://www.epa.gov/sites/default/files/2013-09/documents/npdescms.pdf', f'document as read {READ_OVERSIGHT}'),
    ('known_problems', 'ref/echo-known-data-problems.html', '48554964997cc4f27f3e8a9d7ab019ad0395eedf164c64e7f2e0d48737f773e8', "EPA's Known Data Problems page (Washington permit data)", EPA_ECHO,
     'https://echo.epa.gov/resources/echo-data/known-data-problems', f'page as read {READ_OVERSIGHT}'),
    ('system_names', 'us/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv', '455262f3810a6628900bf7dd76df9921cb9d9d5a8821c55d68856783fef0d9b3', 'List of the water systems where a name is left out, by system number; it holds no names', 'Luminari (EPA water lane)',
     'docs/keys/epa-water/every-state/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv in the Atlas repository', 'answer key version 0.7'),
]
OVERSIGHT_DOCS = ('inspections', 'formal_actions', 'site_visits', 'oversight_extract', 'cfr_123_26', 'cfr_142_16', 'strategy', 'known_problems')
for k, rel, sha, typ, party, url, release in DOCS:
    b.doc(k, P(rel), typ, party, url, release, READ_OVERSIGHT if k in OVERSIGHT_DOCS else READ_CASES if k in ('search_ids', 'case_facilities', 'cases', 'case_milestones', 'case_types', 'case_extract', 'ansi') or k.startswith('unl_') else READ, expect_sha=sha)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
manifest_in = json.load(open(P(f'{STATE}/EXTRACT_MANIFEST.json')))
if manifest_in['sources']['npdes_downloads.zip']['members_dated'] != [AS_OF]:
    raise SystemExit(f"the permit as-of date given ({AS_OF}) is not the date of EPA's permit file ({manifest_in['sources']['npdes_downloads.zip']['members_dated']})")
cases_in = json.load(open(P(f'{STATE}/CASE_EXTRACT_MANIFEST.json')))
if cases_in['sources']['case_downloads.zip']['members_dated'] != [CASES_AS_OF] or cases_in['sources']['SDWA_system_search_download.zip']['members_dated'] != [SEARCH_AS_OF]:
    raise SystemExit("the federal case file or the water system search is not the one dated in this builder")
unl_in = json.load(open(P(f'{STATE}/UNLISTED_EXTRACT_MANIFEST.json')))
if any(unl_in['sources'][z_]['sha256'] != m_['sources'][z_]['sha256'] for z_, m_ in (('SDWA_latest_downloads.zip', manifest_in), ('case_downloads.zip', cases_in), ('SDWA_system_search_download.zip', cases_in))):
    raise SystemExit('the third cut was not made from the same EPA zips as the first two')
over_in = json.load(open(P(f'{STATE}/OVERSIGHT_EXTRACT_MANIFEST.json')))
if any(over_in['sources'][z_]['sha256'] != manifest_in['sources'][z_]['sha256'] for z_ in ('npdes_downloads.zip', 'SDWA_latest_downloads.zip')):
    raise SystemExit('the fourth cut was not made from the same EPA zips as the first')
as_of = datetime.date.fromisoformat(AS_OF)


# source texts and quotes ----------------------------------------------------------
def page_text(path):
    """Text of an XML/HTML file as a reader sees it: scripts, styles and tags removed, entities unescaped, whitespace collapsed."""
    t = open(path, encoding='utf-8', errors='replace').read()
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S)
    return bc.norm(html.unescape(re.sub(r'<[^>]+>', ' ', t)))


def pdf_text(path):
    return bc.norm(subprocess.run(['pdftotext', '-layout', path, '-'], check=True, capture_output=True, text=True).stdout)


TXT = {k: (pdf_text(P(rel)) if rel.endswith('.pdf') else page_text(P(rel))) for k, rel, *_ in DOCS if rel.split('.')[-1] in ('xml', 'htm', 'html', 'pdf')}
PLAIN = str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'})
RULE_TXT = "the quote is found word for word in the source's text (tags, scripts and styles removed, entities unescaped, whitespace collapsed; PDFs read with pdftotext -layout); it is stored with the source's own quotation marks and dashes"


def as_printed(dk, typed):
    """The source's own characters for a sentence typed with plain quote marks, returned exactly as the source prints it.
    (EPA's dictionary pages print some sentences twice, once in each of two tables; the first printing is taken.)"""
    t = TXT[dk]
    if bc.norm(typed) not in t.translate(PLAIN):
        raise bc.BuildError(f'quote not found in {dk}: {typed[:70]}')
    i = t.translate(PLAIN).find(bc.norm(typed))
    return t[i:i + len(bc.norm(typed))]


LAW_READ = {'cfr_123_26': READ_OVERSIGHT, 'cfr_142_16': READ_OVERSIGHT}
LAW_SRC = {'cfr_123_26': 'eCFR as of 2026-12-17', 'cfr_142_16': 'eCFR as of 2026-12-17', 'cfr_122_21': 'eCFR as of 2026-12-17', 'cfr_122_46': 'eCFR as of 2026-12-17', 'cfr_122_6': 'eCFR as of 2026-12-17', 'cfr_141_203': 'eCFR as of 2026-12-17',
           'usc_1342': 'United States Code, 2024 edition', 'usc_300g3': 'United States Code, 2024 edition', 'wac': 'Washington Administrative Code as posted by the Code Reviser'}
LAW = [   # (cite, document, place, sentence)
    ('33 U.S.C. 1342(b)(1)(B)', 'usc_1342', 'section 1342(b)(1)(B)', 'are for fixed terms not exceeding five years'),
    ('40 CFR 122.46(a)', 'cfr_122_46', 'section 122.46(a)', 'NPDES permits shall be effective for a fixed term not to exceed 5 years.'),
    ('40 CFR 122.6(a)', 'cfr_122_6', 'section 122.6(a), opening words', 'the conditions of an expired permit continue in force under 5 U.S.C. 558(c) until the effective date of a new permit'),
    ('40 CFR 122.6(a), part 2', 'cfr_122_6', 'section 122.6(a)(1)', 'The permittee has submitted a timely application'),
    ('40 CFR 122.6(a), part 3', 'cfr_122_6', 'section 122.6(a)(2)', 'through no fault of the permittee does not issue a new permit'),
    ('40 CFR 122.6(b)', 'cfr_122_6', 'section 122.6(b)', 'Permits continued under this section remain fully effective and enforceable.'),
    ('40 CFR 122.6(d)', 'cfr_122_6', 'section 122.6(d)(1), second sentence', 'States authorized to administer the NPDES program may continue either EPA or State-issued permits until the effective date of the new permits, if State law allows.'),
    ('40 CFR 122.6(d), part 2', 'cfr_122_6', 'section 122.6(d)(1), third sentence', 'operating without a permit from the time of expiration'),
    ('40 CFR 122.21(d)', 'cfr_122_21', 'section 122.21(d)(2)', 'shall submit a new application 180 days before the existing permit expires'),
    ('40 CFR 122.21(d), part 2', 'cfr_122_21', 'section 122.21(d)(2)(i)', 'but no later than the permit expiration date'),
    ('40 CFR 122.21(d)(1)', 'cfr_122_21', 'section 122.21(d)(1), first sentence', 'Any POTW with a currently effective permit shall submit a new application at least 180 days before the expiration date of the existing permit, unless permission for a later date has been granted by the Director.'),
    ST['state_law'],
    ('42 U.S.C. 300g-3(a)(1)', 'usc_300g3', 'section 300g-3(a)(1)(B)', "beyond the thirtieth day after the Administrator's notification under subparagraph (A), the State has not commenced appropriate enforcement action, the Administrator shall issue an order under subsection (g)"),
    ('42 U.S.C. 300g-3(a)(2)', 'usc_300g3', 'section 300g-3(a)(2)(A), opening words', 'with respect to a period in which a State does not have primary enforcement responsibility for public water systems'),
    ('42 U.S.C. 300g-3(a)(2), part 2', 'usc_300g3', 'section 300g-3(a)(2)(A), closing words', 'the Administrator shall issue an order under subsection (g) requiring the public water system to comply with the requirement, or commence a civil action under subsection (b)'),
    ('40 CFR 141.203(b)', 'cfr_141_203', 'section 141.203(b)(1), first sentence', 'as soon as practical, but no later than 30 days after the system learns of the violation'),
    ('40 CFR 123.26(e)(5)', 'cfr_123_26', 'section 123.26(e), opening words', 'State NPDES compliance evaluation programs shall have procedures and ability for:'),
    ('40 CFR 123.26(e)(5), part 2', 'cfr_123_26', 'section 123.26(e)(5)', 'Inspecting the facilities of all major dischargers at least annually.'),
    ('40 CFR 142.16(o)(2)(i)', 'cfr_142_16', 'section 142.16(o)(2)(i), ground water systems', 'no less frequently than every three years for community water systems, except as provided in paragraph (o)(2)(iii) of this section, and every five years for non-community water systems.'),
    ('40 CFR 142.16(o)(2)(iii)', 'cfr_142_16', 'section 142.16(o)(2)(iii), ground water systems', 'The State may conduct sanitary surveys once every five years for community water systems if the system either provides at least 4-log treatment of viruses'),
    ('40 CFR 142.16(b)(3)(i)', 'cfr_142_16', 'section 142.16(b)(3)(i), surface water systems', 'no less frequently than every three years for community systems and no less frequently than every five years for noncommunity systems.'),
    ('40 CFR 142.16(b)(3)(ii)', 'cfr_142_16', 'section 142.16(b)(3)(ii), surface water systems', 'For community systems determined by the State to have outstanding performance based on prior sanitary surveys, subsequent sanitary surveys may be conducted no less than every five years.'),
]
LAWQ = {}
for cite, dk, place, typed in LAW:
    LAWQ[cite] = (dk, place, as_printed(dk, typed))
    b.law_row(cite, dk, place, LAWQ[cite][2], TXT[dk], LAW_READ.get(dk, READ), RULE_TXT)
Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
DEFS = [   # EPA's own definitions: (name, document, place, sentence)
    ('VERSION_NMBR', 'dict_npdes', 'data element VERSION_NMBR', 'A "0" indicates the most recent or current permit version.'),
    ('PERMIT_STATUS_CODE', 'dict_npdes', 'data element PERMIT_STATUS_CODE', 'Effective (EFF), Administratively Continued (ADC), Expired (EXP), Not Needed (NON), Pending (PND), Retired (RET), or Terminated (TRM)'),
    ('EXPIRATION_DATE', 'dict_npdes', 'data element EXPIRATION_DATE', 'The date the permit expired or is scheduled to expire (MM/DD/YYYY).'),
    ('FACILITY_UIN', 'dict_npdes', 'data element FACILITY_UIN', 'The number assigned by the Facility Registry Service (FRS) that is used to associate facility records from multiple environmental database systems that are known or believed to represent the same facility.'),
    ('Resolved', 'dict_sdwa', 'data element VIOLATION_STATUS, Resolved', 'The violation has at least one resolving enforcement action'),
    ('Archived', 'dict_sdwa', 'data element VIOLATION_STATUS, Archived', 'The violation is not Resolved, but is more than five years past its noncompliance period end date.'),
    ('Archived, inactive systems', 'dict_sdwa', 'data element VIOLATION_STATUS, Archived, second sentence', 'Unresolved violations are also marked as Archived when a system ceases operations (becomes inactive).'),
    ('Addressed', 'dict_sdwa', 'data element VIOLATION_STATUS, Addressed', 'The violation is not Resolved or Archived, and is addressed by one or more formal enforcement actions'),
    ('Unaddressed', 'dict_sdwa', 'data element VIOLATION_STATUS, Unaddressed', 'The violation is not Resolved or Archived, and has not been addressed by formal enforcement.'),
    ('PRIMACY_TYPE', 'dict_sdwa', 'data element PRIMACY_TYPE', 'Note that EPA direct implementation programs, except for Wyoming, are tribal primacy programs.'),
    ('PWSID', 'dict_sdwa', 'data element PWSID', 'The PWSID consists of a two-letter state or region code, followed by seven digits.'),
    ('STATE_SERVED', 'dict_sdwa', 'data element STATE_SERVED', 'State that the facility is serving.'),
    ('TRIBAL_CODE', 'dict_sdwa', 'data element TRIBAL_CODE', 'EPA code which represents the Indian reservation or Alaska Remote Village being served by a Water System.'),
    ('Indian country data caveat', 'dict_sdwa', 'data quality caveat beside TRIBAL_CODE', 'EPA makes no claims regarding the accuracy or precision of data concerning Indian country locations or tribal boundaries on the ECHO website.'),
    ('POPULATION_SERVED_COUNT', 'dict_sdwa', 'data element POPULATION_SERVED_COUNT', 'Estimated average daily population served by a system.'),
    ('backlog', 'status_page', "paragraph on EPA's backlog reports", 'EPA considers existing permits (both individual and general) backlogged if the permit is in need of reissuance but the permitting authority does not reissue the permit by or before 180 days after the expiration date.'),
    ('backlog, state definitions', 'status_page', "paragraph on EPA's backlog reports, next sentence", 'EPA recognizes that state permitting authorities may have their own definitions of backlog.'),
    ('AGENCY_TYPE_CODE', 'dict_npdes', 'data element AGENCY_TYPE_CODE', 'A three character code indicating the type of organization issuing or granting a permit.'),
    ('AGENCY_TYPE_CODE, state', 'dict_npdes', 'code table for AGENCY_TYPE_CODE, ST6', 'ST6 State'),
    ('AGENCY_TYPE_CODE, EPA', 'dict_npdes', 'code table for AGENCY_TYPE_CODE, EP6', 'EP6 U.S. EPA'),
    ('MAJOR_MINOR_STATUS_FLAG', 'dict_npdes', 'data element MAJOR_MINOR_STATUS_FLAG', 'A 1-character code that designates the facility as a major discharger (M), non-major discharger (N)'),
    ('ACTUAL_END_DATE', 'dict_npdes', 'data element ACTUAL_END_DATE', 'Identifies the calendar date of the listed inspection (MM/DD/YYYY).'),
    ('STATE_EPA_FLAG', 'dict_npdes', 'data element STATE_EPA_FLAG', 'Identifies the agency lead (S = State, E = EPA) for the listed inspection.'),
    ('SETTLEMENT_ENTERED_DATE', 'dict_npdes', 'data element SETTLEMENT_ENTERED_DATE', 'The date of the enforcement action (MM/DD/YYYY).'),
    ('FED_PENALTY_ASSESSED_AMT', 'dict_npdes', 'data element FED_PENALTY_ASSESSED_AMT', 'The dollar amount of federal civil penalties assessed or agreed to at a formal enforcement action.'),
    ('STATE_LOCAL_PENALTY_AMT', 'dict_npdes', 'data element STATE_LOCAL_PENALTY_AMT', 'The dollar amount of state or local civil penalties assessed or agreed to at a formal enforcement action.'),
    ('SUBMISSIONYEARQUARTER', 'dict_sdwa', 'data element SUBMISSIONYEARQUARTER', 'Fiscal year and quarter of the quarterly snapshot of SDWIS.'),
    ('inspection goal', 'strategy', 'core program, major facilities', 'goal for state and regional inspection of major permittees is a minimum frequency of at least one comprehensive inspection every two years.'),
    ('inspection goal, alternative', 'strategy', 'alternative for major facilities in compliance', 'inspection frequency to one comprehensive inspection every three years for NPDES major facilities that are in compliance'),
    ('Washington data alert', 'known_problems', 'entry for Washington, first sentence', 'The Washington State Department of Ecology has a separate State database to collect the data that flows to EPA.'),
    ('Washington data alert, what to do', 'known_problems', 'entry for Washington, on verifying data', 'Users should verify data both via the PARIS permit database'),
]
DEFQ = {}
for name, dk, place, typed in DEFS:
    text = as_printed(dk, typed)
    DEFQ[name] = (dk, place, text, b.quote(dk, place, text, 'definition_text', TXT[dk], RULE_TXT))
QD = lambda name: f'[Q:{S(DEFQ[name][3])}]'


# EPA's files ---------------------------------------------------------------------------
def rows_of(key):
    with open(b.doc_paths[key], newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def day(s):
    m, d_, y = s.split('/')
    return datetime.date(int(y), int(m), int(d_))


iso = lambda s: day(s).isoformat() if s else ''
yes_no = lambda v: 'yes' if v else 'no'
tally = lambda it: dict(sorted(collections.Counter(it).items()))
CODES = collections.defaultdict(dict)
for r in rows_of('codes'):
    CODES[r['VALUE_TYPE']][r['VALUE_CODE']] = r['VALUE_DESCRIPTION']

# discharge permits ------------------------------------------------------------------------
PERMIT_ROWS = rows_of('permits')
FAC = {r['NPDES_ID']: r for r in rows_of('facilities')}
by_number = collections.defaultdict(list)
for r in PERMIT_ROWS:
    by_number[r['EXTERNAL_PERMIT_NMBR']].append(r)
current = [r for r in PERMIT_ROWS if r['VERSION_NMBR'] == '0']
if len(current) != len(by_number) or any(sum(1 for r in v if r['VERSION_NMBR'] == '0') != 1 for v in by_number.values()):
    raise bc.BuildError('a permit number without exactly one version 0 row')
IND = sorted((r for r in current if r['PERMIT_TYPE_CODE'] == 'NPD'), key=lambda r: r['EXTERNAL_PERMIT_NMBR'])
num = lambda r: r['EXTERNAL_PERMIT_NMBR']
major = lambda r: r['MAJOR_MINOR_STATUS_FLAG'] == 'M'
status = lambda r: r['PERMIT_STATUS_CODE']
issuer = lambda r: r['AGENCY_TYPE_CODE']
ADC = [r for r in IND if status(r) == 'ADC']
EFF = [r for r in IND if status(r) == 'EFF']
IN_FORCE = ADC + EFF
if any(not r['EXPIRATION_DATE'] for r in ADC):
    raise bc.BuildError('a continued permit without an end date')


def years_past(r):
    e = day(r['EXPIRATION_DATE'])
    return as_of.year - e.year - (1 if (as_of.month, as_of.day) < (e.month, e.day) else 0)


days_past = lambda r: (as_of - day(r['EXPIRATION_DATE'])).days
BUCKETS = [('under_1', 'under 1 year', 0, 1), ('1_to_2', '1 year', 1, 2), ('2_to_5', '2 to 4 years', 2, 5), ('5_to_10', '5 to 9 years', 5, 10), ('over_10', '10 years or more', 10, 10 ** 6)]
bucket = lambda r: next(k for k, _, lo, hi in BUCKETS if lo <= years_past(r) < hi)
FIVE = [r for r in ADC if years_past(r) >= 5]
LATE = [r for r in ADC if days_past(r) > 180]
SI, EI = ST['state_issuer_code'], ST['epa_issuer_code']
if set(issuer(r) for r in IND) - {SI, EI}:
    raise bc.BuildError('an issuer code this state table does not name')
TRB = [r for r in ADC if FAC[num(r)]['FACILITY_TYPE_CODE'] == 'TRB']
OLDEST = sorted(ADC, key=lambda r: (day(r['EXPIRATION_DATE']), num(r)))[:2]
both_dates = [r for r in IND if r['EXPIRATION_DATE'] and r['EFFECTIVE_DATE']]
term_days = lambda r: (day(r['EXPIRATION_DATE']) - day(r['EFFECTIVE_DATE'])).days
LONG = [r for r in both_dates if term_days(r) > 1827]
OUT_OF_STATE = [r for r in IND if FAC[num(r)]['STATE_CODE'] != STATE]
ISSUER_WORDS = {c: tally(r['ISSUING_AGENCY'] or '(blank)' for r in IND if issuer(r) == c) for c in (SI, EI)}
# EPA's permit type and facility type words, from the dictionary page's own code tables
PTYPE = {'NPD': 'NPDES Individual Permit', 'NGP': 'NPDES Master General Permit', 'GPC': 'General Permit Covered Facility', 'SNN': 'State Issued Master General Permit (Non-NPDES)',
         'IIU': 'Individual IU Permit (Non-NPDES)', 'APR': 'Associated Permit Record', 'UFT': 'Unpermitted Facility'}
FTYPE = {'CNG': 'County Government', 'COR': 'Corporation', 'CTG': 'Municipality', 'DIS': 'District', 'FDF': 'Federal Facility (U.S. Government)', 'MWD': 'Municipal or Water District',
         'POF': 'Privately Owned Facility', 'STF': 'State Government', 'TRB': 'Tribal Government', '': '(blank)'}
for code, words in list(PTYPE.items()) + [(c, w) for c, w in FTYPE.items() if c]:
    if f'{code} {words}' not in TXT['dict_npdes']:
        raise bc.BuildError(f"EPA's dictionary page does not print '{code} {words}'")
PSTATUS = {'EFF': 'Effective', 'ADC': 'Administratively Continued', 'EXP': 'Expired', 'NON': 'Not Needed', 'PND': 'Pending', 'RET': 'Retired', 'TRM': 'Terminated'}
for code, words in PSTATUS.items():
    if f'{words} ({code})' not in DEFQ['PERMIT_STATUS_CODE'][2]:
        raise bc.BuildError('status word not in EPA\'s definition: ' + code)

PERMIT_COLS = ['EXTERNAL_PERMIT_NMBR', 'VERSION_NMBR', 'PERMIT_TYPE_CODE', 'PERMIT_STATUS_CODE', 'MAJOR_MINOR_STATUS_FLAG', 'FACILITY_TYPE_INDICATOR', 'PERMIT_NAME', 'AGENCY_TYPE_CODE',
               'ISSUING_AGENCY', 'ORIGINAL_ISSUE_DATE', 'ISSUE_DATE', 'EFFECTIVE_DATE', 'EXPIRATION_DATE', 'RETIREMENT_DATE', 'TERMINATION_DATE', 'STATE_WATER_BODY_NAME']
FAC_COLS = ['FACILITY_UIN', 'FACILITY_TYPE_CODE', 'FACILITY_NAME', 'CITY', 'COUNTY_CODE', 'STATE_CODE', 'ZIP']
ID_P, ST_P = 'epa_npdes_permit_number', 'epa_icis_npdes_individual_permit'
b.columns_kept[ST_P] = {'ICIS_PERMITS.csv': PERMIT_COLS, 'ICIS_FACILITIES.csv': FAC_COLS,
                        'added by the builder': ['Whole Years Past End Date', 'Days Past End Date', 'Issued Term In Days', 'As Of']}
PREC = {}
for r in IND:
    f = {c: r[c] for c in PERMIT_COLS}
    f.update({'Facility Row: ' + c: FAC[num(r)][c] for c in FAC_COLS})
    f['As Of'] = AS_OF
    if status(r) == 'ADC':
        f['Whole Years Past End Date'] = str(years_past(r))
        f['Days Past End Date'] = str(days_past(r))
    if r['EXPIRATION_DATE'] and r['EFFECTIVE_DATE']:
        f['Issued Term In Days'] = str(term_days(r))
    PREC[num(r)] = b.record(ST_P, REL_P, 'npdes:' + num(r), ID_P, r['PERMIT_NAME'], f, 'permits')

ID_I, ST_I = 'epa_icis_agency_type_code', 'epa_icis_npdes_individual_permit_counts_by_issuer'
ISSUER_NAME = {SI: f"issuer code {SI} (ISSUING_AGENCY 'State'): {ST['permit_agency']}", EI: f"issuer code {EI}: EPA Region {REGION}"}
IREC = {}
for c in (SI, EI):
    f = {'AGENCY_TYPE_CODE': c, 'As Of': AS_OF, 'Individual Permits, Current Version': str(sum(1 for r in IND if issuer(r) == c)),
         'In Force (Effective Or Administratively Continued)': str(sum(1 for r in IN_FORCE if issuer(r) == c)),
         'Effective (EFF)': str(sum(1 for r in EFF if issuer(r) == c)), 'Administratively Continued (ADC)': str(sum(1 for r in ADC if issuer(r) == c)),
         'Administratively Continued More Than 180 Days Past End Date': str(sum(1 for r in LATE if issuer(r) == c)),
         'ISSUING_AGENCY Values On These Rows': ISSUER_WORDS[c]}
    IREC[c] = b.record(ST_I, REL_P, f'npdes-issuer:{STATE}:{c}', ID_I, ISSUER_NAME[c], f, 'permits')

# EPA's own backlog reports (a different date: ICIS-NPDES data as of 2025-10-01)
BACKLOG_AS_OF = '2025-10-01'
if 'Based on ICIS-NPDES Data as of October 1, 2025' not in TXT['backlog_state'] or 'Based on ICIS-NPDES Data as of October 1, 2025' not in TXT['backlog_epa'] \
   or 'Based on ICIS-NPDES Data as of October 1, 2025' not in TXT['backlog_tribal']:
    raise bc.BuildError("an EPA backlog report is not the one dated October 1, 2025")
BREC, BLINE = {}, {}
for dk, ent, title in (('backlog_state', SI, 'State-issued existing individual permits'), ('backlog_epa', EI, 'EPA-issued existing individual permits'),
                       ('backlog_tribal', EI, 'Existing individual tribal permits')):
    m = re.findall(rf'(?<![\w.]){REGION} {STATE} ([\d,]+) ([\d,]+) ([\d.]+%)', TXT[dk])
    if len(m) != 1:
        raise bc.BuildError(f"EPA's report {dk} does not hold one line for {STATE}")
    line = f'{REGION} {STATE} {m[0][0]} {m[0][1]} {m[0][2]}'
    qid = b.quote(dk, f"table row for EPA Region {REGION}, {STATE}", line, 'published_figure', TXT[dk], RULE_TXT)
    BLINE[dk] = {'universe': int(m[0][0].replace(',', '')), 'backlogged': int(m[0][1].replace(',', '')), 'percent': m[0][2], 'qid': qid, 'title': title}
    f = {'Report': next(x[3] for x in DOCS if x[0] == dk), 'Data As Of': BACKLOG_AS_OF, 'EPA Region': REGION, 'State': STATE, 'Universe': m[0][0], 'Backlogged': m[0][1],
         'Percent Backlogged': m[0][2], 'Row As Printed': line}
    BREC[dk] = b.record('epa_npdes_backlog_report_fy2025', 'FY 2025 end of year (ICIS-NPDES data as of 2025-10-01)', f'npdes-issuer:{STATE}:{ent}', ID_I, ISSUER_NAME[ent], f, dk,
                        extra={'quote_ids': [qid]})

# drinking water -------------------------------------------------------------------------------
SYS = {r['PWSID']: r for r in rows_of('systems')}
NAME_OUT = '[name left out]'          # key v0.7: a system whose name may be a private person's is listed by its number; its name, organization and contact go before anything is counted or written
with open(P('us/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv'), encoding='utf-8') as fh:
    LEFT = sorted(r['system'] for r in csv.DictReader(fh, delimiter='\t') if r['system'] in SYS)
for p in LEFT:
    SYS[p].update({c: NAME_OUT for c in ('PWS_NAME', 'ORG_NAME', 'ADMIN_NAME') if SYS[p][c].strip()})
if {r['SUBMISSIONYEARQUARTER'] for r in SYS.values()} != {ST['quarter']}:
    raise bc.BuildError('the water system file is not all ' + ST['quarter'])
STATE_SYS = sorted(p for p, r in SYS.items() if r['PRIMACY_AGENCY_CODE'] == STATE)          # primacy agency, never the mailing STATE_CODE
REG_SYS = sorted(p for p, r in SYS.items() if r['PRIMACY_AGENCY_CODE'] != STATE)
if {SYS[p]['PRIMACY_AGENCY_CODE'] for p in REG_SYS} != {REGION} or {SYS[p]['PRIMACY_TYPE'] for p in REG_SYS} != {'Tribal'} or {SYS[p]['PRIMACY_TYPE'] for p in STATE_SYS} != {'State'}:
    raise bc.BuildError('a water system outside the two primacy groups this state table names')
active = lambda p: SYS[p]['PWS_ACTIVITY_CODE'] == 'A'
pop = lambda p: int(SYS[p]['POPULATION_SERVED_COUNT'] or 0)
STATE_ACT = [p for p in STATE_SYS if active(p)]
REG_ACT = [p for p in REG_SYS if active(p)]
counties, cities = collections.defaultdict(set), collections.defaultdict(set)
for g in rows_of('geo'):
    if g['COUNTY_SERVED']:
        counties[g['PWSID']].add(g['COUNTY_SERVED'])
    if g['CITY_SERVED']:
        cities[g['PWSID']].add(g['CITY_SERVED'])

# EPA-run systems the file does not list as serving the state, tied to it another way; kept in names of their own and never added to the lists above
UNL = {r['PWSID']: r for r in rows_of('unl_systems')}
if set(UNL) & set(SYS) or {r['PRIMACY_AGENCY_CODE'] for r in UNL.values()} != {REGION}:
    raise bc.BuildError('the third cut holds a system the first already holds, or one outside the region')
UTRIBE, USTATE, UCOUNTY = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
for g in rows_of('unl_geo'):
    for col, box in (('TRIBAL_CODE', UTRIBE), ('STATE_SERVED', USTATE)):
        if g[col]:
            box[g['PWSID']].add(g[col])
    if g['AREA_TYPE_CODE'] == 'CN' and g['ANSI_ENTITY_CODE']:
        UCOUNTY[g['PWSID']].add(g['ANSI_ENTITY_CODE'])
UPREFIX = unl_in['id_prefix']
if {REGION + r['ANSI_STATE_CODE'] for r in rows_of('ansi')} != {UPREFIX}:
    raise bc.BuildError("the ID prefix is not the region and EPA's number for the state")
BY_CODE = {p for p in UNL if any(ST['name'].lower() in CODES['TRIBAL_CODE'][c].lower() for c in UTRIBE[p])}
BY_ID = set(UNL) - BY_CODE
if any(not p.startswith(UPREFIX) for p in BY_ID):
    raise bc.BuildError('a system with neither a tribe code naming the state nor the ID prefix')
basis = lambda p: 'tribe code' if p in BY_CODE else 'ID number only'
uact = lambda p: UNL[p]['PWS_ACTIVITY_CODE'] == 'A'
UACT = sorted(p for p in UNL if uact(p))
UFAC = {r['PWSID']: r['REGISTRY_ID'] for r in rows_of('unl_search')}
UCASES = collections.defaultdict(set)
for r in rows_of('unl_cases'):
    UCASES[r['REGISTRY_ID']].add(r['CASE_NUMBER'])

file_rows = enforcement_only = 0
FORMAL_AT = collections.defaultdict(set)            # every formal action date the drinking water file holds at a system, on any violation or none
VIO, LINKS = {}, collections.defaultdict(set)      # one violation = one distinct (PWSID, VIOLATION_ID); the file repeats it once per linked action
with open(b.doc_paths['violations'], newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        file_rows += 1
        if r['ENF_ACTION_CATEGORY'] == 'Formal':
            FORMAL_AT[r['PWSID']].add(day(r['ENFORCEMENT_DATE']))
        if not r['VIOLATION_ID']:
            enforcement_only += 1
            continue
        k = (r['PWSID'], r['VIOLATION_ID'])
        VIO.setdefault(k, r)
        if r['ENFORCEMENT_ID']:
            LINKS[k].add((r['ENFORCEMENT_DATE'], r['ENFORCEMENT_ID'], r['ENFORCEMENT_ACTION_TYPE_CODE'], r['ENF_ACTION_CATEGORY']))
PN_ROWS = rows_of('pn')
PN = collections.defaultdict(set)
for r in PN_ROWS:
    PN[(r['PWSID'], r['RELATED_VIOLATION_ID'])].add(r['PN_VIOLATION_ID'])
UVIO = {}
for r in rows_of('unl_violations'):
    if r['VIOLATION_ID']:
        k = (r['PWSID'], r['VIOLATION_ID'])
        UVIO.setdefault(k, r)
        if r['ENFORCEMENT_ID']:
            LINKS[k].add((r['ENFORCEMENT_DATE'], r['ENFORCEMENT_ID'], r['ENFORCEMENT_ACTION_TYPE_CODE'], r['ENF_ACTION_CATEGORY']))
for r in rows_of('unl_pn'):
    PN[(r['PWSID'], r['RELATED_VIOLATION_ID'])].add(r['PN_VIOLATION_ID'])
health = lambda v: v['IS_HEALTH_BASED_IND'] == 'Y'
vstatus = lambda v: v['VIOLATION_STATUS']
STATE_SET, STATE_ACT_SET, REG_ACT_SET = set(STATE_SYS), set(STATE_ACT), set(REG_ACT)
V_STATE = {k: v for k, v in VIO.items() if k[0] in STATE_SET}
V_STATE_ACT = {k: v for k, v in V_STATE.items() if k[0] in STATE_ACT_SET}
V_REG_ACT = {k: v for k, v in VIO.items() if k[0] in REG_ACT_SET}
STATUSES = ['Resolved', 'Archived', 'Addressed', 'Unaddressed']
by_status = lambda vs, hb: {s: sum(1 for v in vs.values() if health(v) == hb and vstatus(v) == s) for s in STATUSES}
formal_dates = lambda k: [day(d_) for d_, _, _, cat in LINKS[k] if cat == 'Formal']
all_formal_before = lambda k: bool(formal_dates(k)) and max(formal_dates(k)) < day(VIO[k]['COMPL_PER_BEGIN_DATE'])
rule_words = lambda v: f"{CODES['RULE_CODE'][v['RULE_CODE']]} ({v['RULE_CODE']})"


def group(vs, st):
    """The health-based violations of one status in a set, with what EPA's file links to them."""
    g = {k: v for k, v in vs.items() if health(v) and vstatus(v) == st}
    systems = sorted({k[0] for k in g})
    out = {'violations': len(g), 'systems': len(systems), 'system_ids': systems, 'population_estimates_summed': sum(pop(p) for p in systems),
           'by_rule': tally(rule_words(v) for v in g.values()), 'by_violation_code': tally(v['VIOLATION_CODE'] for v in g.values()),
           'by_public_notification_tier': tally(v['PUBLIC_NOTIFICATION_TIER'] for v in g.values()), 'tier_2': sum(1 for v in g.values() if v['PUBLIC_NOTIFICATION_TIER'] == '2'),
           'by_period_begin_year': tally(v['COMPL_PER_BEGIN_DATE'][-4:] for v in g.values()),
           'earliest_period_begin': min(day(v['COMPL_PER_BEGIN_DATE']) for v in g.values()).isoformat(),
           'with_any_linked_enforcement': sum(1 for k in g if LINKS[k]), 'with_formal_enforcement': sum(1 for k in g if formal_dates(k)),
           'every_formal_action_dated_before_period_began': sum(1 for k in g if all_formal_before(k)),
           'with_linked_public_notice_violation': sum(1 for k in g if PN[k]),
           'systems_by_type': tally(SYS[p]['PWS_TYPE_CODE'] for p in systems), 'systems_by_owner_type': tally(SYS[p]['OWNER_TYPE_CODE'] for p in systems)}
    per = []
    for p in systems:
        mine = [v for k, v in g.items() if k[0] == p]
        per.append({'pwsid': p, 'name': SYS[p]['PWS_NAME'], 'pws_type': SYS[p]['PWS_TYPE_CODE'], 'owner_type': SYS[p]['OWNER_TYPE_CODE'], 'population_estimate': pop(p),
                    'violations': len(mine), 'by_rule_code': tally(v['RULE_CODE'] for v in mine), 'by_violation_code': tally(v['VIOLATION_CODE'] for v in mine),
                    'earliest_period_begin': min(day(v['COMPL_PER_BEGIN_DATE']) for v in mine).isoformat(), 'latest_period_begin': max(day(v['COMPL_PER_BEGIN_DATE']) for v in mine).isoformat(),
                    'with_any_linked_enforcement': sum(1 for k in g if k[0] == p and LINKS[k])})
    return g, out, per


U_ST, U_ST_T, U_ST_SYS = group(V_STATE_ACT, 'Unaddressed')
A_ST, A_ST_T, A_ST_SYS = group(V_STATE_ACT, 'Addressed')
U_RG, U_RG_T, U_RG_SYS = group(V_REG_ACT, 'Unaddressed')
A_RG, A_RG_T, A_RG_SYS = group(V_REG_ACT, 'Addressed')
V_UNL_ACT = {k: v for k, v in UVIO.items() if uact(k[0]) and health(v)}
U_UN = {k: v for k, v in sorted(V_UNL_ACT.items()) if vstatus(v) == 'Unaddressed'}
if any(vstatus(v) == 'Addressed' for v in V_UNL_ACT.values()) or any(formal_dates(k) or not UFAC.get(k[0]) or UCASES.get(UFAC[k[0]]) for k in U_UN) or any(k[0] not in BY_CODE for k in U_UN):
    raise bc.BuildError("F09's sentences would not hold")
if any(v['COMPL_PER_BEGIN_DATE'] != v['NON_COMPL_PER_BEGIN_DATE'] for g in (U_ST, A_ST, U_RG, A_RG, U_UN) for v in g.values()):
    raise bc.BuildError("a listed violation's two period-begin columns differ; the reports print one date")

# federal orders at the systems whose Unaddressed violations are named: EPA's separate case file, joined on EPA's facility ID, never on a name
FACILITY_ID = {r['PWSID']: r['REGISTRY_ID'] for r in rows_of('search_ids')}
ID_USES = collections.Counter(v for v in FACILITY_ID.values() if v)
CASE = {r['ACTIVITY_ID']: r for r in rows_of('cases')}
CASE_FAC, CASE_TYPE, CASE_FINAL = collections.defaultdict(dict), collections.defaultdict(set), collections.defaultdict(set)
for r in rows_of('case_facilities'):
    CASE_FAC[r['REGISTRY_ID']][r['ACTIVITY_ID']] = r['FACILITY_NAME']
for r in rows_of('case_types'):
    CASE_TYPE[r['ACTIVITY_ID']].add(r['ENF_TYPE_DESC'])
for r in rows_of('case_milestones'):
    if r['SUB_ACTIVITY_TYPE_DESC'] == 'Final Order Issued':
        CASE_FINAL[r['ACTIVITY_ID']].add(day(r['ACTUAL_DATE']))
OPEN_BEGAN = collections.defaultdict(list)
for g in (U_ST, U_RG):
    for k, v in g.items():
        OPEN_BEGAN[k[0]].append(day(v['COMPL_PER_BEGIN_DATE']))
ORDERS = collections.defaultdict(list)      # system -> [(final order date, ACTIVITY_ID)]
for p in sorted(OPEN_BEGAN):
    if not FACILITY_ID.get(p):
        raise bc.BuildError('a named system has no EPA facility ID: the packet would have to say so for ' + p)
    for c in CASE_FAC.get(FACILITY_ID[p], {}):
        if CASE[c]['ACTIVITY_TYPE_DESC'] != 'Administrative - Formal' or len(CASE_FINAL[c]) != 1:
            raise bc.BuildError('a federal case at a named system is not a formal order with one final date: ' + CASE[c]['CASE_NUMBER'])
        ORDERS[p].append((min(CASE_FINAL[c]), c))
    ORDERS[p].sort()
ORDERS = {p: v for p, v in ORDERS.items() if v}
before_all = lambda p, d_: d_ < min(OPEN_BEGAN[p])
if not all(before_all(p, d_) for p, v in ORDERS.items() for d_, _ in v):
    raise bc.BuildError('an order is not dated before the violations listed: the sentences in F05 and F08 would not hold')
# EPA's own words on what each order was about, found word for word in the case's ENF_SUMMARY_TEXT
ORDER_WORDS = {'WA': {
    '10-2012-0060': ['failed to conduct required monitoring, report violations to their customers, and submit reports to the Region 10 Drinking Water Program'],
    '10-2019-0021': ['failed to correct significant deficiencies pertaining to the system, did not conduct required monitoring for nitrate, and did not sample at the correct locations for nitrate and coliform'],
    '10-2023-0023': ['The Spokane Tribe of Indians failed to obtain a certified water operator for the five community water systems.', 'the Respondent has agreed to certify at least one water operator by December 31, 2023'],
    '10-2026-0048': ['develop and submit a Lead Service Line Inventory; notify customers served by lead, galvanized, or unknown service lines; and make the Lead Service Line Inventory publicly available']}}[STATE]
order_cases = sorted({c for v in ORDERS.values() for _, c in v}, key=lambda c: CASE[c]['CASE_NUMBER'])
if [CASE[c]['CASE_NUMBER'] for c in order_cases] != sorted(ORDER_WORDS):
    raise bc.BuildError("the orders found are not the ones this state table holds EPA's words for")
OQ = {c: [b.quote('cases', f"case {CASE[c]['CASE_NUMBER']}, ENF_SUMMARY_TEXT", w, 'case_summary_text', bc.norm(CASE[c]['ENF_SUMMARY_TEXT']),
                  "the quote is found word for word in the case row's ENF_SUMMARY_TEXT (whitespace collapsed)") for w in ORDER_WORDS[CASE[c]['CASE_NUMBER']]] for c in order_cases}

SYS_COLS = ['SUBMISSIONYEARQUARTER', 'PWSID', 'PWS_NAME', 'PRIMACY_AGENCY_CODE', 'PRIMACY_TYPE', 'EPA_REGION', 'PWS_ACTIVITY_CODE', 'PWS_DEACTIVATION_DATE', 'PWS_TYPE_CODE', 'OWNER_TYPE_CODE',
            'POPULATION_SERVED_COUNT', 'SERVICE_CONNECTIONS_COUNT', 'GW_SW_CODE', 'PRIMARY_SOURCE_CODE', 'IS_WHOLESALER_IND', 'IS_SCHOOL_OR_DAYCARE_IND', 'ORG_NAME', 'ADMIN_NAME',
            'FIRST_REPORTED_DATE', 'LAST_REPORTED_DATE']
NEVER_READ = ['EMAIL_ADDR', 'PHONE_NUMBER', 'PHONE_EXT_NUMBER', 'FAX_NUMBER', 'ALT_PHONE_NUMBER', 'ADDRESS_LINE1', 'ADDRESS_LINE2', 'CITY_NAME', 'ZIP_CODE', 'COUNTRY_CODE', 'STATE_CODE']
ID_S, ST_S = 'epa_sdwis_pwsid', 'epa_sdwis_public_water_system'
b.columns_kept[ST_S] = {'SDWA_PUB_WATER_SYSTEMS.csv': SYS_COLS, 'SDWA_GEOGRAPHIC_AREAS.csv': ['COUNTY_SERVED', 'CITY_SERVED'],
                        'never read into a record (the contact\'s mailing address and contact details)': NEVER_READ}
SREC = {}
for p in STATE_ACT + REG_SYS:      # every active state-primacy system, and every Region 10 primacy system, active or not
    f = {c: SYS[p][c] for c in SYS_COLS}
    f['COUNTY_SERVED'], f['CITY_SERVED'] = sorted(counties[p]), sorted(cities[p])
    SREC[p] = b.record(ST_S, REL_D, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], f, 'systems')

b.columns_kept[ST_S]['SDWA_GEOGRAPHIC_AREAS.csv, for the systems not listed as serving the state'] = ['TRIBAL_CODE', 'STATE_SERVED', 'ANSI_ENTITY_CODE']
b.columns_kept[ST_S]['added by the builder, for the same systems'] = ['Tied To The State By']
for p in sorted(UNL):      # the systems EPA does not list as serving the state: same columns, and what ties each one to it
    f = {c: UNL[p][c] for c in SYS_COLS}
    f.update({'TRIBAL_CODE': [f"{c}: {CODES['TRIBAL_CODE'][c]}" for c in sorted(UTRIBE[p])], 'STATE_SERVED': sorted(USTATE[p]), 'ANSI_ENTITY_CODE (county)': sorted(UCOUNTY[p]), 'Tied To The State By': basis(p)})
    SREC[p] = b.record(ST_S, REL_D, 'pws:' + p, ID_S, UNL[p]['PWS_NAME'], f, 'unl_systems')

VIO_COLS = ['SUBMISSIONYEARQUARTER', 'PWSID', 'VIOLATION_ID', 'VIOLATION_CODE', 'VIOLATION_CATEGORY_CODE', 'IS_HEALTH_BASED_IND', 'CONTAMINANT_CODE', 'RULE_CODE', 'RULE_GROUP_CODE', 'RULE_FAMILY_CODE',
            'COMPL_PER_BEGIN_DATE', 'COMPL_PER_END_DATE', 'NON_COMPL_PER_BEGIN_DATE', 'NON_COMPL_PER_END_DATE', 'VIOLATION_STATUS', 'PUBLIC_NOTIFICATION_TIER', 'CALCULATED_RTC_DATE',
            'VIOL_FIRST_REPORTED_DATE', 'VIOL_LAST_REPORTED_DATE']
ST_V = 'epa_sdwis_health_based_violation_open_status'
b.columns_kept[ST_V] = {'SDWA_VIOLATIONS_ENFORCEMENT.csv': VIO_COLS + ['ENFORCEMENT_DATE', 'ENFORCEMENT_ID', 'ENFORCEMENT_ACTION_TYPE_CODE', 'ENF_ACTION_CATEGORY'],
                        'SDWA_PN_VIOLATION_ASSOC.csv': ['PN_VIOLATION_ID'], 'added by the builder': ['Every Linked Formal Action Is Dated Before The Period Began']}
VREC = {}
act_words = lambda a: f"{iso(a[0])} {CODES['ENFORCEMENT_ACTION_TYPE_CODE'][a[2]]} ({a[2]}), {a[3]}"
for g in (U_ST, A_ST, U_RG, A_RG, U_UN):
    for k in sorted(g):
        v = g[k]
        f = {c: v[c] for c in VIO_COLS}
        f['Linked Enforcement Actions (ENFORCEMENT_DATE, ENFORCEMENT_ID, ENFORCEMENT_ACTION_TYPE_CODE, ENF_ACTION_CATEGORY)'] = [list(a) for a in sorted(LINKS[k], key=lambda a: (day(a[0]), a[1]))]
        f['Linked Public Notice Violations (PN_VIOLATION_ID)'] = sorted(PN[k])
        f['Every Linked Formal Action Is Dated Before The Period Began'] = 'no formal action is linked' if not formal_dates(k) else ('yes' if all_formal_before(k) else 'no')
        VREC[k] = b.record(ST_V, REL_D, 'pws:' + k[0], ID_S, (SYS if k[0] in SYS else UNL)[k[0]]['PWS_NAME'], f, 'violations' if k[0] in SYS else 'unl_violations')

ST_O = 'epa_federal_formal_order_at_water_system'
CASE_COLS = ['CASE_NUMBER', 'CASE_NAME', 'REGION_CODE', 'FISCAL_YEAR', 'ACTIVITY_TYPE_DESC', 'ACTIVITY_STATUS_DESC', 'ACTIVITY_STATUS_DATE', 'LEAD', 'ENF_OUTCOME_DESC', 'ENF_SUMMARY_TEXT']
b.columns_kept[ST_O] = {'CASE_ENFORCEMENTS.csv': CASE_COLS, 'CASE_FACILITIES.csv': ['REGISTRY_ID', 'FACILITY_NAME'], 'CASE_ENFORCEMENT_TYPE.csv': ['ENF_TYPE_DESC'], 'CASE_MILESTONES.csv': ['ACTUAL_DATE of Final Order Issued'],
                        'SDWA_SYSTEM_SEARCH.csv': ['PWSID', 'REGISTRY_ID'],
                        'added by the builder': ['Earliest Listed Violation Period Began', 'Order Is Dated Before Every Listed Violation Began', 'Drinking Water File Holds A Formal Action Of That Date At This System']}
OREC = {}
for p, v in sorted(ORDERS.items()):
    for d_, c in v:
        f = {x: CASE[c][x] for x in CASE_COLS}
        f.update({'PWSID': p, 'REGISTRY_ID': FACILITY_ID[p], 'Case Facility Name': CASE_FAC[FACILITY_ID[p]][c], 'ENF_TYPE_DESC': sorted(CASE_TYPE[c]), 'Final Order Issued Date': d_.isoformat(),
                  'Earliest Listed Violation Period Began': min(OPEN_BEGAN[p]).isoformat(), 'Order Is Dated Before Every Listed Violation Began': yes_no(before_all(p, d_)),
                  'Drinking Water File Holds A Formal Action Of That Date At This System': yes_no(d_ in FORMAL_AT[p])})
        OREC[(p, c)] = b.record(ST_O, REL_C, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], f, 'cases', extra={'quote_ids': OQ[c]})

# visits and formal enforcement actions under the permits in force, and complete sanitary surveys (key v0.6) -----------
back = lambda d_, years: d_.replace(year=d_.year - years)
USERS = lambda r: r['COMP_MONITOR_TYPE_DESC'].endswith('(IU)')      # a visit to an industrial user of a sewage plant, not to the permit holder
VISITS, FORMAL = collections.defaultdict(list), collections.defaultdict(list)
for r in rows_of('inspections'):
    VISITS[r['NPDES_ID']].append(r)
FORMAL_ROWS = rows_of('formal_actions')
for r in FORMAL_ROWS:
    FORMAL[r['NPDES_ID']].append(r)
when_v, when_f = lambda r: day(r['ACTUAL_END_DATE']), lambda r: day(r['SETTLEMENT_ENTERED_DATE'])
for box, when in ((VISITS, when_v), (FORMAL, when_f)):
    for v in box.values():
        v.sort(key=lambda r: (when(r), r['ACTIVITY_ID']))
own_visits = lambda r: [v for v in VISITS.get(num(r), []) if not USERS(v)]
last_visit = lambda r: own_visits(r)[-1] if own_visits(r) else None
visited_within = lambda r, years: bool(own_visits(r)) and when_v(last_visit(r)) >= back(as_of, years)
end_of = lambda r: day(r['EXPIRATION_DATE'])
seen_since = lambda r: bool(own_visits(r)) and when_v(last_visit(r)) > end_of(r)
acts_since = lambda r: [x for x in FORMAL.get(num(r), []) if when_f(x) > end_of(r)]
IN_FORCE_ID = sorted(IN_FORCE, key=num)
if any(when_v(v) > as_of for r in IN_FORCE for v in VISITS.get(num(r), [])) or any(when_f(x) > as_of for r in IN_FORCE for x in FORMAL.get(num(r), [])):
    raise bc.BuildError('a visit or an action dated after the file')
# two records per permit, because the visits and the actions come from two different files and a record names one source
ST_W, ST_A = 'epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions'
VISIT_COLS = ['ACTUAL_END_DATE', 'COMP_MONITOR_TYPE_DESC', 'STATE_EPA_FLAG', 'ACTIVITY_ID']
ACTION_COLS = ['SETTLEMENT_ENTERED_DATE', 'ENF_TYPE_DESC', 'AGENCY', 'ENF_IDENTIFIER', 'ACTIVITY_ID', 'FED_PENALTY_ASSESSED_AMT', 'STATE_LOCAL_PENALTY_AMT']
b.columns_kept[ST_W] = {'NPDES_INSPECTIONS.csv': VISIT_COLS, 'added by the builder': ['Latest Visit', 'Visits To Industrial Users (Left Out Of Every Count)', 'Visit Recorded After The End Date'],
                        'not carried (what a visit found)': ['ACTIVITY_OUTCOME_CODE', 'ACTIVITY_OUTCOME_DESC']}
b.columns_kept[ST_A] = {'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv': ACTION_COLS, 'added by the builder': ['Formal Action Recorded After The End Date']}
WREC, AREC = {}, {}
for r in IN_FORCE_ID:
    f = {'NPDES_ID': num(r), 'As Of': AS_OF, 'Visits (' + ', '.join(VISIT_COLS) + ')': [[v[c] for c in VISIT_COLS] for v in VISITS.get(num(r), [])],
         'Latest Visit': iso(last_visit(r)['ACTUAL_END_DATE']) if last_visit(r) else "none recorded in EPA's file",
         'Visits To Industrial Users (Left Out Of Every Count)': str(sum(1 for v in VISITS.get(num(r), []) if USERS(v)))}
    g = {'NPDES_ID': num(r), 'As Of': AS_OF, 'Formal Enforcement Actions (' + ', '.join(ACTION_COLS) + ')': [[x[c] for c in ACTION_COLS] for x in FORMAL.get(num(r), [])]}
    if status(r) == 'ADC':
        f['Visit Recorded After The End Date'] = yes_no(seen_since(r))
        g['Formal Action Recorded After The End Date'] = yes_no(acts_since(r))
    WREC[num(r)] = b.record(ST_W, REL_P, 'npdes:' + num(r), ID_P, r['PERMIT_NAME'], f, 'inspections')
    AREC[num(r)] = b.record(ST_A, REL_P, 'npdes:' + num(r), ID_P, r['PERMIT_NAME'], g, 'formal_actions')

QEND = datetime.date.fromisoformat(ST['quarter_end'])
SITE = rows_of('site_visits')
if {r['SUBMISSIONYEARQUARTER'] for r in SITE} != {ST['quarter']}:
    raise bc.BuildError('the site visit file is not all ' + ST['quarter'])
SURVEYS = collections.defaultdict(list)
for r in SITE:
    if r['VISIT_REASON_CODE'] == 'SNSV':
        SURVEYS[r['PWSID']].append(day(r['VISIT_DATE']))
for v in SURVEYS.values():
    v.sort()
if CODES['VISIT_REASON_CODE']['SNSV'] != 'Sanitary Survey, Complete' or max(v[-1] for v in SURVEYS.values()) > QEND:
    raise bc.BuildError('SNSV is not a complete sanitary survey, or a survey is dated after the quarter')
surveyed_within = lambda p, years: bool(SURVEYS.get(p)) and SURVEYS[p][-1] >= back(QEND, years)
last_survey = lambda p: SURVEYS[p][-1].isoformat() if SURVEYS.get(p) else "none recorded in EPA's file"
ANYSYS = {**SYS, **UNL}
ST_Y = 'epa_sdwis_complete_sanitary_surveys'
b.columns_kept[ST_Y] = {'SDWA_SITE_VISITS.csv': ['PWSID', 'VISIT_DATE where VISIT_REASON_CODE is SNSV'], 'added by the builder': ['Latest Complete Sanitary Survey'],
                        'left out at the cut': over_in['extracts'][-1]['columns_left_out'], 'not carried (what a survey found)': [c for c in SITE[0] if c.endswith('EVAL_CODE')]}
YREC = {}
for p in STATE_ACT + REG_ACT + UACT:
    f = {'PWSID': p, 'PWS_TYPE_CODE': ANYSYS[p]['PWS_TYPE_CODE'], 'SUBMISSIONYEARQUARTER': ST['quarter'], 'Complete Sanitary Surveys (VISIT_DATE)': [d_.isoformat() for d_ in SURVEYS.get(p, [])],
         'Latest Complete Sanitary Survey': last_survey(p)}
    YREC[p] = b.record(ST_Y, REL_D, 'pws:' + p, ID_S, ANYSYS[p]['PWS_NAME'], f, 'site_visits')
UN_BEGAN = {k[0]: day(v['COMPL_PER_BEGIN_DATE']) for k, v in sorted(U_UN.items(), key=lambda kv: day(kv[1]['COMPL_PER_BEGIN_DATE']), reverse=True)}
first_open = lambda p: min(OPEN_BEGAN[p]) if p in OPEN_BEGAN else UN_BEGAN[p]
survey_after = lambda p: bool(SURVEYS.get(p)) and SURVEYS[p][-1] > first_open(p)

ID_A, ST_A = 'epa_sdwis_primacy_agency_code', 'epa_sdwis_health_based_violation_counts_by_status'
AGENCY = {STATE: f"primacy agency {STATE} ({CODES['PRIMACY_AGENCY_CODE'][STATE]}): {ST['water_agency']}", REGION: f"primacy agency {REGION} ({CODES['PRIMACY_AGENCY_CODE'][REGION]})"}
CREC = {}
for scope, vs, ent in (('active systems', V_STATE_ACT, STATE), ('all systems, active or not', V_STATE, STATE), ('active systems', V_REG_ACT, REGION)):
    for s, n in by_status(vs, True).items():
        f = {'PRIMACY_AGENCY_CODE': ent, 'Systems Counted': scope, 'IS_HEALTH_BASED_IND': 'Y', 'VIOLATION_STATUS': s, 'Distinct Violations (PWSID, VIOLATION_ID)': str(n), 'SUBMISSIONYEARQUARTER': ST['quarter']}
        CREC[(ent, scope, s)] = b.record(ST_A, REL_D, 'sdwis-primacy:' + ent, ID_A, AGENCY[ent], f, 'violations')

# totals ---------------------------------------------------------------------------------------
T = {}
def total(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys); T[tid] = value
trb_list = [{'permit': num(r), 'permit_name': r['PERMIT_NAME'], 'end_date': iso(r['EXPIRATION_DATE']), 'major': major(r), 'issuer_code': issuer(r)} for r in TRB]
total('P01', "Permit records in EPA's file with permit numbers beginning " + STATE,
      {'rows': len(PERMIT_ROWS), 'permit_numbers': len(by_number), 'current_version_rows': len(current), 'one_current_version_per_number': True, 'current_by_type': tally(r['PERMIT_TYPE_CODE'] for r in current)},
      'file rows / permit numbers / current versions, by EPA permit type', "a permit's current version is VERSION_NMBR 0 (EPA's dictionary); every version is a row", ['permits', 'dict_npdes'])
total('P02', 'Individual permits (EPA permit type NPD), current version',
      {'count': len(IND), 'by_status': tally(status(r) for r in IND), 'majors_by_status': tally(status(r) for r in IND if major(r))},
      'permits, by EPA status; major facilities by status', 'PERMIT_TYPE_CODE NPD and VERSION_NMBR 0; general-permit coverage (GPC) is a different permit type and is never counted with these', ['permits'])
total('P03', 'Individual permits in force, and those continued past their end date',
      {'in_force': len(IN_FORCE), 'continued': len(ADC), 'continued_share_pct': round(1000 * len(ADC) / len(IN_FORCE)) / 10, 'continued_without_end_date': sum(1 for r in ADC if not r['EXPIRATION_DATE'])},
      'permits', "in force = EPA status Effective (EFF) or Administratively Continued (ADC); continued = ADC", ['permits'])
total('P04', 'Continued permits by whole years past the end date printed on the permit',
      {'all': {k: sum(1 for r in ADC if bucket(r) == k) for k, *_ in BUCKETS}, 'majors': {k: sum(1 for r in ADC if bucket(r) == k and major(r)) for k, *_ in BUCKETS},
       'five_years_or_more': len(FIVE), 'majors_five_years_or_more': sum(1 for r in FIVE if major(r))},
      'permits', f'whole years between EXPIRATION_DATE and {AS_OF}', ['permits'])
total('P05', 'Continued permits by issuer and by facility type',
      {'by_issuer_code': {c: sum(1 for r in ADC if issuer(r) == c) for c in (SI, EI)}, 'by_facility_type_indicator': tally(r['FACILITY_TYPE_INDICATOR'] for r in ADC),
       'tribal_facility_type': len(TRB), 'tribal_by_issuer_code': tally(issuer(r) for r in TRB), 'tribal_facility_permits': trb_list},
      'permits', "AGENCY_TYPE_CODE; FACILITY_TYPE_INDICATOR; EPA facility type TRB (Tribal Government) on the permit's facility row", ['permits', 'facilities'])
total('P06', 'The two earliest end dates among continued permits',
      [{'permit': num(r), 'end_date': iso(r['EXPIRATION_DATE']), 'major': major(r), 'issuer_code': issuer(r), 'facility_type_indicator': r['FACILITY_TYPE_INDICATOR'], 'permit_name': r['PERMIT_NAME']} for r in OLDEST],
      'permits', 'continued permits in order of EXPIRATION_DATE', ['permits'])
total('P07', "Continued permits more than 180 days past their end date (EPA's backlog rule)",
      {'continued_more_than_180_days': len(LATE), 'by_issuer_code': {c: sum(1 for r in LATE if issuer(r) == c) for c in (SI, EI)},
       'in_force_by_issuer_code': {c: sum(1 for r in IN_FORCE if issuer(r) == c) for c in (SI, EI)}},
      'permits', f'days between EXPIRATION_DATE and {AS_OF} greater than 180', ['permits', 'status_page'])
total('P08', 'Issued terms',
      {'effective_with_end_date_before_as_of': sum(1 for r in EFF if r['EXPIRATION_DATE'] and day(r['EXPIRATION_DATE']) < as_of), 'individual_with_both_dates': len(both_dates),
       'term_longer_than_5_years': len(LONG), 'term_longer_than_5_years_in_force': sum(1 for r in LONG if status(r) in ('EFF', 'ADC'))},
      'permits', 'days from EFFECTIVE_DATE to EXPIRATION_DATE greater than 1,827 (five years with two leap days)', ['permits'])
total('P09', "Each individual permit's facility row",
      {'individual_with_facility_row': sum(1 for r in IND if num(r) in FAC), 'individual_with_registry_id': sum(1 for r in IND if FAC[num(r)]['FACILITY_UIN']),
       'individual_facility_state': tally(FAC[num(r)]['STATE_CODE'] for r in IND), 'all_types_facility_state': tally(FAC[num(r)]['STATE_CODE'] for r in current if num(r) in FAC),
       'current_without_facility_row': sum(1 for r in current if num(r) not in FAC)},
      'permits', "ICIS_FACILITIES row with NPDES_ID equal to the permit number; FACILITY_UIN is EPA's Facility Registry Service ID", ['permits', 'facilities'])
total('D01', "Water systems under " + ST['name'] + " primacy, or listed by EPA as serving " + ST['name'],
      {'systems': len(SYS), 'submission_quarter': ST['quarter'], 'state_primacy': len(STATE_SYS), 'epa_region_10_primacy': len(REG_SYS)},
      'water systems', 'PRIMACY_AGENCY_CODE is the state, or the system is listed as serving the state; the mailing STATE_CODE is never used', ['systems', 'geo'])
total('D02', 'Water systems under ' + ST['name'] + ' primacy',
      {'active': len(STATE_ACT), 'inactive': len(STATE_SYS) - len(STATE_ACT), 'active_by_type': tally(SYS[p]['PWS_TYPE_CODE'] for p in STATE_ACT), 'active_by_owner_type': tally(SYS[p]['OWNER_TYPE_CODE'] for p in STATE_ACT),
       'active_population_estimates_summed': sum(pop(p) for p in STATE_ACT), 'active_with_mailing_state_not_wa': sum(1 for p in STATE_ACT if SYS[p]['STATE_CODE'] != STATE),
       'owner_type_native_american': sum(1 for p in STATE_SYS if SYS[p]['OWNER_TYPE_CODE'] == 'N')},
      'water systems', "PWS_ACTIVITY_CODE A is active; population is EPA's per-system estimate added up", ['systems'])
total('D03', "EPA's violation file for these systems",
      {'rows': file_rows, 'enforcement_only_rows': enforcement_only, 'distinct_violations_all_kept_systems': len(VIO)},
      'file rows / rows with no violation ID / distinct violations', 'one violation = one distinct (PWSID, VIOLATION_ID); the file repeats a violation once per linked enforcement action', ['violations'])
total('D04', 'Violations at systems under ' + ST['name'] + ' primacy',
      {'distinct': len(V_STATE), 'health_based': sum(1 for v in V_STATE.values() if health(v)), 'health_based_by_status': by_status(V_STATE, True),
       'not_health_based_by_status': by_status(V_STATE, False), 'health_based_on_active_systems_by_status': by_status(V_STATE_ACT, True)},
      'distinct violations', "IS_HEALTH_BASED_IND Y; VIOLATION_STATUS as EPA defines it", ['violations', 'dict_sdwa'])
total('D05', 'Health-based violations marked Unaddressed at active state-primacy systems', {k: v for k, v in U_ST_T.items()}, 'violations and systems', 'VIOLATION_STATUS Unaddressed', ['violations', 'systems', 'pn'])
total('D06', 'Health-based violations marked Addressed at active state-primacy systems',
      dict(A_ST_T, systems_in_both_groups=len(set(A_ST_T['system_ids']) & set(U_ST_T['system_ids']))), 'violations and systems', 'VIOLATION_STATUS Addressed', ['violations', 'systems', 'pn'])
total('D07', 'Health-based violations marked Archived, state primacy', {'all_state_systems': by_status(V_STATE, True)['Archived'], 'active_systems': by_status(V_STATE_ACT, True)['Archived']},
      'violations', 'VIOLATION_STATUS Archived', ['violations'])
total('D08', 'Public-notice violation links', {'pn_assoc_rows': len(PN_ROWS), 'of_the_26_with_linked_public_notice_violation': sum(1 for k in list(U_ST) + list(A_ST) if PN[k])},
      'rows / violations', 'SDWA_PN_VIOLATION_ASSOC rows whose RELATED_VIOLATION_ID is the violation', ['pn', 'violations'])
LISTED_COLS = ['PWSID', 'PWS_NAME', 'PWS_ACTIVITY_CODE', 'PWS_TYPE_CODE', 'OWNER_TYPE_CODE', 'POPULATION_SERVED_COUNT']
used_codes = sorted({v['VIOLATION_CODE'] for g in (U_ST, A_ST, U_RG, A_RG, U_UN) for v in g.values()})
total('D09', 'Water systems under EPA Region ' + REGION + ' primacy',
      {'systems': len(REG_SYS), 'active': len(REG_ACT), 'active_population_estimates_summed': sum(pop(p) for p in REG_ACT), 'active_health_based_by_status': by_status(V_REG_ACT, True),
       'active_unaddressed_health_based_systems': U_RG_T['systems'], 'by_owner_type': tally(SYS[p]['OWNER_TYPE_CODE'] for p in REG_SYS),
       'listed_systems_rows': len(REG_SYS), 'listed_systems_columns': LISTED_COLS, 'listed_systems': [[SYS[p][c] for c in LISTED_COLS] for p in REG_SYS],
       'unaddressed_health_based_active': dict(U_RG_T, by_system=U_RG_SYS), 'addressed_health_based_active': dict(A_RG_T, by_system=A_RG_SYS),
       'violation_code_meanings': {c: CODES['VIOLATION_CODE'][c] for c in sorted({v['VIOLATION_CODE'] for g in (U_RG, A_RG) for v in g.values()})}},
      'water systems; violations', "PRIMACY_AGENCY_CODE " + REGION + "; EPA's PRIMACY_TYPE for every one of them is Tribal", ['systems', 'violations', 'pn', 'codes'])

n_order = lambda prim: sum(1 for p in ORDERS if (SYS[p]['PRIMACY_AGENCY_CODE'] == STATE) == prim)
pairs = [(p, d_, c) for p, v in ORDERS.items() for d_, c in v]
total('D11', "Federal formal orders at the systems whose Unaddressed violations are named (EPA's federal case file)",
      {'systems_checked': len(OPEN_BEGAN), 'systems_with_a_registry_id': sum(1 for p in OPEN_BEGAN if FACILITY_ID.get(p)), 'systems_with_an_order': len(ORDERS),
       'state_primacy_systems_with_an_order': n_order(True), 'region_10_systems_with_an_order': n_order(False), 'distinct_orders': len(order_cases), 'system_and_order_pairs': len(pairs),
       'pairs_dated_before_every_listed_violation_began': sum(1 for p, d_, _ in pairs if before_all(p, d_)), 'pairs_also_in_the_drinking_water_file': sum(1 for p, d_, _ in pairs if d_ in FORMAL_AT[p]),
       'cases_that_are_not_a_formal_order_with_one_date': [], 'epa_words_on_each_order': ORDER_WORDS,
       'by_system': [{'pwsid': p, 'name': SYS[p]['PWS_NAME'], 'primacy': SYS[p]['PRIMACY_AGENCY_CODE'], 'registry_id': FACILITY_ID[p], 'systems_sharing_that_registry_id': ID_USES[FACILITY_ID[p]],
                      'earliest_listed_period_begin': min(OPEN_BEGAN[p]).isoformat(),
                      'orders': [{'case_number': CASE[c]['CASE_NUMBER'], 'final_order_date': d_.isoformat(), 'case_status': CASE[c]['ACTIVITY_STATUS_DESC'], 'enforcement_type': sorted(CASE_TYPE[c]),
                                  'dated_before_every_listed_violation_began': before_all(p, d_), 'drinking_water_file_has_a_formal_action_of_that_date_at_the_system': d_ in FORMAL_AT[p]} for d_, c in ORDERS[p]]}
                     for p in sorted(ORDERS)]},
      'water systems; orders', "a case of type Administrative - Formal tied to the system by EPA facility ID; its date is the Final Order Issued milestone; never matched by name", ['cases', 'case_facilities', 'case_milestones', 'case_types', 'search_ids', 'violations'])

of_basis = lambda ids: {'systems': len(ids), 'active': sum(1 for p in ids if uact(p)), 'by_activity': tally(UNL[p]['PWS_ACTIVITY_CODE'] for p in ids)}
total('D12', "Systems under EPA Region " + REGION + " primacy that EPA's file does not list as serving " + ST['name'] + ", tied to it another way",
      {'systems': len(UNL), 'state_served_blank': sum(1 for p in UNL if not USTATE[p]), 'another_state_listed': {p: sorted(USTATE[p]) for p in sorted(UNL) if USTATE[p]},
       'by_activity': tally(r['PWS_ACTIVITY_CODE'] for r in UNL.values()), 'tied_by_tribe_code': of_basis(BY_CODE), 'tied_by_id_number_only': of_basis(BY_ID), 'id_prefix': UPREFIX,
       'systems_with_that_id_prefix_by_state_listed': unl_in['systems_with_that_id_prefix_by_state_listed'], 'active_health_based_by_status': tally(vstatus(v) for v in V_UNL_ACT.values()),
       'active_unaddressed': [{'pwsid': k[0], 'name': UNL[k[0]]['PWS_NAME'], 'basis': basis(k[0]), 'violation_id': k[1], 'rule_code': v['RULE_CODE'], 'violation_code': v['VIOLATION_CODE'],
                               'period_begin': iso(v['COMPL_PER_BEGIN_DATE']), 'owner_type': UNL[k[0]]['OWNER_TYPE_CODE'], 'population_estimate': int(UNL[k[0]]['POPULATION_SERVED_COUNT'] or 0),
                               'linked_enforcement_actions': len(LINKS[k]), 'public_notice_violation_linked': bool(PN[k]), 'registry_id': UFAC[k[0]], 'federal_cases_on_that_registry_id': len(UCASES[UFAC[k[0]]])}
                              for k, v in U_UN.items()],
       'active_unaddressed_code_words': {'rule': {v['RULE_CODE']: CODES['RULE_CODE'][v['RULE_CODE']] for v in U_UN.values()}, 'violation': {v['VIOLATION_CODE']: CODES['VIOLATION_CODE'][v['VIOLATION_CODE']] for v in U_UN.values()}},
       'tribe_code_words': {c: CODES['TRIBAL_CODE'][c] for c in sorted({c for p in UNL for c in UTRIBE[p]})},
       'listed_systems_columns': ['PWSID', 'PWS_NAME', 'PWS_ACTIVITY_CODE', 'OWNER_TYPE_CODE', 'TRIBAL_CODE', 'STATE_SERVED', 'county code (ANSI)', 'tied by'],
       'listed_systems': [[p, UNL[p]['PWS_NAME'], UNL[p]['PWS_ACTIVITY_CODE'], UNL[p]['OWNER_TYPE_CODE'], ';'.join(sorted(UTRIBE[p])), ';'.join(sorted(USTATE[p])), ';'.join(sorted(UCOUNTY[p])), basis(p)] for p in sorted(UNL)]},
      'water systems; violations', "PRIMACY_AGENCY_CODE " + REGION + ", not listed as serving the state, and either a TRIBAL_CODE whose description names the state or an ID beginning with the region and EPA's number for the state; never added to D09",
      ['unl_systems', 'unl_geo', 'unl_violations', 'unl_pn', 'unl_search', 'unl_cases', 'ansi', 'codes', 'unl_extract'])

def visit_total(ids, own=True):
    dates = [([v for v in VISITS.get(num(r), []) if not (own and USERS(v))]) for r in ids]
    n_ = lambda y: sum(1 for v in dates if v and when_v(v[-1]) >= back(as_of, y))
    return {'permits': len(ids), 'visited_in_last_year': n_(1), 'visited_in_last_2_years': n_(2), 'visited_in_last_5_years': n_(5), 'no_visit_recorded': sum(1 for v in dates if not v)}


MAJ = [r for r in IN_FORCE_ID if major(r)]
ADC_ID = sorted(ADC, key=num)
UNSEEN = [r for r in ADC_ID if not seen_since(r)]
ACTED = [r for r in ADC_ID if acts_since(r)]
force_visits = [v for r in IN_FORCE_ID for v in VISITS.get(num(r), [])]
total('P11', "Visits EPA's permit file records at the individual permits in force",
      {'rows_at_permits_in_force': len(force_visits), 'distinct_visits': len({v['ACTIVITY_ID'] for v in force_visits}), 'rows_by_type': tally(v['COMP_MONITOR_TYPE_DESC'] for v in force_visits),
       'rows_by_lead': tally(v['STATE_EPA_FLAG'] for v in force_visits), 'latest_visit': max(when_v(v) for v in force_visits).isoformat(),
       'majors': visit_total(MAJ), 'majors_by_issuer_code': {c: visit_total([r for r in MAJ if issuer(r) == c]) for c in (SI, EI)}, 'majors_if_iu_visits_were_counted': visit_total(MAJ, own=False),
       'not_majors': visit_total([r for r in IN_FORCE_ID if not major(r)]),
       'continued': {'permits': len(ADC), 'visited_since_end_date': len(ADC) - len(UNSEEN), 'not_visited_since_end_date': len(UNSEEN), 'not_visited_and_under_one_year_past': sum(1 for r in UNSEEN if years_past(r) < 1),
                     'not_visited_and_five_years_or_more_past': [num(r) for r in UNSEEN if years_past(r) >= 5], 'visited_since_by_issuer_code': tally(issuer(r) for r in ADC if seen_since(r))},
       'majors_latest_visit': [[num(r), r['PERMIT_NAME'], issuer(r), iso(last_visit(r)['ACTUAL_END_DATE']) if last_visit(r) else ''] for r in MAJ]},
      'permits; visits', f"rows of NPDES_INSPECTIONS at a permit in force, dated by ACTUAL_END_DATE; types ending (IU), visits to industrial users, are left out of every count of permits; windows run back from {AS_OF}", ['inspections', 'permits', 'dict_npdes'])
money = lambda s_: int(round(float(s_ or 0) * 100))
ACTION = {x['ACTIVITY_ID']: x for r in IN_FORCE_ID for x in FORMAL.get(num(r), [])}
ANY_ACTION = {x['ACTIVITY_ID']: x for x in FORMAL_ROWS}
names_permits = collections.Counter(a_ for a_, _ in {(x['ACTIVITY_ID'], x['NPDES_ID']) for x in FORMAL_ROWS})
total('P12', "Formal enforcement actions EPA's permit file records at the individual permits in force",
      {'rows_at_permits_in_force': sum(len(FORMAL.get(num(r), [])) for r in IN_FORCE), 'distinct_actions': len(ACTION), 'permits_with_an_action': sum(1 for r in IN_FORCE if FORMAL.get(num(r))),
       'permits_with_an_action_in_last_5_years': sum(1 for r in IN_FORCE if FORMAL.get(num(r)) and when_f(FORMAL[num(r)][-1]) >= back(as_of, 5)),
       'by_agency': tally(x['AGENCY'] for x in ACTION.values()), 'by_type': tally(x['ENF_TYPE_DESC'] for x in ACTION.values()),
       'federal_penalties_each_action_once': sum(money(x['FED_PENALTY_ASSESSED_AMT']) for x in ACTION.values()) / 100, 'state_local_penalties_each_action_once': sum(money(x['STATE_LOCAL_PENALTY_AMT']) for x in ACTION.values()) / 100,
       'actions_with_both_amounts': sum(1 for x in ACTION.values() if money(x['FED_PENALTY_ASSESSED_AMT']) and money(x['STATE_LOCAL_PENALTY_AMT'])),
       'actions_that_also_name_another_permit_number': sum(1 for a_ in ACTION if names_permits[a_] > 1),
       'continued_with_an_action_since_end_date': len(ACTED), 'of_those_also_visited_since': sum(1 for r in ACTED if seen_since(r)), 'continued_with_neither': sum(1 for r in UNSEEN if not acts_since(r)),
       'actions_since_end_date': [[num(r), x['ACTIVITY_ID'], iso(x['SETTLEMENT_ENTERED_DATE']), x['ENF_TYPE_DESC'], x['AGENCY'], x['FED_PENALTY_ASSESSED_AMT'], x['STATE_LOCAL_PENALTY_AMT']] for r in ACTED for x in acts_since(r)],
       'every_wa_number_federal_penalties': {'row_sum': sum(money(x['FED_PENALTY_ASSESSED_AMT']) for x in FORMAL_ROWS) / 100, 'each_action_once': sum(money(x['FED_PENALTY_ASSESSED_AMT']) for x in ANY_ACTION.values()) / 100}},
      'actions; permits; dollars as EPA prints them', "one action = one ACTIVITY_ID; the file repeats an action's penalty on each permit it names, so a penalty is counted once per action; federal and state amounts are never added together", ['formal_actions', 'permits', 'dict_npdes'])


def survey_total(ids):
    out = {}
    for t_ in ('CWS', 'NTNCWS', 'TNCWS'):
        x = [p for p in ids if ANYSYS[p]['PWS_TYPE_CODE'] == t_]
        out[t_] = {'systems': len(x), 'in_three_years': sum(1 for p in x if surveyed_within(p, 3)), 'in_five_years': sum(1 for p in x if surveyed_within(p, 5)),
                   'latest_is_older_than_five_years': sum(1 for p in x if SURVEYS.get(p) and not surveyed_within(p, 5)), 'none_recorded': sum(1 for p in x if not SURVEYS.get(p))}
    return out


CWS = [p for p in sorted(STATE_ACT) if SYS[p]['PWS_TYPE_CODE'] == 'CWS']
NOT5 = [p for p in CWS if not surveyed_within(p, 5)]
since_rows = lambda ids: [[p, ANYSYS[p]['PWS_NAME'], SURVEYS[p][-1].isoformat() if SURVEYS.get(p) else '', first_open(p).isoformat(), survey_after(p)] for p in sorted(ids)]
OPEN_AT = {'F05': U_ST_T['system_ids'], 'F08': U_RG_T['system_ids'], 'F09': sorted(UN_BEGAN)}
total('D13', "Complete sanitary surveys EPA's drinking water file records at active systems",
      {'window_end': QEND.isoformat(), 'site_visit_rows': len(SITE), 'by_reason': tally(r['VISIT_REASON_CODE'] for r in SITE), 'reason_words': {c: CODES['VISIT_REASON_CODE'][c] for c in sorted({r['VISIT_REASON_CODE'] for r in SITE})},
       'latest_survey': max(v[-1] for v in SURVEYS.values()).isoformat(), 'state_active': survey_total(STATE_ACT), 'region_10_active': survey_total(REG_ACT), 'not_listed_as_serving_the_state_active': survey_total(UACT),
       'state_community_none_recorded_first_reported_in_three_years': sum(1 for p in CWS if not SURVEYS.get(p) and SYS[p]['FIRST_REPORTED_DATE'] and day(SYS[p]['FIRST_REPORTED_DATE']) >= back(QEND, 3)),
       'state_community_without_one_in_five_years': [[p, SYS[p]['PWS_NAME'], SURVEYS[p][-1].isoformat() if SURVEYS.get(p) else ''] for p in NOT5],
       'at_systems_with_an_unaddressed_violation': {k: since_rows(ids) for k, ids in OPEN_AT.items()}},
      'water systems, by EPA system type', f"a site visit with VISIT_REASON_CODE SNSV; windows run back from {QEND}, the last day of the quarter EPA's file covers; the three groups are never added together", ['site_visits', 'systems', 'unl_systems', 'codes', 'dict_sdwa'])

# findings ---------------------------------------------------------------------------------------
P3, P4, P5, P7 = T['P03'], T['P04'], T['P05'], T['P07']
D4A = T['D04']['health_based_on_active_systems_by_status']
maj_adc, maj_force = sum(1 for r in ADC if major(r)), sum(1 for r in IN_FORCE if major(r))
QW = ST['quarter_words']
NOT_LOCAL = f"{ST['permit_agency']}'s own permit system (PARIS): EPA's file is the national copy and can lag the state's record"
FID, NOTES, DUTY, TITLE = {}, {}, {}, {}
anomaly = ['documented_anomaly']


def finding(k, title, definition, duty, domains, statement, law, records, count, unit, notes, not_shown, extra=None):
    TITLE[k], DUTY[k], NOTES[k] = title, duty, notes
    x = {'duty_holder': duty, 'reading_notes': notes, 'title': title, 'key_item': k}
    x.update(extra or {})
    FID[k] = b.finding(definition, '1', 'found', anomaly, domains, statement, [b.law_qid(c) for c in law], records, count, unit, not_shown, extra=x)


LAW_OF = {
    'F01': ['33 U.S.C. 1342(b)(1)(B)', '40 CFR 122.46(a)', '40 CFR 122.6(a)', '40 CFR 122.6(a), part 2', '40 CFR 122.6(a), part 3', '40 CFR 122.6(b)', '40 CFR 122.6(d)', '40 CFR 122.6(d), part 2',
            '40 CFR 122.21(d)', '40 CFR 122.21(d), part 2', '40 CFR 122.21(d)(1)', ST['state_law'][0]],
    'F02': ['33 U.S.C. 1342(b)(1)(B)', '40 CFR 122.46(a)'],
    'F03': ['40 CFR 122.6(a)', '40 CFR 122.6(a), part 2', '40 CFR 122.6(a), part 3', '40 CFR 122.6(b)', '40 CFR 122.46(a)'],
    'F04': [], 'F05': ['42 U.S.C. 300g-3(a)(1)', '40 CFR 141.203(b)'], 'F06': ['42 U.S.C. 300g-3(a)(1)'], 'F07': [],
    'F08': ['42 U.S.C. 300g-3(a)(2)', '42 U.S.C. 300g-3(a)(2), part 2'], 'F09': ['42 U.S.C. 300g-3(a)(2)', '42 U.S.C. 300g-3(a)(2), part 2'],
    'F10': ['40 CFR 123.26(e)(5)', '40 CFR 123.26(e)(5), part 2'], 'F11': [], 'F12': ['40 CFR 142.16(o)(2)(i)', '40 CFR 142.16(o)(2)(iii)', '40 CFR 142.16(b)(3)(i)', '40 CFR 142.16(b)(3)(ii)']}
AFTER = {k: sum(1 for p in ids if survey_after(p)) for k, ids in OPEN_AT.items()}
survey_note = lambda k: (f"EPA's file records a complete sanitary survey at {str(AFTER[k]) + ' of' if AFTER[k] else 'neither of'} these {len(OPEN_AT[k])} systems after the earliest violation listed here began; "
                         "a survey is not an enforcement action and does not show that a violation was dealt with")
finding('F01', 'Most individual discharge permits in force are running past their end date', 'epa.npdes_individual_permits_continued_past_end_date',
        f"{ST['permit_agency']} for the {P5['by_issuer_code'][SI]} state-issued permits; EPA Region {REGION} for the {P5['by_issuer_code'][EI]} EPA-issued permits", ['clean_water'],
        f"Of the {P3['in_force']} individual discharge permits in force with permit numbers beginning {STATE} in EPA's file of {AS_OF}, {P3['continued']} ({P3['continued_share_pct']}%) carry EPA's status "
        f"Administratively Continued: each is running past the end date printed on it. {maj_adc} of the {maj_force} permits in force at major facilities are among them.",
        LAW_OF['F01'], [PREC[num(r)] for r in ADC], len(ADC), f"individual permits continued past their end date (of {len(IN_FORCE)} in force)",
        ['a continued permit remains in effect and enforceable; these rows are a record of how long the terms have stood, not breaches',
         'the continuation rests on a timely and sufficient application, and the dated file carries no application date, so timeliness is not tested',
         f"the source is EPA's national copy as of {AS_OF}; Ecology's own permit system is the state's record and was not checked"],
        ['whether each renewal application was timely and sufficient: the file carries no application date', NOT_LOCAL,
         'why any permit has not been reissued, and what stage its renewal is at', 'what each facility discharges: monitoring reports are not in this version'],
        {'facts': {'in_force': len(IN_FORCE), 'continued_past_end_date': len(ADC), 'share_pct': P3['continued_share_pct'], 'major_facilities_continued': maj_adc, 'major_facilities_in_force': maj_force}})
finding('F02', f"{len(FIVE)} continued permits are five years or more past their end date", 'epa.npdes_individual_permits_five_years_past_end_date', 'as F01', ['clean_water'],
        f"{len(FIVE)} of the {len(ADC)} continued permits are five whole years or more past their end date on {AS_OF}: {P4['all']['5_to_10']} between five and ten years and {P4['all']['over_10']} ten years or more. "
        f"{P4['majors_five_years_or_more']} of the {len(FIVE)} are at major facilities.",
        LAW_OF['F02'], [PREC[num(r)] for r in FIVE], len(FIVE), 'individual permits continued five whole years or more past their end date',
        ['five years is the longest term the law allows for one permit, so for these 143 a second full term has passed on the old conditions',
         'no permit in force shows an issued term longer than five years'],
        ['whether the conditions in any of these permits would differ if it were reissued today', NOT_LOCAL, 'whether each renewal application was timely and sufficient'],
        {'facts': {'five_to_ten_years': P4['all']['5_to_10'], 'over_ten_years': P4['all']['over_10'], 'majors_five_years_or_more': P4['majors_five_years_or_more']}})
EPA_ADC = [r for r in ADC if issuer(r) == EI]
if [issuer(r) for r in OLDEST] != [EI, EI] or any(issuer(r) != EI for r in TRB):
    raise bc.BuildError("the two earliest end dates, or a continued permit at tribal facility type, is not EPA-issued; F03's sentences would not hold")
finding('F03', "EPA's own permits in " + ST['name'], 'epa.npdes_epa_issued_permits_continued', f'EPA Region {REGION}', ['clean_water'],
        f"EPA is the issuer (issuer code {EI}) of {P7['in_force_by_issuer_code'][EI]} individual permits in force with permit numbers beginning {STATE}, and {len(EPA_ADC)} of them are continued past their end date. "
        f"{len(TRB)} of those {len(EPA_ADC)} are at facilities whose EPA facility type is Tribal Government. The two earliest end dates among all {len(ADC)} continued permits, "
        f"{iso(OLDEST[0]['EXPIRATION_DATE'])} ({num(OLDEST[0])}) and {iso(OLDEST[1]['EXPIRATION_DATE'])} ({num(OLDEST[1])}), are both on EPA-issued permits.",
        LAW_OF['F03'], [PREC[num(r)] for r in EPA_ADC], len(EPA_ADC), f"EPA-issued individual permits continued past their end date (of {P7['in_force_by_issuer_code'][EI]} EPA-issued in force)",
        ['the two oldest end dates in the Washington record are on EPA-issued permits',
         "the nine continued permits at tribal facility type are EPA-issued and are listed by permit number and name as EPA's file prints them",
         "a continued permit is in effect and enforceable; the reissuing duty on these is EPA's"],
        ["why EPA has not reissued any of these permits, and what stage each renewal is at", 'whether each renewal application was timely and complete: the file carries no application date',
         'what these facilities discharge: no monitoring result is in this version'],
        {'facts': {'epa_issued_in_force': P7['in_force_by_issuer_code'][EI], 'epa_issued_continued': len(EPA_ADC), 'of_which_tribal_facility_type': len(TRB),
                   'oldest_end_date': iso(OLDEST[0]['EXPIRATION_DATE']), 'oldest_permit': num(OLDEST[0]), 'second_oldest_end_date': iso(OLDEST[1]['EXPIRATION_DATE']), 'second_oldest_permit': num(OLDEST[1])}})
BS, BE = BLINE['backlog_state'], BLINE['backlog_epa']
finding('F04', "EPA's published backlog report says the same thing", 'epa.npdes_backlog_report_beside_dated_file', 'EPA Office of Water (publisher of the report)', ['clean_water'],
        f"EPA's own report for the end of fiscal year 2025 (ICIS-NPDES data as of {BACKLOG_AS_OF}) lists {ST['name']} with {BS['backlogged']} of {BS['universe']} state-issued existing individual permits backlogged "
        f"({BS['percent']}) and {BE['backlogged']} of {BE['universe']} EPA-issued ({BE['percent']}). On EPA's rule of 180 days past expiration, EPA's file of {AS_OF} holds {P7['by_issuer_code'][SI]} of "
        f"{P7['in_force_by_issuer_code'][SI]} state-issued permits in force and {P7['by_issuer_code'][EI]} of {P7['in_force_by_issuer_code'][EI]} EPA-issued. The two dates are set side by side and no difference between them is computed.",
        [], [BREC['backlog_state'], BREC['backlog_epa'], IREC[SI], IREC[EI]], 2, 'permitting authorities (the state and EPA), each with an EPA report line and a count from the dated file',
        ["EPA's backlog rule is 180 days past expiration", 'the report and this packet are 14 months apart and are not expected to match to the permit'],
        ["which permits EPA counted in its report: the report prints totals and does not print its universe rule", 'anything about how the count moved between the two dates'],
        {'facts': {'epa_report_date': BACKLOG_AS_OF, 'state_universe': BS['universe'], 'state_backlogged': BS['backlogged'], 'state_percent': BS['percent'], 'epa_universe': BE['universe'], 'epa_backlogged': BE['backlogged']},
         'definition_quote_ids': [DEFQ['backlog'][3], DEFQ['backlog, state definitions'][3]]})
WATER_DUTY = ST['water_agency'] + ' (primacy agency); EPA under 42 U.S.C. 300g-3(a)(1) when it finds a violation and the state has not acted'
rule_n = lambda t, code: sum(n for r_, n in t['by_rule'].items() if r_.endswith(f'({code})'))
finding('F05', 'Eight health-based drinking water violations are marked Unaddressed', 'epa.sdwis_health_based_unaddressed_state_primacy', WATER_DUTY, ['drinking_water'],
        f"{U_ST_T['violations']} health-based drinking water violations at {U_ST_T['systems']} active water systems under {ST['water_agency'].split(',')[0]} primacy carry EPA's status Unaddressed in EPA's file for {QW}: "
        f"{rule_n(U_ST_T, '350')} under the Lead and Copper Rule and {rule_n(U_ST_T, '121')} under the Surface Water Treatment Rule. The earliest began {U_ST_T['earliest_period_begin']}. "
        f"EPA's file links an enforcement action to {U_ST_T['with_any_linked_enforcement']} of them and a public-notice violation to {U_ST_T['with_linked_public_notice_violation']}. "
        f"EPA's separate federal case file of {CASES_AS_OF} holds a formal order at {n_order(True)} of the {U_ST_T['systems']} systems, dated before the violation listed for it began.",
        LAW_OF['F05'], [VREC[k] for k in U_ST] + [YREC[p] for p in OPEN_AT['F05']] + [OREC[x] for x in sorted(OREC) if SYS[x[0]]['PRIMACY_AGENCY_CODE'] == STATE] + [SREC[p] for p in U_ST_T['system_ids']], U_ST_T['systems'], f"active water systems ({U_ST_T['violations']} violations)",
        ["Unaddressed is EPA's word: not Resolved or Archived, and not addressed by formal enforcement",
         "it does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations",
         f"EPA's separate federal case file holds a formal order at {n_order(True)} of these {U_ST_T['systems']} systems, dated before the violation listed here began",
         "what each order was about is printed in EPA's own words, and whether its terms were met is not in these files", 'the record does not show whether public notice was given', survey_note('F05')],
        ["what the state or the system has done outside EPA's record: the Department of Health's own system (Sentry) was not read", 'whether public notice was given',
         "the text of the federal order: EPA's public case file gives its date, status and a short summary", 'any sampling result: none is in this version', "who is served: the population figures are EPA's per-system estimates"],
        {'facts': {'violations': U_ST_T['violations'], 'systems': U_ST_T['systems'], 'population_estimates_summed': U_ST_T['population_estimates_summed'], 'lead_and_copper_rule': rule_n(U_ST_T, '350'),
                   'surface_water_treatment_rule': rule_n(U_ST_T, '121'), 'earliest_period_begin': U_ST_T['earliest_period_begin'], 'linked_enforcement_actions': U_ST_T['with_any_linked_enforcement'],
                   'systems_with_a_federal_order_in_the_case_file': n_order(True), 'systems_surveyed_since_the_earliest_listed_violation_began': AFTER['F05']},
         'definition_quote_ids': [DEFQ['Unaddressed'][3]]})
if set(A_ST_T['by_rule']) != {'Surface Water Treatment Rule (121)'} or A_ST_T['with_formal_enforcement'] != A_ST_T['violations']:
    raise bc.BuildError("F06's sentences would not hold")
finding('F06', 'Eighteen health-based violations are marked Addressed, seven by an order dated before the violation', 'epa.sdwis_health_based_addressed_state_primacy', ST['water_agency'], ['drinking_water'],
        f"{A_ST_T['violations']} health-based violations at {A_ST_T['systems']} active water systems carry EPA's status Addressed in EPA's file for {QW}, all under the Surface Water Treatment Rule; the earliest began "
        f"{A_ST_T['earliest_period_begin']}. For {A_ST_T['every_formal_action_dated_before_period_began']} of the {A_ST_T['violations']}, every formal enforcement action EPA's file links to the violation is dated before the violation's own period began.",
        LAW_OF['F06'], [VREC[k] for k in A_ST] + [SREC[p] for p in A_ST_T['system_ids']], A_ST_T['systems'], f"active water systems ({A_ST_T['violations']} violations)",
        ["Addressed is EPA's word: addressed by one or more formal enforcement actions, not yet Resolved",
         "for seven of the eighteen, every linked formal action carries a date earlier than the violation's own period; that is a fact about the record's links and is stated without a reason"],
        ["what each order requires and whether its terms are being met: the file gives an action's type and date, not its text", 'whether public notice was given',
         "what the state holds beyond EPA's record: the Department of Health's own system (Sentry) was not read"],
        {'facts': {'violations': A_ST_T['violations'], 'systems': A_ST_T['systems'], 'population_estimates_summed': A_ST_T['population_estimates_summed'], 'all_surface_water_treatment_rule': True,
                   'earliest_period_begin': A_ST_T['earliest_period_begin'], 'every_formal_action_dated_before_period_began': A_ST_T['every_formal_action_dated_before_period_began']},
         'definition_quote_ids': [DEFQ['Addressed'][3]]})
finding('F07', f"{D4A['Archived']:,} health-based violations on active systems were archived without a resolving record", 'epa.sdwis_health_based_archived_state_primacy',
        ST['water_agency'].split(',')[0] + ' (reporter to SDWIS); EPA (keeper of SDWIS)', ['drinking_water'],
        f"{D4A['Archived']:,} health-based violations at active water systems under {ST['name']} primacy carry EPA's status Archived in EPA's file for {QW}, beside {D4A['Resolved']:,} Resolved, {D4A['Addressed']} Addressed "
        f"and {D4A['Unaddressed']} Unaddressed. Counting systems that are no longer active as well, {T['D07']['all_state_systems']:,} are Archived.",
        [], [CREC[(STATE, 'active systems', s)] for s in STATUSES] + [CREC[(STATE, 'all systems, active or not', 'Archived')]], 1,
        f"primacy agency's record in SDWIS (the statement counts {D4A['Archived']:,} violations)",
        ["Archived is EPA's word: not Resolved, and more than five years past the end of its noncompliance period",
         'it does not show the water stayed out of compliance; it shows the record never received a resolving action'],
        ['whether the water returned to compliance in any of these cases', 'why no resolving action was reported for them', 'which systems: this version carries the counts by status, not each archived violation'],
        {'facts': {'archived_health_based_active_systems': D4A['Archived'], 'archived_health_based_all_state_systems': T['D07']['all_state_systems'], 'resolved_health_based_active_systems': D4A['Resolved']},
         'definition_quote_ids': [DEFQ['Archived'][3], DEFQ['Archived, inactive systems'][3], DEFQ['Resolved'][3]]})
D9 = T['D09']
R10_LAW_CAUTION = ("The statute's words are 'a State does not have primary enforcement responsibility'. That this is the paragraph EPA acts under for systems in Indian country is the lane's reading and is not "
                   "pinned to an EPA source (gap G10). The packet quotes the text and does not say EPA missed a duty.")
finding('F08', "Systems under EPA Region 10's direct oversight", 'epa.sdwis_region_primacy_health_based_unaddressed', f'EPA Region {REGION}', ['drinking_water'],
        f"EPA Region {REGION} is the primacy agency for {D9['systems']} water systems that EPA lists as serving {ST['name']}; {D9['active']} are active. At {U_RG_T['systems']} of the active systems, {U_RG_T['violations']} health-based "
        f"violations carry EPA's status Unaddressed in EPA's file for {QW}: {rule_n(U_RG_T, '140')} under the Ground Water Rule, {rule_n(U_RG_T, '351')} under the Lead and Copper Rule Revisions and {rule_n(U_RG_T, '111')} under the "
        f"Revised Total Coliform Rule. EPA's file links a formal enforcement action to {U_RG_T['with_formal_enforcement']} of the {U_RG_T['violations']}, an enforcement action of any kind to {U_RG_T['with_any_linked_enforcement']}, "
        f"and a public-notice violation to {U_RG_T['with_linked_public_notice_violation']}. " + ('One more health-based violation at an active system carries the status Addressed.' if A_RG_T['violations'] == 1 else f"{A_RG_T['violations']} more health-based violations at active systems carry the status Addressed.")
        + f" EPA's separate federal case file of {CASES_AS_OF} holds formal orders at {n_order(False)} of the {U_RG_T['systems']} systems, all dated before the violations listed for them began.",
        LAW_OF['F08'], [VREC[k] for k in U_RG] + [YREC[p] for p in OPEN_AT['F08']] + [OREC[x] for x in sorted(OREC) if SYS[x[0]]['PRIMACY_AGENCY_CODE'] != STATE] + [SREC[p] for p in U_RG_T['system_ids']], U_RG_T['systems'], f"active water systems under EPA Region {REGION} primacy ({U_RG_T['violations']} violations)",
        [f"EPA Region {REGION} is the primacy agency for these {D9['systems']} systems; the record shown is EPA's own",
         f"these {D9['systems']} are the systems EPA's file lists as serving {ST['name']}; EPA leaves the state blank for others, and the ones tied to {ST['name']} another way are shown apart in the next finding",
         f"{U_RG_T['violations']} health-based violations at {U_RG_T['systems']} active systems stand Unaddressed in EPA's file for {QW}, and the {U_RG_T['systems']} systems are named with their violations",
         "Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement",
         "it does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations",
         f"EPA's separate federal case file holds formal orders at {n_order(False)} of these {U_RG_T['systems']} systems, every one dated before the violations listed here began",
         "what each order was about is printed in EPA's own words, and whether its terms were met is not in these files",
         f"of the {U_RG_T['systems']} systems EPA's owner type is Native American for {U_RG_T['systems_by_owner_type'].get('N', 0)}, private for {U_RG_T['systems_by_owner_type'].get('P', 0)} and state for {U_RG_T['systems_by_owner_type'].get('S', 0)}",
         "the population figures are EPA's per-system estimates, not counts of people affected", survey_note('F08')],
        ["why any of these stands Unaddressed, any plan for it, or any date: the file gives the status and the linked actions and nothing more", f"EPA Region {REGION}'s own files, and the text of any order: EPA's public case file gives an order's date, status and a short summary",
         'which paragraph of 42 U.S.C. 300g-3 EPA acts under for these systems: no EPA source for that is pinned', 'any sampling result or lead service line inventory: none is in this version'],
        {'facts': {'systems': D9['systems'], 'active': D9['active'], 'active_unaddressed_health_based': U_RG_T['violations'], 'at_systems': U_RG_T['systems'], 'active_addressed_health_based': A_RG_T['violations'],
                   'unaddressed_population_estimates_summed': U_RG_T['population_estimates_summed'], 'ground_water_rule': rule_n(U_RG_T, '140'), 'lead_and_copper_rule_revisions': rule_n(U_RG_T, '351'),
                   'revised_total_coliform_rule': rule_n(U_RG_T, '111'), 'with_formal_enforcement': U_RG_T['with_formal_enforcement'], 'with_any_linked_enforcement': U_RG_T['with_any_linked_enforcement'],
                   'linked_to_a_public_notice_violation': U_RG_T['with_linked_public_notice_violation'], 'systems_owner_type_native_american': U_RG_T['systems_by_owner_type'].get('N', 0),
                   'systems_owner_type_private': U_RG_T['systems_by_owner_type'].get('P', 0), 'systems_owner_type_state': U_RG_T['systems_by_owner_type'].get('S', 0), 'systems_with_a_federal_order_in_the_case_file': n_order(False), 'systems_surveyed_since_the_earliest_listed_violation_began': AFTER['F08']},
         'law_caution': R10_LAW_CAUTION, 'definition_quote_ids': [DEFQ['Unaddressed'][3], DEFQ['PRIMACY_TYPE'][3]]})
U12 = T['D12']
F09_NAMES = {'WA': {'105338112': 'North Bonneville TFAS', '105338113': 'Cooks In-Lieu TFAS', '105338101': 'Fort Okanogan Interpretive Center', '105338111': 'Vosper Place Subdivision'}}[STATE]     # EPA's names, in sentence capitals
u_by_id, u_open = sorted(p for p in BY_ID if uact(p)), [k[0] for k in U_UN]
if any(F09_NAMES.get(p, '').upper() != UNL[p]['PWS_NAME'] for p in u_by_id + u_open) or len(u_by_id) != 2 or len(U_UN) != 2 or len(set(u_open)) != 2 or U12['another_state_listed'] != {'105300112': ['ID']}:
    raise bc.BuildError("F09's sentences would not hold")
like = unl_in['systems_with_that_id_prefix_by_state_listed']
finding('F09', "EPA-run systems the file does not list as serving " + ST['name'], 'epa.sdwis_region_primacy_state_served_not_listed', f'EPA Region {REGION}', ['drinking_water'],
        f"EPA Region {REGION} is the primacy agency for {U12['systems']} more water systems that EPA's file for {QW} does not list as serving {ST['name']} but that are tied to it another way: {U12['tied_by_tribe_code']['systems']} by EPA's tribe code "
        f"and {U12['tied_by_id_number_only']['systems']} only by an ID number beginning {UPREFIX}. {len(UACT)} are active. At {len(set(u_open))} of the active systems, both tied by tribe code, {len(U_UN)} health-based violations carry EPA's status Unaddressed. "
        f"EPA's file links an enforcement action to {sum(1 for k in U_UN if LINKS[k])} of the {len(U_UN)} and a public-notice violation to {sum(1 for k in U_UN if PN[k])}.",
        LAW_OF['F09'], [VREC[k] for k in U_UN] + [YREC[p] for p in OPEN_AT['F09']] + [SREC[p] for p in UACT], len(UACT), f"active water systems under EPA Region {REGION} primacy that EPA does not list as serving {ST['name']} ({len(U_UN)} violations)",
        [f"EPA Region {REGION} is the primacy agency for these {U12['systems']} systems, and EPA's file does not list {ST['name']} as the state any of them serves: the state is blank for {U12['state_served_blank']} and Idaho for one",
         f"{U12['tied_by_tribe_code']['active']} of the {len(UACT)} active systems are tied to {ST['name']} by EPA's own tribe code, whose description in EPA's code list names a tribe in {ST['name']}",
         f"the other {len(u_by_id)} active systems, {F09_NAMES[u_by_id[0]]} and {F09_NAMES[u_by_id[1]]}, carry no tribe code and are placed here only because their ID numbers begin {UPREFIX}",
         f"of the {sum(like.values())} systems in EPA's whole file with such an ID number and a state listed, {like[STATE]} list {ST['name']}; EPA's dictionary does not say what those digits mean, so the number alone is not proof of a state",
         f"{len(U_UN)} health-based violations stand Unaddressed in EPA's file for {QW}, one at {F09_NAMES[u_open[0]]} and one at {F09_NAMES[u_open[1]]}, and both systems are tied to {ST['name']} by EPA's tribe code",
         "Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement",
         "it does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations",
         "EPA's separate federal case file ties no case to either system's EPA facility ID",
         f"these systems are shown beside the {D9['systems']} and are never added to them", survey_note('F09')],
        ["why EPA's file leaves the state blank for these systems", 'where any of them is: no address was used to place one', "why either violation stands Unaddressed, any plan for it, or any date",
         'which paragraph of 42 U.S.C. 300g-3 EPA acts under for these systems: no EPA source for that is pinned'],
        {'facts': {'systems': U12['systems'], 'state_served_blank': U12['state_served_blank'], 'active': len(UACT), 'active_tied_by_tribe_code': U12['tied_by_tribe_code']['active'], 'active_tied_by_id_number_only': U12['tied_by_id_number_only']['active'],
                   'active_unaddressed_health_based': len(U_UN), 'at_systems': len(set(u_open)), 'with_any_linked_enforcement': sum(1 for k in U_UN if LINKS[k]), 'linked_to_a_public_notice_violation': sum(1 for k in U_UN if PN[k]),
                   'federal_cases_tied_to_the_two_systems': sum(len(UCASES[UFAC[p]]) for p in u_open),
                   'systems_surveyed_since_the_earliest_listed_violation_began': AFTER['F09']},
         'law_caution': R10_LAW_CAUTION, 'definition_quote_ids': [DEFQ[x][3] for x in ('Unaddressed', 'STATE_SERVED', 'TRIBAL_CODE', 'PWSID', 'Indian country data caveat')]})
P11, P12, D13 = T['P11'], T['P12'], T['D13']
M11, MS11, ME11, C11, W13 = P11['majors'], P11['majors_by_issuer_code'][SI], P11['majors_by_issuer_code'][EI], P11['continued'], D13['state_active']['CWS']
N13 = [D13['state_active'][t_] for t_ in ('NTNCWS', 'TNCWS')]
BLANK_P = "a blank in EPA's file does not show that nobody went; Ecology's own permit system may hold visits EPA's file does not"
if M11['no_visit_recorded']:
    raise bc.BuildError("F10 says every major permit has a visit on record")
finding('F10', f"EPA's file records a visit in the last year at {M11['visited_in_last_year']} of the {M11['permits']} major permits in force", 'epa.npdes_major_permits_visits_on_record',
        f"{ST['permit_agency']} for the {MS11['permits']} state-issued permits; EPA Region {REGION} for the {ME11['permits']} EPA-issued permits", ['clean_water'],
        f"EPA's permit file of {AS_OF} records a visit on or after {back(as_of, 1)} at {M11['visited_in_last_year']} of the {M11['permits']} individual permits in force at major facilities, and on or after {back(as_of, 2)} at {M11['visited_in_last_2_years']}. "
        f"Among the {MS11['permits']} state-issued ones the counts are {MS11['visited_in_last_year']} and {MS11['visited_in_last_2_years']}; among the {ME11['permits']} EPA-issued, {ME11['visited_in_last_year']} and {ME11['visited_in_last_2_years']}. "
        f"Over five years it records one at {M11['visited_in_last_5_years']}, and every one of the {M11['permits']} has a visit of some date.",
        LAW_OF['F10'], [WREC[num(r)] for r in MAJ] + [PREC[num(r)] for r in MAJ], len(MAJ), 'individual permits in force at major facilities',
        ["the federal rule says state programs must have procedures and ability for inspecting major dischargers at least annually; it speaks of state programs, not of the permits EPA issues itself",
         "EPA's own 2014 strategy sets a different goal, at least one comprehensive inspection every two years, and lets some major facilities go three; both are printed and neither is chosen here",
         BLANK_P, "a visit here is any type EPA's file records except visits to industrial users; whether it was a comprehensive inspection is not tested",
         f"every one of the {M11['permits']} has at least one visit on record"],
        ["visits Ecology holds that EPA's file does not: the state's own permit system (PARIS) was not read", 'what any visit found: no outcome or comment is carried',
         'which major facilities a state plan lets go three years between comprehensive inspections', 'whether a visit was announced, or how long it took'],
        {'facts': {'major_permits_in_force': M11['permits'], 'visited_in_last_year': M11['visited_in_last_year'], 'visited_in_last_two_years': M11['visited_in_last_2_years'], 'visited_in_last_five_years': M11['visited_in_last_5_years'],
                   'no_visit_recorded': M11['no_visit_recorded'], 'state_issued': MS11['permits'], 'state_issued_visited_in_last_year': MS11['visited_in_last_year'], 'state_issued_visited_in_last_two_years': MS11['visited_in_last_2_years'],
                   'epa_issued': ME11['permits'], 'epa_issued_visited_in_last_year': ME11['visited_in_last_year']},
         'definition_quote_ids': [DEFQ[x][3] for x in ('MAJOR_MINOR_STATUS_FLAG', 'ACTUAL_END_DATE', 'STATE_EPA_FLAG', 'inspection goal', 'inspection goal, alternative', 'Washington data alert', 'Washington data alert, what to do')]})
finding('F11', f"What EPA's file shows after the end date of the {len(ADC)} continued permits", 'epa.npdes_continued_permits_visits_and_actions_since_end_date', 'as F01', ['clean_water'],
        f"For {C11['visited_since_end_date']} of the {len(ADC)} continued permits EPA's file of {AS_OF} records a visit after the end date printed on the permit, and for {C11['not_visited_since_end_date']} it records none after that date. "
        f"It records {len(P12['actions_since_end_date'])} formal enforcement actions after the end date, at {len(ACTED)} of the permits, {P12['of_those_also_visited_since']} of which also have a visit since. "
        f"For {P12['continued_with_neither']} it records neither. {len(C11['not_visited_and_five_years_or_more_past'])} of the {C11['not_visited_since_end_date']} with no visit recorded since are five years or more past their end date, and {C11['not_visited_and_under_one_year_past']} are less than a year past it.",
        LAW_OF['F11'], [WREC[num(r)] for r in ADC] + [AREC[num(r)] for r in ADC] + [PREC[num(r)] for r in ADC], len(ADC), 'individual permits continued past their end date',
        ["a visit or a formal action after the end date shows that someone came back to the facility; it does not show that the renewal moved",
         f"for {C11['not_visited_and_under_one_year_past']} of the {C11['not_visited_since_end_date']} with no visit recorded since the end date, the end date is less than a year old", BLANK_P,
         "a formal action is a record of enforcement on that permit; the file does not say it was about the end date, and nothing here says so",
         "one action can name several permits and the file repeats its penalty on each row, so a penalty is counted once per action and federal and state amounts are not added together"],
        ["visits and actions the state holds that EPA's file does not: Ecology's own permit system (PARIS) was not read", 'what each action requires, and whether its terms were met: the file gives a date, a type and an amount, not the text',
         'informal actions, such as warning letters: they are not in this version', 'where any renewal stands'],
        {'facts': {'continued': len(ADC), 'visited_since_end_date': C11['visited_since_end_date'], 'not_visited_since_end_date': C11['not_visited_since_end_date'], 'not_visited_and_under_one_year_past': C11['not_visited_and_under_one_year_past'],
                   'not_visited_and_five_years_or_more_past': len(C11['not_visited_and_five_years_or_more_past']), 'with_a_formal_action_since_end_date': len(ACTED), 'of_those_also_visited_since': P12['of_those_also_visited_since'],
                   'with_neither': P12['continued_with_neither'], 'formal_actions_since_end_date': len(P12['actions_since_end_date'])},
         'definition_quote_ids': [DEFQ[x][3] for x in ('SETTLEMENT_ENTERED_DATE', 'FED_PENALTY_ASSESSED_AMT', 'STATE_LOCAL_PENALTY_AMT', 'ACTUAL_END_DATE')]})
finding('F12', f"EPA's file records no complete sanitary survey in the last five years at {len(NOT5)} of {W13['systems']:,} community water systems", 'epa.sdwis_community_systems_sanitary_surveys_on_record', ST['water_agency'] + ' (primacy agency)', ['drinking_water'],
        f"EPA's file for {QW} records a complete sanitary survey on or after {back(QEND, 5)} at {W13['in_five_years']:,} of the {W13['systems']:,} active community water systems under {ST['name']} primacy, and on or after {back(QEND, 3)} at {W13['in_three_years']:,}. "
        f"At the other {len(NOT5)} the latest one it records is older than five years ({W13['latest_is_older_than_five_years']}) or it records none ({W13['none_recorded']}). {D13['state_community_none_recorded_first_reported_in_three_years']} of those {W13['none_recorded']} were first reported to EPA in the last three years. "
        f"Among the {sum(x['systems'] for x in N13):,} active systems that are not community systems, it records one in five years at {sum(x['in_five_years'] for x in N13):,}.",
        LAW_OF['F12'], [YREC[p] for p in NOT5] + [SREC[p] for p in NOT5], len(NOT5), f"active community water systems under {ST['name']} primacy with no complete survey on record since {back(QEND, 5)}",
        ["the rule is a survey every three years for community systems, with five years allowed for some, and every five years for the others",
         "EPA's file does not say which community systems the state allows five years, so no system is said to be past its own limit",
         "a blank in EPA's file does not show that no survey was done; the Department of Health's own system may hold surveys EPA's file does not",
         f"the count runs back from {QEND}, the last day of the quarter EPA's file covers, so a survey only days older than five years is on the list",
         "inspectors' comments and what each survey found are not carried"],
        ["surveys the state holds that EPA's file does not: the Department of Health's own system (Sentry) was not read", 'which community systems the state allows five years between surveys', 'what any survey found',
         f"anything after {QEND}: the file covers EPA's quarter ending that day"],
        {'facts': {'community_systems': W13['systems'], 'surveyed_in_three_years': W13['in_three_years'], 'surveyed_in_five_years': W13['in_five_years'], 'not_in_five_years': len(NOT5), 'latest_is_older_than_five_years': W13['latest_is_older_than_five_years'],
                   'none_recorded': W13['none_recorded'], 'none_recorded_and_first_reported_in_three_years': D13['state_community_none_recorded_first_reported_in_three_years'],
                   'noncommunity_systems': sum(x['systems'] for x in N13), 'noncommunity_surveyed_in_five_years': sum(x['in_five_years'] for x in N13)},
         'definition_quote_ids': [DEFQ['SUBMISSIONYEARQUARTER'][3]]})
F = lambda k: f'[F:{S(FID[k])}]'
R = lambda rid: f'[R:{S(rid)}]'

# gaps -----------------------------------------------------------------------------------------------
G = {}
GAPS = [   # (id, type, the gap as the key words it, why it matters, what it holds back, where it would come from)
    ('G01', 'not_read', "Washington Ecology's own permit system (PARIS) was not read. EPA's file is the national copy and can lag the state's record.",
     "it is the state's own record of the same permits", "any statement that a permit's status today is what EPA's file shows", "Washington Department of Ecology (PARIS)"),
    ('G02', 'not_in_files', "EPA's dated permit file carries no application-received date, so whether each continued permit's renewal application was timely is not tested.",
     'continuation rests on a timely and sufficient (or complete) application', 'any test of whether a continued permit meets the condition the law sets for continuing it', 'the permitting authority\'s own application records'),
    ('G03', 'not_in_files', "Whether a system gave its public notice is not in the record. Only public-notice violations are, and none is linked to the 26 violations in F05 and F06.",
     'Tier 2 notice is due within 30 days of learning of the violation', 'any statement that notice was or was not given', "the water system's own records and the primacy agency's"),
    ('G04', 'by_design', f"The permit file is dated {AS_OF} and the drinking water file is {QW} ({ST['quarter_months']}). They are never combined.",
     'the two subjects have different as-of dates', 'any figure that adds permits to water systems or dates them the same', 'not a missing file: a rule of this packet'),
    ('G05', 'not_read', "Washington Department of Health's own system (Sentry) was not read.", "it is the state's own record of the same water systems", "anything the state holds that it has not reported to EPA", 'Washington Department of Health (Sentry)'),
    ('G06', 'later_version', "Discharge monitoring reports, effluent violations and informal enforcement actions under the permits are not in this version.",
     'they show what a facility discharged and the first steps a regulator took', 'anything about what happens under a permit, continued or not', "EPA's ICIS-NPDES download (other members of the same dated file)"),
    ('G07', 'later_version', "Hazardous waste inspections (42 U.S.C. 6927(e)), toxics releases and air are later versions.",
     'they are the other subjects an EPA reader works with', 'any record outside water', "EPA's RCRAInfo, TRI and ICIS-Air downloads"),
    ('G08', 'later_version', "Water systems and discharge permits are not joined in this version. EPA's water system search gives each water system an EPA facility ID, so a join is possible and is left for a later version.",
     "a join would show where one facility holds both", 'any link between a water system and a permit', "EPA's water system search and the permit file's facility rows, both on EPA's facility ID"),
    ('G09', 'not_in_files', f"For the violations at Region {REGION} systems EPA's drinking water file gives the status and the linked actions and nothing more: no reason a violation stands Unaddressed, no plan and no date. EPA's public case file was read for orders at these systems; EPA Region {REGION}'s own files were not.",
     "the status is the only thing the file says about what EPA has done", 'any account of why a violation stands Unaddressed or when it will be dealt with', f"EPA Region {REGION}"),
    ('G10', 'not_pinned', "No EPA source is pinned that says which paragraph of 42 U.S.C. 300g-3 EPA acts under for water systems in Indian country. The text of (a)(2) is quoted; its application to these systems is not asserted.",
     "the statute's words are about a State without primary enforcement responsibility", 'any statement that EPA has a dated duty under (a)(2) for these systems', "an EPA policy or guidance document on direct implementation"),
    ('G11', 'not_read', "The federal orders themselves were not read. EPA's case file gives each one's date, status and a short summary, and a case that EPA lists without a facility ID would not be found by this join.",
     "an order's own text says what it requires and by when", "any statement of what an order requires in full, or whether its terms were met", f"EPA Region {REGION} (the orders by case number)"),
    ('G12', 'not_in_files', f"EPA's drinking water file leaves the state served blank for some systems EPA runs directly. The ones tied to {ST['name']} by EPA's tribe code or by ID number are in F09; a system in {ST['name']} with neither would not be found.",
     "a count by state misses a system whose state EPA left blank", f"any statement that every EPA-run system in {ST['name']} is listed here", f"EPA Region {REGION}'s own inventory"),
    ('G13', 'not_in_files', "EPA's file can lack a visit, an action or a survey that a state's own record holds. A blank is printed as none recorded in EPA's file, never as none done.",
     "EPA itself tells users to check its Washington permit data against the state's PARIS database", 'any statement that nobody went to a facility or surveyed a system', "Washington Department of Ecology (PARIS) and Washington Department of Health (Sentry)"),
    ('G14', 'by_design', "Inspectors' free-text comments are left out on purpose: they name private people and describe problems at specific wells. What a visit or a survey found is not carried either.",
     'a comment can point to a private person', 'any account of what an inspector saw', "not a missing file: Alexander's decision of 2026-12-22 for this packet"),
    ('G15', 'not_in_files', "EPA's file does not say which community water systems the state allows five years between surveys, so the three-year and five-year counts are printed side by side and no system is said to be past its own limit.",
     'the rule sets three years for community systems and allows five for some', 'any statement that a named system is past the time the rule allows it', 'Washington Department of Health, Office of Drinking Water'),
    ('G16', 'not_in_files', "Whether a permit visit was a comprehensive inspection, and which major facilities a state plan lets go three years, is not tested.",
     "EPA's goal is written for comprehensive inspections and allows alternatives", "any statement that EPA's two-year goal was or was not met at a named facility", "EPA Region 10 and Washington Department of Ecology (the state's compliance monitoring plan)"),
]
for gk, gt, item, why, blocks, where in GAPS:
    G[gk] = b.gap(gt, item, why, blocks, where)
Gt = lambda k: f'[G:{S(G[k])}]'

# reports ------------------------------------------------------------------------------------------------
n = lambda x: f'{x:,}'
yes = lambda v: 'yes' if v else 'no'
fac = lambda r: FAC[num(r)]
ftype = lambda r: f"{FTYPE[fac(r)['FACILITY_TYPE_CODE']]} ({fac(r)['FACILITY_TYPE_CODE']})" if fac(r)['FACILITY_TYPE_CODE'] else '(blank)'
ACTIVITY = {'A': 'Active', 'I': 'Inactive', 'N': 'Changed from public to non-public'}
if any(f'{c} - {w}' not in TXT['dict_sdwa'] for c, w in ACTIVITY.items()):
    raise bc.BuildError("EPA's activity words are not the ones typed here")
OWNER = {c: CODES['OWNER_TYPE_CODE'][c] for c in ('F', 'L', 'N', 'P', 'S')}
owner = lambda p: f"{SYS[p]['OWNER_TYPE_CODE']}: {OWNER[SYS[p]['OWNER_TYPE_CODE']]}"
stype = lambda p: f"{CODES['PWS_TYPE_CODE'][SYS[p]['PWS_TYPE_CODE']]} ({SYS[p]['PWS_TYPE_CODE']})"
OWNER_NOTE = (f"EPA's download summary words owner type N as 'Native American' and EPA's code file words it as '{OWNER['N']}'; both are EPA's, and this packet prints the code with the code file's words. "
              f"{D('dict_sdwa')} {D('codes')}")
if 'N – Native American' not in TXT['dict_sdwa']:
    raise bc.BuildError("EPA's download summary no longer words owner type N as 'Native American'")
key_sentence = lambda s: s[0].upper() + s[1:] + ('' if s.endswith('.') else '.')

synopsis = [
    f"# {ST['name']}: water permits and drinking water, from EPA's own records", '',
    f"Scope: two subjects, kept apart. Individual discharge permits with permit numbers beginning {STATE}, as EPA's permit file of {AS_OF} records them; and public drinking water systems in {ST['name']}, as EPA's drinking water file for {QW} records them. EPA names that quarter by fiscal year: it is {ST['quarter_months']}. {D('permits')} {D('systems')} {QD('SUBMISSIONYEARQUARTER')}",
    f"Sources: EPA's dated bulk files (ICIS-NPDES and SDWIS), EPA's own definitions of the codes in them, the Clean Water Act, the Safe Drinking Water Act, 40 CFR parts 122, 123, 141 and 142, {ST['state_law'][0].split('(')[0]}, EPA's federal case file of {CASES_AS_OF}, EPA's published permit backlog reports, and EPA's inspection strategy. Each is fingerprinted in report 01. {D('dict_npdes')} {D('dict_sdwa')} {D('usc_1342')} {D('usc_300g3')} {D('backlog_state')}",
    f"Method: EPA's files are the national copy; the state's own systems were not read. Every status word is EPA's and is quoted from EPA's definition. Permits and water systems EPA marks as tribal are listed as EPA's file names them, like every other. No figure adds permits to water systems. {Gt('G01')} {Gt('G04')} {Gt('G05')}", '',
    '## At a glance', '',
    f"- Permits: {P3['continued']} of the {P3['in_force']} individual discharge permits in force are running past the end date printed on them ({P3['continued_share_pct']}%). A continued permit remains in effect and enforceable. {F('F01')}",
    f"- {len(FIVE)} of those are five years or more past their end date, and {P4['all']['over_10']} are ten years or more past it. Five years is the longest term the law allows for one permit. {F('F02')}",
    f"- EPA itself issued {len(EPA_ADC)} of the continued permits, including the two with the earliest end dates ({iso(OLDEST[0]['EXPIRATION_DATE'])[:4]} and {iso(OLDEST[1]['EXPIRATION_DATE'])[:4]}). {F('F03')}",
    f"- EPA's own report for {BACKLOG_AS_OF} already lists {BS['backlogged']} of {BS['universe']} state-issued {ST['name']} permits as backlogged. That is a different date, shown beside this file, not compared with it. {F('F04')}",
    f"- Drinking water, state oversight: {U_ST_T['violations']} health-based violations at {U_ST_T['systems']} active systems are marked Unaddressed, EPA's word for not Resolved or Archived, and not addressed by formal enforcement. {F('F05')}",
    f"- {A_ST_T['violations']} more are marked Addressed; for {A_ST_T['every_formal_action_dated_before_period_began']} of them every linked order is dated before the violation's own period began. The record gives no reason and none is offered here. {F('F06')}",
    f"- {D4A['Archived']:,} health-based violations at active systems are marked Archived, EPA's word for not Resolved and more than five years past the end of the noncompliance period. {F('F07')}",
    f"- Drinking water, EPA's direct oversight: EPA Region {REGION} is the primacy agency for {D9['systems']} systems its file lists as serving {ST['name']}. At {U_RG_T['systems']} active ones, {U_RG_T['violations']} health-based violations are marked Unaddressed, none with a formal enforcement action linked. The systems are named with their violations. {F('F08')}",
    f"- EPA leaves the state blank for some systems it runs. {U12['tied_by_tribe_code']['active']} more active ones are tied to {ST['name']} by EPA's tribe code and {U12['tied_by_id_number_only']['active']} by ID number only. {len(U_UN)} of the {U12['tied_by_tribe_code']['active']}, {F09_NAMES[u_open[0]]} and {F09_NAMES[u_open[1]]}, each have a health-based violation marked Unaddressed. They are shown apart and not added to the counts above. {F('F09')}",
    f"- EPA keeps its federal cases in a separate file. It holds formal orders at {len(ORDERS)} of the {len(OPEN_BEGAN)} systems counted above with an Unaddressed violation, not counting the two just named, which have none there: {n_order(True)} under state oversight and {n_order(False)} under EPA's. Every one is dated before the violations listed began, and each is shown in report 02 in EPA's own words. {D('cases')} {F('F05')} {F('F08')}",
    f"- Visits to major permit holders: EPA's file records one in the last year at {M11['visited_in_last_year']} of the {M11['permits']} major permits in force, and in the last two years at {M11['visited_in_last_2_years']}. The federal rule speaks of state programs able to inspect every major discharger at least annually; EPA's own goal is a comprehensive inspection every two years. {F('F10')}",
    f"- After the end date: EPA's file records a visit since the end date at {C11['visited_since_end_date']} of the {len(ADC)} continued permits, a formal enforcement action at {len(ACTED)}, and neither at {P12['continued_with_neither']}. A visit or an action does not show that the renewal moved. {F('F11')}",
    f"- Sanitary surveys: EPA's file records a complete one in the five years to {QEND} at {W13['in_five_years']:,} of the {W13['systems']:,} active community water systems, and in three years at {W13['in_three_years']:,}. At {len(NOT5)} it records none in five years. The rule is three years, with five allowed for some, and the file does not say which. {F('F12')}",
    f"- A blank in EPA's file is not proof that nobody went. The state's own records may hold visits, actions and surveys that EPA's file does not. {Gt('G13')}", '',
    '## 1. What the law says about a permit past its end date', '',
    f"- A permit's term is at most five years. {Q('40 CFR 122.46(a)')} {Q('33 U.S.C. 1342(b)(1)(B)')}",
    f"- A permit whose holder applied for renewal on time stays in effect and enforceable until a new one is issued. What the record shows is how long the old terms have stood. {Q('40 CFR 122.6(b)')} {Q(ST['state_law'][0])}",
    f"- EPA's file carries no application date, so whether each application was on time is not tested here. {Gt('G02')}", '',
    "## 2. What EPA's status words mean for drinking water", '',
    f"- Resolved, Archived, Addressed and Unaddressed are EPA's four words for where a violation stands; each is quoted from EPA's definition in report 02. {QD('Resolved')} {QD('Archived')} {QD('Addressed')} {QD('Unaddressed')}",
    f"- Unaddressed is EPA's status word. It does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations. {QD('Unaddressed')}",
    f"- The population figure beside a system is EPA's estimate for that system, not a count of anyone affected. {QD('POPULATION_SERVED_COUNT')}", '',
    "## 3. Who holds the duty", '',
    f"- Permits: {ST['permit_agency']} for the {P5['by_issuer_code'][SI]} state-issued continued permits, EPA Region {REGION} for the {P5['by_issuer_code'][EI]} EPA-issued. {R(IREC[SI])} {R(IREC[EI])}",
    f"- Drinking water: {ST['water_agency']} for the {n(len(STATE_ACT))} active systems under state primacy; EPA Region {REGION} for the {D9['systems']} systems under its own primacy that it lists as serving {ST['name']}, and for the ones shown apart. {D('systems')} {F('F09')}",
    f"- {D9['by_owner_type'].get('N', 0)} of the {D9['systems']} Region {REGION} systems carry EPA's owner type N; the other {D9['systems'] - D9['by_owner_type'].get('N', 0)} are private, federal, local or state owned systems that EPA regulates directly. {D('systems')}", '',
    "## What public files can't show", '',
    f"- The state's own permit record (Ecology's PARIS) and drinking water record (Health's Sentry) were not read. {Gt('G01')} {Gt('G05')}",
    f"- Whether any water system gave its public notice. {Gt('G03')}",
    f"- Why a violation stands Unaddressed at a Region {REGION} system, any plan for it or any date. {Gt('G09')}",
    f"- Which paragraph of the Safe Drinking Water Act EPA acts under for systems in Indian country; the text is quoted and nothing is asserted from it. {Gt('G10')}",
    f"- What facilities discharge, and any informal enforcement under the permits. {Gt('G06')}",
    f"- Any system in {ST['name']} that EPA runs and lists with no state, no tribe code and no {UPREFIX} number. {Gt('G12')}",
    f"- What each federal order requires in full, and whether its terms were met: the orders themselves were not read. {Gt('G11')}",
    f"- Any link between a water system and a permit: they are not joined in this version. {Gt('G08')}",
    f"- What a visit or a survey found; inspectors' comments are left out on purpose. {Gt('G14')}",
    f"- Whether a permit visit was a comprehensive inspection, and which water systems the state allows five years between surveys. {Gt('G16')} {Gt('G15')}",
    f"- Hazardous waste, toxics releases and air are later versions. {Gt('G07')}", '',
    '_This synopsis is sealed inside the bundle, ahead of the reports._']

# report 01 ---------------------------------------------------------------------------------------------------
rec = ['# Report 01: the record', '',
       f"## Discharge permits: the record in numbers (EPA's file of {AS_OF})", '',
       f"_Permit numbers beginning {STATE}. EPA's file is the national copy. General-permit coverage is a different permit type from an individual permit and is never counted with it. {D('permits')}_", '',
       f"| What | Value | How counted | Source {D('permits')} |", '|---|---|---|---|',
       f"| Rows in EPA's permit file (every version of every permit record) | {n(T['P01']['rows'])} rows | each version is a row | {D('permits')} |",
       f"| Permit numbers | {n(T['P01']['permit_numbers'])} | distinct EXTERNAL_PERMIT_NMBR; each has exactly one current version | {D('permits')} {QD('VERSION_NMBR')} |",
       f"| Individual permits, current version | {T['P02']['count']} | PERMIT_TYPE_CODE NPD, VERSION_NMBR 0 | {D('permits')} |",
       f"| In force | {P3['in_force']} | EPA status Effective or Administratively Continued | {D('permits')} {QD('PERMIT_STATUS_CODE')} |",
       f"| Continued past their end date | {P3['continued']} ({P3['continued_share_pct']}% of those in force) | EPA status Administratively Continued | {D('permits')} {F('F01')} |",
       f"| Continued, at major facilities | {maj_adc} of {maj_force} in force at major facilities | MAJOR_MINOR_STATUS_FLAG M | {D('permits')} {F('F01')} |",
       f"| Continued five whole years or more | {len(FIVE)} ({P4['majors_five_years_or_more']} at major facilities) | whole years from EXPIRATION_DATE to {AS_OF} | {D('permits')} {F('F02')} |",
       f"| Continued more than 180 days | {len(LATE)} | EPA's backlog rule, applied to this file's date | {D('permits')} {QD('backlog')} |",
       f"| Continued permits with no end date | {P3['continued_without_end_date']} | blank EXPIRATION_DATE | {D('permits')} |",
       f"| Effective permits whose end date is before {AS_OF} | {T['P08']['effective_with_end_date_before_as_of']} | status EFF with an earlier EXPIRATION_DATE | {D('permits')} |",
       f"| Individual permits with an issued term over five years | {T['P08']['term_longer_than_5_years']} of {T['P08']['individual_with_both_dates']} with both dates; {T['P08']['term_longer_than_5_years_in_force']} of them in force | EFFECTIVE_DATE to EXPIRATION_DATE over 1,827 days | {D('permits')} |",
       f"| Individual permits with a facility row and a Facility Registry ID | {T['P09']['individual_with_facility_row']} and {T['P09']['individual_with_registry_id']} of {T['P02']['count']} | ICIS_FACILITIES row by permit number; FACILITY_UIN filled | {D('facilities')} {QD('FACILITY_UIN')} |",
       '', "### Current permit records by EPA's permit type", '',
       f"| EPA permit type | EPA's words | Current records | Source {D('permits')} |", '|---|---|---|---|']
for c, k in sorted(T['P01']['current_by_type'].items()):
    rec.append(f"| {c} | {PTYPE[c]} | {n(k)} | {D('permits')} {D('dict_npdes')} |")
rec += ['', "### Individual permits by EPA's status", '', f"| EPA status | EPA's words | Individual permits | At major facilities | Source {D('permits')} |", '|---|---|---|---|---|']
for c, k in sorted(T['P02']['by_status'].items()):
    rec.append(f"| {c} | {PSTATUS[c]} | {k} | {T['P02']['majors_by_status'].get(c, 0)} | {D('permits')} {QD('PERMIT_STATUS_CODE')} |")
rec += ['', '### Continued permits by whole years past their end date', '', f"| Whole years past the end date on {AS_OF} | Continued permits | At major facilities | Source {D('permits')} |", '|---|---|---|---|']
for k, words, *_ in BUCKETS:
    rec.append(f"| {words} | {P4['all'][k]} | {P4['majors'][k]} | {D('permits')} {F('F01')} |")
rec += ['', '### Continued permits by issuer and by kind of facility', '',
        f"_EPA's dictionary gives code {SI} as State and {EI} as U.S. EPA. On the rows of the {len(IND)} individual permits the ISSUING_AGENCY column reads {', '.join(repr(k) + ' (' + str(v) + ')' for k, v in ISSUER_WORDS[SI].items())} for code {SI}, and "
        f"{', '.join(repr(k) + ' (' + str(v) + ')' for k, v in ISSUER_WORDS[EI].items())} for code {EI}. {D('permits')} {QD('AGENCY_TYPE_CODE')} {QD('AGENCY_TYPE_CODE, state')} {QD('AGENCY_TYPE_CODE, EPA')}_", '',
        f"| Issuer code | Read as | Individual permits in force | Continued | Continued more than 180 days | Record {D('permits')} |", '|---|---|---|---|---|---|',
        f"| {SI} | state-issued: {ST['permit_agency']} | {P7['in_force_by_issuer_code'][SI]} | {P5['by_issuer_code'][SI]} | {P7['by_issuer_code'][SI]} | {R(IREC[SI])} |",
        f"| {EI} | EPA-issued: EPA Region {REGION} | {P7['in_force_by_issuer_code'][EI]} | {P5['by_issuer_code'][EI]} | {P7['by_issuer_code'][EI]} | {R(IREC[EI])} |", '',
        f"| EPA's facility indicator | Continued permits | Source {D('permits')} |", '|---|---|---|']
for c, k in sorted(P5['by_facility_type_indicator'].items()):
    rec.append(f"| {c} | {k} | {D('permits')} |")
rec += ['', f"- {len(TRB)} continued permits are at facilities whose EPA facility type is Tribal Government (TRB); all {len(TRB)} are EPA-issued, and each is listed by number and name in report 02. {D('facilities')} {F('F03')}",
        '', f"### Permit numbers beginning {STATE} whose facility row gives another state", '',
        f"_A permit number's first two letters are not the facility's location. EPA's facility row places {len(OUT_OF_STATE)} of the {T['P02']['count']} individual permits outside {ST['name']}; they are counted with the permit numbers beginning {STATE} and are not described as located in {ST['name']}. {D('facilities')}_", '',
        f"| Permit | Name as EPA prints it | Facility row: name | City | State | EPA status | Record {D('facilities')} |", '|---|---|---|---|---|---|---|']
for r in OUT_OF_STATE:
    rec.append(f"| {num(r)} | {r['PERMIT_NAME']} | {fac(r)['FACILITY_NAME']} | {fac(r)['CITY']} | {fac(r)['STATE_CODE']} | {PSTATUS[status(r)]} ({status(r)}) | {R(PREC[num(r)])} |")
usd = lambda x: f'${x:,.2f}'.replace('.00', '')
amount = lambda s_: usd(float(s_)) if s_ else '(blank)'
rec += ['', "## Visits and formal enforcement actions at the permits in force", '',
        f"_From two more members of the same permit file. A visit is a row EPA's file records as an inspection, whatever its type, dated by its end date. Visits whose type ends (IU) are to industrial users that send waste to a sewage plant, not to the permit holder, and are left out of every count of permits. "
        f"A blank means none recorded in EPA's file. {D('inspections')} {D('formal_actions')} {QD('ACTUAL_END_DATE')} {Gt('G13')}_", '',
        f"| Individual permits in force | Permits | Visit in the last year | In two years | In five years | No visit recorded | Source {D('inspections')} |", '|---|---|---|---|---|---|---|']
for words, x in (('Major facilities', M11), (f'Major facilities, state-issued ({SI})', MS11), (f'Major facilities, EPA-issued ({EI})', ME11), ('Not major facilities', P11['not_majors'])):
    rec.append(f"| {words} | {x['permits']} | {x['visited_in_last_year']} | {x['visited_in_last_2_years']} | {x['visited_in_last_5_years']} | {x['no_visit_recorded']} | {D('inspections')} {F('F10')} |")
rec += ['', f"| Kind of visit, in EPA's words | Rows at permits in force | Source {D('inspections')} |", '|---|---|---|']
for c, k in sorted(P11['rows_by_type'].items()):
    rec.append(f"| {c} | {n(k)} | {D('inspections')} |")
rec += ['', f"- The {n(P11['rows_at_permits_in_force'])} rows are {n(P11['distinct_visits'])} distinct visits. The state led {n(P11['rows_by_lead']['S'])} rows and EPA {n(P11['rows_by_lead']['E'])}. The latest is dated {P11['latest_visit']}. {D('inspections')} {QD('STATE_EPA_FLAG')}",
        '', f"| Formal enforcement actions at permits in force | Value | How counted | Source {D('formal_actions')} |", '|---|---|---|---|',
        f"| Actions | {P12['distinct_actions']} | distinct ACTIVITY_ID, all years in the file; {P12['by_agency']['State']} by the state and {P12['by_agency']['EPA']} by EPA | {D('formal_actions')} |",
        f"| Permits with at least one | {P12['permits_with_an_action']} | {P12['permits_with_an_action_in_last_5_years']} of them have one in the last five years | {D('formal_actions')} |",
        f"| Federal penalties | {usd(P12['federal_penalties_each_action_once'])} | assessed or agreed to; each action once | {D('formal_actions')} {QD('FED_PENALTY_ASSESSED_AMT')} |",
        f"| State or local penalties | {usd(P12['state_local_penalties_each_action_once'])} | assessed or agreed to; each action once; {P12['actions_with_both_amounts']} actions carry an amount in both columns, so the two lines are never added | {D('formal_actions')} {QD('STATE_LOCAL_PENALTY_AMT')} |",
        '', f"| Kind of formal action, in EPA's words | Actions | Source {D('formal_actions')} |", '|---|---|---|']
for c, k in sorted(P12['by_type'].items()):
    rec.append(f"| {c} | {k} | {D('formal_actions')} |")
rec += ['', f"## EPA's own backlog reports (a different date: ICIS-NPDES data as of {BACKLOG_AS_OF})", '',
        f"_These are EPA's published figures for an earlier date. They are printed beside this file's figures and no difference between the two dates is computed. EPA's report does not print which permits it counted. {D('backlog_state')} {D('backlog_epa')} {D('backlog_tribal')}_", '',
        f"| EPA's report (ICIS-NPDES data as of 2025-10-01) | Universe | Backlogged | Percent backlogged | Row as printed | Record {D('status_page')} |", '|---|---|---|---|---|---|']
for dk in ('backlog_state', 'backlog_epa', 'backlog_tribal'):
    x = BLINE[dk]
    rec.append(f"| {x['title']} | {x['universe']} | {x['backlogged']} | {x['percent']} | {REGION} {STATE} {x['universe']} {x['backlogged']} {x['percent']} | {R(BREC[dk])} [Q:{S(x['qid'])}] {D(dk)} |")
rec += ['', f"## Drinking water: the record in numbers (EPA's file for {QW})", '',
        f"_A water system is counted under the agency EPA names as its primacy agency, never by the mailing address in its row. A violation is one distinct pair of system ID and violation ID. {D('systems')} {D('violations')}_", '',
        f"| What | Value | How counted | Source {D('systems')} |", '|---|---|---|---|',
        f"| Water systems under {ST['name']} primacy, or that EPA lists as serving {ST['name']} | {n(T['D01']['systems'])} | {n(T['D01']['state_primacy'])} under {ST['name']} primacy and {T['D01']['epa_region_10_primacy']} under EPA Region {REGION} primacy | {D('systems')} |",
        f"| Under {ST['name']} primacy: active | {n(T['D02']['active'])} | PWS_ACTIVITY_CODE A; {n(T['D02']['inactive'])} are not active | {D('systems')} |",
        f"| Active, by EPA system type | {'; '.join(CODES['PWS_TYPE_CODE'][c] + ' (' + c + ') ' + n(k) for c, k in sorted(T['D02']['active_by_type'].items()))} | PWS_TYPE_CODE | {D('systems')} {D('codes')} |",
        f"| Active, by EPA owner type | {'; '.join(c + ' ' + OWNER[c] + ' ' + n(k) for c, k in sorted(T['D02']['active_by_owner_type'].items()))} | OWNER_TYPE_CODE; none of the {n(len(STATE_SYS))} state-primacy systems is owner type N | {D('systems')} {D('codes')} |",
        f"| EPA's per-system population estimates, added up over the active systems | {n(T['D02']['active_population_estimates_summed'])} | a sum of estimates; one household can be counted by more than one system | {D('systems')} {QD('POPULATION_SERVED_COUNT')} |",
        f"| Active systems whose mailing address is outside {ST['name']} | {T['D02']['active_with_mailing_state_not_wa']} | counted under {ST['name']} primacy all the same | {D('systems')} |",
        f"| Rows in EPA's violation file for these systems | {n(T['D03']['rows'])} rows | a row per violation per linked enforcement action; {n(T['D03']['enforcement_only_rows'])} rows hold an enforcement action and no violation ID | {D('violations')} |",
        f"| Distinct violations, every system kept | {n(T['D03']['distinct_violations_all_kept_systems'])} | distinct (PWSID, VIOLATION_ID) | {D('violations')} |",
        f"| Distinct violations, {ST['name']} primacy | {n(T['D04']['distinct'])} | all years in the file, active and inactive systems | {D('violations')} |",
        f"| Of those, health-based | {n(T['D04']['health_based'])} | IS_HEALTH_BASED_IND Y | {D('violations')} |",
        f"| Rows linking a public-notice violation to another violation | {T['D08']['pn_assoc_rows']} | SDWA_PN_VIOLATION_ASSOC rows for these systems | {D('pn')} |",
        '', f"### Violations under {ST['name']} primacy by EPA's status", '',
        f"| EPA's status | Health-based, active systems | Health-based, all systems | Not health-based, all systems | Record {D('violations')} |", '|---|---|---|---|---|']
for s in STATUSES:
    rec.append(f"| {s} | {n(D4A[s])} | {n(T['D04']['health_based_by_status'][s])} | {n(T['D04']['not_health_based_by_status'][s])} | {R(CREC[(STATE, 'active systems', s)])} {R(CREC[(STATE, 'all systems, active or not', s)])} |")
rec += ['', f"## Water systems under EPA Region {REGION} primacy, as EPA's file lists them", '',
        f"_All {D9['systems']} are listed, active or not, in system ID order. EPA's primacy type for every one is Tribal, which EPA's dictionary explains as EPA direct implementation. EPA's owner type is N for {D9['by_owner_type'].get('N', 0)} of them; "
        f"the other {D9['systems'] - D9['by_owner_type'].get('N', 0)} are private, federal, local or state owned. The population figure is EPA's estimate for the system. {D('systems')} {QD('PRIMACY_TYPE')}_", '',
        f"_{OWNER_NOTE}_", '',
        f"| System ID | Name as EPA prints it | Active | EPA system type | EPA owner type | EPA's population estimate | City served, as EPA lists it | Record {D('systems')} |", '|---|---|---|---|---|---|---|---|']
for p in REG_SYS:
    rec.append(f"| {p} | {SYS[p]['PWS_NAME']} | {yes(active(p))} | {SYS[p]['PWS_TYPE_CODE']} | {owner(p)} | {n(pop(p))} | {', '.join(sorted(cities[p])) or '(none listed)'} | {R(SREC[p])} |")
rec += ['', f"| Region {REGION} primacy: health-based violations at active systems, by EPA's status | Violations | Record {D('violations')} |", '|---|---|---|']
for s in STATUSES:
    rec.append(f"| {s} | {D9['active_health_based_by_status'][s]} | {R(CREC[(REGION, 'active systems', s)])} |")
rec += ['', f"- EPA's per-system population estimates added up over the {D9['active']} active Region {REGION} systems come to {n(D9['active_population_estimates_summed'])}; this is a sum of estimates. {D('systems')}",
        '', f"## Water systems under EPA Region {REGION} primacy that EPA's file does not list as serving {ST['name']}", '',
        f"_All {U12['systems']} are listed, active or not, in system ID order, apart from the {D9['systems']} above and never added to them. 'Tied by' says why a system is here: a tribe code is EPA's own and its description names a tribe in {ST['name']}; an ID number beginning {UPREFIX} is a pattern, not proof of a state. "
        f"A county code is EPA's number for a county, and without a state it does not say which state's. {D('unl_systems')} {D('unl_geo')} {QD('STATE_SERVED')} {QD('TRIBAL_CODE')} {QD('PWSID')}_", '',
        f"| System ID | Name as EPA prints it | EPA activity code | EPA owner type | State served, as EPA lists it | Tribe code, in EPA's words | County code | Tied by | Record {D('unl_systems')} |", '|---|---|---|---|---|---|---|---|---|',
        *[f"| {p} | {UNL[p]['PWS_NAME']} | {ACTIVITY[UNL[p]['PWS_ACTIVITY_CODE']]} ({UNL[p]['PWS_ACTIVITY_CODE']}) | {UNL[p]['OWNER_TYPE_CODE'] + ': ' + OWNER[UNL[p]['OWNER_TYPE_CODE']] if UNL[p]['OWNER_TYPE_CODE'] else '(blank)'} | {', '.join(sorted(USTATE[p])) or '(blank)'} | "
          f"{'; '.join(CODES['TRIBAL_CODE'][c] + ' (' + c + ')' for c in sorted(UTRIBE[p])) or '(none)'} | {', '.join(sorted(UCOUNTY[p])) or '(none)'} | {basis(p)} | {R(SREC[p])} |" for p in sorted(UNL)],
        '', f"| Health-based violations at the {len(UACT)} active ones, by EPA's status | Violations | Source {D('unl_violations')} |", '|---|---|---|',
        *[f"| {s_} | {U12['active_health_based_by_status'].get(s_, 0)} | {D('unl_violations')} |" for s_ in STATUSES],
        '', f"## Complete sanitary surveys at active systems (EPA's file for {QW})", '',
        f"_A complete sanitary survey is a site visit EPA codes SNSV. Three years runs back to {back(QEND, 3)} and five years to {back(QEND, 5)}, counted from {QEND}, the last day of the quarter the file covers. The three groups are kept apart and never added together. {D('site_visits')} {QD('SUBMISSIONYEARQUARTER')} {Gt('G13')}_", '',
        f"| Active systems | EPA system type | Systems | Complete survey in three years | In five years | Latest is older than five years | None recorded | Source {D('site_visits')} |", '|---|---|---|---|---|---|---|---|',
        *[f"| {words} | {CODES['PWS_TYPE_CODE'][t_]} ({t_}) | {n(x[t_]['systems'])} | {n(x[t_]['in_three_years'])} | {n(x[t_]['in_five_years'])} | {n(x[t_]['latest_is_older_than_five_years'])} | {n(x[t_]['none_recorded'])} | {D('site_visits')} |"
          for words, x in ((f"{ST['name']} primacy", D13['state_active']), (f"EPA Region {REGION} primacy, listed as serving {ST['name']}", D13['region_10_active']), (f"EPA Region {REGION} primacy, not listed as serving {ST['name']}", D13['not_listed_as_serving_the_state_active']))
          for t_ in ('CWS', 'NTNCWS', 'TNCWS')],
        '', f"- The rule's three and five years are written for state programs. They are not applied here to the systems EPA oversees directly, and the counts for those are shown as counts only. {Q('40 CFR 142.16(o)(2)(i)')} {D('site_visits')}",
        '', f"## Federal orders at the systems named in report 02 (EPA's federal case file of {CASES_AS_OF})", '',
        f"_EPA's federal cases are in a separate file from its drinking water file. A case is tied to a system by EPA's facility ID, taken from EPA's water system search dated {SEARCH_AS_OF}, never by name. {D('cases')} {D('search_ids')}_", '',
        f"| What | Value | How counted | Source {D('cases')} |", '|---|---|---|---|',
        f"| Systems looked up | {len(OPEN_BEGAN)} | every active system with an Unaddressed health-based violation that EPA lists under {ST['name']}; all have an EPA facility ID. The {len(U_UN)} in the section above were looked up too, and no case is tied to either | {D('search_ids')} |",
        f"| Systems with a formal order | {len(ORDERS)} | {n_order(True)} under {ST['name']} primacy and {n_order(False)} under EPA Region {REGION} primacy | {D('case_facilities')} |",
        f"| Orders | {len(order_cases)} | cases of type Administrative - Formal with a Final Order Issued date; one order names {max(sum(1 for x in pairs if x[2] == c) for c in order_cases)} of these systems | {D('cases')} {D('case_milestones')} |",
        f"| System and order pairs dated before every violation listed at that system | {T['D11']['pairs_dated_before_every_listed_violation_began']} of {len(pairs)} | final order date against the earliest period begin date listed | {D('case_milestones')} {D('violations')} |",
        f"| Pairs that EPA's drinking water file also holds | {T['D11']['pairs_also_in_the_drinking_water_file']} of {len(pairs)} | a formal action of the same date at the same system, on any violation | {D('violations')} |",
        *[f"- EPA gives {SYS[p]['PWS_NAME']} ({p}) a facility ID that {ID_USES[FACILITY_ID[p]]} water systems share, so a case tied to that ID could concern either one. "
          f"{sum(1 for d_, _ in ORDERS[p] if d_ in FORMAL_AT[p])} of its {len(ORDERS[p])} orders are also in the drinking water file, on the same date, under this system's own ID. {D('search_ids')} {D('violations')}"
          for p in sorted(ORDERS) if ID_USES[FACILITY_ID[p]] > 1],
        '', "## EPA's words for the codes used in report 02", '', f"| Code list | Code | EPA's words | Source {D('codes')} |", '|---|---|---|---|']
for c in sorted({v['RULE_CODE'] for g in (U_ST, A_ST, U_RG, A_RG, U_UN) for v in g.values()}):
    rec.append(f"| Rule | {c} | {CODES['RULE_CODE'][c]} | {D('codes')} |")
for c in used_codes:
    rec.append(f"| Violation | {c} | {CODES['VIOLATION_CODE'][c]} | {D('codes')} |")
for c in sorted({a[2] for g in (U_ST, A_ST, U_RG, A_RG) for k in g for a in LINKS[k]}):
    rec.append(f"| Enforcement action type | {c} | {CODES['ENFORCEMENT_ACTION_TYPE_CODE'][c]} | {D('codes')} |")
for c in sorted(OWNER):
    rec.append(f"| Owner type | {c} | {OWNER[c]} | {D('codes')} |")
rec += ['', '## Which edition prints what', '',
        f"- Everything in this version is public: each finding rests on more than one official record. The admin edition prints the same pages. {D('permits')} {D('systems')}",
        f"- Permits and water systems EPA marks as tribal are listed like every other, by ID and name as EPA's file prints them. Nothing in this packet is text from a tribe's own pages, so nothing here waits for a council. {D('facilities')} {D('systems')}",
        f"- A water system's organization and administrative contact name are carried in the system's record as EPA's file prints them. The contact's e-mail, phone, fax, street address, mailing city and ZIP code are never read into any file of this bundle. {D('systems')}",
        f"- At {len(LEFT)} of the water systems in this packet the name, the organization and the contact are left out, because EPA's file does not show whether the name is a private person's. The words {NAME_OUT} stand in their place. The system number leads to EPA's own public record. Every count includes these systems. {D('system_names')} {D('systems')}",
        f"- No person served by a water system is named, described or counted in a way that could single anyone out; the only population figures are EPA's per-system estimates. {D('systems')}",
        '', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    size = os.path.getsize(next(pth for k_, pth in b.doc_paths.items() if b.doc_by_key[k_] == d_['doc_id']))
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; {d_['release']}; {d_['source_url']}; {size:,} bytes; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")
z = manifest_in['sources']
rec += ['', f"- The two EPA zips the state's rows were cut from: npdes_downloads.zip, {z['npdes_downloads.zip']['bytes']:,} bytes, sha256 {z['npdes_downloads.zip']['sha256']}; SDWA_latest_downloads.zip, {z['SDWA_latest_downloads.zip']['bytes']:,} bytes, "
        f"sha256 {z['SDWA_latest_downloads.zip']['sha256']}. They are too large to carry; the record of the cut lists rows read and rows kept for each file. {D('extract')}",
        f"- The two EPA zips the federal case rows and facility IDs were cut from: case_downloads.zip, {cases_in['sources']['case_downloads.zip']['bytes']:,} bytes, sha256 {cases_in['sources']['case_downloads.zip']['sha256']}; SDWA_system_search_download.zip, "
        f"{cases_in['sources']['SDWA_system_search_download.zip']['bytes']:,} bytes, sha256 {cases_in['sources']['SDWA_system_search_download.zip']['sha256']}. {D('case_extract')}",
        f"- The rows of the systems EPA does not list as serving {ST['name']} were cut from the same zips. {D('unl_extract')}",
        f"- The visits, formal actions and site visits were cut from the first two zips. Two columns of the site visit file were left out at the cut, the inspectors' free-text comments and a security evaluation code, so they are in no file of this bundle. {D('oversight_extract')} {Gt('G14')}"]

# report 02 ---------------------------------------------------------------------------------------------------
fx = {f['finding_id']: f for f in b.findings}
ORDER = ['F01', 'F02', 'F03', 'F04', 'F05', 'F06', 'F07', 'F08', 'F09', 'F10', 'F11', 'F12']
AS_F01 = ('F02', 'F11')      # the duty-holder is F01's, word for word
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {D('permits')} {D('violations')} |", '|---|---|---|---|---|---|']
for k in ORDER:
    f = fx[FID[k]]
    fin.append(f"| {TITLE[k]} | {f['count']} {f['count_unit']} | {f['status']} | Documented anomaly | {DUTY[k] if k not in AS_F01 else DUTY['F01']} | {F(k)} |")
fin += ['', '## How each label is given', '']
for k in ORDER:
    f = fx[FID[k]]
    fin.append(f"- {TITLE[k]}: kind, {f['label_rule']['kind']}; status {f['status']}, {f['label_rule']['status']}. {F(k)}")
DEF_OF = {'F01': ['PERMIT_STATUS_CODE', 'VERSION_NMBR', 'EXPIRATION_DATE'], 'F02': ['EXPIRATION_DATE'], 'F03': ['PERMIT_STATUS_CODE', 'AGENCY_TYPE_CODE', 'AGENCY_TYPE_CODE, state', 'AGENCY_TYPE_CODE, EPA'], 'F04': ['backlog', 'backlog, state definitions'],
          'F05': ['Unaddressed', 'POPULATION_SERVED_COUNT'], 'F06': ['Addressed', 'POPULATION_SERVED_COUNT'], 'F07': ['Archived', 'Archived, inactive systems', 'Resolved'],
          'F08': ['PRIMACY_TYPE', 'Unaddressed', 'POPULATION_SERVED_COUNT'], 'F09': ['STATE_SERVED', 'TRIBAL_CODE', 'Indian country data caveat', 'PWSID', 'Unaddressed'],
          'F10': ['MAJOR_MINOR_STATUS_FLAG', 'ACTUAL_END_DATE', 'STATE_EPA_FLAG', 'inspection goal', 'inspection goal, alternative', 'Washington data alert', 'Washington data alert, what to do'],
          'F11': ['ACTUAL_END_DATE', 'SETTLEMENT_ENTERED_DATE', 'FED_PENALTY_ASSESSED_AMT', 'STATE_LOCAL_PENALTY_AMT'], 'F12': ['SUBMISSIONYEARQUARTER', 'POPULATION_SERVED_COUNT']}
DOC_WORDS = {'strategy': "EPA's Clean Water Act NPDES Compliance Monitoring Strategy", 'known_problems': "EPA's Known Data Problems page", 'dict_npdes': "EPA's ICIS-NPDES download summary", 'dict_sdwa': "EPA's SDWA download summary", 'status_page': "EPA's NPDES Permit Status Reports page"}


def head(k):
    f = fx[FID[k]]
    out = ['', f'## {TITLE[k]}', '',
           f"Present in the bundle: computed from EPA's files and checked; documented anomaly (records set side by side; no rule is claimed to be broken). Duty-holder: {DUTY[k] if k not in AS_F01 else DUTY['F01']}. {F(k)}",
           '', f"{f['statement']} {F(k)}"]
    if LAW_OF[k]:
        out += ['', '### What the law says', '']
        for c in LAW_OF[k]:
            dk, place, text = LAWQ[c]
            out.append(f"- \"{text}\" {c.split(', part')[0]}, {place}; {LAW_SRC[dk]}, read {LAW_READ.get(dk, READ)} {Q(c)} [L:{c}] {F(k)}")
    out += ['', "### EPA's own words for the terms used", '']
    for name in DEF_OF[k]:
        dk, place, text, _ = DEFQ[name]
        out.append(f"- \"{text}\" {DOC_WORDS[dk]}, {place} {QD(name)} {F(k)}")
    return out


def tail(k):
    out = ['', '### How to read this', ''] + [f'- {key_sentence(x)} {F(k)}' for x in NOTES[k]]
    if k in ('F08', 'F09'):
        out.append(f"- {R10_LAW_CAUTION} {Gt('G10')} {F(k)}")
    return out + ['', "### What these files can't show", ''] + [f'- {key_sentence(x)} {F(k)}' for x in fx[FID[k]]['not_shown']]


def permit_table(k, rows, with_type=False):
    out = [f"| Permit | Name as EPA prints it | Facility row: name, city, state | Issuer code | Major facility | {'EPA facility type | ' if with_type else ''}End date | Whole years past | Record {F(k)} |",
           '|---|---|---|---|---|---|---|---|' + ('---|' if with_type else '')]
    for r in rows:
        out.append(f"| {num(r)} | {r['PERMIT_NAME']} | {fac(r)['FACILITY_NAME']}, {fac(r)['CITY']}, {fac(r)['STATE_CODE']} | {issuer(r)} | {yes(major(r))} | {ftype(r) + ' | ' if with_type else ''}{iso(r['EXPIRATION_DATE'])} | {years_past(r)} | {R(PREC[num(r)])} {F(k)} |")
    return out


fin += head('F01') + ['', '### What the record shows', '',
                      f"_All {len(ADC)} continued permits, in permit number order. 'End date' is EPA's EXPIRATION_DATE; 'whole years past' is counted to {AS_OF}. {D('permits')} {D('facilities')}_", ''] + permit_table('F01', ADC) + tail('F01')
fin += head('F02') + ['', '### What the record shows', '',
                      f"_The {len(FIVE)} continued permits five whole years or more past their end date, in permit number order. {D('permits')} {D('facilities')}_", ''] + permit_table('F02', FIVE)
fin += ['', f"- Issued terms: {T['P08']['term_longer_than_5_years']} of the {T['P08']['individual_with_both_dates']} individual permits with both dates show a term over five years, and {T['P08']['term_longer_than_5_years_in_force']} of those are in force. "
        f"The {T['P08']['term_longer_than_5_years']} are {' and '.join(num(r) + ' (' + PSTATUS[status(r)] + ', in effect from ' + iso(r['EFFECTIVE_DATE']) + ')' for r in LONG)}. {' '.join(R(PREC[num(r)]) for r in LONG)} {F('F02')}"] + tail('F02')
fin += head('F03') + ['', '### What the record shows', '',
                      f"_The {len(EPA_ADC)} EPA-issued continued permits, in permit number order, with EPA's facility type for each. {D('permits')} {D('facilities')}_", ''] + permit_table('F03', EPA_ADC, with_type=True)
fin += ['', f"### The {len(TRB)} at EPA facility type Tribal Government, as EPA's file prints them", '',
        f"| Permit | Name as EPA prints it | End date | Record {F('F03')} |", '|---|---|---|---|']
for r in TRB:
    fin.append(f"| {num(r)} | {r['PERMIT_NAME']} | {iso(r['EXPIRATION_DATE'])} | {R(PREC[num(r)])} {F('F03')} |")
fin += ['', f"- EPA's own report for {BACKLOG_AS_OF} lists {BLINE['backlog_tribal']['backlogged']} of {BLINE['backlog_tribal']['universe']} existing individual tribal permits in {ST['name']} as backlogged ({BLINE['backlog_tribal']['percent']}); a different date, printed as EPA prints it. {R(BREC['backlog_tribal'])} {F('F03')}"]
fin += tail('F03')
fin += head('F04') + ['', '### What the record shows', '',
                      f"| Permitting authority | EPA's report, data as of {BACKLOG_AS_OF}: backlogged of universe | EPA's printed percentage | EPA's file of {AS_OF}: continued more than 180 days, of those in force | Records {F('F04')} |", '|---|---|---|---|---|',
                      f"| {ST['permit_agency']} (state-issued) | {BS['backlogged']} of {BS['universe']} | {BS['percent']} | {P7['by_issuer_code'][SI]} of {P7['in_force_by_issuer_code'][SI]} | {R(BREC['backlog_state'])} {R(IREC[SI])} {F('F04')} |",
                      f"| EPA Region {REGION} (EPA-issued) | {BE['backlogged']} of {BE['universe']} | {BE['percent']} | {P7['by_issuer_code'][EI]} of {P7['in_force_by_issuer_code'][EI]} | {R(BREC['backlog_epa'])} {R(IREC[EI])} {F('F04')} |"] + tail('F04')


def system_table(k, ids, counts):
    out = [f"| System ID | Name as EPA prints it | EPA system type | EPA owner type | EPA's population estimate | Organization and administrative contact, as EPA lists them | County or city served | Violations here | Record {F(k)} |",
           '|---|---|---|---|---|---|---|---|---|']
    for p in ids:
        org, adm = SYS[p]['ORG_NAME'] or '(organization blank)', SYS[p]['ADMIN_NAME'] or '(contact blank)'
        out.append(f"| {p} | {SYS[p]['PWS_NAME']} | {stype(p)} | {owner(p)} | {n(pop(p))} | {org if org == adm else org + '; ' + adm} | {', '.join(sorted(counties[p]) or sorted(cities[p])) or '(none listed)'} | {counts[p]} | {R(SREC[p])} {F(k)} |")
    return out


def violation_table(k, g, cite=None):
    """One row per violation, all of one EPA status (named in the heading above the table). The column on formal-action dates is printed only where a formal action is linked."""
    formal = any(formal_dates(key_) for key_ in g)
    out = [f"| System ID | Violation ID | Rule | Violation, in EPA's words | Period began | Enforcement actions EPA's file links | {'Every linked formal action dated before the period began | ' if formal else ''}Public-notice violation linked | Record {cite or F(k)} |",
           '|---|---|---|---|---|---|---|---|' + ('---|' if formal else '')]
    for key_ in sorted(g):
        v = g[key_]
        acts = '; '.join(act_words(a) for a in sorted(LINKS[key_], key=lambda a: (day(a[0]), a[1]))) or 'none'
        before = b.rec_by_id[VREC[key_]]['fields']['Every Linked Formal Action Is Dated Before The Period Began']
        out.append(f"| {key_[0]} | {key_[1]} | {rule_words(v)} | {CODES['VIOLATION_CODE'][v['VIOLATION_CODE']]} ({v['VIOLATION_CODE']}) | {iso(v['COMPL_PER_BEGIN_DATE'])} | {acts} | "
                   f"{before + ' | ' if formal else ''}{yes(PN[key_])} | {R(VREC[key_])} {cite or F(k)} |")
    return out


def order_table(k, prim):
    """The federal orders at a finding's systems, one row per system and order, with EPA's own words on what each was about."""
    out = ['', "### Federal orders at these systems, from EPA's separate case file", '',
           f"_Looked up for the {sum(1 for p in OPEN_BEGAN if (SYS[p]['PRIMACY_AGENCY_CODE'] == STATE) == prim)} systems above with an Unaddressed violation. Every order below is dated before those violations began. The words on each order are EPA's, from its case summary. {D('cases')} {D('case_milestones')} {F(k)}_", '',
           f"| System ID | Name as EPA prints it | EPA case number | Final order date | EPA's case status | EPA's words on the order | Violations listed here began | Formal action of that date in the drinking water file | Record {F(k)} |", '|---|---|---|---|---|---|---|---|---|']
    for p in sorted(ORDERS):
        if (SYS[p]['PRIMACY_AGENCY_CODE'] == STATE) == prim:
            for d_, c in ORDERS[p]:
                words = ' '.join(f'"{w}" [Q:{S(q)}]' for w, q in zip(ORDER_WORDS[CASE[c]['CASE_NUMBER']], OQ[c]))
                out.append(f"| {p} | {SYS[p]['PWS_NAME']} | {CASE[c]['CASE_NUMBER']} | {d_.isoformat()} | {CASE[c]['ACTIVITY_STATUS_DESC']} | {words} | from {min(OPEN_BEGAN[p]).isoformat()} | {yes_no(d_ in FORMAL_AT[p])} | {R(OREC[(p, c)])} {F(k)} |")
    return out


per = lambda g: collections.Counter(k[0] for k in g)


def survey_table(k):
    """The latest complete sanitary survey at each of a finding's systems, beside the date its earliest listed violation began."""
    out = ['', '### The latest complete sanitary survey at these systems', '',
           f"_From EPA's site visit records. A survey is not an enforcement action, and one dated after a violation began does not show that the violation was dealt with. {D('site_visits')} {F(k)}_", '',
           f"| System ID | Name as EPA prints it | Latest complete survey | Earliest violation listed here began | Survey dated after that | Record {F(k)} |", '|---|---|---|---|---|---|']
    for p in OPEN_AT[k]:
        out.append(f"| {p} | {ANYSYS[p]['PWS_NAME']} | {last_survey(p)} | {first_open(p).isoformat()} | {yes_no(survey_after(p))} | {R(YREC[p])} {F(k)} |")
    return out


fin += head('F05') + ['', '### The systems, as EPA lists them', ''] + system_table('F05', U_ST_T['system_ids'], per(U_ST)) + ['', '### The violations marked Unaddressed, as EPA records them', ''] + violation_table('F05', U_ST)
fin += ['', f"- EPA's per-system population estimates for these {U_ST_T['systems']} systems add up to {n(U_ST_T['population_estimates_summed'])}; a sum of estimates. {D('systems')} {F('F05')}"] + order_table('F05', True) + survey_table('F05') + tail('F05')
fin += head('F06') + ['', '### The systems, as EPA lists them', ''] + system_table('F06', A_ST_T['system_ids'], per(A_ST)) + ['', '### The violations marked Addressed, as EPA records them', ''] + violation_table('F06', A_ST)
fin += ['', f"- EPA's per-system population estimates for these {A_ST_T['systems']} systems add up to {n(A_ST_T['population_estimates_summed'])}; a sum of estimates. {D('systems')} {F('F06')}",
        f"- EPA's file sorts enforcement actions into Formal, Informal and Resolving; the category printed beside each action is EPA's. {D('dict_sdwa')} {F('F06')}"] + tail('F06')
fin += head('F07') + ['', '### What the record shows', '', f"| EPA's status | Health-based violations, active systems | Health-based violations, all systems | Records {F('F07')} |", '|---|---|---|---|']
for s in STATUSES:
    fin.append(f"| {s} | {n(D4A[s])} | {n(T['D04']['health_based_by_status'][s])} | {R(CREC[(STATE, 'active systems', s)])} {R(CREC[(STATE, 'all systems, active or not', s)])} {F('F07')} |")
fin += tail('F07')
fin += head('F08') + ['', f"### The {D9['systems']} systems by EPA's owner type", '', f"_{OWNER_NOTE}_", '', f"| EPA owner type | Systems under Region {REGION} primacy | Among the {U_RG_T['systems']} with Unaddressed violations | Source {F('F08')} |", '|---|---|---|---|']
for c, k_ in sorted(D9['by_owner_type'].items()):
    fin.append(f"| {c}: {OWNER[c]} | {k_} | {U_RG_T['systems_by_owner_type'].get(c, 0)} | {D('systems')} {F('F08')} |")
fin += ['', f"### The {U_RG_T['systems']} systems, as EPA lists them", ''] + system_table('F08', U_RG_T['system_ids'], per(U_RG)) + ['', f"### The {U_RG_T['violations']} violations marked Unaddressed, as EPA records them", ''] + violation_table('F08', U_RG)
fin += ['', f"- EPA's per-system population estimates for these {U_RG_T['systems']} systems add up to {n(U_RG_T['population_estimates_summed'])}; a sum of estimates, not a count of people affected. {D('systems')} {F('F08')}",
        f"- By the year the period began: {', '.join(y + ': ' + str(c) for y, c in U_RG_T['by_period_begin_year'].items())}. {D('violations')} {F('F08')}",
        '', '### The one violation marked Addressed', ''] + violation_table('F08', A_RG, cite=D('violations'))
fin += [f"- It is at {A_RG_SYS[0]['pwsid']}, {A_RG_SYS[0]['name']} (EPA owner type {owner(A_RG_SYS[0]['pwsid'])}; EPA's population estimate {n(A_RG_SYS[0]['population_estimate'])}). {R(SREC[A_RG_SYS[0]['pwsid']])} {D('violations')}"] if len(A_RG_SYS) == 1 else []
fin += order_table('F08', False) + survey_table('F08')
fin += tail('F08')
fin += head('F09') + ['', f"### The {len(UACT)} active systems, and what ties each one to {ST['name']}", '',
                      f"| System ID | Name as EPA prints it | EPA system type | EPA owner type | EPA's population estimate | Organization and administrative contact, as EPA lists them | State served, as EPA lists it | Tribe code, in EPA's words | Tied by | Unaddressed health-based violations | Record {F('F09')} |",
                      '|---|---|---|---|---|---|---|---|---|---|---|']
for p in UACT:
    x = UNL[p]
    org, adm = x['ORG_NAME'] or '(organization blank)', x['ADMIN_NAME'] or '(contact blank)'
    fin.append(f"| {p} | {x['PWS_NAME']} | {CODES['PWS_TYPE_CODE'][x['PWS_TYPE_CODE']]} ({x['PWS_TYPE_CODE']}) | {x['OWNER_TYPE_CODE']}: {OWNER[x['OWNER_TYPE_CODE']]} | {int(x['POPULATION_SERVED_COUNT'] or 0):,} | {org if org == adm else org + '; ' + adm} | "
               f"{', '.join(sorted(USTATE[p])) or '(blank)'} | {'; '.join(CODES['TRIBAL_CODE'][c] + ' (' + c + ')' for c in sorted(UTRIBE[p])) or '(none)'} | {basis(p)} | {sum(1 for k in U_UN if k[0] == p)} | {R(SREC[p])} {F('F09')} |")
fin += ['', f"### The {len(U_UN)} violations marked Unaddressed, as EPA records them", ''] + violation_table('F09', U_UN)
fin += ['', f"- Not active, and listed in report 01 only: {U12['by_activity']['I']} inactive systems and {U12['by_activity']['N']} that EPA marks as changed from public to non-public. {D('unl_systems')} {F('F09')}",
        f"- Federal cases tied to the two systems' EPA facility IDs ({', '.join(UFAC[p] for p in u_open)}): {sum(len(UCASES[UFAC[p]]) for p in u_open)}. {D('unl_search')} {D('unl_cases')} {F('F09')}"]
fin += survey_table('F09') + tail('F09')
kind_of = lambda v: f"{v['COMP_MONITOR_TYPE_DESC']} ({ {'S': 'state', 'E': 'EPA'}[v['STATE_EPA_FLAG']] })"
fin += head('F10') + ['', '### What the record shows', '',
                      f"_All {len(MAJ)} major permits in force, in permit number order, with the latest visit EPA's file records at each. Visits to industrial users are left out. {D('inspections')} {D('permits')}_", '',
                      f"| Permit | Name as EPA prints it | Issuer code | Latest visit | Kind of visit and who led it | Visit in the last year | In two years | Record {F('F10')} |", '|---|---|---|---|---|---|---|---|']
for r in MAJ:
    fin.append(f"| {num(r)} | {r['PERMIT_NAME']} | {issuer(r)} | {iso(last_visit(r)['ACTUAL_END_DATE'])} | {kind_of(last_visit(r))} | {yes(visited_within(r, 1))} | {yes(visited_within(r, 2))} | {R(WREC[num(r)])} {F('F10')} |")
fin += tail('F10')
fin += head('F11') + ['', f"### The {len(UNSEEN)} with no visit recorded since the end date", '',
                      f"_In permit number order. The latest visit is the latest of any date in EPA's file. {D('inspections')} {D('formal_actions')} {D('permits')}_", '',
                      f"| Permit | Name as EPA prints it | Issuer code | Major facility | End date | Whole years past | Latest visit in EPA's file | Formal action since the end date | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|---|']
for r in UNSEEN:
    fin.append(f"| {num(r)} | {r['PERMIT_NAME']} | {issuer(r)} | {yes(major(r))} | {iso(r['EXPIRATION_DATE'])} | {years_past(r)} | {iso(last_visit(r)['ACTUAL_END_DATE']) if last_visit(r) else 'none recorded'} | {yes(acts_since(r))} | {R(WREC[num(r)])} {R(AREC[num(r)])} {F('F11')} |")
fin += ['', f"### The {len(P12['actions_since_end_date'])} formal enforcement actions dated after the end date, at {len(ACTED)} permits", '',
        f"_In permit number order, then by date. Amounts are EPA's, assessed or agreed to; a blank is EPA's blank and is not read as zero. {D('formal_actions')}_", '',
        f"| Permit | Name as EPA prints it | End date | Date of the action | Kind of action, in EPA's words | Agency | Federal penalty | State or local penalty | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|---|']
for r in ACTED:
    for x in acts_since(r):
        fin.append(f"| {num(r)} | {r['PERMIT_NAME']} | {iso(r['EXPIRATION_DATE'])} | {iso(x['SETTLEMENT_ENTERED_DATE'])} | {x['ENF_TYPE_DESC']} | {x['AGENCY']} | {amount(x['FED_PENALTY_ASSESSED_AMT'])} | {amount(x['STATE_LOCAL_PENALTY_AMT'])} | {R(AREC[num(r)])} {F('F11')} |")
fin += ['', f"- Every visit and every formal action at each of the {len(IN_FORCE)} permits in force is in the bundle's records: one record of visits and one of actions per permit, each naming its own file. {D('inspections')} {D('formal_actions')} {F('F11')}"] + tail('F11')
fin += head('F12') + ['', f"### The {len(NOT5)} community systems with no complete survey on record since {back(QEND, 5)}", '',
                      f"_In system ID order. {D('site_visits')} {D('systems')}_", '',
                      f"| System ID | Name as EPA prints it | County or city served | EPA's population estimate | First reported to EPA | Latest complete survey | Record {F('F12')} |", '|---|---|---|---|---|---|---|']
for p in NOT5:
    fin.append(f"| {p} | {SYS[p]['PWS_NAME']} | {', '.join(sorted(counties[p]) or sorted(cities[p])) or '(none listed)'} | {n(pop(p))} | {iso(SYS[p]['FIRST_REPORTED_DATE']) or '(blank)'} | {SURVEYS[p][-1].isoformat() if SURVEYS.get(p) else 'none recorded'} | {R(YREC[p])} {F('F12')} |")
fin += tail('F12')

# report 03 ---------------------------------------------------------------------------------------------------
gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for gk, *_ in GAPS:
    g = next(x for x in b.gaps if x['gap_id'] == G[gk])
    gap.append(f"- {g['required_item']} Why it matters: {g['why_required']}. Holds back: {g['blocks']}. Would come from: {g['where_it_usually_comes_from']}. {Gt(gk)}")
informal_pn = sorted((k, a) for k in U_RG for a in LINKS[k] if 'Public Notification' in CODES['ENFORCEMENT_ACTION_TYPE_CODE'][a[2]])
gap += ['', '## Beside the gaps: what the record does hold', '']
for k, a in informal_pn:
    gap.append(f"- Public notice: EPA's file links an action of type '{CODES['ENFORCEMENT_ACTION_TYPE_CODE'][a[2]]}' ({a[2]}, {a[3]}, {iso(a[0])}) to violation {k[1]} at system {k[0]}. It is printed in report 02 as EPA records it. {R(VREC[k])} {Gt('G03')}")
gap += [f"- Public-notice violations: {U_RG_T['with_linked_public_notice_violation']} of the {U_RG_T['violations']} Unaddressed violations at Region {REGION} systems are linked to one in EPA's file, and "
        f"{T['D08']['of_the_26_with_linked_public_notice_violation']} of the {U_ST_T['violations'] + A_ST_T['violations']} at state-primacy systems. The link is stated and no reason is given. {D('pn')} {Gt('G03')}",
        '', '## Conflicts between documents', '',
        f"- EPA's two descriptions of water system owner type N differ in wording: the download summary says 'Native American' and the code file says '{OWNER['N']}'. Both are printed; neither is corrected. {D('dict_sdwa')} {D('codes')}",
        f"- EPA's backlog reports for {BACKLOG_AS_OF} and EPA's permit file of {AS_OF} give different counts. They are two dates of one system, printed side by side, and are not treated as a conflict or as movement over time. {D('backlog_state')} {D('permits')} {F('F04')}",
        f"- EPA's federal case file and its drinking water file do not hold the same orders: {len(pairs) - T['D11']['pairs_also_in_the_drinking_water_file']} of the {len(pairs)} system and order pairs in report 02 have no formal action of that date at that system in the drinking water file. "
        f"Both files are EPA's; neither is corrected and no reason is offered. {D('cases')} {D('violations')} {F('F05')} {F('F08')}",
        f"- How often a major discharger is to be inspected: the federal rule for state programs says at least annually, and EPA's 2014 strategy sets a goal of a comprehensive inspection every two years, or three for some. Both are in force as far as these files show; both are printed and neither is chosen. {Q('40 CFR 123.26(e)(5), part 2')} {QD('inspection goal')} {F('F10')}",
        f"- No other conflict between two documents is recorded. {D('permits')} {D('systems')}"]

# report 04 ---------------------------------------------------------------------------------------------------
pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address and sha256. The same {len(DOCS)} files are fingerprinted in pinned_inputs_sha256.txt in the key folder, and EPA's four zips in source_zips_sha256.txt. {D('extract')} {D('case_extract')}",
      f"- The answer key ({STATE}_EPA_WATER_KEY, version 0.6) and its recount were committed before this builder was changed to match them. The recount reads the same files with its own code. {D('permits')} {D('systems')}",
      f"- A permit: look up its number in ICIS_PERMITS, take the row with VERSION_NMBR 0, and read PERMIT_STATUS_CODE and EXPIRATION_DATE. Its facility row is the ICIS_FACILITIES row with the same number. {D('permits')} {D('facilities')}",
      f"- A water system: look up its PWSID in SDWA_PUB_WATER_SYSTEMS and read PRIMACY_AGENCY_CODE. A violation is one distinct (PWSID, VIOLATION_ID) in SDWA_VIOLATIONS_ENFORCEMENT; its linked actions are the other columns of its rows. {D('systems')} {D('violations')}",
      f"- Each law quote and each EPA definition names its place and was found word for word in the pinned text. {D('cfr_122_6')} {D('usc_300g3')} {D('dict_sdwa')} {D('dict_npdes')}",
      f"- A federal order: take the system's REGISTRY_ID from SDWA_SYSTEM_SEARCH, find it in CASE_FACILITIES, and read the case by its number in CASE_ENFORCEMENTS and its Final Order Issued date in CASE_MILESTONES. {D('search_ids')} {D('cases')}",
      f"- A system EPA does not list as serving {ST['name']}: look up its PWSID in SDWA_GEOGRAPHIC_AREAS, read STATE_SERVED and TRIBAL_CODE, and read the tribe code's description in SDWA_REF_CODE_VALUES. {D('unl_geo')} {D('codes')}",
      f"- A visit: take the permit's rows in NPDES_INSPECTIONS, set aside types ending (IU), and read the latest ACTUAL_END_DATE. A formal action is one ACTIVITY_ID in NPDES_FORMAL_ENFORCEMENT_ACTIONS, dated by SETTLEMENT_ENTERED_DATE. {D('inspections')} {D('formal_actions')}",
      f"- A sanitary survey: take the system's rows in SDWA_SITE_VISITS with VISIT_REASON_CODE SNSV and read the latest VISIT_DATE. {D('site_visits')} {D('codes')}",
      f"- EPA's backlog figures are one table row each in EPA's three reports. {D('backlog_state')} {D('backlog_epa')} {D('backlog_tribal')}",
      '', '## Each finding and its records', '']
for k in ORDER:
    f = fx[FID[k]]
    pk.append(f"- {TITLE[k]}: {f['count']} {f['count_unit']}; {len(f['record_ids'])} records. {F(k)}")

# explorer pieces: one spine, EPA's Facility Registry ID on each individual permit's facility row ---------------------
REG_UNIT = f'individual NPDES permits (current version) with permit numbers beginning {STATE}'


def registry_links(r):
    if r['stream'] != ST_P or not r['fields']['Facility Row: FACILITY_UIN']:
        return []
    return [('epa_frs_registry_id', r['fields']['Facility Row: FACILITY_UIN'], r['entity_id'], r['fields']['Facility Row: FACILITY_NAME'], 'official_id', None)]


parts = sp.slice_parts(NAME, len(IND), REG_UNIT, b.records, b.findings, b.quotes, list(b.entities.values()), owner_streams=set(),
                       extra_spines=[{'spine_id': 'epa_registry', 'links': registry_links}],
                       populations={'epa_registry': {'population_total': len(IND), 'population_unit': REG_UNIT}},
                       domain='environment_water', jurisdiction=STATE,
                       extra_index={'as_of': {'permits': AS_OF, 'drinking_water': ST['quarter']},
                                    'ownership_note': 'This lane has no ownership spine: EPA\'s permit and water system files carry no owner ID. The ownership entry is empty by design.',
                                    'spine_note': "epa_registry joins on EPA's Facility Registry Service ID (FACILITY_UIN) from each individual permit's facility row. Water systems are not on a spine in this version: "
                                                  "EPA's water system search gives them the same kind of ID, and that join is left for a later version. Their records are in data/records.json.",
                                    'separate_subjects': 'Permits and water systems have different as-of dates and are never added together.'})

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': f'{STATE}_EPA_WATER_KEY_v0.7.json',
    'finding_ids': FID, 'gap_ids': G,
    'as_of': {'permits': AS_OF, 'drinking_water': ST['quarter'], 'federal_cases': CASES_AS_OF, 'note': 'The two subjects have different as-of dates. No figure combines them.'},
    'decided': ["Alexander, 2026-12-21 10:06 UTC (decision card): the first EPA set leads with water: discharge permits and drinking water.",
                "Alexander, 2026-12-21 08:59 UTC: only the Recognition cards wait for tribal council approval; the rest of the tribal material stays in public view.",
                "Alexander, 2026-12-21 09:13 UTC: names an official record prints for system-side people and bodies are not hidden.",
                "Alexander, 2026-12-21 11:49 UTC (decision card): the Region 10 water systems that carry Unaddressed violations are named, the same as state systems.",
                "Alexander, 2026-12-22 12:19 UTC (decision card): the sentence about formal action is corrected and the federal orders at the named systems are shown.",
                "Alexander, 2026-12-22 18:05 UTC (decision card): inspections, enforcement and water system surveys are added, Washington first; inspectors' free-text comments stay out.",
                'Alexander, 2026-12-31 01:17 UTC (voice): "I said system side names only."',
                "Alexander, 2027-01-02 09:28 UTC (decision card): the water packets also leave out every name the Explorer withholds.",
                "The project's coordinator, 2026-12-22 13:02 UTC, on this lane's recommendation (Alexander's to change): the EPA-run systems EPA's file does not list as serving the state are shown in their own labeled group."],
    'visibility_rule': "public by default; admin only where an item rests on a single piece of evidence (Alexander, 2026-12-19 09:21 UTC). Every finding here rests on more than one official record, so both editions print the same pages. "
                       "Permits and water systems EPA marks as tribal are listed like every other.",
    'privacy': {'contact_fields_never_read': NEVER_READ, 'contact_names': "ORG_NAME and ADMIN_NAME are carried as EPA's file prints them (the names rule), except at a system on the list of system names left out; lane choice on the rest, Alexander's to change"},
    'law_caution': {'F08': R10_LAW_CAUTION, 'F09': R10_LAW_CAUTION},
    'issuer_codes': {'state': SI, 'epa': EI}, 'epa_region': REGION, 'quarter_months': ST['quarter_months'], 'quarter_end': ST['quarter_end'],
    'issuer_code_reading': {'note': "EPA's dictionary gives ST6 as State and EP6 as U.S. EPA; the ISSUING_AGENCY column of the same rows is printed beside it", 'issuing_agency_values': ISSUER_WORDS},
    'owner_type_wording': {'N': {'download_summary': 'Native American', 'code_file': OWNER['N']}},
    'extract': {'sources': manifest_in['sources'], 'script': 'docs/keys/epa-water/extract_state_inputs_v1.py'},
    'beyond_key': ["40 CFR 122.21(d)(1) (the POTW sentence) is quoted beside the key's 122.21(d) quotes",
                   "EPA's definitions of EXPIRATION_DATE, FACILITY_UIN, PRIMACY_TYPE and POPULATION_SERVED_COUNT, and EPA's sentence that states may define backlog their own way, are quoted",
                   "EPA's tribal individual permit backlog report line is printed as EPA prints it",
                   "report 03 names the linked action of type 'Federal Public Notification received from PWS' beside gap G03, whose key wording says whether notice was given is not in the record",
                   "report 01 lists the permits whose facility row gives another state, by number"],
}, extra_files=parts)
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (EPA water lane)'
meta['pdftotext'] = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0]
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
