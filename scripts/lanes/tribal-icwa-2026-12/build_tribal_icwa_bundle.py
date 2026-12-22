#!/usr/bin/env python3
"""Sealed bundle of the tribal health and ICWA lane for one state (export format 0.1-DRAFT), built with the shared bundle core.

Shape: the elder-care v24 packet (Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").
Key: docs/keys/tribal-health-icwa/WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json. v0.1 was merged before this builder was written;
v0.2 (the IHS facility list) was committed before this builder read that list; v0.3 (every Washington row of that list
is public, with the contact IHS prints) was committed before this builder printed a tribally marked row or a contact field;
v0.4 (the Washington entries of the 2025 Federal Register list of designated agents, labeled superseded) and v0.5 (the
Washington rows of BIA's own listing of designated agents) were committed before this builder read either list;
v0.6 (the Washington entries of the list in force, as read from its page pictures; admin only) was committed before this
builder read the reading.
This builder shares no code with the key's makers or recounts: it reads the same pinned public inputs with its own parsers
(the IHS layer from its JSON copy, the 2023 file with openpyxl, the 2025 list's table by the blank columns between its
cells, the e-mail cells of GPO's PDF from its layout text, BIA's listing from its JSON copy and its companion table).

Decided by Alexander on 2026-12-21: only the Recognition cards wait for a tribal council, and the rest of the tribal
material is public (08:59 UTC); names a government document prints are not hidden (09:13 UTC); "List clinics; findings
ask first" (09:55 UTC, decision card). So every active Washington row of IHS's list is carried and printed as IHS prints
it, with its contact. No finding is made about a tribal government's own program: any such finding goes to him first.
At 11:58 UTC he allowed www.arcgis.com and services1.arcgis.com, the hosts BIA's listing of designated agents is read from.

The two designated-agent tables are two sources set side by side. No row of one is matched to the other or to any other
record, no change between them is stated, and neither is presented as the Federal Register list in force (91 FR 30665).

The list in force prints its entries as page pictures. From key v0.6 on, a reading of its Washington entries is carried
as ADMIN records: typed by Claude (an AI) from the pictures and set cell by cell beside a machine reading. No person has
checked it, so no cell of it is printed in the public edition. This builder reads the two pinned reading files; it reads
no picture itself. Decided 2026-12-22 12:35 UTC by the coordinator under Alexander's rule for reversible steps; Alexander
was told at 12:37 UTC and can reverse it.

The state is a parameter from the start. Only WA has a source table so far; any other state stops with a plain error.

Usage: python3 -I build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <out_dir>
Needs poppler (pdftotext, pdfimages, pdfinfo) on PATH, and openpyxl.
"""
import collections, csv, datetime, html, json, os, re, subprocess, sys

STATE, IN, TOOLS, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402

BUILDER_VERSION = '0.6.0'
if STATE != 'WA':
    raise SystemExit(f'no source table for {STATE} yet: only WA is built (each state needs its own ICWA law and review sources)')
NAME = 'wa-tribal-health-icwa-2026-12-v6'
# v1 (builder 0.1.0, seal 2cd8b687809a...) printed two total rows in the public edition that carry the figures of admin-only findings
# (the Lighthouse snapshot counts and the HCA map colour counts). Found by code review on PR 179. v2 ties each of those rows to its
# admin records, so the public edition holds them. Nothing else in the record changed.
# v3 (builder 0.3.0, key v0.2) adds IHS's own facility list, fetched on Alexander's computer on 2026-12-21. The key's IHS items were committed first.
# v4 (builder 0.4.0, key v0.3) changes one thing: every active Washington row of IHS's list is carried and printed as IHS prints it, tribally run
# clinics included, with the contact IHS prints (Alexander, 2026-12-21 08:59, 09:13 and 09:55 UTC). v3 counted 61 of the 68 rows and listed 7.
# v5 (builder 0.5.0, keys v0.4 and v0.5) adds one thing: each tribe's designated ICWA agent, by name, for Washington. Two tables: the Washington rows of BIA's
# own listing (the "Find Agent" application bia.gov links; data last edited 2026-10-28), and after it the Washington entries of the last list the Federal
# Register printed as text (90 FR 30950, superseded on 2026-05-26). Everything in v4 is carried as it was.
# v6 (builder 0.6.0, key v0.6) adds one thing, in the admin edition only: the Washington entries of the list in force (91 FR 30665), as read from its page
# pictures by Claude and by a machine. No person has checked the reading. Everything in v5 is carried as it was; the lines that said the list in force
# "is not read here" now say what is true in both editions.
SUPERSEDES = 'd8332f7242f377eb38b7235c37da7bc6ab4acbd6ba1fc70d72f7fe2b2bdebb0e'   # the seal of v5, as the shared registry tool reads it
SUPERSEDES_DETAIL = [
    {'bundle': 'wa-tribal-health-icwa-2026-12-v5', 'seal': SUPERSEDES,
     'why': "v6 adds, in the admin edition only, a reading of the Washington entries of the Federal Register list in force (key v0.6); v5 was not wrong, it read no entry of that list"},
    {'bundle': 'wa-tribal-health-icwa-2026-12-v4', 'seal': '92ec34e3a0f600a8926362dfab128ab984d8bdb865d90997e9404cc8a8113998',
     'why': "v5 adds the designated ICWA agents by name (keys v0.4 and v0.5): the Washington rows of BIA's own listing and the Washington entries of the superseded 2025 Federal Register list; v4 was not wrong, it named no agent"},
    {'bundle': 'wa-tribal-health-icwa-2026-12-v3', 'seal': 'a85bdcd8f50e478291dccf62ff1227e548ed99e1a38d6c650c8f7aae62cfad12',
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
READ26 = '2026-12-22'   # the day the page pictures of the list in force were read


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
BIA = 'Bureau of Indian Affairs (BIA)'
BIA_ARC = 'Bureau of Indian Affairs (BIA), on ArcGIS Online (organization UxqqIfhng71wUT9x, BIA Geospatial)'
BIA_SVC = 'https://services1.arcgis.com/UxqqIfhng71wUT9x/arcgis/rest/services/ICWA_Designated_Agents/FeatureServer'
BIA_TBL = 'https://services1.arcgis.com/UxqqIfhng71wUT9x/arcgis/rest/services/ICWA_Designated_Agents_table/FeatureServer'
BIA_ITEM = 'https://www.arcgis.com/sharing/rest/content/items/'
BIA_REL = 'data last edited 2026-10-28'
DOCS += [
    ('fr_agents_htm', 'fr/fr_2026-10420.htm', '36fe842e6bac1566f999df2e3b8099b27b4cb5ead848fdc67ae6249bf56a52c6',
     "Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 91 FR 30665 (GPO's text copy, which leaves the entries out; as fetched, the page obscures e-mail addresses differently on each read)",
     'Bureau of Indian Affairs, in the Federal Register', 'https://www.govinfo.gov/content/pkg/FR-2026-05-26/html/2026-10420.htm', '2026-05-26'),
    ('fr_agents_2025_pdf', 'fr/2025-13018.pdf', '2d22d1b84d0517376ab1440358e6e2d7642deca1940cb7eb0ee4d97cc1b64bb7',
     "Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 90 FR 30950 (GPO's PDF of the same notice)", 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2025-07-11/pdf/2025-13018.pdf', '2025-07-11'),
    ('bia_page', 'bia/bia_icwa_page.html', '678515d72f77e388b21ee4ea5c15956275c78f1225b3c5d94e780649fc2a9bb9',
     "BIA's Indian Child Welfare Act page (it links the 'Find Agent' application and holds no listing of its own)", BIA, 'https://www.bia.gov/bia/ois/dhs/icwa', 'fetched 2026-12-21'),
    ('bia_app_item', 'bia/exp_item.json', '603aba3a43d459550d0c08450151e94f7a9cb09865807af5bf8ad2a5ed96db51',
     "catalogue entry of the 'ICWA Designated Agent Listing and ICWA Notice Web Experience'", BIA_ARC, BIA_ITEM + '3381f279c3fa4b43bc2495eaddfee786?f=json', 'fetched 2026-12-21'),
    ('bia_app_config', 'bia/exp_data.json', '003b637ad1041f183779cea8b03700c7395931c458dbc269ab1ba4162f133dd3',
     'configuration of that application (names its web map)', BIA_ARC, BIA_ITEM + '3381f279c3fa4b43bc2495eaddfee786/data?f=json', 'fetched 2026-12-21'),
    ('bia_webmap_item', 'bia/webmap_item.json', '3bfea8f2f8d439def3ac3a6d929f681f666dad6dd393b83c58e3cbb285c52d6d',
     "catalogue entry of the application's web map", BIA_ARC, BIA_ITEM + '129c9d43bd914ab4bf60a944dda64490?f=json', 'fetched 2026-12-21'),
    ('bia_webmap', 'bia/webmap_data.json', '09a660bcd098854f9275d129f319b158c279200bf047b1bcdebfb39ef8fd057f',
     "the application's web map (names the listing's layer)", BIA_ARC, BIA_ITEM + '129c9d43bd914ab4bf60a944dda64490/data?f=json', 'fetched 2026-12-21'),
    ('bia_layer_item', 'bia/layer_item.json', 'e022a3c1187dea084e9eab2f24ab86e6df7b57f12ca6772aebb8defc58f2a0db',
     "catalogue entry of the layer 'ICWA Designated Agents'", BIA_ARC, BIA_ITEM + 'f5c986d0894447d587eea026d51c11de?f=json', 'fetched 2026-12-21'),
    ('bia_table_item', 'bia/table_item.json', 'ab3a6ab069addc5443dbba3ffd51e8261264137a50cb51f71c89bc56284421b5',
     "catalogue entry of BIA's companion table of the same listing", BIA_ARC, BIA_ITEM + '61b4782121d54ef18cde367d56b2927b?f=json', 'fetched 2026-12-21'),
    ('bia_service', 'bia/agents_service.json', 'd3dd9f542fecd704ee59bea89a36a7fab466067d9d4d3c2d53d919a7d69c4eb9',
     "BIA's listing of designated ICWA agents: the service that holds its layer", BIA_ARC, BIA_SVC + '?f=json', BIA_REL),
    ('bia_layer_info', 'bia/agents_layer0_meta.json', 'bb4b38ece7a641d92bd2c5393996fcde97beddbcdc5dcaff3aee5fe4039e9092',
     "BIA's listing of designated ICWA agents: the layer's definition (fields, last edit)", BIA_ARC, BIA_SVC + '/0?f=json', BIA_REL),
    ('bia_layer_count', 'bia/agents_layer0_count.json', 'e5b8b0993c30d3784d7453ac7798a3619f8219314a556516c4101a3f914e6043',
     "BIA's listing of designated ICWA agents: row count from its own count endpoint", BIA_ARC, BIA_SVC + '/0/query?where=1%3D1&returnCountOnly=true&f=json', BIA_REL),
    ('bia_layer', 'bia/agents_layer0_all.json', '1dd4490fddf4c10f14833d9ba7b231aff0d7598504ec047b3b926a6346966e0d',
     "BIA's listing of designated ICWA agents: every row, JSON", BIA_ARC, BIA_SVC + '/0/query?where=1%3D1&outFields=*&returnGeometry=false&orderByFields=OBJECTID&f=json', BIA_REL),
    ('bia_layer_geojson', 'bia/agents_layer0_all.geojson', '8f7521a537524e6673fdc7364d012733c65937c91fed1d2d2cfbb39940597034',
     "BIA's listing of designated ICWA agents: the same rows as GeoJSON (the answer key's recount reads this copy)", BIA_ARC,
     BIA_SVC + '/0/query?where=1%3D1&outFields=*&returnGeometry=true&orderByFields=OBJECTID&f=geojson', BIA_REL),
    ('bia_table_service', 'bia/agents_table_service.json', '7195f4482999498a94d2a81a3cfbf69d0d06a2624a6e7a12b6a628bd4fc167ec',
     "BIA's companion table of the listing: its service", BIA_ARC, BIA_TBL + '?f=json', 'fetched 2026-12-21'),
    ('bia_table_info', 'bia/agents_table0_meta.json', '72fc6f5e25e5f8b3e6e4364db8b2a94d383cb39ed23eb4f0deb72b81861a65e2',
     "BIA's companion table of the listing: its definition", BIA_ARC, BIA_TBL + '/0?f=json', 'fetched 2026-12-21'),
    ('bia_table', 'bia/agents_table0_all.json', 'f58aaf40c72c932104765108610354e96b00db8b63e8e0865eafe897e518f57a',
     "BIA's companion table of the listing: every row, JSON", BIA_ARC, BIA_TBL + '/0/query?where=1%3D1&outFields=*&orderByFields=OBJECTID&f=json', 'fetched 2026-12-21'),
    ('bia_receipt', 'bia/bia_agents_RECEIPT.tsv', '6d9f7a06f050cec1c0b821a63036ed895949ff80b25003210e8f95bfd61a333f',
     "download receipt for the BIA files: address, status, size, sha256 and time of each file as fetched (saved beside the downloads as RECEIPT.tsv)", 'Luminari (tribal health and ICWA lane)',
     'written beside the downloads, 2026-12-21 12:02 UTC', 'fetched 2026-12-21'),
]
N_BIA_DOCS = sum(1 for d_ in DOCS if d_[1].startswith('bia/'))
LANE = 'Luminari, tribal health and ICWA lane (a reading made for this bundle; not a government file)'
LANE_AT = 'project files, tribal-lane/fr-2026-10420-reading/ (not published)'
DOCS += [
    ('fr26_reading', 'fr26reading/fr_2026-10420_wa_reading_by_claude.json', '49cff3c878ca120cef65484105aabd7d67ae1695c0ba8611711757544d1edc9c',
     'Reading of the Washington entries of the Northwest Region table of 91 FR 30665, typed by Claude (an AI) from the page pictures; no person has checked it', LANE, LANE_AT, 'read 2026-12-22'),
    ('fr26_cells', 'fr26reading/fr_2026-10420_nw_machine_cells_300dpi.json', 'ed018d8d6b73b4f1f9ce0edc59a35565cee7d82439522f32b542c405effce6ab',
     'Machine reading, one table cell at a time, of PDF pages 32 to 37 of 91 FR 30665 (rapidocr-onnxruntime 1.2.3); no person has checked it', LANE, LANE_AT, 'read 2026-12-22'),
    ('fr26_pages', 'fr26reading/fr_2026-10420_nw_machine_pages_200dpi.json', '88399a2af8025d504d0900f2eb52e384e43cbde578d8ee9aaeef41c574e7c57d',
     "Machine reading, whole pages, of PDF pages 32 to 37 of 91 FR 30665 (the same engine); used by the answer key's second count only", LANE, LANE_AT, 'read 2026-12-22'),
]
for key, rel, pin, dtype, party, url, release in DOCS:
    b.doc(key, P(rel), dtype, party, url, release, READ26 if key.startswith('fr26_') else READ, expect_sha=pin)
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


def as_printed(v_, src_='IHS layer'):
    """A value as the source prints it: spelling and wording untouched; only outer spaces and line breaks inside the value are removed."""
    out_ = '' if v_ is None else ' '.join(str(v_).split())
    if '|' in out_:
        raise bc.BuildError(src_ + ': a printed value holds a table bar: ' + out_)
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

# which designated-agent list is in force, in the notices' own words ----------------------------------
FR26_DATES = bc.norm(frj['dates'])
FR26_EFFECTIVE = frj['effective_on']
_h26 = open(b.doc_paths['fr_agents_htm'], encoding='utf-8', errors='replace').read()
FR26_TEXT = bc.markup_text(b.doc_paths['fr_agents_htm'])
FR26_OMITTED = _h26.count('[GRAPHIC] [TIFF OMITTED]')
FR26_SITE = 'the ICWA Designated Agent List will also be available on the Indian Affairs.gov website at https://www.bia.gov/bia/ois/dhs/icwa and will be updated every three months'
_h25 = open(b.doc_paths['fr_agents_2025'], encoding='utf-8').read()
FR25_TEXT = bc.markup_text(b.doc_paths['fr_agents_2025'])
_m25 = re.search(r'DATES: (The notice is effective July 11, 2025 and supersedes the list published on [A-Z][a-z]+ \d{1,2}, \d{4}\.)', FR25_TEXT)
if (FR26_DATES != 'The notice is effective May 26, 2026 and supersedes the list published on July 11, 2025.' or FR26_EFFECTIVE != '2026-05-26' or FR26_DATES not in FR26_TEXT
        or FR26_SITE not in FR26_TEXT or FR26_OMITTED != FR_IMG_PAGES or not _m25 or not FR25_IS_TEXT):
    raise bc.BuildError('designated-agent notices: the date lines, the sentence about BIA\'s website or the count of omitted images are not as pinned')
FR25_DATES = _m25.group(1)
FR25_CITE, FR25_PUBLISHED = '90 FR 30950', '2025-07-11'
SUPERSEDED_NOTE = f'superseded on {FR26_EFFECTIVE} by {frj["citation"]}'

# BIA's 2025 list of designated agents (key v0.4) --------------------------------------------------------
# The last list the Federal Register printed as text. It is carried as a superseded list: every record, table and sentence says so, and nothing here says who an agent is today.
# The table is read from GPO's text copy by its own layout: the columns are cut at the character positions that are blank on every line of the table, header included.
# An entry starts where a line starts at the left edge. No entry is matched to any other record; the list carries no ID.
if _h25.count('7. Northwest Region') != 2:
    raise bc.BuildError('2025 agent list: the Northwest Region heading is not where it was')
_a25 = _h25.rfind('7. Northwest Region')
_sec25 = _h25[_a25:_h25.index('8. Pacific Region', _a25)].split('\n')
_rule25 = [i_ for i_, l_ in enumerate(_sec25) if len(l_.strip()) > 40 and set(l_.strip()) == {'-'}]
if len(_rule25) != 3:
    raise bc.BuildError('2025 agent list: the Northwest table does not have its three ruled lines')
FR25_DIRECTOR = bc.norm(' '.join(_sec25[1:_rule25[0]]))
_page25 = int(re.findall(r'\[\[Page (\d+)\]\]', _h25[:_a25])[-1])
_tbl25 = [_sec25[_rule25[0] + 1]] + _sec25[_rule25[1] + 1:_rule25[2]]                 # the header line and the body
_txt25 = [l_.split('<', 1)[0] for l_ in _tbl25 if l_.strip() and not l_.startswith('[[Page')]   # markup only ever starts inside the last column
_blank25 = [all(len(l_) <= c_ or l_[c_] == ' ' for l_ in _txt25) for c_ in range(max(map(len, _txt25)))]
CUT25 = [0] + [c_ for c_ in range(1, len(_blank25)) if _blank25[c_ - 1] and not _blank25[c_]]
if len(CUT25) != 6:
    raise bc.BuildError(f'2025 agent list: expected six columns between blank character positions, found {len(CUT25)}')


def _cf_email(hex_):
    """An e-mail address the saved page holds in its own obscured form: the first byte is the mask of every byte after it."""
    raw_ = bytes.fromhex(hex_)
    return bytes(c_ ^ raw_[0] for c_ in raw_[1:]).decode('utf-8')


def _email25(cell_):
    """The e-mail cell as printed: obscured values put back by the page's own rule, tags dropped; where the page's markup is broken the address is the text after it."""
    n_enc_ = cell_.count('data-cfemail="')
    cell_ = re.sub(r'data-cfemail="([0-9a-f]+)"([^>]*)>\[email(?:&#160;|\s)protected\]', lambda m_: m_.group(2) + '>' + _cf_email(m_.group(1)), cell_)
    if 'data-cfemail' in cell_ and '[email' in cell_:
        raise bc.BuildError('2025 agent list: an obscured e-mail value was not put back: ' + cell_[:120])
    text_ = html.unescape(re.sub(r'<[^>]*>', '', cell_))
    broken_ = '">' in text_
    return (text_.rsplit('">', 1)[1] if broken_ else text_), n_enc_, broken_


def _join25(parts_):
    out_ = ''
    for p_ in parts_:
        out_ = p_ if not out_ else (out_ + p_ if out_.endswith('-') else out_ + ' ' + p_)
    return out_


def _close25(v_, leader_=False):
    """A cell closes with a period, and a short tribe name is filled out with a dot leader; neither is part of the value."""
    if leader_ and v_.endswith('..'):
        return v_.rstrip('.')
    return v_[:-1] if v_.endswith('.') else v_


_ent25, _cur25 = [], None
for l_ in _sec25[_rule25[1] + 1:_rule25[2]]:
    pm_ = re.fullmatch(r'\[\[Page (\d+)\]\]', l_.strip())
    if pm_:
        _page25 = int(pm_.group(1))
        continue
    if not l_.strip():
        continue
    if l_[0] != ' ':
        _cur25 = {'page': _page25, 'cols': [[] for _ in CUT25]}
        _ent25.append(_cur25)
    for k_, c_ in enumerate(CUT25):
        part_ = (l_[c_:] if k_ == 5 else l_[c_:CUT25[k_ + 1]]).strip()
        if part_:
            _cur25['cols'][k_].append(part_)
FR25_ALL = []
for e_ in _ent25:
    em_, enc_, brk_ = _email25(''.join(e_['cols'][5]))
    fax_ = ' '.join(e_['cols'][4])
    FR25_ALL.append({'tribe_as_printed': _close25(_join25(e_['cols'][0]), leader_=True), 'agent_as_printed': _close25(_join25(e_['cols'][1])),
                     'mailing_address_as_printed': _close25(_join25(e_['cols'][2])), 'phone_as_printed': ' '.join(e_['cols'][3]),
                     'fax_as_printed': '' if set(fax_) <= {'.'} else fax_, 'email_as_printed': _close25(em_), 'fr_page': e_['page'], '_enc': enc_, '_broken': brk_})
for e_ in FR25_ALL:
    for k_, v_ in e_.items():
        if isinstance(v_, str) and ('|' in v_ or '<' in v_ or '>' in v_):
            raise bc.BuildError('2025 agent list: a cell holds a table bar or markup: ' + v_)
# the same notice in GPO's PDF, read from its layout text: only the e-mail cell of each entry, to set it beside the text copy's
_pdf25 = subprocess.run(['pdftotext', '-layout', b.doc_paths['fr_agents_2025_pdf'], '-'], check=True, capture_output=True, text=True).stdout
_pa = _pdf25.rindex('7. Northwest Region')
_pl = [l_ for l_ in _pdf25[_pa:_pdf25.index('8. Pacific Region', _pa)].replace('\f', '\n').split('\n')
       if l_.strip() and not any(x_ in l_ for x_ in ('VerDate', 'Federal Register / Vol.', 'Email address', 'Telephone Number', 'Fax Number'))]
_PH = re.compile(r'\((\d{3})\) (\d{3})[\u2013-](\d{4})')
_starts = [i_ for i_, l_ in enumerate(_pl) if _PH.search(l_)]
PDF25 = []
for n_, i_ in enumerate(_starts):
    l_ = _pl[i_]
    m_ = _PH.search(l_)
    fx_ = re.match(r'\s+(\(\d{3}\) \d{3}[\u2013-]\d{4}|\(\d{3}\) \d{3}[\u2013-]|\.{5,})', l_[m_.end():])
    if not fx_:
        raise bc.BuildError('2025 agent list, PDF: no fax cell after the phone on: ' + l_.strip()[:80])
    at_ = m_.end() + fx_.end()
    first_ = l_[at_:].strip()
    pieces_ = [first_] if first_ else []
    if first_:
        col_ = at_ + len(l_[at_:]) - len(l_[at_:].lstrip())
        for l2_ in _pl[i_ + 1:_starts[n_ + 1] if n_ + 1 < len(_starts) else len(_pl)]:
            if len(l2_) > col_ - 4 and l2_[col_ - 4:].strip():
                pieces_.append(l2_[col_ - 4:].strip())
    PDF25.append({'phone_digits': ''.join(m_.groups()), 'email': _close25(''.join(pieces_))})
if len(PDF25) != len(FR25_ALL) or any(x_['phone_digits'] != re.sub(r'\D', '', y_['phone_as_printed']) for x_, y_ in zip(PDF25, FR25_ALL)):
    raise bc.BuildError("2025 agent list: the PDF's entries do not line up with the text copy's, phone for phone")
for x_, y_ in zip(PDF25, FR25_ALL):
    y_['_pdf_email'] = x_['email']
FR25_WA = [e_ for e_ in FR25_ALL if re.search(r'\bWA \d{5}', e_['mailing_address_as_printed'])]
FR25_KEYS = ('tribe_as_printed', 'agent_as_printed', 'mailing_address_as_printed', 'phone_as_printed', 'fax_as_printed', 'email_as_printed', 'fr_page')
FR25_FINGERPRINT = bc.sha_s(json.dumps([{k_: e_[k_] for k_ in FR25_KEYS} for e_ in FR25_WA], sort_keys=True, ensure_ascii=False, separators=(',', ':')))
FR25_DIFFER = [{'tribe_as_printed': e_['tribe_as_printed'], 'cell': 'e-mail', 'text_copy_prints': e_['email_as_printed'], 'pdf_prints': e_['_pdf_email']} for e_ in FR25_WA if e_['email_as_printed'] != e_['_pdf_email']]
FR25_PAGES = {str(pg_): sum(1 for e_ in FR25_WA if e_['fr_page'] == pg_) for pg_ in sorted({e_['fr_page'] for e_ in FR25_WA})}
FR25_N = {'northwest': len(FR25_ALL), 'wa': len(FR25_WA), 'no_fax': sum(1 for e_ in FR25_WA if not e_['fax_as_printed']), 'encoded': sum(1 for e_ in FR25_WA if e_['_enc']),
          'broken': sum(1 for e_ in FR25_WA if e_['_broken']), 'emails_compared': len(FR25_WA), 'emails_differ': len(FR25_DIFFER)}
if len({(e_['fr_page'], e_['tribe_as_printed']) for e_ in FR25_WA}) != len(FR25_WA):
    raise bc.BuildError('2025 agent list: two Washington entries share a page and a printed tribe name')
FREC = {}   # position in the Washington entries, in printed order -> record id
for n_, e_ in enumerate(FR25_WA):
    row_ = {'Tribe (as printed)': e_['tribe_as_printed'], 'ICWA Agent (the cell as printed)': e_['agent_as_printed'], 'Mailing Address': e_['mailing_address_as_printed'],
            'Phone': e_['phone_as_printed'], 'Fax': e_['fax_as_printed'], "E-mail In GPO's Text Copy": e_['email_as_printed'], "E-mail In GPO's PDF": e_['_pdf_email'],
            'Federal Register Page': str(e_['fr_page']), 'List': f'{FR25_CITE}, published {FR25_PUBLISHED}', 'List Status': SUPERSEDED_NOTE}
    FREC[n_] = b.record('fr_2025_designated_agent_list_state_entries_superseded', f'{FR25_CITE}, published {FR25_PUBLISHED}; {SUPERSEDED_NOTE}',
                        f"90fr30950:p{e_['fr_page']}:{e_['tribe_as_printed']}", 'federal_register_page_and_printed_tribe_name (not an official ID)', e_['tribe_as_printed'], row_, 'fr_agents_2025')
    spine_row(FREC[n_])
if len(FREC) != len(set(FREC.values())):
    raise bc.BuildError('2025 agent list: two entries gave one record')

# BIA's own listing of designated ICWA agents (key v0.5) ---------------------------------------------------
# Every row whose address state is WA is carried and printed as BIA prints it. A row stands on BIA's row number (OBJECTID) and is matched to nothing:
# not to the 2025 list above, not to IHS's list, not to any other record. No row of another state is carried. Each record holds the listing's last-edit date and the read date.
_bl = json.load(open(b.doc_paths['bia_layer'], encoding='utf-8'))
bia_rows = [f_['attributes'] for f_ in _bl['features']]
bia_info = json.load(open(b.doc_paths['bia_layer_info'], encoding='utf-8'))
bia_app, bia_wm_item, bia_lay_item = (json.load(open(b.doc_paths[k_], encoding='utf-8')) for k_ in ('bia_app_item', 'bia_webmap_item', 'bia_layer_item'))
_bt = datetime.datetime.fromtimestamp(bia_info['editingInfo']['dataLastEditDate'] / 1000, datetime.timezone.utc)
BIA_EDIT, BIA_EDIT_MIN = _bt.strftime('%Y-%m-%d'), _bt.strftime('%Y-%m-%dT%H:%MZ')
if (_bl.get('exceededTransferLimit') or json.load(open(b.doc_paths['bia_layer_count']))['count'] != len(bia_rows) or len({r_['OBJECTID'] for r_ in bia_rows}) != len(bia_rows)
        or len(json.load(open(b.doc_paths['bia_layer_geojson'], encoding='utf-8'))['features']) != len(bia_rows) or BIA_REL != 'data last edited ' + BIA_EDIT):
    raise bc.BuildError("BIA listing: the count endpoint, the JSON copy and the GeoJSON copy do not agree, or the last-edit date is not the pinned one")
_bpage = open(b.doc_paths['bia_page'], encoding='utf-8', errors='replace').read()
_bapp = re.search(r'experience\.arcgis\.com/experience/([0-9a-f]{32})', _bpage)
BIA_CHAIN = {'page_links_app': bool(_bapp) and _bapp.group(1) == bia_app['id'],
             'app_names_web_map': bia_wm_item['id'] in open(b.doc_paths['bia_app_config'], encoding='utf-8').read(),
             'web_map_names_layer': f"services1.arcgis.com/{bia_app['orgId']}/arcgis/rest/services/ICWA_Designated_Agents/FeatureServer" in open(b.doc_paths['bia_webmap'], encoding='utf-8').read(),
             'one_organization': bia_app['orgId'] == bia_lay_item['orgId'] == bia_wm_item['orgId'] and bia_lay_item['url'] == BIA_SVC,
             'app': bia_app['id'], 'app_title': bia_app['title'], 'app_owner': bia_app['owner'], 'web_map': bia_wm_item['id'], 'layer_item': bia_lay_item['id'], 'layer_owner': bia_lay_item['owner'],
             'org': bia_app['orgId'], 'access': sorted({bia_app['access'], bia_wm_item['access'], bia_lay_item['access']})}
if not (BIA_CHAIN['page_links_app'] and BIA_CHAIN['app_names_web_map'] and BIA_CHAIN['web_map_names_layer'] and BIA_CHAIN['one_organization'] and BIA_CHAIN['access'] == ['public']):
    raise bc.BuildError('BIA listing: the chain from the bia.gov page to the layer does not hold in the saved files')
_brc = [r_ for r_ in csv.reader(open(b.doc_paths['bia_receipt'], encoding='utf-8-sig', newline=''), delimiter='\t') if r_][1:]
BIA_RECEIPT_N = len(_brc)
_bia_by_name = {os.path.basename(p_): b.doc_by_key[k_] for k_, p_ in b.doc_paths.items() if k_.startswith('bia_')}
for r_ in _brc:
    if r_[2] != '200' or _bia_by_name.get(r_[0]) != r_[4].lower():
        raise bc.BuildError('BIA receipt: ' + r_[0] + ' is not a pinned file with the receipt\'s hash, or was not fetched with status 200')
BIA_PRINTED = [('Name', 'Tribe'), ('ICWA_Designated_Agent', 'Designated Agent'), ('ICWA_Contact_Title', 'Contact Title'), ('ICWA_Phone_1', 'Phone 1'), ('ICWA_Phone_2', 'Phone 2'), ('ICWA_Fax', 'Fax'),
               ('ICWA_Email_1', 'E-mail 1'), ('ICWA_Email_2', 'E-mail 2'), ('ICWA_Street_1', 'Street 1'), ('ICWA_Street_2', 'Street 2'), ('ICWA_City', 'City'), ('ICWA_State', 'State'),
               ('ICWA_Zip_Code', 'ZIP'), ('Tribe_Affiliations', 'Tribe Affiliations')]
bp = lambda v_: as_printed(v_, 'BIA listing')
_bia_wa = sorted((r_ for r_ in bia_rows if bp(r_['ICWA_State']) == STATE), key=lambda r_: r_['OBJECTID'])
if {r_['OBJECTID'] for r_ in bia_rows if bp(r_['State_Full']) == 'Washington'} != {r_['OBJECTID'] for r_ in _bia_wa}:
    raise bc.BuildError("BIA listing: the address state and BIA's State_Full field do not name the same Washington rows")
# BIA publishes the listing a second time as a table with its own row numbers: the Washington rows there must be the same rows, field for field
_btab = [f_['attributes'] for f_ in json.load(open(b.doc_paths['bia_table'], encoding='utf-8'))['features']]
_whole = lambda r_: tuple(bp(r_.get(f_)) for f_, _ in BIA_PRINTED)
BIA_TABLE_SAME = sorted(_whole(r_) for r_ in _btab if bp(r_.get('ICWA_State')) == STATE) == sorted(_whole(r_) for r_ in _bia_wa) and len(_btab) == len(bia_rows)
if not BIA_TABLE_SAME:
    raise bc.BuildError("BIA listing: the companion table does not hold the same Washington rows")
BREC, BIA_LISTED = {}, []   # BREC: row number (OBJECTID) -> record id
for r_ in _bia_wa:
    row_ = {lbl_: bp(r_[f_]) for f_, lbl_ in BIA_PRINTED}
    row_['Row Number (OBJECTID)'] = str(r_['OBJECTID'])
    row_['Listing Data Last Edited'] = BIA_EDIT
    row_['Listing Read On'] = READ
    BREC[r_['OBJECTID']] = b.record('bia_icwa_designated_agent_listing_state_rows', f"BIA's listing of designated ICWA agents, data last edited {BIA_EDIT}, read {READ}", 'bia-icwa-agents-row:' + str(r_['OBJECTID']),
                                    'bia_icwa_designated_agents_objectid', row_['Tribe'], row_, 'bia_layer')
    spine_row(BREC[r_['OBJECTID']])
    BIA_LISTED.append(row_)
BKEY = lambda x_: int(x_['Row Number (OBJECTID)'])
BIA_FILL = {f_: sum(1 for x_ in BIA_LISTED if x_[lbl_]) for f_, lbl_ in BIA_PRINTED}
BIA_FINGERPRINT = bc.sha_s(json.dumps([dict({f_: x_[lbl_] for f_, lbl_ in BIA_PRINTED}, objectid=BKEY(x_)) for x_ in BIA_LISTED], sort_keys=True, ensure_ascii=False, separators=(',', ':')))
BIA_N = {'rows': len(bia_rows), 'northwest': sum(1 for r_ in bia_rows if bp(r_['Primary_Region']) == 'Northwest'), 'wa': len(BIA_LISTED)}
if len(BREC) != len(BIA_LISTED) or len(set(BREC.values())) != len(BREC):
    raise bc.BuildError('BIA listing: the rows carried are not the rows counted')

# The list in force, read from its page pictures (key v0.6) ------------------------------------------------------------
# The Federal Register prints the entries of 91 FR 30665 as page pictures. Two pinned files hold readings of its Northwest Region table: one typed by
# Claude (an AI) while looking at the pictures, one made by a machine, cell by cell. No person has checked either. This builder reads both files, sets
# them side by side cell by cell with its own code, and carries the typed reading of the Washington entries as ADMIN records. It reads no picture itself.
# An entry stands on its page and its row on the page, and is matched to nothing: not to BIA's listing, not to the 2025 list, not to any other record.
LB = ' \u23ce '    # marks where a printed line ends inside a cell: a cell's lines are kept as lines and never joined into one
_rd = json.load(open(b.doc_paths['fr26_reading'], encoding='utf-8'))
_mc = json.load(open(b.doc_paths['fr26_cells'], encoding='utf-8'))
RD_COLS = [('tribe', 'Tribe', 'Tribe (as read)', 'Tribe (machine reading, where it differs)'),
           ('agent', 'ICWA agent (the cell)', 'ICWA Agent (the cell as read)', 'ICWA Agent (the cell; machine reading, where it differs)'),
           ('mailing_address', 'Mailing address', 'Mailing Address (as read)', 'Mailing Address (machine reading, where it differs)'),
           ('phone', 'Phone', 'Phone (as read)', 'Phone (machine reading, where it differs)'),
           ('fax', 'Fax', 'Fax (as read)', 'Fax (machine reading, where it differs)'),
           ('email', 'E-mail', 'E-mail (as read)', 'E-mail (machine reading, where it differs)')]
_pics = collections.defaultdict(list)
for l_ in img.splitlines()[2:]:
    if l_.split():
        _pics[int(l_.split()[0])].append(l_.split())
RD_PDF_PAGES = sorted({e_['pdf_page'] for e_ in _rd['washington_entries']})
_other = {(int(p_), int(r_)): st_ for p_, d_ in _rd['other_entries_state_as_read'].items() for r_, st_ in d_.items()}
_mrow = {(p_['pdf_page'], i_): r_ for p_ in _mc['pages'] for i_, r_ in enumerate(p_['table_rows'])}
_wa_at = [(e_['pdf_page'], e_['row_on_page']) for e_ in _rd['washington_entries']]
_sq = lambda lines_: ''.join(''.join(lines_).split())
if (_rd['source_pdf_sha256'] != b.doc_by_key['fr_agents'] or _rd['checked_by_a_person'] is not False or _mc['checked_by_a_person'] is not False or _rd['read_on'] != READ26
        or any(len(_pics[p_]) != 1 or _pics[p_][0][7] != '1' or _pics[p_][0][12] != '300' for p_ in RD_PDF_PAGES)):
    raise bc.BuildError('list in force: the reading is not of the pinned PDF, is not marked as unchecked, or a page is not one 300 dpi one-bit picture')
if (len(_wa_at) != len(set(_wa_at)) or _wa_at != sorted(_wa_at) or set(_wa_at) & set(_other) or 'WA' in _other.values()
        or len(_wa_at) + len(_other) != _rd['entries_in_the_table'] or sum(_rd['table_rows_per_pdf_page'].values()) - 1 != _rd['entries_in_the_table']
        or any(k_ not in _mrow or len(_mrow[k_]['cells']) != len(RD_COLS) for k_ in _wa_at)
        or any(e_['fr_page'] != frj['start_page'] - 1 + e_['pdf_page'] for e_ in _rd['washington_entries'])
        or any(not re.search(r'\bWA\s+\d{5}', ' '.join(e_['mailing_address'])) for e_ in _rd['washington_entries'])):
    raise bc.BuildError('list in force: the reading does not hold together (places, page numbers, the count of entries, or a Washington entry without WA and a ZIP code)')
RD_WA = []
for e_ in _rd['washington_entries']:
    mach_ = {c_[0]: [x_['text'].strip() for x_ in _mrow[(e_['pdf_page'], e_['row_on_page'])]['cells'][i_]['lines']] for i_, c_ in enumerate(RD_COLS)}
    RD_WA.append({'pdf_page': e_['pdf_page'], 'fr_page': e_['fr_page'], 'row': e_['row_on_page'], 'typed': {c_[0]: e_[c_[0]] for c_ in RD_COLS}, 'machine': mach_,
                  'differs': [c_[0] for c_ in RD_COLS if _sq(e_[c_[0]]) != _sq(mach_[c_[0]])]})
RD_N = {'northwest': _rd['entries_in_the_table'], 'wa': len(RD_WA), 'no_fax': sum(1 for x_ in RD_WA if not x_['typed']['fax']), 'cells': len(RD_WA) * len(RD_COLS),
        'differ': sum(len(x_['differs']) for x_ in RD_WA), 'checked_by_a_person': 0}
RD_N['same'] = RD_N['cells'] - RD_N['differ']
RD_DIFFER_BY = {c_[0]: sum(1 for x_ in RD_WA if c_[0] in x_['differs']) for c_ in RD_COLS}
RD_PAGES = {str(pg_): sum(1 for x_ in RD_WA if x_['pdf_page'] == pg_) for pg_ in RD_PDF_PAGES}
RD_FR_PAGES = [RD_WA[0]['fr_page'], RD_WA[-1]['fr_page']]
RD_FINGERPRINT = bc.sha_s(json.dumps([dict({c_[0]: x_['typed'][c_[0]] for c_ in RD_COLS}, pdf_page=x_['pdf_page'], fr_page=x_['fr_page'], row_on_page=x_['row']) for x_ in RD_WA],
                                     sort_keys=True, ensure_ascii=False, separators=(',', ':')))
RD_STREAM = 'fr_2026_designated_agent_list_state_entries_read_from_page_pictures_unchecked'
RD_REL = f"{frj['citation']}, effective {FR26_EFFECTIVE}; read from its page pictures on {READ26}; no person has checked the reading"
RD_HOW = f'typed by Claude (an AI) from the page picture on {READ26} and set beside a machine reading; not checked by a person'
RD_LBL = {c_[0]: c_[1] for c_ in RD_COLS}
NREC = {}   # position in the Washington entries, in page and row order -> record id
for n_, x_ in enumerate(RD_WA):
    row_ = {c_[2]: LB.join(x_['typed'][c_[0]]) for c_ in RD_COLS}
    row_.update({c_[3]: (LB.join(x_['machine'][c_[0]]) or '(the machine read nothing)') if c_[0] in x_['differs'] else '' for c_ in RD_COLS})
    row_.update({'Federal Register Page': str(x_['fr_page']), 'Row On The Page': str(x_['row']), 'List': f"{frj['citation']}, effective {FR26_EFFECTIVE}", 'List Status': 'in force',
                 'How Read': RD_HOW, 'Cells Where The Machine Reading Differs': ', '.join(RD_LBL[c_] for c_ in x_['differs']) or 'none'})
    NREC[n_] = b.record(RD_STREAM, RD_REL, f"91fr30665:p{x_['fr_page']}:row{x_['row']}", 'federal_register_page_and_row_on_the_page (not an official ID)', LB.join(x_['typed']['tribe']), row_, 'fr26_reading')
    spine_row(NREC[n_], 'ocr_only')
if len(set(NREC.values())) != len(RD_WA):
    raise bc.BuildError('list in force: two entries of the reading gave one record')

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
total('T09S', 'Which designated-agent list is in force', [FR26_DATES, FR25_DATES, FR26_OMITTED],
      "the 2026 notice's date line / the 2025 notice's date line / places where GPO's text copy of the 2026 notice says an image was left out",
      "the Federal Register API record and GPO's text copy of each notice; the 2025 list is the last one printed as text", ['fr_agents_meta', 'fr_agents_htm', 'fr_agents_2025'])
total('T18', f"Washington entries in the 2025 list of designated agents ({FR25_CITE}; {SUPERSEDED_NOTE})", [FR25_N['northwest'], FR25_N['wa']] + list(FR25_PAGES.values()) + [FR25_N['no_fax']],
      'entries in the Northwest Region table / Washington entries / ' + ' / '.join('on page ' + pg_ for pg_ in FR25_PAGES) + ' / Washington entries with no fax printed',
      'a Washington entry is one whose printed mailing address carries WA and a ZIP code; an entry is matched to no other record', ['fr_agents_2025'])
total('T18E', "E-mail cells of those Washington entries, in GPO's two copies of the 2025 notice", [FR25_N['encoded'], FR25_N['broken'], FR25_N['emails_compared'], FR25_N['emails_differ']],
      "obscured in the saved text copy and put back by the page's own rule / inside broken link markup / e-mail cells set beside GPO's PDF / cells where the two copies differ",
      "this builder sets the e-mail cell of each Washington entry beside the PDF's; the answer key's recount set all six cells of each entry beside the PDF's", ['fr_agents_2025', 'fr_agents_2025_pdf'])
total('T18R', 'Fingerprint of those Washington entries as printed', [len(FR25_WA), len(FR25_KEYS), FR25_FINGERPRINT], 'entries / cells per entry, with the page / sha256',
      'the entries in printed order, the six cells plus the Federal Register page, as compact sorted-key JSON in UTF-8; the answer key holds the same fingerprint', ['fr_agents_2025'])
total('T18D', 'BIA regional office printed above the Northwest table of the 2025 list', FR25_DIRECTOR, 'the line as printed', f'the text between the region heading and the table; {SUPERSEDED_NOTE}', ['fr_agents_2025'])
total('T19', "Rows in BIA's own listing of designated ICWA agents", [BIA_N['rows'], BIA_N['northwest'], BIA_N['wa'], BIA_EDIT_MIN, READ],
      'rows / Northwest Region rows / Washington rows / data last edited (UTC) / read on', "a Washington row is one whose address state, as BIA prints it, is WA; BIA's State_Full field names the same rows; a row is matched to no other record",
      ['bia_layer', 'bia_layer_info', 'bia_layer_count'])
total('T19F', "Fields BIA fills on the Washington rows", [BIA_FILL['ICWA_Designated_Agent'], BIA_FILL['ICWA_Contact_Title'], BIA_FILL['ICWA_Phone_2'], BIA_FILL['ICWA_Fax'], BIA_FILL['ICWA_Email_1'], BIA_FILL['ICWA_Email_2'], BIA_FILL['ICWA_Street_2'], BIA_FILL['Tribe_Affiliations']],
      'rows with an agent / a title / a second phone / a fax / an e-mail / a second e-mail / a second street line / tribe affiliations', 'a field is filled when it is not empty after outer spaces are removed', ['bia_layer'])
total('T19R', "Fingerprint of the Washington rows of BIA's listing as printed", [len(BIA_LISTED), len(BIA_PRINTED), BIA_FINGERPRINT], 'rows / printed fields per row / sha256',
      'the rows in row-number order, the printed fields plus the row number, as compact sorted-key JSON in UTF-8; the answer key holds the same fingerprint', ['bia_layer'])
total('T19P', "Where BIA's listing comes from", [BIA_CHAIN['app'], BIA_CHAIN['app_title'], BIA_CHAIN['org'], 'the page links the application, the application names the web map, the web map names the layer', BIA_RECEIPT_N, 'the same Washington rows' if BIA_TABLE_SAME else 'different rows'],
      "ArcGIS application the bia.gov page links / its title / its organization / the chain / files on the download receipt / BIA's companion table",
      'read from the saved page, application, web map and layer files; fetched from the cloud workspace with certificate checking on, after Alexander allowed the two hosts', ['bia_page', 'bia_app_item', 'bia_app_config', 'bia_webmap', 'bia_layer_item', 'bia_table', 'bia_receipt'])
total('T20', 'Entries of the list in force, as read from its page pictures (no person has checked the reading)', [RD_N['northwest'], RD_N['wa'], RD_N['no_fax'], FR26_EFFECTIVE, READ26],
      'Northwest Region entries / Washington entries / Washington entries with no fax printed / list effective / read on',
      'a Washington entry is one whose mailing address cell, as read, holds WA followed by a ZIP code; an entry is matched to no other record; admin only', ['fr_agents', 'fr26_reading'])
total('T20H', 'How the Washington entries of the list in force were read', [RD_N['cells'], RD_N['same'], RD_N['differ'], RD_N['checked_by_a_person']],
      'cells typed by Claude from the page pictures / cells where the machine reading has the same characters / cells where it differs, each looked at again / cells checked by a person',
      'the same characters once spaces and line breaks are taken out; this builder set the two reading files side by side itself', ['fr26_reading', 'fr26_cells'])
total('T20C', 'Cells where the machine reading differs, by column', [RD_DIFFER_BY[c_[0]] for c_ in RD_COLS], 'tribe / agent / mailing address / phone / fax / e-mail',
      'both readings are printed for these cells in the admin edition', ['fr26_reading', 'fr26_cells'])
total('T20P', 'Washington entries of the reading, by page', [RD_PAGES[k_] for k_ in sorted(RD_PAGES)], 'entries on Federal Register pages ' + ' / '.join(str(frj['start_page'] - 1 + int(k_)) for k_ in sorted(RD_PAGES)),
      'each PDF page holds one picture at 300 dpi, one bit a pixel', ['fr_agents', 'fr26_reading'])
total('T20R', 'Fingerprint of the reading of those Washington entries', [len(RD_WA), len(RD_COLS), RD_FINGERPRINT], 'entries / cells per entry / sha256',
      'the entries in page and row order, each with its PDF page, Federal Register page, row on the page and six cells as lists of printed lines, as compact sorted-key JSON in UTF-8; the answer key holds the same fingerprint', ['fr26_reading'])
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
FR_FORCE = f"{frj['citation']}"
FID['F11'] = b.finding('tribal.bia_designated_agent_listing_state_rows', '1', 'found', ['documented_anomaly'], CH,
    f"BIA's own listing of designated ICWA agents, the one bia.gov links as \"Find Agent\", has {BIA_N['rows']} rows, and {BIA_N['wa']} of them give a Washington mailing address. "
    f"Its data was last edited on {BIA_EDIT} and it was read on {READ}. Every Washington row is listed here as BIA prints it.",
    [b.law_qid('RCW 13.38.070(1)')], list(BREC.values()), len(BREC), "rows of BIA's listing (BIA row numbers)",
    [f"this is BIA's own listing, the one bia.gov links as \"Find Agent\"; its data was last edited on {BIA_EDIT} and it was read on {READ}",
     'it is a live view edited in place: the saved copy is the reference, and the listing may have changed since',
     f"Washington's law sends notice to the tribal agent as published by BIA in the Federal Register (RCW 13.38.070); the Federal Register list in force ({FR_FORCE}) prints its entries as page pictures, and nothing here says this listing and that list agree",
     "each row is printed as BIA prints it; the agent and the title are two fields in BIA's listing and are printed as two",
     'the listing is a directory: it is not a finding about any tribe, tribal program or person',
     'the 2025 Federal Register list is shown after it as a separate table; the two are not matched row to row, and no change between them is stated',
     "a row stands on BIA's row number only; no row is matched by tribe name or address to any other record"])
FID['F10'] = b.finding('tribal.fr_2025_designated_agent_list_state_entries', '1', 'found', ['documented_anomaly'], CH,
    f"The last list of designated tribal agents that the Federal Register printed as text ({FR25_CITE}, July 11, 2025) has {FR25_N['northwest']} entries in its Northwest Region table, and {FR25_N['wa']} of them give a Washington mailing address. "
    f"That list was {SUPERSEDED_NOTE}, so nothing in it says who a tribe's designated agent is today. The {FR25_N['wa']} entries are listed here as the Federal Register printed them.",
    [b.law_qid('RCW 13.38.070(1)')], list(FREC.values()), len(FREC), 'entries of the 2025 list (a superseded list)',
    [f"this is the list the Federal Register printed on July 11, 2025 ({FR25_CITE}); it was superseded on May 26, 2026 by {FR_FORCE}",
     "the list in force prints its entries as page pictures; this table is not that list, and nothing in this table says who a tribe's designated agent is today",
     f"before sending a notice, check the list in force ({FR_FORCE}) or BIA's own listing",
     'each entry is printed as the Federal Register prints it; the agent cell is not split into a name and a title',
     'the list is a directory: it is not a finding about any tribe, tribal program or person',
     'a Washington entry is one whose printed mailing address is in Washington; no entry is matched to any other record by tribe name',
     "GPO's text copy and its PDF agree on every cell but one: for one entry the PDF prints only the first part of the e-mail address; both are shown. "
     f"The answer key's recount set all six cells of each entry side by side; this builder set the {FR25_N['emails_compared']} e-mail cells side by side itself and found the same one"])
FID['F12'] = b.finding('tribal.fr_2026_designated_agent_list_state_entries_read_from_page_pictures', '1', 'candidate', ['documented_anomaly'], CH,
    f"The designated-agent list in force ({FR_FORCE}, effective May 26, 2026) prints its tables as page pictures. As read from those pictures, its Northwest Region table has {RD_N['northwest']} entries, "
    f"and {RD_N['wa']} of them give a Washington mailing address. The {RD_N['wa']} entries are listed here as read: typed by Claude, an AI, and set cell by cell beside a machine reading. No person has checked the reading.",
    [b.law_qid('RCW 13.38.070(1)')], list(NREC.values()), len(NREC), 'entries of the list in force, as read from page pictures (not checked by a person)',
    ["this is a reading of pictures: the Federal Register prints the entries of the list in force (91 FR 30665, effective May 26, 2026) as page pictures, and GPO's text copy omits them",
     'the reading was typed by Claude, an AI, looking at the pictures, and laid cell by cell against a machine reading; no person has checked it',
     f"the machine reading is the same on {RD_N['same']} of the {RD_N['cells']} cells; on the other {RD_N['differ']} the cell was looked at again, enlarged, and both readings are shown",
     'it is held in the admin edition and printed nowhere in the public edition, because it rests on a reading that no person has checked',
     'before sending a notice, check the Federal Register page itself: each entry carries its page number',
     'each cell is shown line by line as the page prints it; lines are not joined, so an address or a number that the page breaks across lines is shown on separate lines',
     'the reading is a directory: it is not a finding about any tribe, tribal program or person',
     "it is a separate table: no entry is matched by tribe name or address to BIA's listing or to the 2025 list, and nothing is said about whether they agree"],
    extra={'visibility': 'admin', 'visibility_reason': 'ocr_only'})
if FR_FORCE != '91 FR 30665' or FR26_EFFECTIVE != '2026-05-26':
    raise bc.BuildError('list in force: the citation or the effective date printed in the finding no longer fits the files')
if FR25_N['emails_differ'] != 1:
    raise bc.BuildError("2025 agent list: the sentence about the one e-mail cell that differs between GPO's copies no longer fits the files")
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
G['G06'] = b.gap('not_checkable', f"the designated-agent list in force ({FR_CITE}, effective {FR26_EFFECTIVE}): it prints its entries as page images, {FR_IMG_PAGES} of its {FR_PAGES} pages, and GPO's text copy leaves them out",
    'it is where RCW 13.38.070 says notice must be addressed', f"any public statement of what the list in force prints: its {RD_N['wa']} Washington entries were read from the pictures by Claude and by a machine, no person has checked the reading and there is no text to check it against, so the reading is held in the admin edition",
    'the Federal Register PDF (page images)')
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
G['G11'] = b.gap('not_in_files', f"each tribe's designated ICWA agent as the Federal Register list in force ({FR_FORCE}) prints it", "that list is page images, and the reading of it is unchecked and held in the admin edition; BIA's own listing is carried instead",
    'any statement that a row of the listing is what the Federal Register list in force prints', 'the Federal Register (text of the list in force is not published)')
G['G13'] = b.gap('not_in_files', "a dated release of BIA's listing of designated agents", f'the listing is a view edited in place (last edit {BIA_EDIT})',
    "any statement about when a row changed, and any statement of change between the 2025 list and the listing", 'BIA (not published)')
Gt = lambda k: f'[G:{S(G[k])}]'

# reports ----------------------------------------------------------------------------
auth_lbl = lambda n: ('RCW ' + ', '.join(AUTH[n]['rcw']) + ' (as printed)') if AUTH[n]['law'] else 'DCYF policy only'
pct = lambda n: QS[n]['pct'] or ''
synopsis = [
    '# Washington: tribal health and ICWA duties, what public records show', '',
    f"Scope: what federal and Washington law require when a Native child is in a custody case (notice to the tribe, a qualified expert witness, placement preferences, the state's own monitoring), what Washington's child welfare agency (DCYF) found when it reviewed its own cases in 2025, what CMS records show about IHS and tribal hospitals, and what IHS's own facility list shows for Washington. {D('statewide')} {D('rcw')} {D('hgi')} {D('ihs_layer')}",
    f"Sources: DCYF's 2025 Indian Child Welfare case review and reviewer's guide, chapter 13.38 RCW, 25 U.S.C. chapter 21, 25 CFR part 23, the Federal Register lists, BIA's own listing of designated agents, two CMS hospital files, HCA's tribal clinic map and IHS's facility list (the live list and its 2023 Excel file), each fingerprinted in report 01. {D('guide')} {D('cfr')} {D('usc')} {D('bia_layer')} {D('ihs_layer')} {D('ihs_2023')}",
    f"Method: public federal and state records only, never tribal-internal data; each DCYF measure is labeled law or DCYF policy; counts are printed as DCYF prints them; no child, parent or family is named; IHS's list is printed as IHS prints it, with the contact it gives for each row; a designated agent is named only as BIA's listing or the Federal Register prints the name, with the source and its date; no finding is made about any tribe's own program. {D('statewide')} {D('ihs_layer')} {D('bia_layer')}", '',
    '## At a glance', '',
    f"- DCYF reviewed {T['T01'][0]} randomly chosen cases ({T['T01'][1]} CPS and CPS/FAR, {T['T01'][2]} CFWS) for practice from July 1, 2024. {R(SREC['Statewide'])}",
    f"- Notice: the child's tribe was given ICWA notice before the fact-finding, guardianship or termination hearing in {xy(21)} cases. {F('F01')}",
    f"- Qualified expert witness: one was appointed for the 30-day shelter care hearing in {xy(24)} cases. {F('F02')}",
    f"- Placement: Washington's placement preferences were followed in {xy(28)} cases where the tribe was not involved, and the tribe's own preference in {xy(27)}. {F('F03')}",
    f"- Monitoring: DCYF names reviews in {', '.join(map(str, YEARS))}, and says the 2025 results are not comparable to earlier ones. {F('F04')}",
    f"- Washington has no IHS or tribal hospital certified by CMS; its IHS, tribal and urban Indian health sites are clinics. {F('F06')}",
    f"- IHS's own facility list has {IHS_WA['rows']} active Washington rows ({IHS_WA['ids']} facility IDs) and no hospital. All {len(IHS_LISTED)} are listed here as IHS prints them, with address, hours, phone and contact: {IHS_RUN['Tribal']} run by a tribe, {IHS_RUN['IHS']} by IHS, {IHS_RUN['Urban']} by an urban Indian organization, and {IHS_RUN['fields disagree']} where IHS's fields disagree. {F('F08')}",
    f"- Designated ICWA agents: BIA's own listing has {BIA_N['wa']} rows with a Washington mailing address (data last edited {BIA_EDIT}, read {READ}). Each is listed here as BIA prints it, with the agent, title, address, phone and e-mail. {F('F11')}",
    f"- The last designated-agent list the Federal Register printed as text ({FR25_CITE}, July 11, 2025) was {SUPERSEDED_NOTE}. Its {FR25_N['wa']} Washington entries are listed after BIA's listing, as printed and labeled superseded. The two tables are not matched to each other. {F('F10')}", '',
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
    f"- The operator types on HCA's clinic map, read by eye, and those labels set beside IHS's list by place name only. {F('F06A')}",
    f"- The {RD_N['wa']} Washington entries of the designated-agent list in force ({FR_FORCE}), as read from its page pictures by Claude and by a machine. No person has checked the reading. {F('F12')}", '',
    "## What public files can't show", '',
    f"- No public file links an IHS facility ID to a CMS Certification Number or an NPI, so no IHS, tribal or urban site is joined to a CMS or provider file. {Gt('G08')}",
    f"- IHS publishes no dated release of its live list, so nothing here says when a row changed; the live list and the 2023 file are two sets of counts. {Gt('G09')}",
    f"- Court records hold what notice was sent and what each court found; they are not public and are never pulled. {Gt('G04')}",
    f"- National ICWA case data starts with children entering care on or after October 1, 2028. {Gt('G03')}",
    f"- DCYF's earlier review reports are not held. {Gt('G05')}",
    f"- The designated-agent list in force ({FR_FORCE}) prints its entries as page images ({FR_IMG_PAGES} of its {FR_PAGES} pages), and GPO's text copy leaves them out. A reading of its Washington entries, which no person has checked, is held in the admin edition; the public edition prints none of it. {Gt('G06')}",
    f"- So no row here is shown as what the Federal Register list in force prints. BIA's own listing is carried instead, and Washington's law points to the Federal Register list. {Gt('G11')}",
    f"- BIA publishes no dated release of its listing, so nothing here says when a row was edited, and the 2025 list and the listing are not compared. {Gt('G13')}",
    f"- No finding is made here about a tribal government's own program; any such finding goes to Alexander first. The clinic list itself is public. {Gt('G07')}",
    f"- The officers and board members of the {len(IHS_URBAN_ORGS)} urban Indian organizations are not pulled yet. {Gt('G10')}",
    f"- HRSA data on urban Indian health programs was not pulled. {Gt('G02')}", '',
    '## Changed since the last version', '',
    f"- Version 5 read no entry of the designated-agent list in force, because the Federal Register prints it as page pictures. This version adds a reading of those pictures for the Washington entries, in the admin edition only. No person has checked the reading, so the public edition prints none of it. {D('fr_agents')} {Gt('G06')}",
    f"- The reading: {RD_N['wa']} entries and {RD_N['cells']} cells, typed by Claude, an AI, and set beside a machine reading, which has the same characters in {RD_N['same']} cells. Both readings are shown for the other {RD_N['differ']}. {D('fr26_reading')} {D('fr26_cells')} {F('F12')}",
    f"- Every figure, finding and row of version 5 is carried as it was. The lines that said the list in force is not read now say that an unchecked reading is held in the admin edition. {D('statewide')} {Gt('G06')} {Gt('G11')}", '',
    '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Value | Unit | How counted | Source {D('statewide')} |", '|---|---|---|---|---|']
for t in b.totals:
    # a total drawn from admin-only records cites those records, so the public edition holds the row with them; the rows on the reading of the
    # list in force (T20...) cite the admin finding built on it, for the same reason
    held_recs = ' '.join(R(x) for x in sorted({'T07': list(MREC.values()), 'T08': list(LREC.values())}.get(t['id'], [])))
    rec.append(f"| {t['what']} | {bc.fmtv(t['value']) if not (isinstance(t['value'], list) and any(isinstance(v, list) for v in t['value'])) else ' / '.join(', '.join(map(str, v)) or 'none' if isinstance(v, list) else str(v) for v in t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'])}{' ' + held_recs if held_recs else ''}{' ' + F('F12') if t['id'].startswith('T20') else ''} |")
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
rec += ['', '## The designated-agent sources, side by side', '',
        f"_Three sources, each with its own date. The counts below are of different sources; they are not a comparison of what the sources say, and no row of one is matched to a row of another. {D('bia_layer')} {D('fr_agents_2025')} {D('fr_agents')}_", '',
        f"| Source | What it is | Its date | Washington rows or entries carried | Source {D('bia_layer')} {D('fr_agents_2025')} {D('fr_agents')} |", '|---|---|---|---|---|',
        f"| BIA's own listing (\"Find Agent\" on bia.gov) | a live view edited in place | data last edited {BIA_EDIT}, read {READ} | {BIA_N['wa']} rows, as BIA prints them | {D('bia_layer')} {F('F11')} |",
        f"| {FR25_CITE} (the 2025 list) | the last list the Federal Register printed as text | published {FR25_PUBLISHED}; {SUPERSEDED_NOTE} | {FR25_N['wa']} entries, as printed and labeled superseded | {D('fr_agents_2025')} {D('fr_agents_2025_pdf')} {F('F10')} |",
        f"| {FR_FORCE} (the list in force) | the list RCW 13.38.070 points to; its entries are page images | effective {FR26_EFFECTIVE} | none in the public edition: a reading of its Washington entries, which no person has checked, is held in the admin edition | {D('fr_agents')} {D('fr_agents_htm')} {Gt('G06')} |",
        f"| {FR_FORCE} (the list in force), as read from its page pictures | a reading typed by Claude, an AI, and set beside a machine reading; no person has checked it | read {READ26} | {RD_N['wa']} entries, as read; admin edition only | {D('fr_agents')} {D('fr26_reading')} {D('fr26_cells')} {F('F12')} |",
        '', f"- The 2026 notice's date line: \"{FR26_DATES}\" {D('fr_agents_meta')} {D('fr_agents_htm')}",
        f"- The 2026 notice on BIA's website: \"{FR26_SITE}\". {D('fr_agents_htm')}",
        f"- The 2025 notice's date line: \"{FR25_DATES}\" {D('fr_agents_2025')}",
        f"- GPO's text copy of the 2026 notice says an image was left out in {FR26_OMITTED} places, and its PDF has {FR_IMG_PAGES} image pages among {FR_PAGES}. {D('fr_agents_htm')} {D('fr_agents')}"]
rec += ['', '## Which edition prints what', '',
        f"- Public by default. An item is admin when it rests on a single piece of evidence: a single case ({', '.join(SINGLE_LIST)}), one read-only snapshot of Luminari's own directory, or a map colour read by eye. A reading of page pictures that no person has checked is admin for the same reason. {F('F02A')} {F('F05')} {F('F06A')}",
        f"- No finding about a tribal government's own program is made in this version; any such finding goes to Alexander first (decision of 2026-12-21 09:55 UTC). The clinic list is a directory and is public. {Gt('G07')}",
        f"- No figure from DCYF's table of children by tribe is carried in any file of this bundle ({T['T01T'][1]} of its {T['T01T'][0]} rows hold 1 to 3 children). {D('statewide')}",
        f"- Every active Washington row of IHS's facility list is carried and printed in both editions as IHS prints it ({len(IHS_LISTED)} rows, {len(IHS_PRINTED)} fields each). Only outer spaces and line breaks inside a value are removed; spelling is untouched and an empty field stays empty. {F('F08')}",
        f"- The contact name, phone, fax and e-mail IHS prints on a Washington row are printed as contacts named in a government list (Alexander, 2026-12-21 09:13 UTC). No row or contact of another state is carried. {D('ihs_layer')}",
        f"- Who runs a site is stated only from IHS's three operator fields for that row, never from a name, the tribal entity field or an e-mail address. {F('F08')}",
        f"- Every Washington row of BIA's listing of designated agents is carried and printed in both editions as BIA prints it ({len(BIA_LISTED)} rows, {len(BIA_PRINTED)} fields each), with the listing's last-edit date ({BIA_EDIT}) and the date it was read ({READ}). No row of another state is carried. {F('F11')}",
        f"- Every Washington entry of the 2025 Federal Register list ({FR25_N['wa']}) is printed in both editions as the Federal Register printed it and labeled superseded. A designated agent's name appears only as one of these two government sources prints it. {F('F10')}",
        f"- No row of the listing and no entry of the 2025 list is matched to the other, to a row of IHS's list, to a DCYF figure or to any other record. The two tables stand one after the other and nothing is said about any difference between them. {F('F11')} {F('F10')}",
        f"- The reading of the list in force ({RD_N['wa']} Washington entries, {len(RD_COLS)} cells each) is printed in the admin edition only, each cell line by line as read, with its Federal Register page and the words that say it was read from page pictures and that no person has checked it. Where the machine reading differs, both are printed. No entry of another state is carried. {F('F12')}",
        f"- No entry of the reading is matched to a row of BIA's listing, to an entry of the 2025 list or to any other record, and nothing is said about whether they agree. {F('F12')}",
        '', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    size = os.path.getsize(next(pth for k_, pth in b.doc_paths.items() if b.doc_by_key[k_] == d_['doc_id']))
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; {d_['release']}; {d_['source_url']}; {size:,} bytes; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")

FT = [('F01', "Notice to the child's tribe"), ('F02', 'Qualified expert witness'), ('F02A', 'Qualified expert witness for guardianship and termination hearings (admin: a single case)'),
      ('F03', 'Placement preferences'), ('F04', "DCYF's own duty to review and monitor"), ('F04B', "Where DCYF's 2025 tables do not add up"),
      ('F05', "Luminari's own ICWA routing for Washington (admin: platform correction)"), ('F06', 'Washington has no CMS-certified IHS or tribal hospital'),
      ('F06A', "Operator types on HCA's clinic map (admin: read by eye)"),
      ('F08', "Washington sites in IHS's own facility list"),
      ('F09', "Where IHS's facility list disagrees with itself about who runs a site"),
      ('F11', "Washington rows in BIA's own current listing of designated ICWA agents"),
      ('F10', "Washington entries in the 2025 Federal Register list of designated agents (superseded on 2026-05-26)"),
      ('F12', "Washington entries of the designated-agent list in force, as read from its page pictures (admin: no person has checked the reading)")]
fx = {f['finding_id']: f for f in b.findings}
KN = {'documented_anomaly': 'Documented anomaly', 'documented_contradiction': 'Record set against a stated rule', 'accountability_gap': 'A rule names a step and the files show no sign of it'}
DUTY = {'F01': 'Washington State Department of Children, Youth, and Families (DCYF)', 'F02': 'DCYF', 'F02A': 'DCYF', 'F03': 'DCYF', 'F04': 'DCYF', 'F04B': 'DCYF (as author of the report)',
        'F05': 'Luminari (Lighthouse resource directory)', 'F06': 'none: a fact about the record', 'F06A': 'none: a fact about the record',
        'F08': 'none: a fact about the record', 'F09': 'Indian Health Service (as author of the record)', 'F10': 'none: a fact about the record', 'F11': 'none: a fact about the record', 'F12': 'none: a fact about the record'}
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {D('statewide')} |", '|---|---|---|---|---|---|']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"| {title} | {f['count']} {f['count_unit']} | {f['status']} | {', '.join(KN[x] for x in f['kinds'])} | {DUTY[k]} | {F(k)} |")
fin += ['', '## How each label is given', '']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"- {title}: kind, {f['label_rule']['kind']}; status {f['status']}, {f['label_rule']['status']}. {F(k)}")
LAWS = {'F01': ['RCW 13.38.070(1)', 'RCW 13.38.070(1), ten days', '25 U.S.C. 1912(a)', '25 CFR 23.11(a)'], 'F02': ['RCW 13.38.130(2)', 'RCW 13.38.130(4)(a)', '25 U.S.C. 1912(e)', '25 CFR 23.122(a)'],
        'F02A': ['RCW 13.38.130(2)'], 'F03': ['RCW 13.38.180(2)', 'RCW 13.38.180(4)', '25 U.S.C. 1915(c)'], 'F04': ['RCW 13.38.190(1)'], 'F05': ['25 CFR 23.11(a)', '25 CFR 23.11(b)(11)'],
        'F10': ['RCW 13.38.070(1)'], 'F11': ['RCW 13.38.070(1)'], 'F12': ['RCW 13.38.070(1)']}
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
BIA_DATES = f"data last edited {BIA_EDIT}, read {READ}"
BIA_NOTE = (f"_BIA's own listing, {BIA_DATES}. Each row stands on BIA's row number (OBJECTID) and is matched to no other record. Every value is printed as BIA prints it, so an empty cell is an empty field. "
            f"It is a live view edited in place: the saved copy is the reference, and the listing may have changed since. Washington's law points to the Federal Register list ({FR_FORCE}), whose entries are page images, "
            f"so nothing here says the listing and that list agree. This is a directory, not a finding about any tribe, tribal program or person. {D('bia_layer')} {F('F11')}_")
fin += head('F11', FT[11][1])
fin += ['', f"### The designated agent of each row, as BIA's listing prints it ({BIA_DATES})", '', BIA_NOTE, '',
        f"_The agent and the title are two fields in BIA's listing and are printed as two. {D('bia_layer')} {F('F11')}_", '',
        f"| Row | Tribe | Designated agent | Contact title | Tribe affiliations | Record {F('F11')} |", '|---|---|---|---|---|---|']
for x_ in BIA_LISTED:
    fin.append(f"| {x_['Row Number (OBJECTID)']} | {x_['Tribe']} | {x_['Designated Agent']} | {x_['Contact Title']} | {x_['Tribe Affiliations']} | {R(BREC[BKEY(x_)])} {F('F11')} |")
fin += ['', f"### The mailing address BIA's listing prints for each row ({BIA_DATES})", '', BIA_NOTE, '',
        f"| Row | Tribe | Street 1 | Street 2 | City | State | ZIP | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|']
for x_ in BIA_LISTED:
    fin.append(f"| {x_['Row Number (OBJECTID)']} | {x_['Tribe']} | {x_['Street 1']} | {x_['Street 2']} | {x_['City']} | {x_['State']} | {x_['ZIP']} | {R(BREC[BKEY(x_)])} {F('F11')} |")
fin += ['', f"### The phones, fax and e-mail addresses BIA's listing prints for each row ({BIA_DATES})", '', BIA_NOTE, '',
        f"| Row | Tribe | Phone 1 | Phone 2 | Fax | E-mail 1 | E-mail 2 | Record {F('F11')} |", '|---|---|---|---|---|---|---|---|']
for x_ in BIA_LISTED:
    fin.append(f"| {x_['Row Number (OBJECTID)']} | {x_['Tribe']} | {x_['Phone 1']} | {x_['Phone 2']} | {x_['Fax']} | {x_['E-mail 1']} | {x_['E-mail 2']} | {R(BREC[BKEY(x_)])} {F('F11')} |")
fin += ['', f"- Where the listing comes from: BIA's Indian Child Welfare Act page on www.bia.gov links an application titled \"{BIA_CHAIN['app_title']}\"; the application names a web map and the web map names the layer \"{bia_lay_item['title']}\", all in one ArcGIS organization and all public. {D('bia_page')} {D('bia_app_item')} {D('bia_app_config')} {D('bia_webmap')} {D('bia_layer_item')} {F('F11')}",
        f"- The layer's count endpoint, its JSON copy and its GeoJSON copy agree on {BIA_N['rows']} rows. BIA also publishes the listing as a table with its own row numbers, and its Washington rows are the same {BIA_N['wa']} rows, field for field. {D('bia_layer_count')} {D('bia_layer')} {D('bia_layer_geojson')} {D('bia_table')} {F('F11')}",
        f"- The 2026 Federal Register notice says of this listing: \"{FR26_SITE}\". {D('fr_agents_htm')} {F('F11')}"]
fin += tail('F11')
FR25_NOTE = (f"_This is the list the Federal Register printed on July 11, 2025 ({FR25_CITE}). It was {SUPERSEDED_NOTE}, whose entries are page images. This table is not that list, so nothing in this table says who a tribe's designated agent is today. "
             f"Before sending a notice, check the list in force ({FR_FORCE}) or BIA's own listing. Each cell is printed as the Federal Register printed it. An entry is named by the tribe name as printed and its page, and is matched to no other record. "
             f"This is a directory, not a finding about any tribe, tribal program or person. {D('fr_agents_2025')} {F('F10')}_")
fin += head('F10', FT[12][1])
fin += ['', f"### The agent cell of each entry, as the Federal Register printed it on {FR25_PUBLISHED} (list {SUPERSEDED_NOTE})", '', FR25_NOTE, '',
        f"_The agent cell is printed whole: it is not split into a name and a title. {D('fr_agents_2025')} {F('F10')}_", '',
        f"| Tribe | ICWA agent (the cell as printed) | Federal Register page | List status | Record {F('F10')} |", '|---|---|---|---|---|']
for n_, e_ in enumerate(FR25_WA):
    fin.append(f"| {e_['tribe_as_printed']} | {e_['agent_as_printed']} | {e_['fr_page']} | superseded {FR26_EFFECTIVE} | {R(FREC[n_])} {F('F10')} |")
fin += ['', f"### The mailing address, phone, fax and e-mail of each entry, as the Federal Register printed them on {FR25_PUBLISHED} (list {SUPERSEDED_NOTE})", '', FR25_NOTE, '',
        f"_GPO publishes the notice twice, as text and as a PDF. The e-mail cell is shown from both. An empty fax cell is an entry for which the list prints no fax number. {D('fr_agents_2025')} {D('fr_agents_2025_pdf')} {F('F10')}_", '',
        f"| Tribe | Mailing address | Phone | Fax | E-mail in GPO's text copy | E-mail in GPO's PDF | List status | Record {F('F10')} |", '|---|---|---|---|---|---|---|---|']
for n_, e_ in enumerate(FR25_WA):
    fin.append(f"| {e_['tribe_as_printed']} | {e_['mailing_address_as_printed']} | {e_['phone_as_printed']} | {e_['fax_as_printed']} | {e_['email_as_printed']} | {e_['_pdf_email']} | superseded {FR26_EFFECTIVE} | {R(FREC[n_])} {F('F10')} |")
fin.append('')
for x_ in FR25_DIFFER:
    n_ = next(i_ for i_, e_ in enumerate(FR25_WA) if e_['tribe_as_printed'] == x_['tribe_as_printed'])
    fin.append(f"- In this superseded list, GPO's two copies print one e-mail cell differently: for one entry on page {FR25_WA[n_]['fr_page']} the text copy prints {x_['text_copy_prints']} and the PDF prints {x_['pdf_prints']}. Both are shown in the table above; neither is called the right one. {R(FREC[n_])} {D('fr_agents_2025')} {D('fr_agents_2025_pdf')} {F('F10')}")
fin += [f"- In the saved text copy, {FR25_N['encoded']} of the {FR25_N['wa']} e-mail addresses of this superseded list stand in the page's own obscured form and are put back by the page's own rule, and {FR25_N['broken']} stands inside broken link markup; all {FR25_N['emails_compared']} were set beside GPO's PDF, which prints them plainly. {D('fr_agents_2025')} {D('fr_agents_2025_pdf')} {F('F10')}",
        f"- Above its Northwest table this superseded list prints the BIA regional office: \"{FR25_DIRECTOR}\" {D('fr_agents_2025')} {F('F10')}"]
fin += tail('F10')
RD_MARK = LB.strip()
RD_NOTE = (f"_Admin only. This is a reading of page pictures, and no person has checked it. The Federal Register prints the entries of the list in force ({FR_FORCE}, effective {FR26_EFFECTIVE}) as page pictures. "
           f"Each cell below was typed by Claude, an AI, while looking at the picture, and set beside a machine reading of the same cell. Before sending a notice, check the Federal Register page itself: its number is printed with each entry. "
           f"The mark {RD_MARK} shows where a printed line ends; lines are not joined. An entry stands on its page and its row on the page, and is matched to no other record. "
           f"This is a directory, not a finding about any tribe, tribal program or person. {D('fr_agents')} {D('fr26_reading')} {D('fr26_cells')} {F('F12')}_")
fin += head('F12', FT[13][1])
fin += ['', '### How the entries were read', '', RD_NOTE, '',
        f"- Each PDF page of the notice holds one picture (300 dpi, one bit a pixel). The Northwest Region table is on Federal Register pages {RD_FR_PAGES[0]} to {RD_FR_PAGES[1]}: a header row and {RD_N['northwest']} entries, as read. {RD_N['wa']} entries give a Washington mailing address, as read, and {RD_N['no_fax']} of those print no fax number. {D('fr_agents')} {D('fr26_reading')} {F('F12')}",
        f"- {RD_N['cells']} cells were typed. The machine reading of the same cell has the same characters, once spaces and line breaks are taken out, in {RD_N['same']}. It differs in {RD_N['differ']}: {', '.join(str(RD_DIFFER_BY[c_[0]]) + ' ' + c_[1].lower() + ' cells' for c_ in RD_COLS if RD_DIFFER_BY[c_[0]])}. Those cells were looked at again, enlarged, and the typed reading was kept. Both readings are printed for them below. {D('fr26_reading')} {D('fr26_cells')} {F('F12')}",
        f"- {RD_N['checked_by_a_person']} cells have been checked by a person. Both machine readings come from one engine; a second engine could not be installed. {D('fr26_cells')} {D('fr26_pages')} {F('F12')}",
        f"- What the checks can show: this bundle carries the typed reading unchanged, and a second count by other means finds the same {RD_N['wa']} Washington entries on the same pages. What they cannot show: that the reading is right. Only a person reading the Federal Register pages can. {D('fr26_pages')} {F('F12')}",
        f"- Rows of a page are counted from 0 at the top. On page {RD_FR_PAGES[0]} row 0 is the table's header row. In the right-hand column, 'same' means the machine reading has the same characters as the typed one. An empty typed cell is a cell where the page prints nothing. {D('fr26_reading')} {F('F12')}"]
for n_, x_ in enumerate(RD_WA):
    fin += ['', f"### Federal Register page {x_['fr_page']}, row {x_['row']}: as read from the page picture (list in force; no person has checked this reading)", '',
            f"| Cell | As typed from the page picture of Federal Register page {x_['fr_page']} (not checked by a person) | Machine reading, where it differs | Record {F('F12')} |", '|---|---|---|---|']
    f_ = b.rec_by_id[NREC[n_]]['fields']
    for c_ in RD_COLS:
        fin.append(f"| {c_[1]} | {f_[c_[2]]} | {f_[c_[3]] or 'same'} | {R(NREC[n_])} {F('F12')} |")
fin += tail('F12')

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for gk in sorted(G):
    g = next(x for x in b.gaps if x['gap_id'] == G[gk])
    gap.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {g['blocks']}. Usually from: {g['where_it_usually_comes_from']}." + (f" Flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" {Gt(gk)}")
gap += ['', '## Changed since version 5', '',
        f"- Version 5 read no entry of the designated-agent list in force. This version carries a reading of its {RD_N['wa']} Washington entries, made from the page pictures by Claude and by a machine, in the admin edition only. No person has checked it. Nothing else in the record changed. {Gt('G06')}",
        f"- The line on the list in force now says that an unchecked reading is held in the admin edition, and that it holds back any public statement of what that list prints. The line on agents by name says the same. {Gt('G06')} {Gt('G11')}",
        f"- The reading is listed in report 02 with both readings of every cell where they differ. {F('F12')}"]
gap += ['', '## Changed since version 4', '',
        f"- Version 4 named no designated ICWA agent. This version carries the {BIA_N['wa']} Washington rows of BIA's own listing and, after it, the {FR25_N['wa']} Washington entries of the 2025 Federal Register list, labeled superseded. Nothing else in the record changed. {F('F11')} {F('F10')}",
        f"- In version 5 the line on the designated-agent list in force said that it was not read, and the line on agents by name said what is carried instead. One line was new: BIA publishes no dated release of its listing. {Gt('G06')} {Gt('G11')} {Gt('G13')}",
        '', '## Closed since version 4', '',
        f"- BIA's own listing of designated agents (named as not fetched in answer key v0.4, between versions 4 and 5): fetched on 2026-12-21 from the cloud workspace with certificate checking on, after Alexander allowed www.arcgis.com and services1.arcgis.com. {BIA_RECEIPT_N} files were saved with a receipt line each (address, status, size, sha256, time). {D('bia_receipt')}"]
gap += ['', '## Changed since version 3', '',
        f"- Version 3 held the {IHS_WA['any_tribal']} Washington rows of IHS's list that an operator field marks as tribal (counted, never listed) and every contact, under Alexander's decision of 2026-12-21 03:27 UTC as this lane read it. His decisions of 08:59, 09:13 and 09:55 UTC the same day narrowed the hold to findings about a tribal government's own program: the list is now printed in full. {D('ihs_layer')} {Gt('G07')}"]
gap += ['', '## Closed since version 2', '',
        f"- The IHS facility list (named as missing in versions 1 and 2): fetched on 2026-12-21 on Alexander's computer with certificate checking on, because the cloud proxy rejects www.ihs.gov's certificate chain. {RECEIPT_N} files were saved with a receipt line each (address, status, time, size, sha256); the ones this bundle reads are fingerprinted in report 01. {D('ihs_receipt')}"]
gap += ['', '## Conflicts between documents', '',
        f"- None recorded between two documents. The mismatches inside DCYF's own report are a finding, not a conflict between documents. {F('F04B')}",
        f"- IHS's live list and its 2023 Excel file give different counts for Washington. They are two files with different dates and row rules, printed side by side in report 01, and not treated as a conflict or as a change over time. {D('ihs_layer')} {D('ihs_2023')}",
        f"- BIA's listing and the 2025 Federal Register list are two sources with different dates. They are printed one after the other and are not compared, so no conflict between them is recorded and no difference is stated. {D('bia_layer')} {D('fr_agents_2025')}",
        f"- GPO's two copies of the 2025 notice print one e-mail cell differently. That is shown with the entry, both ways. {D('fr_agents_2025')} {D('fr_agents_2025_pdf')} {F('F10')}",
        f"- The typed reading and the machine reading of the list in force differ in {RD_N['differ']} cells. That is two readings of one page, not a conflict between documents; both are shown with the entry. {F('F12')}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address and sha256; the same {len(DOCS)} files are fingerprinted in the key folder's pinned_inputs_packet_v6_sha256.txt. The IHS download ({N_IHS_DOCS} of them and the other files of its receipt) is also in pinned_inputs_ihs_sha256.txt, and the BIA download in pinned_inputs_bia_agents_sha256.txt. {D('statewide')} {D('ihs_receipt')} {D('bia_receipt')}",
      f"- The answer key (WA_TRIBAL_HEALTH_ICWA_KEY v0.6) and its recounts were committed before the builder did what they cover: v0.1 before any builder code, v0.2 (IHS's list) before the builder read that list, v0.3 (every Washington row public, with its contact) before the builder printed a tribally marked row or a contact, v0.4 (the 2025 Federal Register list) and v0.5 (BIA's listing) before the builder read either, v0.6 (the reading of the list in force) before the builder read the reading. The recounts read the same files with their own code. {D('statewide')} {D('ihs_layer_geojson')} {D('bia_layer_geojson')}",
      f"- BIA's listing: each of the {len(BIA_LISTED)} rows can be looked up by its row number (OBJECTID) in the pinned layer file; the printed fields are {', '.join(f_ for f_, _ in BIA_PRINTED)}. The rows as printed have one fingerprint, {BIA_FINGERPRINT}, which the answer key also holds. {D('bia_layer')}",
      f"- The 2025 Federal Register list: each of the {FR25_N['wa']} entries is in the Northwest Region table of {FR25_CITE}, on the page printed beside it. The entries as printed have one fingerprint, {FR25_FINGERPRINT}, which the answer key also holds. {D('fr_agents_2025')} {D('fr_agents_2025_pdf')}",
      f"- The reading of the list in force: each of the {RD_N['wa']} entries can be set beside the picture of its page in the pinned PDF of {FR_FORCE} (PDF page = Federal Register page minus {frj['start_page'] - 1}), row by row from the top. The reading has one fingerprint, {RD_FINGERPRINT}, which the answer key also holds. The key and this bundle take the cells from the same reading file, so the fingerprint shows the reading was carried unchanged, not that it is right. {D('fr_agents')} {D('fr26_reading')} {F('F12')}",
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
    'key': 'WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json',
    'finding_key_map': {'F01': 'F01', 'F02': 'F02', 'F02A': 'F02 (admin part: Question 26)', 'F03': 'F03', 'F04': 'F04', 'F04B': 'F04 (table mismatches)', 'F05': 'F05', 'F06': 'F06', 'F06A': 'F06 (admin part: HCA map colours, and the labels beside IHS rows by place name only)', 'F08': 'F08', 'F09': 'F09', 'F10': 'F10', 'F11': 'F11', 'F12': 'F12 (admin: a reading of page pictures that no person has checked)'},
    'finding_ids': FID,
    'decided': "Alexander, 2026-12-21: 03:27 UTC (decision card) scope approved, federal and state duty-holders public; 08:59 UTC only the Recognition cards wait for a tribal council, the rest of the tribal material is public; 09:13 UTC names a government document prints are not hidden; 09:55 UTC (decision card) 'List clinics; findings ask first': all Washington rows of IHS's list are public, and a finding about a tribe's own program comes to him first; 11:58 UTC (approval cards) allowed www.arcgis.com and services1.arcgis.com so that BIA's public listing of designated ICWA agents could be read. "
               "Coordinator, 2026-12-22 12:35 UTC, under Alexander's rule that reversible steps on the recommended option go ahead: the list in force is read from its page pictures into the admin edition only, answer key first; Alexander was told at 12:37 UTC and can reverse it.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (here: single-case cells, one snapshot of Luminari's own directory, map colours read by eye), reason single_record (Alexander, 2026-12-19 09:21 UTC). A question's regional row is held from the public edition when one of its regions is a single case. Every active Washington row of IHS's list is public, with the contact IHS prints. Every Washington row of BIA's listing of designated agents and every Washington entry of the 2025 Federal Register list is public, printed as its source prints it and labeled with the source and its date. No finding about a tribal government's own program is made without Alexander's word. The reading of the Federal Register list in force, made from its page pictures and checked by no person, is admin (reason ocr_only: the nearest of the format's three reasons; the reading was typed by an AI and set beside a machine reading).",
    'table_mismatches': MISMATCH, 'appendix_b_check': APX_CHECK, 'single_case_cells': SINGLE_LIST,
    'supersedes': SUPERSEDES, 'supersedes_detail': SUPERSEDES_DETAIL,
    'ihs_list': {'listing_rule': "every active Washington row is carried and printed as IHS prints it, whoever runs the site; 'run by' is what ITU_CODE, OPERATED_BY and LOCATION_TYPE all say, else 'fields disagree'",
                 'contact_fields': 'printed as IHS prints them, for the Washington rows only', 'printed_fields': [f_ for f_, _ in IHS_PRINTED], 'field_labels': dict(IHS_PRINTED),
                 'print_rule': 'only outer spaces and line breaks inside a value are removed', 'rows': len(IHS_LISTED), 'rows_fingerprint_sha256': IHS_ROWS_FINGERPRINT, 'run_by': IHS_RUN,
                 'contact': IHS_CONTACT, 'urban_indian_organizations': IHS_URBAN_ORGS, 'data_last_edited': IHS_EDIT, 'chain': CHAIN, 'receipt_rows': RECEIPT_N,
                 'hca_labels_beside_ihs_rows_name_only': HCA_BESIDE},
    'agent_lists': {
        'rule': "two sources printed one after the other: BIA's own listing first, the superseded 2025 Federal Register list after it; no row of one is matched to the other or to any other record, no change between them is stated, and neither is presented as the Federal Register list in force; from version 6 the admin edition also holds a reading of the list in force as a third, separate table, matched to nothing",
        'list_in_force': {'citation': FR_CITE, 'dates_as_printed': FR26_DATES, 'effective_on': FR26_EFFECTIVE, 'pdf_pages': FR_PAGES, 'image_pages': FR_IMG_PAGES, 'text_copy_omitted_images': FR26_OMITTED,
                          'read': 'from its page pictures, Washington entries only, for the admin edition only; no person has checked the reading', 'what_it_says_of_bias_listing': FR26_SITE,
                          'reading': {'edition': 'admin only', 'read_on': READ26, 'typed_by': 'Claude (an AI), looking at the page pictures', 'machine_reading': _mc['engine'], 'checked_by_a_person': False,
                                      'northwest_region_entries': RD_N['northwest'], 'washington_entries': RD_N['wa'], 'washington_rule': 'an entry whose mailing address cell, as read, holds WA followed by a ZIP code',
                                      'entries_on_pdf_page': RD_PAGES, 'federal_register_pages': RD_FR_PAGES, 'entries_with_no_fax_printed': RD_N['no_fax'], 'cells': RD_N['cells'],
                                      'cells_where_the_machine_reading_has_the_same_characters': RD_N['same'], 'cells_where_it_differs': RD_N['differ'], 'cells_where_it_differs_by_column': RD_DIFFER_BY,
                                      'printed_fields': [c_[0] for c_ in RD_COLS], 'field_labels': {c_[0]: c_[2] for c_ in RD_COLS}, 'machine_field_labels': {c_[0]: c_[3] for c_ in RD_COLS},
                                      'line_mark': LB, 'print_rule': "a cell's printed lines are kept as lines, with the line mark between them, and never joined; apostrophes and quotation marks are typed plain",
                                      'entries_fingerprint_sha256': RD_FINGERPRINT, 'stream': RD_STREAM,
                                      'what_the_checks_show': 'that this bundle carries the typed reading unchanged; not that the reading is right'}},
        'bia_listing': {'rows': BIA_N['rows'], 'northwest_region_rows': BIA_N['northwest'], 'washington_rows': BIA_N['wa'], 'data_last_edited': BIA_EDIT_MIN, 'read_on': READ,
                        'washington_rule': 'a row whose address state (ICWA_State), as BIA prints it, is WA', 'printed_fields': [f_ for f_, _ in BIA_PRINTED], 'field_labels': dict(BIA_PRINTED),
                        'print_rule': 'only outer spaces and line breaks inside a value are removed', 'field_fill': BIA_FILL, 'rows_fingerprint_sha256': BIA_FINGERPRINT, 'chain': BIA_CHAIN,
                        'receipt_rows': BIA_RECEIPT_N, 'companion_table_holds_the_same_washington_rows': BIA_TABLE_SAME},
        'fr_2025_list': {'citation': FR25_CITE, 'published': FR25_PUBLISHED, 'status': SUPERSEDED_NOTE, 'dates_as_printed': FR25_DATES, 'northwest_region_entries': FR25_N['northwest'], 'washington_entries': FR25_N['wa'],
                         'washington_rule': 'an entry of the Northwest Region table whose printed mailing address carries WA followed by a ZIP code', 'entries_on_page': FR25_PAGES,
                         'entries_with_no_fax_printed': FR25_N['no_fax'], 'emails_encoded_in_saved_copy': FR25_N['encoded'], 'emails_inside_broken_markup': FR25_N['broken'],
                         'column_starts_found_in_the_text_copy': CUT25, 'entries_fingerprint_sha256': FR25_FINGERPRINT, 'regional_director_line_as_printed': FR25_DIRECTOR,
                         'email_cells_compared_with_the_pdf': FR25_N['emails_compared'], 'copies_differ': FR25_DIFFER}},
    'changed_since_v5': "the admin edition holds a reading of the Washington entries of the Federal Register list in force, made from its page pictures and checked by no person; nothing else in the record changed",
    'changed_since_v4': "the designated ICWA agents are named: the Washington rows of BIA's own listing, and after it the Washington entries of the superseded 2025 Federal Register list; nothing else in the record changed",
    'changed_since_v3': "all 68 Washington rows of IHS's list are listed with their contacts; v3 listed 7 and counted 61",
    'closed_gaps': [{'id': 'G01', 'closed': "2026-12-21: the IHS facility list was fetched on Alexander's computer with certificate checking on"},
                    {'id': 'G12', 'closed': "2026-12-21: BIA's own listing of designated agents (named as not fetched in answer key v0.4) was fetched from the cloud workspace with certificate checking on, after Alexander allowed the two hosts"}],
    'beyond_key': ['T13: Appendix B set beside the summary tables (a check the key does not hold)'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (tribal health and ICWA lane)'
meta['pdftotext'] = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0]
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
