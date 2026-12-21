#!/usr/bin/env python3
"""Sealed bundle of the tribal health and ICWA lane for one state (export format 0.1-DRAFT), built with the shared bundle core.

Shape: the elder-care v24 packet (Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").
Key: docs/keys/tribal-health-icwa/WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json. v0.1 was merged before this builder was written;
v0.2 (the IHS facility list) was committed before this builder read that list; v0.3 (every Washington row of that list
is public, with the contact IHS prints) was committed before this builder printed a tribally marked row or a contact field.
This builder shares no code with the key's recounts (tribal_icwa_key_recount_v1.py, tribal_icwa_key_recount_v3_ihs.py):
it reads the same pinned public inputs with its own parsers (the IHS layer from its JSON copy, the 2023 file with openpyxl).

Decided by Alexander on 2026-12-21: only the Recognition cards wait for a tribal council, and the rest of the tribal
material is public (08:59 UTC); names a government document prints are not hidden (09:13 UTC); "List clinics; findings
ask first" (09:55 UTC, decision card). So every active Washington row of IHS's list is carried and printed as IHS prints
it, with its contact. No finding is made about a tribal government's own program: any such finding goes to him first.

The state is a parameter from the start. Only WA has a source table so far; any other state stops with a plain error.

Usage: python3 -I build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <out_dir>
Needs poppler (pdftotext, pdfimages, pdfinfo) on PATH, and openpyxl.
"""
import csv, datetime, json, os, re, subprocess, sys

STATE, IN, TOOLS, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402

BUILDER_VERSION = '0.4.0'
if STATE != 'WA':
    raise SystemExit(f'no source table for {STATE} yet: only WA is built (each state needs its own ICWA law and review sources)')
NAME = 'wa-tribal-health-icwa-2026-12-v4'
# v1 (builder 0.1.0, seal 2cd8b687809a...) printed two total rows in the public edition that carry the figures of admin-only findings
# (the Lighthouse snapshot counts and the HCA map colour counts). Found by code review on PR 179. v2 ties each of those rows to its
# admin records, so the public edition holds them. Nothing else in the record changed.
# v3 (builder 0.3.0, key v0.2) adds IHS's own facility list, fetched on Alexander's computer on 2026-12-21. The key's IHS items were committed first.
# v4 (builder 0.4.0, key v0.3) changes one thing: every active Washington row of IHS's list is carried and printed as IHS prints it, tribally run
# clinics included, with the contact IHS prints (Alexander, 2026-12-21 08:59, 09:13 and 09:55 UTC). v3 counted 61 of the 68 rows and listed 7.
SUPERSEDES = 'a85bdcd8f50e478291dccf62ff1227e548ed99e1a38d6c650c8f7aae62cfad12'   # the seal of v3, as the shared registry tool reads it
SUPERSEDES_DETAIL = [
    {'bundle': 'wa-tribal-health-icwa-2026-12-v3', 'seal': SUPERSEDES,
     'why': "v4 lists all 68 Washington rows of IHS's list with their contacts (key v0.3, Alexander's decisions of 2026-12-21); v3 was not wrong, it held 61 rows and every contact under the earlier decision"},
    {'bundle': 'wa-tribal-health-icwa-2026-12-v2', 'seal': 'f22539a3e58bed44c159e2a4ea08cf4af62b2cdd12b1d7a2f2b3f9c49cf9ce40', 'why': "v3 adds IHS's facility list (key v0.2); the v2 record is carried unchanged apart from the lines that named the list as missing"},
    {'bundle': 'wa-tribal-health-icwa-2026-12-v1', 'seal': '2cd8b687809ac933366e8ea3f634d87de5a45078e692ec0d7a62db9447c0a501',
     'why': "v1's public edition printed two total rows (T07, T08) that carry the figures of admin-only findings F06A and F05; v2 holds them"}]
P = lambda *a: os.path.join(IN, *a)
b = bc.Bundle(NAME, os.path.abspath(__file__), 'tribal.icwa_health_state_bundle', BUILDER_VERSION,
              {'state': 'WA', 'domain': 'tribal_health_icwa',
               'what': "Indian child welfare duties (notice, qualified expert witness, placement preferences, the state's own monitoring) as Washington DCYF's 2025 case review measured them, and the federal record of IHS and tribal hospitals"})
S = bc.S
READ = '2026-12-21'


def pdftext(path):
    return subprocess.run(['pdftotext', '-layout', path, '-'], check=True, capture_output=True, text=True).stdout


# documents ------------------------------------------------------------------
DCYF = 'Washington State Department of Children, Youth, and Families (DCYF), Office of Tribal Relations'
DOCS = [
    ('statewide', 'dcyf/2025-Statewide-ICWCaseReviewReport.pdf', 'c6db666bcf89109ce29a2a537a3cf9ed7bca0aa1c5c3d7048e4e5cd58a2154ae',
     'DCYF Statewide 2025 Indian Child Welfare (ICW) Case Review Report', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/2025-Statewide-ICWCaseReviewReport.pdf', 'original date 2026-01-16'),
    ('guide', 'dcyf/ICW-CaseReview-Guide.pdf', '61155bb49e237e749291121966477a68f727faf05d40205e73262e04e21a10ca',
     "DCYF ICW Case Review Reviewer's Guide (the 28 review questions and the authority DCYF cites for each)", DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/ICW-CaseReview-Guide.pdf', 'revised 2025-03-12'),
    ('addendum', 'dcyf/2025-otr-icwcasereviewaddendum.pdf', '1cb960f3f0dc3c48f3e07cd675bc394c1915793e5c04c8d6cff4885167673649',
     'DCYF 2025 ICW case review addendum', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/tribal/2025-otr-icwcasereviewaddendum.pdf', '2025 review'),
    ('evaluation', 'dcyf/ICW-Evaluation.pdf', '8148e1b7931d0a1615cf7438763b483e908a38f3cdbb5b3a82e875599850dd3a',
     'DCYF ICW evaluation report', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/reports/ICW-Evaluation.pdf', '2025-03-06'),
    ('rcw', 'law/RCW_13.38_combined.pdf', 'f293486d9262a7dc244fae05e69413288caa8a9faa817f93eb362737003543de',
     'Chapter 13.38 RCW, Washington State Indian Child Welfare Act (combined chapter)', 'Washington State Legislature, Office of the Code Reviser',
     'https://lawfilesext.leg.wa.gov/law/RCWArchive/2024/pdf/RCW%20%2013%20%20TITLE/RCW%20%2013%20.%2038%20%20CHAPTER/RCW%20%2013%20.%2038%20%20COMBINEDCHAPTER.pdf', 'certified 2024-07-12'),
    ('title13', 'law/RCW_title13_chapter_list_2026-12-21.html', 'b8dc85488d4dd2a9e0931db628a07e6b1ace9977d3474e544c0636f43b17d435',
     'Title 13 RCW chapter list', 'Washington State Legislature', 'https://app.leg.wa.gov/RCW/default.aspx?cite=13', 'read 2026-12-21'),
    ('cfr', 'law/25CFR23.xml', '71da5e3b15876b3a9ffa44d809692de0068169ac61f74aebd48ef2166225d505',
     '25 CFR part 23, Indian Child Welfare Act (eCFR versioner API, point in time 2026-12-01)', 'Office of the Federal Register (eCFR)',
     'https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-25.xml?part=23', '2026-12-01'),
    ('usc', 'law/USCODE-25-chap21.htm', '40461d40ad5f9f112262459137f13f605e28799722cc9e5c89d5572a23772ee2',
     '25 U.S.C. chapter 21, Indian Child Welfare (United States Code, 2023 edition)', 'U.S. Government Publishing Office',
     'https://www.govinfo.gov/content/pkg/USCODE-2023-title25/html/USCODE-2023-title25-chap21.htm', '2023 edition'),
    ('fr_agents', 'fr/fr_2026-10420.pdf', '309b1ad92814123ffed5410c6136e74e1a14bd8a08628f7f38753cfae27c925a',
     'Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 91 FR 30665', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2026-05-26/pdf/2026-10420.pdf', '2026-05-26'),
    ('fr_agents_meta', 'fr/fr_2026-10420.json', '86830c9976051a2b56f4e9a34250848c66423f238408435c290b462f1ac0f8b7',
     'Federal Register API record for document 2026-10420 (as fetched; the API adds fields that change between reads)', 'Office of the Federal Register',
     'https://www.federalregister.gov/api/v1/documents/2026-10420.json', '2026-05-26'),
    ('fr_agents_2025', 'fr/fr_2025-13018.htm', '1708167c165607f8ea7f405125ca89f2b796dff292cee4a08f2a31ff96107e22',
     'Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 90 FR 30950 (text; as fetched, the page obscures e-mail addresses differently on each read)', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2025-07-11/html/2025-13018.htm', '2025-07-11'),
    ('fr_tribes', 'fr/fr_2026-01899.pdf', '088059e414371ea9443c0350d6efad06db43d44d44d50e382f70014cdfc66911',
     'Indian Entities Recognized by and Eligible To Receive Services From the United States Bureau of Indian Affairs, 91 FR 4102', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2026-01-30/pdf/2026-01899.pdf', '2026-01-30'),
    ('hgi', 'cms/hospital_general_information_xubh-q36u_2026-10-26.csv', 'ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559',
     'CMS Hospital General Information', 'Centers for Medicare & Medicaid Services (CMS)', 'https://data.cms.gov/provider-data/dataset/xubh-q36u', '2026-10-26'),
    ('pos', 'cms/pos_qies_hospital_and_other_Q3_2026.csv', '8c83318826efc7de996811c22b67f5422ad639581e94830817645d5c0585bf7c',
     'CMS Provider of Services file, hospital and non-hospital facilities', 'Centers for Medicare & Medicaid Services (CMS)',
     'https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/provider-of-services-file-quality-improvement-and-evaluation-system', 'Q3 2026'),
    ('hca', 'hca/wa-tribes-and-tribal-clinics_82-329_2025-09.pdf', '8231601537eb088efa871117acc0ae50a41b17124a49383eae5eac0be187c40f',
     'Tribes and Tribal Health Clinics in Washington State (map), HCA 82-329 (9/25)', 'Washington State Health Care Authority (HCA)',
     'https://www.hca.wa.gov/assets/program/wa-tribes-and-tribal-clinics.pdf', '2025-09'),
    ('lighthouse', 'lighthouse/icwa_contact_points_snapshot_2026-12-21.json', '65ea4792c1eed1ce3dd378d3595228dd79791d50c974d5fda6553eec8ee117f0',
     "read-only count of the ICWA contact points Luminari's Lighthouse directory serves, by state, with the SQL used", 'Luminari (Lighthouse resource directory)',
     'Lighthouse Supabase, view v_luminari_resource_contact_points_current_v3_13', 'read 2026-12-21 03:44 UTC'),
]
for i, pin in enumerate(['fe13f86bb72cea00aab87b23a75c89c93e12629c4ae55aa9e1877c563bea95de', 'a691b7a925eaec470c0120a930b0f3ff8e699b5511a8072aac515fd7339d80de',
                         '593528193c50881c69e6cfc120f44d26bc6a4988b15fe6f7472dacc424461091', '917e44930b024878f3fa1115f54a04b2f92d9aad63055bb01c22cd7c949fb2be',
                         'c7c19f266295dd3facd43b1e835ffc6df09398ddfb01013e9b56acdaf3ebe560', '4db294c2fd32f4addf6876cc5e8a959507ade10c3a3329953d87a5eb2ce90f9f'], 1):
    DOCS.append((f'region{i}', f'dcyf/2025-Region{i}-ICWCaseReviewReport.pdf', pin, f'DCYF Region {i} 2025 ICW Case Review Report (narrative; not parsed in v1)', DCYF,
                 f'https://www.dcyf.wa.gov/sites/default/files/pdf/2025-Region{i}-ICWCaseReviewReport.pdf', '2025 review'))
IHS = 'Indian Health Service (IHS)'
IHS_ARC = "Indian Health Service (IHS), on ArcGIS Online (organization VFLAJVozK0rtzQmT, owner basemaps_IHS)"
LAYER_URL = 'https://services2.arcgis.com/VFLAJVozK0rtzQmT/arcgis/rest/services/ITU_Health_Facilities_View/FeatureServer/0'
DOCS += [
    ('ihs_page', 'ihs/findhealthcaremap.html', '46dfb12675bb58f282b362930a5da154ecafacbcaae6c64fbc459419eee53723',
     "IHS 'Find Health Care' page (it embeds the map app and holds no data of its own)", IHS, 'https://www.ihs.gov/findhealthcaremap/', 'fetched 2026-12-21'),
    ('ihs_app_item', 'ihs/arcgis_experience_item.json', '4937667163f1d50090c4bda245d614d77a2f15d4eee3bcca507952de7d17b94b',
     "catalogue entry of the 'IHS Find Health Care Map Application'", IHS_ARC, 'https://www.arcgis.com/sharing/rest/content/items/81d3f6caf10544569371078979cff522?f=json', 'fetched 2026-12-21'),
    ('ihs_app_config', 'ihs/arcgis_experience_config.json', '17ad7ce033b138dbe4c0641a1821d0768758faf64dba8154b80172ba482c9b9f',
     "configuration of the 'IHS Find Health Care Map Application' (names its web map)", IHS_ARC, 'https://www.arcgis.com/sharing/rest/content/items/81d3f6caf10544569371078979cff522/data?f=json', 'fetched 2026-12-21'),
    ('ihs_webmap', 'ihs/arcgis_webmap_config.json', 'fcb0904e34c87ca3378b5aa5c32a4c2764f6d67f5d3e9fdb6f6a11f086e9d36d',
     "web map of the 'IHS Find Health Care Map Application' (names its facility layer)", IHS_ARC, 'https://www.arcgis.com/sharing/rest/content/items/8424d1b6e66645cf9ac6ec0e8679aed4/data?f=json', 'fetched 2026-12-21'),
    ('ihs_layer_info', 'ihs/arcgis_layer0_info.json', '230ff477e435e235ba1521ef00810f6a8dc0b3da145ff46ff26647c9c120ef5d',
     'IHS facility layer IHS_Health_Facilities_WEB: its definition (fields, filter, last edit)', IHS_ARC, LAYER_URL + '?f=json', 'data last edited 2026-12-18'),
    ('ihs_layer_count', 'ihs/arcgis_layer0_count.json', '3739bf65430a08d53202d0c78783cb6c39a17e115f558183d0bb05b5f23b0461',
     'IHS facility layer: row count from its own count endpoint', IHS_ARC, LAYER_URL + '/query?where=1%3D1&returnCountOnly=true&f=json', 'data last edited 2026-12-18'),
    ('ihs_layer', 'ihs/ITU_Health_Facilities_View_layer0_all.json', '4e15c469dfa739271e6c73b8a9a15e79340dc7072a78f4c919fd1e19f2bf1370',
     'IHS facility layer: every active row (IHS, tribal and urban Indian health facilities), JSON', IHS_ARC,
     LAYER_URL + '/query?where=1%3D1&outFields=*&orderByFields=OBJECTID_1&returnGeometry=true&f=json', 'data last edited 2026-12-18'),
    ('ihs_layer_geojson', 'ihs/ITU_Health_Facilities_View_layer0_all.geojson', '1a5251126eb759d8ca95401a80d5926f45e38bfa41ae485dbbf2ac3ce627eda4',
     "IHS facility layer: the same rows as GeoJSON (the answer key's recount reads this copy)", IHS_ARC,
     LAYER_URL + '/query?where=1%3D1&outFields=*&orderByFields=OBJECTID_1&returnGeometry=true&f=geojson', 'data last edited 2026-12-18'),
    ('ihs_2023', 'ihs/ihs_facilities.xlsx', 'fc4eff993048e84b545a5f1da6451fde2bc18920d0a8cab8ea7d5bde057bb6d0',
     'IHS, Tribal, & Urban Indian Health Facilities List, released June 2023 (Excel)', IHS, 'https://www.ihs.gov/sites/locations/themes/responsive2017/display_objects/documents/ihs_facilities.xlsx', 'released June 2023'),
    ('ihs_receipt', 'ihs/RECEIPT.tsv', '7cc6d0e9ebc130f841777ef4241eb5ae4fda8528758b07820e05909c415dece8',
     "download receipt for the IHS files: address, status, headers, time, size and sha256 of each file as fetched on Alexander's computer", 'Luminari (tribal health and ICWA lane)',
     "written beside the downloads, 2026-12-21 05:41 to 05:43 UTC", 'fetched 2026-12-21'),
]
N_IHS_DOCS = sum(1 for d_ in DOCS if d_[1].startswith('ihs/'))
for key, rel, pin, dtype, party, url, release in DOCS:
    b.doc(key, P(rel), dtype, party, url, release, READ, expect_sha=pin)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'

# source texts -----------------------------------------------------------------
ST_RAW = pdftext(P('dcyf/2025-Statewide-ICWCaseReviewReport.pdf'))
FURNITURE = ('Original Date', 'Office of Tribal Relations |', 'STATEWIDE 2025 ICW CASE REVIEW REPORT')
st_lines = [l for l in ST_RAW.split('\n') if not any(f in l for f in FURNITURE) and not re.fullmatch(r'\s*\d{1,3}\s*', l)]
ST_FLAT = bc.norm(' '.join(st_lines))
GD_RAW = pdftext(P('dcyf/ICW-CaseReview-Guide.pdf'))
gd_lines = [l for l in GD_RAW.split('\n') if not any(f in l for f in ('Original Date', 'Office of Tribal Relations |', 'REVIEWER’S GUIDE', "REVIEWER'S GUIDE"))]
RCW_FLAT = bc.norm(' '.join(l for l in pdftext(P('law/RCW_13.38_combined.pdf')).split('\n') if 'Certified on' not in l))
CFR_FLAT = bc.markup_text(P('law/25CFR23.xml'))
USC_FLAT = bc.markup_text(P('law/USCODE-25-chap21.htm'))
TXT = {'rcw': RCW_FLAT, 'cfr': CFR_FLAT, 'usc': USC_FLAT}
RULES = {'rcw': "text of the Code Reviser's combined-chapter PDF (pdftotext -layout, page footers dropped, whitespace collapsed) must contain the quote exactly",
         'cfr': 'whitespace-collapsed text of the eCFR XML with tags removed must contain the quote exactly',
         'usc': 'whitespace-collapsed text of the govinfo HTML with tags removed must contain the quote exactly'}

# law ----------------------------------------------------------------------------
LAW = {
    'RCW 13.38.070(1)': ('rcw', 'subsection (1), first sentence',
        "the petitioning party shall notify the parent or Indian custodian and the Indian child's tribe or tribes, by certified mail, return receipt requested, and by use of a mandatory Indian child welfare act notice addressed to the tribal agent designated by the Indian child's tribe or tribes for receipt of Indian child welfare act notice, as published by the bureau of Indian affairs in the federal register."),
    'RCW 13.38.070(1), ten days': ('rcw', 'subsection (1), fourth sentence',
        'No foster care placement or termination of parental rights proceeding shall be held until at least ten days after receipt of notice by the parent or Indian custodian and the tribe.'),
    'RCW 13.38.130(2)': ('rcw', 'subsection (2), first sentence',
        'No involuntary foster care placement may be ordered in a child custody proceeding in the absence of a determination, supported by clear and convincing evidence, including testimony of qualified expert witnesses, that the continued custody of the child by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child.'),
    'RCW 13.38.130(4)(a)': ('rcw', 'subsection (4)(a), third sentence',
        'at least twenty days prior to any evidentiary hearing in which the testimony of the witness will be required.'),
    'RCW 13.38.180(2)': ('rcw', 'subsection (2), introductory text',
        "In any foster care or preadoptive placement, a preference shall be given, in absence of good cause to the contrary, to the child's placement with one of the following:"),
    'RCW 13.38.180(4)': ('rcw', 'subsection (4)',
        "if a different order of placement preference is established by the child's tribe, the court or agency effecting the placement shall follow the order of preference established by the tribe so long as the placement is in the least restrictive setting appropriate to the particular needs of the child."),
    'RCW 13.38.190(1)': ('rcw', 'subsection (1), first sentence',
        "The department, in consultation with Indian tribes, shall establish standards and procedures for the department's review of cases subject to this chapter and methods for monitoring the department's compliance with provisions of the federal Indian child welfare act and this chapter."),
    '25 U.S.C. 1912(a)': ('usc', 'section 1912(a), first sentence',
        "the party seeking the foster care placement of, or termination of parental rights to, an Indian child shall notify the parent or Indian custodian and the Indian child's tribe, by registered mail with return receipt requested, of the pending proceedings and of their right of intervention."),
    '25 U.S.C. 1912(e)': ('usc', 'section 1912(e)',
        'No foster care placement may be ordered in such proceeding in the absence of a determination, supported by clear and convincing evidence, including testimony of qualified expert witnesses, that the continued custody of the child by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child.'),
    '25 U.S.C. 1915(c)': ('usc', 'section 1915(c), first sentence',
        "if the Indian child's tribe shall establish a different order of preference by resolution, the agency or court effecting the placement shall follow such order so long as the placement is the least restrictive setting appropriate to the particular needs of the child, as provided in subsection (b) of this section."),
    '25 CFR 23.11(a)': ('cfr', 'section 23.11(a), third sentence',
        'Copies of these notices must be sent to the appropriate Regional Director listed in paragraphs (b)(1) through (12) of this section by registered or certified mail with return receipt requested'),
    '25 CFR 23.11(b)(11)': ('cfr', 'section 23.11(b)(11), first sentence',
        '(11) For child-custody proceedings in Idaho, Oregon, or Washington, notices must be sent to the following address: Portland Regional Director, Bureau of Indian Affairs, 911 NE 11th Avenue, Portland, Oregon 97232.'),
    '25 CFR 23.122(a)': ('cfr', 'section 23.122(a), first sentence',
        "(a) A qualified expert witness must be qualified to testify regarding whether the child's continued custody by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child and should be qualified to testify as to the prevailing social and cultural standards of the Indian child's Tribe."),
}
for cite, (dk, loc, text) in LAW.items():
    b.law_row(cite, dk, loc, text, TXT[dk], READ, RULES[dk])
Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
HAS_24H = {k: bool(re.search(r'24 hours|twenty-four hours|24-hour', TXT[k])) for k in ('rcw', 'cfr')}
t13 = open(P('law/RCW_title13_chapter_list_2026-12-21.html'), encoding='utf-8', errors='replace').read()
T13_CHAPTERS = sorted(set(re.findall(r"cite=(13\.\d+[A-Z]?)'", t13)))

# DCYF statewide review: sample, review years, question tables ---------------------
def cells(tokens, spill):
    """'X of Y' cells from a row of word tokens. A cell whose second number wrapped to the next line takes it from there, in order."""
    out, i = [], 0
    while i < len(tokens):
        t = tokens[i]
        if t in ('--', 'N/A'):
            out.append(None); i += 1
        elif t.isdigit() and i + 1 < len(tokens) and tokens[i + 1] == 'of':
            nxt = tokens[i + 2] if i + 2 < len(tokens) else None
            after = tokens[i + 3] if i + 3 < len(tokens) else None
            if nxt is not None and nxt.isdigit() and after != 'of':
                out.append([int(t), int(nxt)]); i += 3
            else:
                if not spill:
                    raise bc.BuildError('a wrapped cell has no number on the next line')
                out.append([int(t), int(spill.pop(0))]); i += 2
        else:
            i += 1
    return out


# The question tables sit between the body's 'Statewide Results' text and its 'Summary of Statewide Results' heading
# (the same headings also appear once in the contents page, as dotted lines, which this skips).
body_end = next(i for i, l in enumerate(st_lines) if l.strip() == 'Summary of Statewide Results')
body_start = min(i for i, l in enumerate(st_lines[:body_end]) if re.match(r'Question \d+:', l))
QS, cur = {}, None
i = body_start
while i < body_end:
    l = st_lines[i]
    m = re.match(r'Question (\d+):\s*(.*)', l)
    if m:
        cur = int(m.group(1))
        if cur in QS:
            raise bc.BuildError(f'question {cur} appears twice in the statewide tables')
        QS[cur] = {'text': [m.group(2)], 'in_text': True, 'cells': None, 'pct': None}
    elif cur is not None:
        q = QS[cur]
        if l.strip().startswith('Case Type'):
            q['in_text'] = False
        elif q['in_text'] and l.strip():
            q['text'].append(l.strip())
        elif '% Fully' in l and q['pct'] is None:
            mm = re.search(r'% Fully\s*(?:Achieved)?\s+([\d.]+%|N/A)', l)
            q['pct'] = mm.group(1) if mm else None
        elif 'Count of Fully' in l and q['cells'] is None:
            row = l.split('Count of Fully', 1)[1].replace('Achieved', ' ')
            spill = re.findall(r'\d+', st_lines[i + 1]) if i + 1 < body_end else []
            q['cells'] = cells(row.split(), spill)
    i += 1
if sorted(QS) != list(range(1, 29)):
    raise bc.BuildError('the statewide report does not give questions 1 to 28 once each')
for n, q in QS.items():
    q['text'] = bc.norm(' '.join(q['text']))
    if q['cells'] is None or len(q['cells']) != 7:
        raise bc.BuildError(f'question {n}: expected a statewide cell and six regional cells')
    q['statewide'], q['regions'] = q['cells'][0], q['cells'][1:]

m = re.search(r'Region 1\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 2\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 3\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 4\s+(\d+)\s+(\d+)\s+(\d+)\s+'
              r'Region 5\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 6\s+(\d+)\s+(\d+)\s+(\d+)\s+Statewide\s+(\d+)\s+(\d+)\s+(\d+)', ST_FLAT)
if not m:
    raise bc.BuildError('sample table not found')
sv = [int(x) for x in m.groups()]
SAMPLE = {f'Region {k + 1}': sv[k * 3:k * 3 + 3] for k in range(6)}
SAMPLE['Statewide'] = sv[18:21]
if [sum(SAMPLE[f'Region {k}'][j] for k in range(1, 7)) for j in range(3)] != SAMPLE['Statewide']:
    raise bc.BuildError('regional samples do not add up to the statewide sample')
ym = re.search(r'The first review occurred in (\d{4}), followed by subsequent reviews in (\d{4}(?:,? (?:and )?\d{4})*)\.', ST_FLAT)
YEARS = sorted({int(ym.group(1)), *map(int, re.findall(r'\d{4}', ym.group(2))), 2025})
NOT_COMPARABLE = 'results of the current review are not comparable to those of prior reviews'
if NOT_COMPARABLE not in ST_FLAT or 'in accordance with RCW 13.38.190' not in ST_FLAT:
    raise bc.BuildError('the statewide report no longer carries the not-comparable statement or its RCW 13.38.190 reference')
WINDOW = {'practice_from': '2024-07-01' if 'beginning on July 1, 2024' in ST_FLAT else None,
          'reviewed': 'August 2025 to December 2025' if 'began in August 2025 and was completed in December 2025' in ST_FLAT else None,
          'report_original_date': '2026-01-16' if 'Original Date: Jan. 16, 2026' in ST_RAW else None}
if None in WINDOW.values():
    raise bc.BuildError('the statewide report no longer states its review window or original date as pinned')
t1a = next(i for i, l in enumerate(st_lines) if 'Tribe/Nation/Bands' in l)
t1b = next(i for i, l in enumerate(st_lines) if 'Statewide Practice Themes' in l and i > t1a)
T1 = [int(mm.group(1)) for l in st_lines[t1a + 1:t1b] for mm in [re.search(r'[ \t](\d{1,3})[ \t]*$', l)] if mm]   # per-tribe child counts: only how many rows and how many are 1-3 are kept

# Appendix B (questions 1 to 9 by program type): statewide CPS + CFWS, set beside the summary table
ap_a = next(i for i, l in enumerate(st_lines) if l.strip().startswith('Appendix B: Questions 1-9') and i > body_end)
APX, cur, mode = {}, None, None
for l in st_lines[ap_a:]:
    m = re.match(r'Question (\d+):', l)
    if m:
        cur, mode = int(m.group(1)), None
        APX[cur] = {'CPS': [], 'CFWS': []}
        continue
    if cur is None:
        continue
    mm = re.match(r'\s*(CPS|CFWS) (Count of|% Fully)', l)
    if mm:
        mode = mm.group(1) if mm.group(2) == 'Count of' else None
    if mode:
        APX[cur][mode] += [[int(a), int(c)] for a, c in re.findall(r'(\d+) of (\d+)', l)]
APX_CHECK = []
for n in sorted(APX):
    a = APX[n]
    if len(a['CPS']) != 7 or len(a['CFWS']) != 7:
        raise bc.BuildError(f'Appendix B question {n}: expected seven cells for each program type')
    both = [a['CPS'][0][0] + a['CFWS'][0][0], a['CPS'][0][1] + a['CFWS'][0][1]]
    reg = {t: [sum(c[0] for c in a[t][1:]), sum(c[1] for c in a[t][1:])] for t in ('CPS', 'CFWS')}
    APX_CHECK.append({'q': n, 'cps': a['CPS'][0], 'cfws': a['CFWS'][0], 'sum': both, 'summary': QS[n]['statewide'],
                      'agrees_with_summary': both == QS[n]['statewide'],
                      'cps_regions_sum': reg['CPS'], 'cfws_regions_sum': reg['CFWS'],
                      'appendix_self_consistent': reg['CPS'] == a['CPS'][0] and reg['CFWS'] == a['CFWS'][0]})

# reviewer's guide: the authority DCYF cites for each question -------------------
first = lambda s: re.sub(r'[^a-z]', '', s.lower())[:18]
toc_end = max(i for i, l in enumerate(gd_lines[:160]) if re.match(r'\s*28\.\s', l))
blocks, want, cur = {}, 1, None
for l in gd_lines[toc_end + 1:]:
    m = re.match(r'\s{0,8}(\d{1,2})\.\s+(\S.*)', l)
    if m and int(m.group(1)) == want and want <= 28 and first(m.group(2)) == first(QS[want]['text'])[:len(first(m.group(2)))]:
        cur = want; blocks[cur] = []; want += 1
    if cur is not None:
        blocks[cur].append(l)
if sorted(blocks) != list(range(1, 29)):
    raise bc.BuildError("the guide's 28 questions were not all found in order, each opening like the report's question")
AUTH = {}
for n, ls in blocks.items():
    t = ' '.join(ls)
    AUTH[n] = {'rcw': sorted(set(re.findall(r'RCW (13\.3\d\.\d{3})', t))),
               'cfr': sorted(set(re.findall(r'25 C\.?F\.?R\.? ?§? ?(23\.\d+)', t))),
               'usc': sorted(set(re.findall(r'25 U\.?S\.?C\.? ?§? ?(\d{4})', t))),
               'policy': sorted(set(re.findall(r'Policies (?:and|&) Procedures (2\.\d+\.\d+)', t)))}
    AUTH[n]['law'] = bool(AUTH[n]['rcw'] or AUTH[n]['cfr'] or AUTH[n]['usc'])
N_1339 = len(re.findall(r'RCW 13\.39\.130', ' '.join(gd_lines)))
LAWQ = sorted(n for n in AUTH if AUTH[n]['law'])

# records ------------------------------------------------------------------------
REL = 'DCYF 2025 ICW case review (practice from 2024-07-01; reviewed August to December 2025)'
ID_Q = 'dcyf_icw_review_question'
qid = lambda n: f'dcyf-icw-2025:Q{n}'
cell_txt = lambda c: 'not applicable (DCYF prints N/A or --)' if c is None else f'{c[0]} of {c[1]}'
SINGLE = {(n, k) for n, q in QS.items() for k, c in enumerate(q['regions'], 1) if c and c[1] == 1}
SINGLE_SW = {n for n, q in QS.items() if q['statewide'] and q['statewide'][1] == 1}
HELD_REGIONS = sorted({n for n, _ in SINGLE} | SINGLE_SW)     # questions whose regional row is held from the public edition
QREC, RREC, spine = {}, {}, []


def spine_row(rid, admin_reason=None):
    r = b.rec_by_id[rid]
    row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r['release'], 'fields': r['fields'],
           'visibility': 'admin' if admin_reason else 'public'}
    if admin_reason:
        row['visibility_reason'] = admin_reason
    spine.append(row)


for n in sorted(QS):
    q, a = QS[n], AUTH[n]
    f = {'Question': str(n), 'Question Text (as DCYF prints it)': q['text'], 'Area': 'Statewide',
         'Cases Marked Fully Achieved': '' if q['statewide'] is None else str(q['statewide'][0]),
         'Applicable Cases': '' if q['statewide'] is None else str(q['statewide'][1]),
         'DCYF Printed Percent': q['pct'] or '',
         'Authority DCYF Cites': 'law cited by DCYF' if a['law'] else 'DCYF policy only',
         'RCW Cited (as printed in the guide)': ', '.join(a['rcw']), 'DCYF Policies Cited': ', '.join(a['policy'])}
    QREC[n] = b.record('dcyf_icw_2025_question_statewide', REL, qid(n), ID_Q, f'Question {n}', f, 'statewide')
    spine_row(QREC[n], 'single_record' if n in SINGLE_SW else None)
    for k, c in enumerate(q['regions'], 1):
        f = {'Question': str(n), 'Area': f'Region {k}', 'Cases Marked Fully Achieved': '' if c is None else str(c[0]), 'Applicable Cases': '' if c is None else str(c[1])}
        RREC[(n, k)] = b.record('dcyf_icw_2025_question_region', REL, qid(n), ID_Q, f'Question {n}', f, 'statewide')
        spine_row(RREC[(n, k)], 'single_record' if (n, k) in SINGLE else None)
SREC = {}
for area in ['Statewide'] + [f'Region {k}' for k in range(1, 7)]:
    cps, cfws, tot = SAMPLE[area]
    SREC[area] = b.record('dcyf_icw_2025_sample', REL, 'dcyf-icw-2025:sample:' + area.lower().replace(' ', '-'), 'dcyf_icw_review_area', area,
                          {'Area': area, 'CPS and CPS/FAR Cases': str(cps), 'CFWS Cases': str(cfws), 'Cases Reviewed': str(tot)}, 'statewide')
YREC = {y: b.record('dcyf_icw_review_year', 'DCYF Statewide 2025 ICW Case Review Report', f'dcyf-icw-review:{y}', 'dcyf_icw_review_year', str(y),
                    {'Review Year': str(y), 'Stated In': 'this report' if y == 2025 else "the 2025 report's history of earlier reviews"}, 'statewide') for y in YEARS}

rows = lambda k, enc: list(csv.DictReader(open(b.doc_paths[k], encoding=enc, newline='')))
HGI_COLS = ['Facility ID', 'Facility Name', 'City/Town', 'State', 'Hospital Type', 'Hospital Ownership']
POS_COLS = ['PRVDR_NUM', 'FAC_NAME', 'CITY_NAME', 'STATE_CD', 'PRVDR_CTGRY_CD', 'GNRL_CNTL_TYPE_CD', 'PGM_TRMNTN_CD']
b.columns_kept = {'cms_hgi_tribal_hospital': HGI_COLS, 'cms_pos_tribal_control_hospital': POS_COLS}
hgi, pos = rows('hgi', 'utf-8-sig'), rows('pos', 'latin-1')
hgi_t = [r for r in hgi if r['Hospital Ownership'] == 'Tribal']
pos_t = [r for r in pos if r['GNRL_CNTL_TYPE_CD'] == '10' and r['PGM_TRMNTN_CD'] == '00']
HREC = {r['Facility ID']: b.record('cms_hgi_tribal_hospital', 'CMS Hospital General Information 2026-10-26', r['Facility ID'], 'ccn', r['Facility Name'].strip(),
                                   {c: r[c].strip() for c in HGI_COLS}, 'hgi') for r in hgi_t}
PREC = {r['PRVDR_NUM']: b.record('cms_pos_tribal_control_hospital', 'CMS Provider of Services Q3 2026', r['PRVDR_NUM'], 'ccn', r['FAC_NAME'].strip(),
                                 {c: r[c].strip() for c in POS_COLS}, 'pos') for r in pos_t}
WA_HGI_TRIBAL = sum(1 for r in hgi_t if r['State'] == 'WA')
WA_HGI_FED = sum(1 for r in hgi if r['State'] == 'WA' and r['Hospital Ownership'] == 'Government - Federal')
WA_POS = sum(1 for r in pos if r['STATE_CD'] == 'WA' and r['GNRL_CNTL_TYPE_CD'] in ('05', '10') and r['PGM_TRMNTN_CD'] == '00')
POS_ONLY, HGI_ONLY = sorted(set(PREC) - set(HREC)), sorted(set(HREC) - set(PREC))
POS_BY = {r['PRVDR_NUM']: r for r in pos_t}

lh = json.load(open(b.doc_paths['lighthouse'], encoding='utf-8'))
LREC = {}
for r in lh['rules']:
    nm = r['rule'].split(':')[0]
    if sum(r['by_state'].values()) != r['icwa_contact_points']:
        raise bc.BuildError('Lighthouse snapshot: the by-state counts do not add up to the total')
    LREC[nm] = b.record('lighthouse_icwa_contact_points_snapshot', lh['read_at_utc'], 'lighthouse:icwa-contact-points:' + nm, 'lighthouse_matching_rule', nm + ' rule',
                        {'Matching Rule': r['rule'], 'ICWA Contact Points': str(r['icwa_contact_points']), 'In Washington, Oregon or Idaho': str(r['in_wa_or_id']),
                         'Naming Portland': str(r['mention_portland']), 'States With A Contact Point': ', '.join(k for k in sorted(r['by_state']) if k != 'none')}, 'lighthouse')
    spine_row(LREC[nm], 'single_record')
LH = {r['rule'].split(':')[0]: r for r in lh['rules']}

# HCA map: the operator type is a colour, read by eye from the legend on 2026-12-21. The text layer confirms only that each label exists.
HCA_TXT = bc.norm(pdftext(b.doc_paths['hca']))
HCA_READ = [('Colville Service Unit-Omak', 'Colville Service', 'IHS-operated'), ('Colville Service Unit-Nespelem', 'Unit-Nespelem', 'IHS-operated'),
            ('Wellpinit Service Unit', 'Wellpinit', 'IHS-operated'), ('Yakama Service Unit', 'Yakama', 'IHS-operated'),
            ('SIHB', 'SIHB', 'urban Indian health program'), ('NATIVE Project', 'NATIVE', 'urban Indian health program'),
            ('Samish', 'Samish', 'no clinic, Purchased and Referred Care only'), ('Hoh', 'Hoh', 'no clinic, Purchased and Referred Care only')]
for legend in ('Tribal Clinic - Indian Health Service', 'Urban Indian Health Programs', 'No Clinic - Purchased and Referred Care Only', '82-329 (9/25)'):
    if legend not in HCA_TXT:
        raise bc.BuildError('HCA map: legend entry or form number not found: ' + legend)
MREC = {}
for label, probe, kind in HCA_READ:
    if probe not in HCA_TXT:
        raise bc.BuildError('HCA map: label not found in the text layer: ' + label)
    MREC[label] = b.record('hca_map_label_visual_read', 'HCA 82-329 (9/25)', 'hca-82-329:' + label.lower().replace(' ', '-'), 'hca_map_label (not an official ID)', label,
                           {'Map Label': label, 'Operator Type By Colour': kind, 'How Read': "colour compared with the map's legend by eye; not in the text layer"}, 'hca')
    spine_row(MREC[label], 'single_record')
HCA_N = {k: sum(1 for _, _, x in HCA_READ if x == k) for k in ('IHS-operated', 'urban Indian health program', 'no clinic, Purchased and Referred Care only')}

# IHS facility list (key v0.3) ---------------------------------------------------------
# Every active row of the state is carried as a record and printed as IHS prints it, whoever runs the site, with the contact IHS prints (Alexander, 2026-12-21).
# 'Run By' is what ITU_CODE, OPERATED_BY and LOCATION_TYPE (IHS's "GOVERNANCE TYPE") all say; where they differ it says 'fields disagree'. Nothing else decides it.
# No row of another state is carried, and no contact of another state's row.
ihs_rows = [f['attributes'] for f in json.load(open(b.doc_paths['ihs_layer'], encoding='utf-8'))['features']]
ihs_info = json.load(open(b.doc_paths['ihs_layer_info'], encoding='utf-8'))
ihs_item = json.load(open(b.doc_paths['ihs_app_item'], encoding='utf-8'))
ITU_CLASS = {'I': 'IHS', 'T': 'Tribal', 'U': 'Urban', 'N': 'Non-IHS'}
GOV_CLASS = {'IHS': 'IHS', 'Title 5 Tribal 638': 'Tribal', 'Title 1 Tribal': 'Tribal', 'Self-Governance': 'Tribal', 'Urban': 'Urban', 'Non-IHS': 'Non-IHS'}
for r_ in ihs_rows:
    if r_['ITU_CODE'] not in ITU_CLASS or r_['LOCATION_TYPE'] not in GOV_CLASS:
        raise bc.BuildError(f"IHS layer: an operator code the builder does not know: {r_['ITU_CODE']!r} / {r_['LOCATION_TYPE']!r}")
op3 = lambda r_: (ITU_CLASS[r_['ITU_CODE']], (r_['OPERATED_BY'] or '').strip() or None, GOV_CLASS[r_['LOCATION_TYPE']])
op_agreed = lambda r_: op3(r_)[0] if len(set(op3(r_))) == 1 else None


def ihs_shape(sel):
    ag = [op_agreed(r_) for r_ in sel]
    return {'rows': len(sel), 'ids': len({r_['ASUFAC'] for r_ in sel}), 'itu': {c: sum(1 for r_ in sel if r_['ITU_CODE'] == c) for c in 'ITUN'},
            'agree': {c: ag.count(c) for c in ('IHS', 'Tribal', 'Urban')}, 'disagree': ag.count(None), 'any_tribal': sum(1 for r_ in sel if 'Tribal' in op3(r_)),
            'hosp': {c: sum(1 for r_ in sel if r_['ITU_CODE'] == c and r_['FHC_Facility_Type'] == 'Hospital') for c in 'ITUN'}}


ihs_state = lambda code: [r_ for r_ in ihs_rows if (r_['STATE'] or '').strip() == code]
IHS_ALL, IHS_WA = ihs_shape(ihs_rows), ihs_shape(ihs_state(STATE))
IHS_EDIT = datetime.datetime.fromtimestamp(ihs_info['editingInfo']['dataLastEditDate'] / 1000, datetime.timezone.utc).strftime('%Y-%m-%d')
if ihs_info.get('viewDefinitionQuery') != "STATUS = 'Active'" or json.load(open(b.doc_paths['ihs_layer_count']))['count'] != len(ihs_rows):
    raise bc.BuildError('IHS layer: the filter or the count endpoint does not match the rows held')
# provenance chain, read from the saved files: page -> app -> web map -> layer, all in one ArcGIS organization
_page = open(b.doc_paths['ihs_page'], encoding='utf-8').read()
_app = re.search(r'experience\.arcgis\.com/experience/([0-9a-f]{32})', _page).group(1)
_webmap = '8424d1b6e66645cf9ac6ec0e8679aed4'
CHAIN = {'page_embeds_app': _app == ihs_item['id'], 'app_names_web_map': _webmap in open(b.doc_paths['ihs_app_config'], encoding='utf-8').read(),
         'web_map_names_layer': f"services2.arcgis.com/{ihs_item['orgId']}/arcgis/rest/services/ITU_Health_Facilities_View/FeatureServer" in open(b.doc_paths['ihs_webmap'], encoding='utf-8').read(),
         'owner': ihs_item['owner'], 'org': ihs_item['orgId'], 'access': ihs_item['access']}
if not (CHAIN['page_embeds_app'] and CHAIN['app_names_web_map'] and CHAIN['web_map_names_layer'] and CHAIN['access'] == 'public'):
    raise bc.BuildError('IHS layer: the chain from the ihs.gov page to the layer does not hold in the saved files')
_receipt = [r_ for r_ in csv.reader(open(b.doc_paths['ihs_receipt'], encoding='utf-8-sig', newline=''), delimiter='\t')][1:]
RECEIPT_N = len([r_ for r_ in _receipt if r_])
for r_ in _receipt:
    for k_, p_ in b.doc_paths.items():
        if r_ and os.path.basename(p_) == r_[0] and k_.startswith('ihs_') and b.doc_by_key[k_] != r_[8].lower():
            raise bc.BuildError('IHS receipt: the hash of ' + r_[0] + ' does not match the pinned file')
IHS_PRINTED = [('ASUFAC', 'ASUFAC'), ('FACILITY_NAME', 'Facility Name'), ('FACILITY_ALIAS', 'Facility Alias'), ('FHC_Facility_Type', 'Facility Type'), ('SERVICE_TYPE', 'Service Type'),
               ('PHYSICAL_STREET', 'Street'), ('CITY', 'City'), ('ZIP', 'ZIP'), ('COUNTY', 'County'), ('SERVICE_UNIT', 'Service Unit'), ('TRIBAL_ENTITY', 'Tribal Entity'),
               ('ITU_CODE', 'ITU Code'), ('OPERATED_BY', 'Operated By'), ('LOCATION_TYPE', 'Governance Type'), ('PHONE', 'Phone'), ('FAX', 'Fax'), ('HOURS', 'Hours'),
               ('POC_NAME', 'Contact Name'), ('POC_EMAIL', 'Contact E-mail Field'), ('WEBSITE_URL', 'Website')]


def as_printed(v_):
    """A value as IHS prints it: spelling and wording untouched; only outer spaces and line breaks inside the value are removed."""
    out_ = '' if v_ is None else ' '.join(str(v_).split())
    if '|' in out_:
        raise bc.BuildError('IHS layer: a printed value holds a table bar: ' + out_)
    return out_


IREC, IHS_LISTED = {}, []   # IREC: row number (OBJECTID_1) -> record id
_wa_rows = sorted(ihs_state(STATE), key=lambda x: (x['ASUFAC'], x['OBJECTID_1']))
_names_by_id = {}
for r_ in _wa_rows:
    _names_by_id.setdefault(r_['ASUFAC'], []).append(as_printed(r_['FACILITY_NAME']))
for r_ in _wa_rows:
    if r_['STATUS'] != 'Active' or r_['OBJECTID_1'] in IREC:
        raise bc.BuildError(f"IHS layer: a row that is not active, or a row number that repeats: {r_['OBJECTID_1']}")
    row_ = {lbl_: as_printed(r_[f_]) for f_, lbl_ in IHS_PRINTED}
    row_['Row Number (OBJECTID_1)'] = str(r_['OBJECTID_1'])
    row_['Run By'] = op_agreed(r_) or 'fields disagree'
    # the entity is the official ID (ASUFAC); rows that share an ID share the entity, named by every row name IHS prints under it
    IREC[r_['OBJECTID_1']] = b.record('ihs_facility_layer_state_listed', f'IHS facility layer, data last edited {IHS_EDIT}', 'asufac:' + r_['ASUFAC'], 'asufac',
                                      ' / '.join(_names_by_id[r_['ASUFAC']]), row_, 'ihs_layer')
    spine_row(IREC[r_['OBJECTID_1']])
    IHS_LISTED.append(row_)
if len(IREC) != IHS_WA['rows'] or len({x_['ASUFAC'] for x_ in IHS_LISTED}) != IHS_WA['ids']:
    raise bc.BuildError('IHS layer: the rows carried are not the rows counted')
IHS_RUN = {c_: sum(1 for x_ in IHS_LISTED if x_['Run By'] == c_) for c_ in ('IHS', 'Tribal', 'Urban', 'fields disagree')}
IHS_DISAGREE = [x_ for x_ in IHS_LISTED if x_['Run By'] == 'fields disagree']
IHS_URBAN_ORGS = sorted({x_['Tribal Entity'] for x_ in IHS_LISTED if x_['Run By'] == 'Urban'})
_cn = [x_['Contact Name'] for x_ in IHS_LISTED if x_['Contact Name']]
_ce = [x_['Contact E-mail Field'] for x_ in IHS_LISTED if x_['Contact E-mail Field']]
IHS_CONTACT = {'names': len(_cn), 'distinct_names': len(set(_cn)), 'email_field': len(_ce), 'email_field_not_an_address': sum(1 for e_ in _ce if '@' not in e_)}
IHS_ROWS_FINGERPRINT = bc.sha_s(json.dumps([dict({f_: x_[lbl_] for f_, lbl_ in IHS_PRINTED}, OBJECTID_1=int(x_['Row Number (OBJECTID_1)'])) for x_ in IHS_LISTED],
                                           sort_keys=True, ensure_ascii=False, separators=(',', ':')))
ROWKEY = lambda x_: int(x_['Row Number (OBJECTID_1)'])
AREC = {}
for scope_, sh_ in (('national', IHS_ALL), (STATE, IHS_WA)):
    AREC[scope_] = b.record('ihs_facility_layer_operator_fields', f'IHS facility layer, data last edited {IHS_EDIT}', 'ihs-layer:' + scope_, 'ihs_layer_scope', 'IHS facility layer, ' + scope_,
                            {'Scope': scope_, 'Rows': str(sh_['rows']), 'All Three Fields Say IHS': str(sh_['agree']['IHS']), 'All Three Fields Say Tribal': str(sh_['agree']['Tribal']),
                             'All Three Fields Say Urban': str(sh_['agree']['Urban']), 'Fields Disagree': str(sh_['disagree']), 'Any Field Says Tribal': str(sh_['any_tribal'])}, 'ihs_layer')
    spine_row(AREC[scope_])
# the 2023 Excel file: counts only
try:
    import openpyxl
except ImportError:
    raise bc.BuildError('the 2023 IHS Excel file needs openpyxl to be read')
_ws = openpyxl.load_workbook(b.doc_paths['ihs_2023'], read_only=True, data_only=True).worksheets[0]
_x = list(_ws.iter_rows(values_only=True))
_h = [str(c).strip() if c is not None else '' for c in _x[2]]
X23 = [dict(zip(_h, r_)) for r_ in _x[3:] if r_[0] is not None]
x23_wa = [x_ for x_ in X23 if str(x_['STATE']).strip() == STATE]
x23_hosp = lambda x_: 'hospital' in str(x_['FACILITY TYPE']).lower()
IHS23 = {'title': str(next(c for c in _x[0] if c is not None)).strip(), 'itu': {c: sum(1 for x_ in X23 if x_['ITU CODE'] == c) for c in 'ITU'},
         'status': {c: sum(1 for x_ in X23 if str(x_['STATUS']).strip() == c) for c in 'AI'},
         'sheet': _ws.title, 'rows': len(X23), 'ids': len({x_['ASUFAC'] for x_ in X23}), 'wa': len(x23_wa), 'wa_itu': {c: sum(1 for x_ in x23_wa if x_['ITU CODE'] == c) for c in 'ITU'},
         'wa_hosp': sum(1 for x_ in x23_wa if x23_hosp(x_)), 'hosp': {c: sum(1 for x_ in X23 if x_['ITU CODE'] == c and x23_hosp(x_)) for c in 'ITU'}}
# the HCA map labels beside IHS's list, by place name only (admin; not a join)
HCA_PLACE = {'Colville Service Unit-Omak': 'Omak', 'Colville Service Unit-Nespelem': 'Nespelem', 'Wellpinit Service Unit': 'Wellpinit', 'Yakama Service Unit': 'Yakama'}
# every Washington row that carries the label's place name in its facility name, or as its city (rows, in ASUFAC and row order)
HCA_BESIDE_ROWS = {lab: [x_ for x_ in IHS_LISTED if pl in x_['Facility Name'] or pl == x_['City']] for lab, pl in HCA_PLACE.items()}
HCA_BESIDE = {lab: [{'asufac': x_['ASUFAC'], 'row': ROWKEY(x_), 'run_by': x_['Run By']} for x_ in v_] for lab, v_ in HCA_BESIDE_ROWS.items()}
HCA_BESIDE_IHS = sorted(lab for lab, v_ in HCA_BESIDE_ROWS.items() if v_ and all(x_['Run By'] == 'IHS' for x_ in v_))
HCA_BESIDE_TRIBAL = sorted(lab for lab, v_ in HCA_BESIDE_ROWS.items() if v_ and all(x_['Run By'] == 'Tribal' for x_ in v_))

frj = json.load(open(b.doc_paths['fr_agents_meta'], encoding='utf-8'))
img = subprocess.run(['pdfimages', '-list', b.doc_paths['fr_agents']], check=True, capture_output=True, text=True).stdout
FR_IMG_PAGES = len({int(l.split()[0]) for l in img.splitlines()[2:] if l.strip()})
FR_PAGES = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', b.doc_paths['fr_agents']], check=True, capture_output=True, text=True).stdout).group(1))
FR_CITE = f"{frj['citation']} ({frj['publication_date']}, pp. {frj['start_page']}-{frj['end_page']})"
FR25_IS_TEXT = 'Designated Tribal Agents for Service' in bc.markup_text(b.doc_paths['fr_agents_2025']) and '[Pages 30950-30975]' in open(b.doc_paths['fr_agents_2025'], encoding='utf-8', errors='replace').read()
fr_tribes_head = bc.norm(pdftext(b.doc_paths['fr_tribes'])[:4000])
FR_TRIBES_CITE = '91 FR 4102' if re.search(r'4102\s+Federal Register\s*/\s*Vol\. 91', fr_tribes_head) or re.search(r'Federal Register\s*/\s*Vol\. 91, No\. \d+\s*/[^/]+/\s*Notices\s+4102', fr_tribes_head) else None
GUIDE_REVISED = '2025-03-12' if 'Revised Date: March 12, 2025' in GD_RAW else None

# totals ---------------------------------------------------------------------------
MISMATCH = []
for n, q in sorted(QS.items()):
    if q['statewide']:
        rs = [sum(c[0] for c in q['regions'] if c), sum(c[1] for c in q['regions'] if c)]
        if rs != q['statewide']:
            MISMATCH.append({'q': n, 'printed': q['statewide'], 'regions': rs, 'pct': q['pct'],
                             'pct_follows_regions': q['pct'] == f'{round(100 * rs[0] / rs[1])}%',
                             'pct_follows_printed': q['pct'] == f"{round(100 * q['statewide'][0] / q['statewide'][1])}%"})
SINGLE_LIST = sorted([f'Q{n} R{k}' for n, k in SINGLE] + [f'Q{n} statewide' for n in SINGLE_SW])
gaps_y = [y2 - y1 for y1, y2 in zip(YEARS, YEARS[1:])]
T = {}
def total(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys); T[tid] = value
total('T01', 'Cases DCYF reviewed in 2025', [SAMPLE['Statewide'][2], SAMPLE['Statewide'][0], SAMPLE['Statewide'][1]], 'cases / CPS and CPS/FAR / CFWS', "the report's sample table, statewide row", ['statewide'])
total('T01W', 'What the review covered', [WINDOW['practice_from'], WINDOW['reviewed'], WINDOW['report_original_date']], 'practice from / cases reviewed / report original date', "the report's own words and its page footer", ['statewide'])
total('T01R', 'Cases reviewed by region', [SAMPLE[f'Region {k}'][2] for k in range(1, 7)], 'cases, Region 1 to Region 6', "the report's sample table; the six regions add up to the statewide row", ['statewide'])
total('T01T', "Rows in the report's table of children by tribe", [len(T1), sum(1 for c in T1 if 1 <= c <= 3)], 'rows / rows holding 1 to 3 children', 'row counts only; no figure from that table is carried anywhere in this bundle', ['statewide'])
total('T02', 'Review questions', [len(QS), sum(1 for q in QS.values() if q['statewide']), len(SINGLE_LIST), len(MISMATCH)], 'questions / with a statewide figure / single-case cells / questions whose regions do not add up to the statewide cell', "the report's question tables", ['statewide'])
total('T03', 'Questions by the authority DCYF cites', [len(LAWQ), 28 - len(LAWQ)], 'a statute cited / DCYF policy only', "citations printed under each question in the reviewer's guide", ['guide'])
total('T04', 'Years DCYF names a statewide ICW case review', YEARS, 'review years', "the report's history sentence, plus 2025", ['statewide'])
total('T04G', 'Longest gap between named reviews', [max(gaps_y), YEARS[gaps_y.index(max(gaps_y))], YEARS[gaps_y.index(max(gaps_y)) + 1]], 'years / from / to', 'difference between consecutive review years', ['statewide'])
total('T05', 'Hospitals CMS lists under tribal ownership or control', [len(hgi), len(HREC), len(PREC), WA_HGI_TRIBAL, WA_HGI_FED, WA_POS],
      'rows in Hospital General Information / tribal there / active tribal-control hospitals in Provider of Services / Washington tribal (HGI) / Washington federal (HGI) / Washington federal or tribal control, active (POS)',
      "HGI 'Hospital Ownership' = Tribal; POS GNRL_CNTL_TYPE_CD 10 with PGM_TRMNTN_CD 00; Washington rows counted the same way", ['hgi', 'pos'])
total('T06', 'BIA office that must get a copy of ICWA notices in Washington cases', 'Portland Regional Director, Bureau of Indian Affairs, 911 NE 11th Avenue, Portland, Oregon 97232', 'office and address', '25 CFR 23.11(b)(11), quoted in full in the law rows', ['cfr'])
total('T07', "Sites on HCA's map by operator type, read from its colours", [HCA_N['IHS-operated'], HCA_N['urban Indian health program'], HCA_N['no clinic, Purchased and Referred Care only']],
      'IHS-operated / urban Indian health programs / tribes with no clinic (Purchased and Referred Care only)', 'visual read against the legend (admin: one source, read by eye); the labels the map colours as tribe-operated clinics were not read', ['hca'])
total('T08', 'ICWA contact points Lighthouse serves', [LH['narrow']['icwa_contact_points'], LH['wide']['icwa_contact_points'], max(r['in_wa_or_id'] for r in lh['rules']), max(r['mention_portland'] for r in lh['rules'])],
      'narrow rule / wide rule / in Washington, Oregon or Idaho under any rule / naming Portland under any rule', 'read-only snapshot with its SQL', ['lighthouse'])
total('T09', "Pages of the 2026 designated-agent list", [FR_PAGES, FR_IMG_PAGES], 'PDF pages / pages that are images', 'pdfinfo page count; pages with an image in pdfimages -list', ['fr_agents'])
total('T09C', 'Federal Register lists this lane uses', [FR_CITE, '90 FR 30950 is text' if FR25_IS_TEXT else '90 FR 30950 text not confirmed', FR_TRIBES_CITE or 'citation not confirmed'],
      "2026 designated-agent list / 2025 designated-agent list / 2026 list of recognized tribes", "the Federal Register API record; the 2025 page's own header; the 2026 notice's page header", ['fr_agents_meta', 'fr_agents_2025', 'fr_tribes'])
total('T11', "The phrase '24 hours' in the law texts (the 24-hour tribal contact is DCYF policy)", ['absent' if not HAS_24H['rcw'] else 'present', 'absent' if not HAS_24H['cfr'] else 'present'], 'chapter 13.38 RCW / 25 CFR part 23', "search for '24 hours', 'twenty-four hours' or '24-hour'", ['rcw', 'cfr'])
total('T12', "Times the reviewer's guide cites 'RCW 13.39.130'", [N_1339, 'chapter 13.39 is listed in Title 13' if '13.39' in T13_CHAPTERS else 'no chapter 13.39 is listed in Title 13', GUIDE_REVISED or 'revision date not found'], 'times / chapter check / guide revised', 'count in the guide text; chapter list read from the Legislature', ['guide', 'title13'])
total('T14', "Rows in IHS's facility list (active rows, every state)", [IHS_ALL['rows'], IHS_ALL['ids'], IHS_ALL['itu']['I'], IHS_ALL['itu']['T'], IHS_ALL['itu']['U'], IHS_ALL['itu']['N']],
      'rows / distinct facility IDs (ASUFAC) / ITU code I (IHS) / T (tribal) / U (urban) / N (non-IHS)', f"the layer's own filter is STATUS = 'Active'; data last edited {IHS_EDIT}; the count endpoint agrees", ['ihs_layer', 'ihs_layer_info', 'ihs_layer_count'])
total('T14A', "IHS's three operator fields, every state", [IHS_ALL['agree']['IHS'], IHS_ALL['agree']['Tribal'], IHS_ALL['agree']['Urban'], IHS_ALL['disagree'], IHS_ALL['any_tribal']],
      'rows where all three say IHS / all say tribal / all say urban / rows where they disagree / rows any field marks tribal', 'ITU_CODE, OPERATED_BY and LOCATION_TYPE (which IHS labels GOVERNANCE TYPE) set side by side', ['ihs_layer'])
total('T14H', "Hospitals in IHS's facility list, every state", [IHS_ALL['hosp']['I'], IHS_ALL['hosp']['T'], IHS_ALL['hosp']['N']], 'ITU code I / T / N', "rows whose facility type is 'Hospital'", ['ihs_layer'])
total('T14C', "IHS's facility list: states and territories with a row, and rows that hold a contact name",
      [len({r_['STATE'] for r_ in ihs_rows}), sum(1 for r_ in ihs_rows if r_.get('POC_NAME'))], 'states and territories / rows with a contact name',
      'a count of rows for every state; a contact is carried and printed for the Washington rows only', ['ihs_layer'])
total('T15', f"Washington rows in IHS's facility list", [IHS_WA['rows'], IHS_WA['ids'], IHS_WA['itu']['I'], IHS_WA['itu']['T'], IHS_WA['itu']['U'], sum(IHS_WA['hosp'].values())],
      'rows / distinct facility IDs (ASUFAC) / ITU code I / T / U / hospitals', 'rows whose STATE is WA; a row is a site or service line, so rows outnumber facility IDs', ['ihs_layer'])
total('T15A', "IHS's three operator fields, Washington", [IHS_WA['agree']['IHS'], IHS_WA['agree']['Tribal'], IHS_WA['agree']['Urban'], IHS_WA['disagree'], IHS_WA['any_tribal'], len(IHS_LISTED)],
      'all three say IHS / all say tribal / all say urban / fields disagree / any field marks tribal / rows listed in this bundle',
      "every active Washington row is listed as IHS prints it; 'run by' is what all three fields say", ['ihs_layer'])
total('T15C', "Contacts IHS prints on the Washington rows", [IHS_CONTACT['names'], IHS_CONTACT['distinct_names'], IHS_CONTACT['email_field'], IHS_CONTACT['email_field_not_an_address']],
      'rows with a contact name / distinct contact names / rows with a value in the e-mail field / of those, values that are not an e-mail address',
      'printed as IHS prints them; a name field may hold a desk or a team, and an e-mail field may hold a phone number', ['ihs_layer'])
total('T15U', "Urban Indian organizations among the Washington rows", [IHS_RUN['Urban'], len(IHS_URBAN_ORGS), '; '.join(IHS_URBAN_ORGS)],
      'rows all three fields mark urban / distinct organizations / the organizations as IHS prints them', "the TRIBAL_ENTITY field of the rows all three fields mark urban", ['ihs_layer'])
total('T15R', "Fingerprint of the Washington rows as printed", [len(IHS_LISTED), len(IHS_PRINTED), IHS_ROWS_FINGERPRINT],
      'rows / printed fields per row / sha256', 'the rows in facility ID and row order, the printed fields plus the row number, as compact sorted-key JSON in UTF-8; the answer key holds the same fingerprint', ['ihs_layer'])
total('T15N', "Oregon and Idaho rows in IHS's facility list", [len(ihs_state('OR')), len(ihs_state('ID'))], 'Oregon rows / Idaho rows', 'the other two states of the Portland Area', ['ihs_layer'])
total('T15P', "IHS Area of the Washington rows", sorted({r_['IHS_AREA'] for r_ in ihs_state(STATE)}), 'IHS Area', "the list's own IHS_AREA field", ['ihs_layer'])
total('T16N', "IHS's 2023 Excel list, every state", [IHS23['itu']['I'], IHS23['itu']['T'], IHS23['itu']['U'], IHS23['status']['A'], IHS23['status']['I'], IHS23['hosp']['I'], IHS23['hosp']['T'], IHS23['title']],
      'ITU code I / T / U / status A / status I / hospitals with ITU code I / hospitals with ITU code T / the title cell of the sheet', "counts of the sheet's own columns", ['ihs_2023'])
total('T16', "IHS's 2023 Excel list", [IHS23['rows'], IHS23['ids'], IHS23['wa'], IHS23['wa_itu']['I'], IHS23['wa_itu']['T'], IHS23['wa_itu']['U'], IHS23['wa_hosp']],
      'rows / distinct facility IDs / Washington rows / Washington ITU code I / T / U / Washington hospitals',
      f"sheet '{IHS23['sheet']}', released June 2023; a different file with its own row rules, printed beside the live list and not as a change over time", ['ihs_2023'])
total('T17', "Where IHS's facility list comes from", [ihs_item['id'], CHAIN['owner'], CHAIN['org'], 'the page embeds the app, the app names the web map, the web map names the layer' if all((CHAIN['page_embeds_app'], CHAIN['app_names_web_map'], CHAIN['web_map_names_layer'])) else 'chain broken', RECEIPT_N],
      'ArcGIS app embedded by the ihs.gov page / its owner / its organization / the chain / files on the download receipt',
      "read from the saved page, app, web map and layer files; fetched on Alexander's computer because the cloud proxy rejects www.ihs.gov's certificate chain", ['ihs_page', 'ihs_app_item', 'ihs_app_config', 'ihs_webmap', 'ihs_receipt'])
apx_bad = [x['q'] for x in APX_CHECK if not x['agrees_with_summary']]
apx_self = [x['q'] for x in APX_CHECK if not x['appendix_self_consistent']]
total('T13', "Appendix B set beside the summary tables (questions 1 to 9)", [len(APX_CHECK), apx_bad, apx_self], 'questions checked / questions where CPS + CFWS differs from the summary cell / questions where an Appendix B statewide cell differs from its own regions',
      "builder's own check, not in key v0.1: Appendix B statewide CPS + CFWS against the summary statewide cell, and each Appendix B statewide cell against its six regions", ['statewide'])

# findings -------------------------------------------------------------------------
FID = {}
X = lambda n: QS[n]['statewide']
xy = lambda n: f'{X(n)[0]} of {X(n)[1]}'
RATING_NOTE = "'Fully Achieved' is DCYF's own mark on its own case file; it is not a court ruling that the law was broken in any case"
WHO_NOTE = 'which cases, children, families and tribes: the report names none, and none is named here'
CH = ['child_welfare', 'tribal']
FID['F01'] = b.finding('tribal.icwa_notice_to_tribe', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(21)} cases for giving the child's tribe ICWA notice before the dependency fact-finding, guardianship or termination hearing (Question 21), "
    f"in {xy(19)} for sending the ICWA notice referral within 4 calendar days (Question 19) and in {xy(20)} for sending it within 14 days of a guardianship or termination referral (Question 20), "
    f"each measured against RCW 13.38.070; and in {xy(22)} for telling the tribe of every review hearing (Question 22), which DCYF measures against its own policy.",
    [b.law_qid('RCW 13.38.070(1)'), b.law_qid('RCW 13.38.070(1), ten days'), b.law_qid('25 U.S.C. 1912(a)'), b.law_qid('25 CFR 23.11(a)')],
    [QREC[n] for n in (19, 20, 21, 22)], 4, 'review questions (3 measured against RCW 13.38.070, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, f'Question 20 rests on {X(20)[1]} cases in one region', 'whether notice reached a tribe by certified mail, and when, is in case files and court records, which are not public'])
FID['F02'] = b.finding('tribal.icwa_qualified_expert_witness', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(23)} cases for telling the tribe of the need for a qualified expert witness before the 30-day shelter care hearing (Question 23) "
    f"and in {xy(24)} for having one appointed for that hearing (Question 24), each measured against 'RCW 13.39.130' as printed in DCYF's guide (Title 13 RCW has no chapter 13.39; the qualified expert witness section is RCW 13.38.130); "
    f"and in {xy(25)} for telling the tribe at least 20 days before a guardianship or termination hearing (Question 25), which DCYF measures against its own policy.",
    [b.law_qid('RCW 13.38.130(2)'), b.law_qid('RCW 13.38.130(4)(a)'), b.law_qid('25 U.S.C. 1912(e)'), b.law_qid('25 CFR 23.122(a)')],
    [QREC[n] for n in (23, 24, 25)], 3, 'review questions (2 measured against the statute, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, "25 U.S.C. 1912(e) and 25 CFR 23.122 are this bundle's own references for a reader to check against; DCYF's guide cites only the RCW",
     'whether a court heard a qualified expert witness in any case is in court records, which are not public'])
FID['F02A'] = b.finding('tribal.icwa_qualified_expert_witness_single_case', '1', 'found', ['documented_contradiction'], CH,
    f"For having a qualified expert witness appointed for the guardianship or termination hearing (Question 26), DCYF's 2025 review marked 'Fully Achieved' in {xy(26)} case.",
    [b.law_qid('RCW 13.38.130(2)')], [QREC[26]], 1, 'review question',
    [RATING_NOTE, 'the figure rests on a single case, so it is held from the public edition'], extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
FID['F03'] = b.finding('tribal.icwa_placement_preferences', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(28)} cases for following Washington's ICWA placement preferences where the tribe was not involved (Question 28, measured against RCW 13.38.180) "
    f"and in {xy(27)} for following the tribe's own placement preference (Question 27, for which DCYF's guide cites only its policy).",
    [b.law_qid('RCW 13.38.180(2)'), b.law_qid('RCW 13.38.180(4)'), b.law_qid('25 U.S.C. 1915(c)')],
    [QREC[27], QREC[28]], 2, 'review questions (1 measured against RCW 13.38.180, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, "RCW 13.38.180(4) and 25 U.S.C. 1915(c) are this bundle's own references for Question 27; DCYF's guide cites only its policy there",
     'where any child was placed, and whether a court found good cause to depart from the preferences, is not public'])
FID['F04'] = b.finding('tribal.icwa_state_monitoring_record', '1', 'found', ['documented_anomaly'], CH,
    f"DCYF names {len(YEARS)} statewide ICW case reviews ({', '.join(map(str, YEARS))}); the longest gap is the {max(gaps_y)} years from {YEARS[gaps_y.index(max(gaps_y))]} to {YEARS[gaps_y.index(max(gaps_y)) + 1]}, "
    "and DCYF states that the 2025 results are not comparable to those of prior reviews.",
    [b.law_qid('RCW 13.38.190(1)')], [YREC[y] for y in YEARS], len(YEARS), 'review years',
    ['RCW 13.38.190 sets the duty to establish review standards and monitor compliance; it sets no review frequency, so the gap is a fact about the record, not a missed deadline',
     'the reports of the earlier reviews are not held in this bundle', 'what DCYF did to monitor compliance between reviews is not in these files'])
mm_q = [x['q'] for x in MISMATCH]
FID['F04B'] = b.finding('tribal.icwa_review_table_mismatch', '1', 'found', ['documented_anomaly'], CH,
    'In ' + bc.fmtv(len(MISMATCH)) + " questions of DCYF's 2025 report the six regional cells do not add up to the statewide cell DCYF prints: " +
    '; '.join(f"Question {x['q']} prints {x['printed'][0]} of {x['printed'][1]} statewide while its regions add to {x['regions'][0]} of {x['regions'][1]} (printed percentage {x['pct']})" for x in MISMATCH) + '.',
    [], [QREC[n] for n in mm_q] + [RREC[(n, k)] for n in mm_q for k in range(1, 7)], len(MISMATCH), 'review questions',
    ["which figure DCYF meant is not stated in the report; this bundle prints DCYF's numbers as printed and corrects none", 'the regional reports are narrative and are not parsed in this version'])
FID['F05'] = b.finding('tribal.lighthouse_icwa_routing_for_state', '1', 'found', ['accountability_gap'], ['tribal', 'platform'],
    f"Luminari's own Lighthouse directory serves {LH['narrow']['icwa_contact_points']} ICWA contact points under a narrow matching rule and {LH['wide']['icwa_contact_points']} under a wide one; under both, "
    f"{max(r['in_wa_or_id'] for r in lh['rules'])} are located in Washington, Oregon or Idaho and {max(r['mention_portland'] for r in lh['rules'])} name the Portland office that 25 CFR 23.11(b)(11) names for those states.",
    [b.law_qid('25 CFR 23.11(b)(11)'), b.law_qid('25 CFR 23.11(a)')], list(LREC.values()), len(LREC), 'matching rules',
    ["this is a finding about Luminari's own directory, not about any agency; adding the Portland copy office to the live directory is new content and is Alexander's call",
     'the totals depend on the matching rule; the zero for Washington, Oregon and Idaho does not', 'the snapshot is one read on one day'],
    extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
all_ccn = sorted(set(HREC) | set(PREC))
FID['F06'] = b.finding('tribal.state_has_no_cms_tribal_or_ihs_hospital', '1', 'found', ['documented_anomaly'], ['tribal_health', 'hospitals'],
    f"CMS lists {len(all_ccn)} hospitals under tribal ownership or control nationwide ({len(HREC)} in Hospital General Information, {len(PREC)} active in the Provider of Services file) and none is in Washington; "
    f"Hospital General Information also lists {WA_HGI_FED} federally owned hospitals in Washington.",
    [], list(HREC.values()) + list(PREC.values()), len(all_ccn), 'hospitals (CCN), none in Washington',
    ["Washington's IHS, tribal and urban Indian health sites are clinics, which have no CMS Certification Number, so a CCN join covers none of them",
     f"{len(HREC)} against {len(PREC)} is a seam between two CMS files ({', '.join('CCN ' + c for c in POS_ONLY)} is in Provider of Services only), not a count error",
     f"IHS's own facility list, read separately, also shows no hospital in Washington ({sum(IHS_WA['hosp'].values())} of {IHS_WA['rows']} rows; {IHS23['wa_hosp']} of {IHS23['wa']} in the 2023 file)"])
FID['F06A'] = b.finding('tribal.hca_map_operator_types_visual_read', '1', 'candidate', ['documented_anomaly'], ['tribal_health'],
    f"HCA's map (82-329, 9/25) colours {HCA_N['IHS-operated']} sites as IHS-operated, {HCA_N['urban Indian health program']} as urban Indian health programs and {HCA_N['no clinic, Purchased and Referred Care only']} tribes as having no clinic (Purchased and Referred Care only) "
    "(candidate: the operator type is a colour read by eye from one map, with no official ID).",
    [], list(MREC.values()), len(MREC), 'map labels',
    ['the operator type is read by eye from the map colours',
     f"beside IHS's list, by place name only (not a join by official ID): of the {HCA_N['IHS-operated']} labels read as IHS-operated, {len(HCA_BESIDE_IHS)} stand beside Washington rows that all three operator fields mark IHS and {len(HCA_BESIDE_TRIBAL)} beside rows that all three mark tribal; nothing is concluded about who runs any site",
     "the labels the map colours as tribe-operated clinics were not read in this version"],
    extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
FID['F08'] = b.finding('tribal.ihs_list_state_sites', '1', 'found', ['documented_anomaly'], ['tribal_health'],
    f"IHS's own facility list has {IHS_WA['rows']} active Washington rows ({IHS_WA['ids']} distinct facility IDs) and no hospital among them. "
    f"By IHS's three operator fields, {IHS_RUN['Tribal']} rows are run by a tribe, {IHS_RUN['IHS']} by IHS and {IHS_RUN['Urban']} by an urban Indian organization; in {IHS_RUN['fields disagree']} rows the fields disagree. "
    f"Every row is listed here as IHS prints it.",
    [], list(IREC.values()), IHS_WA['ids'], f"facility IDs (ASUFAC), in {IHS_WA['rows']} rows",
    ["every active Washington row of IHS's list is listed, as IHS prints it, whoever runs the site (decided 2026-12-21 09:55 UTC)",
     f"{IHS_WA['rows']} rows are {IHS_WA['ids']} distinct facility IDs: a row is a site or service line, not always a separate facility",
     "'run by' is what all three of IHS's operator fields say; where they differ the row says so and prints all three",
     'the contact name, phone and e-mail are printed as IHS prints them, as contacts named in a government list',
     'the list is a directory: it is not a finding about any tribe, tribal program or clinic',
     'no public file links ASUFAC to a CCN or NPI, so no join to a CMS file is made',
     f"the list is a live view edited in place (last edit {IHS_EDIT}); the pinned copy is the reference"])
FID['F09'] = b.finding('tribal.ihs_list_operator_fields_disagree', '1', 'found', ['documented_anomaly'], ['tribal_health'],
    f"In IHS's facility list the three fields that say who runs a site (ITU code, operated by, governance type) disagree in {IHS_ALL['disagree']} of {IHS_ALL['rows']:,} rows nationwide and in {IHS_WA['disagree']} of {IHS_WA['rows']} Washington rows.",
    [], list(AREC.values()) + [IREC[ROWKEY(x_)] for x_ in IHS_DISAGREE], len(AREC) + len({x_['ASUFAC'] for x_ in IHS_DISAGREE}),
    f"items: {len(AREC)} scopes (every state, Washington) and the {len(IHS_DISAGREE)} Washington rows (facility IDs)",
    [f"the {len(IHS_DISAGREE)} Washington rows are shown with the three fields exactly as IHS prints them", 'shown as IHS prints it; nothing is corrected',
     "a fact about IHS's record, not a claim about who runs any site and not a finding about any tribe's program"])
F = lambda k: f'[F:{S(FID[k])}]'
R = lambda rid: f'[R:{S(rid)}]'

# gaps -------------------------------------------------------------------------------
G = {}
G['G02'] = b.gap('not_in_files', 'HRSA health center data for urban Indian health programs', 'it gives official IDs and reported figures for the urban programs', 'any record of the urban Indian health programs beyond their map labels', 'data.hrsa.gov (not pulled for this version)')
G['G03'] = b.gap('not_public', 'national ICWA case data (AFCARS)', 'it would let any state be compared on notice, expert witness and placement',
    'any state-by-state ICWA comparison; the new data elements start with children entering care on or after 2028-10-01 and the first files are due 2029-05-15 (89 FR 96569), and case-level data is licensed, not open', 'HHS Children\'s Bureau')
G['G04'] = b.gap('not_public', 'court records of dependency, guardianship and termination cases', 'they hold what notice was sent, who testified and what the court found', 'any case-level check of what the review marked; these records are never pulled by this lane', 'state courts; not public')
G['G05'] = b.gap('not_in_files', f"DCYF's reports of the {len(YEARS) - 1} earlier reviews ({', '.join(map(str, YEARS[:-1]))})", "they are the state's own earlier record of the same duties",
    'any reading of change over time; DCYF also states that the 2025 results are not comparable to earlier reviews', "DCYF (the 2019 link on DCYF's page points to a test host and returns not found); a records request can be drafted")
G['G06'] = b.gap('not_checkable', f"the 2026 list of each tribe's designated ICWA agent ({FR_CITE}): {FR_IMG_PAGES} of its {FR_PAGES} pages are images", 'it is where RCW 13.38.070 says notice must be addressed',
    "checking any tribe's notice address against the 2026 list by text; entries read by OCR would stay in the admin edition", 'the Federal Register PDF; the BIA also posts the list online')
G['G07'] = b.gap('held', "any finding about a tribal government's own program", "Alexander's decision of 2026-12-21 09:55 UTC: the clinic list is public, and a finding about a tribe's own program comes to him first",
    "any finding, in either edition, whose subject is a tribal government, a tribal program or a tribally run clinic; none is made in this version", "Alexander's word on each such finding", flag='tribal_program_findings_ask_first')
G['G08'] = b.gap('not_in_files', "a public crosswalk from the IHS facility ID (ASUFAC) to a CMS Certification Number (CCN) or an NPI", 'it is the only way to join an IHS, tribal or urban site to CMS or provider files by official ID',
    "any join of an IHS, tribal or urban site to CMS or NPPES files, and the exclusions check (the key's F07), which is not built", 'IHS or CMS; none is published')
G['G09'] = b.gap('not_in_files', "a dated release of IHS's live facility list", 'the live list is a view edited in place, and the last dated list is the 2023 Excel file',
    'any statement about when a row changed, or about who ran a site on an earlier date', 'IHS (not published)')
G['G10'] = b.gap('not_in_files', f"officers and board members of the {len(IHS_URBAN_ORGS)} urban Indian organizations ({' and '.join(IHS_URBAN_ORGS)})",
    'they are the people who answer for the organizations, and government filings name them',
    "naming who governs either organization; IHS's list carries no EIN, so a link from an IHS row to a filing rests on name and address (public only where both match, admin where the name alone matches)",
    "IRS Form 990 Part VII (the Atlas lane's pull, by EIN) and Washington Secretary of State filings; not pulled for this version")
G['G11'] = b.gap('not_in_files', "each tribe's designated ICWA agent, by name", 'RCW 13.38.070 says notice goes to the designated agent, and the Federal Register names each one',
    'printing any agent by name: the 2025 Federal Register list is text and is pinned, the 2026 list is page images, and neither is carried row by row in this version',
    'the Federal Register lists (90 FR 30950 for 2025; the 2026 list named in the gap above)')
Gt = lambda k: f'[G:{S(G[k])}]'

# reports ----------------------------------------------------------------------------
auth_lbl = lambda n: ('RCW ' + ', '.join(AUTH[n]['rcw']) + ' (as printed)') if AUTH[n]['law'] else 'DCYF policy only'
pct = lambda n: QS[n]['pct'] or ''
synopsis = [
    '# Washington: tribal health and ICWA duties, what public records show', '',
    f"Scope: what federal and Washington law require when a Native child is in a custody case (notice to the tribe, a qualified expert witness, placement preferences, the state's own monitoring), what Washington's child welfare agency (DCYF) found when it reviewed its own cases in 2025, what CMS records show about IHS and tribal hospitals, and what IHS's own facility list shows for Washington. {D('statewide')} {D('rcw')} {D('hgi')} {D('ihs_layer')}",
    f"Sources: DCYF's 2025 Indian Child Welfare case review and reviewer's guide, chapter 13.38 RCW, 25 U.S.C. chapter 21, 25 CFR part 23, the Federal Register lists, two CMS hospital files, HCA's tribal clinic map and IHS's facility list (the live list and its 2023 Excel file), each fingerprinted in report 01. {D('guide')} {D('cfr')} {D('usc')} {D('ihs_layer')} {D('ihs_2023')}",
    f"Method: public federal and state records only, never tribal-internal data; each DCYF measure is labeled law or DCYF policy; counts are printed as DCYF prints them; no child, parent or family is named; IHS's list is printed as IHS prints it, with the contact it gives for each row; no finding is made about any tribe's own program. {D('statewide')} {D('ihs_layer')}", '',
    '## At a glance', '',
    f"- DCYF reviewed {T['T01'][0]} randomly chosen cases ({T['T01'][1]} CPS and CPS/FAR, {T['T01'][2]} CFWS) for practice from July 1, 2024. {R(SREC['Statewide'])}",
    f"- Notice: the child's tribe was given ICWA notice before the fact-finding, guardianship or termination hearing in {xy(21)} cases. {F('F01')}",
    f"- Qualified expert witness: one was appointed for the 30-day shelter care hearing in {xy(24)} cases. {F('F02')}",
    f"- Placement: Washington's placement preferences were followed in {xy(28)} cases where the tribe was not involved, and the tribe's own preference in {xy(27)}. {F('F03')}",
    f"- Monitoring: DCYF names reviews in {', '.join(map(str, YEARS))}, and says the 2025 results are not comparable to earlier ones. {F('F04')}",
    f"- Washington has no IHS or tribal hospital certified by CMS; its IHS, tribal and urban Indian health sites are clinics. {F('F06')}",
    f"- IHS's own facility list has {IHS_WA['rows']} active Washington rows ({IHS_WA['ids']} facility IDs) and no hospital. All {len(IHS_LISTED)} are listed here as IHS prints them, with address, hours, phone and contact: {IHS_RUN['Tribal']} run by a tribe, {IHS_RUN['IHS']} by IHS, {IHS_RUN['Urban']} by an urban Indian organization, and {IHS_RUN['fields disagree']} where IHS's fields disagree. {F('F08')}", '',
    '## 1. What is law and what is DCYF policy', '',
    f"- DCYF's reviewer's guide cites a statute for {len(LAWQ)} of the 28 questions (Questions {', '.join(map(str, LAWQ))}) and only its own policies for the other {28 - len(LAWQ)}. {D('guide')}",
    f"- The 24-hour tribal contact measure (Questions 3 and 4: {xy(3)} and {xy(4)}) is DCYF policy; the phrase is in neither chapter 13.38 RCW nor 25 CFR part 23. {R(QREC[3])} {R(QREC[4])}",
    f"- The statute's notice rule is certified mail, return receipt requested, to the tribe's designated agent, and no hearing until at least ten days after the tribe receives it. {Q('RCW 13.38.070(1)')} {Q('RCW 13.38.070(1), ten days')}", '',
    "## 2. Where DCYF's own documents disagree with themselves", '',
    f"- In {len(MISMATCH)} questions ({', '.join('Question ' + str(x['q']) for x in MISMATCH)}) the regional figures do not add up to the statewide figure DCYF prints; the numbers are shown here as printed, not corrected. {F('F04B')}",
    f"- The guide cites 'RCW 13.39.130' {N_1339} times; Title 13 RCW has no chapter 13.39, and the qualified expert witness section is RCW 13.38.130. {D('guide')} {D('title13')}", '',
    "## 3. Where IHS's facility list disagrees with itself", '',
    f"- Three fields of the list say who runs a site. They disagree in {IHS_ALL['disagree']} of {IHS_ALL['rows']:,} rows nationwide and in {IHS_WA['disagree']} of {IHS_WA['rows']} Washington rows; the {len(IHS_DISAGREE)} Washington rows are shown as IHS prints them, and nothing is corrected. {F('F09')}", '',
    '## 4. Held for the admin edition', '',
    f"- One qualified expert witness figure rests on a single case. {F('F02A')}",
    f"- Luminari's own directory and the Portland BIA copy office for Washington cases. {F('F05')}",
    f"- The operator types on HCA's clinic map, read by eye, and those labels set beside IHS's list by place name only. {F('F06A')}", '',
    "## What public files can't show", '',
    f"- No public file links an IHS facility ID to a CMS Certification Number or an NPI, so no IHS, tribal or urban site is joined to a CMS or provider file. {Gt('G08')}",
    f"- IHS publishes no dated release of its live list, so nothing here says when a row changed; the live list and the 2023 file are two sets of counts. {Gt('G09')}",
    f"- Court records hold what notice was sent and what each court found; they are not public and are never pulled. {Gt('G04')}",
    f"- National ICWA case data starts with children entering care on or after October 1, 2028. {Gt('G03')}",
    f"- DCYF's earlier review reports are not held. {Gt('G05')}",
    f"- The 2026 list of tribes' designated agents is mostly page images. {Gt('G06')}",
    f"- No finding is made here about a tribal government's own program; any such finding goes to Alexander first. The clinic list itself is public. {Gt('G07')}",
    f"- The officers and board members of the {len(IHS_URBAN_ORGS)} urban Indian organizations are not pulled yet. {Gt('G10')}",
    f"- No tribe's designated ICWA agent is listed by name yet. {Gt('G11')}",
    f"- HRSA data on urban Indian health programs was not pulled. {Gt('G02')}", '',
    '## Changed since the last version', '',
    f"- Version 3 counted the {IHS_WA['any_tribal']} Washington rows that an operator field marks as tribal and listed none of them, and carried no contact. By Alexander's decisions of 2026-12-21 every row is now listed with its contact, as IHS prints it. {D('ihs_layer')} {F('F08')}",
    f"- The IHS facility list, missing from versions 1 and 2, was fetched on 2026-12-21 on Alexander's computer with certificate checking on; {RECEIPT_N} files, each with a receipt line. {D('ihs_receipt')}", '',
    '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Value | Unit | How counted | Source {D('statewide')} |", '|---|---|---|---|---|']
for t in b.totals:
    # a total drawn from admin-only records cites those records, so the public edition holds the row with them
    held_recs = ' '.join(R(x) for x in sorted({'T07': list(MREC.values()), 'T08': list(LREC.values())}.get(t['id'], [])))
    rec.append(f"| {t['what']} | {bc.fmtv(t['value']) if not (isinstance(t['value'], list) and any(isinstance(v, list) for v in t['value'])) else ' / '.join(', '.join(map(str, v)) or 'none' if isinstance(v, list) else str(v) for v in t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'])}{' ' + held_recs if held_recs else ''} |")
rec += ['', "## DCYF's 28 review questions, statewide", '',
        f"_'Fully achieved' is DCYF's mark on its own case file. The percentage is the one DCYF prints. 'Authority' is what DCYF's reviewer's guide cites under the question. {D('statewide')} {D('guide')}_", '',
        f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {D('statewide')} |", '|---|---|---|---|---|---|']
for n in sorted(QS):
    if n in SINGLE_SW:
        rec.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} (a single case) | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} {F('F02A')} |")
    else:
        rec.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} |")
rec += ['', '## The same questions by DCYF region', '',
        f"_Regions are DCYF's six administrative regions. A question's regional row is held from the public edition when one of its regions rests on a single case ({len(HELD_REGIONS)} questions), so that the single case cannot be worked out from the others. {D('statewide')}_", '',
        f"| Question | Region 1 | Region 2 | Region 3 | Region 4 | Region 5 | Region 6 | Records {D('statewide')} |", '|---|---|---|---|---|---|---|---|']
for n in sorted(QS):
    if QS[n]['statewide'] is None:
        continue
    cellsx = ' | '.join(cell_txt(c) if c else '--' for c in QS[n]['regions'])
    toks = ' '.join(R(RREC[(n, k)]) for k in range(1, 7) if (n, k) in SINGLE) or R(RREC[(n, 1)])
    rec.append(f"| {n} | {cellsx} | {toks} |")
rec += ['', '## The sample', '', f"| Area | CPS and CPS/FAR cases | CFWS cases | Cases reviewed | Record {D('statewide')} |", '|---|---|---|---|---|']
for area in ['Statewide'] + [f'Region {k}' for k in range(1, 7)]:
    rec.append(f"| {area} | {SAMPLE[area][0]} | {SAMPLE[area][1]} | {SAMPLE[area][2]} | {R(SREC[area])} |")
rec += ['', '## Appendix B beside the summary tables', '',
        f"_Builder's own check, not in key v0.1. DCYF's Appendix B splits Questions 1 to 9 by program type; its statewide CPS and CFWS cells are added here and set beside the summary cell. {D('statewide')}_", '',
        f"| Question | Appendix B: CPS | Appendix B: CFWS | CPS + CFWS | Summary table | Same | Appendix B statewide cells equal their own regions | Record {D('statewide')} |", '|---|---|---|---|---|---|---|---|']
for x in APX_CHECK:
    rec.append(f"| {x['q']} | {x['cps'][0]} of {x['cps'][1]} | {x['cfws'][0]} of {x['cfws'][1]} | {x['sum'][0]} of {x['sum'][1]} | {x['summary'][0]} of {x['summary'][1]} | {'yes' if x['agrees_with_summary'] else 'no'} | "
               f"{'yes' if x['appendix_self_consistent'] else 'no: CPS regions add to ' + str(x['cps_regions_sum'][0]) + ' of ' + str(x['cps_regions_sum'][1]) + ', CFWS regions to ' + str(x['cfws_regions_sum'][0]) + ' of ' + str(x['cfws_regions_sum'][1])} | {R(QREC[x['q']])} |")
rec += ['', '## Hospitals CMS lists under tribal ownership or control, by state', '',
        f"_Counts only. The hospitals are named in the bundle's records as CMS names them; none is in Washington. {D('hgi')} {D('pos')}_", '',
        f"| State | Hospital General Information | Provider of Services (active, control type 10) | Source {D('hgi')} {D('pos')} |", '|---|---|---|---|']
by_state = sorted({r['State'] for r in hgi_t} | {r['STATE_CD'] for r in pos_t})
for stt in by_state:
    rec.append(f"| {stt} | {sum(1 for r in hgi_t if r['State'] == stt)} | {sum(1 for r in pos_t if r['STATE_CD'] == stt)} | {D('hgi')} {D('pos')} |")
rec.append(f"| WA | {WA_HGI_TRIBAL} | {sum(1 for r in pos_t if r['STATE_CD'] == 'WA')} | {D('hgi')} {D('pos')} |")
rec += ['', "## IHS's facility list: Washington rows by who runs the site", '',
        f"_Three fields of IHS's list say who runs a site: the ITU code, 'operated by' and the governance type. A row is a site or service line, so the {IHS_WA['rows']} Washington rows are {IHS_WA['ids']} facility IDs. {D('ihs_layer')}_", '',
        f"| What the three fields say | Washington rows | Rows, every state | Listed in this bundle | Source {D('ihs_layer')} |", '|---|---|---|---|---|',
        f"| All three say IHS | {IHS_WA['agree']['IHS']} | {IHS_ALL['agree']['IHS']} | yes, Washington rows | {D('ihs_layer')} {F('F08')} |",
        f"| All three say urban | {IHS_WA['agree']['Urban']} | {IHS_ALL['agree']['Urban']} | yes, Washington rows | {D('ihs_layer')} {F('F08')} |",
        f"| All three say tribal | {IHS_WA['agree']['Tribal']} | {IHS_ALL['agree']['Tribal']} | yes, Washington rows | {D('ihs_layer')} {F('F08')} |",
        f"| The fields disagree | {IHS_WA['disagree']} | {IHS_ALL['disagree']} | yes, Washington rows | {D('ihs_layer')} {F('F09')} |",
        f"| All rows | {IHS_WA['rows']} | {IHS_ALL['rows']:,} | {len(IHS_LISTED)} | {D('ihs_layer')} |",
        '', "## IHS's live list beside its 2023 Excel file", '',
        f"_Two files with different dates and different row rules. They are printed as two sets of counts; this bundle says nothing about when or whether any site's operator differs between them. {D('ihs_layer')} {D('ihs_2023')}_", '',
        f"| File | Washington rows | ITU code I | ITU code T | ITU code U | Washington hospitals | Source {D('ihs_layer')} {D('ihs_2023')} |", '|---|---|---|---|---|---|---|',
        f"| Live list, data last edited {IHS_EDIT} | {IHS_WA['rows']} | {IHS_WA['itu']['I']} | {IHS_WA['itu']['T']} | {IHS_WA['itu']['U']} | {sum(IHS_WA['hosp'].values())} | {D('ihs_layer')} |",
        f"| Excel file released June 2023 | {IHS23['wa']} | {IHS23['wa_itu']['I']} | {IHS23['wa_itu']['T']} | {IHS23['wa_itu']['U']} | {IHS23['wa_hosp']} | {D('ihs_2023')} |"]
rec += ['', '## Which edition prints what', '',
        f"- Public by default. An item is admin when it rests on a single piece of evidence: a single case ({', '.join(SINGLE_LIST)}), one read-only snapshot of Luminari's own directory, or a map colour read by eye. {F('F02A')} {F('F05')} {F('F06A')}",
        f"- No finding about a tribal government's own program is made in this version; any such finding goes to Alexander first (decision of 2026-12-21 09:55 UTC). The clinic list is a directory and is public. {Gt('G07')}",
        f"- No figure from DCYF's table of children by tribe is carried in any file of this bundle ({T['T01T'][1]} of its {T['T01T'][0]} rows hold 1 to 3 children). {D('statewide')}",
        f"- Every active Washington row of IHS's facility list is carried and printed in both editions as IHS prints it ({len(IHS_LISTED)} rows, {len(IHS_PRINTED)} fields each). Only outer spaces and line breaks inside a value are removed; spelling is untouched and an empty field stays empty. {F('F08')}",
        f"- The contact name, phone, fax and e-mail IHS prints on a Washington row are printed as contacts named in a government list (Alexander, 2026-12-21 09:13 UTC). No row or contact of another state is carried. {D('ihs_layer')}",
        f"- Who runs a site is stated only from IHS's three operator fields for that row, never from a name, the tribal entity field or an e-mail address. {F('F08')}",
        '', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    size = os.path.getsize(next(pth for k_, pth in b.doc_paths.items() if b.doc_by_key[k_] == d_['doc_id']))
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; {d_['release']}; {d_['source_url']}; {size:,} bytes; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")

FT = [('F01', "Notice to the child's tribe"), ('F02', 'Qualified expert witness'), ('F02A', 'Qualified expert witness for guardianship and termination hearings (admin: a single case)'),
      ('F03', 'Placement preferences'), ('F04', "DCYF's own duty to review and monitor"), ('F04B', "Where DCYF's 2025 tables do not add up"),
      ('F05', "Luminari's own ICWA routing for Washington (admin: platform correction)"), ('F06', 'Washington has no CMS-certified IHS or tribal hospital'),
      ('F06A', "Operator types on HCA's clinic map (admin: read by eye)"),
      ('F08', "Washington sites in IHS's own facility list"),
      ('F09', "Where IHS's facility list disagrees with itself about who runs a site")]
fx = {f['finding_id']: f for f in b.findings}
KN = {'documented_anomaly': 'Documented anomaly', 'documented_contradiction': 'Record set against a stated rule', 'accountability_gap': 'A rule names a step and the files show no sign of it'}
DUTY = {'F01': 'Washington State Department of Children, Youth, and Families (DCYF)', 'F02': 'DCYF', 'F02A': 'DCYF', 'F03': 'DCYF', 'F04': 'DCYF', 'F04B': 'DCYF (as author of the report)',
        'F05': 'Luminari (Lighthouse resource directory)', 'F06': 'none: a fact about the record', 'F06A': 'none: a fact about the record',
        'F08': 'none: a fact about the record', 'F09': 'Indian Health Service (as author of the record)'}
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {D('statewide')} |", '|---|---|---|---|---|---|']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"| {title} | {f['count']} {f['count_unit']} | {f['status']} | {', '.join(KN[x] for x in f['kinds'])} | {DUTY[k]} | {F(k)} |")
fin += ['', '## How each label is given', '']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"- {title}: kind, {f['label_rule']['kind']}; status {f['status']}, {f['label_rule']['status']}. {F(k)}")
LAWS = {'F01': ['RCW 13.38.070(1)', 'RCW 13.38.070(1), ten days', '25 U.S.C. 1912(a)', '25 CFR 23.11(a)'], 'F02': ['RCW 13.38.130(2)', 'RCW 13.38.130(4)(a)', '25 U.S.C. 1912(e)', '25 CFR 23.122(a)'],
        'F02A': ['RCW 13.38.130(2)'], 'F03': ['RCW 13.38.180(2)', 'RCW 13.38.180(4)', '25 U.S.C. 1915(c)'], 'F04': ['RCW 13.38.190(1)'], 'F05': ['25 CFR 23.11(a)', '25 CFR 23.11(b)(11)']}
SRC_NOTE = {'rcw': 'chapter 13.38 RCW, certified 2024-07-12', 'usc': 'United States Code, 2023 edition', 'cfr': 'eCFR point in time 2026-12-01'}


def head(k, title):
    f = fx[FID[k]]
    out = ['', f'## {title}', '',
           f"{'Present in the bundle: computed from the files and checked' if f['status'] == 'found' else 'Candidate: computed, but a piece the comparison needs is not in the files'}; {', '.join(KN[x] for x in f['kinds'])}. Duty-holder: {DUTY[k]}. {F(k)}",
           '', f"{f['statement']} {F(k)}"]
    if k in LAWS:
        out += ['', '### What the law says', '']
        for c in LAWS[k]:
            out.append(f"- \"{LAW[c][2]}\" {c.split(', ten days')[0]}, {LAW[c][1]}; {SRC_NOTE[LAW[c][0]]}, read {READ} {Q(c)} [L:{c}] {F(k)}")
    return out


def tail(k):
    return ['', "### What these files can't show", ''] + [f'- {x} {F(k)}' for x in fx[FID[k]]['not_shown']]


def qtable(k, nums, note=None):
    out = ['', "### What DCYF's review shows", '']
    if note:
        out += [note, '']
    out += [f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {F(k)} |", '|---|---|---|---|---|---|']
    for n in nums:
        out.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} {F(k)} |")
    return out


TYPO = f"- DCYF's guide prints the statute for Questions 23, 24 and 26 as 'RCW 13.39.130' ({N_1339} times). Title 13 RCW has no chapter 13.39; the section on qualified expert witnesses is RCW 13.38.130. It is shown here as DCYF printed it. {D('guide')} {D('title13')}"
fin += head('F01', FT[0][1]) + qtable('F01', (19, 20, 21, 22))
fin += ['', '### Related measures DCYF holds itself to by policy', '',
        f"_These five questions cite DCYF policy only. The 24-hour contact in Questions 3 and 4 is DCYF's own rule: the phrase is in neither chapter 13.38 RCW nor 25 CFR part 23. {D('guide')} {D('rcw')} {D('cfr')}_", '',
        f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {D('statewide')} |", '|---|---|---|---|---|---|']
for n in (1, 2, 3, 4, 5):
    fin.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} |")
fin += tail('F01')
fin += head('F02', FT[1][1]) + qtable('F02', (23, 24, 25)) + ['', '### How DCYF cites the statute', '', TYPO + ' ' + F('F02')] + tail('F02')
fin += head('F02A', FT[2][1]) + qtable('F02A', (26,)) + tail('F02A')
fin += head('F03', FT[3][1]) + qtable('F03', (27, 28)) + tail('F03')
fin += head('F04', FT[4][1])
fin += ['', '### What the record shows', '', f"| Review year | Where it is stated | Record {F('F04')} |", '|---|---|---|']
for y in YEARS:
    fin.append(f"| {y} | {b.rec_by_id[YREC[y]]['fields']['Stated In']} | {R(YREC[y])} {F('F04')} |")
fin += ['', f"- DCYF's words: \"{NOT_COMPARABLE}\". {D('statewide')} {F('F04')}",
        f"- The 2025 report says the review was done in accordance with RCW 13.38.190. {D('statewide')} {F('F04')}"] + tail('F04')
fin += head('F04B', FT[5][1])
fin += ['', '### The questions, as DCYF prints them', '',
        f"| Question | Statewide cell | Region 1 | Region 2 | Region 3 | Region 4 | Region 5 | Region 6 | Regions add to | DCYF's printed percentage | The percentage matches | Record {F('F04B')} |", '|---|---|---|---|---|---|---|---|---|---|---|---|']
for x in MISMATCH:
    n = x['q']
    match = 'the regional total' if x['pct_follows_regions'] and not x['pct_follows_printed'] else ('the statewide cell' if x['pct_follows_printed'] and not x['pct_follows_regions'] else 'both or neither')
    fin.append(f"| {n} | {cell_txt(X(n))} | " + ' | '.join(cell_txt(c) for c in QS[n]['regions']) + f" | {x['regions'][0]} of {x['regions'][1]} | {x['pct']} | {match} | {R(QREC[n])} {F('F04B')} |")
for x in APX_CHECK:
    if x['q'] in mm_q:
        fin.append(f"- Question {x['q']}: DCYF's Appendix B gives {x['cps'][0]} of {x['cps'][1]} for CPS and {x['cfws'][0]} of {x['cfws'][1]} for CFWS, which add to {x['sum'][0]} of {x['sum'][1]}. {R(QREC[x['q']])} {F('F04B')}")
for x in APX_CHECK:
    if not x['appendix_self_consistent']:
        fin.append(f"- Appendix B, Question {x['q']}: the statewide CPS cell is {x['cps'][0]} of {x['cps'][1]} while its six regions add to {x['cps_regions_sum'][0]} of {x['cps_regions_sum'][1]}; the CFWS cell is {x['cfws'][0]} of {x['cfws'][1]} and its regions add to {x['cfws_regions_sum'][0]} of {x['cfws_regions_sum'][1]}. {R(QREC[x['q']])} {F('F04B')}")
fin += tail('F04B')
fin += head('F05', FT[6][1])
fin += ['', '### What the snapshot shows', '', f"| Matching rule | ICWA contact points | In Washington, Oregon or Idaho | Naming Portland | Record {F('F05')} |", '|---|---|---|---|---|']
for nm in sorted(LREC):
    f_ = b.rec_by_id[LREC[nm]]['fields']
    fin.append(f"| {f_['Matching Rule']} | {f_['ICWA Contact Points']} | {f_['In Washington, Oregon or Idaho']} | {f_['Naming Portland']} | {R(LREC[nm])} {F('F05')} |")
fin += tail('F05')
fin += head('F06', FT[7][1])
fin += ['', '### What the CMS files show', '',
        f"- Hospital General Information ({T['T05'][0]:,} hospitals) lists {T['T05'][1]} under 'Tribal' ownership, {WA_HGI_TRIBAL} of them in Washington, and {WA_HGI_FED} 'Government - Federal' hospitals in Washington. {D('hgi')} {F('F06')}",
        f"- The Provider of Services file lists {T['T05'][2]} active hospitals under tribal control (type 10), and {WA_POS} active Washington hospitals under federal or tribal control (types 05 and 10). {D('pos')} {F('F06')}"]
for c in POS_ONLY:
    fin.append(f"- CCN {c}, a hospital in {POS_BY[c]['STATE_CD']}, is in the Provider of Services file and not in Hospital General Information: a seam between two CMS files, not a missing hospital. {R(PREC[c])} {F('F06')}")
for c in HGI_ONLY:
    fin.append(f"- CCN {c} is in Hospital General Information and not in the Provider of Services file. {R(HREC[c])} {F('F06')}")
fin += ['', "### What IHS's own list shows", '',
        f"- IHS's facility list has {IHS_ALL['hosp']['I'] + IHS_ALL['hosp']['T'] + IHS_ALL['hosp']['N']} hospitals among its {IHS_ALL['rows']:,} active rows nationwide, and {sum(IHS_WA['hosp'].values())} among its {IHS_WA['rows']} Washington rows. {D('ihs_layer')} {F('F06')}",
        f"- IHS's 2023 Excel file has {IHS23['wa_hosp']} hospitals among its {IHS23['wa']} Washington rows. {D('ihs_2023')} {F('F06')}"]
fin += tail('F06')
fin += head('F06A', FT[8][1])
fin += ['', '### The map labels', '', f"| Map label | Operator type by colour | How read | Record {F('F06A')} |", '|---|---|---|---|']
for label, _, kind in HCA_READ:
    fin.append(f"| {label} | {kind} | by eye against the legend | {R(MREC[label])} {F('F06A')} |")
fin += ['', "### The labels read as IHS-operated, beside IHS's list (by place name only)", '',
        f"_Name only: this is not a join by official ID. A label is set beside every Washington row of IHS's list that carries the label's place name in its facility name or as its city. 'Run by' is what IHS's three operator fields say for that row. {D('ihs_layer')} {F('F06A')}_", '',
        f"| Map label | Washington rows of IHS's list that carry the label's place name: ASUFAC (row), run by | Record {F('F06A')} |", '|---|---|---|']
for label in sorted(HCA_PLACE):
    hit = HCA_BESIDE_ROWS[label]
    fin.append(f"| {label} | {'; '.join(x_['ASUFAC'] + ' (row ' + x_['Row Number (OBJECTID_1)'] + '), ' + x_['Run By'] for x_ in hit) if hit else 'none'} | {R(MREC[label])} {' '.join(R(IREC[ROWKEY(x_)]) for x_ in hit)} {F('F06A')} |".replace('  ', ' '))
fin += tail('F06A')
fin += head('F08', FT[9][1])
RUN_LBL = {'IHS': 'IHS', 'Tribal': 'a tribe', 'Urban': 'an urban Indian organization', 'fields disagree': 'fields disagree'}
fin += ['', "### Who runs each site, as IHS prints it", '',
        f"_Joined by nothing: each row stands on its IHS facility ID (ASUFAC) and its row number in the list. 'Run by' is what all three of IHS's operator fields say; where they differ the row says 'fields disagree'. Every value is printed as IHS prints it, so an empty cell is an empty field. This is a directory, not a finding about any tribe, program or clinic. {D('ihs_layer')} {F('F08')}_", '',
        f"| ASUFAC | Row | Name | Alias | Facility type | Tribal entity | ITU code | Operated by | Governance type | Run by | Record {F('F08')} |", '|---|---|---|---|---|---|---|---|---|---|---|']
for x_ in IHS_LISTED:
    fin.append(f"| {x_['ASUFAC']} | {x_['Row Number (OBJECTID_1)']} | {x_['Facility Name']} | {x_['Facility Alias']} | {x_['Facility Type']} | {x_['Tribal Entity']} | {x_['ITU Code']} | {x_['Operated By']} | {x_['Governance Type']} | {RUN_LBL[x_['Run By']]} | {R(IREC[ROWKEY(x_)])} {F('F08')} |")
fin += ['', "### Where each site is and when it is open, as IHS prints it", '',
        f"| ASUFAC | Row | Name | Street | City | ZIP | County | Service unit | Service type | Hours | Record {F('F08')} |", '|---|---|---|---|---|---|---|---|---|---|---|']
for x_ in IHS_LISTED:
    fin.append(f"| {x_['ASUFAC']} | {x_['Row Number (OBJECTID_1)']} | {x_['Facility Name']} | {x_['Street']} | {x_['City']} | {x_['ZIP']} | {x_['County']} | {x_['Service Unit']} | {x_['Service Type']} | {x_['Hours']} | {R(IREC[ROWKEY(x_)])} {F('F08')} |")
fin += ['', "### How to reach each site, as IHS prints it", '',
        f"_The contact is the one IHS's list names for the row. A name field may hold a desk or a team, and {IHS_CONTACT['email_field_not_an_address']} of the {IHS_CONTACT['email_field']} values in the e-mail field are a phone number; both are printed as IHS prints them. {D('ihs_layer')} {F('F08')}_", '',
        f"| ASUFAC | Row | Name | Phone | Fax | Contact name | Contact e-mail field | Website | Record {F('F08')} |", '|---|---|---|---|---|---|---|---|---|']
for x_ in IHS_LISTED:
    fin.append(f"| {x_['ASUFAC']} | {x_['Row Number (OBJECTID_1)']} | {x_['Facility Name']} | {x_['Phone']} | {x_['Fax']} | {x_['Contact Name']} | {x_['Contact E-mail Field']} | {x_['Website']} | {R(IREC[ROWKEY(x_)])} {F('F08')} |")
fin += ['', f"- Where the list comes from: the 'Find Health Care' page on www.ihs.gov embeds a map app owned by IHS's ArcGIS account ({CHAIN['owner']}); the app names a web map and the web map names the facility layer, all in one ArcGIS organization. {D('ihs_page')} {D('ihs_app_item')} {D('ihs_app_config')} {D('ihs_webmap')} {F('F08')}",
        f"- The layer's own filter is STATUS = 'Active'; its count endpoint, its JSON copy and its GeoJSON copy agree on {IHS_ALL['rows']:,} rows. {D('ihs_layer_info')} {D('ihs_layer_count')} {D('ihs_layer')} {D('ihs_layer_geojson')} {F('F08')}"]
fin += tail('F08')
fin += head('F09', FT[10][1])
fin += ['', '### What the list shows', '', f"| Scope | Rows | All three fields say IHS | All say tribal | All say urban | The fields disagree | Record {F('F09')} |", '|---|---|---|---|---|---|---|']
for scope_, lbl_ in (('national', 'Every state'), (STATE, 'Washington')):
    f_ = b.rec_by_id[AREC[scope_]]['fields']
    fin.append(f"| {lbl_} | {int(f_['Rows']):,} | {f_['All Three Fields Say IHS']} | {f_['All Three Fields Say Tribal']} | {f_['All Three Fields Say Urban']} | {f_['Fields Disagree']} | {R(AREC[scope_])} {F('F09')} |")
fin += ['', '### The Washington rows where the three fields disagree, as IHS prints them', '',
        f"_Shown as IHS prints it; nothing is corrected. This is a fact about IHS's record. It is not a claim about who runs any site, and not a finding about any tribe's program. {D('ihs_layer')} {F('F09')}_", '',
        f"| ASUFAC | Row | Name | ITU code | Operated by | Governance type | Record {F('F09')} |", '|---|---|---|---|---|---|---|']
for x_ in IHS_DISAGREE:
    fin.append(f"| {x_['ASUFAC']} | {x_['Row Number (OBJECTID_1)']} | {x_['Facility Name']} | {x_['ITU Code']} | {x_['Operated By']} | {x_['Governance Type']} | {R(IREC[ROWKEY(x_)])} {F('F09')} |")
fin += tail('F09')

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for gk in sorted(G):
    g = next(x for x in b.gaps if x['gap_id'] == G[gk])
    gap.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {g['blocks']}. Usually from: {g['where_it_usually_comes_from']}." + (f" Flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" {Gt(gk)}")
gap += ['', '## Changed since version 3', '',
        f"- Version 3 held the {IHS_WA['any_tribal']} Washington rows of IHS's list that an operator field marks as tribal (counted, never listed) and every contact, under Alexander's decision of 2026-12-21 03:27 UTC as this lane read it. His decisions of 08:59, 09:13 and 09:55 UTC the same day narrowed the hold to findings about a tribal government's own program: the list is now printed in full. {D('ihs_layer')} {Gt('G07')}"]
gap += ['', '## Closed since version 2', '',
        f"- The IHS facility list (named as missing in versions 1 and 2): fetched on 2026-12-21 on Alexander's computer with certificate checking on, because the cloud proxy rejects www.ihs.gov's certificate chain. {RECEIPT_N} files were saved with a receipt line each (address, status, time, size, sha256); the ones this bundle reads are fingerprinted in report 01. {D('ihs_receipt')}"]
gap += ['', '## Conflicts between documents', '',
        f"- None recorded between two documents. The mismatches inside DCYF's own report are a finding, not a conflict between documents. {F('F04B')}",
        f"- IHS's live list and its 2023 Excel file give different counts for Washington. They are two files with different dates and row rules, printed side by side in report 01, and not treated as a conflict or as a change over time. {D('ihs_layer')} {D('ihs_2023')}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address and sha256; the same {len(DOCS)} files are fingerprinted in the key folder's pinned_inputs_sha256.txt ({len(DOCS) - N_IHS_DOCS}) and pinned_inputs_ihs_sha256.txt (the IHS download, which holds these {N_IHS_DOCS} and the other files of the receipt). {D('statewide')} {D('ihs_receipt')}",
      f"- The answer key (WA_TRIBAL_HEALTH_ICWA_KEY v0.3) and its recounts were committed before the builder did what they cover: v0.1 before any builder code, v0.2 (IHS's list) before the builder read that list, v0.3 (every Washington row public, with its contact) before the builder printed a tribally marked row or a contact. The recounts read the same files with their own code. {D('statewide')} {D('ihs_layer_geojson')}",
      f"- IHS's list: each of the {len(IHS_LISTED)} rows can be looked up by its facility ID (ASUFAC) and row number (OBJECTID_1) in the pinned layer file; the three operator fields are ITU_CODE, OPERATED_BY and LOCATION_TYPE. The rows as printed have one fingerprint, {IHS_ROWS_FINGERPRINT}, which the answer key also holds. {D('ihs_layer')}",
      f"- Each law quote names its section and sentence and was found word for word in the pinned text of chapter 13.38 RCW, 25 U.S.C. chapter 21 or 25 CFR part 23. {D('rcw')} {D('usc')} {D('cfr')}",
      f"- DCYF's figures are in the statewide report's question tables; the authority under each question is in the reviewer's guide. {D('statewide')} {D('guide')}",
      f"- The CMS counts come from the 'Hospital Ownership' column and from GNRL_CNTL_TYPE_CD and PGM_TRMNTN_CD. {D('hgi')} {D('pos')}",
      f"- The Lighthouse snapshot carries the SQL that produced it. {D('lighthouse')}",
      '', '## Each finding and its records', '']
for k, title in FT:
    f = fx[FID[k]]
    pk.append(f"- {title}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} record{'' if len(f['record_ids']) == 1 else 's'}. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec, 'report/02-findings.md': fin,
           'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': 'WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json',
    'finding_key_map': {'F01': 'F01', 'F02': 'F02', 'F02A': 'F02 (admin part: Question 26)', 'F03': 'F03', 'F04': 'F04', 'F04B': 'F04 (table mismatches)', 'F05': 'F05', 'F06': 'F06', 'F06A': 'F06 (admin part: HCA map colours, and the labels beside IHS rows by place name only)', 'F08': 'F08', 'F09': 'F09'},
    'finding_ids': FID,
    'decided': "Alexander, 2026-12-21: 03:27 UTC (decision card) scope approved, federal and state duty-holders public; 08:59 UTC only the Recognition cards wait for a tribal council, the rest of the tribal material is public; 09:13 UTC names a government document prints are not hidden; 09:55 UTC (decision card) 'List clinics; findings ask first': all Washington rows of IHS's list are public, and a finding about a tribe's own program comes to him first.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (here: single-case cells, one snapshot of Luminari's own directory, map colours read by eye), reason single_record (Alexander, 2026-12-19 09:21 UTC). A question's regional row is held from the public edition when one of its regions is a single case. Every active Washington row of IHS's list is public, with the contact IHS prints. No finding about a tribal government's own program is made without Alexander's word.",
    'table_mismatches': MISMATCH, 'appendix_b_check': APX_CHECK, 'single_case_cells': SINGLE_LIST,
    'supersedes': SUPERSEDES, 'supersedes_detail': SUPERSEDES_DETAIL,
    'ihs_list': {'listing_rule': "every active Washington row is carried and printed as IHS prints it, whoever runs the site; 'run by' is what ITU_CODE, OPERATED_BY and LOCATION_TYPE all say, else 'fields disagree'",
                 'contact_fields': 'printed as IHS prints them, for the Washington rows only', 'printed_fields': [f_ for f_, _ in IHS_PRINTED], 'field_labels': dict(IHS_PRINTED),
                 'print_rule': 'only outer spaces and line breaks inside a value are removed', 'rows': len(IHS_LISTED), 'rows_fingerprint_sha256': IHS_ROWS_FINGERPRINT, 'run_by': IHS_RUN,
                 'contact': IHS_CONTACT, 'urban_indian_organizations': IHS_URBAN_ORGS, 'data_last_edited': IHS_EDIT, 'chain': CHAIN, 'receipt_rows': RECEIPT_N,
                 'hca_labels_beside_ihs_rows_name_only': HCA_BESIDE},
    'changed_since_v3': "all 68 Washington rows of IHS's list are listed with their contacts; v3 listed 7 and counted 61",
    'closed_gaps': [{'id': 'G01', 'closed': "2026-12-21: the IHS facility list was fetched on Alexander's computer with certificate checking on"}],
    'beyond_key': ['T13: Appendix B set beside the summary tables (a check the key does not hold)'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (tribal health and ICWA lane)'
meta['pdftotext'] = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0]
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
