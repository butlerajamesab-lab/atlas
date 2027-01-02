#!/usr/bin/env python3
"""Sealed bundle of the EPA water lane for one of 57 places (export format 0.1-DRAFT), built with the shared bundle core.

Subjects: individual discharge permits, with the visits and formal enforcement actions under them (EPA's ICIS-NPDES file), public drinking
water systems and their complete sanitary surveys (EPA's SDWIS file), and federal drinking water orders at the systems with an Unaddressed
health-based violation (EPA's case file). Different dates, never added together.

Key: docs/keys/epa-water/every-state/US_EPA_WATER_KEY_v0.7.json; its counts were committed before this builder used them. This builder shares no
code with the key's counts and does not read the key. It reads the per-place cuts made by extract_us_inputs_v1.py.
Washington has a richer packet of its own (build_epa_water_bundle.py); this builder runs on WA too, as a cross-check only.

What differs from place to place is read from EPA's files, never typed in: who issued a permit, who runs the drinking water program,
which systems EPA runs itself, whether the place is in EPA's backlog reports. A contact's e-mail, phone, fax and street address are not in the cuts, and an e-mail address
inside EPA's summary of an order is left out and marked.
The script never reads the clock.

Usage: python3 -I build_epa_water_place.py <PLACE> <cuts dir> <pinned documents dir> <export-format tools dir> <out_dir>
Needs poppler (pdftotext) on PATH.
"""
import collections, csv, datetime, decimal, hashlib, html, json, os, re, subprocess, sys

PLACE, CUTS, PIN, TOOLS, OUT = sys.argv[1].upper(), *sys.argv[2:6]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402
import slice_parts as sp  # noqa: E402

csv.field_size_limit(1 << 30)
VERSION = '0.3.0'
AS_OF, QUARTER, QW, CASES, SEARCHED, REPORTED, READ = '2026-12-20', '2026Q3', 'the third quarter of fiscal 2026 (April to June 2026)', '2026-12-19', '2026-10-23', '2025-10-01', '2026-12-22'
as_of = datetime.date.fromisoformat(AS_OF)
QEND = datetime.date(2026, 6, 30)            # the last day of EPA's fiscal quarter: survey windows run back from here
PROGRAM_BEGAN = datetime.date(1972, 10, 18)   # the day the permit program became law: an earlier visit date is not usable
man_in = json.load(open(os.path.join(CUTS, PLACE, 'EXTRACT_MANIFEST.json')))
WHERE = man_in['name']
THE = {'DC': 'the District of Columbia', 'MP': 'the Northern Mariana Islands', 'VI': 'the Virgin Islands', 'NN': 'the Navajo Nation'}.get(PLACE, WHERE)
NAME = f'{PLACE.lower()}-epa-water-2026-12-v3'
b = bc.Bundle(NAME, os.path.abspath(__file__), 'epa.water_place_bundle', VERSION,
              {'state': PLACE, 'domain': 'environment_water',
               'what': f"Individual discharge permits with permit numbers beginning {PLACE}, and the visits and formal enforcement actions under them; public drinking water systems whose primacy code in EPA's file is {PLACE}; and, each shown apart, the water systems EPA runs itself that its "
                       f"file lists as serving {THE} or that are tied to it another way; with complete sanitary surveys. All as EPA's own bulk files record them",
               'as_of': {'permits': AS_OF, 'drinking_water': QUARTER, 'federal_cases': CASES}})
S = bc.S

# documents ------------------------------------------------------------------
ECHO = 'U.S. Environmental Protection Agency, Enforcement and Compliance History Online (ECHO)'
OW = 'U.S. Environmental Protection Agency, Office of Water'
ZIP = lambda n: f'https://echo.epa.gov/files/echodownloads/{n}.zip'
SETS = {'NPDES_': (ZIP('npdes_downloads'), f'ICIS-NPDES download, dated {AS_OF}'), 'SDWA_SI': (ZIP('SDWA_latest_downloads'), f'SDWIS download for {QUARTER}'),
        'ICIS_P': (ZIP('npdes_downloads'), f'ICIS-NPDES download, dated {AS_OF}'), 'ICIS_F': (ZIP('npdes_downloads'), f'ICIS-NPDES download, dated {AS_OF}'),
        'SDWA_S': (ZIP('SDWA_system_search_download'), f'SDWA water system search download, dated {SEARCHED}'), 'CASE_': (ZIP('case_downloads'), f'ICIS federal enforcement and compliance download, dated {CASES}'),
        'SDWA_': (ZIP('SDWA_latest_downloads'), f'SDWIS download for {QUARTER}')}
CUT_FILES = {'permits': 'ICIS_PERMITS', 'facilities': 'ICIS_FACILITIES', 'systems': 'SDWA_PUB_WATER_SYSTEMS', 'geo': 'SDWA_GEOGRAPHIC_AREAS', 'violations': 'SDWA_VIOLATIONS_ENFORCEMENT', 'pn': 'SDWA_PN_VIOLATION_ASSOC',
             'search_ids': 'SDWA_SYSTEM_SEARCH', 'case_facilities': 'CASE_FACILITIES', 'cases': 'CASE_ENFORCEMENTS', 'case_types': 'CASE_ENFORCEMENT_TYPE', 'case_milestones': 'CASE_MILESTONES',
             'inspections': 'NPDES_INSPECTIONS', 'formal_actions': 'NPDES_FORMAL_ENFORCEMENT_ACTIONS', 'surveys': 'SDWA_SITE_VISITS'}
for key, base in CUT_FILES.items():
    fn = f'{base}_{PLACE}.csv'; m = man_in['files'][fn]
    url, rel = next(v for k, v in SETS.items() if base.startswith(k))
    b.doc(key, os.path.join(CUTS, PLACE, fn), f"{m['from']}, the rows this packet uses ({m['rows_kept']:,} of {m['rows_read']:,}): {m['rule']}; nothing changed inside a field", ECHO, url, rel, READ, expect_sha=m['sha256'])
b.doc('extract', os.path.join(CUTS, PLACE, 'EXTRACT_MANIFEST.json'), "Record of the cut: each EPA file's sha256, the rule for choosing rows, rows read and rows kept", 'Luminari (EPA water lane)',
      'scripts/lanes/epa-water-us-2026-12/extract_us_inputs_v1.py in the Atlas repository', f'cut made {READ}', READ)
GOV = 'U.S. Government Publishing Office (govinfo)'
CFR = 'eCFR (Office of the Federal Register and GPO)'
SHARED = [
    ('codes', CUTS, 'shared/SDWA_REF_CODE_VALUES.csv', '3dc9c4bc8488c304607e7d128ca55b0039378ca0b50b55dc157ffbb3776ba5dc', "SDWA_REF_CODE_VALUES.csv (EPA's code list, whole file)", ECHO, ZIP('SDWA_latest_downloads'), f'SDWIS download for {QUARTER}'),
    ('ansi', CUTS, 'shared/SDWA_REF_ANSI_AREAS.csv', '6701c7c0403093f5fee4effb024ff4b70e7c4eadef66624c56b4e592b8a128dc', "SDWA_REF_ANSI_AREAS.csv (EPA's list of area codes, whole file)", ECHO, ZIP('SDWA_latest_downloads'), f'SDWIS download for {QUARTER}'),
    ('dict_npdes', PIN, 'dict/icis-npdes-download-summary.html', 'aaa56e941c52b208c41507547de6d4e30122565384d83c7edfaeb9bf02211e55', "EPA's ICIS-NPDES download summary and data element dictionary", ECHO, 'https://echo.epa.gov/tools/data-downloads/icis-npdes-download-summary', 'page as read 2026-12-21'),
    ('dict_sdwa', PIN, 'dict/sdwa-download-summary.html', 'a992a1bc01190d21797a580ac8c7edc1e9c8aa6447a759ac7b3c17c1ebeb6abd', "EPA's SDWA download summary and data element dictionary", ECHO, 'https://echo.epa.gov/tools/data-downloads/sdwis-download-summary', 'page as read 2026-12-21'),
    ('cfr_122_46', PIN, 'law/t40-122.46-2026-12-17.xml', 'd8a51bdc4b2c29c9371f1aa1411d2eb59f12edcabff63047f23be68ca99b2272', '40 CFR 122.46 (duration of permits)', CFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-17/title-40.xml?section=122.46', 'eCFR point in time 2026-12-17'),
    ('cfr_122_6', PIN, 'law/t40-122.6-2026-12-17.xml', 'b2fb0b599618179580acc40ca233aa538a7abad8544e7814e72c4242e376f86c', '40 CFR 122.6 (continuation of expiring permits)', CFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-17/title-40.xml?section=122.6', 'eCFR point in time 2026-12-17'),
    ('cfr_123_26', PIN, 'law/t40-123.26-2026-12-17.xml', '806d3478646d89de91669c3d6d3f1d1494b0b40bebcb4f2bb90bd25cb71a98d4', '40 CFR 123.26 (requirements for compliance evaluation programs)', CFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-17/title-40.xml?section=123.26', 'eCFR point in time 2026-12-17'),
    ('cfr_142_16', PIN, 'law/t40-142.16-2026-12-17.xml', '29e83572c1ed69342c08a4fe545f6d3a57f3749adab1daa7b4d128f2301d6465', '40 CFR 142.16 (special primacy requirements)', CFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-17/title-40.xml?section=142.16', 'eCFR point in time 2026-12-17'),
    ('strategy', PIN, 'ref/epa-cwa-npdes-compliance-monitoring-strategy.pdf', '861fb59a16f35791929f9bedae8a581e76dcdfbf603d73dd91386a208c257737', "EPA's Clean Water Act NPDES Compliance Monitoring Strategy (issued 2014)", 'U.S. Environmental Protection Agency, Office of Enforcement and Compliance Assurance', 'https://www.epa.gov/sites/default/files/2013-09/documents/npdescms.pdf', 'document as read 2026-12-22'),
    ('known_problems', PIN, 'ref/echo-known-data-problems.html', '48554964997cc4f27f3e8a9d7ab019ad0395eedf164c64e7f2e0d48737f773e8', "EPA's Known Data Problems page", ECHO, 'https://echo.epa.gov/resources/echo-data/known-data-problems', 'page as read 2026-12-22'),
    ('usc_1342', PIN, 'law/usc-33-1342.htm', '80f485f8b65b15811a42e4b18a98d53067c1dbe16e5ce85dddc36156b4506453', '33 U.S.C. 1342 (National pollutant discharge elimination system)', GOV, 'https://www.govinfo.gov/content/pkg/USCODE-2024-title33/html/USCODE-2024-title33-chap26-subchapIV-sec1342.htm', 'United States Code, 2024 edition'),
    ('usc_300g3', PIN, 'law/usc-42-300g-3.htm', '918b463ec005640b4d043c64a6e872ea29a01e063316b9bcb1dd2f2a60231890', '42 U.S.C. 300g-3 (Enforcement of drinking water regulations)', GOV, 'https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap6A-subchapXII-partB-sec300g-3.htm', 'United States Code, 2024 edition'),
    ('report_state', PIN, 'ref/npdes-state-individual-permit-backlog_0.pdf', '6c0fab638055147ca058ce6350a23cc96c8f88eeecb3d6243a821ee53c1b17d0', 'FY 2025 End of Year NPDES State-Issued Existing Individual Permit Backlog', OW, 'https://www.epa.gov/system/files/documents/2024-12/npdes-state-individual-permit-backlog_0.pdf', f'based on ICIS-NPDES data as of {REPORTED}'),
    ('report_epa', PIN, 'ref/npdes-epa-existing-individual-permit-backlog.pdf', '1a8c9be203b07133f89e92ede8fcf9de450c82f62737d70f381df08f73ef833f', 'FY 2025 End of Year NPDES EPA-Issued Existing Individual Permit Backlog', OW, 'https://www.epa.gov/system/files/documents/2024-12/npdes-epa-existing-individual-permit-backlog.pdf', f'based on ICIS-NPDES data as of {REPORTED}'),
    ('status_page', PIN, 'ref/permit-status-reports.html', '3b55c79066a4ead3e1e56456fd6547f83c9beb741d221fe90ba899de96bdff82', "EPA's NPDES Permit Status Reports page (states EPA's backlog rule)", OW, 'https://www.epa.gov/npdes/npdes-permit-status-reports', 'page as read 2026-12-21'),
    ('authority', PIN, 'us/npdes-authority.html', '9142b2efe015f041144c7667584052894ecfe4934dcf239f0e84b2c5c7b2c3bc', "EPA's NPDES State Program Authority page (which places have an authorized permit program)", OW, 'https://www.epa.gov/npdes/npdes-state-program-authority', f'page as read {READ}'),
    ('faqs', PIN, 'us/sdwa-faqs.html', 'a691b246452106409706ed5a93655304ae9c595dc2b42c64c62a87016cc2ec05', 'ECHO SDWA FAQs (where EPA has primacy)', ECHO, 'https://echo.epa.gov/help/sdwa-faqs', f'page as read {READ}'),
]
for k, d_, p, h, typ, party, url, rel in SHARED:
    b.doc(k, os.path.join(d_, p), typ, party, url, rel, READ, expect_sha=h)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'


# text and quotes -------------------------------------------------------------------
def page_text(path):
    t = open(path, encoding='utf-8', errors='replace').read()
    return bc.norm(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<script.*?</script>|<style.*?</style>', ' ', t))))


TXT = {}
for k in ('dict_npdes', 'dict_sdwa', 'cfr_122_46', 'cfr_122_6', 'usc_1342', 'usc_300g3', 'status_page', 'authority', 'faqs', 'cfr_123_26', 'cfr_142_16', 'known_problems'):
    TXT[k] = page_text(b.doc_paths[k])
for k in ('report_state', 'report_epa', 'strategy'):
    TXT[k] = bc.norm(subprocess.run(['pdftotext', '-layout', b.doc_paths[k], '-'], check=True, capture_output=True, text=True).stdout)
FOUND = "the quote is found word for word in the source's text (tags, scripts and styles removed, entities unescaped, whitespace collapsed; PDFs read with pdftotext -layout)"
PLAIN = str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'})


def printed(dk, typed):
    """The source's own characters for a sentence typed here with plain quote marks."""
    i = TXT[dk].translate(PLAIN).find(typed)
    if i < 0:
        raise bc.BuildError(f'quote not found in {dk}: {typed[:60]}')
    return TXT[dk][i:i + len(typed)]


LAW = {   # name: (cite, document, sentence, edition words)
    'term': ('33 U.S.C. 1342(b)(1)(B)', 'usc_1342', 'are for fixed terms not exceeding five years', 'United States Code, 2024 edition'),
    'five': ('40 CFR 122.46(a)', 'cfr_122_46', 'NPDES permits shall be effective for a fixed term not to exceed 5 years.', 'eCFR as of 2026-12-17'),
    'epa_continues': ('40 CFR 122.6(a)', 'cfr_122_6', 'the conditions of an expired permit continue in force under 5 U.S.C. 558(c) until the effective date of a new permit', 'eCFR as of 2026-12-17'),
    'state_continues': ('40 CFR 122.6(d)', 'cfr_122_6', 'States authorized to administer the NPDES program may continue either EPA or State-issued permits until the effective date of the new permits, if State law allows.', 'eCFR as of 2026-12-17'),
    'state_acts': ('42 U.S.C. 300g-3(a)(1)', 'usc_300g3', 'the State has not commenced appropriate enforcement action, the Administrator shall issue an order under subsection (g)', 'United States Code, 2024 edition'),
    'no_state': ('42 U.S.C. 300g-3(a)(2)', 'usc_300g3', 'with respect to a period in which a State does not have primary enforcement responsibility for public water systems', 'United States Code, 2024 edition'),
    'yearly visits': ('40 CFR 123.26(e)(5)', 'cfr_123_26', 'State NPDES compliance evaluation programs shall have procedures and ability for:', 'eCFR as of 2026-12-17'),
    'yearly visits, majors': ('40 CFR 123.26(e)(5)', 'cfr_123_26', 'Inspecting the facilities of all major dischargers at least annually.', 'eCFR as of 2026-12-17'),
    'surveys': ('40 CFR 142.16(o)(2)(i)', 'cfr_142_16', 'no less frequently than every three years for community water systems, except as provided in paragraph (o)(2)(iii) of this section, and every five years for non-community water systems.', 'eCFR as of 2026-12-17'),
    'surveys, five years allowed': ('40 CFR 142.16(o)(2)(iii)', 'cfr_142_16', 'The State may conduct sanitary surveys once every five years for community water systems if the system either provides at least 4-log treatment of viruses', 'eCFR as of 2026-12-17'),
    'surveys, surface water': ('40 CFR 142.16(b)(3)(i)', 'cfr_142_16', 'no less frequently than every three years for community systems and no less frequently than every five years for noncommunity systems.', 'eCFR as of 2026-12-17'),
    'surveys, outstanding performance': ('40 CFR 142.16(b)(3)(ii)', 'cfr_142_16', 'For community systems determined by the State to have outstanding performance based on prior sanitary surveys, subsequent sanitary surveys may be conducted no less than every five years.', 'eCFR as of 2026-12-17')}
WORDS = {   # EPA's own words: name: (document, place, sentence, the page in words)
    'permit status': ('dict_npdes', 'data element PERMIT_STATUS_CODE', 'Effective (EFF), Administratively Continued (ADC), Expired (EXP), Not Needed (NON), Pending (PND), Retired (RET), or Terminated (TRM)', "EPA's ICIS-NPDES download summary"),
    'active facilities': ('dict_npdes', 'data element PERMIT_STATUS_CODE, on active facilities', 'Active facilities are those currently in operation (indicated by any status code except NON, PND, RET, or TRM).', "EPA's ICIS-NPDES download summary"),
    'end date': ('dict_npdes', 'data element EXPIRATION_DATE', 'The date the permit expired or is scheduled to expire (MM/DD/YYYY).', "EPA's ICIS-NPDES download summary"),
    'backlog': ('status_page', "paragraph on EPA's backlog reports", 'EPA considers existing permits (both individual and general) backlogged if the permit is in need of reissuance but the permitting authority does not reissue the permit by or before 180 days after the expiration date.', "EPA's NPDES Permit Status Reports page"),
    'backlog, own definitions': ('status_page', "paragraph on EPA's backlog reports, next sentence", 'EPA recognizes that state permitting authorities may have their own definitions of backlog.', "EPA's NPDES Permit Status Reports page"),
    'EPA permits': ('authority', 'opening paragraph', 'In some cases, EPA may issue permits within a state that has received authorization.', "EPA's NPDES State Program Authority page"),
    'EPA primacy': ('faqs', 'answer on enforcement actions', 'EPA has primacy in Wyoming, the District of Columbia, and in Indian country, except for the Navajo Nation.', "EPA's ECHO SDWA FAQs"),
    'Unaddressed': ('dict_sdwa', 'data element VIOLATION_STATUS, Unaddressed', 'The violation is not Resolved or Archived, and has not been addressed by formal enforcement.', "EPA's SDWA download summary"),
    'Addressed': ('dict_sdwa', 'data element VIOLATION_STATUS, Addressed', 'The violation is not Resolved or Archived, and is addressed by one or more formal enforcement actions', "EPA's SDWA download summary"),
    'Archived': ('dict_sdwa', 'data element VIOLATION_STATUS, Archived', 'The violation is not Resolved, but is more than five years past its noncompliance period end date.', "EPA's SDWA download summary"),
    'state served': ('dict_sdwa', 'data element STATE_SERVED', 'State that the facility is serving.', "EPA's SDWA download summary"),
    'Indian country caveat': ('dict_sdwa', 'data quality caveat beside TRIBAL_CODE', 'EPA makes no claims regarding the accuracy or precision of data concerning Indian country locations or tribal boundaries on the ECHO website.', "EPA's SDWA download summary"),
    'population': ('dict_sdwa', 'data element POPULATION_SERVED_COUNT', 'Estimated average daily population served by a system.', "EPA's SDWA download summary"),
    'quarter': ('dict_sdwa', 'data element SUBMISSIONYEARQUARTER', 'Fiscal year and quarter of the quarterly snapshot of SDWIS.', "EPA's SDWA download summary"),
    'visit date': ('dict_npdes', 'data element ACTUAL_END_DATE', 'Identifies the calendar date of the listed inspection (MM/DD/YYYY).', "EPA's ICIS-NPDES download summary"),
    'action date': ('dict_npdes', 'data element SETTLEMENT_ENTERED_DATE', 'The date of the enforcement action (MM/DD/YYYY).', "EPA's ICIS-NPDES download summary"),
    'major facility': ('dict_npdes', 'data element MAJOR_MINOR_STATUS_FLAG', 'A 1-character code that designates the facility as a major discharger (M), non-major discharger (N)', "EPA's ICIS-NPDES download summary"),
    'issuer code': ('dict_npdes', 'data element AGENCY_TYPE_CODE', 'A three character code indicating the type of organization issuing or granting a permit.', "EPA's ICIS-NPDES download summary"),
    'inspection goal': ('strategy', 'goal for major permittees', 'goal for state and regional inspection of major permittees is a minimum frequency of at least one comprehensive inspection every two years.', "EPA's 2014 Compliance Monitoring Strategy"),
    'inspection goal, three years': ('strategy', 'alternative for major facilities in compliance', 'inspection frequency to one comprehensive inspection every three years for NPDES major facilities that are in compliance', "EPA's 2014 Compliance Monitoring Strategy"),
    'penalty data': ('known_problems', 'Clean Water Act, Penalty Data', 'it was not a requirement that penalty data be reported to the national system.', "EPA's Known Data Problems page"),
    'drinking water data': ('known_problems', 'Safe Drinking Water Act, General', 'EPA is aware of inaccuracies and underreporting of some data in this system.', "EPA's Known Data Problems page")}
# EPA's own notes on a place's permit data, where the note bears on the counts here; and places whose note is about something else
DATA_NOTES = {
    'AZ': ['there may be data quality errors between November 2012 and July 2015.'],
    'IA': ['continues to work with EPA to address issues with the transfer of data from the state system to ICIS-NPDES.'],
    'IN': ["IDEM is steadily terminating the old individual NPDES permit records in EPA's national NPDES data system as they convert to coverage under the December 2021 NPDES general permit.",
           'The approximately 1500 active individual permits will be required to re-apply under the new master general permit'],
    'MI': ['Discrepancies can occur in data flow to ECHO when permits are superseded by different permit types, when violations are addressed through State compliance and enforcement actions, and with duplicate schedules of compliance.'],
    'MN': ["Until the MPCA's ICIS-NPDES data flow is fully implemented, the information presented through the dashboard will not be complete, current and/or accurate."],
    'NJ': ['for major facilities, the database only contains State-populated NPDES information (e.g., permit, DMR, State-issued formal enforcement action and inspections) dating back to January 1, 2011.',
           'State-issued formal and informal enforcement action and inspection data, as well as compliance schedule data, subsequent to March 2018.'],
    'OH': ['continues to work with EPA to address issues with the transfer of data from the state system to ICIS-NPDES.'],
    'OR': ['ICIS-NPDES (national program system) data for Oregon is accurate according to state databases, with the exception of actual inspection dates for stormwater permits.'],
    'VT': ['Some errors may be seen due to communication problems between the state data system and ICIS-NPDES.'],
    'WA': ['The Washington State Department of Ecology has a separate State database to collect the data that flows to EPA.', 'Users should verify data both via the PARIS permit database'],
    'WV': ["has identified issues in data flowing from its data system to the EPA's NPDES data system, ICIS", "Until this work is completed, West Virginia's state database remains the most reliable source of accurate information."],
    'WY': ['Wyoming is experiencing issues affecting the upload of data to the national program system ICIS.']}
OTHER_NOTES = {'CA': 'sewer spills and discharge monitoring reports', 'DE': 'pH limits', 'GA': 'industrial stormwater facilities', 'KY': 'general permits', 'NC': 'units of measurement in monitoring data', 'NE': 'discharge monitoring reports',
               'PA': 'discharge monitoring reports', 'VA': 'pH limits', 'WI': 'discharge monitoring reports'}
PLACE_NOTES = []
for i_, x_ in enumerate(DATA_NOTES.get(PLACE, ()), 1):
    PLACE_NOTES.append(f"EPA's note on {THE}, {i_}"); WORDS[PLACE_NOTES[-1]] = ('known_problems', f'Clean Water Act, entry for {WHERE}', x_, "EPA's Known Data Problems page")
_law, _words = {}, {}


def QL(name):
    """Citation of a law sentence; it enters the bundle the first time a page or a finding uses it."""
    cite, dk, typed, _ = LAW[name]
    if name not in _law:
        _law[name] = b.law_row(cite, dk, f'section {cite.split()[-1]}', printed(dk, typed), TXT[dk], READ, FOUND)
    return f'[Q:{S(_law[name])}]'


def QW_(name):
    dk, place, typed, _ = WORDS[name]
    if name not in _words:
        _words[name] = b.quote(dk, place, printed(dk, typed), 'definition_text', TXT[dk], FOUND)
    return f'[Q:{S(_words[name])}]'


# reading -----------------------------------------------------------------------------
def rows(key):
    with open(b.doc_paths[key], newline='', encoding='utf-8', errors='replace') as fh:
        yield from csv.DictReader(fh)


def day(s):
    m, d_, y = s.split('/')
    return datetime.date(int(y), int(m), int(d_))


iso = lambda s: day(s).isoformat() if s else ''
tally = lambda it: dict(sorted(collections.Counter(it).items()))
prints = lambda items: hashlib.sha256('\n'.join(sorted(items)).encode()).hexdigest()       # one fingerprint for a list of IDs
yes = lambda v: 'yes' if v else 'no'
n = lambda x: f'{x:,}'
pl = lambda k, one, many=None: f"{k:,} {one if k == 1 else (many or one + 's')}"
is_are, has_have = (lambda k: 'is' if k == 1 else 'are'), (lambda k: 'has' if k == 1 else 'have')
carry = lambda k: 'carries' if k == 1 else 'carry'
cell = lambda s: bc.norm(s).replace('|', '/')
CODES = collections.defaultdict(dict)
for r in rows('codes'):
    CODES[r['VALUE_TYPE']][r['VALUE_CODE']] = r['VALUE_DESCRIPTION']

NAME_OUT = '[name left out]'

# who runs what, from EPA's own pages and files ------------------------------------------------------
html_page = open(b.doc_paths['authority'], encoding='utf-8', errors='replace').read()
authorized = None
for tr in re.split(r'<tr\b', html_page)[1:]:
    cells = [bc.norm(html.unescape(re.sub(r'<[^>]+>', ' ', c))) for c in re.findall(r'(?s)<t[hd]\b[^>]*>(.*?)</t[hd]>', tr)]
    if cells and re.sub(r'\s*\d$', '', cells[0]) == WHERE and len(cells) == 6:
        authorized = bool(cells[1])
if authorized is None and PLACE != 'NN':
    raise bc.BuildError("EPA's program authority table has no row for " + WHERE)
SYS = {r['PWSID']: r for r in rows('systems')}
OWN = sorted(p for p, r in SYS.items() if r['PRIMACY_AGENCY_CODE'] == PLACE)
kinds = {SYS[p]['PRIMACY_TYPE'] for p in OWN}
if len(kinds) != 1 or {r['SUBMISSIONYEARQUARTER'] for r in SYS.values()} != {QUARTER}:
    raise bc.BuildError('the primacy type or the quarter is not one value')
kind = kinds.pop()
REGION = str(int(collections.Counter(SYS[p]['EPA_REGION'] for p in OWN).most_common(1)[0][0]))
EPA_RUNS = PLACE in ('WY', 'DC')          # EPA's own sentence, quoted wherever this is used
PROGRAM = f'EPA Region {REGION}' if EPA_RUNS else {'State': f"{THE}'s drinking water program", 'Territory': f"{THE}'s drinking water program", 'Tribal': "the Navajo Nation's drinking water program"}[kind]
if EPA_RUNS != (WHERE in WORDS['EPA primacy'][2] and PLACE != 'NN'):
    raise bc.BuildError("EPA's sentence on where it has primacy does not say what this packet would")

# A water system whose name may be a private person's is listed by its number: its name, organization and contact are left out, and so are the names on a federal order at it.
SYS_LIST, SYS_LIST_SHA = os.path.join(PIN, 'us/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv'), '455262f3810a6628900bf7dd76df9921cb9d9d5a8821c55d68856783fef0d9b3'
if hashlib.sha256(open(SYS_LIST, 'rb').read()).hexdigest() != SYS_LIST_SHA:
    raise bc.BuildError('not the pinned list of water system names left out')
LEFT_S = {r['system']: r for r in csv.DictReader(open(SYS_LIST, encoding='utf-8'), delimiter='\t')}
for p in set(LEFT_S) & set(SYS):
    for c, flag in (('PWS_NAME', 'system_name_left_out'), ('ORG_NAME', 'organization_left_out'), ('ADMIN_NAME', 'contact_left_out')):
        if LEFT_S[p][flag] == '1':
            SYS[p][c] = NAME_OUT

# discharge permits ------------------------------------------------------------------------------------
PER = {r['EXTERNAL_PERMIT_NMBR']: r for r in rows('permits')}
FAC = {r['NPDES_ID']: r for r in rows('facilities')}
# Only the system side is named. A private person's name, and a home address in the facility name, is left out here, before anything is counted or written, so no later step sees it.
LIST_FILE, LIST_SHA = os.path.join(PIN, 'us/US_EPA_WATER_annex_names_left_out_v0.7.tsv'), '06e7ff1e099c660ae328f2f632442969477702a17a1fd809a98e73e3651a307c'
if hashlib.sha256(open(LIST_FILE, 'rb').read()).hexdigest() != LIST_SHA:
    raise bc.BuildError('not the pinned list of names left out')
LEFT = {r['permit']: r for r in csv.DictReader(open(LIST_FILE, encoding='utf-8'), delimiter='\t') if r['permit'][:2] == PLACE}
if set(LEFT) - set(PER):
    raise bc.BuildError('a permit on the list of names left out is not in the permit file')
for p, r in LEFT.items():
    if r['holder_name_left_out'] == '1':
        PER[p]['PERMIT_NAME'] = NAME_OUT
    if r['facility_name_left_out'] == '1':
        FAC[p]['FACILITY_NAME'] = NAME_OUT
if any(r['VERSION_NMBR'] != '0' or r['PERMIT_TYPE_CODE'] != 'NPD' for r in PER.values()) or set(PER) != set(FAC) or len(PER) != man_in['files'][f'ICIS_PERMITS_{PLACE}.csv']['rows_kept']:
    raise bc.BuildError('the permit cut is not one current row and one facility row per individual permit')
st = lambda p: PER[p]['PERMIT_STATUS_CODE']
who = lambda p: PER[p]['AGENCY_TYPE_CODE']
major = lambda p: PER[p]['MAJOR_MINOR_STATUS_FLAG'] == 'M'
ends = lambda p: day(PER[p]['EXPIRATION_DATE'])
STATUS = {'EFF': 'Effective', 'ADC': 'Administratively Continued', 'EXP': 'Expired', 'NON': 'Not Needed', 'PND': 'Pending', 'RET': 'Retired', 'TRM': 'Terminated', 'DEN': 'Denied'}
BY = {c: sorted(p for p in PER if st(p) == c) for c in ('EFF', 'ADC', 'EXP')}
FORCE, KEPT = sorted(BY['EFF'] + BY['ADC']), sorted(BY['EFF'] + BY['ADC'] + BY['EXP'])
if any(not PER[p]['EXPIRATION_DATE'] or ends(p) >= as_of for p in BY['ADC'] + BY['EXP']):
    raise bc.BuildError('a permit marked Continued or Expired without a past end date')


def whole_years(p):
    e = ends(p)
    y = as_of.year - e.year
    return y - 1 if (e.month, e.day) > (as_of.month, as_of.day) else y


SPANS = [('under_1', 'under 1 year', 0, 0), ('1_to_2', '1 year', 1, 1), ('2_to_5', '2 to 4 years', 2, 4), ('5_to_10', '5 to 9 years', 5, 9), ('over_10', '10 years or more', 10, 9999)]
spans = lambda ps: {k: sum(lo <= whole_years(p) <= hi for p in ps) for k, _, lo, hi in SPANS}
five = lambda ps: [p for p in ps if whole_years(p) >= 5]
late = lambda ps: [p for p in ps if (as_of - ends(p)).days > 180]
first_two = lambda ps: [{'permit': p, 'end_date': ends(p).isoformat()} for p in sorted(ps, key=lambda p: (ends(p), p))[:2]]
by_who = lambda ps: tally(who(p) for p in ps)
PAST = sorted(BY['ADC'] + BY['EXP'])
STILL_EFF = [p for p in BY['EFF'] if PER[p]['EXPIRATION_DATE'] and ends(p) < as_of]
AWAY = [p for p in FORCE if FAC[p]['STATE_CODE'] != PLACE]
P = {'individual': len(PER), 'by_status': tally(st(p) for p in PER), 'in_force': len(FORCE), 'continued': len(BY['ADC']),
     'continued_share_pct': int(1000 * len(BY['ADC']) / len(FORCE) + 0.5) / 10 if FORCE else None,
     'continued_by_years_past_end_date': spans(BY['ADC']), 'five_years_or_more': len(five(BY['ADC'])), 'in_force_by_issuer_code': by_who(FORCE), 'continued_by_issuer_code': by_who(BY['ADC']),
     'continued_more_than_180_days_by_issuer_code': by_who(late(BY['ADC'])), 'continued_majors': sum(map(major, BY['ADC'])), 'continued_at_tribal_facility_type': sum(FAC[p]['FACILITY_TYPE_CODE'] == 'TRB' for p in BY['ADC']),
     'earliest_end_dates': first_two(BY['ADC']), 'effective_but_end_date_passed': STILL_EFF, 'in_force_with_facility_in_another_state': len(AWAY), 'continued_permit_numbers_sha256': prints(BY['ADC']),
     'marked_expired': {'permits': len(BY['EXP']), 'by_issuer_code': by_who(BY['EXP']), 'majors': sum(map(major, BY['EXP'])), 'by_years_past_end_date': spans(BY['EXP']), 'five_years_or_more': len(five(BY['EXP'])),
                        'earliest_end_dates': first_two(BY['EXP']), 'permit_numbers_sha256': prints(BY['EXP'])},
     'effective_continued_and_expired_by_issuer_code': by_who(KEPT), 'continued_or_expired_more_than_180_days_by_issuer_code': by_who(late(PAST)),
     'effective_continued_and_expired_by_number_series': tally(p[:4] for p in KEPT)}
X = P['marked_expired']
AGENCY_SAYS = collections.defaultdict(collections.Counter)
for p in KEPT:
    AGENCY_SAYS[who(p)][PER[p]['ISSUING_AGENCY'].strip() or '(blank)'] += 1
if set(AGENCY_SAYS) - {'ST6', 'EP6', 'CT6', 'SO6'}:
    raise bc.BuildError('an issuer code this builder does not know')
ISSUER = {'ST6': 'state-issued', 'EP6': 'EPA-issued', 'CT6': 'issued under code CT6', 'SO6': 'issued under code SO6'}
issuers = lambda d_: ', '.join(f'{n(k)} {ISSUER[c]}' for c, k in d_.items())


def duty_permits(ps):
    c = by_who(ps); out = []
    if 'ST6' in c:
        out.append(f"{THE}'s permitting authority for the {n(c['ST6'])} state-issued")
    if 'EP6' in c:
        out.append(f"EPA Region {REGION} for the {n(c['EP6'])} EPA-issued")
    for k in ('CT6', 'SO6'):
        if k in c:
            out.append(f"the bodies EPA's file names under issuer code {k} for {n(c[k])}")
    return '; '.join(out)


# records of permits
ID_P, REL_P = 'epa_npdes_permit_number', f'ICIS-NPDES download, dated {AS_OF}'
PC = ['EXTERNAL_PERMIT_NMBR', 'VERSION_NMBR', 'PERMIT_TYPE_CODE', 'PERMIT_NAME', 'PERMIT_STATUS_CODE', 'MAJOR_MINOR_STATUS_FLAG', 'AGENCY_TYPE_CODE', 'ISSUING_AGENCY', 'ORIGINAL_ISSUE_DATE', 'ISSUE_DATE', 'EFFECTIVE_DATE', 'EXPIRATION_DATE']
FC = ['NPDES_ID', 'FACILITY_UIN', 'FACILITY_TYPE_CODE', 'FACILITY_NAME', 'CITY', 'COUNTY_CODE', 'STATE_CODE']
ST_P, ST_F = 'epa_icis_npdes_individual_permit', 'epa_icis_npdes_permit_facility'
b.columns_kept[ST_P], b.columns_kept[ST_F] = {'ICIS_PERMITS.csv': PC}, {'ICIS_FACILITIES.csv': FC}
PREC, FREC = {}, {}
for p in KEPT:
    PREC[p] = b.record(ST_P, REL_P, 'npdes:' + p, ID_P, PER[p]['PERMIT_NAME'], {c: PER[p][c] for c in PC}, 'permits')
    FREC[p] = b.record(ST_F, REL_P, 'npdes:' + p, ID_P, PER[p]['PERMIT_NAME'], {c: FAC[p][c] for c in FC}, 'facilities')
IREC = {}
for c in P['effective_continued_and_expired_by_issuer_code'] or {}:
    f = {'AGENCY_TYPE_CODE': c, 'As Of': AS_OF, 'ISSUING_AGENCY Values On These Rows': dict(sorted(AGENCY_SAYS[c].items()))}
    for lab, ps in (('Effective (EFF)', BY['EFF']), ('Administratively Continued (ADC)', BY['ADC']), ('Expired (EXP)', BY['EXP']), ('Continued Or Expired, More Than 180 Days Past End Date', late(PAST))):
        f[lab] = str(by_who(ps).get(c, 0))
    IREC[c] = b.record('epa_icis_npdes_permit_counts_by_issuer', REL_P, f'npdes-issuer:{PLACE}:{c}', 'epa_npdes_issuer_code', f'{WHERE}, {ISSUER[c]} (issuer code {c})', f, 'permits')

# visits and formal enforcement actions under the permits ---------------------------------------------------------
back = lambda d_, years: d_.replace(year=d_.year - years)
VISIT_COLS = ['ACTUAL_END_DATE', 'COMP_MONITOR_TYPE_DESC', 'STATE_EPA_FLAG', 'ACTIVITY_ID']
ACTION_COLS = ['SETTLEMENT_ENTERED_DATE', 'ENF_TYPE_DESC', 'AGENCY', 'ENF_IDENTIFIER', 'ACTIVITY_ID', 'FED_PENALTY_ASSESSED_AMT', 'STATE_LOCAL_PENALTY_AMT']
VISITS, FORMAL = collections.defaultdict(list), collections.defaultdict(list)       # every row, by permit
for r in rows('inspections'):
    VISITS[r['NPDES_ID']].append(r)
for r in rows('formal_actions'):
    FORMAL[r['NPDES_ID']].append(r)
if not set(VISITS) | set(FORMAL) <= set(KEPT):
    raise bc.BuildError('a visit or an action at a permit this packet does not hold')


def usable(s):
    """A visit's date, or None where EPA's file gives none that can be used (blank, or before the permit program existed). Never corrected."""
    d_ = day(s) if s else None
    return d_ if d_ and d_ >= PROGRAM_BEGAN else None


USERS = lambda r: r['COMP_MONITOR_TYPE_DESC'].endswith('(IU)')      # a visit to an industrial user of a sewage plant, not to the permit holder
early = datetime.date.min
for v in VISITS.values():
    v.sort(key=lambda r: (usable(r['ACTUAL_END_DATE']) or early, r['ACTIVITY_ID'], r['COMP_MONITOR_TYPE_DESC']))
for v in FORMAL.values():
    v.sort(key=lambda r: (day(r['SETTLEMENT_ENTERED_DATE']) if r['SETTLEMENT_ENTERED_DATE'] else early, r['ACTIVITY_ID'], r['ENF_TYPE_DESC']))
OWNV = {p: [r for r in VISITS.get(p, ()) if not USERS(r)] for p in KEPT}
LASTV = {p: max((d_ for d_ in (usable(r['ACTUAL_END_DATE']) for r in OWNV[p]) if d_), default=None) for p in KEPT}
if max([d_ for d_ in LASTV.values() if d_] + [early]) > as_of or any(r['SETTLEMENT_ENTERED_DATE'] and day(r['SETTLEMENT_ENTERED_DATE']) > as_of for v in FORMAL.values() for r in v):
    raise bc.BuildError('a visit or an action dated after the file')
seen_in = lambda p, years: bool(LASTV[p]) and LASTV[p] >= back(as_of, years)
seen_since = lambda p: bool(LASTV[p]) and LASTV[p] > ends(p)
since = lambda p: [r for r in FORMAL.get(p, ()) if r['SETTLEMENT_ENTERED_DATE'] and day(r['SETTLEMENT_ENTERED_DATE']) > ends(p)]
visit_words = lambda p: LASTV[p].isoformat() if LASTV[p] else 'no usable date' if OWNV[p] else 'none recorded'
MAJ, MAJ_EXP = [p for p in FORCE if major(p)], [p for p in BY['EXP'] if major(p)]
if not MAJ:
    raise bc.BuildError('no major permit in force: the wording of F10 has no room for it')


def visit_counts(ps):
    return {'permits': len(ps), 'visited_in_last_year': sum(seen_in(p, 1) for p in ps), 'visited_in_last_2_years': sum(seen_in(p, 2) for p in ps), 'visited_in_last_5_years': sum(seen_in(p, 5) for p in ps),
            'no_visit_recorded': sum(not OWNV[p] for p in ps), 'only_visits_without_a_usable_date': sum(bool(OWNV[p]) and not LASTV[p] for p in ps)}


def past_counts(ps):
    unseen, acted = [p for p in ps if not seen_since(p)], [p for p in ps if since(p)]
    neither = [p for p in unseen if not since(p)]
    pairs = {(p, r['ACTIVITY_ID']) for p in acted for r in since(p)}
    return {'permits': len(ps), 'visited_since_end_date': len(ps) - len(unseen), 'not_visited_since_end_date': len(unseen), 'not_visited_and_under_one_year_past': sum(whole_years(p) == 0 for p in unseen), 'not_visited_and_five_years_or_more_past': len(five(unseen)),
            'visited_since_by_issuer_code': by_who([p for p in ps if seen_since(p)]), 'with_a_formal_action_since_end_date': len(acted), 'of_those_also_visited_since': sum(map(seen_since, acted)), 'with_neither': len(neither),
            'with_neither_but_an_action_without_a_date': sum(any(not r['SETTLEMENT_ENTERED_DATE'] for r in FORMAL.get(p, ())) for p in neither), 'formal_actions_since_end_date': len({a for _, a in pairs}), 'permit_and_action_pairs_since_end_date': len(pairs),
            'visited_since_permit_numbers_sha256': prints(p for p in ps if seen_since(p)), 'with_neither_permit_numbers_sha256': prints(neither)}


ONE_VISIT = {(p, r['ACTIVITY_ID']): r for p in FORCE for r in OWNV[p]}                       # distinct visits at the permits in force
ONE_VISIT = {a: r for (_, a), r in ONE_VISIT.items()}
ONE_ACTION, NAMED = {}, collections.defaultdict(set)
for p in FORCE:
    for r in FORMAL.get(p, ()):
        ONE_ACTION[r['ACTIVITY_ID']] = r; NAMED[r['ACTIVITY_ID']].add(r['ENF_TYPE_DESC'])
once = lambda col: float(sum((decimal.Decimal(r[col] or 0) for r in ONE_ACTION.values()), decimal.Decimal(0)))
V = {'distinct_visits': len(ONE_VISIT), 'distinct_visits_with_industrial_user_visits': len({r['ACTIVITY_ID'] for p in FORCE for r in VISITS.get(p, ())}), 'by_lead': tally(r['STATE_EPA_FLAG'] for r in ONE_VISIT.values()),
     'visits_without_a_usable_date': sum(not usable(r['ACTUAL_END_DATE']) for r in ONE_VISIT.values()), 'latest_visit': max((LASTV[p].isoformat() for p in FORCE if LASTV[p]), default=None),
     'permits_with_a_visit_recorded': sum(bool(OWNV[p]) for p in FORCE), 'majors': visit_counts(MAJ), 'majors_by_issuer_code': {c: visit_counts([p for p in MAJ if who(p) == c]) for c in P['in_force_by_issuer_code']},
     'not_majors': visit_counts([p for p in FORCE if not major(p)]), 'majors_marked_expired': visit_counts(MAJ_EXP),
     'majors_visited_in_last_year_if_industrial_user_visits_were_counted': sum(any((usable(r['ACTUAL_END_DATE']) or early) >= back(as_of, 1) for r in VISITS.get(p, ())) for p in MAJ)}
PASTV = {'continued': past_counts(BY['ADC']), 'marked_expired': past_counts(BY['EXP'])}
AF = {'distinct_actions': len(ONE_ACTION), 'permits_with_an_action': sum(p in FORMAL for p in FORCE), 'actions_without_a_date': sum(not r['SETTLEMENT_ENTERED_DATE'] for r in ONE_ACTION.values()),
      'permits_with_an_action_in_last_5_years': sum(any(r['SETTLEMENT_ENTERED_DATE'] and day(r['SETTLEMENT_ENTERED_DATE']) >= back(as_of, 5) for r in FORMAL.get(p, ())) for p in FORCE), 'by_agency': tally(r['AGENCY'] for r in ONE_ACTION.values()),
      'actions_naming_each_type': tally(t for v in NAMED.values() for t in v), 'actions_naming_more_than_one_type': sum(len(v) > 1 for v in NAMED.values()),
      'federal_penalties_each_action_once': once('FED_PENALTY_ASSESSED_AMT'), 'state_local_penalties_each_action_once': once('STATE_LOCAL_PENALTY_AMT')}
# visits and actions are two records per permit, because they come from two files and a record names one source
ST_W, ST_A = 'epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions'
b.columns_kept[ST_W] = {'NPDES_INSPECTIONS.csv': VISIT_COLS, 'added by the builder': ['Latest Visit', 'Rows For Visits To Industrial Users (Left Out Of Every Count)', 'Visit Recorded After The End Date'], 'which permits': 'every permit marked Effective, Continued or Expired',
                        'not carried (what a visit found)': ['ACTIVITY_OUTCOME_CODE', 'ACTIVITY_OUTCOME_DESC']}
b.columns_kept[ST_A] = {'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv': ACTION_COLS, 'added by the builder': ['Formal Action Recorded After The End Date'], 'which permits': 'every permit past its end date (Continued or Expired), and every Effective permit with at least one action'}
WREC, AREC = {}, {}
for p in KEPT:
    past = st(p) != 'EFF'
    f = {'NPDES_ID': p, 'As Of': AS_OF, 'Visits (' + ', '.join(VISIT_COLS) + ')': [[r[c] for c in VISIT_COLS] for r in VISITS.get(p, ())], 'Latest Visit': LASTV[p].isoformat() if LASTV[p] else "no usable date in EPA's file" if OWNV[p] else "none recorded in EPA's file",
         'Rows For Visits To Industrial Users (Left Out Of Every Count)': str(sum(map(USERS, VISITS.get(p, ()))))}
    if past:
        f['Visit Recorded After The End Date'] = yes(seen_since(p))
    WREC[p] = b.record(ST_W, REL_P, 'npdes:' + p, ID_P, PER[p]['PERMIT_NAME'], f, 'inspections')
    if past or p in FORMAL:
        g = {'NPDES_ID': p, 'As Of': AS_OF, 'Formal Enforcement Actions (' + ', '.join(ACTION_COLS) + ')': [[r[c] for c in ACTION_COLS] for r in FORMAL.get(p, ())]}
        if past:
            g['Formal Action Recorded After The End Date'] = yes(since(p))
        AREC[p] = b.record(ST_A, REL_P, 'npdes:' + p, ID_P, PER[p]['PERMIT_NAME'], g, 'formal_actions')

# EPA's own reports
if any('Based on ICIS-NPDES Data as of October 1, 2025' not in TXT[k] for k in ('report_state', 'report_epa')):
    raise bc.BuildError('an EPA backlog report is not the one dated October 1, 2025')
LINE, BREC = {}, {}
for dk, c in (('report_state', 'ST6'), ('report_epa', 'EP6')):
    m = re.findall(rf'(?<![\w.%]){REGION} {PLACE} ([\d,]+) ([\d,]+) ([\d.]+%)', TXT[dk])
    if len(m) > 1 or (not m and not re.search(rf'(?<![\w.%]){REGION} {PLACE} - -', TXT[dk])):
        if PLACE != 'NN' or len(m) > 1 or dk == 'report_epa':
            raise bc.BuildError(f'{dk} does not hold one line for {PLACE}')
    if m:
        line = f'{REGION} {PLACE} {" ".join(m[0])}'
        q = b.quote(dk, f'table row for EPA Region {REGION}, {PLACE}', line, 'published_figure', TXT[dk], FOUND)
        LINE[dk] = {'universe': int(m[0][0].replace(',', '')), 'backlogged': int(m[0][1].replace(',', '')), 'percent': m[0][2], 'q': q}
        BREC[dk] = b.record('epa_npdes_backlog_report_fy2025', f'FY 2025 end of year (ICIS-NPDES data as of {REPORTED})', f'npdes-issuer:{PLACE}:{c}', 'epa_npdes_issuer_code', f'{WHERE}, {ISSUER[c]} (issuer code {c})',
                            {'Data As Of': REPORTED, 'EPA Region': REGION, 'State': PLACE, 'Universe': m[0][0], 'Backlogged': m[0][1], 'Percent Backlogged': m[0][2], 'Row As Printed': line}, dk, extra={'quote_ids': [q]})
E = {'state_issued': [LINE['report_state'][x] for x in ('universe', 'backlogged')] if 'report_state' in LINE else None, 'epa_issued': [LINE['report_epa'][x] for x in ('universe', 'backlogged')] if 'report_epa' in LINE else None}
in_file = P['effective_continued_and_expired_by_issuer_code'].get('ST6', 0)
APART = bool(E['state_issued']) and abs(in_file - E['state_issued'][0]) >= 10 and abs(in_file - E['state_issued'][0]) / E['state_issued'][0] > 0.10

# drinking water systems, in three groups that are never added together ------------------------------------------
SERVES, TRIBE, COUNTY = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
for r in rows('geo'):
    for col, box in (('STATE_SERVED', SERVES), ('TRIBAL_CODE', TRIBE), ('COUNTY_SERVED', COUNTY)):
        if r[col]:
            box[r['PWSID']].add(r[col])
AREA = collections.defaultdict(set)
for r in rows('ansi'):
    AREA[r['ANSI_STATE_CODE']].add(r['STATE_CODE'])
NAMES = {'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL',
         'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
         'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR',
         'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV',
         'Wisconsin': 'WI', 'Wyoming': 'WY'}
# In these descriptions a state's name is part of a tribe's name, not a place. (EPA's exact words, and the states they place the tribe in.)
TRIBE_NAME_NOT_PLACE = {'490': ['Iowa'], '822': ['Oklahoma'], '830': ['Texas'], '860': ['Kansas', 'Nebraska'], '863': ['Kansas', 'Nebraska'], '603': ['Arizona', 'California']}


def places_named(code):
    """The states EPA's description of a tribe code names, longest name first so that West Virginia is not read as Virginia."""
    if code in TRIBE_NAME_NOT_PLACE:
        return {NAMES[x] for x in TRIBE_NAME_NOT_PLACE[code]}
    words, got = CODES['TRIBAL_CODE'].get(code, ''), set()
    for nm in sorted(NAMES, key=len, reverse=True):
        words, k = re.subn(rf'\b{nm}\b', ' ', words)
        if k:
            got.add(NAMES[nm])
    return got


LISTED, TIED = [], {}
for p in sorted(set(SYS) - set(OWN)):
    a = SYS[p]['PRIMACY_AGENCY_CODE']
    if not (a.isdigit() and SYS[p]['PRIMACY_TYPE'] == 'Tribal'):
        raise bc.BuildError('a system that is neither the place\'s own nor run by an EPA region: ' + p)
    if PLACE in SERVES[p]:
        LISTED.append(p); continue
    named = set().union(*(places_named(c) for c in TRIBE[p]))
    number = AREA.get(p[2:4], set()) if p.startswith(a) else set()
    if named:
        if PLACE in named and (len(named) == 1 or not named & number):
            TIED[p] = 'tribe code' if len(named) == 1 else 'tribe code naming more than one state'
        elif PLACE in named & number:
            TIED[p] = 'tribe code and ID number'
    elif PLACE in number:
        TIED[p] = 'ID number only'

VIO, LINKS = {}, collections.defaultdict(set)       # one violation = one distinct (PWSID, VIOLATION_ID); the file repeats it once per linked action
for r in rows('violations'):
    k = (r['PWSID'], r['VIOLATION_ID'])
    if VIO.setdefault(k, r)['VIOLATION_STATUS'] != r['VIOLATION_STATUS']:
        raise bc.BuildError('one violation with two statuses')
    if r['ENFORCEMENT_ID']:
        LINKS[k].add((r['ENFORCEMENT_DATE'], r['ENFORCEMENT_ID'], r['ENFORCEMENT_ACTION_TYPE_CODE'], r['ENF_ACTION_CATEGORY']))
AT = collections.defaultdict(list)
for k in VIO:
    AT[k[0]].append(k)
PN = collections.defaultdict(set)
for r in rows('pn'):
    PN[(r['PWSID'], r['RELATED_VIOLATION_ID'])].add(r['PN_VIOLATION_ID'])
begins = lambda k: day(VIO[k]['COMPL_PER_BEGIN_DATE'])
formal = lambda k: [day(x[0]) for x in LINKS[k] if x[3] == 'Formal']
people = lambda ps: sum(int(SYS[p]['POPULATION_SERVED_COUNT'] or 0) for p in ps)
FACILITY = {r['PWSID']: r['REGISTRY_ID'] for r in rows('search_ids')}
SAME_ID = collections.Counter(v for v in FACILITY.values() if v)
CASE = {r['ACTIVITY_ID']: r for r in rows('cases')}
ON, KIND, FINAL = collections.defaultdict(dict), collections.defaultdict(set), collections.defaultdict(set)
for r in rows('case_facilities'):
    ON[r['REGISTRY_ID']][r['ACTIVITY_ID']] = r['FACILITY_NAME']
for r in rows('case_types'):
    KIND[r['ACTIVITY_ID']].add(r['ENF_TYPE_DESC'])
for r in rows('case_milestones'):
    if r['ACTUAL_DATE']:
        FINAL[r['ACTIVITY_ID']].add(day(r['ACTUAL_DATE']))
# the three order types EPA gives for public water systems; an underground injection order (1423) or a case under another law is not one
WATER_ORDERS = {'SDWA 1414G2 AO For Compliance (PWS)', 'SDWA 1414G3 AO For Penalties (PWS)', 'SDWA 1431 AO For Imm. Hazard'}


class Group:
    def __init__(self, key, systems):
        self.key, self.all, self.active = key, sorted(systems), sorted(p for p in systems if SYS[p]['PWS_ACTIVITY_CODE'] == 'A')
        self.status = tally(VIO[k]['VIOLATION_STATUS'] for p in self.active for k in AT[p])
        self.open = {s: sorted(k for p in self.active for k in AT[p] if VIO[k]['VIOLATION_STATUS'] == s) for s in ('Unaddressed', 'Addressed')}
        self.at = {s: sorted({k[0] for k in v}) for s, v in self.open.items()}
        self.orders, self.no_date = [], set()
        for p in self.at['Unaddressed']:
            first = min(begins(k) for k in self.open['Unaddressed'] if k[0] == p) if len(self.open['Unaddressed']) < 50 else min(begins(k) for k in AT[p] if VIO[k]['VIOLATION_STATUS'] == 'Unaddressed')
            for c in ON.get(FACILITY.get(p) or '-', {}):
                if KIND[c] & WATER_ORDERS:
                    if len(FINAL[c]) == 1:
                        d_ = next(iter(FINAL[c])); self.orders.append((p, c, d_, first, d_ < first))
                    else:
                        self.no_date.add(CASE[c]['CASE_NUMBER'])
        self.orders.sort(key=lambda o: (o[0], o[2], CASE[o[1]]['CASE_NUMBER']))

    def of(self, s):
        ks = self.open[s]
        return {'violations': len(ks), 'systems': len(self.at[s]), 'population_estimates_summed': people(self.at[s]), 'by_rule_code': tally(VIO[k]['RULE_CODE'] for k in ks), 'by_violation_code': tally(VIO[k]['VIOLATION_CODE'] for k in ks),
                'earliest_period_begin': min(map(begins, ks)).isoformat() if ks else None, 'with_any_linked_enforcement': sum(1 for k in ks if LINKS[k]), 'with_formal_enforcement': sum(1 for k in ks if formal(k)),
                'every_formal_action_dated_before_period_began': sum(1 for k in ks if formal(k) and max(formal(k)) < begins(k)), 'with_linked_public_notice_violation': sum(1 for k in ks if PN.get(k)),
                'violation_ids_sha256': prints('|'.join(k) for k in ks)}

    def total(self):
        o, nums = self.orders, {CASE[c]['CASE_NUMBER'] for _, c, *_ in self.orders}
        t = {'systems': len(self.all), 'active': len(self.active), 'active_by_type': tally(SYS[p]['PWS_TYPE_CODE'] for p in self.active), 'active_by_owner_type': tally(SYS[p]['OWNER_TYPE_CODE'] for p in self.active),
             'active_population_estimates_summed': people(self.active), 'active_health_based_by_status': self.status, 'unaddressed': self.of('Unaddressed'), 'addressed': self.of('Addressed'),
             'systems_in_both': len(set(self.at['Unaddressed']) & set(self.at['Addressed'])),
             'federal_orders': {'systems_checked': len(self.at['Unaddressed']), 'systems_with_an_order': len({x[0] for x in o}), 'distinct_orders': len(nums), 'system_and_order_pairs': len(o),
                                'pairs_dated_before_every_listed_violation_began': sum(x[4] for x in o), 'pairs_dated_on_or_after_the_first_listed_violation_began': sum(not x[4] for x in o),
                                'orders_without_a_summary': len({CASE[c]['CASE_NUMBER'] for _, c, *_ in o if not CASE[c]['ENF_SUMMARY_TEXT'].strip()}), 'systems_whose_facility_id_is_shared': len({x[0] for x in o if SAME_ID[FACILITY[x[0]]] > 1}),
                                'order_cases_without_one_final_date': len(self.no_date), 'pairs_sha256': prints(f"{p}|{CASE[c]['CASE_NUMBER']}|{d_.isoformat()}" for p, c, d_, *_ in o)}}
        if self.key == 'epa_tied':
            t.update({'by_basis': tally(TIED.values()), 'active_by_basis': tally(TIED[p] for p in self.active), 'state_served_blank': sum(not SERVES[p] for p in self.all)})
        return t


GR = {'own_program': Group('own_program', OWN), 'epa_listed': Group('epa_listed', LISTED), 'epa_tied': Group('epa_tied', TIED)}
W = {k: g.total() for k, g in GR.items()}
o_, l_, t_ = GR['own_program'], GR['epa_listed'], GR['epa_tied']
regions = lambda ps: sorted({str(int(SYS[p]['PRIMACY_AGENCY_CODE'])) for p in ps}, key=int)
region_words = lambda ps: (lambda r: 'EPA Region ' + r[0] if len(r) == 1 else 'EPA Regions ' + ', '.join(r[:-1]) + ' and ' + r[-1])(regions(ps))

# complete sanitary surveys ---------------------------------------------------------------------------------------
if CODES['VISIT_REASON_CODE']['SNSV'] != 'Sanitary Survey, Complete':
    raise bc.BuildError('SNSV is not a complete sanitary survey')
SURVEYED, UNDATED = collections.defaultdict(list), set()
for r in rows('surveys'):
    if r['VISIT_REASON_CODE'] != 'SNSV' or r['SUBMISSIONYEARQUARTER'] != QUARTER:
        raise bc.BuildError('the survey cut holds another kind of visit or another quarter')
    if r['VISIT_DATE']:
        SURVEYED[r['PWSID']].append(day(r['VISIT_DATE']))
    else:
        UNDATED.add(r['PWSID'])
LASTS = {p: max(v) for p, v in SURVEYED.items()}
kept_in = lambda p, years: p in LASTS and LASTS[p] >= back(QEND, years)
survey_words = lambda p: LASTS[p].isoformat() if p in LASTS else 'no usable date' if p in UNDATED else 'none recorded'
FIRST_OPEN = {gk: {} for gk in GR}                                    # when the first violation marked Unaddressed began, by system
for gk, g in GR.items():
    for k in g.open['Unaddressed']:
        FIRST_OPEN[gk][k[0]] = min(begins(k), FIRST_OPEN[gk].get(k[0], begins(k)))
survey_after = lambda gk, p: p in LASTS and LASTS[p] > FIRST_OPEN[gk][p]
KIND3 = ('CWS', 'NTNCWS', 'TNCWS')


def survey_counts(ps):
    return {'systems': len(ps), 'in_three_years': sum(kept_in(p, 3) for p in ps), 'in_five_years': sum(kept_in(p, 5) for p in ps), 'latest_is_older_than_five_years': sum(p in LASTS and not kept_in(p, 5) for p in ps),
            'none_recorded': sum(p not in LASTS and p not in UNDATED for p in ps), 'only_surveys_without_a_date': sum(p not in LASTS and p in UNDATED for p in ps)}


def survey_total(gk):
    act = GR[gk].active
    com = [p for p in act if SYS[p]['PWS_TYPE_CODE'] == 'CWS']
    return {**{t: survey_counts([p for p in act if SYS[p]['PWS_TYPE_CODE'] == t]) for t in KIND3}, 'latest_survey': max((LASTS[p].isoformat() for p in act if p in LASTS), default=None),
            'systems_whose_latest_survey_is_dated_after_the_quarter': sum(p in LASTS and LASTS[p] > QEND for p in act),
            'community_none_recorded_first_reported_in_three_years': sum(p not in LASTS and p not in UNDATED and bool(SYS[p]['FIRST_REPORTED_DATE']) and day(SYS[p]['FIRST_REPORTED_DATE']) >= back(QEND, 3) for p in com),
            'community_not_in_five_years_sha256': prints(p for p in com if not kept_in(p, 5)), 'systems_with_an_unaddressed_violation': len(FIRST_OPEN[gk]),
            'of_those_surveyed_since_the_first_listed_violation_began': sum(survey_after(gk, p) for p in FIRST_OPEN[gk])}


Y = {gk: survey_total(gk) for gk in GR}
NOT5 = [p for p in o_.active if SYS[p]['PWS_TYPE_CODE'] == 'CWS' and not kept_in(p, 5)]
if not Y['own_program']['CWS']['systems']:
    raise bc.BuildError('no active community system: the wording of F12 has no room for it')

# records of water systems
ID_S, REL_D, REL_C = 'epa_sdwis_pwsid', f'SDWIS download for {QUARTER}', f'ICIS federal enforcement and compliance download, dated {CASES}'
SC = ['PWSID', 'PWS_NAME', 'PRIMACY_AGENCY_CODE', 'PRIMACY_TYPE', 'EPA_REGION', 'PWS_ACTIVITY_CODE', 'PWS_TYPE_CODE', 'OWNER_TYPE_CODE', 'POPULATION_SERVED_COUNT', 'SERVICE_CONNECTIONS_COUNT', 'GW_SW_CODE', 'PRIMARY_SOURCE_CODE',
      'IS_SCHOOL_OR_DAYCARE_IND', 'ORG_NAME', 'ADMIN_NAME', 'FIRST_REPORTED_DATE', 'LAST_REPORTED_DATE']
VC = ['PWSID', 'VIOLATION_ID', 'VIOLATION_CODE', 'VIOLATION_CATEGORY_CODE', 'IS_HEALTH_BASED_IND', 'CONTAMINANT_CODE', 'RULE_CODE', 'RULE_GROUP_CODE', 'RULE_FAMILY_CODE', 'COMPL_PER_BEGIN_DATE', 'COMPL_PER_END_DATE', 'NON_COMPL_PER_BEGIN_DATE',
      'NON_COMPL_PER_END_DATE', 'VIOLATION_STATUS', 'PUBLIC_NOTIFICATION_TIER', 'CALCULATED_RTC_DATE', 'VIOL_FIRST_REPORTED_DATE', 'VIOL_LAST_REPORTED_DATE']
CC = ['CASE_NUMBER', 'CASE_NAME', 'REGION_CODE', 'FISCAL_YEAR', 'ACTIVITY_TYPE_DESC', 'ACTIVITY_STATUS_DESC', 'ACTIVITY_STATUS_DATE', 'LEAD', 'ENF_OUTCOME_DESC', 'ENF_SUMMARY_TEXT']
ST_S, ST_G, ST_V, ST_O, ST_C = 'epa_sdwis_public_water_system', 'epa_sdwis_areas_served', 'epa_sdwis_health_based_violation_open_status', 'epa_federal_drinking_water_order', 'epa_sdwis_health_based_violation_counts_by_status'
b.columns_kept[ST_S] = {'SDWA_PUB_WATER_SYSTEMS.csv': SC, 'which systems': "every EPA-run system in this packet, and each of the place's own systems with an Unaddressed or Addressed health-based violation, or, if it is an active community system, with no complete sanitary survey in five years; the others are counted, not carried"}
b.columns_kept[ST_G] = {'SDWA_GEOGRAPHIC_AREAS.csv': ['STATE_SERVED', 'TRIBAL_CODE', 'COUNTY_SERVED'], 'added by the builder': ['Group In This Packet', 'Tied By']}
b.columns_kept[ST_V] = {'SDWA_VIOLATIONS_ENFORCEMENT.csv': VC + ['ENFORCEMENT_DATE', 'ENFORCEMENT_ID', 'ENFORCEMENT_ACTION_TYPE_CODE', 'ENF_ACTION_CATEGORY'], 'SDWA_PN_VIOLATION_ASSOC.csv': ['PN_VIOLATION_ID']}
b.columns_kept[ST_O] = {'CASE_ENFORCEMENTS.csv': CC, 'CASE_FACILITIES.csv': ['REGISTRY_ID', 'FACILITY_NAME'], 'CASE_ENFORCEMENT_TYPE.csv': ['ENF_TYPE_DESC'], 'CASE_MILESTONES.csv': ['ACTUAL_DATE of Final Order Issued'], 'SDWA_SYSTEM_SEARCH.csv': ['PWSID', 'REGISTRY_ID']}
SREC, GREC, VREC, OREC, CREC, SUMQ = {}, {}, {}, {}, {}, {}
EMAIL, MARK = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+'), '[e-mail address left out]'
SUMMARY = {c: EMAIL.sub(MARK, bc.norm(r['ENF_SUMMARY_TEXT'])) for c, r in CASE.items()}      # EPA's summary, whole but for e-mail addresses
for p in sorted(set(LISTED) | set(TIED) | set(o_.at['Unaddressed']) | set(o_.at['Addressed']) | set(NOT5)):
    SREC[p] = b.record(ST_S, REL_D, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], {c: SYS[p][c] for c in SC}, 'systems')
for p in sorted(set(LISTED) | set(TIED)):
    GREC[p] = b.record(ST_G, REL_D, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], {'PWSID': p, 'STATE_SERVED': sorted(SERVES[p]), 'TRIBAL_CODE': [f"{c}: {CODES['TRIBAL_CODE'].get(c, '(not in the code list)')}" for c in sorted(TRIBE[p])],
                       'COUNTY_SERVED': sorted(COUNTY[p]), 'Group In This Packet': 'EPA lists it here' if p in LISTED else 'EPA does not list it here', 'Tied By': 'state served' if p in LISTED else TIED[p]}, 'geo')
ST_Y, ST_N = 'epa_sdwis_complete_sanitary_surveys', 'epa_sdwis_complete_sanitary_survey_counts'
b.columns_kept[ST_Y] = {'SDWA_SITE_VISITS.csv': ['PWSID', 'VISIT_DATE where VISIT_REASON_CODE is SNSV'], 'added by the builder': ['Latest Complete Sanitary Survey'], 'left out at the cut': ['VISIT_COMMENTS', 'SECURITY_EVAL_CODE'],
                        'not carried (what a survey found)': 'every other column ending EVAL_CODE',
                        'which systems': "every active EPA-run system in this packet, the place's own systems with an Unaddressed violation, and its community systems with no complete survey in five years; the others are counted, not carried"}
YREC, NREC = {}, {}
for p in sorted(set(l_.active) | set(t_.active) | set(NOT5) | set(o_.at['Unaddressed'])):
    YREC[p] = b.record(ST_Y, REL_D, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], {'PWSID': p, 'PWS_TYPE_CODE': SYS[p]['PWS_TYPE_CODE'], 'SUBMISSIONYEARQUARTER': QUARTER, 'Complete Sanitary Surveys (VISIT_DATE)': [d_.isoformat() for d_ in sorted(SURVEYED.get(p, ()))],
                       'Latest Complete Sanitary Survey': LASTS[p].isoformat() if p in LASTS else survey_words(p) + ("" if p in UNDATED else " in EPA's file")}, 'surveys')
acts_of = lambda k: sorted(LINKS[k], key=lambda a: (day(a[0]), a[1]))
for g in GR.values():
    for ks in g.open.values():
        for k in ks:
            f = {c: VIO[k][c] for c in VC}
            f['Linked Enforcement Actions (ENFORCEMENT_DATE, ENFORCEMENT_ID, ENFORCEMENT_ACTION_TYPE_CODE, ENF_ACTION_CATEGORY)'] = [list(a) for a in acts_of(k)]
            f['Linked Public Notice Violations (PN_VIOLATION_ID)'] = sorted(PN.get(k, ()))
            f['Every Linked Formal Action Is Dated Before The Period Began'] = 'no formal action is linked' if not formal(k) else yes(max(formal(k)) < begins(k))
            VREC[k] = b.record(ST_V, REL_D, 'pws:' + k[0], ID_S, SYS[k[0]]['PWS_NAME'], f, 'violations')
    for p, c, d_, first, before in g.orders:
        words = SUMMARY[c]
        if words and c not in SUMQ:
            SUMQ[c] = b.quote('cases', f"case {CASE[c]['CASE_NUMBER']}, ENF_SUMMARY_TEXT", words, 'case_summary_text', words, "the whole of the case row's ENF_SUMMARY_TEXT, whitespace collapsed" + (f'; each e-mail address is replaced by {MARK}' if MARK in words else ''))
        f = {**{x: CASE[c][x] for x in CC}, 'ENF_SUMMARY_TEXT': words}
        f.update({'PWSID': p, 'REGISTRY_ID': FACILITY[p], 'Water Systems With That REGISTRY_ID': str(SAME_ID[FACILITY[p]]), 'Case Facility Name': ON[FACILITY[p]][c], 'ENF_TYPE_DESC': sorted(KIND[c]), 'Final Order Issued Date': d_.isoformat(),
                  'Earliest Listed Violation Period Began': first.isoformat(), 'Order Is Dated Before Every Listed Violation Began': yes(before)})
        if p in LEFT_S:
            f.update({'CASE_NAME': NAME_OUT, 'Case Facility Name': NAME_OUT})
        OREC[(p, c)] = b.record(ST_O, REL_C, 'pws:' + p, ID_S, SYS[p]['PWS_NAME'], f, 'cases', extra={'quote_ids': [SUMQ[c]] if c in SUMQ else []})
STATUSES = ['Resolved', 'Archived', 'Addressed', 'Unaddressed']
if any(set(g.status) - set(STATUSES) for g in GR.values()):
    raise bc.BuildError('a violation status EPA does not define')
GROUP_WORDS = {'own_program': f'systems under primacy code {PLACE}', 'epa_listed': f'EPA-run systems listed as serving {THE}', 'epa_tied': f'EPA-run systems not listed as serving {THE}'}
for gk, g in GR.items():
    if g.all:
        for s in STATUSES:
            CREC[(gk, s)] = b.record(ST_C, REL_D, f'sdwis-group:{PLACE}:{gk}', 'luminari_group_of_water_systems', f'{WHERE}: {GROUP_WORDS[gk]}',
                                     {'Group': GROUP_WORDS[gk], 'Systems Counted': 'active', 'IS_HEALTH_BASED_IND': 'Y', 'VIOLATION_STATUS': s, 'Distinct Violations (PWSID, VIOLATION_ID)': str(g.status.get(s, 0))}, 'violations')
        for t in KIND3:
            x = Y[gk][t]
            NREC[(gk, t)] = b.record(ST_N, REL_D, f'sdwis-group:{PLACE}:{gk}', 'luminari_group_of_water_systems', f'{WHERE}: {GROUP_WORDS[gk]}',
                                     {'Group': GROUP_WORDS[gk], 'PWS_TYPE_CODE': t, 'Active Systems': str(x['systems']), f'Complete Survey Dated {back(QEND, 3)} Or Later': str(x['in_three_years']), f'Complete Survey Dated {back(QEND, 5)} Or Later': str(x['in_five_years']),
                                      'Latest Survey Is Older': str(x['latest_is_older_than_five_years']), 'None Recorded': str(x['none_recorded']), 'Only Surveys Without A Date': str(x['only_surveys_without_a_date'])}, 'surveys')

# totals ---------------------------------------------------------------------------------------------------
LO = {'permits': len(LEFT), 'held_for_one_home': sum(r['group'] == 'one home' for r in LEFT.values()), 'not_clear': sum(r['group'] == 'not clear' for r in LEFT.values()),
      'holder_name_left_out': sum(r['holder_name_left_out'] == '1' for r in LEFT.values()), 'facility_name_left_out': sum(r['facility_name_left_out'] == '1' for r in LEFT.values()),
      'marked_continued': sum(st(p) == 'ADC' for p in LEFT), 'marked_expired': sum(st(p) == 'EXP' for p in LEFT)}
if LEFT:
    b.doc('names', LIST_FILE, "List of the permits where a name is left out, by permit number and kind, made from EPA's files and read by eye; it holds no names", 'Luminari (EPA water lane)',
          'docs/keys/epa-water/every-state/US_EPA_WATER_annex_names_left_out_v0.7.tsv in the Atlas repository', 'answer key version 0.7', '2027-01-02', expect_sha=LIST_SHA)
b.total('names_left_out', 'Permits where the name of a private person, or a name that may be one, is left out', LO, 'permits', 'counted from the list of names left out; the permits stay in every other count', ['permits', 'names'] if LEFT else ['permits'])
LEFT_S = {p: r for p, r in LEFT_S.items() if p in SREC}          # the ones this packet carries
if LEFT_S:
    b.doc('system_names', SYS_LIST, "List of the water systems where a name is left out, by system number; it holds no names", 'Luminari (EPA water lane)',
          'docs/keys/epa-water/every-state/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv in the Atlas repository', 'answer key version 0.6', '2027-01-02', expect_sha=SYS_LIST_SHA)
b.total('system_names_left_out', 'Water systems where a name that may be a private person\'s is left out', {'systems': len(LEFT_S), **{c: sum(r[c] == '1' for r in LEFT_S.values()) for c in ('system_name_left_out', 'organization_left_out', 'contact_left_out')}}, 'water systems',
        'counted from the list of system names left out; the systems stay in every other count', ['systems', 'system_names'] if LEFT_S else ['systems'])
b.total('permits', f'Individual discharge permits with numbers beginning {PLACE}, current version', P, "permits, by EPA's status, issuer code, whole years past the end date and number series",
        'PERMIT_TYPE_CODE NPD, VERSION_NMBR 0. In force = EFF or ADC. Continued (ADC) and Expired (EXP) are two EPA status words, counted side by side and never merged', ['permits', 'facilities'])
b.total('visits', f'Visits recorded at the permits with numbers beginning {PLACE}', V, 'permits; distinct visits (ACTIVITY_ID)', f'visits to industrial users (types ending (IU)) are left out; windows run back from {AS_OF}; a date that is blank or before {PROGRAM_BEGAN} is not usable and is never corrected; permits in force unless the line says Expired', ['permits', 'inspections'])
b.total('after_the_end_date', "What EPA's file records after the end date of the permits past it", PASTV, 'permits; distinct formal actions (ACTIVITY_ID)', 'a date later than the EXPIRATION_DATE printed on the permit; Continued and Expired are counted apart; an action without a date is never placed after an end date', ['permits', 'inspections', 'formal_actions'])
b.total('formal_actions', 'Formal enforcement actions at the permits in force', AF, 'distinct formal actions (ACTIVITY_ID); permits; dollars', 'one action is counted once however many permits and types it names, and so is its penalty; federal and state amounts are never added together', ['permits', 'formal_actions'])
b.total('sanitary_surveys', 'Complete sanitary surveys at active water systems', Y, 'active water systems', f'VISIT_REASON_CODE SNSV; windows run back from {QEND}, the last day of the quarter; the three groups are never added together', ['systems', 'surveys', 'violations'])
b.total('epa_report', f"EPA's own backlog reports for {WHERE} (data as of {REPORTED})", E, 'permits: [universe, backlogged]', "printed as EPA prints them; a different date from the permit file, so no change is computed", ['report_state', 'report_epa'])
for gk, what_, rule in (('own_program', f"Water systems under primacy code {PLACE}", f'PRIMACY_AGENCY_CODE {PLACE}'),
                        ('epa_listed', f"Water systems EPA runs itself and lists as serving {THE}", f'PRIMACY_AGENCY_CODE is an EPA region and STATE_SERVED holds {PLACE}'),
                        ('epa_tied', f"Water systems EPA runs itself and does not list as serving {THE}, tied to it another way", "tribe code whose description in EPA's code list names the place, otherwise an ID number beginning with the region and EPA's number for the place")):
    b.total(gk, what_, W[gk], 'water systems; distinct (PWSID, VIOLATION_ID) violations; federal cases', rule + '; never added to another group', ['systems', 'geo', 'violations', 'pn', 'search_ids', 'cases', 'case_types', 'case_milestones', 'codes', 'ansi'])

# gaps --------------------------------------------------------------------------------------------------------
GID = {}
for gk, typ, item, why, blocks, where in (
    ('G01', 'not_read', "The state's own permit and drinking water systems were not read. EPA's files are the national copy and can lag.", 'they are the first record of the same permits and systems', "any statement that EPA's file shows today's status", f'the permitting and drinking water agencies of {THE}'),
    ('G02', 'not_read', "Whether this state's law continues a permit past its end date was not read (Washington's was).", '40 CFR 122.6(d) lets a state continue a permit only if state law allows', 'any statement that a state-issued permit past its end date is, or is not, still in force', "the state's own code"),
    ('G03', 'not_in_files', 'The permit file has no application date, so whether a renewal application was on time is not tested.', 'continuation of an EPA-issued permit rests on a timely application', 'any statement about a permit holder or an agency being late', 'the permitting agency'),
    ('G04', 'not_in_files', 'What the status word Expired means for a given permit is not stated in the file: replaced, closed, or still discharging is not known.', 'two agencies can use the word for different things', 'any statement about what a facility with an Expired permit is doing', 'the permitting agency'),
    ('G05', 'not_in_files', 'Why a violation stands Unaddressed, and any plan or date for it, is not in the file.', 'the status alone gives no reason', 'any statement of cause or of what was tried', 'the primacy agency'),
    ('G06', 'not_read', "The federal orders themselves were not read, only EPA's date, status and summary. A case EPA lists without a facility ID would not be found.", 'an order says what it requires', 'any statement of what an order covers, or that its terms were or were not met', "EPA's enforcement docket"),
    ('G07', 'not_placed', '40 EPA-run systems, none active, list no state and have no usable tribe code or ID number. They are listed in the national roll-up only.', 'one of them could belong here', f'any statement that every EPA-run system in {THE} is shown', "EPA's regional drinking water programs"),
    ('G08', 'later_version', 'Discharge monitoring reports, effluent violations and informal enforcement actions are not in this version.', 'they say what a permit holder released, and which warnings came before a formal action', 'any statement about discharges, or that no warning was given', "EPA's ICIS-NPDES and discharge monitoring files"),
    ('G09', 'not_in_files', "EPA's file can lack a visit, an action or a survey that the state's own record holds. A blank is printed as none recorded in EPA's file, never as none done.", "EPA's own page says some data in its national files are inaccurate or underreported", 'any statement that nobody went to a facility or surveyed a system', f'the permitting and drinking water agencies of {THE}'),
    ('G10', 'by_design', "Inspectors' free-text comments are left out on purpose: they name private people and describe problems at specific wells. What a visit or a survey found is not carried either.", 'a comment can point to a private person', 'any account of what an inspector saw', "not a missing file: a choice made for this packet on 2026-12-22"),
    ('G11', 'not_in_files', "EPA's file does not say which community water systems the state allows five years between surveys, so the three-year and five-year counts are printed side by side and no system is said to be past its own limit.", 'the federal rule for states sets three years for community systems and allows five for some', 'any statement that a named system is past the time a rule allows it', 'the primacy agency'),
    ('G12', 'not_in_files', 'Whether a permit visit was a comprehensive inspection, and which major facilities a state plan lets go three years, is not tested.', "EPA's goal is written for comprehensive inspections and allows alternatives", "any statement that EPA's two-year goal was or was not met at a named facility", "the permitting agency's compliance monitoring plan")):
    GID[gk] = b.gap(typ, item, why, blocks, where)
Gt = lambda k: f'[G:{S(GID[k])}]'

# findings -----------------------------------------------------------------------------------------------------
FND, ORDER = {}, []
NO_FORMAL = "it does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations"
IC_CAUTION = "The law's words are 'a State does not have primary enforcement responsibility'. That this is the paragraph EPA acts under for systems in Indian country is not pinned to an EPA source, so the text is quoted and nothing is asserted from it"


def how_many(k):
    """The count and its unit in words, singular for one."""
    c, u = FND[k]['count'], FND[k]['unit']
    return f'{n(c)} ' + (u.replace('permits', 'permit', 1).replace('systems', 'system', 1) if c == 1 else u)


def finding(k, title, definition, duty, domain, statement, laws, words, records, count, unit, notes, not_shown, facts):
    for x in laws: QL(x)
    for x in words: QW_(x)
    if len(set(records)) < 2:
        raise bc.BuildError(k + ' rests on a single record')
    fid = b.finding('epa.' + definition, '1', 'found', ['documented_anomaly'], [domain], statement, [_law[x] for x in laws], records, count, unit, not_shown,
                    extra={'title': title, 'duty_holder': duty, 'reading_notes': notes, 'key_item': k, 'facts': facts, 'definition_quote_ids': [_words[x] for x in words]})
    FND[k] = {'id': fid, 'title': title, 'duty': duty, 'statement': statement, 'laws': laws, 'words': words, 'notes': notes, 'not_shown': not_shown, 'count': count, 'unit': unit}
    ORDER.append(k)


F = lambda k: f"[F:{S(FND[k]['id'])}]"
R = lambda rid: f'[R:{S(rid)}]'
continue_law = lambda ps: (['epa_continues'] if 'EP6' in by_who(ps) else []) + (['state_continues'] if set(by_who(ps)) - {'EP6'} else [])
state_law = lambda ps: ["whether the state's own law continues these permits"] if set(by_who(ps)) - {'EP6'} else []
mixed = ['EPA permits'] if authorized and 'EP6' in P['effective_continued_and_expired_by_issuer_code'] else []
if BY['ADC']:
    ps, k5, s_ = BY['ADC'], P['five_years_or_more'], P['continued_by_years_past_end_date']
    share = '' if APART else f" ({P['continued_share_pct']}%)"
    finding('F01', f"{pl(len(ps), 'individual discharge permit')} {is_are(len(ps))} past {'its' if len(ps) == 1 else 'their'} end date and marked Administratively Continued", 'npdes_individual_permits_continued_past_end_date', duty_permits(ps), 'clean_water',
            f"In EPA's file of {AS_OF}, {n(len(ps))} of the {n(len(FORCE))} individual permits marked Effective or Administratively Continued with numbers beginning {PLACE} {carry(len(ps))} the status Administratively Continued{share}: "
            f"past the end date printed on {'it' if len(ps) == 1 else 'them'}. {n(k5)} {is_are(k5)} five whole years or more past it, {n(s_['over_10'])} of them ten years or more. By issuer: {issuers(by_who(ps))}. {pl(P['continued_majors'], 'permit')} {is_are(P['continued_majors'])} at major facilities.",
            ['term', 'five'] + continue_law(ps), ['permit status', 'end date'] + mixed, [PREC[p] for p in ps] + [FREC[p] for p in ps], len(ps), 'individual permits marked Administratively Continued',
            ["Administratively Continued is EPA's status word; these rows are a record of how long the old terms have stood, not breaches", 'five years is the longest term the law allows for one permit',
             'an EPA-issued permit continues under federal rules when the renewal application was on time' if set(by_who(ps)) == {'EP6'} else "for a state-issued permit, federal rules leave continuation to state law, and this place's own rule was not read"],
            ['whether each renewal application was on time'] + state_law(ps) + ['why any of them has not been reissued', 'what any facility discharges'],
            {'continued': len(ps), 'in_force': len(FORCE), 'five_years_or_more': k5, 'ten_years_or_more': s_['over_10'], 'majors': P['continued_majors'], 'by_issuer_code': by_who(ps)})
if BY['EXP']:
    ps, k5, s_ = BY['EXP'], X['five_years_or_more'], X['by_years_past_end_date']
    finding('F02', f"{n(len(ps))} {'more ' if BY['ADC'] else 'individual discharge ' + ('permit ' if len(ps) == 1 else 'permits ')}{is_are(len(ps))} past {'its' if len(ps) == 1 else 'their'} end date and marked Expired", 'npdes_individual_permits_marked_expired', duty_permits(ps), 'clean_water',
            f"In the same file, {pl(len(ps), 'individual permit')} with {'a number' if len(ps) == 1 else 'numbers'} beginning {PLACE} {carry(len(ps))} the status Expired. {n(k5)} {is_are(k5)} five whole years or more past the end date, {n(s_['over_10'])} of them ten years or more. "
            f"By issuer: {issuers(by_who(ps))}. {pl(X['majors'], 'permit')} {is_are(X['majors'])} at major facilities. {'It is' if len(ps) == 1 else 'They are'} not part of the count of continued permits.",
            ['term', 'five'], ['permit status', 'active facilities', 'end date'] + mixed, [PREC[p] for p in ps] + [FREC[p] for p in ps], len(ps), 'individual permits marked Expired',
            ["Expired is EPA's status word for these permits, and EPA counts a facility with this status among those in operation", "the file does not say what the word means for any one permit: replaced, closed, or still discharging is not known",
             'Continued and Expired are kept as two counts because the file uses two words; nothing here says either one means a permit is, or is not, still in force'],
            ['what the status means for each permit'] + state_law(ps) + ['whether any facility is still discharging', 'why any of them has not been reissued or closed'],
            {'marked_expired': len(ps), 'five_years_or_more': k5, 'ten_years_or_more': s_['over_10'], 'majors': X['majors'], 'by_issuer_code': by_who(ps)})
if LINE:
    file_all, file_late = P['effective_continued_and_expired_by_issuer_code'], P['continued_or_expired_more_than_180_days_by_issuer_code']
    bits = []
    for dk, c in (('report_state', 'ST6'), ('report_epa', 'EP6')):
        if dk in LINE:
            x = LINE[dk]
            bits.append(f"EPA's report lists {n(x['backlogged'])} of {n(x['universe'])} {ISSUER[c]} existing individual permits as backlogged; the file of {AS_OF} holds {n(file_all.get(c, 0))} {ISSUER[c]} marked Effective, Continued or Expired, "
                        f"{n(file_late.get(c, 0))} of them marked Continued or Expired and more than 180 days past the end date.")
    if APART:
        bits.append(f"The two counts of state-issued permits, {n(E['state_issued'][0])} in the report and {n(in_file)} in the file, are far apart, so this packet prints no percentage as a headline. No reason for the difference is given.")
    ents = {b.rec_by_id[r]['entity_id'] for r in list(BREC.values()) + list(IREC.values())}
    finding('F03', f"EPA's own report, dated {REPORTED}, beside the file", 'npdes_backlog_report_beside_dated_file', 'EPA Office of Water (publisher of the report)', 'clean_water',
            f"EPA's report for the end of fiscal year 2025 rests on data as of {REPORTED}. " + ' '.join(bits), [], ['backlog', 'backlog, own definitions'], list(BREC.values()) + list(IREC.values()), len(ents), "issuer, with EPA's report line, a count from the file, or both" if len(ents) == 1 else "issuers, each with EPA's report line, a count from the file, or both",
            [f'the report and the file are 14 months apart; they are set side by side and no change is computed', "EPA's report does not print which permits it counted"],
            ['which permits EPA counted in its report', 'why the two counts differ', 'anything about how the count moved between the two dates'],
            {'report_as_of': REPORTED, 'state_issued_report': E['state_issued'], 'epa_issued_report': E['epa_issued'], 'file_by_issuer_code': file_all, 'file_late_by_issuer_code': file_late})
SURVEY_NOTE = 'a survey is not an enforcement action and does not show that a violation was dealt with'


def survey_sentence(gk):
    k, m = Y[gk]['of_those_surveyed_since_the_first_listed_violation_began'], Y[gk]['systems_with_an_unaddressed_violation']
    return f"EPA's file records a complete sanitary survey dated after the first listed violation began at {n(k)} of the {pl(m, 'system')}."


own_law = ['no_state'] if EPA_RUNS else ['state_acts']
own_words = ['EPA primacy'] if EPA_RUNS or PLACE == 'NN' else []
own_note = [f"EPA runs this drinking water program itself, though its file labels the primacy type '{kind}'"] if EPA_RUNS else []
U, A = W['own_program']['unaddressed'], W['own_program']['addressed']
rule_list = lambda g, s: '; '.join(f"{n(k)} under the {CODES['RULE_CODE'].get(c, 'rule code ' + c)}" for c, k in sorted(g[s]['by_rule_code'].items(), key=lambda x: x[0]))
if U['violations']:
    finding('F04', f"{pl(U['violations'], 'health-based drinking water violation')} {is_are(U['violations'])} marked Unaddressed at {pl(U['systems'], 'active system')}", 'sdwis_health_based_unaddressed_own_program', PROGRAM, 'drinking_water',
            f"In EPA's file for {QW}, {pl(U['violations'], 'health-based violation')} at {pl(U['systems'], 'active water system')} under primacy code {PLACE} {carry(U['violations'])} EPA's status Unaddressed: {rule_list(W['own_program'], 'unaddressed')}. "
            f"The earliest period began {U['earliest_period_begin']}. EPA's file links an enforcement action of any kind to {n(U['with_any_linked_enforcement'])} of them, a formal one to {n(U['with_formal_enforcement'])}, and a public-notice violation to {n(U['with_linked_public_notice_violation'])}. {survey_sentence('own_program')}",
            own_law, ['Unaddressed', 'population'] + own_words, [VREC[k] for k in o_.open['Unaddressed']] + [SREC[p] for p in o_.at['Unaddressed']] + [YREC[p] for p in o_.at['Unaddressed']], U['systems'], f"active water systems ({pl(U['violations'], 'violation')})",
            ["Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement", NO_FORMAL, SURVEY_NOTE] + own_note,
            ['why any of them stands Unaddressed, or any plan or date for it', "what the program holds beyond EPA's record", 'whether public notice was given', 'any sampling result'],
            {'violations': U['violations'], 'systems': U['systems'], 'with_formal_enforcement': U['with_formal_enforcement']})
if A['violations']:
    e = A['every_formal_action_dated_before_period_began']
    finding('F05', f"{pl(A['violations'], 'health-based violation')} {is_are(A['violations'])} marked Addressed, {n(e)} of them by orders dated before the period began", 'sdwis_health_based_addressed_own_program', PROGRAM, 'drinking_water',
            f"In the same file, {pl(A['violations'], 'health-based violation')} at {pl(A['systems'], 'active water system')} under primacy code {PLACE} {carry(A['violations'])} EPA's status Addressed: {rule_list(W['own_program'], 'addressed')}. The earliest period began {A['earliest_period_begin']}. "
            f"For {n(e)} of the {n(A['violations'])}, every formal action EPA's file links to the violation is dated before the violation's own period began.",
            own_law, ['Addressed', 'population'] + own_words, [VREC[k] for k in o_.open['Addressed']] + [SREC[p] for p in o_.at['Addressed']], A['systems'], f"active water systems ({pl(A['violations'], 'violation')})",
            ["Addressed is EPA's status word: addressed by one or more formal enforcement actions, and not Resolved", "an action dated before the period began is a fact about the record's links and is stated without a reason"] + own_note,
            ['what any order requires, and whether its terms are being met', "what the program holds beyond EPA's record", 'whether public notice was given'],
            {'violations': A['violations'], 'systems': A['systems'], 'every_formal_action_dated_before_period_began': e})
ARCH = W['own_program']['active_health_based_by_status'].get('Archived', 0)
if ARCH:
    finding('F06', f"{pl(ARCH, 'health-based violation')} on active systems {is_are(ARCH)} marked Archived", 'sdwis_health_based_archived_own_program', PROGRAM + '; EPA (keeper of the file)', 'drinking_water',
            f"In the same file, {pl(ARCH, 'health-based violation')} at active water systems under primacy code {PLACE} {carry(ARCH)} EPA's status Archived, beside {n(o_.status.get('Resolved', 0))} Resolved, {n(o_.status.get('Addressed', 0))} Addressed and {n(o_.status.get('Unaddressed', 0))} Unaddressed.",
            [], ['Archived'] + own_words, [CREC[('own_program', s)] for s in STATUSES], 1, f"group of water systems (the statement counts {pl(ARCH, 'violation')})",
            ["Archived is EPA's status word: not Resolved, and more than five years past the end of the noncompliance period", 'it does not show whether the water came back into compliance, only that the record holds no resolving action'] + own_note,
            ['whether the water came back into compliance in any of these cases', 'why no resolving action was reported', 'which systems: this version carries the counts by status, not each archived violation'], {'archived': ARCH})


def group_words(gk, t):
    u, a = t['unaddressed'], t['addressed']
    x = (f"At {pl(u['systems'], 'active system')}, {pl(u['violations'], 'health-based violation')} {carry(u['violations'])} EPA's status Unaddressed: {rule_list(t, 'unaddressed')}. EPA's file links an enforcement action of any kind to {n(u['with_any_linked_enforcement'])} of them, "
         f"a formal one to {n(u['with_formal_enforcement'])}, and a public-notice violation to {n(u['with_linked_public_notice_violation'])}. {survey_sentence(gk)}" if u['violations'] else 'No active system among them has a health-based violation marked Unaddressed.')
    return x + (f" {pl(a['violations'], 'more health-based violation' if u['violations'] else 'health-based violation')} at {pl(a['systems'], 'active system')} {carry(a['violations'])} the status Addressed." if a['violations'] else '')


for k, gk in (('F07', 'epa_listed'), ('F08', 'epa_tied')):
    g, t = GR[gk], W[gk]
    if not g.all:
        continue
    recs = [SREC[p] for p in g.all] + [GREC[p] for p in g.all] + [VREC[x] for v in g.open.values() for x in v] + [YREC[p] for p in g.at['Unaddressed']]
    unadd = ["Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement", NO_FORMAL, SURVEY_NOTE] if t['unaddressed']['violations'] else []
    st_words = [s for s in ('Unaddressed', 'Addressed') if t[s.lower()]['violations']]
    if k == 'F07':
        finding(k, f"{pl(len(g.all), 'system')} EPA runs directly and lists as serving {THE}", 'sdwis_epa_run_listed', region_words(g.all), 'drinking_water',
                f"{region_words(g.all)} {'is' if len(regions(g.all)) == 1 else 'are'} the primacy agency for {pl(len(g.all), 'water system')} that EPA's file for {QW} lists as serving {THE}; {n(len(g.active))} {is_are(len(g.active))} active. {group_words(gk, t)}",
                ['no_state'], ['EPA primacy', 'state served'] + st_words, recs, len(g.all), 'water systems EPA runs and lists here, active or not',
                ["EPA is the primacy agency for these systems, so the record shown is EPA's own"] + unadd + ['they are never added to the systems in the other findings', IC_CAUTION],
                ['why any violation stands Unaddressed, or any plan or date for it', "EPA's own regional files", 'any sampling result'], {'systems': len(g.all), 'active': len(g.active), 'unaddressed': t['unaddressed']['violations'], 'addressed': t['addressed']['violations']})
    else:
        bw = {'tribe code': "by EPA's tribe code", 'tribe code and ID number': "by EPA's tribe code, which names more than one state, and its ID number", 'tribe code naming more than one state': "by a tribe code whose description names more than one state", 'ID number only': 'only by the pattern of its ID number'}
        finding(k, f"{pl(len(g.all), 'EPA-run system')} the file does not list as serving {THE}", 'sdwis_epa_run_not_listed', region_words(g.all), 'drinking_water',
                f"{region_words(g.all)} {'is' if len(regions(g.all)) == 1 else 'are'} the primacy agency for {pl(len(g.all), 'more water system' if LISTED else 'water system')} that EPA's file for {QW} does not list as serving {THE} but that {is_are(len(g.all))} tied to it another way: "
                + '; '.join(f'{n(c)} {bw[w]}' for w, c in t['by_basis'].items()) + f". {n(len(g.active))} {is_are(len(g.active))} active. {group_words(gk, t)}",
                ['no_state'], ['EPA primacy', 'state served', 'Indian country caveat'] + st_words, recs, len(g.all), 'water systems EPA runs and does not list here, active or not',
                [f"EPA's file does not say these systems serve {THE}: it lists no state for {n(t['state_served_blank'])} of the {n(len(g.all))}" + (f", and another state for {n(len(g.all) - t['state_served_blank'])}" if len(g.all) > t['state_served_blank'] else ''),
                 "a tribe code is EPA's own; an ID number is a pattern, not proof of a place, and each row says which one ties it here"] + unadd + ['they are shown apart and never added to the systems in the other findings', IC_CAUTION],
                ["why EPA's file leaves the state blank", 'where any of them is: no address was used to place one', 'why any violation stands Unaddressed, or any plan or date for it'],
                {'systems': len(g.all), 'active': len(g.active), 'by_basis': t['by_basis'], 'unaddressed': t['unaddressed']['violations'], 'addressed': t['addressed']['violations']})
ALL_O = [(gk, *x) for gk, g in GR.items() for x in g.orders]
CHECKED = sum(len(g.at['Unaddressed']) for g in GR.values())
NO_DATE = set().union(*(g.no_date for g in GR.values()))
if ALL_O:
    at, nums = sorted({x[1] for x in ALL_O}), {CASE[x[2]]['CASE_NUMBER'] for x in ALL_O}
    before, after = sum(x[5] for x in ALL_O), sum(not x[5] for x in ALL_O)
    finding('F09', f"Federal orders at {pl(len(at), 'system')} with an Unaddressed violation", 'federal_drinking_water_orders_at_systems_with_unaddressed', 'EPA (issuer of the orders)', 'drinking_water',
            f"EPA keeps its federal cases in a separate file. As of {CASES} it holds {pl(len(nums), 'final drinking water order')} at {n(len(at))} of the {pl(CHECKED, 'system')} with an Unaddressed violation in this packet, {pl(len(ALL_O), 'system and order pair')} in all: "
            f"{n(before)} dated before every violation listed at that system began, and {n(after)} dated on or after the first one began.",
            [], ['Unaddressed'], [OREC[(x[1], x[2])] for x in ALL_O] + [SREC[p] for p in at], len(at), f"active water systems ({pl(len(nums), 'order')})",
            ["an order is tied to a system by EPA's facility ID, never by name", "the date alone is compared; nothing here says that an order covers, or does not cover, a violation listed, or that its terms were or were not met", "EPA's own summary of each order is printed whole" + (', except that each e-mail address in it is left out and marked' if any(MARK in SUMMARY[x[2]] for x in ALL_O) else '')],
            ['the text of any order', 'whether its terms were met', "any case EPA lists without a facility ID", 'any order by the state or territory'], {'systems': len(at), 'orders': len(nums), 'pairs': len(ALL_O), 'before': before, 'on_or_after': after})

BLANK_V = "a blank in EPA's file does not show that nobody went; the permitting agency's own system may hold visits and actions EPA's file does not"
VISIT_KIND = "a visit is any type EPA's file records except visits to industrial users; whether it was a comprehensive inspection is not tested"
m, mi = V['majors'], V['majors_by_issuer_code']
yearly = ['yearly visits', 'yearly visits, majors'] if authorized else []
apart = '; '.join(f"{n(x['visited_in_last_year'])} of the {n(x['permits'])} {ISSUER[c]} in one year and {n(x['visited_in_last_2_years'])} in two" for c, x in mi.items() if x['permits'])
finding('F10', f"EPA's file records a visit in the last year at {n(m['visited_in_last_year'])} of the {pl(m['permits'], 'major permit')} in force", 'npdes_major_permits_visits_on_record', duty_permits(MAJ), 'clean_water',
        f"EPA's permit file of {AS_OF} records a visit on or after {back(as_of, 1)} at {n(m['visited_in_last_year'])} of the {pl(m['permits'], 'individual permit')} in force at major facilities, on or after {back(as_of, 2)} at {n(m['visited_in_last_2_years'])}, and on or after {back(as_of, 5)} at {n(m['visited_in_last_5_years'])}. "
        f"By issuer: {apart}. It records no visit of any date at {n(m['no_visit_recorded'])}" + (f", and only visits without a usable date at {n(m['only_visits_without_a_usable_date'])}" if m['only_visits_without_a_usable_date'] else '') + '.',
        yearly, ['major facility', 'visit date', 'inspection goal', 'inspection goal, three years'] + PLACE_NOTES, [WREC[p] for p in MAJ] + [PREC[p] for p in MAJ], len(MAJ), 'individual permits in force at major facilities',
        (["the federal rule says state programs must have procedures and ability for inspecting major dischargers at least annually; it speaks of state programs, not of the permits EPA issues itself",
          "EPA's own 2014 strategy sets a different goal, at least one comprehensive inspection every two years, and lets some major facilities go three; both are printed and neither is chosen here"] if authorized else
         ["the federal rule on yearly inspections speaks of state programs, and " + ("EPA issues the permits here" if authorized is False else "EPA's table of authorized programs has no row for this place") + ', so it is not quoted',
          "EPA's own 2014 strategy sets a goal of at least one comprehensive inspection every two years, and lets some major facilities go three"])
        + [BLANK_V, VISIT_KIND] + (["EPA's own note on this place's permit data is quoted above"] if PLACE_NOTES else []) + ([f"{pl(len(MAJ_EXP), 'permit')} marked Expired at major facilities {is_are(len(MAJ_EXP))} counted apart, in report 01"] if MAJ_EXP else []),
        ["visits the permitting agency holds that EPA's file does not", 'what any visit found: no outcome or comment is carried', 'which major facilities a state plan lets go three years between comprehensive inspections'],
        {'major_permits_in_force': m['permits'], 'visited_in_last_year': m['visited_in_last_year'], 'visited_in_last_two_years': m['visited_in_last_2_years'], 'visited_in_last_five_years': m['visited_in_last_5_years'], 'no_visit_recorded': m['no_visit_recorded'],
         'only_visits_without_a_usable_date': m['only_visits_without_a_usable_date'], 'by_issuer_code': mi})
if PAST:
    bits = []
    for word, x in (('Continued', PASTV['continued']), ('Expired', PASTV['marked_expired'])):
        if x['permits']:
            q = x['not_visited_since_end_date']
            bits.append(f"Of the {pl(x['permits'], 'permit')} marked {word}, EPA's file records a visit after the end date at {n(x['visited_since_end_date'])}, a formal enforcement action at {n(x['with_a_formal_action_since_end_date'])}, both at {n(x['of_those_also_visited_since'])}, and neither at {n(x['with_neither'])}"
                        + (f"; {n(x['with_neither_but_an_action_without_a_date'])} of those with neither {has_have(x['with_neither_but_an_action_without_a_date'])} a formal action without a date" if x['with_neither_but_an_action_without_a_date'] else '') + '. '
                        + (f"Of the {n(q)} with no visit recorded since, {n(x['not_visited_and_under_one_year_past'])} {is_are(x['not_visited_and_under_one_year_past'])} less than a year past the end date and {n(x['not_visited_and_five_years_or_more_past'])} {is_are(x['not_visited_and_five_years_or_more_past'])} five years or more past it." if q else 'Every one has a visit recorded since.'))
    both = [f"{pl(len(BY['ADC']), 'permit')} marked Continued"] * bool(BY['ADC']) + [(n(len(BY['EXP'])) if BY['ADC'] else pl(len(BY['EXP']), 'permit')) + ' marked Expired'] * bool(BY['EXP'])
    finding('F11', f"What EPA's file shows after the end date of the {' and the '.join(both)}", 'npdes_permits_past_end_date_visits_and_actions_since', duty_permits(PAST), 'clean_water', ' '.join(bits), [], ['end date', 'visit date', 'action date'] + (['penalty data'] if any(since(p) for p in PAST) else []) + PLACE_NOTES,
            [x[p] for x in (WREC, AREC, PREC) for p in PAST], len(PAST), 'individual permits past their end date',
            ['a visit or a formal action after the end date shows that someone came back to the facility; it does not show that the renewal moved, or that the action was about the end date', BLANK_V, VISIT_KIND,
             'one action can name several permits and the file repeats its penalty on each row, so a penalty is counted once per action and federal and state amounts are not added together', 'Continued and Expired are counted apart because the file uses two words'],
            ["visits and actions the permitting agency holds that EPA's file does not", 'what each action requires, and whether its terms were met', 'informal actions, such as warning letters', 'where any renewal stands'], PASTV)
c5, other = Y['own_program']['CWS'], [Y['own_program'][t] for t in ('NTNCWS', 'TNCWS')]
late_n, new_n = Y['own_program']['systems_whose_latest_survey_is_dated_after_the_quarter'], Y['own_program']['community_none_recorded_first_reported_in_three_years']
finding('F12', f"EPA's file records no complete sanitary survey in the last five years at {n(len(NOT5))} of {pl(c5['systems'], 'community water system')}" if NOT5 else f"EPA's file records a complete sanitary survey in the last five years at every one of the {n(c5['systems'])} community water systems",
        'sdwis_community_systems_sanitary_surveys_on_record', PROGRAM, 'drinking_water',
        f"EPA's file for {QW} records a complete sanitary survey on or after {back(QEND, 5)} at {n(c5['in_five_years'])} of the {pl(c5['systems'], 'active community water system')} under primacy code {PLACE}, and on or after {back(QEND, 3)} at {n(c5['in_three_years'])}. "
        + (f"At the other {n(len(NOT5))}, the latest one it records is older ({n(c5['latest_is_older_than_five_years'])}) or it records none ({n(c5['none_recorded'])})" + (f"; {n(new_n)} of those with none {'was' if new_n == 1 else 'were'} first reported to EPA in the last three years" if new_n else '') + '. ' if NOT5 else '')
        + f"Among the {n(sum(x['systems'] for x in other))} active systems that are not community systems, it records one in five years at {n(sum(x['in_five_years'] for x in other))}.",
        [] if EPA_RUNS else ['surveys', 'surveys, five years allowed', 'surveys, surface water', 'surveys, outstanding performance'], ['quarter', 'drinking water data'] + own_words,
        [YREC[p] for p in NOT5] + [SREC[p] for p in NOT5] if NOT5 else [NREC[('own_program', t)] for t in KIND3], len(NOT5) or 1, f'active community water systems with no complete survey on record since {back(QEND, 5)}' if NOT5 else f"group of water systems (the statement counts {n(c5['systems'])} community systems)",
        (["the federal rule for states on a survey every three or five years is not quoted, because EPA runs this drinking water program itself"] if EPA_RUNS else
         ['the rule for states is a survey every three years for community systems, with five years allowed for some, and every five years for the others', "EPA's file does not say which community systems a state allows five years, so no system is said to be past its own limit"])
        + ["a blank in EPA's file does not show that no survey was done; the primacy agency's own system may hold surveys EPA's file does not", f'the three and five years run back from {QEND}, the last day of the fiscal quarter the file covers']
        + ([f"EPA's file holds surveys dated after {QEND}, the latest one on record at {pl(late_n, 'active system')} here; they are counted and the dates are kept as EPA prints them"] if late_n else []) + own_note,
        ["surveys the primacy agency holds that EPA's file does not", 'which community systems are allowed five years between surveys', 'what any survey found'], {**{t: Y['own_program'][t] for t in KIND3}, 'community_none_recorded_first_reported_in_three_years': new_n})

# reports ---------------------------------------------------------------------------------------------------------
TITLE = f"{WHERE}: water permits and drinking water, from EPA's own records"
run_words = {'State': 'state', 'Territory': 'territory', 'Tribal': 'Navajo Nation'}[kind]
permit_program = {True: f"{THE} has an authorized permit program, by EPA's table.", False: f"{THE} has no authorized permit program, by EPA's table: EPA issues the permits.", None: "EPA's table of authorized programs has no row for the Navajo Nation; the issuer shown is the one in each permit record."}[authorized]
permit_program = permit_program[0].upper() + permit_program[1:]
water_program = (f"EPA runs the drinking water program in {THE} itself. {QW_('EPA primacy')}" if EPA_RUNS else f"The Navajo Nation runs its own drinking water program. {QW_('EPA primacy')}" if PLACE == 'NN' else f"EPA's file names {THE} as the primacy agency for {n(len(OWN))} water systems.")
syn = [f'# {TITLE}', '',
       f"Scope: two subjects, kept apart. Individual discharge permits with permit numbers beginning {PLACE}, with the visits and formal enforcement actions under them, from EPA's permit file of {AS_OF}; and public drinking water systems, with their complete sanitary surveys, from EPA's drinking water file for {QW}. {D('permits')} {D('systems')}",
       f"Method: EPA's files are the national copy; no state or territorial system was read. Every status word is EPA's. The count was fixed in an answer key before this packet was built. {Gt('G01')} {D('extract')}", '', '## At a glance', '']
syn += [f"- {FND[k]['title']}. {F(k)}" for k in ORDER] or [f"- No count in this packet is above zero. {D('permits')}"]
for k, have, words in (('F01', BY['ADC'], 'No individual permit is marked Administratively Continued'), ('F02', BY['EXP'], 'No individual permit is marked Expired'), ('F04', U['violations'], f'No health-based violation is marked Unaddressed at an active system under primacy code {PLACE}'),
                       ('F05', A['violations'], f'No health-based violation is marked Addressed at an active system under primacy code {PLACE}')):
    if not have:
        syn.append(f"- {words}. {D('permits') if k < 'F03' else D('violations')}")
syn += ['', '## Who holds the duty', '', f"- Permits: {permit_program} {D('authority')}"]
if PAST:
    syn.append(f"- Of the permits past their end date: {duty_permits(PAST)}. {D('permits')}")
syn += [f"- Drinking water: {water_program} {D('systems')}"]
if LISTED or TIED:
    syn.append(f"- {region_words(LISTED + list(TIED))} for the systems EPA runs directly. {D('systems')} {D('geo')}")
syn += ['', '## How to read the words', '',
        f"- Continued and Expired are two of EPA's status words for a permit past its end date. They are counted side by side and never merged, and neither is said to mean that a permit is, or is not, still in force. {QW_('permit status')} {Gt('G02')} {Gt('G04')}",
        f"- Unaddressed does not say that nothing was done, only that EPA's drinking water file links no formal action to the violation. {QW_('Unaddressed')} {Gt('G05')}",
        f"- Three groups of water systems are never added together: those under primacy code {PLACE}, those EPA runs and lists here, and those EPA runs and does not list here. {D('systems')} {D('geo')}",
        f"- A blank in EPA's file is not proof that nobody went. The agencies' own records may hold visits, actions and surveys that EPA's file does not. {Gt('G09')}",
        f"- A visit, an action or a survey is a date in a file. Nothing here says that one was caused by an end date or a violation, or that it settled one. {D('inspections')} {D('formal_actions')} {D('surveys')}",
        '', "## What public files can't show", ''] + [f"- {next(g['required_item'] for g in b.gaps if g['gap_id'] == GID[k])} {Gt(k)}" for k in sorted(GID)] + ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', f"## Discharge permits: the record in numbers (EPA's file of {AS_OF})", '', f"_Permit numbers beginning {PLACE}, current version, individual permits only. {permit_program} {D('permits')} {D('authority')}_", '',
       f"| What | Value | How counted | Source {D('permits')} |", '|---|---|---|---|',
       f"| Individual permits, every status | {n(P['individual'])} | PERMIT_TYPE_CODE NPD, VERSION_NMBR 0 | {D('permits')} |",
       f"| Marked Effective or Administratively Continued | {n(P['in_force'])} | {issuers(P['in_force_by_issuer_code']) or 'none'} | {D('permits')} {QW_('permit status')} |",
       f"| Marked Administratively Continued | {n(P['continued'])} | {issuers(P['continued_by_issuer_code']) or 'none'} | {D('permits')} |",
       f"| Marked Expired | {n(X['permits'])} | {issuers(X['by_issuer_code']) or 'none'} | {D('permits')} |",
       f"| Continued, five whole years or more past the end date | {n(P['five_years_or_more'])} | from EXPIRATION_DATE to {AS_OF} | {D('permits')} |",
       f"| Expired, five whole years or more past the end date | {n(X['five_years_or_more'])} | from EXPIRATION_DATE to {AS_OF} | {D('permits')} |",
       f"| Continued, at major facilities | {n(P['continued_majors'])} | MAJOR_MINOR_STATUS_FLAG M | {D('permits')} |", f"| Expired, at major facilities | {n(X['majors'])} | MAJOR_MINOR_STATUS_FLAG M | {D('permits')} |",
       f"| Continued, at facilities EPA types as Tribal Government | {n(P['continued_at_tribal_facility_type'])} | FACILITY_TYPE_CODE TRB | {D('facilities')} |",
       f"| Marked Effective although the end date has passed | {n(len(STILL_EFF))} | {', '.join(STILL_EFF) or 'none'} | {D('permits')} |",
       f"| Effective or Continued, with a facility row in another state | {n(len(AWAY))} | the first two characters of a permit number are not always the facility's state | {D('facilities')} |",
       '', "### By EPA's status", '', f"| EPA status | EPA's words | Individual permits | Source {D('permits')} |", '|---|---|---|---|']
rec += [f"| {c} | {STATUS[c]} | {n(k)} | {D('permits')} |" for c, k in P['by_status'].items()]
rec += ['', '### Past the end date, by whole years', '', f"| Whole years past the end date on {AS_OF} | Marked Continued | Marked Expired | Source {D('permits')} |", '|---|---|---|---|']
rec += [f"| {w} | {n(P['continued_by_years_past_end_date'][k])} | {n(X['by_years_past_end_date'][k])} | {D('permits')} |" for k, w, *_ in SPANS]
if IREC:
    rec += ['', '### By issuer', '', f"_EPA's dictionary page says what the issuer code is for, not what each code stands for. {QW_('issuer code')} The column 'EPA's file names' shows what the ISSUING_AGENCY column holds most often on the same rows. {D('permits')} {D('dict_npdes')}_", '',
            f"| Issuer code | Read as | EPA's file names | Effective | Continued | Expired | Continued or Expired, more than 180 days past | Record {D('permits')} |", '|---|---|---|---|---|---|---|---|']
    for c in IREC:
        top = '; '.join(f'{cell(k)} ({n(v)})' for k, v in sorted(AGENCY_SAYS[c].items(), key=lambda x: (-x[1], x[0]))[:3])
        rec.append(f"| {c} | {ISSUER[c]} | {top} | {n(by_who(BY['EFF']).get(c, 0))} | {n(by_who(BY['ADC']).get(c, 0))} | {n(by_who(BY['EXP']).get(c, 0))} | {n(by_who(late(PAST)).get(c, 0))} | {R(IREC[c])} |")
    rec += ['', "### By number series", '', f"_The first four characters of the permit number, for permits marked Effective, Continued or Expired. What a series means is not in EPA's file. {D('permits')}_", '', f"| Number begins | Permits | Source {D('permits')} |", '|---|---|---|']
    rec += [f"| {c} | {n(k)} | {D('permits')} |" for c, k in P['effective_continued_and_expired_by_number_series'].items()]
usd = lambda x: f'${x:,.2f}'.replace('.00', '')
amount = lambda s_: usd(float(s_)) if s_ else '(blank)'
LEAD = {'S': 'the state', 'E': 'EPA'}
if set(V['by_lead']) - set(LEAD) or set(AF['by_agency']) - {'State', 'EPA'}:
    raise bc.BuildError('a visit led, or an action taken, by an agency this builder does not know')
note_line = (f"EPA's page of known data problems has a note on this place's permit data that bears on these counts, quoted in report 02. {D('known_problems')}" if PLACE_NOTES else
             f"EPA's page of known data problems has an entry for this place, about {OTHER_NOTES[PLACE]}. {D('known_problems')}" if PLACE in OTHER_NOTES else f"EPA's page of known data problems has no entry for this place. {D('known_problems')}")
rec += ['', '## Visits at the permits', '',
        f"_From the same permit file. A visit is an inspection EPA's file records, whatever its type, dated by its end date. Visits whose type ends (IU) are to industrial users that send waste to a sewage plant, not to the permit holder, and are left out of every count. "
        f"A blank means none recorded in EPA's file. {D('inspections')} {QW_('visit date')} {Gt('G09')} {Gt('G12')}_", '',
        f"| Individual permits | Permits | Visit in the last year | In two years | In five years | No visit recorded | Only visits without a usable date | Source {D('inspections')} |", '|---|---|---|---|---|---|---|---|']
for words, x in [('In force, major facilities', V['majors'])] + [(f'In force, major facilities, {ISSUER[c]} ({c})', x) for c, x in V['majors_by_issuer_code'].items()] + [('In force, not major facilities', V['not_majors']), ('Marked Expired, major facilities (never added to the lines above)', V['majors_marked_expired'])]:
    rec.append(f"| {words} | {n(x['permits'])} | {n(x['visited_in_last_year'])} | {n(x['visited_in_last_2_years'])} | {n(x['visited_in_last_5_years'])} | {n(x['no_visit_recorded'])} | {n(x['only_visits_without_a_usable_date'])} | {D('inspections')} {F('F10')} |")
rec += ['', f"- At the permits in force EPA's file holds {pl(V['distinct_visits'], 'distinct visit')}, at {n(V['permits_with_a_visit_recorded'])} of the {n(len(FORCE))} permits: " + ', '.join(f'{n(k)} led by {LEAD[c]}' for c, k in V['by_lead'].items()) + (f". The latest is dated {V['latest_visit']}" if V['latest_visit'] else '') + f". {D('inspections')}"]
if V['visits_without_a_usable_date']:
    rec.append(f"- {pl(V['visits_without_a_usable_date'], 'visit')} {has_have(V['visits_without_a_usable_date'])} a date that is blank or earlier than {PROGRAM_BEGAN}, the day the permit program became law. EPA's date is kept as printed and never corrected, and such a visit is placed in no time window. {D('inspections')}")
rec += [f'- {note_line}', '', '## Formal enforcement actions at the permits in force', '', f"| What | Value | How counted | Source {D('formal_actions')} |", '|---|---|---|---|',
        f"| Formal actions | {n(AF['distinct_actions'])} | distinct ACTIVITY_ID, all years in the file; by agency: {'; '.join(f'{c} {n(k)}' for c, k in AF['by_agency'].items()) or 'none'} | {D('formal_actions')} |",
        f"| Formal actions without a date | {n(AF['actions_without_a_date'])} | never placed in a time window or after an end date | {D('formal_actions')} |",
        f"| Permits with at least one | {n(AF['permits_with_an_action'])} | of the {n(len(FORCE))} in force | {D('formal_actions')} |",
        f"| Permits with one in the last five years | {n(AF['permits_with_an_action_in_last_5_years'])} | dated {back(as_of, 5)} or later | {D('formal_actions')} |",
        f"| Federal penalties | {usd(AF['federal_penalties_each_action_once'])} | assessed or agreed to; each action once | {D('formal_actions')} {QW_('penalty data')} |",
        f"| State or local penalties | {usd(AF['state_local_penalties_each_action_once'])} | assessed or agreed to; each action once; never added to the line above | {D('formal_actions')} {QW_('penalty data')} |"]
if AF['distinct_actions']:
    rec += ['', f"### Kinds of formal action, in EPA's words", '', f"_One action can name more than one kind ({n(AF['actions_naming_more_than_one_type'])} here {'does' if AF['actions_naming_more_than_one_type'] == 1 else 'do'}), so the lines can add up to more than the number of actions. {D('formal_actions')}_", '', f"| Kind | Actions naming it | Source {D('formal_actions')} |", '|---|---|---|']
    rec += [f"| {cell(c)} | {n(k)} | {D('formal_actions')} |" for c, k in AF['actions_naming_each_type'].items()]
rec += ['', f"## EPA's own backlog reports (a different date: data as of {REPORTED})", '']
if LINE:
    rec += [f"| EPA's report | Universe | Backlogged | Percent, as EPA prints it | Record {D('status_page')} |", '|---|---|---|---|---|']
    rec += [f"| {'State-issued' if dk == 'report_state' else 'EPA-issued'} existing individual permits | {n(x['universe'])} | {n(x['backlogged'])} | {x['percent']} | {R(BREC[dk])} [Q:{S(x['q'])}] {D(dk)} |" for dk, x in LINE.items()]
else:
    rec.append(f"- Neither report lists a figure for {THE}. {D('report_state')} {D('report_epa')}")
rec += ['', f"## Drinking water: the record in numbers (EPA's file for {QW})", '', f"_Each column is a separate group and they are never added together. {water_program} A violation is one distinct pair of system ID and violation ID. {D('systems')} {D('violations')} {D('geo')}_", '',
        f"| What | Under primacy code {PLACE} | EPA-run, listed here | EPA-run, not listed here | Source {D('systems')} |", '|---|---|---|---|---|']
tri = lambda f_: ' | '.join(str(f_(W[k])) for k in ('own_program', 'epa_listed', 'epa_tied'))
types = lambda t, c, names: '; '.join(f"{names.get(x, x) or '(blank)'} {n(k)}" for x, k in t[c].items()) or 'none'
rec += [f"| Water systems, active or not | {tri(lambda t: n(t['systems']))} | {D('systems')} |", f"| Active | {tri(lambda t: n(t['active']))} | {D('systems')} |",
        f"| Active, by EPA system type | {tri(lambda t: types(t, 'active_by_type', CODES['PWS_TYPE_CODE']))} | {D('systems')} {D('codes')} |", f"| Active, by EPA owner type | {tri(lambda t: types(t, 'active_by_owner_type', CODES['OWNER_TYPE_CODE']))} | {D('systems')} {D('codes')} |",
        f"| EPA's population estimates for the active systems, added up (a sum of estimates; one household can be in more than one) | {tri(lambda t: n(t['active_population_estimates_summed']))} | {D('systems')} {QW_('population')} |"]
rec += [f"| Health-based violations at active systems: {s} | {tri(lambda t, s=s: n(t['active_health_based_by_status'].get(s, 0)))} | {' '.join(R(CREC[(gk, s)]) for gk in GR if (gk, s) in CREC)} |" for s in STATUSES]
rec += [f"| Unaddressed: active systems | {tri(lambda t: n(t['unaddressed']['systems']))} | {D('violations')} |", f"| Unaddressed: with a public-notice violation linked | {tri(lambda t: n(t['unaddressed']['with_linked_public_notice_violation']))} | {D('pn')} |",
        f"| Addressed: active systems | {tri(lambda t: n(t['addressed']['systems']))} | {D('violations')} |", f"| Active systems with both an Unaddressed and an Addressed violation | {tri(lambda t: n(t['systems_in_both']))} | {D('violations')} |"]
ACT = {'A': 'Active', 'I': 'Inactive', 'N': 'Changed from public to non-public', 'M': 'Merged with another system', 'P': 'Potential future system to be regulated'}
if any(f'{c} - {w}' not in TXT['dict_sdwa'] for c, w in ACT.items()):
    raise bc.BuildError("EPA's activity words are not the ones typed here")
own_type = lambda p: CODES['OWNER_TYPE_CODE'].get(SYS[p]['OWNER_TYPE_CODE'], '(blank)')
for gk, head_ in (('epa_listed', f"## Water systems EPA runs directly and lists as serving {THE}"), ('epa_tied', f"## Water systems EPA runs directly and does not list as serving {THE}")):
    g = GR[gk]
    if g.all:
        rec += ['', head_, '', f"_All {n(len(g.all))}, active or not, in system ID order, as EPA's file names them. 'Tied by' says why a system is here. {D('systems')} {D('geo')}_", '',
                f"| System ID | Name as EPA prints it | EPA activity | EPA owner type | State served, as EPA lists it | Tribe code, in EPA's words | Tied by | Record {D('systems')} |", '|---|---|---|---|---|---|---|---|']
        rec += [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {ACT[SYS[p]['PWS_ACTIVITY_CODE']]} | {own_type(p)} | {', '.join(sorted(SERVES[p])) or '(blank)'} | {'; '.join(cell(CODES['TRIBAL_CODE'].get(c, '(not in the code list)')) + ' (' + c + ')' for c in sorted(TRIBE[p])) or '(none)'} | "
                f"{'state served' if gk == 'epa_listed' else TIED[p]} | {R(SREC[p])} {R(GREC[p])} |" for p in g.all]
rec += ['', f"## Complete sanitary surveys at active systems (EPA's file for {QW})", '',
        f"_A complete sanitary survey is a site visit EPA codes SNSV. Three years runs back to {back(QEND, 3)} and five years to {back(QEND, 5)}, counted from {QEND}, the last day of the quarter the file covers. The three groups are kept apart and never added together. {D('surveys')} {QW_('quarter')} {Gt('G09')} {Gt('G11')}_", '',
        f"| Active systems | EPA system type | Systems | Complete survey in three years | In five years | Latest is older than five years | None recorded | Record {D('surveys')} |", '|---|---|---|---|---|---|---|---|']
for gk, words in (('own_program', f'Under primacy code {PLACE}'), ('epa_listed', 'EPA-run, listed here'), ('epa_tied', 'EPA-run, not listed here')):
    if GR[gk].all:
        rec += [f"| {words} | {CODES['PWS_TYPE_CODE'][t]} ({t}) | {n(x['systems'])} | {n(x['in_three_years'])} | {n(x['in_five_years'])} | {n(x['latest_is_older_than_five_years'])} | {n(x['none_recorded'])} | {R(NREC[(gk, t)])} |" for t in KIND3 for x in [Y[gk][t]]]
if any(x[t]['only_surveys_without_a_date'] for x in Y.values() for t in KIND3):
    raise bc.BuildError('a system whose only survey has no date: the table has no column for it')
late_all = sum(x['systems_whose_latest_survey_is_dated_after_the_quarter'] for x in Y.values())
if late_all:
    rec += ['', f"- At {pl(late_all, 'active system')} the latest survey on record is dated after {QEND}, the last day of the quarter. Those surveys are counted, and EPA's dates are kept. {D('surveys')}"]
if LISTED or TIED:
    rec += ['', f"- The three and five years are written for state programs. They are not applied here to the systems EPA runs directly, whose counts are shown as counts only. {D('cfr_142_16')} {D('surveys')}"]
rec += ['', f"## Federal drinking water orders (EPA's case file of {CASES})", '', f"_Looked up for every active system in this packet with an Unaddressed health-based violation, by EPA facility ID and never by name. {D('cases')} {D('search_ids')}_", '',
        f"| What | Under primacy code {PLACE} | EPA-run, listed here | EPA-run, not listed here | Source {D('cases')} |", '|---|---|---|---|---|']
fo = lambda x: tri(lambda t: n(t['federal_orders'][x]))
rec += [f"| {w} | {fo(x)} | {d_} |" for w, x, d_ in (('Systems looked up', 'systems_checked', D('search_ids')), ('Systems with an order', 'systems_with_an_order', D('case_facilities')), ('Orders', 'distinct_orders', D('cases')),
        ('System and order pairs dated before every listed violation began', 'pairs_dated_before_every_listed_violation_began', D('case_milestones')), ('Pairs dated on or after the first listed violation began', 'pairs_dated_on_or_after_the_first_listed_violation_began', D('case_milestones')),
        ("Orders for which EPA's file gives no summary", 'orders_without_a_summary', D('cases')), ('Systems with an order whose EPA facility ID is shared with another water system', 'systems_whose_facility_id_is_shared', D('search_ids')),
        ('Drinking water order cases left out because the file gives no single final order date', 'order_cases_without_one_final_date', D('case_milestones')))]
rec += ['', '## Which edition prints what', '', f"- Everything in this version is public: each finding rests on more than one official record. {D('permits')} {D('systems')}",
        f"- Permits and water systems EPA marks as tribal are listed like every other, as EPA's file names them{', except where a name is left out, as said below' if LEFT or LEFT_S else ''}. Nothing here is text from a tribe's own pages, so nothing here waits for a council. {D('facilities')} {D('systems')}",
        f"- A water system's organization and administrative contact name are printed as EPA's file prints them{', except where a name is left out, as said below' if LEFT_S else ''}. The contact's e-mail, phone, fax and street address were not cut from EPA's file. {D('systems')} {D('extract')}",
        f"- EPA's summary of an order can hold a water system's own mailing address, and it is printed as EPA wrote it. An e-mail address in a summary is left out and marked. {D('cases')}"]
if LEFT:
    one, unc, some = LO['held_for_one_home'], LO['not_clear'], LO['permits']
    why = (f"{'It is' if some == 1 else 'They are'} held for one home." if not unc else '') + (f"{n(one)} {'is' if one == 1 else 'are'} held for one home. " if one and unc else '') + (
        f"At {n(unc) if one or some > 1 else 'it'} EPA's file does not show whether the name is a private person's or a business's, so it is left out until that is known." if unc else '')
    rec += [f"- At {n(some)} of the permits in this packet a name is left out, because only the system side is named here: agencies, companies and facilities, and people EPA names together with them. {why} The words {NAME_OUT} stand in its place, and in place of a facility name that holds a "
            f"person's name or a home address. The permit number leads to EPA's own public record. Every count includes these permits. {D('names')} {D('permits')}",
            f"- EPA's file has no field that says a permit holder is a private person, so the list is a judgment made by reading the names. {D('names')}"]
if LEFT_S:
    some = len(LEFT_S)
    rec += [f"- At {n(some)} of the water systems in this packet the name, the organization and the contact are left out, because EPA's file does not show whether the name is a private person's. The words {NAME_OUT} stand in their place. "
            f"The system number leads to EPA's own public record. Every count includes {'this system' if some == 1 else 'these systems'}. {D('system_names')} {D('systems')}"]
rec += ['', '## Sources', '']
size = {b.doc_by_key[k]: os.path.getsize(p) for k, p in b.doc_paths.items()}
rec += [f"- {x['file_name']}: {x['doc_type']}; {x['source_party']}; {x['release']}; {x['source_url']}; {size[x['doc_id']]:,} bytes; sha256 {x['doc_id']} [D:{S(x['doc_id'])}]" for x in sorted(b.documents, key=lambda x: x['file_name'])]

fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {D('permits')} {D('violations')} |", '|---|---|---|---|---|---|']
fin += [f"| {FND[k]['title']} | {how_many(k)} | found | Documented anomaly | {FND[k]['duty']} | {F(k)} |" for k in ORDER]
fin += ['', '## How each label is given', '', f"- Found: {bc.STATUS_RULE['found']}. {D('extract')}", f"- Documented anomaly: {bc.KIND_RULE['documented_anomaly']}. {D('extract')}"]
if not ORDER:
    fin.append(f"- No count is above zero, so there is no finding. {D('permits')}")
cap = lambda s: s[0].upper() + s[1:] + ('' if s.endswith('.') else '.')


def head(k):
    x = FND[k]
    out = ['', f"## {x['title']}", '', f"Computed from EPA's files and checked. Duty-holder: {x['duty']}. {F(k)}", '', f"{x['statement']} {F(k)}"]
    if x['laws']:
        out += ['', '### What the law says', ''] + [f"- \"{printed(LAW[q][1], LAW[q][2])}\" {LAW[q][0]}; {LAW[q][3]}, read {READ} {QL(q)} [L:{LAW[q][0]}] {F(k)}" for q in x['laws']]
    return out + ['', "### EPA's own words for the terms used", ''] + [f"- \"{printed(WORDS[q][0], WORDS[q][2])}\" {WORDS[q][3]}, {WORDS[q][1]} {QW_(q)} {F(k)}" for q in x['words']]


def tail(k):
    return ['', '### How to read this', ''] + [f'- {cap(x)} {F(k)}' for x in FND[k]['notes']] + ['', "### What these files can't show", ''] + [f'- {cap(x)} {F(k)}' for x in FND[k]['not_shown']]


def permit_table(k, ps):
    out = ['', f'### The permits, in number order', ''] + ([f"_{NAME_OUT} stands in place of a private person's name, or one that may be, and of a home address. The permit number leads to EPA's own record. {D('names')} {F(k)}_", ''] if set(ps) & set(LEFT) else []) + [f"| Permit | Name as EPA prints it | Facility, city, state | Issuer code | Major facility | End date | Whole years past | Record {F(k)} |", '|---|---|---|---|---|---|---|---|']
    return out + [f"| {p} | {cell(PER[p]['PERMIT_NAME'])} | {cell(', '.join(x for x in (FAC[p]['FACILITY_NAME'], FAC[p]['CITY'], FAC[p]['STATE_CODE']) if x))} | {who(p)} | {yes(major(p))} | {ends(p).isoformat()} | {whole_years(p)} | {R(PREC[p])} {R(FREC[p])} {F(k)} |" for p in ps]


def system_table(k, g, s):
    per = collections.Counter(x[0] for x in g.open[s])
    out = ['', f'### The systems with a violation marked {s}, as EPA lists them', '', f"| System ID | Name as EPA prints it | EPA system type | EPA owner type | EPA's population estimate | Organization and administrative contact, as EPA lists them | {s} violations | Record {F(k)} |", '|---|---|---|---|---|---|---|---|']
    for p in g.at[s]:
        org, adm = cell(SYS[p]['ORG_NAME']) or '(organization blank)', cell(SYS[p]['ADMIN_NAME']) or '(contact blank)'
        out.append(f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {CODES['PWS_TYPE_CODE'][SYS[p]['PWS_TYPE_CODE']]} | {own_type(p)} | {n(int(SYS[p]['POPULATION_SERVED_COUNT'] or 0))} | {org if org == adm else org + '; ' + adm} | {per[p]} | {R(SREC[p])} {F(k)} |")
    return out


def survey_table(k, gk):
    """Whether a system with a violation marked Unaddressed has been surveyed since the first one listed began."""
    out = ['', '### Complete sanitary surveys at the systems with a violation marked Unaddressed', '', f"| System ID | Name as EPA prints it | First listed violation began | Latest complete survey | Dated after that | Record {F(k)} |", '|---|---|---|---|---|---|']
    return out + [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {FIRST_OPEN[gk][p].isoformat()} | {survey_words(p)} | {yes(survey_after(gk, p))} | {R(YREC[p])} {F(k)} |" for p in GR[gk].at['Unaddressed']]


def violation_table(k, g, s):
    out = ['', f'### The violations marked {s}, as EPA records them', '', f"| System ID | Violation ID | Rule | Violation, in EPA's words | Period began | Enforcement actions EPA's file links | {'Every formal action dated before the period began | ' if s == 'Addressed' else ''}Public-notice violation linked | Record {F(k)} |",
           '|---|---|---|---|---|---|---|---|' + ('---|' if s == 'Addressed' else '')]
    for x in g.open[s]:
        v = VIO[x]
        acts = '; '.join(f"{iso(a[0])} {cell(CODES['ENFORCEMENT_ACTION_TYPE_CODE'].get(a[2], 'type ' + a[2]))}, {a[3]}" for a in acts_of(x)) or 'none'
        out.append(f"| {x[0]} | {x[1]} | {cell(CODES['RULE_CODE'].get(v['RULE_CODE'], 'code ' + v['RULE_CODE']))} | {cell(CODES['VIOLATION_CODE'].get(v['VIOLATION_CODE'], 'code'))} ({v['VIOLATION_CODE']}) | {iso(v['COMPL_PER_BEGIN_DATE'])} | {acts} | "
                   f"{b.rec_by_id[VREC[x]]['fields']['Every Linked Formal Action Is Dated Before The Period Began'] + ' | ' if s == 'Addressed' else ''}{yes(PN.get(x))} | {R(VREC[x])} {F(k)} |")
    return out


for k, ps in (('F01', BY['ADC']), ('F02', BY['EXP'])):
    if k in FND:
        fin += head(k) + permit_table(k, ps) + tail(k)
if 'F03' in FND:
    fin += head('F03') + ['', '### The two dates side by side', '', f"| Issuer | EPA's report ({REPORTED}): backlogged of universe | EPA's printed percentage | The file ({AS_OF}): marked Effective, Continued or Expired | Of those, Continued or Expired and more than 180 days past | Record {F('F03')} |", '|---|---|---|---|---|---|']
    for c in sorted(set(IREC) | {x for dk, x in (('report_state', 'ST6'), ('report_epa', 'EP6')) if dk in LINE}, reverse=True):
        dk = {'ST6': 'report_state', 'EP6': 'report_epa'}.get(c); x = LINE.get(dk)
        fin.append(f"| {ISSUER[c]} | {n(x['backlogged']) + ' of ' + n(x['universe']) if x else 'none listed'} | {x['percent'] if x else 'none listed'} | {n(file_all.get(c, 0))} | {n(file_late.get(c, 0))} | {' '.join(R(y[z]) for y, z in ((BREC, dk), (IREC, c)) if z in y)} {F('F03')} |")
    fin += tail('F03')
for k, s in (('F04', 'Unaddressed'), ('F05', 'Addressed')):
    if k in FND:
        fin += head(k) + system_table(k, o_, s) + violation_table(k, o_, s) + (survey_table(k, 'own_program') if s == 'Unaddressed' else []) + tail(k)
if 'F06' in FND:
    fin += head('F06') + ['', '### What the record shows', '', f"| EPA's status | Health-based violations at active systems | Record {F('F06')} |", '|---|---|---|'] + [f"| {s} | {n(o_.status.get(s, 0))} | {R(CREC[('own_program', s)])} {F('F06')} |" for s in STATUSES] + tail('F06')
for k, gk in (('F07', 'epa_listed'), ('F08', 'epa_tied')):
    if k in FND:
        fin += head(k) + ['', f"- All {n(len(GR[gk].all))} are listed by name in report 01{', each with what ties it here' if k == 'F08' else ''}. {D('systems')} {F(k)}"]
        for s in ('Unaddressed', 'Addressed'):
            if GR[gk].open[s]:
                fin += system_table(k, GR[gk], s) + violation_table(k, GR[gk], s) + (survey_table(k, gk) if s == 'Unaddressed' else [])
        fin += tail(k)
if 'F09' in FND:
    fin += head('F09')
    for flag, h_ in ((True, 'Dated before every listed violation at the system began'), (False, 'Dated on or after the first listed violation at the system began')):
        part = [x for x in ALL_O if x[5] == flag]
        fin += ['', f'### {h_}', '']
        if not part:
            fin.append(f"- None. {F('F09')}"); continue
        fin += [f"| System ID | Name as EPA prints it | Group | EPA case number | Final order date | First listed violation began | EPA's order type | EPA's case status | Systems sharing the facility ID | Record {F('F09')} |", '|---|---|---|---|---|---|---|---|---|---|']
        gw = {'own_program': f'primacy code {PLACE}', 'epa_listed': 'EPA-run, listed here', 'epa_tied': 'EPA-run, not listed here'}
        fin += [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {gw[gk]} | {CASE[c]['CASE_NUMBER']} | {d_.isoformat()} | {first.isoformat()} | {'; '.join(sorted(KIND[c]))} | {cell(CASE[c]['ACTIVITY_STATUS_DESC'])} | {SAME_ID[FACILITY[p]]} | {R(OREC[(p, c)])} {F('F09')} |" for gk, p, c, d_, first, _ in part]
    fin += ['', "### EPA's own summary of each order", '']
    for c in sorted({x[2] for x in ALL_O}, key=lambda c: CASE[c]['CASE_NUMBER']):
        fin.append(f"- {CASE[c]['CASE_NUMBER']}: " + (f"\"{SUMMARY[c]}\" [Q:{S(SUMQ[c])}]" if c in SUMQ else "EPA's file gives no summary.") + f" {F('F09')}")
    fin += tail('F09')


def latest_kind(p):
    """The kinds of visit on the latest usable date, in EPA's words, with who led them."""
    return '; '.join(sorted({f"{cell(r['COMP_MONITOR_TYPE_DESC'])} ({'state' if r['STATE_EPA_FLAG'] == 'S' else 'EPA'})" for r in OWNV[p] if LASTV[p] and usable(r['ACTUAL_END_DATE']) == LASTV[p]})) or '(none)'


fin += head('F10') + ['', '### The major permits in force, in number order', '', f"_With the latest visit EPA's file records at each. Visits to industrial users are left out. {D('inspections')} {D('permits')}_", '',
                      f"| Permit | Name as EPA prints it | Issuer code | Latest visit | Kind of visit on that date and who led it | In the last year | In two years | Record {F('F10')} |", '|---|---|---|---|---|---|---|---|']
fin += [f"| {p} | {cell(PER[p]['PERMIT_NAME'])} | {who(p)} | {visit_words(p)} | {latest_kind(p)} | {yes(seen_in(p, 1))} | {yes(seen_in(p, 2))} | {R(WREC[p])} {F('F10')} |" for p in MAJ] + tail('F10')
if 'F11' in FND:
    unseen, acted = [p for p in PAST if not seen_since(p)], [p for p in PAST if since(p)]
    fin += head('F11') + ['', '### The permits with no visit recorded since the end date', '']
    if unseen:
        fin += [f"_In permit number order. The latest visit is the latest of any date in EPA's file. {D('inspections')} {D('formal_actions')} {D('permits')}_", '',
                f"| Permit | Name as EPA prints it | EPA status | Issuer code | Major facility | End date | Whole years past | Latest visit in EPA's file | Formal action since the end date | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|---|---|']
        fin += [f"| {p} | {cell(PER[p]['PERMIT_NAME'])} | {st(p)} | {who(p)} | {yes(major(p))} | {ends(p).isoformat()} | {whole_years(p)} | {visit_words(p)} | {yes(since(p))} | {R(WREC[p])} {R(AREC[p])} {F('F11')} |" for p in unseen]
    else:
        fin.append(f"- None. {F('F11')}")
    fin += ['', '### The formal enforcement actions dated after the end date', '']
    if acted:
        fin += [f"_In permit number order, then by date. An action that names several permits is on the line of each, with the same amount: amounts here are not to be added up. A blank is EPA's blank and is not read as zero. {D('formal_actions')}_", '',
                f"| Permit | EPA status | End date | Date of the action | Kind of action, in EPA's words | Agency | Federal penalty | State or local penalty | EPA's action ID | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|---|---|']
        for p in acted:
            by_id = collections.defaultdict(list)
            for r in since(p):
                by_id[(day(r['SETTLEMENT_ENTERED_DATE']), r['ACTIVITY_ID'])].append(r)
            for (d_, a), rs in sorted(by_id.items()):
                fin.append(f"| {p} | {st(p)} | {ends(p).isoformat()} | {d_.isoformat()} | {'; '.join(sorted({cell(r['ENF_TYPE_DESC']) for r in rs}))} | {rs[0]['AGENCY']} | {amount(rs[0]['FED_PENALTY_ASSESSED_AMT'])} | {amount(rs[0]['STATE_LOCAL_PENALTY_AMT'])} | {a} | {R(AREC[p])} {F('F11')} |")
    else:
        fin.append(f"- None. {F('F11')}")
    fin += ['', f"- Every visit and every formal action at each permit marked Effective, Continued or Expired is in the bundle's records. {D('inspections')} {D('formal_actions')} {F('F11')}"] + tail('F11')
fin += head('F12')
if NOT5:
    fin += ['', f'### The community systems with no complete survey on record since {back(QEND, 5)}', '', f"| System ID | Name as EPA prints it | EPA's population estimate | First reported to EPA | Latest complete survey | Record {F('F12')} |", '|---|---|---|---|---|---|']
    fin += [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {n(int(SYS[p]['POPULATION_SERVED_COUNT'] or 0))} | {iso(SYS[p]['FIRST_REPORTED_DATE']) or '(blank)'} | {survey_words(p)} | {R(YREC[p])} {R(SREC[p])} {F('F12')} |" for p in NOT5]
fin += tail('F12')

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for k in sorted(GID):
    x = next(g for g in b.gaps if g['gap_id'] == GID[k])
    gap.append(f"- {x['required_item']} Why it matters: {x['why_required']}. Holds back: {x['blocks']}. Would come from: {x['where_it_usually_comes_from']}. {Gt(k)}")
gap += ['', '## Conflicts between documents', '']
if APART:
    gap.append(f"- EPA's report for {REPORTED} counts {n(E['state_issued'][0])} state-issued existing individual permits; EPA's file of {AS_OF} holds {n(in_file)} marked Effective, Continued or Expired. Both are EPA's. Both are printed, neither is corrected, and no reason is given. {D('report_state')} {D('permits')} {F('F03')}")
if EPA_RUNS:
    gap.append(f"- EPA's drinking water file labels the primacy type for {PLACE} '{kind}', and EPA's own page says EPA has primacy there. This packet names EPA. {D('systems')} {D('faqs')} {QW_('EPA primacy')}")
if authorized:
    gap.append(f"- How often a major discharger is to be inspected: the federal rule for state programs says at least annually, and EPA's 2014 strategy sets a goal of a comprehensive inspection every two years, or three for some. Both are printed and neither is chosen. {QL('yearly visits, majors')} {QW_('inspection goal')} {F('F10')}")
gap.append(f"- No {'other ' if APART or EPA_RUNS or authorized else ''}conflict between two documents is recorded. {D('permits')} {D('systems')}")
pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address and sha256. The rule for choosing rows, and the sha256 of each whole EPA file, are in EXTRACT_MANIFEST.json. {D('extract')}",
      f"- The answer key (US_EPA_WATER_KEY) was counted twice with separate code, and its counts were committed before the pages that state them were built. {D('permits')} {D('systems')}",
      f"- A permit: take its row with VERSION_NMBR 0 in ICIS_PERMITS and read PERMIT_STATUS_CODE, AGENCY_TYPE_CODE and EXPIRATION_DATE. {D('permits')}",
      f"- A visit: a row of NPDES_INSPECTIONS for the permit, dated by ACTUAL_END_DATE, leaving out types that end (IU). A formal action: one ACTIVITY_ID in NPDES_FORMAL_ENFORCEMENT_ACTIONS, dated by SETTLEMENT_ENTERED_DATE. {D('inspections')} {D('formal_actions')}",
      f"- A survey: a row of SDWA_SITE_VISITS for the system with VISIT_REASON_CODE SNSV, dated by VISIT_DATE. {D('surveys')}",
      f"- A violation: one distinct (PWSID, VIOLATION_ID) in SDWA_VIOLATIONS_ENFORCEMENT; its linked actions are the other columns of its rows. {D('violations')}",
      f"- An EPA-run system: read STATE_SERVED and TRIBAL_CODE in SDWA_GEOGRAPHIC_AREAS, and the tribe code's words in SDWA_REF_CODE_VALUES. {D('geo')} {D('codes')}",
      f"- An order: take the system's REGISTRY_ID from SDWA_SYSTEM_SEARCH, find it in CASE_FACILITIES, and read the case in CASE_ENFORCEMENTS, its type and its Final Order Issued date. {D('search_ids')} {D('cases')}", '', '## Each finding and its records', '']
pk += [f"- {FND[k]['title']}: {how_many(k)}; {n(len(set(next(f for f in b.findings if f['finding_id'] == FND[k]['id'])['record_ids'])))} records. {F(k)}" for k in ORDER] or [f"- None: no count is above zero. {D('permits')}"]

# explorer pieces: EPA's facility ID on each permit's facility row
unit = f'individual NPDES permits marked Effective, Continued or Expired with permit numbers beginning {PLACE}'
links = lambda r: [('epa_frs_registry_id', r['fields']['FACILITY_UIN'], r['entity_id'], r['fields']['FACILITY_NAME'], 'official_id', None)] if r['stream'] == ST_F and r['fields']['FACILITY_UIN'] else []
parts = sp.slice_parts(NAME, len(KEPT), unit, b.records, b.findings, b.quotes, list(b.entities.values()), owner_streams=set(), extra_spines=[{'spine_id': 'epa_registry', 'links': links}],
                       populations={'epa_registry': {'population_total': len(KEPT), 'population_unit': unit}}, domain='environment_water', jurisdiction=PLACE,
                       extra_index={'as_of': {'permits': AS_OF, 'drinking_water': QUARTER}, 'ownership_note': "This lane has no ownership spine: EPA's permit and water system files carry no owner ID.",
                                    'spine_note': "epa_registry joins on EPA's Facility Registry Service ID from each permit's facility row. Water systems are not on a spine in this version."})
if any(f['visibility'] != 'public' for f in b.findings):
    raise bc.BuildError('a finding rests on a single record; this version has no admin items')
cover = {'what': f"This is a collection of public records about water in {THE}, drawn from files the U.S. Environmental Protection Agency publishes. One is EPA's record of discharge permits: the permits that let a sewage plant, a factory or a mine release treated water, each issued for at most five years, with the visits and formal enforcement actions EPA's file records under them. "
                 "Another is EPA's record of public drinking water systems the health-based violations logged against them, and their sanitary surveys. A third, EPA's file of federal enforcement cases, was read only for orders at the water systems named here. The files have different dates and are kept apart. "
                 "EPA's files are the national copy: no state or territorial system was read, and the record says so wherever that matters. Every fact points back to its file. Nothing here is an opinion, and lists are in ID order, never by size.",
         'short': [FND[k]['title'] + '.' for k in ORDER] or ['No count in this packet is above zero.'],
         'who': [permit_program, re.sub(r'\s*\[Q:[^\]]+\]', '', water_program)] + ([f'{region_words(LISTED + list(TIED))} for the systems EPA runs directly.'] if LISTED or TIED else []), 'subject_place': WHERE}
res = b.write(OUT, {'report/00-synopsis.md': syn, 'report/01-record.md': rec, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}, {
    'key': 'US_EPA_WATER_KEY_v0.7.json', 'form': 'every_state', 'cover': cover, 'finding_ids': {k: FND[k]['id'] for k in ORDER}, 'gap_ids': GID,
    'as_of': {'permits': AS_OF, 'drinking_water': QUARTER, 'drinking_water_quarter_ends': QEND.isoformat(), 'federal_cases': CASES, 'water_system_search': SEARCHED, 'epa_backlog_report': REPORTED, 'note': 'No figure combines two dates.'},
    'program': {'state_permit_program_authorized': authorized, 'drinking_water_run_by': 'EPA' if EPA_RUNS else {'State': 'the state', 'Territory': 'the territory', 'Tribal': 'Navajo Nation'}[kind], 'state_issued_records_differ_from_epa_report': APART, 'epa_region': REGION},
    'decided': ['Alexander, 2026-12-21 10:06 UTC (decision card): water first, Washington, then every state.', 'Alexander, 2026-12-21 08:59 UTC: only the Recognition cards wait for tribal council approval; the rest of the tribal material stays in public view.',
                'Alexander, 2026-12-21 09:13 UTC: names an official record prints for system-side people and bodies are not hidden.', 'Alexander, 2026-12-21 11:49 UTC (decision card): the systems EPA runs directly are named with their violations, the same way as state systems.',
                'Alexander, 2026-12-22 12:19 UTC (decision card): federal orders at systems with Unaddressed violations are shown.',
                "Alexander, 2026-12-22 18:05 UTC (decision card): inspections, enforcement and water system surveys are added, Washington first; inspectors' free-text comments stay out.", 'Alexander, 2026-12-22 18:54 UTC (decision card): the same three pieces for every other place.',
                'Alexander, 2026-12-31 01:17 UTC (voice): "I said system side names only."', 'Alexander, 2027-01-02 09:28 UTC (decision card): the water packets also leave out every name the Explorer withholds.',
                "The project's coordinator, a Claude session, 2027-01-02 09:58 UTC: a bare personal name on a permit still in force is left out too. Not Alexander's choice; Alexander can reverse it."],
    'visibility_rule': 'public by default; admin only where an item rests on a single piece of evidence (Alexander, 2026-12-19 09:21 UTC). Every finding here rests on two or more records from EPA files.',
    'privacy': {'columns_not_cut': man_in['columns_not_cut'], 'contact_names': "ORG_NAME and ADMIN_NAME are carried as EPA's file prints them (the names rule), except at a system on the list of system names left out", 'order_summaries': 'e-mail addresses left out and marked; a water system\'s own mailing address stays',
                'names_left_out': f"where the holder is a private person, or may be, the name is replaced by {NAME_OUT}; so is a facility name that holds a person's name or a home address. The permit number, city, county, status, dates and issuer stay"},
    'extract': {'script': 'extract_us_inputs_v1.py', 'files': man_in['files']}}, extra_files=parts)
mp = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(mp)); meta['built_by'] = 'Claude (EPA water lane)'
open(mp, 'w').write(bc.canon(meta))
print(PLACE, res['seal'][:16], 'records', res['records'], 'findings', res['findings'], 'quotes', res['quotes'])
