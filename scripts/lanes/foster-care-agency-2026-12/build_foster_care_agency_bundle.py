#!/usr/bin/env python3
"""Sealed bundle for the foster care lane, agency part: Washington's child welfare agency and its own performance record.

Built on the shared core (export-format/tools/bundle_core.py), in the shape of the facilities and money packet of this lane:
cover, cited synopsis, one section per finding with the law, the policy and the record, public and admin editions.
Nothing in the shared tools is changed.

It reads the 17 pinned files, two pictures of the department's dashboards, each kept as fetched inside a .zip, and six of the
department's reports (.pdf) for first contact only. Every file is checked against its sha256 before anything is read. The answer key is registered as a document and nothing in it is read here.
The sentences in the WORDS block follow the key's wording, which was tested twice against the sources by a second reader. Every
measured number in them is a named field, and this builder fills each field from its own count of the pinned files.

What it prints is kept narrow on purpose:
  - statewide rows only, plus the file's own race and ethnicity labels for two measures that carry no counts. Region rows appear
    only added together or counted, and the row labeled 'Region 100' is printed since the Total row cannot be read without it;
  - no numerator or denominator below 10, and no row that holds one (the build stops if one would be printed);
  - a first contact rate from the data file for fiscal years 2021 to 2025 stands beside the department's yearly report's rate for the
    same year, in the same row. From the 2025 federal report only the State column is used, and no name from any report;
  - the words on the two dashboard pictures were read by eye. Each place that uses them says so. The six rates printed on each
    map are compared with the file by fingerprint and are not printed.

Usage: python3 -I build_foster_care_agency_bundle.py WA <pinned_inputs_dir> <dashboard_read_dir> <first_contact_reports_dir> <export-format tools dir> <bundle_dir> <key.json>
Needs pypdf, for the text of the six reports.
"""
import collections, csv, datetime, decimal, hashlib, html, json, os, re, struct, sys, zipfile

STATE, IN, DASH, REPS, TOOLS, OUT, KEYP = sys.argv[1:8]
assert STATE == 'WA', 'only Washington has a source table so far'
sys.path.insert(0, TOOLS)
import bundle_core as bc   # noqa: E402
from pypdf import PdfReader   # noqa: E402

BUILDER_VERSION = '0.2.0'
NAME = 'wa-foster-care-agency-2026-12-v1'
KEY_NAME = 'WA_FOSTER_CARE_AGENCY_KEY_v0.3.json'
KEY_SHA = '0cfba0519d19aade22b77c1c78050b97894bebc0ca531b3abb999f7342c2e7a0'
RECEIPT_SHA = 'b9d3c919a183103f1848303b64ee265c4bd967d91ea831579e7cf632a7978a28'
DASH_RECEIPT_SHA = '7d786b6172fed9e30739fdc4a2ecc87802f6f0db369f308a6dd51e19aa87df32'
REP_RECEIPT_SHA = 'e7cacc0fae7c46196c755820b459b49bc237df1f029b02afc7a59dd87d9c9a6b'
READ = '2026-12-23'
P = lambda *a: os.path.join(IN, *a)
PD = lambda *a: os.path.join(DASH, *a)
PR = lambda *a: os.path.join(REPS, *a)
S = bc.S
need = lambda ok, msg: None if ok else (_ for _ in ()).throw(bc.BuildError(msg))

# PINNED-BEGIN (the 17 input files and their sha256, as in docs/keys/foster-care/pinned_inputs_agency_sha256.txt)
PINNED = {
    'dcyf/child-welfare-qa.html': '37c51669f1b3d9f249835c8e6cf73351e3cf426355749bd66165c13ee97e130a',
    'dcyf/cw-supplemental-dashboard.html': '8219f82c7aa8168fecb4f2dfca4e65ed4f3a482f3aa656499745b387597a0030',
    'dcyf/policy_2200.html': '723c7d08ca9b42efc390348a7010444974746d1ee394d54b970d13deff62e23f',
    'dcyf/policy_2310.html': '5992ae0de26e2cb531b948e82c9e06d2a0302a2ab8257df2055a45329c54c7f4',
    'dcyf/policy_4260.html': '1dc35d890f5f3b672a964d6a203ac672fd0ec533a94134e052e58ddd6642c7e1',
    'dcyf/policy_4420.html': 'f096b23d9aba332062288c217b1875825b4b9fffb454a71eb7c00932d467b138',
    'law/rcw_26.44.030.htm': '287a35265e903700a3b09fbc119fd6ce5871e295d85aa95863f0fee2c44423c0',
    'law/rcw_74.13.031.htm': '97a94fc4fe3bdbd1c2fc6dfe1670b112e0b90f1b8dda5f7a4d251c9d0b6fc8b4',
    'law/usc_42_624.htm': '5b5794306d524d0475e98b845448fd6ea48fba77e2d32c4a4899751b8fcd412f',
    'law/wac_110-30-0070.html': 'f78646bf29bd6e9cd48193ccf93de90019b13646ab4d1c38ed2d2251bdd7790d',
    'law/wac_110-30_chapter.html': 'de0569ebd97fc29b63c530e169f3d35c334786f6d8c5b788f561dce8461c78e7',
    'opendata/4g8r-4ydu_rows.csv': 'f05b740c725d472dbf7c05b14993c28db44574758c84b190cd3c37cf641f7c6c',
    'opendata/4g8r-4ydu_view.json': '6887d5dca50842dec13476c40a09622c231a90aa9bec86aeff4f322824ba56a7',
    'opendata/642c-ux29_rows.csv': 'b5911bc082f3f21db98fd35cd52252edae3f9ca90010457f2bd25c69b292c2c0',
    'opendata/642c-ux29_view.json': 'bf6e16ac3aeacf5771bee4644504a95a543315fc102ced4d5ee95485655b0c0a',
    'opendata/dmt8-quzg_rows.csv': 'ef27da885bede007cc87afd48e5527184bc51bc70f7dbe9e33552b87c7dc45d1',
    'opendata/dmt8-quzg_view.json': '2db0c49039b66d49946a0515d74cbfd56c5762a7f908d6f16be67d00fd46c0f5',
}
# PINNED-END

# The six reports read for first contact only, and their sha256.
REPORTS6 = {
    '2020cw-qa.pdf': 'd169ac9bfc3ce84da80720cd74e0fdef8d325c4159b2d9b36e59c9f7cc57a8e3',
    '2025APSR.pdf': '5737e39fcad708b23b98f4e52090cba7e100b8d56e3ec1a7b4a8817485b2b969',
    'CW-QualityAssurance-2025.pdf': '322e77ff8b44755de04c9dd4425235fe4dba3e90e309f78ce4c47eeb88fee2ab',
    'CWAnnualQAReport-2023.pdf': 'cbe945fb4a629e7d8537b883d41263c6d75dc17a508bc8ac60305d7cb36844de',
    'CWQualityAssurance-FY24.pdf': 'e371e36dd1c87bd2d8a4eb7188bd14312d3f33d129cddbd2b25d123fc9298592',
    'QualityAssuranceLegislativeReportFY2022.pdf': '596854c338abe800044a528cb10530c72aba7f128d5cb7d4260da9c1efa4b79c',
}
YEARLY = {'2021': '2020cw-qa.pdf', '2022': 'QualityAssuranceLegislativeReportFY2022.pdf', '2023': 'CWAnnualQAReport-2023.pdf', '2024': 'CWQualityAssurance-FY24.pdf', '2025': 'CW-QualityAssurance-2025.pdf'}
APSR = '2025APSR.pdf'

# The two dashboard pictures. 'read' holds what was read from each by eye, by two readers separately. 'map_rates_sha256' is the
# fingerprint of the six rates read off the map (sorted, joined by '/'), so that the comparison with the file can be made
# without printing a rate for one region.
PICTURES = {
    'timely_cps_response': {
        'zip': 'supplemental-dashboard-IFF-static-image-as-fetched.zip', 'zip_sha256': 'a00e34b657363a127992c4c2ba6410043948c5f7eabd6007c6fe0726a55371ee',
        'png_sha256': 'bd4fe9a8f1e1f4c8442ed97061bbacab49ac78d3b284d1453ec9edd23ad4b7d5',
        'url': 'https://public.tableau.com/static/images/Su/SupplementalAgencyPerformanceCWDashboardFinal_v1/IFF/1.png', 'measure': 'Initial Face to Face: Total',
        'map_rates_sha256': 'cfccf50c41556ab47eeac28cf1debfb0b98c1fea171503ed901c961743cb791c',
        'read': {'Workbook': 'Agency Performance - Child Welfare Quality Assurance, Office of Innovation, Alignment, and Accountability', 'Tab Shown': 'Timely Response', 'Heading': 'Timely CPS Response',
                 'Text On The Picture': 'When a child or group of children meets the legal criteria for an emergent response or is determined to be at "imminent risk" of harm, a worker must initiate a Child Protective '
                                        'Services (CPS) investigation and make face-to-face contact with the child within 24 hours of receipt of the report. A CPS report meeting the criteria for a non-emergent response '
                                        'requires workers to initiate a CPS investigation or a CPS Family Assessment Response (FAR) and make face-to-face contact with the child within 72 hours of receipt of the report.',
                 'Axis Label': 'Percent Seen in Timeframe', 'Line Drawn On Both Charts': 'State Target 95% or greater', 'Label Of The Scale Under The Map': 'Compliance', 'Scale Runs From And To': '95.0 to 99.1',
                 'Data Last Updated, As Printed': '10/6/2026',
                 'Not Read': "the page behind the 'Info' button, the Notes tab and the seven other tabs"}},
    'cps_response_rate': {
        'zip': 'agency-performance-dashboard-RateofCPSResponse-static-image-as-fetched.zip', 'zip_sha256': 'c426f49e71703c11de656a6a8b5eae26d4310e29c43d2daa3785d7b7e2626212',
        'png_sha256': 'a26cb9b33167defa38322f6830819fde7814c5acdf4a625fee1c59144f764afa',
        'url': 'https://public.tableau.com/static/images/Ag/AgencyPerformanceCWDashboardFinal_v1/RateofCPSResponse/1.png', 'measure': 'CPS Response Rate by Population per 1000',
        'map_rates_sha256': '93be35b60b405608ba8d4993a7dd0b70f079d8edf740ea7d20eaf1e304fc84e2',
        'read': {'Workbook': 'Agency Performance - Child Welfare, Office of Innovation, Alignment, and Accountability', 'Tab Shown': 'CPS Response', 'Heading': 'CPS Response Rate',
                 'Text On The Picture': "One of DCYF's resilience goals is that parents and caregivers are supported to meet the needs of children and youth. From a prevention standpoint, if parents are supported in "
                                        'meeting the needs of their children and youth, they will experience improved outcomes in safety and well-being. As an indicator for this outcome, DCYF is monitoring the rate at '
                                        'which children require a response from CPS.',
                 'Chart Title': 'CPS Response Rate per 1,000 Children and Youth (Age 0-17), by State Fiscal Year (SFY)', 'Data Last Updated, As Printed': '10/5/2026',
                 'Not Read': "the page behind the 'Info' button, the Notes tab and the five other tabs"}},
}
eye_label = lambda a: a if a == 'Not Read' else a + ' (read by eye)'
BY_EYE = f'read by eye from a picture saved on {READ}, by two readers separately; not a machine count'

b = bc.Bundle(NAME, os.path.abspath(__file__), 'foster_care_agency_lane_builder', BUILDER_VERSION,
              {'state': STATE, 'lane': 'foster care and child welfare', 'part': "the child welfare agency's own performance record",
               'not_in_this_part': ['courts and mandated reporting law (the courts packet of this lane)', 'agencies, facilities and money (the facilities packet of this lane)',
                                    'guardians ad litem (their own lane)', 'Indian Child Welfare Act reviews (the tribal packet)', 'federal reviews and federal visit data', 'every other state'],
               'sources_pinned_on': READ})

# documents ------------------------------------------------------------------------------------------------
LANE = 'Luminari, foster care lane (not a government file)'
DCYF = 'Washington State Department of Children, Youth, and Families'
CODE = 'Washington State Legislature, Office of the Code Reviser'
PARTY = {'law/rcw': ('statute', CODE, 'Revised Code of Washington, as published on the read date'),
         'law/wac': ('rule', CODE, 'Washington Administrative Code, as published on the read date'),
         'law/usc': ('statute', 'United States Government Publishing Office (govinfo.gov)', 'United States Code, 2023 edition'),
         'dcyf/pol': ('agency_policy', DCYF, 'policy page as published on the read date'),
         'dcyf/': ('agency_page_or_form', DCYF, 'page as published on the read date'),
         'opendata/': ('agency_open_data', DCYF + ', on data.wa.gov', 'dataset as served on the read date')}
receipt = list(csv.DictReader(open(P('RECEIPT.tsv'), encoding='utf-8'), delimiter='\t'))
need(bc.sha_f(P('RECEIPT.tsv')) == RECEIPT_SHA, 'the receipt is not the pinned receipt')
need(sorted(r['path'] for r in receipt) == sorted(PINNED), 'the receipt and the pinned list do not name the same files')
INPUT_BYTES = MISMATCH = 0
for r in sorted(receipt, key=lambda r: r['path']):
    rel = r['path']
    if os.path.getsize(P(rel)) != int(r['bytes']) or r['sha256'] != PINNED[rel] or bc.sha_f(P(rel)) != PINNED[rel]:
        raise bc.BuildError('receipt row differs from the pinned file: ' + rel)
    typ, party, release = next(v for k, v in PARTY.items() if rel.startswith(k))
    b.doc(rel, P(rel), typ, party, r['url'], release, r['fetched_utc'][:10], expect_sha=PINNED[rel])
    INPUT_BYTES += int(r['bytes'])
FETCHED = sorted(r['fetched_utc'] for r in receipt)
for k, pic in PICTURES.items():
    b.doc(k, PD(pic['zip']), 'agency_dashboard_picture', DCYF + ', on public.tableau.com', pic['url'], "the dashboard's first tab, as the static picture served on the read date, kept inside a .zip",
          READ, expect_sha=pic['zip_sha256'])
b.doc('receipt', P('RECEIPT.tsv'), 'download_receipt', LANE, 'project files, foster-care-lane/wa-agency-2026-12-v1/inputs/RECEIPT.tsv (not published)',
      'written while the inputs were fetched, 2026-12-23', READ, expect_sha=RECEIPT_SHA)
b.doc('dash_receipt', PD('RECEIPT-dashboard-read.tsv'), 'download_receipt', LANE, 'project files, foster-care-lane/wa-agency-2026-12-v1/dashboard-read/RECEIPT-dashboard-read.tsv (not published)',
      'written while the pictures were fetched, 2026-12-23', READ, expect_sha=DASH_RECEIPT_SHA)
rep_receipt = list(csv.DictReader(open(PR('RECEIPT-first-contact-reports.tsv'), encoding='utf-8'), delimiter='\t'))
need(sorted(r['path'] for r in rep_receipt) == sorted(REPORTS6) == sorted({*YEARLY.values(), APSR}), 'the reports receipt and the pinned list do not name the same files')
PDF, PDF_TEXT = {}, {}
for r in sorted(rep_receipt, key=lambda r: r['path']):
    rel = r['path']
    need(os.path.getsize(PR(rel)) == int(r['bytes']) and r['sha256'] == REPORTS6[rel], 'a report differs from its receipt: ' + rel)
    PDF[rel] = PdfReader(PR(rel))
    b.doc(rel, PR(rel), 'agency_report', DCYF, r['url'], 'report as published on the read date', r['fetched_utc'][:10], expect_sha=REPORTS6[rel], page_count=len(PDF[rel].pages))
REP_BYTES = sum(int(r['bytes']) for r in rep_receipt)
REP_READ = sorted(r['fetched_utc'][:10] for r in rep_receipt)[-1]
b.doc('rep_receipt', PR('RECEIPT-first-contact-reports.tsv'), 'download_receipt', LANE, 'project files, foster-care-lane/wa-agency-2026-12-v1/first-contact-reports/RECEIPT-first-contact-reports.tsv (not published)',
      'written while the reports were fetched, 2026-12-24 (UTC)', REP_READ, expect_sha=REP_RECEIPT_SHA)
b.doc('key', KEYP, 'answer_key', LANE, 'Atlas repository, docs/keys/foster-care/' + KEY_NAME, 'answer key v0.3, 2026-12-24', '2026-12-24', expect_sha=KEY_SHA)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
R = lambda rid: f'[R:{S(rid)}]'
c_ = lambda v: f'{v:,}'


def fv(v):
    """A value as the reports print it: whole numbers with commas, a list joined by ' / '."""
    if isinstance(v, list):
        return ' / '.join(fv(x) for x in v)
    return f'{v:,}' if isinstance(v, int) and not isinstance(v, bool) else str(v)


# source texts -----------------------------------------------------------------------------------------------
def squash(t):
    t = t.replace('\xa0', ' ').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', t).strip()


HTM_RULE = ("text of the saved page: script and style blocks removed, tags replaced by a space, entities unescaped, curly quotes and non-breaking spaces made plain, "
            "whitespace collapsed, and a space left before a comma, semicolon or period (where a link tag stood) removed; the quote must be in that text, character for character")
NOTE_RULE = ("the notes and column descriptions of the saved view file, curly quotes and non-breaking spaces made plain, whitespace collapsed; the quote must be in that text, character for character")
_text = {}


def text(rel):
    if rel not in _text:
        t = open(P(rel), encoding='utf-8-sig', errors='replace').read()
        t = re.sub(r'<(script|style).*?</\1>', ' ', t, flags=re.S | re.I)
        _text[rel] = re.sub(r' ([,;.])', r'\1', squash(html.unescape(re.sub(r'<[^>]+>', ' ', t))))
    return _text[rel]


def take(src, phrase):
    p = squash(phrase)
    i = src.find(p)
    if i < 0:
        raise bc.BuildError('phrase not in its source: ' + p[:90])
    return src[i:i + len(p)]


WAC70, WACCH, RCW26, RCW74, USC = 'law/wac_110-30-0070.html', 'law/wac_110-30_chapter.html', 'law/rcw_26.44.030.htm', 'law/rcw_74.13.031.htm', 'law/usc_42_624.htm'
LAWTXT, QID = {}, {}


def law(cite, rel, loc, phrase):
    q = take(text(rel), phrase)
    LAWTXT[cite] = q
    return b.law_row(cite, rel, loc, q, text(rel), READ, HTM_RULE)


def quote(name, rel, loc, phrase, src=None, rule=HTM_RULE):
    src = src if src is not None else text(rel)
    q = take(src, phrase)
    QID[name] = (b.quote(rel, loc, q, 'document_text', src, rule), q)


Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
LQ = lambda cite: f'{cite}: "{LAWTXT[cite]}" {Q(cite)}'

law('WAC 110-30-0070(1)(a)(ii)', WAC70, 'subsection (1)(a)(ii)',
    'Provide an in-person response to: (A) Alleged victims or identified children or youth within the following time frames from the date and time the report was received: '
    '(I) Twenty-four hours for emergent reports; and (II) Seventy-two hours for nonemergent reports')
law('WAC 110-30-0070(1)(b)', WAC70, 'subsection (1)(b)',
    'Attempt to complete investigations within 60 calendar days, but not exceed beyond 90 calendar days unless: (i) The investigation is being conducted under local county protocol, per chapter 26.44 RCW; or '
    '(ii) A law enforcement agency or prosecuting attorney has determined a longer investigation period is necessary')
law('WAC 110-30-0060(1)', WACCH, 'WAC 110-30-0060, subsection (1)', 'CPS must record a report from any source alleging child abuse or neglect.')
law('WAC 110-30-0060(3)', WACCH, 'WAC 110-30-0060, subsection (3)',
    'CPS must assess or investigate all reports of alleged child abuse or neglect that meet the definitions of child abuse or neglect contained in this chapter or in chapter 26.44 RCW.')
law('WAC 110-30-0060(4)', WACCH, 'WAC 110-30-0060, subsection (4)', 'CPS must investigate anonymous reports only as provided in RCW 26.44.030 (15).')
law('WAC 110-30-0060(5)', WACCH, 'WAC 110-30-0060, subsection (5)',
    'CPS must maintain a record of reports received that are not investigated because they do not meet the definitions of child abuse or neglect as defined in RCW or this chapter.')
law('RCW 26.44.030(11)', RCW26, 'subsection (11)',
    'Upon receiving a report of alleged abuse or neglect, the department shall make reasonable efforts to learn the name, address, and telephone number of each person making a report of abuse or neglect under this section. '
    'The department shall provide assurances of appropriate confidentiality of the identification of persons reporting under this section. '
    'If the department is unable to learn the information required under this subsection, the department shall only investigate cases in which: '
    '(a) The department believes there is a serious threat of substantial harm to the child; '
    '(b) The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim; or '
    '(c) The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral.')
law('RCW 26.44.030(12)(a)', RCW26, 'subsection (12)(a)',
    'Upon receiving a report of alleged abuse or neglect, the department shall use one of the following discrete responses to reports of child abuse or neglect that are screened in and accepted for departmental response: '
    '(i) Investigation; or (ii) Family assessment.')
law('RCW 26.44.030(13)(a)', RCW26, 'subsection (13)(a)',
    'For reports of alleged abuse or neglect that are accepted for investigation by the department, the investigation shall be conducted within time frames established by the department in rule. '
    'In no case shall the investigation extend longer than 90 days from the date the report is received, unless the investigation is being conducted under a written protocol pursuant to RCW 26.44.180 '
    'and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary.')
law('RCW 26.44.030(14)(c)', RCW26, 'subsection (14)(c)', 'Complete the family assessment response within 45 days of receiving the report except as follows')
law('RCW 26.44.030(15)', RCW26, 'subsection (15)(a)(i)',
    'In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency: (i) May interview children.')
law('RCW 74.13.031(2)', RCW74, 'subsection (2)',
    "the department shall annually provide data and information to the governor and the legislature concerning the department's success in: (a) Placing children with relatives; "
    '(b) providing supports to kinship caregivers including guardianship assistance payments; (c) supporting relatives to pass home studies and become licensed caregivers; and '
    '(d) meeting the need for nonrelative family foster homes when children cannot be placed with relatives.')
law('RCW 74.13.031(2), opening words', RCW74, 'subsection (2), opening words', 'Within available resources, the department shall recruit')
law('RCW 74.13.031(8)', RCW74, 'subsection (8)',
    'The department shall monitor placements of children in out-of-home care and in-home dependencies to assure the safety, well-being, and quality of care being provided is within the scope of the intent of the legislature '
    'as defined in RCW 74.13.010 and 74.15.010. Under this section children in out-of-home care and in-home dependencies and their caregivers shall receive a private and individual face-to-face visit each month. '
    "The department shall randomly select no less than ten percent of the caregivers currently providing care to receive one unannounced face-to-face visit in the caregiver's home per year. "
    'No caregiver will receive an unannounced visit through the random selection process for two consecutive years. '
    "If the caseworker makes a good faith effort to conduct the unannounced visit to a caregiver and is unable to do so, that month's visit to that caregiver need not be unannounced.")
law('RCW 74.13.031(8), closing sentence', RCW74, 'subsection (8), closing sentence',
    'The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services.')
law('42 U.S.C. 624(f)(1)(A)', USC, 'subsection (f)(1)(A)',
    'Each State shall take such steps as are necessary to ensure that the total number of visits made by caseworkers on a monthly basis to children in foster care under the responsibility of the State during a fiscal year '
    'is not less than 90 percent (or, in the case of fiscal year 2015 or thereafter, 95 percent) of the total number of such visits that would occur during the fiscal year if each such child were so visited once every month '
    'while in such care.')
law('42 U.S.C. 624(f)(2)(A)', USC, 'subsection (f)(2)(A)',
    'Each State shall take such steps as are necessary to ensure that not less than 50 percent of the total number of visits made by caseworkers to children in foster care under the responsibility of the State during a '
    'fiscal year occur in the residence of the child involved.')
CUT = ('If the Secretary determines that a State has failed to comply with subparagraph (A) for a fiscal year, then the percentage that would otherwise apply for purposes of subsection (a) for the fiscal year shall be reduced by')
law('42 U.S.C. 624(f)(1)(B)', USC, 'subsection (f)(1)(B)', CUT)
law('42 U.S.C. 624(f)(2)(B)', USC, 'subsection (f)(2)(B)', CUT)
need(text(USC).count(CUT) == 2, 'the reduction clause is not in the federal section twice')

P2310, P4420, P2200, P4260 = 'dcyf/policy_2310.html', 'dcyf/policy_4420.html', 'dcyf/policy_2200.html', 'dcyf/policy_4260.html'
quote('wac_history', WAC70, "the section's history note", 'filed 4/14/26, effective 6/5/26')
quote('p2310_time', P2310, 'Policy',
      'Meet with the alleged victims or identified children or youth in-person for an IFF and assess for present danger within the following timeframes once intakes are received: '
      'Twenty-four hours for emergent responses. Seventy-two hours for non-emergent responses.')
quote('p2310_intranet', P2310, 'Resources', 'Child Protective Services Contact with Children and Youth procedures (located on the Child Welfare intranet page in Policies & Procedures)')
quote('p4420_month', P4420, 'Policy', 'Private individual face-to-face health and safety visits at a minimum of every calendar month')
quote('p4420_seven', P4420, 'Policy', "The first health and safety visit within seven calendar days of a child or youth's initial placement or any change of placement.")
quote('p4420_four', P4420, 'Policy', 'must not conduct more than four visits per year, with no two visits occurring consecutively')
quote('p4420_intranet', P4420, 'Resources', 'located on the DCYF policies and rules intranet page, child welfare division policies & procedures')
quote('p2200_sdm', P2200, 'Policy', 'Make screening decisions using the Structured Decision Making for Intake DCYF CWP_0113 publication.')
quote('p2200_intranet', P2200, 'Resources', 'Intake Process and Response procedures (located on the DCYF policies and rules intranet page, child welfare division policies & procedures)')
quote('p4260_min', P4260, 'Policy', 'Attempt to minimize placement moves for children or youth in out-of-home care.')
quote('p4260_intranet', P4260, 'Resources', 'Placement Moves procedures (located on the DCYF policies and rules intranet page, child welfare division policies & procedures)')
quote('p4260_dates', P4260, 'dates at the foot of the policy', 'Revised Date: July 1, 2024 Review Date: July 31, 2024')
POLICY = {
    'F01': ['DCYF policy 2310, Child Protective Services (CPS) Contact with Children and Youth (effective June 5, 2026)', 'p2310_time'],
    'F02': ['DCYF policy 4420, Health and Safety Visits with Children and Youth and Monthly Visits with Parents and Caregivers (effective July 1, 2024)', 'p4420_month', 'p4420_seven', 'p4420_four'],
    'F04': ['DCYF policy 4260, Placement Moves (effective July 1, 2024)', 'p4260_min'],
    'F05': ['DCYF policy 2200', 'p2200_sdm']}
for rel, when in ((P2310, 'June 5, 2026'), (P4420, 'July 1, 2024'), (P4260, 'July 1, 2024')):
    take(text(rel), 'Effective Date: ' + when)

# the data files' own notes
PF, PV, OLDF, OLDV, SAFEF, SAFEV = ('opendata/' + x for x in ('642c-ux29_rows.csv', '642c-ux29_view.json', '4g8r-4ydu_rows.csv', '4g8r-4ydu_view.json', 'dmt8-quzg_rows.csv', 'dmt8-quzg_view.json'))
VIEW = {v: json.load(open(P(v), encoding='utf-8')) for v in (PV, OLDV, SAFEV)}


def own_notes(v):
    j = VIEW[v]
    return squash(' '.join([j.get('description') or ''] + list((j['metadata']['custom_fields'].get('Notes') or {}).values()) + [c.get('description') or '' for c in j['columns']]))


quote('file_note', PV, 'notes of the dataset', 'Numerator or denominator values less than 10 are redacted and have a given value of -99.', own_notes(PV), NOTE_RULE)
quote('old_who', OLDV, 'notes of the dataset', 'Estimates and actuals are of the number of children placed in out-of-home care on the last day of the state fiscal year who are age 0-17 in the placement and care authority of DCYF.',
      own_notes(OLDV), NOTE_RULE)
quote('old_change', OLDV, 'notes of the dataset', 'Note that counts pulled for recent years may change by small amounts over time.', own_notes(OLDV), NOTE_RULE)
quote('safe_den', SAFEV, 'description of the column intake_count', 'For All Outcomes, this is the denominator used to calculate outcome percentages.', own_notes(SAFEV), NOTE_RULE)

# the performance file, read by column name -------------------------------------------------------------------------
with open(P(PF), encoding='utf-8-sig', newline='') as fh:
    _rd = csv.DictReader(fh)
    COLUMNS, ROWS = list(_rd.fieldnames), list(_rd)
STATEWIDE = {'State Wide', 'State-Wide', 'Total'}
SIX = {f'Region {i}' for i in range(1, 7)} | {str(i) for i in range(1, 7)}
IFF = {'24 Hours': 'Initial Face to Face: 24 Hours', '72 Hours': 'Initial Face to Face: 72 Hours', 'Total': 'Initial Face to Face: Total'}
MV, SI, RR, KIN, LFHM, REC = 'Monthly Visits', 'Screened In Rate', 'CPS Response Rate by Population per 1000', 'Certified Kin Rate', 'Licensed Foster Homes Monitored', 'Recurrence of Maltreatment'
MAL = ['Maltreatment in OOH Per 100000 Days All', 'Maltreatment in OOH Per 100000 Days Family Settings-DCFS', 'Maltreatment in OOH Per 100000 Days Relative Care']
SETTINGS = ['All Placements', 'Congregate Care', 'Kinship Care', 'Non-Kinship Foster Care']
PM = {s: 'Placement Moves Per 1000 days in Placement:' + s for s in SETTINGS}
OOH = {k: 'Out of Home: ' + k for k in ('Entry', 'Exit', 'Single Point in Time', 'Any 1+ Days')}
dec = decimal.Decimal
N = lambda r: int(dec(r['numerator']))
DN = lambda r: int(dec(r['denominator']))
IDX = collections.defaultdict(list)
for r in ROWS:
    IDX[(r['metric'], r['year'], r['category'])].append(r)
MEASURES = sorted({r['metric'] for r in ROWS})
YEARS = sorted({r['year'] for r in ROWS})
years_of = lambda m: sorted({y for (mm, y, c) in IDX if mm == m and c in STATEWIDE})


def state_rows(m, y):
    out = [r for c in STATEWIDE for r in IDX.get((m, y, c), [])]
    need(len({r['category'] for r in out}) == 1, f'{m} {y}: more than one statewide label')
    return out


def one(m, y):
    rows = state_rows(m, y)
    need(len(rows) == 1, f'{m} {y}: {len(rows)} statewide rows')
    return rows[0]


def trip(r):
    """numerator, denominator and the rate as the file prints it; never a cell below 10."""
    need(min(N(r), DN(r)) >= 10, 'a row with a number below 10 would be printed')
    return [N(r), DN(r), r['rate']]


def six(m, y):
    rows = [r for c in SIX for r in IDX.get((m, y, c), [])]
    need(len(rows) == 6, f'{m} {y}: {len(rows)} region rows')
    return rows


labels = lambda m: [one(m, years_of(m)[0])[k] for k in ('numerator_value', 'denomintaor_value', 'rate_value')]
add = lambda rows: [sum(N(r) for r in rows), sum(DN(r) for r in rows)]

FC = {y: {k: trip(one(m, y)) for k, m in IFF.items()} for y in years_of(IFF['Total'])}
VIS = {y: trip(one(MV, y)) for y in years_of(MV)}
SCR = {y: trip(one(SI, y)) for y in years_of(SI)}
RES = {y: trip(one(RR, y)) for y in years_of(RR)}
R100 = {y: trip(IDX[(RR, y, 'Region 100')][0]) for y in years_of(RR)}
KINP = {y: trip(one(KIN, y)) for y in years_of(KIN)}
CARE = {y: {k: int(dec(one(m, y)['rate'])) for k, m in OOH.items()} for y in years_of(OOH['Entry'])}
MOVES = {s: {y: trip(one(m, y)) for y in years_of(m)} for s, m in PM.items()}
PMY = years_of(PM['All Placements'])
OLD = {r['state_fiscal_year']: int(r['point_in_time_children_in']) for r in csv.DictReader(open(P(OLDF), encoding='utf-8-sig'))}
BOTHY = sorted(set(OLD) & set(CARE))
LEFT = {y: OLD[y] - CARE[y]['Single Point in Time'] for y in BOTHY}
SAFE_ROWS = list(csv.DictReader(open(P(SAFEF), encoding='utf-8-sig')))
SAFE = collections.OrderedDict()
for r in SAFE_ROWS:
    if r['filter'] == 'Region' and r['category'] == 'Statewide':
        SAFE.setdefault(r['state_fiscal_year'], {})[r['outcome_type']] = [int(r['intake_count']), r['percentage']]
SAFEY = sorted(SAFE)


def by_label(m):
    """label -> year -> rate, for the rows that are not regions (the statewide row and the file's race and ethnicity labels)."""
    out = {}
    for (mm, y, c), rows in sorted(IDX.items()):
        if mm == m and not c.startswith('Region'):
            need(len(rows) == 1 and not rows[0]['numerator'].strip() and not rows[0]['denominator'].strip(), f'{m} {y} {c}: not one rate-only row')
            out.setdefault(c, {})[y] = rows[0]['rate']
    return out


LOS, REENTRY = by_label('Median Length of Stay'), by_label('Reentry')

# several rows for one year and category
SEV = {m: [0, 0, 0] for m in MEASURES}
for (m, y, c), rows in IDX.items():
    SEV[m][0 if len(rows) == 1 else 1] += 1
    if len(rows) > 1 and len({(r['numerator'], r['denominator'], r['rate']) for r in rows}) > 1:
        SEV[m][2] += 1
SEVERAL = [m for m in MEASURES if SEV[m][1]]


def spread(m, pairs):
    out = {}
    for y in years_of(m):
        rows = state_rows(m, y)
        rates = sorted((r['rate'] for r in rows), key=dec)
        out[y] = [len(rows), rates[0], rates[-1]] + ([len({(r['numerator'], r['denominator']) for r in rows})] if pairs else [])
        if pairs:
            need(min(min(N(r), DN(r)) for r in rows) >= 10, f'{m} {y}: a statewide row holds a number below 10')
    return out


def alike(m):
    return {y: trip(state_rows(m, y)[0]) for y in years_of(m) if len(state_rows(m, y)) > 1 and len({(r['numerator'], r['denominator'], r['rate']) for r in state_rows(m, y)}) == 1}


SPREAD = {**{m: spread(m, False) for m in MAL}, LFHM: spread(LFHM, True), REC: spread(REC, True)}
ALIKE = {LFHM: alike(LFHM), REC: alike(REC)}

# the six region rows added, beside the statewide row
WITHN = [IFF['24 Hours'], IFF['72 Hours'], IFF['Total'], MV, SI, RR, KIN] + [PM[s] for s in SETTINGS]
ADDS = {}
for m in WITHN:
    ys = years_of(m)
    ADDS[m] = [len(ys), sum(add(six(m, y))[0] == N(one(m, y)) for y in ys), sum(add(six(m, y))[1] == DN(one(m, y)) for y in ys)]
OADDS = {}
for m in OOH.values():
    ys = years_of(m)
    tot_ = lambda y: int(dec(one(m, y)['rate']))
    OADDS[m] = [len(ys), sum(sum(int(dec(r['rate'])) for r in six(m, y)) == tot_(y) for y in ys),
                sum(sum(int(dec(r['rate'])) for (mm, yy, c), rr in IDX.items() if mm == m and yy == y and c.startswith('Age') for r in rr) == tot_(y) for y in ys)]
RR_ADDS = sum([a + h for a, h in zip(add(six(RR, y)), R100[y])] == RES[y][:2] for y in RES)

# printed rates against their own numerators and denominators: once to one decimal; or to two decimals and then to one
HALF = decimal.ROUND_HALF_UP
OFF, TWICE, TESTED = [], 0, 0
for m in WITHN:
    mult = 1000 if m == RR or m in PM.values() else 100
    for y in years_of(m):
        n, d, printed = trip(one(m, y))
        exact = dec(n) * mult / dec(d)
        once = str(exact.quantize(dec('0.1'), HALF))
        TESTED += 1
        if once != printed:
            OFF.append([m, y, n, d, printed, once])
            TWICE += str(exact.quantize(dec('0.01'), HALF).quantize(dec('0.1'), HALF)) == printed
OFF.sort()

# numbers below 10: counted, never printed
SMALL = collections.Counter()
SMALL_ROWS, OVER, MINUS99 = 0, collections.Counter(), 0
for r in ROWS:
    cells = [r[k].strip() for k in ('numerator', 'denominator')]
    MINUS99 += sum(1 for c in cells + [r['rate'].strip()] if c and dec(c) == -99)
    low = [c for c in cells if c and 0 <= dec(c) <= 9]
    SMALL_ROWS += bool(low)
    SMALL[r['metric']] += len(low)
    if all(cells) and r['rate_value'].lower().startswith('percent') and dec(cells[0]) > dec(cells[1]):
        OVER[r['metric']] += 1
SMALL = {m: n for m, n in sorted(SMALL.items()) if n}

# first contact in detail
fc_state = [(y, m, one(m, y)['rate']) for m in IFF.values() for y in FC]
FC_LOW = [[y, m, x] for y, m, x in fc_state if dec(x) < 95]
need(len(FC_LOW) == 1, 'the statewide first contact rates under 95.0 are not one')
LOWY = FC_LOW[0][0]
need(FC_LOW[0][1] == IFF['24 Hours'], 'the statewide rate under 95.0 is not under the 24 Hours label')
reg_rows = [r for m in IFF.values() for y in FC for r in six(m, y)]
reg_low = [r for r in reg_rows if dec(r['rate']) < 95]
REGYEARS = [0, 0, 0]
for y in FC:
    for i in range(1, 7):
        a, c, t = (IDX[(m, y, f'Region {i}')][0] for m in IFF.values())
        REGYEARS = [REGYEARS[0] + 1, REGYEARS[1] + (N(a) + N(c) == N(t)), REGYEARS[2] + (DN(a) + DN(c) == DN(t))]
LEFT_C = [FC[y]['Total'][0] - FC[y]['24 Hours'][0] - FC[y]['72 Hours'][0] for y in FC]
LEFT_R = [FC[y]['Total'][1] - FC[y]['24 Hours'][1] - FC[y]['72 Hours'][1] for y in FC]
LOW_TOTAL = collections.Counter(r['year'] for r in reg_low if r['metric'] == IFF['Total'])
LOW_LABEL = {k: sum(r['metric'] == m for r in reg_low) for k, m in IFF.items()}
need(len(LOW_TOTAL) == 1, "the region rows under 95.0 under 'Total' are not in one year")
need(len(REGYEARS) == 3 and REGYEARS[0] == REGYEARS[1] == REGYEARS[2], 'the two labels do not add to Total in every region and year')

# the pictures
PIC = {}
for k, pic in PICTURES.items():
    z = zipfile.ZipFile(PD(pic['zip']))
    inside = z.namelist()
    png = z.read(inside[0])
    need(len(inside) == 1 and bc.sha_b(png) == pic['png_sha256'] and png[:8] == b'\x89PNG\r\n\x1a\n', 'the picture inside the zip is not the pinned picture: ' + k)
    rates = sorted((r['rate'] for r in six(pic['measure'], '2026')), key=dec)
    fp = hashlib.sha256('/'.join(rates).encode()).hexdigest()
    need(fp == pic['map_rates_sha256'], 'the six rates read off the map are not the six in the file: ' + k)
    PIC[k] = {'zip_bytes': os.path.getsize(PD(pic['zip'])), 'zip_sha256': pic['zip_sha256'], 'files_inside': len(inside), 'picture_bytes': len(png), 'picture_sha256': bc.sha_b(png),
              'picture_width_and_height': list(struct.unpack('>II', png[16:24])), 'fingerprint_of_the_six_region_rates': fp}

# the department's reports, for first contact only -----------------------------------------------------------------------
PDF_RULE = ("text of the named page as pypdf gives it, curly quotes and non-breaking spaces made plain, whitespace collapsed; the quote must be in that text, character for character")


def page(rel, n):
    if (rel, n) not in PDF_TEXT:
        PDF_TEXT[(rel, n)] = squash(PDF[rel].pages[n - 1].extract_text() or '')
    return PDF_TEXT[(rel, n)]


def rquote(name, rel, n, phrase):
    quote(name, rel, f'page {n} of the .pdf', phrase, page(rel, n), PDF_RULE)


NOTE = '(As of 12/2022, time extensions and attempted contacts are no longer counted as compliant)'
OLDLINE, NEWLINE = ('Timely response in emergent referrals', 'Timely response in non-emergent referrals'), ('Children in emergent reports seen within 24 hours', 'Children in non-emergent reports seen within 72 hours')
ROWPAT = r'(%s)\.? ?(\(As of [^)]*\) )?(> [\d.]+%%)\* (\d+\.\d)%%'
YR, TARGET, NOTES, PAGES = collections.OrderedDict(), {}, {}, {}
for y, rel in YEARLY.items():
    whole = [page(rel, n + 1) for n in range(len(PDF[rel].pages))]
    need(sum(f'State measures report performance through SFY {y}.' in t for t in whole) == 1, 'a yearly report does not say it runs through its year: ' + rel)
    PAGES[y], NOTES[y] = len(whole), sum(t.count('time extensions and attempted contacts are no longer counted as compliant') for t in whole)
    got = []
    for line in (OLDLINE if int(y) < 2023 else NEWLINE):
        hit = [(n + 1, m) for n, t in enumerate(whole) for m in re.finditer(ROWPAT % re.escape(line), t)]
        need(len(hit) == 1, f'not one line for {line} in {rel}')
        got.append((hit[0][0], hit[0][1]))
    need(bool(got[0][1].group(2)) == (int(y) >= 2023) and not got[1][1].group(2), 'the counting note is not on the 24-hour line alone: ' + rel)
    YR[y] = {k: m.group(4) for k, (_, m) in zip(('24 Hours', '72 Hours'), got)}
    TARGET[y] = [m.group(3) for _, m in got]
    for k, (n, m) in zip(('24', '72'), got):
        rquote(f'yr{y}_{k}', rel, n, m.group(0))
BESIDE = {y: {k: [YR[y][k], FC[y][k][2], str(dec(FC[y][k][2]) - dec(YR[y][k]))] for k in YR[y]} for y in YR}
LATE = [YR[y][k] for y in ('2023', '2024', '2025') for k in YR[y]]
need([y for y in NOTES if NOTES[y]] == ['2023', '2024', '2025'], 'the years with the counting note')
rquote('rep_law', YEARLY['2022'], 1, 'RCW 43.216.022 and RCW 74.13.260')
rquote('rep_target', YEARLY['2025'], 4, 'State targets are established by DCYF to set a standard for performance.')
rquote('rep_vary21', YEARLY['2021'], 4, 'The metrics in the Agency Performance Dashboard are updated annually; therefore, results may vary slightly from what was reported at the time this report was finalized.')
rquote('rep_vary', YEARLY['2025'], 4, 'The metrics in the Agency Performance Page are updated annually; therefore, results may vary slightly from what was reported at the time this report was finalized.')
rquote('ap_date', APSR, 1, 'Original Date: June 30, 2024')
rquote('ap_review', APSR, 13, 'CY 2023 87% (101 of 116)')
rquote('ap_reviewitem', APSR, 13, 'Timeliness of Initiating Investigations of Reports of Maltreatment')
rquote('ap_beyond', APSR, 13, 'circumstances beyond the control of the agency in 32%')
rquote('ap_locate', APSR, 13, "Circumstances beyond the agency's control can include an inability to locate the alleged victim or victims despite multiple attempts at various locations")
rquote('ap_attempts', APSR, 14, 'the caseworker made multiple attempts in the first 24 hours, however, did not continue these attempts')
rquote('ap_source', APSR, 15, 'Data Source: Initial face-to-face timeliness report, infoFamLink, CY2023')
rquote('ap_incomplete', APSR, 16, "the rate of incomplete timely IFF's with Investigations of 9.6% and the lower rate of incomplete timely IFF's with Risk-Only intakes of 14.1%")
rquote('ap_licensing', APSR, 16, 'An IFF extension policy memo discontinued the use of IFF extensions for CW/CPS.')
rquote('ap_erroneous', APSR, 17, "the data appears to show that timeliness of IFF's was significantly reduced. This is erroneous as prior to the elimination of extensions the data showed children who were seen within the timeframes "
       'and cases where an extension was entered as compliant. The data now shows the children who were seen within the timeframe. This data is more consistent with the CCRT sample data.')
rquote('ap_progress', APSR, 274, 'FAR intakes were completed within timeframes at 92.2%, Investigation intakes at 89.7% and Risk Only Intakes at 84.9%')
rquote('ap_compare', APSR, 275, 'When case review results and administrative data from FamLink was compared, without the extensions factored in, the data looked nearly identical. When extensions were included, the data looked very different '
       'which was deceiving to staff and leadership. This led staff and leadership to believe there were a higher percentage of timely face-to-face visits with alleged victims happening than what was occurring.')
rquote('ap_memo', APSR, 275, 'In December 2022, a policy memo was issued that eliminated IFF extensions for CW staff.')
rquote('ap_seen', APSR, 275, 'Administrative data reports were updated to indicate if the child had been seen or not seen')
rquote('ap_dash', APSR, 295, 'CW Management Dashboard Modified Update IFF performance measure to not include extensions or attempted IFFs as compliance as of December 2022, per new memo on practice change Apr-23')
# calendar year 2023: each kind of case, State column only (the last cell of each row)
tab = page(APSR, 15)
tab = tab[tab.index('R1 R2 R3 R4 R5 R6 State'):tab.index('Data Source: Initial face-to-face')]
need(tab.count('IFF Within Timeframe') == 6, 'the calendar year 2023 table')
CELL = r'(?:[\d,]+ \([\d.]+%\) ){6}([\d,]+) \(([\d.]+)%\)'
CY = collections.OrderedDict()
for kind in ('CPS-FAR', 'CPS-Investigation', 'CPS-Risk Only'):
    m = re.search(re.escape(kind) + r' (?:[\d,]+ ){6}([\d,]+) IFF Within Timeframe ' + CELL + ' Attempted IFF Within Timeframe ' + CELL + ' Late IFF/No or Attempted IFF ' + CELL, tab)
    need(m, 'the calendar year 2023 rows of ' + kind)
    g = [x.replace(',', '') for x in m.groups()]
    CY[kind] = {'total': int(g[0]), 'within': [int(g[1]), g[2]], 'attempted': [int(g[3]), g[4]], 'late_or_none': [int(g[5]), g[6]]}
CYA = {'total': sum(v['total'] for v in CY.values()), **{p: sum(v[p][0] for v in CY.values()) for p in ('within', 'attempted', 'late_or_none')}}
CYA['total_less_the_three_rows'] = CYA['total'] - CYA['within'] - CYA['attempted'] - CYA['late_or_none']
share = lambda n: str((decimal.Decimal(100) * n / CYA['total']).quantize(decimal.Decimal('0.1'), rounding=decimal.ROUND_HALF_UP))
CYP = {'within': share(CYA['within']), 'attempted': share(CYA['attempted']), 'within_and_attempted': share(CYA['within'] + CYA['attempted'])}
_r = re.search(r'(\d+)% \((\d+) of (\d+)\)', QID['ap_review'][1])
CYREVIEW = [int(_r.group(2)), int(_r.group(3)), _r.group(1)]
PROGRESS = dict(zip(('FAR', 'Investigation', 'Risk Only'), re.findall(r'\d+\.\d', QID['ap_progress'][1])))
INCOMPLETE = dict(zip(('Investigations', 'Risk-Only'), re.findall(r'\d+\.\d', QID['ap_incomplete'][1])))
BEYOND = re.search(r'(\d+)%', QID['ap_beyond'][1]).group(1)
yr_ = lambda y, k: YR[y][k] if y in YR else 'no yearly report read'

# words counted in the law, the rule and the policies -----------------------------------------------------------------
W1 = {
    WAC70: ['Twenty-four hours for emergent reports', 'Seventy-two hours for nonemergent reports', 'from the date and time the report was received', 'effective 6/5/26',
            'Attempt to complete investigations within 60 calendar days'],
    RCW26: ['within time frames established by the department in rule', 'In no case shall the investigation extend longer than 90 days'],
    RCW74: ['shall receive a private and individual face-to-face visit each month', 'no less than ten percent of the caregivers', 'shall annually provide data and information to the governor and the legislature'],
    USC: ['95 percent', 'not less than 50 percent', 'occur in the residence of the child involved'],
    P2310: ['Twenty-four hours for emergent responses', 'Seventy-two hours for non-emergent responses', 'intranet', 'Effective Date: June 5, 2026'],
    P4420: ['at a minimum of every calendar month', 'within seven calendar days', 'intranet', 'Effective Date: July 1, 2024'],
    P2200: ['intranet'],
    P4260: ['intranet', 'Attempt to minimize placement moves'],
    'dcyf/child-welfare-qa.html': ['timely CPS response, monthly worker visits, placement stability, permanency, recurrence, maltreatment in care, kinship care placement, and foster home monitoring'],
}
W2 = {
    WAC70: ['but not exceed beyond 90 calendar days unless', 'The investigation is being conducted under local county protocol, per chapter 26.44 RCW; or',
            'A law enforcement agency or prosecuting attorney has determined a longer investigation period is necessary', 'filed 4/14/26, effective 6/5/26', 'emergent', 'Provide an in-person response to',
            'using a risk assessment process to determine program type, risk level, and response time'],
    RCW26: ['accepted for investigation by the department', 'under a written protocol pursuant to',
            'and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary', 'screened in and accepted for departmental response',
            'Complete the family assessment response within 45 days of receiving the report', 'shall notify the proper law enforcement agency within 24 hours',
            'shall notify the law enforcement agency within 72 hours', 'face-to-face', 'in-person', 'in person', 'anonymous',
            'In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency', 'May interview children',
            'shall make reasonable efforts to learn the name, address, and telephone number of each person making a report',
            'If the department is unable to learn the information required under this subsection, the department shall only investigate cases in which',
            'The department believes there is a serious threat of substantial harm to the child',
            'The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim',
            'The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral',
            'Imminent danger, level of risk, number of previous child abuse or neglect reports'],
    WACCH: ['seventy-two hours', 'CPS must record a report from any source alleging child abuse or neglect',
            'CPS must assess or investigate all reports of alleged child abuse or neglect that meet the definitions',
            'CPS must maintain a record of reports received that are not investigated because they do not meet the definitions', 'CPS must investigate anonymous reports only as provided in', 'emergent'],
    RCW74: ['quality of care being provided is within the scope of the intent of the legislature as defined in',
            'No caregiver will receive an unannounced visit through the random selection process for two consecutive years', 'visit to that caregiver need not be unannounced',
            'The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services', 'Within available resources, the department shall recruit',
            'providing supports to kinship caregivers including guardianship assistance payments',
            'meeting the need for nonrelative family foster homes when children cannot be placed with relatives'],
    USC: ['under the responsibility of the State during a fiscal year', 'if each such child were so visited once every month while in such care',
          'then the percentage that would otherwise apply for purposes of subsection (a) for the fiscal year shall be reduced by'],
    P2310: ['within the following timeframes once intakes are received', 'Meet with the alleged victims or identified children or youth in-person for an IFF and assess for present danger', 'emergent'],
    P4420: ['Private individual face-to-face health and safety visits at a minimum of every calendar month', 'The first health and safety visit within seven calendar days of a child or youth',
            'initial placement or any change of placement', 'must not conduct more than four visits per year, with no two visits occurring consecutively'],
    P4260: ['Effective Date: July 1, 2024', 'Revised Date: July 1, 2024', 'Review Date: July 31, 2024'],
    'dcyf/cw-supplemental-dashboard.html': ['Data Source: DCYF. (October 2026). [July 2017-June 2026]. FamLink.'],
}
times = lambda spec: {rel: {p: text(rel).count(p) for p in ps} for rel, ps in spec.items()}
T11, T15 = times(W1), times(W2)
chap, stat = text(WACCH), text(RCW26)
T15['the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names'] = re.search(r'only as provided in RCW 26\.44\.030 \((\d+)\)', LAWTXT['WAC 110-30-0060(4)']).group(1)
_sent = chap[chap.rfind('110-30-0070 CPS responses'):chap.rfind('110-30-0080 ')]
T15['both_uses_of_emergent_in_the_chapter_are_in_the_sentence_on_time_frames'] = _sent.count('emergent') == 2 and 'Twenty-four hours for emergent reports; and (II) Seventy-two hours for nonemergent reports' in _sent
_s120 = chap[chap.rfind('110-30-0120 '):chap.rfind('110-30-0130 ')]
T15['times_seventy_two_hours_sits_under_the_heading_of_wac_110_30_0120'] = _s120.count('seventy-two hours')
T15['times_seventy_two_hours_appears_in_the_chapter_whatever_the_case'] = chap.lower().count('seventy-two hours')
_at = stat.index('If the department is unable to learn the information')
T15['the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information'] = str(max(
    (n for n in range(1, 30) if 0 <= stat.find(f'({n}) Upon receiving') < _at or 0 <= stat.find(f'({n})(a) ') < _at), default=0))
_raw = lambda rel: open(P(rel), encoding='utf-8', errors='replace').read()
target = lambda t: len(re.findall(r'\btarget\b', t, re.I))   # 'State Target' holds the whole word too
T15['times_state_target_or_the_whole_word_target_appears'] = {**{rel: target(text(rel)) for rel in (WAC70, RCW26, P2310)}, **{rel: target(_raw(rel)) for rel in (PF, PV)}}
FTF = [T15[RCW26][w] for w in ('face-to-face', 'in-person', 'in person')]
need(len(set(FTF)) == 1, 'the three words for seeing a person do not appear the same number of times')

# totals: the same groups and the same names as the answer key's, each value counted above ---------------------------------
TCF = VIEW[PV]['metadata']['custom_fields']
UPDATED = datetime.datetime.fromtimestamp(VIEW[PV]['rowsUpdatedAt'], datetime.timezone.utc).strftime('%Y-%m-%d')
cnt = lambda k: dict(sorted(collections.Counter(r[k] for r in ROWS).items()))
Y26 = '2026'
three = lambda y, i: sum(MOVES[s][y][i] for s in SETTINGS[1:])
POPS = collections.Counter(v[1] for v in RES.values())
POP, _n = POPS.most_common(1)[0]
POPY = [y for y in RES if RES[y][1] == POP]
T = {
    'T01_performance_file': {
        'name': VIEW[PV]['name'], 'attribution': VIEW[PV]['attribution'], 'rows': len(ROWS), 'columns': COLUMNS, 'measures': len(MEASURES), 'fiscal_years': YEARS, 'rows_by_fiscal_year': cnt('year'),
        'rows_by_measure': cnt('metric'), 'category_labels': len({r['category'] for r in ROWS}), 'rows_with_no_numerator': sum(1 for r in ROWS if not r['numerator'].strip()),
        'cells_equal_to_minus_99': MINUS99, 'posting_frequency': TCF['Temporal']['Posting Frequency'], 'period_of_time': TCF['Temporal']['Period of Time'], 'rows_updated_utc_date': UPDATED},
    'T02_first_contact_statewide': {
        'labels': labels(IFF['Total']), 'by_fiscal_year': FC, 'rows': len(fc_state),
        'years_where_total_compliant_is_the_sum_of_the_two': LEFT_C.count(0), 'years_where_total_required_is_the_sum_of_the_two': LEFT_R.count(0),
        'required_less_compliant_2026': {k: v[1] - v[0] for k, v in FC[Y26].items()}},
    'T03_monthly_visits_statewide': {
        'labels': labels(MV), 'by_fiscal_year': VIS,
        'same_file_2026': {'Months Required': VIS[Y26][1], 'Single Point in Time': CARE[Y26]['Single Point in Time'], 'Any 1+ Days': CARE[Y26]['Any 1+ Days']}},
    'T04_measures_with_several_rows_for_one_year_and_category': {
        'by_measure': SEV, 'measures_with_any': len(SEVERAL), 'statewide_years_in_which_every_row_reads_alike': ALIKE, 'licensed_foster_homes_monitored_statewide': SPREAD[LFHM],
        'labels_licensed_foster_homes_monitored': [state_rows(LFHM, '2017')[0][k] for k in ('numerator_value', 'denomintaor_value', 'rate_value')],
        'maltreatment_in_out_of_home_care_statewide': {m: SPREAD[m] for m in MAL}, 'recurrence_of_maltreatment_statewide': SPREAD[REC]},
    'T05_placement_moves_statewide': {
        'by_setting': MOVES, 'fiscal_years': PMY, 'rows_for_2026': sum(1 for r in ROWS if r['metric'] in PM.values() and r['year'] == Y26), 'rows': sum(len(v) for v in MOVES.values()),
        'years_where_days_of_the_three_named_settings_add_to_all': sum(three(y, 1) == MOVES['All Placements'][y][1] for y in PMY),
        'days_2025': {'three named settings added': three('2025', 1), 'All Placements': MOVES['All Placements']['2025'][1]}},
    'T06_reports_statewide': {
        'screened_in': {'labels': labels(SI), 'by_fiscal_year': SCR},
        'response_rate': {'labels': labels(RR), 'by_fiscal_year': RES, 'population_figure_repeated': POP, 'fiscal_years_with_that_figure': POPY}},
    'T07_children_in_out_of_home_care_statewide': {
        'performance_file_by_fiscal_year': CARE,
        'other_file': {'rows': len(OLD), 'first_fiscal_year': min(OLD), 'last_fiscal_year': max(OLD), 'point_in_time': {y: OLD[y] for y in BOTHY}},
        'fiscal_years_in_both_files': BOTHY, 'fiscal_years_where_the_two_files_agree': sum(v == 0 for v in LEFT.values()), 'other_file_less_performance_file': LEFT},
    'T08_certified_kin_statewide': {'labels': labels(KIN), 'by_fiscal_year': KINP},
    'T09_length_of_stay_and_reentry': {'median_length_of_stay': LOS, 'reentry': REENTRY},
    'T10_safe_reduction_file_statewide': {
        'rows': len(SAFE_ROWS), 'fiscal_years': SAFEY, 'by_fiscal_year': dict(SAFE),
        'fiscal_years_where_the_three_outcomes_add_to_all': sum(v['Placement'][0] + v['Re-Referral'][0] + v['Neither'][0] == v['All Outcomes'][0] for v in SAFE.values())},
    'T11_words_in_the_law_rule_and_policy': T11,
    'T12_printed_rates_against_their_own_numbers': {
        'statewide_rows_tested': TESTED, 'equal_when_rounded_once': TESTED - len(OFF), 'not_equal_when_rounded_once': len(OFF), 'of_those_equal_when_rounded_to_two_places_then_to_one': TWICE,
        'the_rows_measure_year_numerator_denominator_printed_rounded_once': OFF},
    'T13_statewide_row_against_the_six_region_rows': {
        'measures_with_numerators': ADDS, 'out_of_home_counts': OADDS,
        'fiscal_year_2026': {m: {'six regions added': add(six(m, Y26)), 'statewide row': trip(one(m, Y26))[:2]} for m in (MV, SI, KIN, IFF['Total'])},
        'response_rate': {'fiscal_years': len(RES), 'fiscal_years_in_which_total_is_the_six_regions_and_region_100_added': RR_ADDS,
                          'fiscal_year_2026': {'six regions added': add(six(RR, Y26)), 'Region 100': R100[Y26], 'Total': RES[Y26]}}},
    'T14_numbers_below_10': {
        'note_in_the_file': QID['file_note'][1], 'cells_equal_to_minus_99': MINUS99, 'numerators_or_denominators_from_0_to_9': sum(SMALL.values()), 'rows_holding_one': SMALL_ROWS, 'by_measure': SMALL,
        'rows_of_a_percent_measure_where_the_numerator_is_larger_than_the_denominator': dict(OVER)},
    'T15_words_read_after_the_second_reading': T15,
    'T16_first_contact_rows_in_detail': {
        'statewide_24_hours_rate_by_fiscal_year_2017_to_2026': [FC[y]['24 Hours'][2] for y in FC], 'statewide_first_contact_rate_rows': len(fc_state), 'of_those_under_95_0': len(FC_LOW),
        'the_row_under_95_0': FC_LOW[0], 'region_years': REGYEARS[0], 'region_years_where_24_hours_and_72_hours_add_to_total_compliant': REGYEARS[1],
        'region_years_where_24_hours_and_72_hours_add_to_total_required': REGYEARS[2], 'statewide_total_less_the_two_rows_added_compliant_by_fiscal_year': LEFT_C,
        'statewide_total_less_the_two_rows_added_required_by_fiscal_year': LEFT_R, 'measures_whose_name_holds_investigat': sum('investigat' in m.lower() for m in MEASURES),
        'fy2023_statewide_24_hours_compliant_and_total_required': FC['2023']['24 Hours'][:2], 'region_first_contact_rate_rows': len(reg_rows), 'region_rows_under_95_0': len(reg_low),
        'region_rows_under_95_0_by_label': LOW_LABEL, 'fiscal_years_that_hold_a_region_row_under_95_0': sorted({r['year'] for r in reg_low}),
        'region_rows_under_95_0_in_fy2026': sum(r['year'] == Y26 for r in reg_low), 'region_rows_under_95_0_under_total_by_fiscal_year': dict(LOW_TOTAL),
        'smallest_numerator_or_denominator_in_those_region_rows_is_10_or_more': min(min(N(r), DN(r)) for r in reg_low) >= 10},
    'T17_placement_moves_against_all_placements': {
        'fiscal_years': len(PMY), 'years_in_which_the_three_named_settings_moves_add_to_all_placements': sum(three(y, 0) == MOVES['All Placements'][y][0] for y in PMY),
        'fy2025_moves_of_the_three_named_settings_added': three('2025', 0), 'fy2025_moves_all_placements': MOVES['All Placements']['2025'][0]},
    'T18_dashboard_pictures': PIC,
    'T19_first_contact_in_the_yearly_reports_and_the_file': {
        'by_fiscal_year': BESIDE, 'state_target_as_printed': TARGET, 'times_the_counting_note_appears': NOTES, 'pages_in_each_report': PAGES,
        'yearly_report_rates_for_2023_to_2025_and_how_many_are_under_95': [len(LATE), sum(dec(x) < 95 for x in LATE)], 'file_total_rate': {y: FC[y]['Total'][2] for y in ('2023', '2024')}},
    'T20_first_contact_calendar_2023_in_the_2025_federal_report': {
        **CY, 'three_types_added': CYA, 'worked_out_percent_of_total': CYP, 'case_review_calendar_2023': CYREVIEW, 'case_review_percent_of_delays_beyond_the_agencys_control': BEYOND,
        'within_timeframe_as_printed_on_pdf_page_274': PROGRESS, 'rate_of_incomplete_timely_iffs_as_printed_on_pdf_page_16': INCOMPLETE, 'pages_in_the_report': len(PDF[APSR].pages)},
    'T21_first_contact_report_files': {
        'files': len(REPORTS6), 'receipt_sha256': bc.sha_f(PR('RECEIPT-first-contact-reports.tsv')), 'bytes_and_sha256': {n: [os.path.getsize(PR(n)), bc.sha_f(PR(n))] for n in sorted(REPORTS6)}},
    'inputs': {'files_in_receipt': len(receipt), 'files_not_matching_their_sha256': MISMATCH, 'receipt_sha256': bc.sha_f(P('RECEIPT.tsv'))},
}
ONE = "the statewide row ('State Wide', 'State-Wide' or 'Total') of each measure and fiscal year, read by column name"
GROUP = {   # group -> title, unit, how counted, documents
    'T01_performance_file': ('The performance file', 'as the file gives it', 'rows and distinct values of the saved file, and its own description', [PF, PV]),
    'T02_first_contact_statewide': ('First contact, statewide', 'compliant / total required / rate as printed, or fiscal years', ONE, [PF]),
    'T03_monthly_visits_statewide': ('Monthly visits, statewide', 'months with made visits / months required / rate as printed, or children', ONE, [PF]),
    'T04_measures_with_several_rows_for_one_year_and_category': ('Measures with several rows for one year and category', 'by measure: pairs of year and category with one row / with several / with several that differ; by year: rows / lowest rate / highest rate / distinct pairs of numbers where the file gives them',
                                                                 'rows grouped by measure, fiscal year and category; never added or averaged', [PF]),
    'T05_placement_moves_statewide': ('Placement moves, statewide', 'moves / days in placement / rate as printed, or rows, years, days', ONE, [PF]),
    'T06_reports_statewide': ('Calls, intakes and the response rate, statewide', 'numerator / denominator / rate as printed', ONE, [PF]),
    'T07_children_in_out_of_home_care_statewide': ('Children in out-of-home care, in two files', 'children, rows or fiscal years', ONE + '; the older file has one row a year', [PF, OLDF]),
    'T08_certified_kin_statewide': ('Certified kin, statewide', 'licensed kin providers / all kin providers / rate as printed', ONE, [PF]),
    'T09_length_of_stay_and_reentry': ('Median length of stay and reentry', "the rate cell as printed, by the file's own label and fiscal year", "every row of the two measures that is not a region row", [PF]),
    'T10_safe_reduction_file_statewide': ('The Safe Reduction file, statewide', 'intakes / percentage as printed, or rows, fiscal years', "rows whose filter is Region and whose category is Statewide", [SAFEF]),
    'T11_words_in_the_law_rule_and_policy': ('Words in the saved law, rule and policy', 'times the words appear', 'exact words counted in the text of the saved page', []),
    'T12_printed_rates_against_their_own_numbers': ('Printed rates against their own numbers', 'rows; in the list: measure / fiscal year / numerator / denominator / rate as printed / rounded once',
                                                    'numerator over denominator (times 100, or 1,000 for a rate per 1,000), half up to one decimal; the printed rate is the one shown everywhere else', [PF]),
    'T13_statewide_row_against_the_six_region_rows': ('The statewide row against the six region rows added', 'fiscal years with rows / in which the first number adds / in which the second adds; or the two sums',
                                                      'region rows are only added together, never printed one by one', [PF]),
    'T14_numbers_below_10': ('Numbers below 10', 'cells or rows', 'cells of the numerator and denominator columns that read 0 to 9; none is printed', [PF, PV]),
    'T15_words_read_after_the_second_reading': ('More words in the saved law, rule and policy', 'times the words appear, or as stated', 'exact words counted in the text of the saved page', []),
    'T16_first_contact_rows_in_detail': ('First contact, row by row', 'rows, fiscal years or rates as printed', ONE + '; region rows are counted and no region is named', [PF]),
    'T17_placement_moves_against_all_placements': ('Placement moves of the three named settings against All Placements', 'fiscal years or moves', 'the three settings added and set beside All Placements', [PF]),
    'T18_dashboard_pictures': ('The two dashboard pictures', 'bytes, sha256, pixels',
                               "measured from the file inside each .zip; the six region rates are held as a fingerprint only (sorted, joined by '/', sha256) and equal the six read by eye from the map", ['timely_cps_response', 'cps_response_rate']),
    'T19_first_contact_in_the_yearly_reports_and_the_file': ("First contact, the yearly reports beside the data file", 'yearly report rate / data file rate / data file less yearly report, in points; or as stated',
                                                             "the line of each yearly report's table, read from the text of its page, beside the file's State Wide rate as printed", [PF, *YEARLY.values()]),
    'T20_first_contact_calendar_2023_in_the_2025_federal_report': ("First contact in calendar year 2023, from the 2025 Annual Progress and Services Report", 'count / percent as printed, or as stated',
                                                                   'the State column only; the sums and the shares under three types added are worked out here and are not the department\'s own figures', [APSR]),
    'T21_first_contact_report_files': ('The six reports read for first contact', 'bytes / sha256, or files', 'each file checked against the pinned list and its receipt before anything is read', ['rep_receipt']),
    'inputs': ('The pinned inputs', 'files, or sha256', 'each file checked against the pinned list and the receipt before anything is read', ['receipt']),
}


def pairs(v):
    """A dictionary as a sorted list of [name, value]: names stay values, and the order is fixed."""
    return [[k, pairs(x)] for k, x in sorted(v.items())] if isinstance(v, dict) else v


is_pairs = lambda v: isinstance(v, list) and bool(v) and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and not isinstance(x[0], bool) for x in v)


def shown(v):
    """The value cell of the totals table: named values as 'name: value; ...', in brackets one level down; a list joined by ' / '."""
    if is_pairs(v):
        return '; '.join(f'{k}: ({shown(x)})' if is_pairs(x) else f'{k}: {shown(x)}' for k, x in v)
    if isinstance(v, list):
        return ' / '.join(shown(x) for x in v) if not (v and isinstance(v[0], list)) else '; '.join(shown(x) for x in v)
    return {True: 'yes', False: 'no'}[v] if isinstance(v, bool) else fv(v)


TOTPATH = []
CHANGED = 'the yearly reports stopped counting extensions and attempted contacts as compliant as of 12/2022, so the years before and after are not counted the same way'
both = lambda ks: '; '.join(f'{y}: ' + ' and '.join(f'{YR[y][k]} for {k}' for k in ks) for y in YR)
WITH = {   # where a total holds the file's rates for 2021 to 2025, its line names the yearly reports' rates too
    ('T02_first_contact_statewide', 'by_fiscal_year'): f" (the yearly reports print {both(('24 Hours', '72 Hours'))}; {CHANGED})",
    ('T16_first_contact_rows_in_detail', 'statewide_24_hours_rate_by_fiscal_year_2017_to_2026'): f" (the yearly reports print {both(('24 Hours', '72 Hours'))}; {CHANGED})",
    ('T16_first_contact_rows_in_detail', 'of_those_under_95_0'): f" (the yearly reports print rates under 95 on both measures in 2023, 2024 and 2025)",
    ('T16_first_contact_rows_in_detail', 'the_row_under_95_0'): f" (the yearly report for the same year prints {YR[LOWY]['24 Hours']})",
    ('T19_first_contact_in_the_yearly_reports_and_the_file', 'by_fiscal_year'): f' ({CHANGED})'}
for gi, (g, items) in enumerate(T.items(), 1):
    title, unit, rule, dk = GROUP[g]
    for i, (k, v) in enumerate(items.items()):
        tid = f'T{gi:02d}{chr(65 + i)}'
        page = k if k in PINNED else None
        words_ = f'on the saved page {k}' if page else k.replace('_', ' ')
        docs_ = [page] if page else dk or [WACCH, RCW26, WAC70, P2310, PF, PV]
        b.total(tid, f'{title}: {words_}{WITH.get((g, k), "")}', pairs(v), unit, rule, docs_)
        TOTPATH.append([tid, g, k])

# records ------------------------------------------------------------------------------------------------------------
spine, REC_ = [], {}


def rec(tag, stream, release, entity, id_system, name, fields, doc_key):
    rid = b.record(stream, release, entity, id_system, name, fields, doc_key)
    r = b.rec_by_id[rid]
    if rid not in {x['record_id'] for x in spine}:
        spine.append({'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r['release'], 'fields': r['fields'], 'visibility': 'public'})
    REC_[tag] = rid


PREL = f"{VIEW[PV]['name']}, rows updated {UPDATED}, read {READ}"
EID = 'dcyf-child-welfare-performance:'


def stat(tag, stream, name, key, m, y, t, lab, extra=None):
    """One statewide row of the performance file: its labels, its two numbers and the rate as the file prints it."""
    f = {'Measure (as the file prints it)': m, 'Area': 'Statewide', 'Fiscal Year': y, lab[0]: c_(t[0]), lab[1]: c_(t[1]), lab[2] + ' (as printed)': t[2]}
    f.update(extra or {})
    rec(tag, stream, PREL, EID + key + ':statewide:fy' + y, 'measure_and_state_fiscal_year', f'{name}, statewide, fiscal year {y}', f, PF)


LAB = labels(IFF['Total'])
for y in FC:
    f = {'Measure (as the file prints it)': 'Initial Face to Face', 'Area': 'Statewide', 'Fiscal Year': y}
    for k in IFF:
        f.update({f'{k}: {LAB[0]}': c_(FC[y][k][0]), f'{k}: {LAB[1]}': c_(FC[y][k][1]), f'{k}: {LAB[2]} (as printed)': FC[y][k][2]})
        if k != 'Total':
            f[f"{k}: The Yearly Report's Rate For The Same Year"] = yr_(y, k)
    rec(f'FC:{y}', 'dcyf_performance_first_contact_statewide', PREL, EID + 'first-contact:statewide:fy' + y, 'measure_and_state_fiscal_year', f'First contact, statewide, fiscal year {y}', f, PF)
YREC = 'dcyf-first-contact:'
for y in YR:
    f = {'Fiscal Year': y, 'Area': 'Statewide', 'How The Yearly Report Counts': 'its 24-hour line says extensions and attempted contacts are no longer counted as compliant as of 12/2022' if NOTES[y] else 'its lines carry no note on extensions or attempts'}
    for k, tg in zip(('24 Hours', '72 Hours'), TARGET[y]):
        f.update({f'{k}: Yearly Report Rate (as printed)': BESIDE[y][k][0], f'{k}: Data File Compliant Rate (as printed)': BESIDE[y][k][1], f'{k}: Data File Less Yearly Report (points)': BESIDE[y][k][2],
                  f'{k}: State Target (as the yearly report prints it)': tg})
    rec(f'YR:{y}', 'dcyf_first_contact_yearly_report_beside_data_file', f'Annual Quality Assurance Report for fiscal year {y}', YREC + 'two-sources:fy' + y, 'state_fiscal_year', f'First contact in two publications, fiscal year {y}', f, YEARLY[y])
APREL = '2025 Annual Progress and Services Report, dated June 30, 2024, State column only'
for kind, v in CY.items():
    f = {'Calendar Year': '2023', 'Area': 'Statewide', 'Kind Of Case (as printed)': kind, 'Total': c_(v['total'])}
    for p, lab in (('within', 'IFF Within Timeframe'), ('attempted', 'Attempted IFF Within Timeframe'), ('late_or_none', 'Late IFF/No or Attempted IFF')):
        f.update({lab: c_(v[p][0]), lab + ': Percent (as printed)': v[p][1]})
    rec(f'CY:{kind.replace(" ", "_")}', 'dcyf_federal_report_first_contact_calendar_year_2023', APREL, YREC + 'calendar-2023:' + kind, 'kind_of_case_as_printed', f'First contact in calendar year 2023, {kind}', f, APSR)
rec('CYREVIEW', 'dcyf_federal_report_case_review_calendar_year_2023', APREL, YREC + 'calendar-2023:case-review', 'review_item_as_printed', 'Review of case files, calendar year 2023',
    {'Calendar Year': '2023', 'Area': 'Statewide', 'Item (as printed)': QID['ap_reviewitem'][1], 'Cases Timely': c_(CYREVIEW[0]), 'Cases Reviewed': c_(CYREVIEW[1]), 'Percent (as printed)': CYREVIEW[2],
     'What It Is': 'a sample of cases, not all of them'}, APSR)
for y in VIS:
    stat(f'MV:{y}', 'dcyf_performance_monthly_visits_statewide', 'Monthly visits', 'monthly-visits', MV, y, VIS[y], labels(MV))
for y in SCR:
    stat(f'SI:{y}', 'dcyf_performance_screened_in_statewide', 'Calls and accepted intakes', 'screened-in', SI, y, SCR[y], labels(SI))
for y in RES:
    a = add(six(RR, y))
    stat(f'RR:{y}', 'dcyf_performance_response_rate_statewide', 'Response rate', 'response-rate', RR, y, RES[y], labels(RR),
         {'Six Region Rows Added: ' + labels(RR)[0]: c_(a[0]), 'Six Region Rows Added: ' + labels(RR)[1]: c_(a[1]),
          "Row Labeled 'Region 100': " + labels(RR)[0]: c_(R100[y][0]), "Row Labeled 'Region 100': " + labels(RR)[1]: c_(R100[y][1]), "Row Labeled 'Region 100': Rate (as printed)": R100[y][2]})
for y in KINP:
    stat(f'KIN:{y}', 'dcyf_performance_certified_kin_statewide', 'Certified kin', 'certified-kin', KIN, y, KINP[y], labels(KIN))
for s in SETTINGS:
    for y in PMY:
        stat(f'PM:{s}:{y}', 'dcyf_performance_placement_moves_statewide', f'Placement moves, {s}', 'placement-moves:' + s, PM[s], y, MOVES[s][y], labels(PM[s]))
for y in CARE:
    rec(f'OOH:{y}', 'dcyf_performance_out_of_home_care_statewide', PREL, EID + 'out-of-home:statewide:fy' + y, 'measure_and_state_fiscal_year', f'Children in out-of-home care, statewide, fiscal year {y}',
        {'Area': 'Statewide', 'Fiscal Year': y, 'Entry': c_(CARE[y]['Entry']), 'Exit': c_(CARE[y]['Exit']), 'Single Point in Time': c_(CARE[y]['Single Point in Time']), 'Any 1+ Days': c_(CARE[y]['Any 1+ Days'])}, PF)
OLDREL = f"{VIEW[OLDV]['name']}, read {READ}"
for y in BOTHY:
    rec(f'OLD:{y}', 'dcyf_out_of_home_care_single_point_in_time_older_file', OLDREL, 'dcyf-out-of-home-care:fy' + y, 'state_fiscal_year', f'State fiscal year {y}, older file',
        {'State Fiscal Year': y, 'Children In Out-Of-Home Care On The Last Day': c_(OLD[y]), 'Performance File, Single Point in Time': c_(CARE[y]['Single Point in Time']),
         'Older File Less Performance File': c_(LEFT[y])}, OLDF)
SAFEREL = f"{VIEW[SAFEV]['name']}, read {READ}"
for y in SAFEY:
    f = {'State Fiscal Year': y, 'Area': 'Statewide'}
    for k in ('All Outcomes', 'Placement', 'Re-Referral', 'Neither'):
        f.update({k + ': Intakes': c_(SAFE[y][k][0]), k + ': Percentage (as printed)': SAFE[y][k][1]})
    rec(f'SAFE:{y}', 'dcyf_safe_reduction_outcomes_statewide', SAFEREL, 'dcyf-safe-reduction:statewide:' + y.lower(), 'state_fiscal_year', f'Safe Reduction file, statewide, {y}', f, SAFEF)
for tag, m, t in (('LOS', 'Median Length of Stay', LOS), ('RE', 'Reentry', REENTRY)):
    for k, v in t.items():
        f = {'Measure (as the file prints it)': m, 'Label (as the file prints it)': k}
        f.update({f'Fiscal Year {y} (as printed)': x for y, x in sorted(v.items())})
        rec(f'{tag}:{k}', 'dcyf_performance_length_of_stay_and_reentry_by_label', PREL, EID + ('median-length-of-stay:' if tag == 'LOS' else 'reentry:') + k, 'measure_and_label_as_printed', f'{m}, {k}', f, PF)
for m in MEASURES:
    f = {'Measure (as the file prints it)': m, 'Rows In The File': c_(T['T01_performance_file']['rows_by_measure'][m]), 'Pairs Of Year And Category With One Row': c_(SEV[m][0]),
         'Pairs With Several Rows': c_(SEV[m][1]), 'Pairs Whose Several Rows Differ': c_(SEV[m][2]), 'Numerators Or Denominators From 0 To 9 (counted, not shown)': c_(SMALL.get(m, 0))}
    if OVER.get(m):
        f['Rows Whose Numerator Is Larger Than The Denominator (counted, not shown)'] = c_(OVER[m])
    rec(f'MEAS:{m}', 'dcyf_performance_file_measures', PREL, EID + 'measure:' + m, 'measure_name_as_printed', m, f, PF)
for m in SPREAD:
    for y, v in SPREAD[m].items():
        f = {'Measure (as the file prints it)': m, 'Area': 'Statewide', 'Fiscal Year': y, 'Rows For The Year': c_(v[0]), 'Lowest Rate In Any Row (as printed)': v[1], 'Highest Rate In Any Row (as printed)': v[2]}
        if len(v) > 3:
            f['Distinct Pairs Of Numbers In Those Rows'] = c_(v[3])
        if y in ALIKE.get(m, {}):
            f['Every Row Of The Year Reads'] = fv(ALIKE[m][y])
        rec(f'SEV:{m}:{y}', 'dcyf_performance_measures_with_several_rows_statewide', PREL, EID + 'several-rows:' + m + ':fy' + y, 'measure_and_state_fiscal_year', f'{m}, statewide, fiscal year {y}', f, PF)
for m, v in {**ADDS, **OADDS}.items():
    f = {'Measure (as the file prints it)': m, 'Fiscal Years With Rows': c_(v[0])}
    if m in ADDS:
        f.update({'Fiscal Years In Which The Six Region Rows Add To The Statewide Row: Numerator': c_(v[1]), 'Fiscal Years In Which The Six Region Rows Add To The Statewide Row: Denominator': c_(v[2])})
    else:
        f.update({'Fiscal Years In Which The Six Region Rows Add To The Total Row': c_(v[1]), 'Fiscal Years In Which The Age Rows Add To The Total Row': c_(v[2])})
    if m in (MV, SI, KIN, IFF['Total'], RR):
        a, t = add(six(m, Y26)), trip(one(m, Y26))
        f.update({'Fiscal Year 2026: Six Region Rows Added': fv(a), 'Fiscal Year 2026: Statewide Row': fv(t[:2])})
    rec(f'RA:{m}', 'dcyf_performance_statewide_row_beside_six_regions_added', PREL, EID + 'regions-added:' + m, 'measure_name_as_printed', m + ', regions added', f, PF)
for k, pic in PICTURES.items():
    f = {'How Read': BY_EYE}
    f.update({eye_label(a): v for a, v in pic['read'].items()})
    f['Six Rates On The Map'] = 'not printed here; the six read by eye are the same six numbers as the six region rates in the data file for fiscal year 2026, compared by fingerprint'
    rec(f'DASH:{k}', 'dcyf_dashboard_picture_read_by_eye', f'the static picture of the first tab, saved {READ}', 'dcyf-dashboard-picture:' + k, 'dashboard_and_tab', pic['read']['Heading'] + ' (dashboard picture)', f, k)
rec('RULE:days', 'rule_and_statute_wording_side_by_side', f'as published and read on {READ}', 'wa-law:WAC 110-30-0070(1)(b) beside RCW 26.44.030(13)(a)', 'washington_law_citation', 'An investigation longer than 90 days',
    {'The Rule': 'WAC 110-30-0070(1)(b)', 'The Statute': 'RCW 26.44.030(13)(a)', 'Word That Joins The Two Conditions In The Rule': re.search(r'chapter 26\.44 RCW; (or|and) \(ii\)', LAWTXT['WAC 110-30-0070(1)(b)']).group(1),
     'Word That Joins The Two Conditions In The Statute': re.search(r'RCW 26\.44\.180 (or|and) a law enforcement', LAWTXT['RCW 26.44.030(13)(a)']).group(1)}, WAC70)
rec('RULE:anon', 'rule_and_statute_wording_side_by_side', f'as published and read on {READ}', 'wa-law:WAC 110-30-0060(4) beside RCW 26.44.030', 'washington_law_citation', 'Reports whose maker is not known',
    {'The Rule': 'WAC 110-30-0060(4)', 'Subsection Of RCW 26.44.030 The Rule Names': T15['the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names'], "Times 'anonymous' Appears In RCW 26.44.030": str(T15[RCW26]['anonymous']),
     "Subsection Of RCW 26.44.030 That Holds The Words 'unable to learn the information'": T15['the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information']}, WACCH)
JOIN = [b.rec_by_id[REC_['RULE:days']]['fields'][k] for k in ('Word That Joins The Two Conditions In The Rule', 'Word That Joins The Two Conditions In The Statute')]

# the measured numbers the sentences carry ---------------------------------------------------------------------------------
t16 = T['T16_first_contact_rows_in_detail']
V = {k: fv(v) for k, v in {
    'ftf_words': FTF[0], 'fc_years': len(FC), 'tc_adds': LEFT_C.count(0), 'tr_adds': LEFT_R.count(0), 'fc26_left_r': LEFT_R[-1], 'fc26_left_c': LEFT_C[-1], 'fc26_less': FC[Y26]['Total'][1] - FC[Y26]['Total'][0],
    'fc23_rate': FC_LOW[0][2], 'fc_low_year': LOWY, 'fc23_n': FC[LOWY]['24 Hours'][0], 'fc23_d': FC[LOWY]['24 Hours'][1], 'fc_other': len(fc_state) - len(FC_LOW), 'reg_rows': len(reg_rows), 'reg_low': len(reg_low),
    'reg_low_24': LOW_LABEL['24 Hours'], 'reg_low_first': min(r['year'] for r in reg_low), 'reg_low_last': max(r['year'] for r in reg_low), 'reg_low_2026': t16['region_rows_under_95_0_in_fy2026'],
    'reg_low_total': LOW_LABEL['Total'], 'reg_low_total_year': next(iter(LOW_TOTAL)), 'mv26_d': VIS[Y26][1], 'pit26': CARE[Y26]['Single Point in Time'], 'any26': CARE[Y26]['Any 1+ Days'], 'mv_years': len(VIS),
    'mv26_reg_d': add(six(MV, Y26))[1], 'measures': len(MEASURES), 'several': len(SEVERAL), 'mal_first': min(SPREAD[MAL[0]]), 'mal_last': max(SPREAD[MAL[0]]), 'pm_years': len(PMY), 'pm25_three': three('2025', 0),
    'pm25_all': MOVES['All Placements']['2025'][0], 'rr_years': len(RES), 'rr26_n': RES[Y26][0], 'pop': POP, 'pop_first': POPY[0], 'pop_last': POPY[-1], 'si26_reg_d': add(six(SI, Y26))[1], 'si26_d': SCR[Y26][1],
    'multi_value': '/'.join(sorted(set(REENTRY['Multi-Unknown'].values()))), 're_years': len(REENTRY['Total']), 'safe25': SAFE['FY2025']['All Outcomes'][0], 'si25_n': SCR['2025'][0], 'small_cells': sum(SMALL.values()),
    'small_rows': SMALL_ROWS, 'over_rows': OVER[LFHM], 'anon': T15[RCW26]['anonymous'], 'updated': UPDATED,
    **{f'y{y}_{k[:2]}': YR[y][k] for y in YR for k in YR[y]}, **{f'd{y}_{k[:2]}': BESIDE[y][k][2] for y in YR for k in YR[y]}, 'tot23': FC['2023']['Total'][2], 'tot24': FC['2024']['Total'][2],
    't_old24': TARGET['2021'][0], 't_old72': TARGET['2021'][1], 't_new': TARGET['2023'][0],
    **{f'{a}_{p}': v[p] if p == 'total' else v[p][0] for a, v in zip(('far', 'inv', 'ro'), CY.values()) for p in ('total', 'within', 'attempted', 'late_or_none')},
    **{f'{a}_{p}_pc': v[p][1] for a, v in zip(('far', 'inv', 'ro'), CY.values()) for p in ('within', 'attempted', 'late_or_none')},
    **{f'cy_{p}': v for p, v in CYA.items()}, 'cy_pc': CYP['within'], 'cy_both_pc': CYP['within_and_attempted'], 'rev_n': CYREVIEW[0], 'rev_d': CYREVIEW[1], 'rev_pc': CYREVIEW[2], 'beyond': BEYOND,
    'pr_far': PROGRESS['FAR'], 'pr_inv': PROGRESS['Investigation'], 'pr_ro': PROGRESS['Risk Only'], 'inc_inv': INCOMPLETE['Investigations'], 'inc_ro': INCOMPLETE['Risk-Only'], 'fc26_24': FC[Y26]['24 Hours'][2], 'apsr_pages': len(PDF[APSR].pages)}.items()}

# WORDS-BEGIN: the sentences (the key's wording; every measured number is a field) and, for each, what it cites
SAYS = {
    'F01': [
        ('WAC 110-30-0070 says the department must provide an in-person response to alleged victims or identified children or youth within twenty-four hours for emergent reports and seventy-two hours for nonemergent reports, from the date and time the report was received',
         'L:WAC 110-30-0070(1)(a)(ii)'),
        ('RCW 26.44.030(13)(a) says that for reports of alleged abuse or neglect that are accepted for investigation by the department, the investigation shall be conducted within time frames established by the department in rule; that subsection is about investigations',
         'L:RCW 26.44.030(13)(a)'),
        ('RCW 26.44.030(12)(a) says the department shall use one of two responses to reports that are screened in and accepted for departmental response: investigation, or family assessment; (14)(c) says the family assessment response is to be completed within 45 days of receiving the report, with exceptions it lists',
         'L:RCW 26.44.030(12)(a) L:RCW 26.44.030(14)(c)'),
        ("RCW 26.44.030 as saved prints no time within which a child must be seen: the words 'face-to-face', 'in-person' and 'in person' appear {ftf_words} times in the section; the 24 and 72 hours are in the rule and in the department's policy 2310, not in that section",
         'D:law/rcw_26.44.030.htm L:WAC 110-30-0070(1)(a)(ii) Q:p2310_time'),
        ("the rule read is the text in effect on the day it was saved; its history note reads 'filed 4/14/26, effective 6/5/26'; the text in force before June 5, 2026 was not read",
         'Q:wac_history'),
        ("the file does not define 'Compliant' or 'Total Required'; it does not say whether one unit is a report, a child or a visit, or whether an attempt, an extension or an exception counts as compliant; the department's yearly reports to the Legislature print lower first contact rates for fiscal years 2023, 2024 and 2025, and their 24-hour line carries a note that extensions and attempted contacts are no longer counted as compliant (F12)",
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json Q:yr2023_24 Q:yr2024_24 Q:yr2025_24'),
        ("the department's policy 2310 says its procedures are on the department's intranet; they were not read",
         'Q:p2310_intranet'),
        ('in each of the six regions and each of the {fc_years} years the 24 Hours and 72 Hours rows add exactly to the Total row; in the State Wide rows they add to the Total row in {tc_adds} of {fc_years} years for compliant and in {tr_adds} of {fc_years} for total required; for fiscal year 2026 the State Wide Total row holds {fc26_left_r} more in total required and {fc26_left_c} more in compliant than the two rows added; the file does not say why',
         'R:FC:2026 R:RA:Initial Face to Face: Total D:opendata/642c-ux29_rows.csv'),
        ("{fc26_less} is total required less compliant in the file's Total row for fiscal year 2026; the file does not say what happened in those, and this packet does not say that any child was left unseen or harmed",
         'R:FC:2026'),
        ("the department's policy 2310, effective June 5, 2026, says the department is required to meet with the alleged victims or identified children or youth in-person within twenty-four hours for emergent responses and seventy-two hours for non-emergent responses, 'once intakes are received'; the rule's clock runs 'from the date and time the report was received'; nothing read says whether those are the same moment",
         'Q:p2310_time L:WAC 110-30-0070(1)(a)(ii)'),
        ("the department's own dashboard, read by eye from a picture saved on 2026-12-23, labels this measure 'Percent Seen in Timeframe' and says a worker must make face-to-face contact with the child within 24 hours or within 72 hours of receipt of the report; its 72-hour sentence names both a CPS investigation and a CPS Family Assessment Response; those are the dashboard's words, and the data file itself still defines nothing",
         'R:DASH:timely_cps_response'),
        ("the same picture draws a line labeled 'State Target 95% or greater' on both of its charts, across all ten fiscal years; the picture does not say where that target comes from or for which years it applied, and it is not in the rule, the statute, policy 2310 or the data file as read; the department's yearly reports print it as '{t_new}' for fiscal years 2023, 2024 and 2025, and print other targets for 2021 and 2022: '{t_old24}' for emergent and '{t_old72}' for non-emergent referrals",
         'R:DASH:timely_cps_response R:YR:2021 R:YR:2022 R:YR:2023 R:YR:2024 R:YR:2025'),
        ("the scale under the picture's map is labeled 'Compliance' and runs from 95.0 to 99.1; that is the dashboard's word, used beside its 'Percent Seen in Timeframe'",
         'R:DASH:timely_cps_response'),
        ("the file's State Wide rate for 24 Hours reads {fc23_rate} for fiscal year 2023 ({fc23_n} of {fc23_d}), which is under 95; the other {fc_other} State Wide first contact rates in the file, three labels over {fc_years} years, read 95.0 or more; that is the file's count only: the department's yearly reports print rates under 95 on both measures in each of fiscal years 2023, 2024 and 2025, {y2023_24}, {y2024_24} and {y2025_24} for 24 hours and {y2023_72}, {y2024_72} and {y2025_72} for 72 hours (F12)",
         'R:FC:2023 R:YR:2023 R:YR:2024 R:YR:2025'),
        ("that count is of State Wide rows only; the file's {reg_rows} region rows for first contact hold {reg_low} that read under 95.0: {reg_low_24} under the 24 Hours label, in fiscal years {reg_low_first} to {reg_low_last} ({reg_low_2026} of them in 2026), and {reg_low_total} under Total, both in {reg_low_total_year}; no region is named here; this too is the file's count, and the yearly reports print no region rates to set beside it",
         'D:opendata/642c-ux29_rows.csv D:CW-QualityAssurance-2025.pdf'),
        ('that state target for first contact is a different thing from the federal 95 percent for monthly caseworker visits in 42 U.S.C. 624(f)',
         'R:DASH:timely_cps_response L:42 U.S.C. 624(f)(1)(A)'),
        ("every first contact rate from the file is printed as the file's 'Compliant Rate'; for fiscal years 2021 to 2025 the yearly report's rate for the same year is printed beside it; for fiscal years 2017 to 2020 and 2026 no yearly report was read, and the page says so",
         'R:FC:2023 R:YR:2021 R:YR:2022 R:YR:2023 R:YR:2024 R:YR:2025 G:G21'),
    ],
    'F12': [
        ('the rule read is the text in effect on the day it was saved, effective June 5, 2026; fiscal years 2021 to 2025 fall under earlier text, which was not read',
         'L:WAC 110-30-0070(1)(a)(ii) Q:wac_history'),
        ("the yearly rates are from the department's Annual Quality Assurance Reports for fiscal years 2021 to 2025, which cite RCW 43.216.022 and RCW 74.13.260; the file's rates are its State Wide 'Compliant Rate' rows; both rates are printed for every year, side by side, in the same size",
         'Q:rep_law R:YR:2021 R:YR:2022 R:YR:2023 R:YR:2024 R:YR:2025 R:FC:2023'),
        ('for fiscal years 2021 and 2022 the two sources are within 0.1 of a point of each other on both measures; for 2023, 2024 and 2025 the file reads higher by {d2023_24}, {d2024_24} and {d2025_24} points for 24 hours and by {d2023_72}, {d2024_72} and {d2025_72} points for 72 hours',
         'R:YR:2021 R:YR:2022 R:YR:2023 R:YR:2024 R:YR:2025'),
        ("from the report for fiscal year 2023 on, the 24-hour line reads 'Children in emergent reports seen within 24 hours' and carries the note '(As of 12/2022, time extensions and attempted contacts are no longer counted as compliant)'; the 72-hour line reads 'Children in non-emergent reports seen within 72 hours' and carries no such note; the reports for 2021 and 2022 call the lines 'Timely response in emergent referrals' and 'Timely response in non-emergent referrals'",
         'Q:yr2023_24 Q:yr2023_72 Q:yr2024_24 Q:yr2024_72 Q:yr2025_24 Q:yr2025_72 Q:yr2021_24 Q:yr2021_72 Q:yr2022_24 Q:yr2022_72'),
        ("the yearly report's 24-hour rate goes from {y2022_24} for fiscal year 2022 to {y2023_24} for 2023, the year the counting changed; the two are not counted the same way, so the change between them is not a measure of how practice changed; the same holds for 72 hours, which goes from {y2022_72} to {y2023_72}; fiscal year 2023 began in July 2022, five months before the change, and the report does not say how those months were counted",
         'R:YR:2022 R:YR:2023 Q:yr2023_24'),
        ("the state target the reports print also changes with fiscal year 2023, from '{t_old24}' for emergent and '{t_old72}' for non-emergent to '{t_new}' for both; the reports do not say why",
         'R:YR:2021 R:YR:2022 R:YR:2023 R:YR:2024 R:YR:2025 Q:rep_target'),
        ("the department's 2025 Annual Progress and Services Report, dated June 30, 2024, says of January to May 2023 that 'the data appears to show that timeliness of IFF's was significantly reduced. This is erroneous as prior to the elimination of extensions the data showed children who were seen within the timeframes and cases where an extension was entered as compliant. The data now shows the children who were seen within the timeframe.' IFF is the initial face-to-face contact",
         'Q:ap_erroneous Q:ap_date'),
        ("the same report compares case reviews with 'administrative data from FamLink', the department's case system, before extensions were removed: 'without the extensions factored in, the data looked nearly identical. When extensions were included, the data looked very different which was deceiving to staff and leadership. This led staff and leadership to believe there were a higher percentage of timely face-to-face visits with alleged victims happening than what was occurring'; and that 'In December 2022, a policy memo was issued that eliminated IFF extensions for CW staff'. CW is child welfare. Those words are about extensions, not attempts, and the page does not mention the public data file",
         'Q:ap_compare Q:ap_memo'),
        ("the same report lists the 'CW Management Dashboard' as modified in Apr-23: 'Update IFF performance measure to not include extensions or attempted IFFs as compliance as of December 2022, per new memo on practice change'; that is one named internal dashboard, and nothing read says whether the public data file was changed the same way",
         'Q:ap_dash'),
        ("the same report has a table for calendar year 2023, 'Timeliness of IFF's by Case Type and Region'; for the State it prints, for CPS-FAR, {far_total} with {far_within} ({far_within_pc}%) within timeframe, {far_attempted} ({far_attempted_pc}%) attempted within timeframe and {far_late_or_none} ({far_late_or_none_pc}%) under 'Late IFF/No or Attempted IFF'; for CPS-Investigation, {inv_total} with {inv_within} ({inv_within_pc}%), {inv_attempted} ({inv_attempted_pc}%) and {inv_late_or_none} ({inv_late_or_none_pc}%); for CPS-Risk Only, {ro_total} with {ro_within} ({ro_within_pc}%), {ro_attempted} ({ro_attempted_pc}%) and {ro_late_or_none} ({ro_late_or_none_pc}%)",
         'R:CY:CPS-FAR R:CY:CPS-Investigation R:CY:CPS-Risk_Only'),
        ('added together by the lane, that is {cy_within} within timeframe and {cy_attempted} attempted within timeframe, of {cy_total}: {cy_pc} percent, and {cy_both_pc} percent with the attempts; the three rows add to {cy_total_less_the_three_rows} fewer than the totals, and the report does not say why; it does not say whether one unit is a report, a child or a visit',
         'R:CY:CPS-FAR R:CY:CPS-Investigation R:CY:CPS-Risk_Only'),
        ("that table is split by kind of case, not by 24 and 72 hours, so neither figure can be set against one line of the yearly report; the nearest rates in the data file are its Total rows, {tot23} for fiscal year 2023 and {tot24} for 2024, which are near {cy_both_pc} and not equal to it; that the file's 24 Hours rate for fiscal year 2026 also reads {fc26_24} is a coincidence",
         'R:CY:CPS-FAR R:FC:2023 R:FC:2024 R:FC:2026'),
        ("the same report prints other calendar year 2023 figures, naming the same source: 'FAR intakes were completed within timeframes at {pr_far}%, Investigation intakes at {pr_inv}% and Risk Only Intakes at {pr_ro}%', where its table prints {far_within_pc}, {inv_within_pc} and {ro_within_pc}; the report does not say why they differ (G23)",
         'Q:ap_progress Q:ap_source R:CY:CPS-FAR G:G23'),
        ("the same report prints a separate review of case files for calendar year 2023: {rev_n} of {rev_d}, {rev_pc}%, for 'Timeliness of Initiating Investigations of Reports of Maltreatment'; it says the data after the change 'is more consistent with the CCRT sample data'; that review is a sample of cases, not all of them",
         'R:CYREVIEW Q:ap_erroneous'),
        ("on why contact was late, the same report says that in {beyond}% of the delayed cases in that review the reason was beyond the agency's control, which 'can include an inability to locate the alleged victim or victims despite multiple attempts at various locations'; it also says of 24-hour intakes that 'the caseworker made multiple attempts in the first 24 hours, however, did not continue these attempts'; that {beyond}% is a share of a small number of cases, and the count is left out because this packet prints no number under 10; the two statements are printed together",
         'Q:ap_beyond Q:ap_locate Q:ap_attempts'),
        ("the lane's reading, which the department has not stated: since December 2022 the data file appears to go on counting as compliant contacts the yearly report no longer counts, such as attempts; it rests on the two sources agreeing before the change and not after it, on the report's own note, and on the calendar year 2023 table, where seen and attempted together come near the file's rates; other explanations are possible, and the department can say which is right",
         'R:YR:2021 R:YR:2023 Q:yr2023_24 R:CY:CPS-FAR G:G20'),
        ("the yearly reports name the department's Agency Performance Page (the 2021 report calls it the Agency Performance Dashboard), whose metrics they say are updated annually, so that 'results may vary slightly'; the data file is titled 'CW Agency Performance Dashboard Summary Data'; none of the publications read explains a difference of {d2025_72} to {d2025_24} points",
         'Q:rep_vary21 Q:rep_vary D:opendata/642c-ux29_view.json'),
        ("the dashboard picture saved on 2026-12-23 labels its axis 'Percent Seen in Timeframe', and its six region rates for fiscal year 2026 are the data file's; no yearly report for fiscal year 2026 was found to set beside them",
         'R:DASH:timely_cps_response G:G21'),
        ('a rate of {y2025_24} does not mean the other children were never seen: the measure is whether contact was made within 24 hours, and the yearly reports do not say what happened after that',
         'R:YR:2025 Q:yr2025_24'),
        ('nothing here says which rate is right, why both are published, or that anyone meant to mislead',
         'G:G20'),
    ],
    'F02': [
        ('RCW 74.13.031(8) says children in out-of-home care and in-home dependencies and their caregivers shall receive a private and individual face-to-face visit each month',
         'L:RCW 74.13.031(8)'),
        ("RCW 74.13.031(8) also says the department shall randomly select no less than ten percent of the caregivers currently providing care to receive one unannounced face-to-face visit in the caregiver's home per year; that no caregiver will receive an unannounced visit through the random selection process for two consecutive years; and that if the caseworker makes a good faith effort to conduct the unannounced visit to a caregiver and is unable to do so, that month's visit to that caregiver need not be unannounced",
         'L:RCW 74.13.031(8)'),
        ("the subsection ends: 'The department shall conduct the monthly visits with children and caregivers to whom it is providing child welfare services.'",
         'L:RCW 74.13.031(8), closing sentence'),
        ('42 U.S.C. 624(f)(1)(A), as printed in the 2023 edition of the United States Code, says each State shall take such steps as are necessary to ensure that the total number of visits made by caseworkers on a monthly basis to children in foster care under the responsibility of the State during a fiscal year is not less than 90 percent (or, in the case of fiscal year 2015 or thereafter, 95 percent) of the total number of such visits that would occur during the fiscal year if each such child were so visited once every month while in such care; 624(f)(2)(A) says not less than 50 percent of the total number of visits made by caseworkers to children in foster care under the responsibility of the State during a fiscal year are to occur in the residence of the child involved; any change to the section after that edition was not read',
         'L:42 U.S.C. 624(f)(1)(A) L:42 U.S.C. 624(f)(2)(A)'),
        ("the file's measure is 'Months with Made Visits' over 'Months Required'; it does not say whose visits it counts, which children are in it, or how a month is counted",
         'R:MV:2026'),
        ('for fiscal year 2026 the file lists {mv26_d} months required, {pit26} children in out-of-home care at a single point in time and {any26} in care for one or more days; the file does not say how these relate, so the measure is not read as covering every child in every month',
         'R:MV:2026 R:OOH:2026'),
        ('the six region rows do not add to the State-Wide row in any of the {mv_years} years: for fiscal year 2026 they add to {mv26_reg_d} months required and the State-Wide row reads {mv26_d}; the file does not say why',
         'R:MV:2026 R:RA:Monthly Visits'),
        ('the file is not said to be the federal measure, so its rate is not set beside the federal 95 percent',
         'D:opendata/642c-ux29_rows.csv'),
        ("none of the file's {measures} measures is labeled as visits in the child's residence or as unannounced visits to caregivers",
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json'),
        ('42 U.S.C. 624(f)(1)(B) and (f)(2)(B) say that if the Secretary determines that a State has failed to comply for a fiscal year, the percentage that would otherwise apply for purposes of subsection (a) shall be reduced by 1, 3 or 5; no such determination about Washington was read',
         'L:42 U.S.C. 624(f)(1)(B) L:42 U.S.C. 624(f)(2)(B)'),
        ("the department's policy 4420, effective July 1, 2024, says caseworkers must conduct private individual face-to-face health and safety visits at a minimum of every calendar month; the statute says each month; the policy lists the children and youth this covers, and that list is not restated here",
         'Q:p4420_month'),
        ("policy 4420 also speaks of the first health and safety visit within seven calendar days of a child or youth's initial placement or any change of placement, and says other qualified department employees must not conduct more than four visits per year, with no two visits occurring consecutively; none of the file's {measures} measures is labeled as either",
         'Q:p4420_seven Q:p4420_four'),
        ("policy 4420 says its procedures are on the department's intranet; they were not read",
         'Q:p4420_intranet'),
    ],
    'F03': [
        ('RCW 74.13.031(8) says the department shall monitor placements of children in out-of-home care and in-home dependencies to assure the safety, well-being, and quality of care being provided is within the scope of the intent of the legislature as defined in RCW 74.13.010 and 74.15.010; those two sections were not read for this key',
         'L:RCW 74.13.031(8)'),
        ("in {several} of the file's {measures} measures there is more than one row for the same fiscal year and category, and no column says what tells the rows apart",
         'D:opendata/642c-ux29_rows.csv'),
        ('the rows are never added or averaged; where they differ, the lowest and the highest are shown and no one row is called the value',
         'R:SEV:Licensed Foster Homes Monitored:2024'),
        ("the three 'Maltreatment in OOH Per 100000 Days' measures carry a rate only, with no numerator and no denominator, for fiscal years {mal_first} to {mal_last}; the file has no such rows for 2025 or 2026",
         'R:SEV:Maltreatment in OOH Per 100000 Days All:2024'),
        ('the file does not define these measures, and they are not set beside any federal figure',
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json'),
        ("the file does not say which law or rule 'Licensed Foster Homes Monitored' measures",
         'R:MEAS:Licensed Foster Homes Monitored'),
        ('nothing here is about any one child, home or facility',
         'D:opendata/642c-ux29_rows.csv'),
    ],
    'F04': [
        ("the department's policy 4260 says caseworkers must attempt to minimize placement moves for children or youth in out-of-home care; the policy says its procedures are on the department's intranet, and they were not read",
         'Q:p4260_min Q:p4260_intranet'),
        ("the policy page prints 'Effective Date: July 1, 2024', 'Revised Date: July 1, 2024' and 'Review Date: July 31, 2024'; the policy also says whom caseworkers are to notify, and that part is not restated here",
         'Q:p4260_dates'),
        ('neither the days nor the moves of the three named settings add to All Placements in any of the {pm_years} years: for fiscal year 2025 the three hold {pm25_three} moves and All Placements holds {pm25_all}; the file does not say what else All Placements holds',
         'R:PM:All Placements:2025 R:PM:Congregate Care:2025 R:PM:Kinship Care:2025 R:PM:Non-Kinship Foster Care:2025'),
        ('the file has no placement move rows for fiscal year 2026',
         'D:opendata/642c-ux29_rows.csv'),
        ("the file does not define a move or 'Congregate Care' and names no facility, agency or home; nothing here is about any one of them",
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json'),
        ('no reason is given for any difference between settings or years',
         'D:opendata/642c-ux29_rows.csv'),
    ],
    'F05': [
        ('WAC 110-30-0060 says CPS must record a report from any source alleging child abuse or neglect; must assess or investigate all reports of alleged child abuse or neglect that meet the definitions of child abuse or neglect; and must maintain a record of reports received that are not investigated because they do not meet the definitions',
         'L:WAC 110-30-0060(1) L:WAC 110-30-0060(3) L:WAC 110-30-0060(5)'),
        ("RCW 26.44.030(12)(a) speaks of reports 'that are screened in and accepted for departmental response'; the file does not say that its 'Accepted Intake' or its 'Screened In Rate' is that",
         'L:RCW 26.44.030(12)(a)'),
        ("the file's labels are 'Accepted Intake' over 'Calls' and 'Accepted Victims' over 'Estimated Population'; it defines none of them",
         'R:SI:2026 R:RR:2026'),
        ('the file gives no reason a call was not accepted, and none is given here',
         'D:opendata/642c-ux29_rows.csv'),
        ("the response rate's Total row is the six region rows and a row labeled 'Region 100' added together, in all {rr_years} years; the file does not say what Region 100 is, so the Total row's {rr26_n} is not read as a count of children",
         'R:RR:2026'),
        ("the estimated population is the same figure, {pop}, in each of fiscal years {pop_first} to {pop_last}; the file does not say what population it is; the department's dashboard, read by eye from a picture saved on 2026-12-23, titles the measure 'CPS Response Rate per 1,000 Children and Youth (Age 0-17)'",
         'R:RR:2026 R:DASH:cps_response_rate'),
        ('for the screened in rate the six region rows add to {si26_reg_d} calls for fiscal year 2026 and the Total row reads {si26_d}; the file does not say why',
         'R:SI:2026 R:RA:Screened In Rate'),
        ('the counts by kind of reporter in the facilities and money packet come from another file, with its own years, and count children, not calls; the two are never combined',
         'D:opendata/642c-ux29_rows.csv'),
        ("the department's policy 2200 says screening decisions are made using a Structured Decision Making publication and that its procedures are on the department's intranet; neither was read",
         'Q:p2200_sdm Q:p2200_intranet'),
        ('no person who reports is named or described',
         'D:opendata/642c-ux29_rows.csv'),
        ("the dashboard says the department is monitoring 'the rate at which children require a response from CPS'; those are the dashboard's words, and the file's Total row still cannot be read without the row labeled 'Region 100'",
         'R:DASH:cps_response_rate R:RR:2026'),
    ],
    'F06': [
        ("both files are published by the department on the State's open data site: 'CW Agency Performance Dashboard Summary Data' and 'Children in out-of-home care, single point in time, FY 1979-2023'",
         'D:opendata/642c-ux29_view.json D:opendata/4g8r-4ydu_view.json'),
        ('the older file says it counts children on the last day of the state fiscal year who are age 0-17 in the placement and care authority of the department; the performance file does not say on which day its single point in time is counted or which children are in it',
         'Q:old_who D:opendata/642c-ux29_view.json'),
        ("the older file's own note says counts pulled for recent years may change by small amounts over time",
         'Q:old_change'),
        ('neither count is called the right one',
         'R:OOH:2023 R:OLD:2023'),
    ],
    'F07': [
        ("RCW 74.13.031(2) says the department shall annually provide data and information to the governor and the legislature concerning the department's success in: (a) placing children with relatives; (b) providing supports to kinship caregivers including guardianship assistance payments; (c) supporting relatives to pass home studies and become licensed caregivers; and (d) meeting the need for nonrelative family foster homes when children cannot be placed with relatives; the sentence that holds this duty opens 'Within available resources, the department shall recruit'; that yearly data was not located or read",
         'L:RCW 74.13.031(2)'),
        ("the file's labels are 'Licensed Kin Provider Count' over 'Total Kin Provider Count'; it does not define a kin provider or say on which day they are counted",
         'R:KIN:2026'),
        ('no reason is given for any difference between years',
         'D:opendata/642c-ux29_rows.csv'),
        ("'Kin Placement Rate' is one of the {several} measures with more than one row for the same year and category, so it is not read here",
         'R:MEAS:Kin Placement Rate'),
        ('no relative caregiver is named or described',
         'D:opendata/642c-ux29_rows.csv'),
    ],
    'F08': [
        ("the labels are the file's own",
         'D:opendata/642c-ux29_rows.csv'),
        ('the file gives one figure for each label and year, with no count of children behind it; a figure may rest on few children and the file does not say how many',
         'D:opendata/642c-ux29_rows.csv'),
        ('the file does not say what unit the length of stay is in, and does not define reentry or the time it covers',
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json'),
        ("'Multi-Unknown' reads {multi_value} in all {re_years} years of the reentry rows",
         'R:RE:Multi-Unknown'),
        ('no reason is given for any difference between labels or years, and no group is called higher, lower, better or worse',
         'D:opendata/642c-ux29_rows.csv'),
        ("these rows are not joined to the State's review of Indian Child Welfare Act cases in the tribal packet",
         'D:opendata/642c-ux29_rows.csv'),
    ],
    'F09': [
        ("the file's own column note says All Outcomes is the denominator used to calculate the outcome percentages",
         'Q:safe_den'),
        ('the file does not say how long after an intake a placement or a re-referral is counted, or which intakes are in it',
         'D:opendata/dmt8-quzg_rows.csv D:opendata/dmt8-quzg_view.json'),
        ('{safe25} intakes here and {si25_n} accepted intakes in the performance file are both for fiscal year 2025 and are different numbers; neither file says how they relate, and they are never combined',
         'R:SAFE:FY2025 R:SI:2025'),
        ('no reason is given for any outcome',
         'D:opendata/dmt8-quzg_rows.csv'),
    ],
    'F10': [
        ("the file's own note says: 'Numerator or denominator values less than 10 are redacted and have a given value of -99.' The file holds no cell of -99 and {small_cells} numerators or denominators from 0 to 9, in {small_rows} rows; none of those rows is printed here",
         'Q:file_note D:opendata/642c-ux29_rows.csv'),
        ("in {over_rows} rows of 'Licensed Foster Homes Monitored' the visit count is larger than the count of homes, so the printed percent is above 100",
         'R:MEAS:Licensed Foster Homes Monitored'),
        ("the six region rows add to the statewide row in every year for the 24 Hours and 72 Hours first contact rows and for the four placement move settings, and the out-of-home counts add in every year; they do not add in any year for 'Monthly Visits', 'Screened In Rate' or 'CPS Response Rate by Population per 1000'",
         'R:RA:Monthly Visits R:RA:Screened In Rate R:RA:CPS Response Rate by Population per 1000'),
        ('the file explains none of this, and no explanation is offered here',
         'D:opendata/642c-ux29_rows.csv D:opendata/642c-ux29_view.json'),
    ],
    'F11': [
        ('WAC 110-30-0070(1)(b) says the department must attempt to complete investigations within 60 calendar days, but not exceed beyond 90 calendar days unless: (i) the investigation is being conducted under local county protocol, per chapter 26.44 RCW; or (ii) a law enforcement agency or prosecuting attorney has determined a longer investigation period is necessary',
         'L:WAC 110-30-0070(1)(b)'),
        ("RCW 26.44.030(13)(a) says: 'In no case shall the investigation extend longer than 90 days from the date the report is received, unless the investigation is being conducted under a written protocol pursuant to RCW 26.44.180 and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary.'",
         'L:RCW 26.44.030(13)(a)'),
        ("the rule joins its two conditions with 'or'; the statute joins them with 'and'; the 60 calendar days are in the rule only",
         'L:WAC 110-30-0070(1)(b) L:RCW 26.44.030(13)(a)'),
        ("WAC 110-30-0060(4) says: 'CPS must investigate anonymous reports only as provided in RCW 26.44.030 (15).' In RCW 26.44.030 as saved, subsection (15) opens 'In conducting an investigation or family assessment of alleged abuse or neglect, the department or law enforcement agency: (i) May interview children', and the word 'anonymous' appears {anon} times in the section",
         'L:WAC 110-30-0060(4) L:RCW 26.44.030(15)'),
        ("RCW 26.44.030 as saved does limit investigating when the person who made the report cannot be identified, at subsection (11), without the word 'anonymous': the department shall make reasonable efforts to learn the name, address, and telephone number of each person making a report, and 'If the department is unable to learn the information required under this subsection, the department shall only investigate cases in which: (a) The department believes there is a serious threat of substantial harm to the child; (b) The report indicates conduct involving a criminal offense that has, or is about to occur, in which the child is the victim; or (c) The department has a prior founded report of abuse or neglect with regard to a member of the household that is within three years of receipt of the referral.'",
         'L:RCW 26.44.030(11)'),
        ("neither page says when or whether the numbering of the statute's subsections moved",
         'D:law/wac_110-30_chapter.html D:law/rcw_26.44.030.htm'),
        ('the wording is set side by side; no conclusion is drawn here about what either text requires, which one governs, or whether either is in error',
         'L:WAC 110-30-0070(1)(b) L:RCW 26.44.030(13)(a) L:WAC 110-30-0060(4)'),
        ('RCW 26.44.180 and the earlier texts of the rule and of the statute were not read',
         'G:G19'),
        ("none of the file's {measures} measures is a length of investigation",
         'D:opendata/642c-ux29_rows.csv'),
        ('no person who reports is named or described',
         'D:law/rcw_26.44.030.htm'),
    ],
}
GAPS = {
    'G01': "The definitions of the measures are in the department's two dashboards on public.tableau.com. A script could reach one picture of each, the first tab only: 'Timely CPS Response' and 'CPS Response Rate'. The other tabs, each dashboard's Notes tab and the page behind each 'Info' button, which the pictures say holds how the measure is calculated, were not read. The first picture's map scale is labeled 'Compliance'. What the data file counts as compliant was not read anywhere; what the yearly reports count is in F12. What 'Months Required', a placement move, recurrence and maltreatment in out-of-home care mean was not read.",
    'G02': "The procedures for policies 2310, 4420, 2200 and 4260 are on the department's intranet, as each policy page says. The yearly reports say extensions and attempted contacts stopped counting as compliant as of 12/2022, and the 2025 Annual Progress and Services Report says a policy memo discontinued extensions for its child welfare CPS cases while its licensing division kept some. It dates the memo to December 2022. The memo itself was not found or read, and neither were the rules for what counts as an attempt or an exception.",
    'G03': "The text of WAC 110-30-0070 before June 5, 2026 was not read; its history note reads 'filed 4/14/26, effective 6/5/26'. Fiscal years 2017 to 2025 and most of 2026 fall under earlier text.",
    'G04': 'Nothing in the file tells apart the several rows for one year and category in {several} measures. That is a question for the department.',
    'G05': "None of the file's measures is labeled as the unannounced visits RCW 74.13.031(8) speaks of (no less than ten percent of caregivers, one a year, with the two limits the subsection states), as visits in the child's residence, or as the first visit within seven calendar days that policy 4420 speaks of.",
    'G06': 'Harm in care: the file gives a rate only for three settings, no counts, nothing after fiscal year 2024, and nothing for group care as a setting of its own.',
    'G07': 'The file does not say what happened where a first contact or a monthly visit was not counted, or why. For first contact in calendar year 2023 only, the 2025 Annual Progress and Services Report splits the count into within timeframe, attempted within timeframe, and late, none or attempted (F12).',
    'G08': 'Federal records were not read for this key: the Child and Family Services Review of Washington, the federal monthly caseworker visit data, the Child Maltreatment report and the federal foster care data. The ombuds reports saved for the courts part are not keyed here. 42 U.S.C. 624 was read in the 2023 edition of the Code; later changes were not read.',
    'G09': 'The yearly data RCW 74.13.031(2) says the department shall provide to the governor and the legislature was not located or read.',
    'G10': 'Region, age and other race and ethnicity rows are in the file and are not keyed: this version reads statewide rows, plus the race and ethnicity rows of two measures.',
    'G11': 'The laws policy 4260 cites (among them RCW 74.13.300 and RCW 13.34.130) and the foster home licensing rules were not read for this key.',
    'G12': "The file does not say whether fiscal year 2026 is final. Its rows were last updated on {updated}. The department's dashboard page prints 'Data Source: DCYF. (October 2026). [July 2017-June 2026]. FamLink.' The two dashboard pictures print 'Data last updated' 10/6/2026 and 10/5/2026.",
    'G13': "Nothing here is joined to the tribal packet's Indian Child Welfare Act review, to the facilities and money packet's contracts, or to any court record.",
    'G14': 'Every other state: the same build has not been done.',
    'G15': "What 'Region 100' is, why the statewide rows for monthly visits and for calls differ from their six regions added, and why numbers below 10 are in a file whose note says they are replaced by -99: questions for the department.",
    'G16': "None of the file's {measures} measures is a length of investigation or of a family assessment response. Whether investigations end within the rule's 60 or 90 calendar days, or family assessments within the statute's 45 days, is not in what was read.",
    'G17': "'Emergent' and 'nonemergent' are not defined in WAC 110-30-0070, in the definitions section WAC 110-30-0020 or in policy 2310 as read. The dashboard speaks of 'the legal criteria for an emergent response'; where those criteria are written was not found. The nearest things read: WAC 110-30-0070(1)(a)(i) says reports are assessed 'using a risk assessment process to determine program type, risk level, and response time'; RCW 26.44.030(12)(b)(i) lists factors ('Imminent danger, level of risk, number of previous child abuse or neglect reports', and others) for assigning a case to investigation or family assessment, not for a response time.",
    'G18': "What document set the 95 percent state target for first contact, and when. The yearly reports say 'State targets are established by DCYF to set a standard for performance' and print '> 95%' for fiscal years 2023 to 2025, after '> 98.5%' and '> 97%' for 2021 and 2022; the dashboard's line reads '95% or greater'. The target is not in the rule, the statute, policy 2310 or the data file, and why it changed is not said in what was read.",
    'G19': "Among the sections the saved texts point to, these are the ones this key's lines lean on, and they were not read for this key: RCW 26.44.020, 26.44.050, 26.44.180, 74.13.010, 74.13.710 and 74.15.010; and the earlier text of RCW 26.44.030. The saved texts point to many more sections; none of those was read either.",
    'G20': "No publication read says how the data file counts an attempted contact or an extension after December 2022, or why its rates and the yearly reports' rates part from fiscal year 2023 on. The 2025 Annual Progress and Services Report says one internal dashboard, the CW Management Dashboard, stopped counting them, and that 'Administrative data reports were updated to indicate if the child had been seen or not seen'; it does not mention the public file. The department holds that answer.",
    'G21': 'The yearly reports print first contact as rates only, with no counts behind them, so they cannot be recounted. Reports for fiscal years 2017 to 2020 were not looked for, none was found for 2026, and RCW 43.216.022 and RCW 74.13.260, which the reports cite, were not read for this key.',
    'G22': 'The yearly reports print seven more measures. They were not set beside the file in this version, so nothing here says the file and the reports agree on them.',
    'G23': "The 2025 Annual Progress and Services Report prints two sets of calendar year 2023 figures from the same named source: {far_within_pc}, {inv_within_pc} and {ro_within_pc} percent within timeframe in its table, and {pr_far}, {pr_inv} and {pr_ro} in its progress update; its text also gives 'incomplete timely' rates of {inc_inv} and {inc_ro} that the table does not show. Why they differ is not said. Most of that {apsr_pages}-page report was searched by word and not read.",
}
# WORDS-END


# what the sentences say in words must hold in the counts --------------------------------------------------------------------
need(REGYEARS[0] == 6 * len(FC), 'region-years')
need(ADDS[MV][1:] == [0, 0] and ADDS[SI][1:] == [0, 0] and ADDS[RR][1:] == [0, 0], 'a measure said not to add in any year does add')
need(all(v[0] == v[1] == v[2] for m, v in ADDS.items() if m in (IFF['24 Hours'], IFF['72 Hours'], *PM.values())) and all(v[0] == v[1] for v in OADDS.values()), 'a measure said to add in every year does not')
need(T['T05_placement_moves_statewide']['rows_for_2026'] == 0 and T['T05_placement_moves_statewide']['years_where_days_of_the_three_named_settings_add_to_all'] == 0
     and T['T17_placement_moves_against_all_placements']['years_in_which_the_three_named_settings_moves_add_to_all_placements'] == 0, 'placement move sentences')
need(all(not r['numerator'].strip() and not r['denominator'].strip() for r in ROWS if r['metric'] in MAL), 'a maltreatment row holds a numerator or denominator')
need(not [m for m in MEASURES if re.search(r'unannounced|residence|seven|investigat|length of (investigation|assessment)', m, re.I)], 'a measure said not to be in the file is there')
need(RR_ADDS == len(RES) and MINUS99 == 0 and KIN in MEASURES and 'Kin Placement Rate' in SEVERAL and POPY == [str(y) for y in range(int(POPY[0]), int(POPY[-1]) + 1)], 'response rate, note or population sentence')
need(all(text(p).count('intranet') >= 1 for p in (P2310, P4420, P2200, P4260)), 'a policy page no longer names the intranet')
need(sum(T15['times_state_target_or_the_whole_word_target_appears'].values()) == 0, 'the word target is in a source said not to hold it')
need(T['T07_children_in_out_of_home_care_statewide']['fiscal_years_where_the_two_files_agree'] == 0, 'the two files agree in a year')

# gaps -------------------------------------------------------------------------------------------------------------------
G, GTEXT = collections.OrderedDict(), {}
DEPT = 'the Department of Children, Youth, and Families, by a question or a records request'
GMETA = {   # gap -> type, short name for the cover, why it matters, what it blocks, where it usually comes from
    'G01': ('not_read', "how the department's dashboards say each measure is calculated", "the data file defines none of its measures", 'any statement about what counts as compliant, a month, a move or recurrence', "the dashboards' Notes tabs and Info pages"),
    'G02': ('not_public', "the department's procedures for four policies, and the December 2022 memo on extensions", 'each policy page says its procedures are on the intranet, and the memo was not found', 'any statement about what counts as an attempt or an exception', DEPT),
    'G03': ('not_read', 'the text of the first contact rule before June 5, 2026', 'most of the years in the file fall under earlier text', 'any statement about the rule in force in an earlier year', 'the Washington State Register'),
    'G04': ('not_in_files', 'what tells apart the several rows for one year and category', 'seven measures have more than one row', 'reading those measures as one number', DEPT),
    'G05': ('not_in_files', 'unannounced visits, visits in the residence and the first visit after a placement', 'the law or the policy names each and no measure is labeled as one', 'any count of those visits', DEPT),
    'G06': ('not_in_files', 'harm in care as counts, after fiscal year 2024, and for group care', 'the file gives a rate only', 'any count of children harmed in care', DEPT),
    'G07': ('not_in_files', 'what happened where a first contact or a monthly visit was not counted', 'the file gives two numbers and no reasons', 'any statement about those children or visits', DEPT),
    'G08': ('not_read', 'the federal reviews, federal visit data and the ombuds reports', 'they are other official looks at the same agency', 'any comparison with a federal measure', "the federal Children's Bureau and the Office of the Family and Children's Ombuds"),
    'G09': ('not_found', 'the yearly data the department provides to the governor and the legislature', 'RCW 74.13.031(2) names it', 'any statement about what it holds', "the legislature's reports page and the department"),
    'G10': ('not_built', 'region, age and other race and ethnicity rows', 'they are in the file and are not carried here', 'any statement about one region, one age or another label', 'a later version of this packet'),
    'G11': ('not_read', 'the laws the placement moves policy cites and the foster home licensing rules', 'the policy points to them', 'any statement about what they require', 'the Revised Code of Washington and the Washington Administrative Code'),
    'G12': ('not_in_files', 'whether fiscal year 2026 is final', 'the file does not say', 'any statement that the year is closed', DEPT),
    'G13': ('not_joined', 'joins to the tribal packet, the contracts and court records', 'nothing here is joined to them', 'any statement across those records', 'a later cross-section'),
    'G14': ('not_built', 'the same work for every other state', 'work done for one state has to reach every state', 'any statement about another state', "each state's child welfare agency and its law"),
    'G15': ('not_in_files', "what 'Region 100' is, and why some rows do not add or hold numbers below 10", 'the file does not explain it', 'reading the response rate as a count of children', DEPT),
    'G16': ('not_in_files', 'how long investigations and family assessments take', 'the rule and the statute set days and no measure counts them', 'any statement about those time limits in practice', DEPT),
    'G17': ('not_found', 'what makes a report emergent', 'the 24 hours turn on that word', 'any statement about which reports are emergent', DEPT),
    'G18': ('not_found', 'what document set the 95 percent state target for first contact, and when', 'the reports print a target and name no document', 'any statement about why it changed', DEPT),
    'G19': ('not_read', 'sections of law the quoted sections point to', 'the quoted lines lean on them', 'any statement about what those sections require', 'the Revised Code of Washington'),
    'G20': ('not_found', 'how the data file counts an attempted contact or an extension after December 2022', 'the file and the yearly reports print different rates from fiscal year 2023 on', 'any statement about why the two rates differ', DEPT),
    'G21': ('not_in_files', 'the counts behind the yearly reports\' first contact rates, and reports for the other years', 'the reports print rates only', 'counting those rates again', DEPT),
    'G22': ('not_built', 'seven more measures the yearly reports print', 'they were not set beside the file', 'any statement that the file and the reports agree on them', 'a later version of this packet'),
    'G23': ('not_found', 'why one federal report prints two sets of calendar year 2023 figures', 'both name the same source', 'reading either set as the one figure', DEPT),
}
need(set(GMETA) == set(GAPS), 'gap texts and gap labels differ')
for k, t in GAPS.items():
    typ, item, why, blocks, where = GMETA[k]
    GTEXT[k] = t.format(**V)
    G[k] = b.gap(typ, item, why, blocks, where)
    b.gaps[-1]['named_as'] = GTEXT[k]
Gt = lambda k: f'[G:{S(G[k])}]'


def cite(spec):
    """'L:<cite> Q:<name> R:<tag> D:<file> G:<gap>' as the reports' citation codes."""
    out = []
    for part in re.split(r'\s+(?=[LQRDG]:)', spec.strip()):
        kind, _, v = part.partition(':')
        out.append({'L': lambda: Q(v), 'Q': lambda: f'[Q:{S(QID[v][0])}]', 'R': lambda: R(REC_[v]), 'D': lambda: D(v), 'G': lambda: Gt(v)}[kind]())
    return ' '.join(dict.fromkeys(out))


need(SAYS.keys() == {f'F{n:02d}' for n in range(1, 13)}, 'the findings with words')
need(all(abs(dec(BESIDE[y][k][2])) <= dec('0.1') for y in ('2021', '2022') for k in YR[y]) and all(dec(x) < 95 for x in LATE) and {y: len(set(v)) for y, v in TARGET.items()} == {'2021': 2, '2022': 2, '2023': 1, '2024': 1, '2025': 1},
     'the first contact sentences')

# findings ---------------------------------------------------------------------------------------------------------------
FID, FS = collections.OrderedDict(), collections.OrderedDict()
NO_NAMES = 'which children, parents, foster parents, relative caregivers, families, reporters and caseworkers: none is named or described in what is carried here'
rids = lambda *prefixes: [v for k, v in REC_.items() if any(k == p or k.startswith(p + ':') for p in prefixes)]


def finding(k, title, key_kind, def_id, kinds, statement, cites, records, unit, not_shown, facts):
    ids = [r for r in records]
    count = len({b.rec_by_id[r]['entity_id'] for r in ids})
    FID[k] = b.finding(def_id, '1', 'found', kinds, ['child_welfare'], statement, [b.law_qid(c) for c in cites], ids, count, unit, [NO_NAMES] + not_shown,
                       extra={'title': title, 'kind_in_the_answer_key': key_kind, 'duty_holder': 'Department of Children, Youth, and Families', 'edition': 'public'})
    FS[k] = {'title': title, 'key_kind': key_kind, 'statement': statement, 'cites': cites, 'facts': facts, 'says': [(t.format(**V), c) for t, c in SAYS[k]], 'not_shown': [NO_NAMES] + not_shown,
             'count': count, 'unit': unit, 'rids': ids}


F = lambda k: f'[F:{S(FID[k])}]'
AN, AG = 'documented_anomaly', 'accountability_gap'
f26 = FC[Y26]
finding('F01', "After a report: the rule says 24 hours and 72 hours; the department's file counts what it calls compliant, and its yearly reports print lower rates", 'law against the record', 'fostercare.agency.first_contact_time_frames', [AN],
        f"The rule says an in-person response within 24 hours for emergent reports and 72 hours for nonemergent reports. For fiscal year 2026 the department's file lists {c_(f26['Total'][0])} as compliant of {c_(f26['Total'][1])} required "
        f"({f26['Total'][2]}). The file does not define either label. For fiscal years 2023 to 2025 the department's yearly reports print lower rates than the file (finding 12).",
        ['WAC 110-30-0070(1)(a)(ii)', 'RCW 26.44.030(12)(a)', 'RCW 26.44.030(13)(a)', 'RCW 26.44.030(14)(c)'], rids('FC'), 'fiscal years',
        ['any one region, and any one report or visit', 'what happened where the file does not count a contact as compliant (G07)', 'the rule in force before June 5, 2026 (G03)'],
        [('fiscal years in the file', len(FC), 'D:' + PF),
         ('fiscal year 2026, 24 Hours: compliant, total required, compliant rate', f26['24 Hours'], 'R:FC:2026'),
         ('fiscal year 2026, 72 Hours', f26['72 Hours'], 'R:FC:2026'),
         ('fiscal year 2026, Total', f26['Total'], 'R:FC:2026'),
         ('fiscal year 2026, total required less compliant: 24 Hours, 72 Hours, Total', [f26[k][1] - f26[k][0] for k in IFF], 'R:FC:2026'),
         ('years in which the Total row is the sum of the other two: compliant, total required', [LEFT_C.count(0), LEFT_R.count(0)], 'D:' + PF),
         ('fiscal year 2023, 24 Hours: compliant rate', FC['2023']['24 Hours'][2], 'R:FC:2023'),
         ('statewide first contact rates in the file (three labels, 10 years), and how many read under 95.0', [len(fc_state), len(FC_LOW)], 'D:' + PF),
         ('region-years in which the 24 Hours and 72 Hours rows add to the Total row: compliant, total required, of how many', [REGYEARS[1], REGYEARS[2], REGYEARS[0]], 'D:' + PF),
         ('fiscal year 2026, State Wide Total row less the 24 Hours and 72 Hours rows added: compliant, total required', [LEFT_C[-1], LEFT_R[-1]], 'R:FC:2026'),
         ("times 'face-to-face', 'in-person' and 'in person' appear in RCW 26.44.030 as saved", FTF, 'D:' + RCW26),
         ('fiscal year 2023, 24 Hours, State Wide: compliant, total required', FC['2023']['24 Hours'][:2], 'R:FC:2023'),
         ('region rows for first contact in the file, and how many read under 95.0', [len(reg_rows), len(reg_low)], 'D:' + PF),
         ('region rows under 95.0: under 24 Hours, under 72 Hours, under Total', [LOW_LABEL[k] for k in IFF], 'D:' + PF)])
y24 = {y: YR[y]['24 Hours'] for y in YR}
finding('F12', 'Since fiscal year 2023 the department has published two different first contact rates for the same years', "the department's record against its own record", 'fostercare.agency.first_contact_two_published_rates', [AN],
        f"For fiscal years 2023, 2024 and 2025 the department's yearly reports print {y24['2023']}, {y24['2024']} and {y24['2025']} for first contact within 24 hours. Its data file prints {FC['2023']['24 Hours'][2]}, {FC['2024']['24 Hours'][2]} and "
        f"{FC['2025']['24 Hours'][2]} for the same years. Nothing read says why.",
        ['WAC 110-30-0070(1)(a)(ii)'], rids('YR', 'CY', 'CYREVIEW'), 'fiscal years, kinds of case and reviews',
        ['how the data file counts an attempted contact or an extension (G20)', 'the counts behind the yearly rates (G21)', 'any one region, report, child or worker'],
        [('24 hours, yearly report then data file: 2021, 2022, 2023, 2024, 2025', [BESIDE[y]['24 Hours'][:2] for y in YR], ' '.join(f'R:YR:{y}' for y in YR)),
         ('72 hours, yearly report then data file: 2021, 2022, 2023, 2024, 2025', [BESIDE[y]['72 Hours'][:2] for y in YR], ' '.join(f'R:YR:{y}' for y in YR)),
         ('data file, 24 Hours, compliant and total required: 2023, 2024, 2025', [FC[y]['24 Hours'][:2] for y in ('2023', '2024', '2025')], 'R:FC:2023 R:FC:2024 R:FC:2025'),
         ('data file, 72 Hours, compliant and total required: 2023, 2024, 2025', [FC[y]['72 Hours'][:2] for y in ('2023', '2024', '2025')], 'R:FC:2023 R:FC:2024 R:FC:2025'),
         ('calendar year 2023, federal report, three kinds of case added: total, within timeframe, attempted within timeframe, late or none or attempted', [CYA[k] for k in ('total', 'within', 'attempted', 'late_or_none')],
          'R:CY:CPS-FAR R:CY:CPS-Investigation R:CY:CPS-Risk_Only'),
         ('calendar year 2023, worked out from those counts: within timeframe; within and attempted together', [CYP['within'], CYP['within_and_attempted']], 'R:CY:CPS-FAR R:CY:CPS-Investigation R:CY:CPS-Risk_Only'),
         ('calendar year 2023, case review: timely, reviewed, percent as printed', CYREVIEW, 'R:CYREVIEW')])
finding('F02', 'Monthly visits: the law says each month; the file counts months with made visits', 'law against the record', 'fostercare.agency.monthly_visits', [AG, AN],
        f"The statute says children in out-of-home care and in-home dependencies and their caregivers shall receive a private and individual face-to-face visit each month. For fiscal year 2026 the file lists {c_(VIS[Y26][0])} months with made visits "
        f"of {c_(VIS[Y26][1])} months required ({VIS[Y26][2]}). It does not say whose visits it counts.",
        ['RCW 74.13.031(8)', 'RCW 74.13.031(8), closing sentence', '42 U.S.C. 624(f)(1)(A)', '42 U.S.C. 624(f)(1)(B)', '42 U.S.C. 624(f)(2)(A)', '42 U.S.C. 624(f)(2)(B)'], rids('MV'), 'fiscal years',
        ['unannounced visits, visits in the residence and the first visit after a placement (G05)', 'any one region, child, caregiver or caseworker'],
        [('fiscal year 2026: months with made visits, months required, met rate', VIS[Y26], 'R:MV:2026'), ('fiscal year 2017', VIS['2017'], 'R:MV:2017'),
         ('fiscal year 2026, the six region rows added: months with made visits, months required', add(six(MV, Y26)), 'R:RA:' + MV),
         ('fiscal year 2026 in the same file: children in out-of-home care at a single point in time', CARE[Y26]['Single Point in Time'], 'R:OOH:2026'),
         ('fiscal year 2026 in the same file: children in out-of-home care for one or more days', CARE[Y26]['Any 1+ Days'], 'R:OOH:2026')])
lowhigh = lambda m: [min((v[1] for v in SPREAD[m].values()), key=dec), max((v[2] for v in SPREAD[m].values()), key=dec)]
finding('F03', 'Harm in care and three other kinds of measure cannot be read as one number from the file', 'the record', 'fostercare.agency.measures_with_several_rows', [AN],
        f"In {len(SEVERAL)} of the file's {len(MEASURES)} measures there is more than one row for the same fiscal year and category, and no column says what tells the rows apart. The three measures of maltreatment in out-of-home care are among them.",
        ['RCW 74.13.031(8)'], [REC_[f'MEAS:{m}'] for m in MEASURES], 'measures in the file',
        ['which of several rows is the one to read (G04)', 'any count of children harmed in care (G06)'],
        [('measures in the file', len(MEASURES), 'D:' + PF), ('measures with more than one row for the same fiscal year and category', len(SEVERAL), ' '.join(f'R:MEAS:{m}' for m in SEVERAL)),
         (f'{MAL[0]}, statewide: lowest and highest rate in any row, fiscal years {min(SPREAD[MAL[0]])} to {max(SPREAD[MAL[0]])}', lowhigh(MAL[0]), f'R:MEAS:{MAL[0]} D:{PF}'),
         (f'{MAL[1]}, statewide', lowhigh(MAL[1]), f'R:MEAS:{MAL[1]} D:{PF}'), (f'{MAL[2]}, statewide', lowhigh(MAL[2]), f'R:MEAS:{MAL[2]} D:{PF}'),
         (f'{REC}, statewide, fiscal year 2024: rows, recurrence, total eligible, rate', [SPREAD[REC]['2024'][0]] + ALIKE[REC]['2024'], f'R:SEV:{REC}:2024'),
         (f'{LFHM}, statewide, fiscal year 2026: rows, visit count, foster homes licensed on last day, rate', [SPREAD[LFHM][Y26][0]] + ALIKE[LFHM][Y26], f'R:SEV:{LFHM}:2026')])
finding('F04', "Placement moves per 1,000 days, under the file's four labels", 'the record', 'fostercare.agency.placement_moves', [AN],
        f"For fiscal year 2025 the file lists {c_(MOVES['All Placements']['2025'][0])} placement moves over {c_(MOVES['All Placements']['2025'][1])} days in placement ({MOVES['All Placements']['2025'][2]} per 1,000 days) under All Placements, "
        f"and gives three named settings beside it. The three do not add to All Placements in any year.",
        [], rids('PM'), 'settings and fiscal years', ['any facility, agency or home', 'fiscal year 2026: the file has no rows for it'],
        [('fiscal year 2025, All Placements: placement moves, days in placement, moves per 1,000 days', MOVES['All Placements']['2025'], 'R:PM:All Placements:2025')]
        + [(f'fiscal year 2025, {s}', MOVES[s]['2025'], f'R:PM:{s}:2025') for s in SETTINGS[1:]]
        + [('fiscal years with rows', [PMY[0], PMY[-1]], 'D:' + PF), ('rows for fiscal year 2026', T['T05_placement_moves_statewide']['rows_for_2026'], 'D:' + PF),
           ("fiscal year 2025: days of the three named settings added, and the All Placements days", [three('2025', 1), MOVES['All Placements']['2025'][1]], 'R:PM:All Placements:2025'),
           ("years in which the three named settings' days add to All Placements", [T['T05_placement_moves_statewide']['years_where_days_of_the_three_named_settings_add_to_all'], len(PMY)], 'D:' + PF),
           ('fiscal year 2025: moves of the three named settings added, and the All Placements moves', [three('2025', 0), MOVES['All Placements']['2025'][0]], 'R:PM:All Placements:2025'),
           ("years in which the three named settings' moves add to All Placements", [T['T17_placement_moves_against_all_placements']['years_in_which_the_three_named_settings_moves_add_to_all_placements'], len(PMY)], 'D:' + PF)])
finding('F05', "Calls, accepted intakes and the file's response rate", 'the record', 'fostercare.agency.calls_intakes_response_rate', [AN],
        f"For fiscal year 2026 the file lists {c_(SCR[Y26][0])} accepted intakes of {c_(SCR[Y26][1])} calls ({SCR[Y26][2]}). Its response rate's Total row holds a row labeled 'Region 100' that the file does not explain.",
        ['RCW 26.44.030(12)(a)', 'WAC 110-30-0060(1)', 'WAC 110-30-0060(3)', 'WAC 110-30-0060(5)'], rids('SI', 'RR'), 'measures and fiscal years',
        ['why any call was not accepted', "what 'Region 100' is (G15)", 'any one region'],
        [('fiscal year 2026: accepted intake, calls, screened in rate', SCR[Y26], 'R:SI:2026'), ('fiscal year 2026, Total row: accepted victims, estimated population, CPS response rate', RES[Y26], 'R:RR:2026'),
         ("fiscal year 2026, row labeled 'Region 100'", R100[Y26], 'R:RR:2026'), ('fiscal year 2026, the six region rows added', add(six(RR, Y26)), 'R:RR:2026'),
         ("fiscal years in which Total is the six regions and 'Region 100' added together", [RR_ADDS, len(RES)], 'D:' + PF),
         ('fiscal year 2026, the six region rows added: accepted intake, calls', add(six(SI, Y26)), 'R:RA:' + SI), (f'fiscal years with the same estimated population figure, {c_(POP)}', POPY, 'D:' + PF),
         ("times each of the rule's three sentences on taking reports appears in the saved chapter", [T15[WACCH][p] for p in W2[WACCH][1:4]], 'D:' + WACCH)])
diffs = sorted(LEFT.values())
finding('F06', 'Two files from the department give different counts of children in out-of-home care', 'the record against itself', 'fostercare.agency.two_files_out_of_home_care', [AN],
        f"The performance file and the department's older file both give a count for {len(BOTHY)} fiscal years. The two counts differ in all of them, by {diffs[0]} to {diffs[-1]} children.",
        [], [REC_[f'OLD:{y}'] for y in BOTHY], 'fiscal years in both files', ['which children are in either count', 'the day the performance file counts on'],
        [('fiscal years in both files', len(BOTHY), 'D:' + PF + ' D:' + OLDF), ('fiscal years in which the two files give the same count', sum(v == 0 for v in LEFT.values()), 'D:' + PF + ' D:' + OLDF),
         ('fiscal year 2023: performance file, older file, difference', [CARE['2023']['Single Point in Time'], OLD['2023'], LEFT['2023']], 'R:OLD:2023'),
         ('fiscal year 2017', [CARE['2017']['Single Point in Time'], OLD['2017'], LEFT['2017']], 'R:OLD:2017'), ('smallest and largest difference', [diffs[0], diffs[-1]], 'R:OLD:2023 R:OLD:2018'),
         ('fiscal year 2026 in the performance file: entries, exits, single point in time, any one or more days', [CARE[Y26][k] for k in OOH], 'R:OOH:2026')])
finding('F07', 'Kin providers the file counts as licensed', 'the record', 'fostercare.agency.certified_kin', [AN],
        f"For fiscal year 2026 the file lists {c_(KINP[Y26][0])} licensed kin providers of {c_(KINP[Y26][1])} ({KINP[Y26][2]}). For fiscal year 2017 it lists {c_(KINP['2017'][0])} of {c_(KINP['2017'][1])} ({KINP['2017'][2]}).",
        ['RCW 74.13.031(2)', 'RCW 74.13.031(2), opening words'], rids('KIN'), 'fiscal years', ['any relative caregiver', "the yearly data the statute speaks of (G09)"],
        [('fiscal year 2017: licensed kin provider count, total kin provider count, certified kin rate', KINP['2017'], 'R:KIN:2017'), ('fiscal year 2026', KINP[Y26], 'R:KIN:2026')])
LO, RO = ['Total', 'AI/AN', 'Asian/PI', 'Black', 'Hispanic', 'White'], ['Total', 'AI/AN', 'Asian/PI', 'Black', 'Hispanic', 'Multi-Unknown', 'White']
finding('F08', "Median length of stay and reentry, under the file's own race and ethnicity labels", 'the record', 'fostercare.agency.length_of_stay_and_reentry_by_label', [AN],
        f"The file gives one median length of stay for each of {len(LOS)} labels and {len(LOS['Total'])} fiscal years, and one reentry rate for each of {len(REENTRY)} labels and {len(REENTRY['Total'])} fiscal years. It gives no count of children behind any of them.",
        [], rids('LOS', 'RE'), 'measures and labels', ['how many children any figure rests on', 'region rows (G10)'],
        [('Median Length of Stay, fiscal year 2024: ' + ', '.join(LO), [LOS[k]['2024'] for k in LO], ' '.join(f'R:LOS:{k}' for k in LO)),
         ('Reentry, fiscal year 2025: ' + ', '.join(RO), [REENTRY[k]['2025'] for k in RO], ' '.join(f'R:RE:{k}' for k in RO)),
         ('fiscal years with rows: Median Length of Stay, Reentry', [len(LOS['Total']), len(REENTRY['Total'])], 'D:' + PF)])
s25 = SAFE['FY2025']
finding('F09', "What followed an intake, in the department's Safe Reduction file", 'the record', 'fostercare.agency.safe_reduction_outcomes', [AN],
        f"For fiscal year 2025 the file lists {c_(s25['All Outcomes'][0])} intakes statewide: {c_(s25['Placement'][0])} under Placement, {c_(s25['Re-Referral'][0])} under Re-Referral and {c_(s25['Neither'][0])} under Neither.",
        [], rids('SAFE'), 'fiscal years', ['how long after an intake an outcome is counted', 'region, age, race and ethnicity rows of that file'],
        [('fiscal year 2025, statewide: all outcomes, placement, re-referral, neither', [s25[k][0] for k in ('All Outcomes', 'Placement', 'Re-Referral', 'Neither')], 'R:SAFE:FY2025'),
         ('fiscal year 2025, statewide, percentages: placement, re-referral, neither', [s25[k][1] for k in ('Placement', 'Re-Referral', 'Neither')], 'R:SAFE:FY2025'),
         ('fiscal years in the file', [SAFEY[0], SAFEY[-1]], 'D:' + SAFEF),
         ('fiscal years in which the three outcomes add to all outcomes', [T['T10_safe_reduction_file_statewide']['fiscal_years_where_the_three_outcomes_add_to_all'], len(SAFEY)], 'D:' + SAFEF)])
finding('F10', 'The file against its own note and its own rows', 'the record against itself', 'fostercare.agency.file_against_its_own_note', [AN],
        f"The file's note says numbers below 10 are replaced by -99. The file holds no -99 and {sum(SMALL.values())} numbers from 0 to 9. For some measures the six region rows add to the statewide row in every year, and for others in none.",
        [], rids('RA'), 'measures set beside their region rows', ['any number below 10, and the place and year of any row that holds one', 'any one region'],
        [('cells equal to -99', MINUS99, 'D:' + PF), ('numerators or denominators from 0 to 9', sum(SMALL.values()), 'D:' + PF), ('rows holding one', SMALL_ROWS, 'D:' + PF),
         ("rows of 'Licensed Foster Homes Monitored' where the visit count is larger than the count of homes", OVER[LFHM], f'R:MEAS:{LFHM}'),
         ('measures where the six region rows add to the statewide row in every year, numerator and denominator', sum(v[0] == v[1] == v[2] for v in ADDS.values()), ' '.join(f'R:RA:{m}' for m in ADDS if ADDS[m][0] == ADDS[m][1] == ADDS[m][2])),
         ('out-of-home counts where the six region rows add to the Total row in every year', [sum(v[0] == v[1] for v in OADDS.values()), len(OADDS)], ' '.join(f'R:RA:{m}' for m in OADDS)),
         ('Monthly Visits: years the six region rows add to the State-Wide row', [ADDS[MV][1], ADDS[MV][0]], 'R:RA:' + MV)])
finding('F11', "Two places where the department's rule and the statute do not read alike", 'the rule against the statute', 'fostercare.agency.rule_and_statute_wording', [AN],
        f"For an investigation longer than 90 days the rule joins two conditions with '{JOIN[0]}' and the statute joins them with '{JOIN[1]}'. For anonymous reports the rule points to a subsection of the statute that, as saved, opens with interviewing children.",
        ['WAC 110-30-0070(1)(b)', 'RCW 26.44.030(13)(a)', 'WAC 110-30-0060(4)', 'RCW 26.44.030(15)', 'RCW 26.44.030(11)'], rids('RULE'), 'places in the rule',
        ['when either text was last changed, beyond the history note', 'what RCW 26.44.180 says (G19)'],
        [('the word that joins the two conditions for an investigation longer than 90 days: in the rule, in the statute', JOIN, 'R:RULE:days'),
         ('the subsection of RCW 26.44.030 that WAC 110-30-0060(4) names for anonymous reports', T15['the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names'], 'R:RULE:anon'),
         ("times 'anonymous' appears in RCW 26.44.030 as saved", T15[RCW26]['anonymous'], 'R:RULE:anon'),
         ('the subsection of RCW 26.44.030 as saved that limits investigating when the department is unable to learn who made the report',
          T15['the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information'], 'R:RULE:anon'),
         ("measures in the file whose name holds 'investigat'", t16['measures_whose_name_holds_investigat'], 'D:' + PF)])

# reports ----------------------------------------------------------------------------------------------------------------
fx = {f['finding_id']: f for f in b.findings}
r_ = lambda t: ' '.join(R(REC_[x]) for x in t)
ONE_LINE = {
    'F01': f"The rule says an in-person response within 24 hours for emergent reports and 72 hours for nonemergent reports. For fiscal year 2026 the department's file lists {c_(f26['Total'][0])} as compliant of {c_(f26['Total'][1])} required ({f26['Total'][2]}), and does not define compliant. For fiscal years 2023 to 2025 the yearly reports print lower rates than the file.",
    'F12': f"For fiscal years 2023, 2024 and 2025 the department's yearly reports print {y24['2023']}, {y24['2024']} and {y24['2025']} for first contact within 24 hours, and its data file prints {FC['2023']['24 Hours'][2]}, {FC['2024']['24 Hours'][2]} and {FC['2025']['24 Hours'][2]}. "
           f"The yearly reports say extensions and attempted contacts are no longer counted as compliant as of 12/2022. Nothing read says how the data file counts them.",
    'F02': f"The statute says a private and individual face-to-face visit each month. For fiscal year 2026 the file lists {c_(VIS[Y26][0])} months with made visits of {c_(VIS[Y26][1])} required ({VIS[Y26][2]}), and does not say whose visits it counts.",
    'F03': f"In {len(SEVERAL)} of the file's {len(MEASURES)} measures, harm in care among them, there are several rows for one year and category and nothing that says which to read.",
    'F04': f"For fiscal year 2025 the file lists {MOVES['All Placements']['2025'][2]} placement moves per 1,000 days under All Placements. Its three named settings do not add to that row in any year.",
    'F05': f"For fiscal year 2026 the file lists {c_(SCR[Y26][0])} accepted intakes of {c_(SCR[Y26][1])} calls ({SCR[Y26][2]}). It gives no reason a call was not accepted.",
    'F06': f"Two files from the department count children in out-of-home care for the same {len(BOTHY)} fiscal years, and the counts differ in all of them.",
    'F07': f"For fiscal year 2026 the file lists {c_(KINP[Y26][0])} licensed kin providers of {c_(KINP[Y26][1])}.",
    'F08': "The file gives length of stay and reentry under its own race and ethnicity labels, with no count of children behind any figure.",
    'F09': f"For fiscal year 2025 another file lists {c_(s25['All Outcomes'][0])} intakes and what followed: a placement, a re-referral, or neither. It does not say how long after.",
    'F10': f"The file's note says numbers below 10 are replaced by -99. The file holds no -99, and it holds {sum(SMALL.values())} numbers below 10. They are counted here and not shown.",
    'F11': f"The rule and the statute do not read alike on an investigation longer than 90 days ('{JOIN[0]}' in the rule, '{JOIN[1]}' in the statute) or on reports whose maker is not known. No conclusion is drawn.",
}
EYE_LINE = (f"Words from the department's two dashboards were read by eye from two pictures saved on {READ}, by two readers separately. They are the dashboard's words. No script counted them.")
synopsis = [
    "# Washington: the child welfare agency's own performance record", '',
    f"Scope: what the Department of Children, Youth, and Families publishes about its own work with children after a report and in out-of-home care, set beside the statute, the rule and the department's policies. {D(PF)} {D(WAC70)} {D(RCW26)} {D(RCW74)}",
    f"This is the agency part of the foster care lane. Courts are in the first packet, and agencies, facilities and money in the second. Guardians ad litem are their own lane. {D('receipt')}",
    f"Sources: {len(PINNED)} files saved on {READ} ({c_(INPUT_BYTES)} bytes) and {len(PICTURES)} dashboard pictures, each listed in report 01 with its address, size and sha256. The performance file says its rows were last updated on {UPDATED}. {D('receipt')} {D(PV)}",
    f"Two first contact rates: for fiscal years 2023 to 2025 the department has published two different first contact rates for the same years. Wherever this record prints the file's rate for a year from 2021 to 2025, the yearly report's rate stands beside it. "
    f"They come from {len(REPORTS6)} reports saved on {REP_READ} (UTC), {c_(REP_BYTES)} bytes, read for first contact only. {D('rep_receipt')}",
    f"{EYE_LINE} {r_(['DASH:timely_cps_response', 'DASH:cps_response_rate'])}",
    f"Method: official sources only; statewide rows only; every rate is printed as the file prints it; no child, parent, foster parent, relative caregiver, family member, reporter or caseworker is named; "
    f"no number below 10 is shown and no single region is shown. {D('receipt')}", '',
    '## At a glance', '']
synopsis += [f'- {ONE_LINE[k]} {F(k)}' for k in FS]
synopsis += ['', "## What the sources do not show", '']
synopsis += [f'- {GTEXT[k]} {Gt(k)}' for k in G]
synopsis += ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']

STATEROW = "Rates are printed as the file prints them. The years stand side by side; no direction and no reason is given."


def table(title, note, head, rows, src):
    return ['', f'## {title}', '', f'_{note}_', '', '| ' + ' | '.join(head) + f' | Record {src} |', '|' + '---|' * (len(head) + 1)] + ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows]


rec_ = ['# Report 01: the record']
rec_ += table('First contact after a report, statewide', "The file's labels are 'Compliant' over 'Total Required'. It defines neither. In some years the Total row holds more than the two rows added. Beside the file's rate stands the rate in the department's yearly report for the same year; "
              "the yearly reports print no Total. For fiscal years 2017 to 2020 and 2026 no yearly report was read. " + CHANGED[0].upper() + CHANGED[1:] + '. ' + STATEROW,
              ['Fiscal year', '24 Hours: compliant', 'Required', "The file's rate", "The yearly report's rate", '72 Hours: compliant', 'Required', "The file's rate", "The yearly report's rate", 'Total: compliant', 'Required', "The file's rate"],
              [[y] + [fv(x) for k in IFF for x in FC[y][k] + ([yr_(y, k)] if k != 'Total' else [])] + [R(REC_[f'FC:{y}'])] for y in FC], D(PF))
rec_ += table("First contact in the department's two publications", 'The yearly report and the data file, for the same fiscal years. ' + CHANGED[0].upper() + CHANGED[1:] + '. Neither rate is called the right one, and no reason is given for the difference.',
              ['Fiscal year', "24 hours: yearly report", 'Data file', 'Difference in points', "State target in the yearly report", "72 hours: yearly report", 'Data file', 'Difference in points', "State target in the yearly report"],
              [[y] + BESIDE[y]['24 Hours'] + [TARGET[y][0]] + BESIDE[y]['72 Hours'] + [TARGET[y][1]] + [R(REC_[f'YR:{y}'])] for y in YR], D('rep_receipt'))
rec_ += table("First contact in calendar year 2023, from the 2025 Annual Progress and Services Report", "The State column of one table, by kind of case, as printed. It is a calendar year and is not split by 24 and 72 hours, so it is not set beside a line of the table above. "
              "The report's own label for its third row is 'Late IFF/No or Attempted IFF'. The last row is added here and is not the department's own figure.",
              ['Kind of case (as printed)', 'Total', 'Within timeframe', 'Percent', 'Attempted within timeframe', 'Percent', 'Late, none or attempted', 'Percent'],
              [[k, c_(v['total'])] + [fv(x) for p in ('within', 'attempted', 'late_or_none') for x in v[p]] + [R(REC_['CY:' + k.replace(' ', '_')])] for k, v in CY.items()]
              + [['Three kinds added here', c_(CYA['total']), c_(CYA['within']), CYP['within'], c_(CYA['attempted']), CYP['attempted'], c_(CYA['late_or_none']), 'not worked out', r_(['CY:CPS-FAR', 'CY:CPS-Investigation', 'CY:CPS-Risk_Only'])]], D(APSR))
rec_ += table('Monthly visits, statewide', "The file's labels are 'Months with Made Visits' over 'Months Required'. It does not say whose visits it counts. " + STATEROW,
              ['Fiscal year', 'Months with made visits', 'Months required', 'Met rate'], [[y] + [fv(x) for x in VIS[y]] + [R(REC_[f'MV:{y}'])] for y in VIS], D(PF))
rec_ += table('Calls and accepted intakes, statewide', "The file's labels are 'Accepted Intake' over 'Calls'. It gives no reason a call was not accepted. " + STATEROW,
              ['Fiscal year', 'Accepted intake', 'Calls', 'Screened in rate'], [[y] + [fv(x) for x in SCR[y]] + [R(REC_[f'SI:{y}'])] for y in SCR], D(PF))
rec_ += table("The response rate, and what its Total row holds", "The Total row is the six region rows and a row labeled 'Region 100' added together. The file does not say what Region 100 is, so the Total row is not read as a count of children. " + STATEROW,
              ['Fiscal year', 'Total: accepted victims', 'Estimated population', 'Rate per 1,000', 'Six regions added', 'Population', "Row labeled 'Region 100'", 'Population', 'Rate'],
              [[y] + [fv(x) for x in RES[y] + add(six(RR, y)) + R100[y]] + [R(REC_[f'RR:{y}'])] for y in RES], D(PF))
rec_ += table('Children in out-of-home care, statewide, from the performance file', 'Entries, exits, a single point in time, and any one or more days in care. The file does not say on which day the single point is counted. The years stand side by side; no direction and no reason is given.',
              ['Fiscal year', 'Entry', 'Exit', 'Single point in time', 'Any one or more days'], [[y] + [c_(CARE[y][k]) for k in OOH] + [R(REC_[f'OOH:{y}'])] for y in CARE], D(PF))
rec_ += table("The same count in the department's two files", 'Fiscal years in both files. Neither count is called the right one.', ['Fiscal year', 'Performance file, single point in time', 'Older file, last day of the fiscal year', 'Older less performance file'],
              [[y, c_(CARE[y]['Single Point in Time']), c_(OLD[y]), c_(LEFT[y]), R(REC_[f'OLD:{y}'])] for y in BOTHY], D(OLDF))
rec_ += table('Placement moves per 1,000 days in placement, statewide', 'Moves, days in placement and the rate, under the four labels of the file. No facility, agency or home is tied to any row. ' + STATEROW,
              ['Setting (as the file prints it)', 'Fiscal year', 'Placement moves', 'Days in placement', 'Moves per 1,000 days'], [[s, y] + [fv(x) for x in MOVES[s][y]] + [R(REC_[f'PM:{s}:{y}'])] for s in SETTINGS for y in PMY], D(PF))
rec_ += table('Certified kin, statewide', "The file's labels are 'Licensed Kin Provider Count' over 'Total Kin Provider Count'. " + STATEROW, ['Fiscal year', 'Licensed kin providers', 'All kin providers', 'Certified kin rate'],
              [[y] + [fv(x) for x in KINP[y]] + [R(REC_[f'KIN:{y}'])] for y in KINP], D(PF))
for tag, title, t in (('LOS', 'Median length of stay', LOS), ('RE', 'Reentry', REENTRY)):
    ys = sorted(t['Total'])
    rec_ += table(f"{title}, under the file's own labels", "One figure for each label and year, with no count of children behind it. The file does not say what unit it is in. The labels are the file's own and stand in alphabetical order after the Total row; none is set against another.",
                  ['Label (as the file prints it)'] + ys, [[k] + [t[k][y] for y in ys] + [R(REC_[f'{tag}:{k}'])] for k in sorted(t, key=lambda k: (k != 'Total', k))], D(PF))
rec_ += table('What followed an intake, statewide, from the Safe Reduction file', 'All Outcomes is the denominator of the percentages, as the file says. These intakes and the intakes above come from two files and are never combined.',
              ['Fiscal year', 'All outcomes', 'Placement', 'Percent', 'Re-referral', 'Percent', 'Neither', 'Percent'],
              [[y, c_(SAFE[y]['All Outcomes'][0])] + [x for k in ('Placement', 'Re-Referral', 'Neither') for x in (c_(SAFE[y][k][0]), SAFE[y][k][1])] + [R(REC_[f'SAFE:{y}'])] for y in SAFEY], D(SAFEF))
rec_ += table("The file's 24 measures, and how many rows each has for one year and category", 'A pair is one fiscal year and one category. Where a pair has several rows, no column says what tells them apart. Numbers from 0 to 9 are counted and not shown.',
              ['Measure (as the file prints it)', 'Rows', 'Pairs with one row', 'Pairs with several rows', 'Pairs whose rows differ', 'Numbers from 0 to 9'],
              [[m, c_(T['T01_performance_file']['rows_by_measure'][m])] + [c_(x) for x in SEV[m]] + [c_(SMALL.get(m, 0)), R(REC_[f'MEAS:{m}'])] for m in MEASURES], D(PF))
need(len(MEASURES) == 24, 'the heading says 24 measures')
rec_ += table('Measures with several statewide rows for one year: lowest and highest', 'The rows are never added or averaged. Where they differ, the lowest and the highest are shown and neither is called the value. The other measures with several rows, ' + ' and '.join(sorted(set(SEVERAL) - set(SPREAD))) + ', are counted in the table above and their rows are not shown.',
              ['Measure (as the file prints it)', 'Fiscal year', 'Rows', 'Lowest rate in any row', 'Highest rate in any row'], [[m, y, v[0], v[1], v[2], R(REC_[f'SEV:{m}:{y}'])] for m in SPREAD for y, v in SPREAD[m].items()], D(PF))
rec_ += table('The statewide row beside the six region rows added', 'The number of fiscal years in which the six region rows, added together, equal the statewide row. No single region is shown. The file explains no difference, and none is explained here.',
              ['Measure (as the file prints it)', 'Fiscal years with rows', 'Years the first number adds', 'Years the second number adds'],
              [[m] + v + [R(REC_[f'RA:{m}'])] for m, v in ADDS.items()] + [[m + ' (one number)', v[0], v[1], 'one number only', R(REC_[f'RA:{m}'])] for m, v in OADDS.items()], D(PF))
rec_ += ['', "## What the department's two dashboard pictures say, read by eye", '',
         f"_{EYE_LINE} The pictures show each dashboard's first tab only. The six rates on each map are the same six as in the data file for fiscal year 2026, compared by fingerprint; they are not printed here. {D('dash_receipt')}_", '',
         f"| Picture | What | Words read by eye | Record {D('dash_receipt')} |", '|---|---|---|---|']
for k, pic in PICTURES.items():
    rec_ += [f"| {pic['read']['Heading']} | {eye_label(a)} | {v} | {R(REC_[f'DASH:{k}'])} |" for a, v in pic['read'].items()]
rec_ += ['', "## Where the rule and the statute are set side by side", '', '_The wording of each, as saved. No conclusion is drawn about what either requires._', '', f"| Place | In the rule | In the statute | Record {D(WAC70)} |", '|---|---|---|---|',
         f"| An investigation longer than 90 days: the word that joins the two conditions | {JOIN[0]} | {JOIN[1]} | {R(REC_['RULE:days'])} |",
         f"| Reports whose maker is not known | points to RCW 26.44.030 ({T15['the_subsection_of_rcw_26_44_030_that_wac_110_30_0060_4_names']}) | the words on being unable to learn who reported are in subsection ({T15['the_subsection_of_rcw_26_44_030_that_holds_the_words_unable_to_learn_the_information']}) | {R(REC_['RULE:anon'])} |"]
rec_ += ['', '## Every counted value, for checking', '', "_The same numbers as in the tables above and in report 02, one line for each group of the answer key, as the grader reads them._", '', f"| What | Value | Unit | How counted | Source {D('receipt')} |", '|---|---|---|---|---|']
rec_ += [f"| {t['what']} ({t['id']}) | {shown(t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(dict.fromkeys(f'[D:{S(x)}]' for x in t['doc_ids']))} |" for t in b.totals]
rec_ += ['', '## The pinned sources', '', f"_{len(PINNED)} files, {c_(INPUT_BYTES)} bytes, fetched between {FETCHED[0]} and {FETCHED[-1]} (UTC), two pictures fetched on {READ}, and {len(REPORTS6)} reports ({c_(REP_BYTES)} bytes) fetched on {REP_READ}. The address and time of each fetch are in the receipts. {D('receipt')}_", '',
         f"| File | Bytes | sha256 | Fetched (UTC) | Address | Document {D('receipt')} |", '|---|---|---|---|---|---|']
rec_ += [f"| {r['path']} | {int(r['bytes']):,} | {r['sha256']} | {r['fetched_utc']} | {r['url']} | {D(r['path'])} |" for r in sorted(receipt, key=lambda r: r['path'])]
rec_ += [f"| {pic['zip']} | {os.path.getsize(PD(pic['zip'])):,} | {pic['zip_sha256']} | {READ} | {pic['url']} | {D(k)} |" for k, pic in PICTURES.items()]
rec_ += [f"| {r['path']} | {int(r['bytes']):,} | {r['sha256']} | {r['fetched_utc']} | {r['url']} | {D(r['path'])} |" for r in sorted(rep_receipt, key=lambda r: r['path'])]
rec_ += [f"| RECEIPT-first-contact-reports.tsv (the reports' receipt; not a government file) | {os.path.getsize(PR('RECEIPT-first-contact-reports.tsv')):,} | {REP_RECEIPT_SHA} |  | project files | {D('rep_receipt')} |",
         f"| RECEIPT.tsv (the receipt itself; not a government file) | {os.path.getsize(P('RECEIPT.tsv')):,} | {RECEIPT_SHA} |  | project files | {D('receipt')} |",
         f"| RECEIPT-dashboard-read.tsv (the pictures' receipt; not a government file) | {os.path.getsize(PD('RECEIPT-dashboard-read.tsv')):,} | {DASH_RECEIPT_SHA} |  | project files | {D('dash_receipt')} |",
         f"| {KEY_NAME} (the answer key; nothing in it is read by the builder; not a government file) | {os.path.getsize(KEYP):,} | {KEY_SHA} |  | Atlas repository | {D('key')} |"]

REPORT_WORDS = [(f'Report for fiscal year {y}, the {h}-hour line', f'yr{y}_{h}') for y in YR for h in ('24', '72')] + [
    ('Report for fiscal year 2025, on targets', 'rep_target'), ('Report for fiscal year 2025, on its metrics', 'rep_vary'),
    ('2025 Annual Progress and Services Report, page 275 of the .pdf', 'ap_memo'), ('The same report, page 275', 'ap_seen'), ('The same report, page 295', 'ap_dash')]
fin = ['# Report 02: findings', '', f"| Finding | Kind | Status | Who holds the duty | Edition | Count | {D('receipt')} |", '|---|---|---|---|---|---|---|']
fin += [f"| {s['title']} | {s['key_kind']} | found | Department of Children, Youth, and Families | public | {s['count']} {s['unit']} | {F(k)} |" for k, s in FS.items()]
for k, s in FS.items():
    fin += ['', f"## {s['title']}", '', f"- Finding {k[1:]} ({s['key_kind']}). Who holds the duty: Department of Children, Youth, and Families. Status: found. {F(k)}", f"- {s['statement']} {F(k)}", '', '### What the law and the rule say', '']
    fin += [f'- {LQ(c)}' for c in s['cites']] or [f'- No section of law is quoted for this finding. {F(k)}']
    if k in POLICY:
        fin += ['', "### What the department's policy says", '', f'- {POLICY[k][0]}. {cite("Q:" + POLICY[k][1])}']
        fin += [f'- "{QID[q][1]}" {cite("Q:" + q)}' for q in POLICY[k][1:]]
    if k == 'F12':
        fin += ['', "### What the department's reports say", '', f"_Words copied from the department's reports. IFF is the initial face-to-face contact; CW is child welfare. {D('rep_receipt')}_", '']
        fin += [f'- {where}: "{QID[q][1]}" {cite("Q:" + q)}' for where, q in REPORT_WORDS]
    fin += ['', '### What the record shows', '']
    fin += [f'- {a}: {fv(v)}. {cite(c)}' for a, v, c in s['facts']]
    if k == 'F01':
        fin += [f"_Beside the file's {FC_LOW[0][2]} for 24 Hours in fiscal year {LOWY}, the department's yearly report for the same year prints {YR[LOWY]['24 Hours']}. Both rates for every year are in finding 12. {cite('R:YR:' + LOWY)}_"]
    fin += ['', '### What this does and does not say', '']
    fin += [f"- {t}{'' if t.endswith(chr(46) + chr(39)) else '.'} {cite(c)}" for t, c in s['says']]
    fin += ['', '### Not shown', '']
    fin += [f'- {t}. {F(k)}' for t in s['not_shown']]

gap_ = ['# Report 03: gaps, and where the sources do not line up', '', '## What is missing', '']
gap_ += [f'- {k}. {GTEXT[k]} {Gt(k)}' for k in G]
gap_ += ['', '## Where the sources do not line up', '',
         f"- The performance file's description says its data are reported by fiscal year and region; it also holds statewide, age, race and ethnicity rows. {D(PV)} {D(PF)}",
         f"- {len(OFF)} of the {TESTED} statewide rates tested do not equal their own numerator over denominator rounded once to one decimal. All {TWICE} equal it when rounded to two decimals first and then to one. The printed rate is the one used everywhere. {D(PF)}",
         f"- The statewide row is labeled in three ways across the measures: 'State Wide', 'State-Wide' and 'Total'. {D(PF)}",
         f"- The department's yearly reports and its data file print different first contact rates for fiscal years 2023 to 2025 (finding 12). {D('rep_receipt')} {D(PF)}",
         f"- The 2025 Annual Progress and Services Report prints two sets of calendar year 2023 figures from the same named source (G23). {D(APSR)}",
         f"- The dashboards print 'Data last updated' {PICTURES['timely_cps_response']['read']['Data Last Updated, As Printed']} and {PICTURES['cps_response_rate']['read']['Data Last Updated, As Printed']} (read by eye from the pictures); the data file's rows were last updated on {UPDATED}. "
         f"{r_(['DASH:timely_cps_response', 'DASH:cps_response_rate'])} {D(PV)}"]
need({r['category'] for r in ROWS} >= STATEWIDE and TWICE == len(OFF), 'a line of report 03')

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address, size and sha256; the same {len(PINNED)} files are fingerprinted in the answer key folder's pinned_inputs_agency_sha256.txt. {D('receipt')}",
      f"- The answer key ({KEY_NAME}) and its second count were merged before any builder code was written. The sentences here follow the key's wording. The builder reads nothing from the key: every number is counted from the saved files. {D('key')}",
      f"- Each quote of law, rule or policy was found character for character in the saved page, read as the check rule on the quote says. {D(WAC70)} {D(RCW26)}",
      f"- The performance file's columns are year, metric, category, a label and a number for each of numerator and denominator, and a label and a number for the rate. Take the rows whose category is 'State Wide', 'State-Wide' or 'Total'. {D(PF)}",
      f"- The yearly reports' rates are on page 4 or 5 of each .pdf, in the table of measures. The calendar year 2023 counts are on page 15 of the 2025 Annual Progress and Services Report; take the last column, State. {D('rep_receipt')}",
      f"- The dashboard words can be checked by opening the two pictures at the addresses in report 01, or the copies kept in the .zip files. {D('timely_cps_response')} {D('cps_response_rate')}",
      '', '## Each finding and its records', '']
for k, s in FS.items():
    f = fx[FID[k]]
    pk.append(f"- {s['title']}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} records, {len(f['law_quote_ids'])} law quote{'' if len(f['law_quote_ids']) == 1 else 's'}. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec_, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap_, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': KEY_NAME,
    'title': "Washington: the child welfare agency's own performance record",
    'finding_ids': FID, 'finding_order': list(FS), 'gap_ids': G, 'finding_titles': {k: FS[k]['title'] for k in FS}, 'finding_policies': {k: v[0] for k, v in POLICY.items()},
    'total_paths': TOTPATH,
    'one_line': ONE_LINE,
    'decided': "Alexander, 2026-12-23: 04:22 UTC (decision card) scope approved; 09:08 UTC (in the thread) merge the agency answer key v0.1 (Atlas pull request 224); 09:49 UTC (in the thread) merge the corrected key v0.2 "
               "(Atlas pull request 226). 2026-12-24 03:59 UTC (in the thread): yes to correcting the first contact numbers, which became key v0.3 (Atlas pull request 231). "
               "2027-01-02 (project chat): yes to building this packet. It is a draft for review. The packet was built under their standing rule that steps which can be undone go ahead on the recommended option; it reaches nothing live.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (Alexander, 2026-12-19 09:21 UTC). Nothing in this part is held for the admin edition.",
    'names_rule': 'no child, parent, foster parent, relative caregiver, family member, reporter or caseworker is named; statewide rows only; no single region or age is shown; no number below 10 is shown; no name printed in any of the six reports is carried',
    'pinned_inputs': {'files': len(PINNED), 'bytes': INPUT_BYTES, 'pinned_on': READ, 'first_fetch_utc': FETCHED[0], 'last_fetch_utc': FETCHED[-1], 'receipt_sha256': RECEIPT_SHA, 'rows_last_updated': UPDATED,
                      'dashboard_pictures': len(PICTURES), 'reports': len(REPORTS6), 'reports_bytes': REP_BYTES, 'reports_read_on': REP_READ, 'reports_receipt_sha256': REP_RECEIPT_SHA, 'list': 'report/01-record.md, The pinned sources; docs/keys/foster-care/pinned_inputs_agency_sha256.txt'},
    'dashboard_readings': BY_EYE,
    'text_rules': {'htm': HTM_RULE, 'pdf': PDF_RULE, 'dataset_note': NOTE_RULE, 'statewide': ONE},
    'beyond_key': ["the response rate table carries 'Region 100' and the six regions added for all ten fiscal years (the key holds fiscal year 2026 and the count of years)",
                   'the sentence that opens RCW 74.13.031(2) and the sentence that closes RCW 74.13.031(8) are quoted on their own',
                   'two policy pages\' lines on where their procedures are kept are quoted'],
    'not_in_this_part': ['courts and mandated reporting law', 'agencies, facilities and money', 'guardians ad litem', 'Indian Child Welfare Act reviews', 'federal reviews and federal visit data', 'every other state'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (foster care lane)'
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
