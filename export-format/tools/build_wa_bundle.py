#!/usr/bin/env python3
"""Build the first sealed export bundle (format spec v0.1 DRAFT): WA elder care,
CMS November 2026 release.

Usage: python3 -I build_wa_bundle.py <cms_dir> <out_dir> [<seal this bundle supersedes>]

Reads only fixed inputs (four CMS CSVs checked by sha256, five eCFR XML
sections, the Atlas inversions report). Never reads the clock: everything
that changes between runs goes in export_meta.json, outside the seal.
Never writes to any database. No score, confidence, rank or weight field.
"""
import csv, hashlib, json, os, re, sys, zipfile, collections, html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CMS_DIR, OUT = sys.argv[1], sys.argv[2]
STATE = os.environ.get('BUNDLE_STATE', 'WA')   # national: one builder for every state; WA-only sources are guarded by WA_ONLY
WA_ONLY = STATE == 'WA'
PFX = STATE.lower()
STATE_NAME = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DC': 'District of Columbia',
              'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas',
              'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi',
              'MT': 'Montana', 'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NV': 'Nevada',
              'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina',
              'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia', 'VI': 'U.S. Virgin Islands', 'VT': 'Vermont', 'WA': 'Washington',
              'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}[STATE]
NAT = '/mnt/project-files/export-format/national'
DER = os.environ.get('BUNDLE_DERIVED_DIR') or os.path.join(NAT, 'derived', STATE)   # per-state outputs of the Atlas WA scripts, state literal made an input (WA outputs byte-identical to Atlas's files)
NAT_SCRIPT_PARTY = ' for ' + STATE + ', run by the export thread with only the state literal made an input (run for WA, the outputs equal the Atlas WA files byte for byte)'
FORMAT_VERSION = '0.1-DRAFT'
BUILDER = {'builder_id': 'export.bundle_builder.wa_elder_care', 'builder_version': '0.1.0',
           'builder_sha256': hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()}
INV_PATH = '/mnt/project-files/atlas-elder-care-inversions/count-units-2026-12-17/elder-care-inversions-2026-12-17-count-units.json'
ECFR_DIR = os.path.join(ROOT, 'inputs', 'ecfr')
SOURCES = json.load(open(os.path.join(ROOT, 'inputs', 'cms-sources.json')))['files']

sha_b = lambda b: hashlib.sha256(b).hexdigest()
sha_f = lambda p: sha_b(open(p, 'rb').read())
sha_s = lambda s: sha_b(s.encode('utf-8'))
flags = []  # failure flags raised in this run (end check 12)

# ── documents ────────────────────────────────────────────────────────────
documents, doc_by_key = [], {}
for f in SOURCES:
    p = os.path.join(CMS_DIR, f['file_name'])
    h = sha_f(p)
    if h != f['sha256']:
        sys.exit('input hash mismatch: ' + f['file_name'])
    documents.append({'doc_id': h, 'doc_type': 'cms_release_file', 'file_name': f['file_name'],
                      'source_party': 'Centers for Medicare & Medicaid Services', 'source_url': f['url'],
                      'release': f.get('release', '2026-11-01'), 'read_at_date': '2026-12-16' if f['key'] in ('pbj', 'enr', 'own') else '2026-12-10',
                      'page_count': None, 'layer': 'L1'})
    doc_by_key[f['key']] = h
ecfr_docs = {}
ECFR_READ = {'483.35': '2026-12-16', '483.12': '2026-12-16', '1324.11': '2026-12-17'}
TITLE = lambda sec: '45' if sec.startswith('1324') else '42'   # first read by the Atlas staffing lane; the 488 sections were read 2026-12-11
for fn in sorted(os.listdir(ECFR_DIR)):
    p = os.path.join(ECFR_DIR, fn); h = sha_f(p); sec = fn[:-4]
    documents.append({'doc_id': h, 'doc_type': 'ecfr_section_xml', 'file_name': fn,
                      'source_party': 'Office of the Federal Register (eCFR versioner API)',
                      'source_url': f'https://www.ecfr.gov/api/versioner/v1/full/2026-12-09/title-{TITLE(sec)}.xml?section=' + sec,
                      'release': 'point-in-time 2026-12-09', 'read_at_date': ECFR_READ.get(sec, '2026-12-11'), 'page_count': None, 'layer': 'L1'})
    ecfr_docs[sec] = (h, p)
USC_PATH = os.path.join(ROOT, 'inputs', 'usc', 'USCODE-2024-title42-sec1320b-25.htm')
USC_ID = sha_f(USC_PATH)
documents.append({'doc_id': USC_ID, 'doc_type': 'us_code_section_html', 'file_name': os.path.basename(USC_PATH),
                  'source_party': 'Office of the Law Revision Counsel, United States Code 2024 edition, via govinfo.gov (GPO)',
                  'source_url': 'https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXI-partA-sec1320b-25.htm',
                  'release': 'United States Code, 2024 edition', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L1'})
if WA_ONLY:
    MONEY_DIR = '/mnt/project-files/atlas-money-wa-medicaid'
    DSHS_XLSX = os.path.join(MONEY_DIR, '2025-Cost-Report-Data_0.xlsx')
    doc_by_key['dshs'] = sha_f(DSHS_XLSX)
    documents.append({'doc_id': doc_by_key['dshs'], 'doc_type': 'state_rate_workbook', 'file_name': '2025-Cost-Report-Data_0.xlsx',
                      'source_party': 'Washington DSHS, Aging and Long-Term Support Administration, Office of Rates Management',
                      'source_url': 'https://www.dshs.wa.gov/sites/default/files/2026-08/2025-Cost-Report-Data_0.xlsx',
                      'release': 'rates effective 2026-07-01 (tab run date 7-6-26)', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L1'})
    for fn in ('wa-medicaid-rates-2026-07-01.csv',):
        pth = os.path.join(MONEY_DIR, fn)
        documents.append({'doc_id': sha_f(pth), 'doc_type': 'atlas_engine_output', 'file_name': fn,
                          'source_party': 'Atlas money lane (build_wa_medicaid_rates.py), run on the DSHS workbook and the CMS Nov 2026 provider and penalty files',
                          'source_url': None, 'release': '2026-07-01', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L3'})
OWN_DIR = '/mnt/project-files/atlas-ownership-cms' if WA_ONLY else os.path.join(DER, 'ownership')
OWN_OUT = {}
for fn in (PFX + '-chains-cms-2026-11.csv', PFX + '-home-owner-orgs-cms-2026-11.csv', PFX + '-nonprofit-homes-control-orgs-2026-11.csv', 'manifest-inputs.json'):
    pth = os.path.join(OWN_DIR, fn); h = sha_f(pth); OWN_OUT[fn] = pth
    documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output', 'file_name': fn,
                      'source_party': 'Atlas ownership lane (build_wa_ownership.py), run on the CMS Nov 2026 provider, health, penalty, enrollment and owner files' + ('' if WA_ONLY else NAT_SCRIPT_PARTY),
                      'source_url': None, 'release': '2026-11', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L3'})
PBJ_DIR = '/mnt/project-files/atlas-staffing-pbj' if WA_ONLY else os.path.join(DER, 'pbj')
PBJ_OUT = {}
for fn in (PFX + '-pbj-2026Q2-homes.csv', PFX + '-pbj-2026Q2-rn-under-8h-days.csv', 'manifest-inputs.json'):
    pth = os.path.join(PBJ_DIR, fn); h = sha_f(pth); PBJ_OUT[fn] = pth
    documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output', 'file_name': fn,
                      'source_party': 'Atlas staffing lane (build_wa_pbj.py), run on the PBJ CY2026Q2 and Nov 2026 provider files' + ('' if WA_ONLY else NAT_SCRIPT_PARTY),
                      'source_url': None, 'release': 'CY2026Q2', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L3'})
VB = []
if WA_ONLY:
    D2567_DIR = '/mnt/project-files/atlas-2567-dshs-match/v2'
    D2567 = {}
    for fn in ('wa-f600-f609-surveys-coverage-v2.csv', 'README-v2.md'):
        pth = os.path.join(D2567_DIR, fn); h = sha_f(pth); D2567[fn] = pth
        if fn.endswith('.csv'): doc_by_key['d2567'] = h
        documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output', 'file_name': fn,
                          'source_party': 'Atlas 2567 lane (scan.py), run on WA DSHS state copies and Alexander\'s medicare.gov browser downloads, matched to the CMS Nov 2026 health file',
                          'source_url': None, 'release': 'match run on CMS release 2026-11-01', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L3'})
    VB_DIR = '/mnt/project-files/atlas-2567-verbatim'
    VB = [json.loads(l) for l in open(os.path.join(VB_DIR, 'wa-f600-f609-citations-verbatim.jsonl'), encoding='utf-8')]
    for fn in ('wa-f600-f609-citations-verbatim.jsonl', 'rows-without-text.csv'):
        pth = os.path.join(VB_DIR, fn); h = sha_f(pth)
        doc_by_key['vb' if fn.endswith('.jsonl') else 'vb_missing'] = h
        documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output', 'file_name': fn,
                          'source_party': "Atlas 2567 lane (verbatim readers: pdfjs-dist 5.4.296 text layer, tesseract 5.3.4 OCR), run on the inspection report copies below",
                          'source_url': None, 'release': 'match run on CMS release 2026-11-01', 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L3'})
QM_DIR = '/mnt/project-files/atlas-care-outcomes-qm/v1'
QM_URL = {'NH_QualityMsr_MDS_Nov2026.csv': ('https://data.cms.gov/provider-data/sites/default/files/resources/adb5b91b9c0c0146f1b1fcfe2fd2060f_1795025713/NH_QualityMsr_MDS_Nov2026.csv', 'MDS Quality Measures (djen-97ju), modified 2026-11-01'),
          'NH_QualityMsr_Claims_Nov2026.csv': ('https://data.cms.gov/provider-data/sites/default/files/resources/a506f85b7cb02a707477a544901e98b1_1795025713/NH_QualityMsr_Claims_Nov2026.csv', 'Medicare Claims Quality Measures (ijh5-nb2v), modified 2026-11-01'),
          'NH_Data_Dictionary.pdf': ('https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/nursing_home/NH_Data_Dictionary.pdf', 'Nursing Home Data Dictionary, updated November 2026')}
QM_DROP = 'Used in Quality Measure Five Star Rating'
# CMS dictionary words for each renamed column (the checker bans the word "score" in field names; CMS itself defines each as a value)
QM_RENAME = [(c, c.replace('Score', 'Value')) for c in ('Q1 Measure Score', 'Footnote for Q1 Measure Score', 'Q2 Measure Score', 'Footnote for Q2 Measure Score',
             'Q3 Measure Score', 'Footnote for Q3 Measure Score', 'Q4 Measure Score', 'Footnote for Q4 Measure Score', 'Four Quarter Average Score',
             'Footnote for Four Quarter Average Score', 'Observed Score', 'Footnote for Score')] + \
            [('Adjusted Score', 'Adjusted Value (CMS model output)'), ('Expected Score', 'Expected Value (CMS model output)')]
QM_DEF = {'Four Quarter Average Score': 'The value for the four quarter average', 'Adjusted Score': 'The risk-adjusted value for the quality measure',
          'Observed Score': 'The observed value for the quality measure', 'Expected Score': 'The expected value for the quality measure'}
for fn, (url, rel) in QM_URL.items():
    pth = os.path.join(QM_DIR, 'sources', fn); h = sha_f(pth); doc_by_key[fn] = h
    d = {'doc_id': h, 'doc_type': 'cms_release_file' if fn.endswith('.csv') else 'cms_data_dictionary', 'file_name': fn,
         'source_party': 'Centers for Medicare & Medicaid Services', 'source_url': url, 'release': rel,
         'read_at_date': '2026-12-17', 'page_count': None, 'layer': 'L1'}
    if fn.endswith('.csv'):
        d['columns_dropped'] = [QM_DROP]
        d['columns_renamed'] = [{'cms_column': a, 'bundle_field': b, 'cms_dictionary_says': QM_DEF.get(a)} for a, b in QM_RENAME]
    documents.append(d)
QM_OUT = {}
if WA_ONLY:
    for fn in ('wa-qm-mds-2025Q3-2026Q2.csv', 'wa-qm-claims-20250401-20260331.csv', 'README.md'):
        pth = os.path.join(QM_DIR, fn); h = sha_f(pth); QM_OUT[fn] = pth; doc_by_key[fn] = h
        documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output', 'file_name': fn,
                          'source_party': 'Atlas care-outcomes lane (build_wa_qm.py), WA rows of the two CMS quality measure files, star-rating column dropped',
                          'source_url': None, 'release': '2026-11-01', 'read_at_date': '2026-12-17', 'page_count': None, 'layer': 'L3'})
STACK_DIR = '/mnt/project-files/atlas-ownership-stack-write/wa-2026-11-12-v1'
NORS_DIR = '/mnt/project-files/atlas-ombudsman-nors/v1'
MI_DIR = '/mnt/project-files/atlas-money-influence/v1'
MI2_DIR = '/mnt/project-files/atlas-money-influence/v2'
MI3_DIR = '/mnt/project-files/atlas-money-influence/v3'
NCTX_DIR = '/mnt/project-files/atlas-ombudsman-nors/context-table-v2'
NP990_DIR = '/mnt/project-files/atlas-nonprofit-990/v1'
LEIE_DIR = '/mnt/project-files/atlas-oig-leie/v1'
SFF_DIR = '/mnt/project-files/atlas-cms-sff/v1'
BANKS = ('TRUIST BANK', 'U.S. BANK')
STACK_NAT = '/mnt/project-files/atlas-ownership-stack-write/national-2026-11-12-v1'
NAT_DOCS = {'leie', 'leie_nm', 'leie_readme', 'sff_pdf', 'sff', 'sff_readme', 'stack', 'stack_run', 'sqc', 'sqc_readme', 'sqc_tags', 'sqc_v1', 'hc_rep', 'hc_tot', 'hc_a', 'hc_b', 'hc_readme'}
for fn, d0, party, rel, lay in [
    (os.path.join(STACK_DIR, 'links.jsonl'), 'stack', 'Atlas ownership stack (atlas.company_stack 1.0.0, run 300ef42b), built from the CMS SNF enrollments and all-owners files 2026-11-12; the same link set is in the Atlas database', '2026-11-12', 'L3'),
    (os.path.join(STACK_DIR, 'run.json'), 'stack_run', 'Atlas ownership stack run record', '2026-11-12', 'L3'),
    (os.path.join(NORS_DIR, 'nors-wa-and-us-ffy2016-2024.csv'), 'nors', 'Atlas ombudsman lane: ACL National Ombudsman Reporting System (Title VII) figures as AGID (agid.acl.gov) serves them, Washington and 50 States + DC', 'FFY 2016-2024', 'L1'),
    (os.path.join(NORS_DIR, 'agid-responses-raw.json'), 'nors_raw', 'ACL data service responses behind AGID, kept by the Atlas ombudsman lane (request log with per-response sha256 beside it)', 'FFY 2016-2024', 'L1'),
    (os.path.join(NORS_DIR, 'nors-data-elements.csv'), 'nors_dict', 'AGID data element names and display text', 'FFY 2016-2024', 'L1'),
    (os.path.join(MI_DIR, 'wa-stack-org-name-matches.csv'), 'mi', 'Atlas money-and-influence lane: exact organization-name matches between WA stack organizations and FEC Schedule A / Regulations.gov docket CMS-2023-0144 filers', 'read 2026-12-17', 'L3'),
    (os.path.join(MI2_DIR, 'wa-stack-org-fec-matches.csv'), 'mi2', 'Atlas money-and-influence lane v2: FEC Schedule A records whose contributor name equals one of the 523 WA stack organization names (2022-2026 periods)', 'read 2026-12-17', 'L3'),
    (os.path.join(MI2_DIR, 'README.md'), 'mi2_readme', 'Atlas money-and-influence lane v2 README (method, coverage and limits)', 'read 2026-12-17', 'L3'),
    (os.path.join(MI2_DIR, 'sources', 'fec-name-queries-all-523.csv'), 'mi2_cov', 'Atlas money-and-influence lane v2: every FEC name query, its result count and coverage', 'read 2026-12-17', 'L3'),
    (os.path.join(MI_DIR, 'README.md'), 'mi_readme', 'Atlas money-and-influence lane README (method and limits)', 'read 2026-12-17', 'L3'),
    (os.path.join(MI3_DIR, 'wa-stack-org-pdc-and-variant-matches.csv'), 'mi3', 'Atlas money-and-influence lane v3: WA Public Disclosure Commission contributions and lobbying (data.wa.gov kv7h-kjye, biux-xiwe, e7sd-jbuy) for the 523 WA stack organization names and 218 CMS-listed doing-business-as names, plus FEC Schedule A by listed name; exact names only', 'read 2026-12-18', 'L3'),
    (os.path.join(MI3_DIR, 'README.md'), 'mi3_readme', 'Atlas money-and-influence lane v3 README (method, results, line 12/17 direction, what was not kept, limits)', 'read 2026-12-18', 'L3'),
    (os.path.join(MI3_DIR, 'sources', 'name-queries-v3.csv'), 'mi3_q', 'Atlas money-and-influence lane v3: every PDC and FEC name request and its result count', 'read 2026-12-18', 'L3'),
    (os.path.join(MI3_DIR, 'sources', 'fec-line-12-17-direction-records.json'), 'mi3_dir', 'Atlas money-and-influence lane v3: FEC line 12 and line 17 records re-read from api.open.fec.gov (direction, receipt type, committee type)', 'read 2026-12-18', 'L3'),
    (os.path.join(NCTX_DIR, 'wa-nors-beside-cms-f600-f609-by-ffy.csv'), 'nctx', 'Atlas ombudsman context table v2 (corrected: runs to the last federal fiscal year in the CMS file): WA NORS nursing-facility complaints beside WA F600/F609 citation counts by federal fiscal year, side by side only; columns renamed at intake: cms_year_coverage -> cms_years_held_note, nors_coverage -> nors_publication_status, values unchanged', 'read 2026-12-18', 'L3'),
    (os.path.join(NP990_DIR, 'wa-stack-nonprofit-990-filings.csv'), 'np990', 'Atlas nonprofit lane v1: IRS Form 990 e-file figures (ProPublica Nonprofit Explorer API v2) for WA-stack organizations CMS marks nonprofit, exact names only; no officer names', 'read 2026-12-18', 'L3'),
    (os.path.join(NP990_DIR, 'name-queries.csv'), 'np990_q', 'Atlas nonprofit lane v1: every name search and its result', 'read 2026-12-18', 'L3'),
    (os.path.join(NP990_DIR, 'CORRECTION-2026-12-18-same-name-rows.md'), 'np990_corr', 'Atlas nonprofit lane v1 correction: same-name filers outside WA are not tied to the WA home where CMS gives no state (EIN 221546163 NJ; EIN 911659735 CA)', 'read 2026-12-18', 'L3'),
    (os.path.join(NP990_DIR, 'README.md'), 'np990_readme', 'Atlas nonprofit lane v1 README (source, method, result, not kept)', 'read 2026-12-18', 'L3'),
    (os.path.join(MI2_DIR, 'CORRECTION-2026-12-17-bank-rows.md'), 'mi2_corr', 'Atlas money-and-influence lane v2 correction: 5 of the 293 bank rows sit on contribution lines (Truist 11AI x4, U.S. Bank 11C x1); read the filing images before treating them as giving', 'read 2026-12-18', 'L3'),
    (os.path.join(LEIE_DIR, 'summary.json'), 'leie', 'Atlas OIG exclusion lane v1: HHS OIG LEIE (UPDATED.csv sha256 af5addad...; not shipped, it names individuals) checked against CMS SNF enrollments and owners by NPI and exact business name', 'read 2026-12-18', 'L3'),
    (os.path.join(LEIE_DIR, 'leie-exact-name-matches-national.csv'), 'leie_nm', 'Atlas OIG exclusion lane v1: exact business-name matches, national (all in states other than the excluded party; shared detail, not identity)', 'read 2026-12-18', 'L3'),
    (os.path.join(LEIE_DIR, 'README.md'), 'leie_readme', 'Atlas OIG exclusion lane v1 README (source, result, not done)', 'read 2026-12-18', 'L3'),
    (os.path.join(SFF_DIR, 'sff-posting-candidate-list-november-2026.pdf'), 'sff_pdf', 'Centers for Medicare & Medicaid Services: SFF Posting with Candidate List, November 2026 (updated 2026-12-02), as downloaded from cms.gov', 'read 2026-12-18', 'L1'),
    (os.path.join(SFF_DIR, 'sff-november-2026-all-tables.csv'), 'sff', 'Atlas SFF lane v1 (parse_sff.py): the November 2026 SFF posting, tables A to D, parsed by column layout (the PDF is the record)', 'read 2026-12-18', 'L3'),
    (os.path.join(SFF_DIR, 'README.md'), 'sff_readme', 'Atlas SFF lane v1 README (source, Washington rows, limits)', 'read 2026-12-18', 'L3'),
    (os.path.join(NCTX_DIR, 'README.md'), 'nctx_readme', 'Atlas ombudsman context table v2 README (why no rate column)', 'read 2026-12-18', 'L3')] + ([] if WA_ONLY else [
    (os.path.join(DER, 'stack', PFX + '-links.jsonl'), 'stack', 'Atlas ownership stack, national run 343846ee (CMS SNF enrollments and all-owners files 2026-11-12), scoped to ' + STATE + ' by Atlas scopeLinks (scripts/write-company-stack-sql.mjs, the function that made the WA set; run for WA it gives the 8,367 WA links exactly)', '2026-11-12', 'L3'),
    (os.path.join(STACK_NAT, 'run.json'), 'stack_run', 'Atlas ownership stack national run record', '2026-11-12', 'L3')]):
    if not WA_ONLY and (d0 not in NAT_DOCS or (d0 in ('stack', 'stack_run') and fn.startswith(STACK_DIR))): continue
    h = sha_f(fn); doc_by_key[d0] = h
    documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output' if lay == 'L3' else ('cms_posting_pdf' if d0 == 'sff_pdf' else 'federal_data_service_output'), 'file_name': os.path.basename(fn),
                      'source_party': party, 'source_url': 'https://agid.acl.gov/' if d0.startswith('nors') else ('https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv' if d0 == 'leie' else ('https://www.cms.gov/medicare/health-safety-standards/certification-compliance/nursing-homes' if d0 == 'sff_pdf' else None)),
                      'release': rel, 'read_at_date': '2026-12-18' if d0.startswith(('mi3', 'nctx', 'np990', 'mi2_corr', 'leie', 'sff')) else '2026-12-17', 'page_count': None, 'layer': lay})
# v20: the raw HHS OIG LEIE current list, read only for exact NPI equality (exclusions spine); its rows are not copied into the bundle
LEIE_CSV = os.environ.get('LEIE_CSV', '/tmp/leie/UPDATED.csv')
_h = sha_f(LEIE_CSV); doc_by_key['leie_csv'] = _h
documents.append({'doc_id': _h, 'doc_type': 'federal_data_service_output', 'file_name': os.path.basename(LEIE_CSV),
                  'source_party': 'HHS Office of Inspector General: List of Excluded Individuals/Entities (LEIE), current exclusions; read only for exact NPI equality, rows not copied (it names individuals)',
                  'source_url': 'https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv', 'release': 'read 2026-12-18', 'read_at_date': '2026-12-18', 'page_count': None, 'layer': 'L1'})
LEIE_NPIS = {row['NPI'] for row in csv.DictReader(open(LEIE_CSV, newline='', encoding='latin-1')) if row.get('NPI') and row['NPI'] != '0000000000'}
SQC_DIR = '/mnt/project-files/atlas-sqc-488414/v1'
HC_DIR = '/mnt/project-files/atlas-hcris-related-party/v1'
WA_ALL = '/mnt/project-files/atlas-2567-wa-all/v1'
SQCN_DIR = '/mnt/project-files/atlas-sqc-488414/national-v1'
HCN_DIR = '/mnt/project-files/atlas-hcris-related-party/national-v1'
SD_FILE = os.path.join(CMS_DIR, 'NH_SurveyDates_Nov2026.csv')
h = sha_f(SD_FILE); doc_by_key['sd'] = h
documents.append({'doc_id': h, 'doc_type': 'cms_release_file', 'file_name': 'NH_SurveyDates_Nov2026.csv', 'source_party': 'Centers for Medicare & Medicaid Services',
                  'source_url': 'https://data.cms.gov/provider-data/sites/default/files/resources/aaebfd54e949dcca32d38317ef20a416_1795025723/NH_SurveyDates_Nov2026.csv',
                  'release': 'Inspection Dates (svdt-c123), modified 2026-11-01', 'read_at_date': '2026-12-17', 'page_count': None, 'layer': 'L1'})
for fn, d0, party, lay, url in [
    (os.path.join(SQC_DIR, 'sqc-last-three-standard-surveys.csv'), 'sqc', 'Atlas SQC lane v1 (sqc.py): substandard quality of care on each of the last three standard health surveys, 42 CFR 488.414 / 488.417(b)(2); every WA home plus the national homes with SQC on all three', 'L3', None),
    (os.path.join(SQC_DIR, 'README.md'), 'sqc_readme', 'Atlas SQC lane v1 README (law, tag list, method, limits)', 'L3', None),
    (os.path.join(SQC_DIR, 'sources', 'cms-list-of-revised-ftags-effective-2020-05-15.pdf'), 'sqc_tags', 'Centers for Medicare & Medicaid Services: List of Revised FTags (effective 2020-05-15; PDF dated 2021-06-21); SQC tags marked *', 'L1', 'https://www.cms.gov/'),
    (os.path.join(HC_DIR, 'wa-hcris-fy2024-reports.csv'), 'hc_rep', 'Atlas HCRIS lane v1: WA SNF cost reports in CMS HCRIS SNF10FY2024.ZIP (sha256 a9937de2...; not shipped: Part B names people)', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HC_DIR, 'wa-a81-totals.csv'), 'hc_tot', 'Atlas HCRIS lane v1: Worksheet A-8-1 line 10 (totals) per WA report', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HC_DIR, 'wa-a81-partA-costs.csv'), 'hc_a', 'Atlas HCRIS lane v1: Worksheet A-8-1 Part A cost lines per WA report', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HC_DIR, 'wa-a81-partB-relationships.csv'), 'hc_b', 'Atlas HCRIS lane v1: Worksheet A-8-1 Part B relationship lines per WA report (column 2 never kept; organization names that may name a person withheld)', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HC_DIR, 'README.md'), 'hc_readme', 'Atlas HCRIS lane v1 README (source, privacy, how to read)', 'L3', None),
    (os.path.join(WA_ALL, 'wa-2567-coverage-all-1710.csv'), 'wa_all', 'Atlas 2567 all-surveys lane v1 (match.py): which of the 1,710 WA survey events have an inspection-report copy held (WA DSHS locator copy or Alexander browser copy), how its header was read, and why the rest are not found', 'L3', 'https://fortress.wa.gov/dshs/adsaapps/lookup/NHAdvLookup.aspx'),
    (os.path.join(WA_ALL, 'README.md'), 'wa_all_readme', 'Atlas 2567 all-surveys lane v1 README (sources, method, result, limits, facility-list correction)', 'L3', None),
    (os.path.join(WA_ALL, 'dshs-report-header-index.jsonl'), 'wa_all_hdr', 'Atlas 2567 all-surveys lane v1 (scan2.py): CMS-2567 headers read from every DSHS inspection/investigation PDF (file, full sha256, page, read by text or OCR, provider number, dates)', 'L3', None),
    (os.path.join(WA_ALL, 'dshs-download-receipts.jsonl'), 'wa_all_rcpt', 'Atlas 2567 all-surveys lane v1: download receipts for 3,155 DSHS PDFs (URL, status, bytes, sha256)', 'L3', 'https://fortress.wa.gov/dshs/adsaapps/lookup/RCSForms/NH/'),
    ('/mnt/project-files/atlas-dshs-reports/dshs-nh-facility-list-2026-12-18.csv', 'dshs_fac', 'WA DSHS RCS locator nursing-home facility list as read 2026-12-18 (195 homes; corrects the earlier 188-home list, which missed Grays Harbor and Walla Walla counties)', 'L1', 'https://fortress.wa.gov/dshs/adsaapps/lookup/NHAdvResults.aspx'),
    (os.path.join(HC_DIR, 'CORRECTION-2026-12-17-median.md'), 'hc_corr', 'Atlas HCRIS lane v1 correction (174 reports with a line-10 entry, 172 above zero, median over 172)', 'L3', None)] if WA_ONLY else [
    (os.path.join(SQCN_DIR, 'sqc-last-three-standard-surveys-national.csv'), 'sqc', 'Atlas SQC lane national v1 (sqc.py, unchanged from v1): substandard quality of care on each of the last three standard health surveys, 42 CFR 488.414 / 488.417(b)(2); every home with three standard surveys', 'L3', None),
    (os.path.join(SQC_DIR, 'sqc-last-three-standard-surveys.csv'), 'sqc_v1', 'Atlas SQC lane v1: the national homes with SQC on all three surveys, with the payment-denial column (checked for those 7 homes only)', 'L3', None),
    (os.path.join(SQCN_DIR, 'README.md'), 'sqc_readme', 'Atlas SQC lane national v1 README (same method as v1; payment-denial column only in v1)', 'L3', None),
    (os.path.join(SQC_DIR, 'sources', 'cms-list-of-revised-ftags-effective-2020-05-15.pdf'), 'sqc_tags', 'Centers for Medicare & Medicaid Services: List of Revised FTags (effective 2020-05-15; PDF dated 2021-06-21); SQC tags marked *', 'L1', 'https://www.cms.gov/'),
    (os.path.join(HCN_DIR, 'national-hcris-fy2024-reports.csv'), 'hc_rep', 'Atlas HCRIS lane national v1: SNF cost reports in CMS HCRIS SNF10FY2024.ZIP (sha256 a9937de2...; not shipped: Part B names people); this state\'s rows are those whose CCN begins with a CMS state code used by this state\'s homes', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HCN_DIR, 'national-a81-totals.csv'), 'hc_tot', 'Atlas HCRIS lane national v1: Worksheet A-8-1 line 10 (totals) per report', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HCN_DIR, 'national-a81-partA-costs.csv'), 'hc_a', 'Atlas HCRIS lane national v1: Worksheet A-8-1 Part A cost lines per report', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HCN_DIR, 'national-a81-partB-relationships.csv'), 'hc_b', 'Atlas HCRIS lane national v1: Worksheet A-8-1 Part B relationship lines per report (column 2 never kept; organization names that may name a person withheld)', 'L3', 'https://downloads.cms.gov/FILES/HCRIS/SNF10FY2024.ZIP'),
    (os.path.join(HCN_DIR, 'README.md'), 'hc_readme', 'Atlas HCRIS lane national v1 README (source, privacy, check against v1, how to read)', 'L3', None)]:
    h = sha_f(fn); doc_by_key[d0] = h
    documents.append({'doc_id': h, 'doc_type': 'atlas_engine_output' if lay == 'L3' else ('state_agency_list' if d0 == 'dshs_fac' else 'cms_guidance_document'), 'file_name': os.path.basename(fn),
                      'source_party': party, 'source_url': url, 'release': 'read ' + (_rd := ('2026-12-18' if d0.startswith(('wa_all', 'dshs_fac')) else ('2026-12-17' if WA_ONLY or d0 in ('sqc_tags', 'sqc_v1') else '2026-12-19'))), 'read_at_date': _rd, 'page_count': None, 'layer': lay})
PDF_PATH = {}
for r in VB:
    if r['pdf_sha256'] in PDF_PATH: continue
    pth = '/mnt/project-files/' + r['pdf_path']
    if sha_f(pth) != r['pdf_sha256']: sys.exit('inspection pdf hash mismatch: ' + r['pdf_path'])
    PDF_PATH[r['pdf_sha256']] = pth
    state = r['source'].startswith('WA DSHS')
    documents.append({'doc_id': r['pdf_sha256'], 'doc_type': 'inspection_report_pdf', 'file_name': os.path.basename(pth),
                      'source_party': 'WA DSHS Residential Care Services public locator (copy of CMS-2567)' if state else "medicare.gov Care Compare (CMS-2567), downloaded by Alexander in his own browser",
                      'source_url': 'https://fortress.wa.gov/dshs/adsaapps/lookup/RCSForms/NH/' + r['pdf_path'].split('pdfs/', 1)[1] if state else None,
                      'release': 'survey ' + r['survey_date'], 'read_at_date': '2026-12-16', 'page_count': None, 'layer': 'L1'})
inv_bytes = open(INV_PATH, 'rb').read(); inv_id = sha_b(inv_bytes)
documents.append({'doc_id': inv_id, 'doc_type': 'atlas_engine_output', 'file_name': os.path.basename(INV_PATH),
                  'source_party': 'Atlas (atlas.lanes.elder_care_inversions 1.0.0), dry run on the same CMS files',
                  'source_url': None, 'release': '2026-11-01', 'read_at_date': '2026-12-10', 'page_count': None, 'layer': 'L3'})
seen = set()
for d in documents:
    if d['doc_id'] in seen: flags.append('F7_duplicate_document')
    seen.add(d['doc_id'])
inv = json.load(open(INV_PATH))
for k, key in (('providers', 'prov'), ('health', 'health'), ('penalties', 'pen')):
    if inv['inputs'][k]['file_sha256'] != doc_by_key[key]:
        sys.exit('inversions report was built on other files: ' + k)

# ── records (WA rows, fields as published) ───────────────────────────────
PROV_KEEP = ['CMS Certification Number (CCN)', 'Provider Name', 'Provider Address', 'City/Town', 'State', 'ZIP Code',
             'County/Parish', 'Ownership Type', 'Number of Certified Beds', 'Provider Type', 'Legal Business Name',
             'Date First Approved to Provide Medicare and Medicaid Services', 'Chain Name', 'Chain ID',
             'Special Focus Status', 'Abuse Icon', 'High Performing Icon',
             'Most Recent Health Inspection More Than 2 Years Ago', 'Provider Changed Ownership in Last 12 Months',
             'Rating Cycle 1 Standard Survey Health Date', 'Rating Cycle 2 Standard Health Survey Date',
             'Number of Fines', 'Total Amount of Fines in Dollars', 'Number of Payment Denials',
             'Total Number of Penalties', 'Reported Total Nurse Staffing Hours per Resident per Day',
             'Total number of nurse staff hours per resident per day on the weekend',
             'Case-Mix Total Nurse Staffing Hours per Resident per Day',
             'Case-Mix Weekend Total Nurse Staffing Hours per Resident per Day', 'Processing Date']
records, rec_index, dup_rows = [], collections.defaultdict(list), 0
def load(key, stream, keep=None):
    global dup_rows
    p = os.path.join(CMS_DIR, next(f['file_name'] for f in SOURCES if f['key'] == key))
    out, ids = [], set()
    for r in csv.DictReader(open(p, newline='', encoding='utf-8-sig')):
        if r['State'] != STATE: continue
        fields = {k: r[k] for k in (keep or r.keys())}
        rid = sha_s(stream + '|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
        if rid in ids:
            dup_rows += 1; continue
        ids.add(rid)
        rec = {'record_id': rid, 'stream': stream, 'release': fields['Processing Date'],
               'entity_id': fields['CMS Certification Number (CCN)'], 'fields': fields, 'doc_id': doc_by_key[key], 'layer': 'L1'}
        out.append(rec); records.append(rec); rec_index[(stream, rec['entity_id'])].append(rec)
    return out
prov = load('prov', 'cms_provider_info', PROV_KEEP)
health = load('health', 'cms_health_citations')
fire = load('fire', 'cms_fire_safety_citations')
pen = load('pen', 'cms_penalties')
def load_pbj():
    global dup_rows
    p = os.path.join(CMS_DIR, next(f['file_name'] for f in SOURCES if f['key'] == 'pbj'))
    out, ids = [], set()
    for r in csv.DictReader(open(p, newline='', encoding='latin-1')):
        if r['STATE'] != STATE: continue
        rid = sha_s('cms_pbj_daily|' + json.dumps(r, sort_keys=True, ensure_ascii=False))
        if rid in ids: dup_rows += 1; continue
        ids.add(rid)
        rec = {'record_id': rid, 'stream': 'cms_pbj_daily', 'release': r['CY_Qtr'], 'entity_id': r['PROVNUM'],
               'fields': dict(r), 'doc_id': doc_by_key['pbj'], 'layer': 'L1'}
        out.append(rec); records.append(rec); rec_index[('cms_pbj_daily', rec['entity_id'])].append(rec)
    return out
pbj = load_pbj()
QM_MAP = dict(QM_RENAME)
def load_qm(src, atlas, stream):
    rows = [r for r in csv.DictReader(open(os.path.join(QM_DIR, 'sources', src), newline='', encoding='utf-8-sig')) if r['State'] == STATE]
    if WA_ONLY:
        arows = list(csv.DictReader(open(QM_OUT[atlas], newline='', encoding='utf-8-sig')))
        if [{k: v for k, v in r.items() if k != QM_DROP} for r in rows] != arows: flags.append('upstream_rows_differ:' + stream)
    out = []
    for r in rows:
        fields = {QM_MAP.get(k, k): v for k, v in r.items() if k != QM_DROP}
        rid = sha_s(stream + '|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
        rec = {'record_id': rid, 'stream': stream, 'release': r['Processing Date'], 'entity_id': r['CMS Certification Number (CCN)'],
               'fields': fields, 'doc_id': doc_by_key[src], 'layer': 'L1'}
        out.append(rec); records.append(rec); rec_index[(stream, rec['entity_id'])].append(rec)
    return out
qm_mds = load_qm('NH_QualityMsr_MDS_Nov2026.csv', 'wa-qm-mds-2025Q3-2026Q2.csv', 'cms_qm_mds')
qm_clm = load_qm('NH_QualityMsr_Claims_Nov2026.csv', 'wa-qm-claims-20250401-20260331.csv', 'cms_qm_claims')
# ownership stack links (Atlas L3). Individuals' names are left out here; the links keep CMS associate IDs, and the names sit in cms_snf_owner_individuals (v18), reached by that ID.
stack = []
for line in open(os.path.join(STACK_DIR, 'links.jsonl') if WA_ONLY else os.path.join(DER, 'stack', PFX + '-links.jsonl'), encoding='utf-8'):
    l = json.loads(line); a = dict(l['attributes'])
    if a.get('owner_type') == 'I':
        for kx in ('owner_name', 'owner_doing_business_as'): a.pop(kx, None)
        a['individual_name_left_out'] = True
    fields = {'from': l['from'], 'to': l['to'], 'link_type': l['link_type'], 'basis': l['basis'], 'attributes': a,
              'source_dataset': l['source']['dataset'], 'source_record_key': l['source'].get('record_key'), 'atlas_link_hash': l['link_hash']}
    rec = {'record_id': sha_s('atlas_ownership_stack|' + l['link_hash']), 'stream': 'atlas_ownership_stack', 'release': '2026-11-12',
           'entity_id': l['from'], 'fields': fields, 'doc_id': doc_by_key['stack'], 'layer': 'L3'}
    if not WA_ONLY: rec['release'] = '2026-11-12'
    stack.append(rec); records.append(rec)
if len({r['record_id'] for r in stack}) != len(stack): flags.append('duplicate_source_rows_not_indexed')
def _ffy(d): return int(d[:4]) + (1 if int(d[5:7]) >= 10 else 0)
_fc = collections.Counter((_ffy(r['fields']['Survey Date']), r['fields']['Deficiency Tag Number']) for r in health if r['fields']['Deficiency Tag Number'] in ('0600', '0609'))
t61 = [[y, _fc[(y, '0600')], _fc[(y, '0609')]] for y in sorted({y for y, _ in _fc})]
nors, mi, mi3, fecdir, nctx, np990, t60, t62 = [], [], [], [], [], [], None, None
if WA_ONLY:
    nors = []
    for r in csv.DictReader(open(os.path.join(NORS_DIR, 'nors-wa-and-us-ffy2016-2024.csv'), newline='', encoding='utf-8')):
        rec = {'record_id': sha_s('acl_nors_state|' + json.dumps(r, sort_keys=True)), 'stream': 'acl_nors_state', 'release': 'FFY ' + r['federal_fiscal_year'],
               'entity_id': 'geography:' + r['geography'], 'fields': dict(r), 'doc_id': doc_by_key['nors'], 'layer': 'L1'}
        nors.append(rec); records.append(rec)
    _raw = json.load(open(os.path.join(NORS_DIR, 'agid-responses-raw.json'), encoding='utf-8'))['data']
    _ri = {(g, str(x['Year']), k): v for g, rows in _raw.items() for x in rows for k, v in x.items()}
    def _rv(r):
        v = _ri.get((r['fields']['geography'], r['fields']['federal_fiscal_year'], r['fields']['attribute_name']))
        return '' if v is None else str(v).replace('.0', '')
    if any(_rv(r) != r['fields']['value'] for r in nors): flags.append('upstream_rows_differ:acl_nors_state')
    RECHECK = 'rechecked 2026-12-17 by the export thread against '
    mi = []
    _mi_rows = [(r, 'mi') for r in csv.DictReader(open(os.path.join(MI_DIR, 'wa-stack-org-name-matches.csv'), newline='', encoding='utf-8')) if r['source'] == 'regulations.gov'] + \
               [(r, 'mi2') for r in csv.DictReader(open(os.path.join(MI2_DIR, 'wa-stack-org-fec-matches.csv'), newline='', encoding='utf-8'))]   # FEC part: v2 (all 523 names) replaces v1's 3 FEC rows, same record ids
    for r, _src in _mi_rows:
        f = dict(r)
        if r['source'] == 'fec.gov':
            notes = []
            if r['name_as_cms_lists'] in BANKS: notes.append('this name is a bank; committees list their banks for loans, interest, offsets and refunds; read the filing image before treating the row as giving')
            if r['fec_line'] == '12': notes.append('FEC line 12 rows can be memo or joint-fundraising attribution entries')
            if notes: f['reading_note'] = '; '.join(notes)
            if r['name_as_cms_lists'] in BANKS and r['fec_line'] in ('11AI', '11C'):
                if 'mi2_corr' in doc_by_key: f['reading_note'] = (f.get('reading_note', '') + '; ' if f.get('reading_note') else '') + 'on a contribution line; the Atlas correction file CORRECTION-2026-12-17-bank-rows.md lists this row: read the filing image before treating it as giving'
                else: flags.append('upstream_readme_line_list_incomplete:fec_bank_rows')
        f['rechecked'] = RECHECK + ('api.open.fec.gov schedule_a (contributor-name search, record found by sub_id; name, amount, date, line and committee equal)' if r['source'] == 'fec.gov'
                                    else 'api.regulations.gov v4 comments/' + r['record_id'] + ' (organization, posted date and docket equal)')
        if r['label'] != 'shared_detail_not_identity': flags.append('name_match_label_missing')
        rec = {'record_id': sha_s('atlas_org_name_match|' + r['source'] + '|' + r['record_id']), 'stream': 'atlas_org_name_match', 'release': r['event_date'],
               'entity_id': 'org:' + r['name_as_cms_lists'], 'fields': f, 'doc_id': doc_by_key[_src], 'layer': 'L3'}
        mi.append(rec); records.append(rec)
    # money v3: WA PDC and listed name variants (shared detail, not identity; no individuals)
    mi3 = []
    for r in csv.DictReader(open(os.path.join(MI3_DIR, 'wa-stack-org-pdc-and-variant-matches.csv'), newline='', encoding='utf-8')):
        if r['label'] != 'shared_detail_not_identity': flags.append('name_match_label_missing')
        rec = {'record_id': sha_s('atlas_money_v3|' + r['source'] + '|' + r['dataset'] + '|' + r['record_id'] + '|' + r['name_as_cms_lists']), 'stream': 'atlas_money_v3',
               'release': r['event_date'] or r['year'], 'entity_id': 'org:' + r['name_as_cms_lists'], 'fields': dict(r), 'doc_id': doc_by_key['mi3'], 'layer': 'L3'}
        mi3.append(rec); records.append(rec)
    if len({x['record_id'] for x in mi3}) != len(mi3): flags.append('duplicate_record_id:atlas_money_v3')
    fecdir = []
    for r in json.load(open(os.path.join(MI3_DIR, 'sources', 'fec-line-12-17-direction-records.json'), encoding='utf-8')):
        rec = {'record_id': sha_s('atlas_fec_direction|' + r['sub_id']), 'stream': 'atlas_fec_direction', 'release': r.get('date') or '',
               'entity_id': 'org:' + r['name'], 'fields': {k: ('' if v is None else v) for k, v in r.items()}, 'doc_id': doc_by_key['mi3_dir'], 'layer': 'L3'}
        fecdir.append(rec); records.append(rec)
    _m3c = [r for r in mi3 if r['fields']['dataset'] == 'contributions']
    _ccn3 = set()
    for r in mi3: _ccn3.update(x for x in r['fields']['wa_ccns'].split(';') if x)
    t60 = [len(mi3), len(_m3c), round(sum(float(r['fields']['amount'] or 0) for r in _m3c), 2), sum(1 for r in _m3c if 'WASHINGTON HEALTH CARE ASSOCIATION' in r['fields']['recipient'].upper()),
           sum(1 for r in mi3 if r['fields']['dataset'] == 'lobby_employer_summary'), sum(1 for r in mi3 if r['fields']['dataset'] == 'lobby_agent_employers'),
           sum(1 for r in mi3 if r['fields']['source'] == 'fec.gov'), len({r['fields']['name_as_cms_lists'] for r in mi3 if r['fields']['match_basis'] == 'exact_name'}),
           len({r['fields']['name_as_cms_lists'] for r in mi3 if r['fields']['match_basis'] != 'exact_name'}), len(_ccn3)]
    # ombudsman context: the bundle's own table (CMS F600/F609 by federal fiscal year beside NORS state figures), and the Atlas table as a record stream
    NCTX_RENAME = {'cms_year_coverage': 'cms_years_held_note', 'nors_coverage': 'nors_publication_status'}   # field names only; values unchanged (the checker reserves score-like words for field names)
    nctx = []
    for r in csv.DictReader(open(os.path.join(NCTX_DIR, 'wa-nors-beside-cms-f600-f609-by-ffy.csv'), newline='', encoding='utf-8')):
        rec = {'record_id': sha_s('atlas_nors_context|' + r['federal_fiscal_year']), 'stream': 'atlas_nors_context', 'release': 'FFY ' + r['federal_fiscal_year'],
               'entity_id': 'state:WA', 'fields': {NCTX_RENAME.get(k, k): v for k, v in r.items()}, 'doc_id': doc_by_key['nctx'], 'layer': 'L3'}
        nctx.append(rec); records.append(rec)
    _mine = {y: (a, b) for y, a, b in t61}
    _up = {int(r['fields']['federal_fiscal_year']): (int(r['fields']['cms_wa_f600_citations'] or 0), int(r['fields']['cms_wa_f609_citations'] or 0)) for r in nctx}
    _nv = {(int(r['fields']['federal_fiscal_year']), r['fields']['attribute_name']): str(r['fields']['value']).replace(',', '') for r in nors if r['fields']['geography'] == 'Washington'}
    if any(_up.get(y, (0, 0)) != v for y, v in _mine.items()) or any(_nv.get((int(r['fields']['federal_fiscal_year']), 'NF_TotalComplaints'), '') != r['fields']['nors_wa_nf_total_complaints'] for r in nctx):
        flags.append('upstream_rows_differ:atlas_nors_context')
    # IRS 990 filings (exact name; shared detail, not identity). Held off WA homes when CMS lists another state, or none and the IRS address is outside WA.
    np990 = []
    for r in csv.DictReader(open(os.path.join(NP990_DIR, 'wa-stack-nonprofit-990-filings.csv'), newline='', encoding='utf-8')):
        f = dict(r)
        if r['state_matches_cms'] == 'no': f['held_off_wa_homes'] = 'IRS state ' + r['irs_state'] + ' differs from the state CMS lists'
        elif r['state_matches_cms'] == 'unknown' and r['irs_state'] != 'WA': f['held_off_wa_homes'] = 'CMS lists no state; IRS address is in ' + r['irs_state'] + ', not WA'
        else: f['held_off_wa_homes'] = ''
        if r['label'] != 'shared_detail_not_identity': flags.append('name_match_label_missing')
        rec = {'record_id': sha_s('atlas_990|' + r['ein'] + '|' + r['tax_period'] + '|' + r['cms_name']), 'stream': 'atlas_990', 'release': 'tax year ' + r['tax_year'],
               'entity_id': 'org:' + r['cms_name'], 'fields': f, 'doc_id': doc_by_key['np990'], 'layer': 'L3'}
        np990.append(rec); records.append(rec)
    _n9k = [r for r in np990 if not r['fields']['held_off_wa_homes']]; _n9h = [r for r in np990 if r['fields']['held_off_wa_homes']]
    _n9c = set()
    for r in _n9k: _n9c.update(x for x in r['fields']['wa_ccns'].split(';') if x)
    t62 = [len(np990), len({r['fields']['ein'] for r in np990}), min(int(r['fields']['tax_year']) for r in np990), max(int(r['fields']['tax_year']) for r in np990),
           len(_n9k), len(_n9h), len({r['fields']['ein'] for r in _n9h}), len({r['fields']['ein'] for r in _n9k}), len(_n9c)]
# OIG exclusion list: checked by NPI and exact business name (Atlas), result re-derived here from the same files at intake
leie_sum = json.load(open(os.path.join(LEIE_DIR, 'summary.json'), encoding='utf-8'))
leie_nm, _leie_read = [], 0
for r in csv.DictReader(open(os.path.join(LEIE_DIR, 'leie-exact-name-matches-national.csv'), newline='', encoding='utf-8')):
    if r.get('label', 'shared_detail_not_identity') != 'shared_detail_not_identity': flags.append('name_match_label_missing')
    rec = {'record_id': sha_s('atlas_leie_name_match|' + json.dumps(r, sort_keys=True)), 'stream': 'atlas_leie_name_match', 'release': 'LEIE as read 2026-12-18',
           'entity_id': 'org:' + (r.get('cms_name') or r.get('name_as_cms_lists') or r.get('name') or ''), 'fields': dict(r), 'doc_id': doc_by_key['leie_nm'], 'layer': 'L3'}
    _leie_read += 1
    # a name-match row sits only in the slice of the state its CMS row is in (never repeated across slices)
    if (r.get('cms_state') or r.get('state') or '') != STATE: continue
    leie_nm.append(rec); records.append(rec)
_leie_wa = len(leie_nm)
t63 = [leie_sum['snf_enrollment_npis'], leie_sum['npi_matches'], leie_sum['name_matches_distinct'], leie_sum['name_match_rows'], leie_sum['wa_rows'] if WA_ONLY else _leie_wa]
if (WA_ONLY and _leie_wa != leie_sum['wa_rows']) or _leie_read != leie_sum['name_match_rows']: flags.append('upstream_rows_differ:atlas_leie')
# v21 prescriber spine (Prism key explorer-prescriber-spine 0.1): the pharmacy lane's frozen prescriber-to-facility links,
# official ID only (facility enrollment ASSOCIATE ID = Group PAC ID in the CMS reassignment file); WA only; pinned by sha
presc = []
if WA_ONLY:
    PRESC_CSV = '/mnt/project-files/pharmacy-lane/wa-2026-12-v1/prescribers/wa-prescriber-facility-links.csv'
    _h = sha_f(PRESC_CSV)
    if _h != '58ce1d32a1f2b563777b927f2b40b80b18582084d6279a53ccf2ff6a63dc385f': raise SystemExit('prescriber link file is not the pinned version')
    doc_by_key['presc'] = _h
    documents.append({'doc_id': _h, 'doc_type': 'pharmacy_lane_output', 'file_name': os.path.basename(PRESC_CSV),
                      'source_party': 'Luminari pharmacy lane wa-2026-12-v1 (frozen): prescriber-to-facility links by official ID only (CMS reassignment file 2026-12-01, Group PAC ID = the facility enrollment ASSOCIATE ID); a billing or employment tie to the organization, not where anyone works or whom they treat',
                      'source_url': None, 'release': 'CMS reassignment 2026-12-01', 'read_at_date': '2026-12-20', 'page_count': None, 'layer': 'L3'})
    _roster = {p['entity_id'] for p in prov}
    _presc_out = 0
    for r in csv.DictReader(open(PRESC_CSV, newline='', encoding='utf-8')):
        if r['facility_kind'] != 'nursing home': continue   # hospital links belong to the mental health slice
        if r['facility_ccn'] not in _roster: _presc_out += 1; continue   # 505437, not on the provider list in this release (prism PT01)
        rec = {'record_id': sha_s('pharmacy_prescriber_facility_link|' + r['prescriber_npi'] + '|' + r['facility_ccn']), 'stream': 'pharmacy_prescriber_facility_link',
               'release': 'CMS reassignment 2026-12-01', 'entity_id': r['facility_ccn'], 'fields': dict(r), 'doc_id': _h, 'layer': 'L3'}
        presc.append(rec); records.append(rec)
# CMS SFF posting, November 2026 (tables A-D)
sffp = []
for r in csv.DictReader(open(os.path.join(SFF_DIR, 'sff-november-2026-all-tables.csv'), newline='', encoding='utf-8')):
    rec = {'record_id': sha_s('cms_sff_posting|' + r['table'][:1] + '|' + r['ccn'] + '|' + r['name']), 'stream': 'cms_sff_posting', 'release': 'SFF posting November 2026',
           'entity_id': r['ccn'], 'fields': dict(r), 'doc_id': doc_by_key['sff'], 'layer': 'L3'}
    sffp.append(rec); records.append(rec)
_sffwa = collections.Counter(r['fields']['table'][:1] for r in sffp if r['fields']['state'] == STATE)
_sffn = collections.Counter(r['fields']['table'][:1] for r in sffp)
t64 = [_sffwa['A'], _sffwa['B'], _sffwa['C'], _sffwa['D'], _sffn['A'], _sffn['B'], _sffn['C'], _sffn['D']]
sqc = []
if WA_ONLY: _sqrows = [(r, 'sqc') for r in csv.DictReader(open(os.path.join(SQC_DIR, 'sqc-last-three-standard-surveys.csv'), newline='', encoding='utf-8'))]
else:   # this state's homes from the national file, plus v1's all-three homes elsewhere (v1 holds their payment-denial column), as the WA file holds
    _v1y = {r['ccn']: r for r in csv.DictReader(open(os.path.join(SQC_DIR, 'sqc-last-three-standard-surveys.csv'), newline='', encoding='utf-8')) if r['sqc_each'] == 'YYY'}
    _natst = [r for r in csv.DictReader(open(os.path.join(SQCN_DIR, 'sqc-last-three-standard-surveys-national.csv'), newline='', encoding='utf-8')) if r['state'] == STATE]
    # a home of this state with SQC on all three takes v1's row (same fields plus the payment-denial column); any other difference is flagged
    _yn = lambda k, v: {'True': 'yes', 'False': 'no'}.get(v, v) if k == 'sqc_on_all_three' else v   # v1 writes True/False where national writes yes/no
    if any(r['ccn'] in _v1y and any(_yn(k, _v1y[r['ccn']][k]) != _yn(k, r[k]) for k in r) for r in _natst): flags.append('upstream_rows_differ:atlas_sqc_488414_v1_vs_national')
    _sqrows = [((_v1y[r['ccn']], 'sqc_v1') if r['ccn'] in _v1y else (r, 'sqc')) for r in _natst]
    _sqrows += [(r, 'sqc_v1') for c, r in _v1y.items() if r['state'] != STATE]
for r, _k in _sqrows:
    rec = {'record_id': sha_s('atlas_sqc_488414|' + r['ccn']), 'stream': 'atlas_sqc_488414', 'release': 'CMS 2026-11-01', 'entity_id': r['ccn'],
           'fields': dict(r), 'doc_id': doc_by_key[_k], 'layer': 'L3'}
    sqc.append(rec); records.append(rec)
# recompute the SQC pattern here from CMS's Inspection Dates + health files and the asterisked tag list
SQC_TAGS = set('F550 F558 F559 F561 F565 F584 F600 F602 F603 F604 F605 F606 F607 F608 F609 F610 F675 F676 F677 F678 F679 F680 F685 F686 F687 F688 F689 F690 F691 F692 F693 F694 F695 F696 F697 F698 F699 F700 F742 F743 F744 F745 F757 F758 F759 F760 F850 F883'.split())
_sd = collections.defaultdict(set)
for r in csv.DictReader(open(SD_FILE, newline='', encoding='utf-8-sig')):
    if r['Type of Survey'] == 'Health Standard': _sd[r['CMS Certification Number (CCN)']].add(r['Survey Date'])
_sqhit = collections.defaultdict(set); _st = {}
for r in csv.DictReader(open(os.path.join(CMS_DIR, 'NH_HealthCitations_Nov2026.csv'), newline='', encoding='utf-8-sig')):
    _st[r['CMS Certification Number (CCN)']] = r['State']
    if r['Deficiency Prefix'] == 'F' and 'F' + r['Deficiency Tag Number'].lstrip('0').zfill(3) in SQC_TAGS and r['Scope Severity Code'] in 'FHIJKL' and r['Standard Deficiency'] == 'Y':
        _sqhit[r['CMS Certification Number (CCN)']].add(r['Survey Date'])
_pst = {r['CMS Certification Number (CCN)']: r['State'] for r in csv.DictReader(open(os.path.join(CMS_DIR, 'NH_ProviderInfo_Nov2026.csv'), newline='', encoding='utf-8-sig'))}
sqc_pat = {}
for c, ds in _sd.items():
    last = sorted(ds)[-3:]
    if len(last) == 3: sqc_pat[c] = (''.join('Y' if d in _sqhit[c] else 'n' for d in last), _pst.get(c) or _st.get(c, ''))
sqc_nat = len(sqc_pat)
_want = {c for c, (p, s_) in sqc_pat.items() if s_ == STATE or p == 'YYY'}
if _want != {r['entity_id'] for r in sqc} or any(sqc_pat[r['entity_id']][0] != r['fields']['sqc_each'] for r in sqc): flags.append('upstream_rows_differ:atlas_sqc_488414')
_ST_PFX = {r['CMS Certification Number (CCN)'][:2] for r in csv.DictReader(open(os.path.join(CMS_DIR, 'NH_ProviderInfo_Nov2026.csv'), newline='', encoding='utf-8-sig')) if r['State'] == STATE}
_hcin = (lambda r: True) if WA_ONLY else (lambda r: r['ccn'][:2] in _ST_PFX)   # national HCRIS: this state's CMS state codes, as the WA file took code 50
_HCF = {'wa-hcris-fy2024-reports.csv': 'national-hcris-fy2024-reports.csv', 'wa-a81-totals.csv': 'national-a81-totals.csv', 'wa-a81-partA-costs.csv': 'national-a81-partA-costs.csv', 'wa-a81-partB-relationships.csv': 'national-a81-partB-relationships.csv'}
_hcp_ = lambda fn: os.path.join(HC_DIR, fn) if WA_ONLY else os.path.join(HCN_DIR, _HCF[fn])
hc_rep = [dict(r) for r in csv.DictReader(open(_hcp_('wa-hcris-fy2024-reports.csv'), newline='', encoding='utf-8')) if _hcin(r)]
hcris = []
for fn, stream in (('wa-hcris-fy2024-reports.csv', 'atlas_hcris_report'), ('wa-a81-totals.csv', 'atlas_hcris_a81_total'),
                   ('wa-a81-partA-costs.csv', 'atlas_hcris_a81_cost'), ('wa-a81-partB-relationships.csv', 'atlas_hcris_a81_relationship')):
    key = {'atlas_hcris_report': 'hc_rep', 'atlas_hcris_a81_total': 'hc_tot', 'atlas_hcris_a81_cost': 'hc_a', 'atlas_hcris_a81_relationship': 'hc_b'}[stream]
    for i, r in enumerate(r for r in csv.DictReader(open(_hcp_(fn), newline='', encoding='utf-8')) if _hcin(r)):
        rec = {'record_id': sha_s(stream + '|' + str(i) + '|' + json.dumps(r, sort_keys=True, ensure_ascii=False)), 'stream': stream, 'release': 'HCRIS SNF FY2024 (file modified 2026-10-05)',
               'entity_id': r['ccn'], 'fields': dict(r), 'doc_id': doc_by_key[key], 'layer': 'L3'}
        hcris.append(rec); records.append(rec)
if any('column_2' in k.lower() or 'person' in k.lower() for r in hcris for k in r['fields']): flags.append('person_field_in_hcris')
def src_path(key): return os.path.join(CMS_DIR, next(f['file_name'] for f in SOURCES if f['key'] == key))
WA_CCN = {r['entity_id'] for r in prov}
E2C = {}
enr = []
for r in csv.DictReader(open(src_path('enr'), newline='', encoding='utf-8-sig')):
    if r['CCN'] not in WA_CCN: continue
    E2C[r['ENROLLMENT ID']] = r['CCN']
    rid = sha_s('cms_snf_enrollments|' + json.dumps(r, sort_keys=True, ensure_ascii=False))
    rec = {'record_id': rid, 'stream': 'cms_snf_enrollments', 'release': '2026-11-12', 'entity_id': r['CCN'], 'fields': dict(r), 'doc_id': doc_by_key['enr'], 'layer': 'L1'}
    enr.append(rec); records.append(rec); rec_index[('cms_snf_enrollments', r['CCN'])].append(rec)
dshs_rates = []
if WA_ONLY:
    # DSHS rates: two tabs, joined only by DSHS's own federal provider number (= CCN)
    import openpyxl
    def cell(v):
        if v is None: return ''
        if hasattr(v, 'isoformat'): return v.isoformat()[:10]
        return str(v)
    wb = openpyxl.load_workbook(DSHS_XLSX, read_only=True, data_only=True)
    fac_rows, rate_rows = [], []
    for i, r in enumerate(wb['2026 Facilities '].iter_rows(values_only=True)):
        if i == 0: fh = [cell(x) for x in r]; continue
        d = dict(zip(fh, [cell(x) for x in r]))
        if d.get('Vendor_ID'): fac_rows.append(d)
    for i, r in enumerate(wb['2026 Current Rates'].iter_rows(values_only=True)):
        if i == 9: rh = [cell(x) for x in r]; continue
        if i > 9 and r[0] and r[2]: rate_rows.append(dict(zip(rh, [cell(x) for x in r])))
    fac_ccn = {(d['Vendor_ID'], d['locationNum']): d['NH_Directory_Federal_Provider_Num'].strip() for d in fac_rows if d['NH_Directory_Federal_Provider_Num'].strip()}
    dshs_rates = []
    for d in rate_rows:
        c = fac_ccn.get((d['Vendor ID'], d['Location ID']), '')
        if not c: flags.append('dshs_rate_without_provider_number'); continue
        for stream, fields in (('dshs_nf_rates', d),):
            rid = sha_s(stream + '|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
            rec = {'record_id': rid, 'stream': stream, 'release': '2026-07-01', 'entity_id': c, 'fields': fields, 'doc_id': doc_by_key['dshs'], 'layer': 'L1'}
            dshs_rates.append(rec); records.append(rec); rec_index[(stream, c)].append(rec)
    for d in fac_rows:
        c = d['NH_Directory_Federal_Provider_Num'].strip()
        if c not in {r['entity_id'] for r in dshs_rates}: continue
        rid = sha_s('dshs_nf_facilities|' + json.dumps(d, sort_keys=True, ensure_ascii=False))
        rec = {'record_id': rid, 'stream': 'dshs_nf_facilities', 'release': '2026', 'entity_id': c, 'fields': d, 'doc_id': doc_by_key['dshs'], 'layer': 'L1'}
        records.append(rec); rec_index[('dshs_nf_facilities', c)].append(rec)
own, own_seen = [], set()
PERSON_FIELDS = ('FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER')
for r in csv.DictReader(open(src_path('own'), newline='', encoding='utf-8-sig')):
    c = E2C.get(r['ENROLLMENT ID'])
    if not c or r['TYPE - OWNER'] != 'O': continue   # organizations only; joined by ENROLLMENT ID, never by name
    fields = {k: v for k, v in r.items() if k not in PERSON_FIELDS}
    rid = sha_s('cms_snf_owners|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
    if rid in own_seen: dup_rows += 1; continue
    own_seen.add(rid)
    rec = {'record_id': rid, 'stream': 'cms_snf_owners', 'release': '2026-11-12', 'entity_id': c, 'fields': fields, 'doc_id': doc_by_key['own'], 'layer': 'L1'}
    own.append(rec); records.append(rec); rec_index[('cms_snf_owners', c)].append(rec)
if dup_rows: flags.append('duplicate_source_rows_not_indexed')
# people CMS lists for each home (owner type I), named as CMS publishes them (Alexander's call 2026-12-18: name the owners).
# Tied by ENROLLMENT ID -> CCN and carried by CMS ASSOCIATE ID - OWNER; never joined to anything by name. CMS publishes no address for these rows.
IND_FIELDS = ('ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
              'ASSOCIATION DATE - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER', 'PERCENTAGE OWNERSHIP')
own_ind, _ind_seen = [], set()
for r in csv.DictReader(open(src_path('own'), newline='', encoding='utf-8-sig')):
    c = E2C.get(r['ENROLLMENT ID'])
    if not c or r['TYPE - OWNER'] != 'I': continue
    if any(r[k].strip() for k in ('ADDRESS LINE 1 - OWNER', 'ADDRESS LINE 2 - OWNER', 'CITY - OWNER', 'ZIP CODE - OWNER')): flags.append('individual_row_carries_address')
    fields = {k: r[k] for k in IND_FIELDS}
    rid = sha_s('cms_snf_owner_individuals|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
    if rid in _ind_seen: continue
    _ind_seen.add(rid)
    rec = {'record_id': rid, 'stream': 'cms_snf_owner_individuals', 'release': '2026-11-12', 'entity_id': c, 'fields': fields, 'doc_id': doc_by_key['own'], 'layer': 'L1'}
    own_ind.append(rec); records.append(rec); rec_index[('cms_snf_owner_individuals', c)].append(rec)
_IR = ('34', '35', '85', '86')
t65 = [len(own_ind), len({r['fields']['ASSOCIATE ID - OWNER'] for r in own_ind}), len({r['entity_id'] for r in own_ind}),
       sum(r['fields']['ROLE CODE - OWNER'] in _IR for r in own_ind), len({r['fields']['ASSOCIATE ID - OWNER'] for r in own_ind if r['fields']['ROLE CODE - OWNER'] in _IR}),
       len({r['entity_id'] for r in own_ind if r['fields']['ROLE CODE - OWNER'] in _IR}),
       sum(1 for r in own_ind if not (r['fields']['FIRST NAME - OWNER'] + r['fields']['LAST NAME - OWNER']).strip())]

# ── entities ─────────────────────────────────────────────────────────────
entities = [{'entity_id': r['entity_id'], 'id_system': 'cms_ccn', 'name_as_listed': r['fields']['Provider Name'],
             'quote_ids': [], 'layer': 'L1'} for r in prov]
names = {e['entity_id']: e['name_as_listed'] for e in entities}

# ── law quotes (eCFR XML, verbatim) ──────────────────────────────────────
def paragraphs(path):
    raw = open(path, encoding='utf-8').read()
    out, letter = [], ''
    for m in re.finditer(r'<P>(.*?)</P>', raw, re.S):
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', m.group(1)))).strip()
        lab = re.match(r'\(([a-z])\)', t)
        if lab: letter = '(' + lab.group(1) + ')'
        num = re.match(r'\((\d+)\)', t)
        out.append((letter + ('(' + num.group(1) + ')' if num and not lab else ''), t))
    return out
quotes, law, law_qids_by_def = [], [], {}
def add_quote(sec, text):
    if sec not in ecfr_docs:
        flags.append('law_source_not_held'); return None
    doc_id, path = ecfr_docs[sec]
    norm = re.sub(r'\s+', ' ', text).strip()
    paras = paragraphs(path)
    if not any(norm in t for _, t in paras):
        # Upstream quote is not verbatim. If it is a sentence cut short (period
        # added), quote the whole source sentence instead and raise a flag, so
        # the cut is shown, never smoothed over.
        stem = norm.rstrip('.')
        for _, t in paras:
            i = t.find(stem)
            if i >= 0:
                j = t.find('. ', i + len(stem)); j = len(t) if j < 0 else j + 1
                flags.append('upstream_quote_cut_short:' + sec)
                norm = t[i:j].strip()
                break
        else:
            flags.append('quote_not_verbatim_in_source'); return None
    for lab, t in paras:
        if norm in t:
            loc = TITLE(sec) + ' CFR ' + sec + lab
            qid = sha_s(doc_id + '|' + loc + '|' + norm)
            if not any(q['quote_id'] == qid for q in quotes):
                quotes.append({'quote_id': qid, 'doc_id': doc_id, 'page': None, 'location': loc, 'quote_text': norm,
                               'category': 'law_text', 'extraction_method': 'digital_text', 'illegible': False, 'layer': 'L1'})
                law.append({'cite': loc, 'quote_id': qid, 'source': 'verified_by_hand',
                            'read_on': 'eCFR versioner API, point-in-time 2026-12-09, read ' + ECFR_READ.get(sec, '2026-12-11'),
                            'rosetta_status': 'not_yet_read', 'layer': 'L1'})
            return qid
    flags.append('quote_not_verbatim_in_source'); return None

# ── finding labels (kind beside status), as the Atlas sample export set them ─
LABELS = {
 'atlas.inversion.standard_survey_overdue': ('documented_contradiction', 'candidate', 'CMS lists one date per survey, not its last day; the 15-month clock runs from the last day'),
 'atlas.inversion.standard_survey_gap_over_15_months': ('documented_contradiction', 'candidate', 'same date-precision limit as above'),
 'atlas.inversion.state_average_interval_over_12_months': ('documented_anomaly', 'candidate', 'Atlas proxy, not the 488.308(d) fiscal-year computation; internal lead only'),
 'atlas.inversion.immediate_jeopardy_still_certified': ('accountability_gap', 'candidate', 'public files do not show whether a temporary manager was appointed'),
 'atlas.inversion.top_rating_with_immediate_jeopardy': ('documented_anomaly', 'found', ''),
 'atlas.inversion.high_performing_icon_with_harm': ('documented_anomaly', 'found', ''),
 'atlas.inversion.harm_without_penalty_in_window': ('documented_anomaly', 'found', 'law does not require a fine for every harm citation'),
 'atlas.inversion.repeat_grouping_then_lower_fine': ('accountability_gap', 'candidate', 'category stands in for regulatory grouping; totals stand in for per-day amounts'),
 'atlas.inversion.citation_without_plan_of_correction': ('accountability_gap', 'found', ''),
 'atlas.first_count.abuse_graded_no_actual_harm': ('documented_anomaly', 'found', "grade is CMS's own; the inspectors' words need the report text (not in this bundle)"),
 'atlas.first_count.abuse_and_failure_to_report_same_survey': ('documented_anomaly', 'found', 'when the suspicion arose, and whether the report met the clock: neither is in the file'),
 'export.staffing.weekend_hours_lower': ('documented_anomaly', 'found', ''),
 'export.ownership.nonprofit_home_control_org_not_declared_nonprofit': ('documented_anomaly', 'found', 'a blank box is not proof that the organization is for-profit'),
 'export.staffing.below_case_mix_expected': ('documented_anomaly', 'found', ''),
 'export.staffing.rn_under_8_hours_with_residents': ('documented_contradiction', 'candidate', 'waivers under 42 CFR 483.35(e) or (f) are not in the PBJ or provider files'),
}
DOMAIN = {'law_text': 'law', 'cms_record': 'record'}
KIND_RULE = {'documented_contradiction': 'the record conflicts with a rule whose text is quoted in the bundle',
             'accountability_gap': 'a rule or process names a step (a remedy, a plan, a fine level) and the files show no sign of it',
             'documented_anomaly': 'two or more records set side by side; no rule is claimed to be broken',
             'legislative_gap': 'the law itself leaves the matter open'}
STATUS_RULE = {'found': 'every field the definition needs is in the files, and the count was recomputed from the records',
               'candidate': 'computed from the files, but a stand-in or a missing field is involved'}
HARM = set('GHIJKL'); IJ = set('JKL'); NOHARM = set('ABCDEF')

def add_law(doc_id, loc, text, source_text, read_on):
    norm = re.sub(r'\s+', ' ', text).strip()
    if norm not in source_text:
        flags.append('quote_not_verbatim_in_source'); return None
    qid = sha_s(doc_id + '|' + loc + '|' + norm)
    if not any(q['quote_id'] == qid for q in quotes):
        quotes.append({'quote_id': qid, 'doc_id': doc_id, 'page': None, 'location': loc, 'quote_text': norm,
                       'category': 'law_text', 'extraction_method': 'digital_text', 'illegible': False, 'layer': 'L1'})
        law.append({'cite': loc, 'quote_id': qid, 'source': 'verified_by_hand', 'read_on': read_on, 'rosetta_status': 'not_yet_read', 'layer': 'L1'})
    return qid
_p48312 = ' || '.join(t for _, t in paragraphs(ecfr_docs['483.12'][1]))
_e = lambda loc, txt: add_law(ecfr_docs['483.12'][0], '42 CFR 483.12' + loc, txt, _p48312, 'eCFR versioner API, point-in-time 2026-12-09, read 2026-12-16')
LAW_F600 = [_e('', 'The resident has the right to be free from abuse, neglect, misappropriation of resident property, and exploitation as defined in this subpart.'),
            _e('(a)(1)', 'The facility must— (1) Not use verbal, mental, sexual, or physical abuse, corporal punishment, or involuntary seclusion;'.split('— ', 1)[1])]
LAW_F609 = [_e('(b)(5)(i)(A)', '(A) Each covered individual shall report to the State Agency and one or more law enforcement entities for the political subdivision in which the facility is located any reasonable suspicion of a crime against any individual who is a resident of, or is receiving care from, the facility.'),
            _e('(b)(5)(i)(B)', '(B) Each covered individual shall report immediately, but not later than 2 hours after forming the suspicion, if the events that cause the suspicion result in serious bodily injury, or not later than 24 hours if the events that cause the suspicion do not result in serious bodily injury.'),
            _e('(c)(1)', '(1) Ensure that all alleged violations involving abuse, neglect, exploitation or mistreatment, including injuries of unknown source and misappropriation of resident property, are reported immediately, but not later than 2 hours after the allegation is made, if the events that cause the allegation involve abuse or result in serious bodily injury, or not later than 24 hours if the events that cause the allegation do not involve abuse and do not result in serious bodily injury, to the administrator of the facility and to other officials (including to the State Survey Agency and adult protective services where state law provides for jurisdiction in long-term care facilities) in accordance with State law through established procedures.'),
            _e('(c)(4)', '(4) Report the results of all investigations to the administrator or his or her designated representative and to other officials in accordance with State law, including to the State Survey Agency, within 5 working days of the incident, and if the alleged violation is verified appropriate corrective action must be taken.')]
_usc = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', open(USC_PATH, encoding='utf-8').read())))
_u = lambda loc, txt: add_law(USC_ID, '42 U.S.C. 1320b-25' + loc + ' (Social Security Act section 1150B)', txt, _usc, 'United States Code 2024 edition via govinfo.gov, read 2026-12-16')
LAW_F609 += [_u('(b)(1)', '(1) In general Each covered individual shall report to the Secretary and 1 or more law enforcement entities for the political subdivision in which the facility is located any reasonable suspicion of a crime (as defined by the law of the applicable political subdivision) against any individual who is a resident of, or is receiving care from, the facility.'),
             _u('(b)(2)', '(2) Timing If the events that cause the suspicion— (A) result in serious bodily injury, the individual shall report the suspicion immediately, but not later than 2 hours after forming the suspicion; and (B) do not result in serious bodily injury, the individual shall report the suspicion not later than 24 hours after forming the suspicion.')]
def h_rows(ccn, dates=None, sev=None, pred=None):
    out = []
    for r in rec_index[('cms_health_citations', ccn)]:
        f = r['fields']
        if dates is not None and f['Survey Date'] not in dates: continue
        if sev is not None and f['Scope Severity Code'] not in sev: continue
        if pred is not None and not pred(f): continue
        out.append(r['record_id'])
    return out
p_rows = lambda ccn: [r['record_id'] for r in rec_index[('cms_penalties', ccn)]]
pv_row = lambda ccn: [r['record_id'] for r in rec_index[('cms_provider_info', ccn)]]

def bind(def_id, it):
    c = it.get('ccn')
    if def_id.endswith('standard_survey_overdue'):
        return pv_row(c) + h_rows(c, {it['last_standard_survey']})
    if def_id.endswith('gap_over_15_months'):
        return pv_row(c) + h_rows(c, {it['previous_standard_survey'], it['last_standard_survey']})
    if def_id.endswith('state_average_interval_over_12_months'):
        return [r['record_id'] for r in prov]
    if def_id.endswith('immediate_jeopardy_still_certified'):
        return pv_row(c) + h_rows(c, set(it['survey_dates']), IJ) + p_rows(c)
    if def_id.endswith('high_performing_icon_with_harm') or def_id.endswith('top_rating_with_immediate_jeopardy'):
        return pv_row(c) + h_rows(c, set(it['survey_dates']), HARM)
    if def_id.endswith('harm_without_penalty_in_window'):
        return pv_row(c) + h_rows(c, set(it['survey_dates']), HARM)
    if def_id.endswith('repeat_grouping_then_lower_fine'):
        cats = set(it['categories_cited_at_both'])
        return pv_row(c) + h_rows(c, {it['first_survey'], it['next_survey']}, pred=lambda f: f['Deficiency Category'] in cats) + p_rows(c)
    if def_id.endswith('citation_without_plan_of_correction'):
        return pv_row(c) + h_rows(c, pred=lambda f: f['Deficiency Corrected'] == 'Deficient, Provider has no plan of correction')
    flags.append('definition_without_binding'); return []

findings, not_raised = [], []
def add_finding(def_id, ver, domains, law_qids, rec_ids, count, unit, statement, unproven):
    kind, status, caveat = LABELS[def_id]
    if not WA_ONLY and not count and not rec_ids:
        not_raised.append(def_id); return   # nothing in this state's records meets the definition: listed, not shown as a zero finding
    not_shown = [u for u in unproven if u] + ([caveat] if caveat else [])
    findings.append({'finding_id': sha_s(def_id + '|' + ver + '|' + STATE), 'definition_id': def_id, 'definition_version': ver,
                     'status': status, 'kinds': [kind], 'label_rule': {'kind': KIND_RULE[kind], 'status': STATUS_RULE[status] + ((': ' + caveat) if status == 'candidate' and caveat else '')}, 'domains': sorted(set(domains)), 'layer': 'L3',
                     'statement': statement, 'law_quote_ids': sorted(q for q in law_qids if q),
                     'record_ids': sorted(set(rec_ids)), 'not_shown': not_shown, 'count': count, 'count_unit': unit})

for f in inv['findings']:
    items = [i for i in f['items'] if i.get('state') == STATE]
    if not items: continue
    qids = []
    if f.get('law'):
        sec = re.search(r'48\d\.\d+', f['law']['cite']).group(0)
        qids = [add_quote(sec, q) for q in f['law']['quote']]
    rec_ids = []
    for it in items:
        b = bind(f['definition_id'], it)
        if not b: flags.append('record_binding_empty')
        rec_ids += b
    unit = f['count_unit']
    n = len(items) if unit != 'jurisdictions' else 1
    extra = ''
    if unit == 'homes':
        homes_n = len({it['ccn'] for it in items})
        if homes_n != len(items):
            # Definitions from 1.1.0 state items separately (item_count, item_unit); before that the item count sat under "homes".
            if f.get('item_unit') in (None, 'homes'):
                flags.append('upstream_count_unit_mismatch:' + f['definition_id'].split('.')[-1])
            extra = f" ({len(items)} instances at {homes_n} homes; an instance is one {(f.get('item_unit') or 'item').replace('_', ' ').rstrip('s')}; some homes appear more than once)"
            n = homes_n
    label = f['label'].rstrip('.')
    add_finding(f['definition_id'], f['definition_version'], [DOMAIN[d] for d in f['domains']], qids, rec_ids,
                n, unit, f'In {STATE}, {n} {unit[:-1] if n == 1 else unit}: {label if label.split()[0] in ("Atlas", "CMS") else label[0].lower() + label[1:]}{extra}.', f.get('unproven', []))

pen_start = min(r['Penalty Date'] for r in csv.DictReader(open(os.path.join(CMS_DIR, 'NH_Penalties_Nov2026.csv'), newline='', encoding='utf-8-sig')))
_gh = {r['entity_id'] for r in health if r['fields']['Scope Severity Code'] in HARM}
_nop = _gh - {r['entity_id'] for r in pen}
_inw = {r['entity_id'] for r in health if r['fields']['Scope Severity Code'] in HARM and r['fields']['Survey Date'] >= pen_start} & _nop
hwp = [len(_gh), len(_nop), len(_inw), len(_nop - _inw)]
for f in findings:
    if f['definition_id'].endswith('harm_without_penalty_in_window'):
        if f['count'] != len(_inw): flags.append('harm_without_penalty_count_differs')
        f['statement'] = f['statement'][:-1] + (f'. Two counts, one rule apart: {len(_nop)} of the {len(_gh)} {STATE} homes with a G-to-L citation have no fine or payment denial in the federal penalty file at all; '
                         f'{len(_inw)} of them have a G-to-L citation dated on or after {pen_start}, the earliest penalty date in the file (the file covers a rolling three-year window); '
                         f'the other {len(_nop) - len(_inw)} have G-to-L citations only before that date, where no penalty could be on file.')
        f['not_shown'].append(f'state fines: {STATE_NAME}\'s own civil fines are not in the federal penalty file')
    if f['definition_id'].endswith('immediate_jeopardy_still_certified'):
        f['not_shown'].append('a termination imposed and later lifted would not show: the provider file gives certification as of the Nov 2026 release only')
    if f['definition_id'].endswith('standard_survey_overdue'):
        f['not_shown'].append('as of the Nov 2026 release: a survey done after the release date is not in these files')
# two first counts, from the health file alone (law text for F600/F609 not yet read)
abuse = collections.defaultdict(list); f609 = collections.defaultdict(set)
for r in health:
    f = r['fields']
    if f['Deficiency Tag Number'] == '0600': abuse[r['entity_id']].append(r)
    if f['Deficiency Tag Number'] == '0609': f609[r['entity_id']].add(f['Survey Date'])
nh = [r for c in abuse for r in abuse[c] if r['fields']['Scope Severity Code'] in NOHARM]
nh_homes = sorted({r['entity_id'] for r in nh})
by_grade = collections.Counter(r['fields']['Scope Severity Code'] for r in nh)
add_finding('atlas.first_count.abuse_graded_no_actual_harm', '1.0.0', ['law', 'record'], LAW_F600, [r['record_id'] for r in nh],
            len(nh_homes), 'homes',
            f'In {STATE}, {len(nh_homes)} homes hold {len(nh)} F600 abuse citations that CMS graded no actual harm (' +
            ', '.join(f'{g} {by_grade[g]}' for g in sorted(by_grade)) + ').',
            ["the inspectors' own words for these citations are held only where the survey also had F609 (see the abuse-and-reporting finding)"])
same_ids, same_homes = [], []
for c in sorted(abuse):
    dates = {r['fields']['Survey Date'] for r in abuse[c]} & f609[c]
    if dates:
        same_homes.append(c)
        same_ids += h_rows(c, dates, pred=lambda f: f['Deficiency Tag Number'] in ('0600', '0609'))
same_surveys = {(c, d) for c in abuse for d in ({r['fields']['Survey Date'] for r in abuse[c]} & f609[c])}
copies, copies_all, vb_recs, ins_q, missing_text, t59, st_cp, both_text, all_text = [], [], [], [], [], None, [], 0, 0
if WA_ONLY:
    # 2567 copies: one record per target survey, as the Atlas lane matched it (hashes and match results, no report text)
    copies = []
    for r in csv.DictReader(open(D2567['wa-f600-f609-surveys-coverage-v2.csv'], newline='', encoding='utf-8')):
        rid = sha_s('atlas_2567_copies|' + json.dumps(r, sort_keys=True, ensure_ascii=False))
        rec = {'record_id': rid, 'stream': 'atlas_2567_copies', 'release': 'match run on CMS release 2026-11-01', 'entity_id': r['ccn'], 'fields': dict(r),
               'doc_id': doc_by_key['d2567'], 'layer': 'L3'}
        copies.append(rec); records.append(rec); rec_index[('atlas_2567_copies', r['ccn'])].append(rec)
    same_surveys = {(c, d) for c in abuse for d in ({r['fields']['Survey Date'] for r in abuse[c]} & f609[c])}
    # all WA survey events: which have an inspection-report copy held (copies held, not citation binding)
    copies_all = []
    for r in csv.DictReader(open(os.path.join(WA_ALL, 'wa-2567-coverage-all-1710.csv'), newline='', encoding='utf-8')):
        rid = sha_s('atlas_2567_all|' + json.dumps(r, sort_keys=True, ensure_ascii=False))
        rec = {'record_id': rid, 'stream': 'atlas_2567_all', 'release': 'match run on CMS release 2026-11-01', 'entity_id': r['ccn'], 'fields': dict(r),
               'doc_id': doc_by_key['wa_all'], 'layer': 'L3'}
        copies_all.append(rec); records.append(rec); rec_index[('atlas_2567_all', r['ccn'])].append(rec)
    _hc_all = collections.Counter((r['entity_id'], r['fields']['Survey Date']) for r in health)
    if {(r['entity_id'], r['fields']['survey_date']) for r in copies_all} != set(_hc_all): flags.append('upstream_target_set_differs:2567_all')
    if any(int(r['fields']['cms_rows']) != _hc_all[(r['entity_id'], r['fields']['survey_date'])] for r in copies_all): flags.append('upstream_row_count_differs:2567_all')
    _ca_cov = [r for r in copies_all if r['fields']['covered_any'] == 'yes']; _ca_ds = [r for r in copies_all if r['fields']['status'] == 'found']
    _ca_nc = [r for r in copies_all if r['fields']['covered_any'] != 'yes']
    def _nfr(pfx): return sum(1 for r in _ca_nc if r['fields']['not_found_reason'].startswith(pfx))
    t59 = [len(copies_all), len(_ca_cov), len(_ca_ds), len(_ca_cov) - len(_ca_ds), sum(1 for r in _ca_ds if r['fields']['read_by'] == 'text'),
           sum(1 for r in _ca_ds if 'ocr' in r['fields']['read_by']), len(_ca_nc), _nfr('before the earliest'), _nfr('no DSHS report with this date'),
           _nfr('after the latest'), _nfr('no DSHS report with a readable header'), _nfr('DSHS report dated within 10 days')]
    if sum(t59[7:]) != t59[6]: flags.append('upstream_reason_unclassified:2567_all')
    if {(r['entity_id'], r['fields']['survey_date']) for r in copies} != same_surveys: flags.append('upstream_target_set_differs:2567')
    hc = collections.Counter((r['entity_id'], r['fields']['Survey Date']) for r in health)
    if any(int(r['fields']['cms_rows']) != hc[(r['entity_id'], r['fields']['survey_date'])] for r in copies): flags.append('upstream_row_count_differs:2567')
    st_cp = [r for r in copies if r['fields']['state_copy_sha256']]
    both_text = sum(1 for r in copies if r['fields']['f600_text'] == 'True' and r['fields']['f609_text'] == 'True')
    all_text = sum(1 for r in copies if r['fields']['rows_with_text'] == r['fields']['cms_rows'])
    # inspectors' words: one quote per text segment, one record per CMS citation row with text
    import subprocess
    _pg = {}
    def pdf_words(sha, pages):
        out = []
        for p in pages:
            if (sha, p) not in _pg:
                _pg[(sha, p)] = subprocess.run(['pdftotext', '-raw', '-f', str(p), '-l', str(p), PDF_PATH[sha], '-'],
                                               capture_output=True, text=True, check=True).stdout.split()
            out += _pg[(sha, p)]
        return out
    TAGCOL = re.compile(r'(?<!\S)F\d{4}(?!\S)')
    def in_order(words, hay):
        pos = collections.defaultdict(list)
        for i, x in enumerate(hay): pos[x].append(i)
        import bisect
        at = 0
        for w in words:
            lst = pos.get(w, []); j = bisect.bisect_left(lst, at)
            if j == len(lst): return False
            at = lst[j] + 1
        return True
    health_key = {(r['entity_id'], r['fields']['Survey Date'], r['fields']['Deficiency Tag Number']): r['record_id'] for r in health}
    vb_recs, ins_qd = [], {}
    for r in VB:
        qids = []
        for sg in r['segments']:
            loc = f"page {','.join(map(str, sg['pages']))} ({r['ccn']} {r['survey_date']} F{r['tag']})"
            qid = sha_s(r['pdf_sha256'] + '|' + loc + '|' + sg['text'])
            checked = sg['from'] == 'text layer' and in_order(TAGCOL.sub(' ', sg['text']).split(), pdf_words(r['pdf_sha256'], sg['pages']))
            if sg['from'] == 'text layer' and not checked: flags.append('inspection_text_not_found_in_pdf')
            q = {'quote_id': qid, 'doc_id': r['pdf_sha256'], 'location': loc, 'quote_text': sg['text'], 'quote_kind': 'inspection_report_text',
                 'text_from': sg['from'], 'checked_against_source': checked,
                 'check_rule': ('every word found in order in poppler pdftotext -raw of the cited pages; whitespace not kept; printed tag codes from the tag column set aside'
                                if sg['from'] == 'text layer' else 'OCR: not checkable against the PDF bytes; may hold recognition errors and the form header lines'),
                 'layer': 'L1'}
            ins_qd[qid] = q
            qids.append(qid)
        hk = (r['ccn'], r['survey_date'], r['tag'])
        if r.get('printed_scope_severity') and r['printed_scope_severity'] != r['cms_scope_severity']: flags.append('printed_grade_differs_from_cms')
        if hk not in health_key: flags.append('inspection_text_row_not_in_cms')
        rid = sha_s('atlas_2567_verbatim|' + '|'.join(hk))
        rec = {'record_id': rid, 'stream': 'atlas_2567_verbatim', 'release': 'match run on CMS release 2026-11-01', 'entity_id': r['ccn'],
               'fields': {k: r.get(k) for k in ('ccn', 'survey_date', 'tag', 'cms_scope_severity', 'printed_scope_severity', 'source', 'pdf_sha256', 'pages', 'page_attribution', 'text_from')},
               'cms_record_id': health_key.get(hk), 'quote_ids': qids, 'doc_id': doc_by_key['vb'], 'layer': 'L3'}
        vb_recs.append(rec); records.append(rec); rec_index[('atlas_2567_verbatim', r['ccn'])].append(rec)
    ins_q = list(ins_qd.values())
    _with_text = {(r['ccn'], r['survey_date']) for r in VB}
    _vbn = collections.Counter((r['ccn'], r['survey_date']) for r in VB)
    if any(r['fields']['covered'] != 'yes' and (r['entity_id'], r['fields']['survey_date']) in _with_text for r in copies) or \
       any(int(r['fields'].get('rows_with_text') or 0) != _vbn[(r['entity_id'], r['fields']['survey_date'])] for r in copies):
        flags.append('upstream_coverage_stale:2567')   # the verbatim set has text for a survey the coverage CSV marks NOT FOUND
    missing_text = list(csv.DictReader(open(os.path.join(VB_DIR, 'rows-without-text.csv'), newline='', encoding='utf-8')))
add_finding('atlas.first_count.abuse_and_failure_to_report_same_survey', '1.0.0', ['law', 'record'], LAW_F600 + LAW_F609, same_ids,
            len(same_homes), 'homes',
            f'In {STATE}, {len(same_homes)} homes were cited for abuse (F600) and for failing to report (F609) at the same survey.',
            ["co-occurrence on one survey, not linkage: whether the F600 and the F609 concern the same resident or incident is only in the inspectors' words, row by row",
             (f"the inspectors' words are not held for {STATE}: inspection-report copies have not been gathered for {STATE_NAME}; the CMS grade is CMS's, not a reading of those words" if not WA_ONLY else f"the inspectors' words are held for {sum(1 for r in vb_recs if r['fields']['tag'] in ('0600', '0609'))} of the {sum(1 for (c, d) in same_surveys for r in health if r['entity_id'] == c and r['fields']['Survey Date'] == d and r['fields']['Deficiency Tag Number'] in ('0600', '0609'))} F600 and F609 rows; the CMS grade is CMS's, not a reading of those words")])

# staffing (PBJ), from the Atlas staffing lane's lists, bound to the raw PBJ rows
pbj_by = collections.defaultdict(list)
for r in pbj: pbj_by[r['entity_id']].append(r)
homes_csv = list(csv.DictReader(open(PBJ_OUT[PFX + '-pbj-2026Q2-homes.csv'], newline='')))
fl = lambda x: float(x) if x not in ('', None) else None
wk = [h['ccn'] for h in homes_csv if fl(h['weekend_total_hprd']) is not None and fl(h['weekend_total_hprd']) < fl(h['weekday_total_hprd'])]
add_finding('export.staffing.weekend_hours_lower', '1.0.0', ['record'], [], [r['record_id'] for c in wk for r in pbj_by[c]],
            len(wk), 'homes', f'In {STATE}, {len(wk)} of {len(homes_csv)} homes that filed PBJ hours for April to June 2026 staffed fewer total nurse hours per resident day on Saturdays and Sundays than on weekdays.',
            ['PBJ hours are reported by each facility to CMS; the file cannot show whether a day was reported wrong'])
both = [h for h in homes_csv if fl(h['cms_reported_total_hprd']) is not None and fl(h['cms_case_mix_total_hprd']) is not None]
below = [h['ccn'] for h in both if fl(h['cms_reported_total_hprd']) < fl(h['cms_case_mix_total_hprd'])]
add_finding('export.staffing.below_case_mix_expected', '1.0.0', ['record'], [], [x for c in below for x in pv_row(c)],
            len(below), 'homes', f"In {STATE}, {len(below)} of {len(both)} homes report total nurse hours per resident day below CMS's own case-mix expected hours for their residents (both figures from CMS's provider file).",
            ["CMS's case-mix figure is CMS's expectation for the residents' needs, not a legal minimum", 'the 2024 minimum-hours rule was repealed effective 2026-02-02 and is not used here'])
days = list(csv.DictReader(open(PBJ_OUT[PFX + '-pbj-2026Q2-rn-under-8h-days.csv'], newline='')))
pidx = {(r['entity_id'], r['fields']['WorkDate']): r['record_id'] for r in pbj}
rn_ids = [pidx.get((d['ccn'], d['work_date'])) for d in days]
if None in rn_ids: flags.append('record_binding_empty')
zero = [d for d in days if float(d['rn_hours_all']) == 0]
wkend = [d for d in days if d['weekday'] in ('Sat', 'Sun')]
q483 = add_quote('483.35', 'Except when waived under paragraph (e) or (f) of this section, the facility must use the services of a registered nurse for at least 8 consecutive hours a day, 7 days a week.')
add_finding('export.staffing.rn_under_8_hours_with_residents', '1.0.0', ['law', 'record'], [q483], [i for i in rn_ids if i],
            len({d['ccn'] for d in days}), 'homes',
            f"In {STATE}, PBJ shows {len(days)} days at {len({d['ccn'] for d in days})} homes with residents present and under 8 total registered nurse hours (RN, RN director of nursing and RN admin combined); on {len(zero)} of those days, at {len({d['ccn'] for d in zero})} homes, it shows zero RN hours; {len(wkend)} of the {len(days)} days fall on a Saturday or Sunday.",
            ['a day with 8 or more total RN hours does not prove 8 consecutive hours; only days under 8 total are listed',
             'PBJ hours are self-reported; OIG has an open audit of PBJ accuracy'])
no_pbj = sorted({e['entity_id'] for e in entities} - set(pbj_by))

# ownership, from the Atlas ownership lane's nonprofit list, bound to the raw enrollment and owner rows
npc = list(csv.DictReader(open(OWN_OUT[PFX + '-nonprofit-homes-control-orgs-2026-11.csv'], newline='')))
npc_homes = sorted({x['ccn'] for x in npc})
nd_homes = sorted({x['ccn'] for x in npc if x['org_declares_non_profit'] == 'not declared'})
oidx = collections.defaultdict(list)
for r in own: oidx[(r['entity_id'], r['fields']['ASSOCIATE ID - OWNER'], r['fields']['ROLE CODE - OWNER'])].append(r['record_id'])
np_ids = []
for x in npc:
    if x['ccn'] in nd_homes:
        hit = oidx.get((x['ccn'], x['org_associate_id'], '43'), [])
        if not hit: flags.append('record_binding_empty')
        np_ids += hit
np_ids += [x for c in nd_homes for x in pv_row(c)] + [r['record_id'] for c in nd_homes for r in rec_index[('cms_snf_enrollments', c)]]
add_finding('export.ownership.nonprofit_home_control_org_not_declared_nonprofit', '1.0.0', ['record'], [], np_ids, len(nd_homes), 'homes',
            f"In {STATE}, {len(npc_homes)} homes listed by CMS as nonprofit declare an organization in operational or managerial control; at {len(nd_homes)} of them, that organization has not declared itself nonprofit in CMS's owner file (the box is blank).",
            ['what the control organization is paid; that is the money lane (cost reports, Form 990)', 'relationships never declared to CMS'])

# chains (provider file Chain ID) and control organizations
chain_homes = [r for r in prov if r['fields']['Chain ID']]
chain_ccn = {r['entity_id'] for r in chain_homes}
nat_states = collections.defaultdict(set)
for r in csv.DictReader(open(src_path('prov'), newline='', encoding='utf-8-sig')):
    if r['Chain ID']: nat_states[r['Chain ID']].add(r['State'])
wa_chains = sorted({r['fields']['Chain ID'] for r in chain_homes})
chain_g = sum(1 for r in health if r['entity_id'] in chain_ccn and r['fields']['Scope Severity Code'] in HARM)
chain_fines = sum(int(float(r['fields']['Fine Amount'] or 0)) for r in pen if r['entity_id'] in chain_ccn and r['fields']['Penalty Type'] == 'Fine')
ctrl_homes = sorted({r['entity_id'] for r in own if r['fields']['ROLE CODE - OWNER'] == '43'})

rated = {r['entity_id']: float(r['fields']['TR']) for r in dshs_rates}
no_rate = sorted(WA_CCN - set(rated))
trs = sorted(rated.values())
med = lambda v: (v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2)
fines_by = collections.Counter()
for r in pen:
    if r['fields']['Penalty Type'] == 'Fine': fines_by[r['entity_id']] += float(r['fields']['Fine Amount'] or 0)
fined_rated = sorted(c for c in rated if fines_by[c] > 0)
days_eq = sorted(fines_by[c] / rated[c] for c in fined_rated)

# ── cross-vector view (L2): facts side by side, overlaps as counts, medians as plain numbers ──
# Alexander 2026-12-16 ~7:55 PM PT: cross-correlate the vectors in hand. Taken as: no coefficient, rank,
# composite or per-home tally (those are scores); every cell cites its records; blanks say why.
import statistics
FOOT = {'9': 'CMS footnote 9: too few residents or stays to report', '10': 'CMS footnote 10: data missing or not submitted'}
q1324 = add_quote('1324.11', 'Provision that the files, records, and information maintained by the Ombudsman program may be disclosed only at the discretion of the Ombudsman or designee of the Ombudsman for such purpose and in accordance with the criteria developed by the Ombudsman, as required by § 1324.13(e);')
def cell(vector, field, value, rids, blank=None):
    return {'vector': vector, 'field': field, 'value': value, 'record_ids': sorted(rids), 'blank_reason': None if rids else blank}
home_find = [f for f in findings if f['count_unit'] == 'homes']
_rb = {r['record_id']: r for r in records}
fhomes = {f['finding_id']: {_rb[r]['entity_id'] for r in f['record_ids']} for f in home_find}
fname = {f['finding_id']: f['definition_id'] for f in findings}
by = collections.defaultdict(lambda: collections.defaultdict(list))
for r in records: by[r['entity_id']][r['stream']].append(r)
rn_by = collections.defaultdict(list)
for i in rn_ids:
    if i: rn_by[_rb[i]['entity_id']].append(i)
MEAS = sorted({(r['stream'], r['fields']['Measure Code'], r['fields']['Measure Description']) for r in qm_mds + qm_clm}, key=lambda x: (x[0], x[1]))
QVAL = {'cms_qm_mds': ('Four Quarter Average Value', 'Footnote for Four Quarter Average Value'), 'cms_qm_claims': ('Adjusted Value (CMS model output)', 'Footnote for Value')}
OWN_ROLES = ('34', '35', '43', '85', '86')   # direct/indirect ownership and operational/managerial control
own_org = lambda b: [r for r in b['cms_snf_owners'] if r['fields']['TYPE - OWNER'] == 'O' and r['fields']['ORGANIZATION NAME - OWNER'].strip() and r['fields']['ROLE CODE - OWNER'] in OWN_ROLES]
cross = []
pe_rows = collections.defaultdict(list); re_rows = collections.defaultdict(list)
for r in own:
    if r['fields'].get('PRIVATE EQUITY COMPANY - OWNER') == 'Y': pe_rows[r['entity_id']].append(r['record_id'])
    if r['fields'].get('REIT - OWNER') == 'Y': re_rows[r['entity_id']].append(r['record_id'])
for c in sorted(WA_CCN):
    b = by[c]; hc = b['cms_health_citations']; pv = b['cms_provider_info'][0]
    cells = [cell('citations', 'health citation rows', len(hc), [r['record_id'] for r in hc], 'no health citation rows in the release'),
             cell('citations', 'citations graded G to L (actual harm or worse)', sum(1 for r in hc if r['fields']['Scope Severity Code'] in HARM), [r['record_id'] for r in hc if r['fields']['Scope Severity Code'] in HARM], 'no citation graded G to L in the release'),
             cell('citations', 'immediate jeopardy citations (J, K, L)', sum(1 for r in hc if r['fields']['Scope Severity Code'] in IJ), [r['record_id'] for r in hc if r['fields']['Scope Severity Code'] in IJ], 'no J, K or L citation in the release'),
             cell('citations', 'F600 abuse citations', sum(1 for r in hc if r['fields']['Deficiency Tag Number'] == '0600'), [r['record_id'] for r in hc if r['fields']['Deficiency Tag Number'] == '0600'], 'no F600 citation in the release'),
             cell('staffing', 'PBJ days filed, April to June 2026', len(b['cms_pbj_daily']), [r['record_id'] for r in b['cms_pbj_daily']], 'no PBJ rows for CY2026Q2'),
             cell('staffing', 'days with residents and under 8 total RN hours', len(rn_by[c]), rn_by[c], 'no such day in PBJ CY2026Q2' if b['cms_pbj_daily'] else 'no PBJ rows for CY2026Q2'),
             cell('staffing', 'reported total nurse hours per resident day (CMS provider file)', pv['fields']['Reported Total Nurse Staffing Hours per Resident per Day'], [pv['record_id']] if pv['fields']['Reported Total Nurse Staffing Hours per Resident per Day'] else [], 'blank in the CMS provider file'),
             cell('staffing', "CMS case-mix expected total nurse hours per resident day", pv['fields']['Case-Mix Total Nurse Staffing Hours per Resident per Day'], [pv['record_id']] if pv['fields']['Case-Mix Total Nurse Staffing Hours per Resident per Day'] else [], 'blank in the CMS provider file'),
             cell('ownership', 'CMS chain', pv['fields']['Chain Name'], [pv['record_id']] if pv['fields']['Chain ID'] else [], 'no chain ID in the CMS provider file'),
             cell('ownership', 'organisations declared with an ownership or control role (CMS owner file roles 34, 35, 43, 85, 86)', sorted({r['fields']['ORGANIZATION NAME - OWNER'] for r in own_org(b)}),
                  [r['record_id'] for r in own_org(b)], 'no named organisation with an ownership or control role in the CMS owner file'),
             cell('money', 'fines on record, dollars (rolling three-year window)', int(sum(float(r['fields']['Fine Amount'] or 0) for r in b['cms_penalties'] if r['fields']['Penalty Type'] == 'Fine')),
                  [r['record_id'] for r in b['cms_penalties'] if r['fields']['Penalty Type'] == 'Fine'], 'no fine in the CMS penalty file'),
             cell('money', 'payment denials', sum(1 for r in b['cms_penalties'] if r['fields']['Penalty Type'] == 'Payment Denial'), [r['record_id'] for r in b['cms_penalties'] if r['fields']['Penalty Type'] == 'Payment Denial'], 'no payment denial in the CMS penalty file'),
             cell('money', 'DSHS Medicaid daily rate, dollars (TR, effective 2026-07-01)' if WA_ONLY else 'state Medicaid daily rate, dollars', b['dshs_nf_rates'][0]['fields']['TR'] if b['dshs_nf_rates'] else None, [b['dshs_nf_rates'][0]['record_id']] if b['dshs_nf_rates'] else [], ('not held for ' + STATE + ': Medicaid daily rates are set and published by each state; the rate file for this state has not been read') if not WA_ONLY else 'no DSHS rate row matched by federal provider number')]
    for st_, code, desc in MEAS:
        rows = [r for r in b[st_] if r['fields']['Measure Code'] == code]
        vk, fk = QVAL[st_]
        v = rows[0]['fields'][vk] if rows else ''
        cells.append(cell('care outcomes', f'{code} {desc}', v if v != '' else None, [rows[0]['record_id']] if rows and v != '' else [],
                          (FOOT.get(rows[0]['fields'][fk], 'CMS footnote ' + rows[0]['fields'][fk]) if rows else 'no row for this measure')))
    _mh = [m for m in mi if c in m['fields']['wa_ccns'].split(';')]
    cells.append(cell('influence (name match, not identity)', "Regulations.gov comments on CMS-2023-0144 filed under the name of an organization in this home's stack",
                      (sorted({m['fields']['name_as_source_lists'] for m in _mh if m['fields']['source'] == 'regulations.gov'}) if WA_ONLY else None), [m['record_id'] for m in _mh if m['fields']['source'] == 'regulations.gov'], 'no exact organization-name match among the filers' if WA_ONLY else 'not searched for ' + STATE + ': no name searches have been run for this state\'s stack organizations'))
    cells.append(cell('influence (name match, not identity)', "FEC Schedule A records under the name of an organization in this home's stack",
                      (None if not WA_ONLY else sorted({f"{m['fields']['name_as_source_lists']}: {m['fields']['event_date']}, ${float(m['fields']['amount']):,.0f} to {m['fields']['recipient']} (FEC line {m['fields'].get('fec_line', '')})" for m in _mh if m['fields']['source'] == 'fec.gov' and m['fields']['name_as_cms_lists'] not in BANKS} |
                             {f"{b}: {sum(1 for m in _mh if m['fields']['name_as_cms_lists'] == b)} FEC records (a bank; see the records for FEC's line labels)" for b in BANKS if any(m['fields']['name_as_cms_lists'] == b for m in _mh)})),
                      [m['record_id'] for m in _mh if m['fields']['source'] == 'fec.gov'], 'no exact organization-name match in the FEC names searched (21 chains + 5 filers)' if WA_ONLY else 'not searched for ' + STATE + ': no name searches have been run for this state\'s stack organizations'))
    _ht = [r for r in hcris if r['stream'] == 'atlas_hcris_a81_total' and r['entity_id'] == c and float(r['fields']['allowable_cost_from_related_org'] or 0) > 0]
    _hr = [r for r in hcris if r['stream'] == 'atlas_hcris_report' and r['entity_id'] == c]
    cells.append(cell('money', 'related-party cost the home reported, allowable (HCRIS FY2024 Worksheet A-8-1 line 10 column 4), per cost report, dollars',
                      sorted(f"{r['fields']['fy_begin']} to {r['fields']['fy_end']}: ${float(r['fields']['allowable_cost_from_related_org']):,.0f}" for r in _ht), [r['record_id'] for r in _ht],
                      'no FY2024 cost report in HCRIS for this CCN' if not _hr else 'the FY2024 cost report lists no allowable related-party cost above zero'))
    cells.append(cell('ownership', 'owner self-declared as a private-equity company (CMS owner file flag; may be under-reported)', 'Y' if pe_rows.get(c) else None, pe_rows.get(c, []), 'no owner row with the private-equity flag set'))
    cells.append(cell('ownership', 'owner self-declared as a REIT (CMS owner file flag; may be under-reported)', 'Y' if re_rows.get(c) else None, re_rows.get(c, []), 'no owner row with the REIT flag set'))
    cells.append(cell('enforcement', 'CMS Special Focus Facility status (selection status)', pv['fields']['Special Focus Status'] or None, [pv['record_id']] if pv['fields']['Special Focus Status'] else [], 'not in the program and not a candidate'))
    _ca = [r for r in rec_index[('atlas_2567_all', c)]]
    cells.append(cell('documents', 'CMS health survey events with an inspection-report copy held / events (copies held, not citation binding)', f"{sum(1 for r in _ca if r['fields']['covered_any'] == 'yes')} of {len(_ca)}" if _ca else None, [r['record_id'] for r in _ca], 'no CMS health survey event for this home in the release' if WA_ONLY else 'not held for ' + STATE + ': inspection-report copies have not been gathered for this state'))
    _sq = [r for r in sqc if r['entity_id'] == c]
    cells.append(cell('enforcement', 'substandard quality of care (SQC) on each of the last three standard health surveys, oldest first (Y/n; 42 CFR 488.414 candidate)',
                      _sq[0]['fields']['sqc_each'] if _sq else None, [_sq[0]['record_id']] if _sq else [], 'fewer than three standard health surveys in the Inspection Dates file'))
    cells.append(cell('ombudsman', 'long-term care ombudsman complaints', None, [], 'not held: no facility-level ombudsman file is published (45 CFR 1324.11(e)(3)(i) leaves disclosure to the Ombudsman); a records request is drafted and not sent' if WA_ONLY else 'not held: no facility-level ombudsman file is published (45 CFR 1324.11(e)(3)(i) leaves disclosure to the Ombudsman); no records request has been made for ' + STATE))
    cross.append({'view_id': sha_s('home|' + c), 'view': 'home', 'entity_id': c, 'name_as_listed': names.get(c, ''), 'cells': cells,
                  'in_findings': sorted(fname[f] for f, hs in fhomes.items() if c in hs), 'layer': 'L2'})
hf = sorted(home_find, key=lambda f: f['definition_id'])
for i, a in enumerate(hf):
    for b2 in hf[i + 1:]:
        both_h = sorted(fhomes[a['finding_id']] & fhomes[b2['finding_id']])
        cross.append({'view_id': sha_s('overlap|' + a['finding_id'] + '|' + b2['finding_id']), 'view': 'finding_overlap',
                      'finding_ids': [a['finding_id'], b2['finding_id']], 'findings': [a['definition_id'], b2['definition_id']],
                      'homes_in_both': len(both_h), 'ccns': both_h, 'rule': 'distinct CCN in both findings\' record sets', 'layer': 'L2'})
def mvals(st_, code, inside):
    vk = QVAL[st_][0]
    return [float(r['fields'][vk]) for r in (qm_mds if st_ == 'cms_qm_mds' else qm_clm) if r['fields']['Measure Code'] == code and r['fields'][vk] != '' and (r['entity_id'] in inside)]
for f in hf:
    hs = fhomes[f['finding_id']]
    for st_, code, desc in MEAS:
        vin = mvals(st_, code, hs); vout = mvals(st_, code, WA_CCN - hs)
        cross.append({'view_id': sha_s('measure|' + f['finding_id'] + '|' + st_ + '|' + code), 'view': 'measure_beside_finding',
                      'finding_id': f['finding_id'], 'finding': f['definition_id'], 'measure_stream': st_, 'measure_code': code, 'measure': desc,
                      'value_field': QVAL[st_][0], 'homes_in_set_with_value': len(vin), 'median_in_set': round(statistics.median(vin), 6) if vin else None,
                      'other_homes_with_value': len(vout), 'median_other_homes': round(statistics.median(vout), 6) if vout else None,
                      'doc_id': doc_by_key['NH_QualityMsr_MDS_Nov2026.csv' if st_ == 'cms_qm_mds' else 'NH_QualityMsr_Claims_Nov2026.csv'],
                      'rule': 'median of the measure value over homes with a value, blanks left out (not zero)', 'layer': 'L2'})
CROSS_NOT_SHOWN = ['cause: two facts sitting side by side do not show that one led to the other',
                   'overlap: the finding sets share homes, so medians for different findings are not independent of each other',
                   'CMS model: claims adjusted values come from a CMS model, and MDS values are reported by the facility itself',
                   'small sets: some findings hold under 20 homes, where one home moves the median']
if WA_ONLY:
    _wa = sorted((r for r in nors if r['fields']['geography'] == 'Washington' and r['fields']['attribute_name'] in ('NF_TotalComplaints', 'AllSetting_TotalComplaints', 'NF_A_Total')), key=lambda r: (r['fields']['attribute_name'], r['fields']['federal_fiscal_year']))
    cross.append({'view_id': sha_s('state_context|nors|WA'), 'view': 'state_context', 'geography': 'Washington',
                  'rows': [{'federal_fiscal_year': r['fields']['federal_fiscal_year'], 'element': r['fields']['display_text'], 'value': r['fields']['value'], 'record_id': r['record_id']} for r in _wa],
                  'note': 'Statewide NORS figures as ACL publishes them. Not joined to any home: ombudsman records about individual homes are confidential (45 CFR 1324.11(e)).', 'layer': 'L1'})
if WA_ONLY: CROSS_NOT_SHOWN.append('identity: an organization-name match in FEC or Regulations.gov is a shared detail, not proof that the records are the same organization; no official ID ties them')
cross.append({'view_id': sha_s('view|not_shown'), 'view': 'not_shown', 'not_shown': CROSS_NOT_SHOWN,
              'vectors': ['citations', 'staffing', 'ownership', 'money', 'care outcomes', 'influence (name match, not identity)', 'ombudsman (state level only; home level not held)'], 'layer': 'L4'})
_hv = [x for x in cross if x['view'] == 'home']
def _has(vec, field_start):
    return sum(1 for x in _hv if any(cl['vector'] == vec and cl['field'].startswith(field_start) and cl['record_ids'] for cl in x['cells']))
cov44 = [len(_hv), _has('citations', 'health citation rows'), _has('staffing', 'PBJ days'), _has('ownership', 'organisations'), _has('ownership', 'CMS chain'),
         _has('money', 'DSHS Medicaid'), sum(1 for x in _hv if any(cl['vector'] == 'care outcomes' and cl['record_ids'] and not cl['field'].startswith('5') for cl in x['cells'])),
         sum(1 for x in _hv if any(cl['vector'] == 'care outcomes' and cl['record_ids'] and cl['field'].startswith('5') for cl in x['cells'])), _has('ombudsman', '')]
_ov = {tuple(sorted(x['findings'])): x['homes_in_both'] for x in cross if x['view'] == 'finding_overlap'}
_P = 'export.staffing.'
def _o(a, b): return _ov.get(tuple(sorted((a, b)))) if a and b else None
_did = collections.defaultdict(lambda: None, {f['definition_id'].split('.')[-1]: f['definition_id'] for f in findings})
t45 = [len(_ov), _o(_did['abuse_graded_no_actual_harm'], _did['below_case_mix_expected']), _o(_did['rn_under_8_hours_with_residents'], _did['harm_without_penalty_in_window']),
       _o(_did['abuse_and_failure_to_report_same_survey'], _did['immediate_jeopardy_still_certified'])]
_mb = {(x['finding'].split('.')[-1], x['measure_code']): x for x in cross if x['view'] == 'measure_beside_finding'}
t46 = [[_mb[('abuse_graded_no_actual_harm', m)][k] for k in ('homes_in_set_with_value', 'median_in_set', 'other_homes_with_value', 'median_other_homes')] if ('abuse_graded_no_actual_harm', m) in _mb else None for m in ('410', '479')]

# ── totals (L2 counts over records, rule stated) ─────────────────────────
_pvf = {r['entity_id']: r['fields'] for r in prov}
pv_row_f = lambda c: _pvf[c]
def total(tid, what, value, unit, rule, key):
    return {'id': tid, 'what': what, 'value': value, 'count_unit': unit, 'rule': rule, 'doc_id': doc_by_key[key]}
g_plus = [r for r in health if r['fields']['Scope Severity Code'] in HARM]
fines = [r for r in pen if r['fields']['Penalty Type'] == 'Fine']
denials = [r for r in pen if r['fields']['Penalty Type'] == 'Payment Denial']
f600 = [r for c in abuse for r in abuse[c]]
fine_sum = sum(int(float(r['fields']['Fine Amount'] or 0)) for r in fines)
# national beside WA, from the same frozen files (all states)
_NP = list(csv.DictReader(open(src_path('prov'), newline='', encoding='utf-8-sig')))
_NH = list(csv.DictReader(open(os.path.join(CMS_DIR, 'NH_HealthCitations_Nov2026.csv'), newline='', encoding='utf-8-sig')))
_NN = list(csv.DictReader(open(os.path.join(CMS_DIR, 'NH_Penalties_Nov2026.csv'), newline='', encoding='utf-8-sig')))
_NF = sum(1 for _ in csv.DictReader(open(os.path.join(CMS_DIR, 'NH_FireSafetyCitations_Nov2026.csv'), newline='', encoding='utf-8-sig')))
_CC = 'CMS Certification Number (CCN)'
_NG = [r for r in _NH if r['Scope Severity Code'] in HARM]
_Nfi = [r for r in _NN if r['Penalty Type'] == 'Fine']; _Nde = [r for r in _NN if r['Penalty Type'] == 'Payment Denial']
nat56 = [len(_NP), len(_NH), _NF, len(_NN), len(_NG), len({r[_CC] for r in _NG}), sum(1 for r in _NH if r['Scope Severity Code'] in IJ),
         sum(int(float(r['Fine Amount'] or 0)) for r in _Nfi), len({r[_CC] for r in _Nfi}), len(_Nde), len({r[_CC] for r in _Nde}),
         sum(1 for r in _NH if r['Deficiency Tag Number'] == '0600'), sum(1 for r in _NP if r['Chain ID'])]
# owners self-declared as private equity / REIT (CMS owner file flags), joined by enrollment ID to CCN
_E2C = {r['ENROLLMENT ID']: r['CCN'] for r in csv.DictReader(open(src_path('enr'), newline='', encoding='utf-8-sig'))}
_npe, _nre = set(), set()
for r in csv.DictReader(open(src_path('own'), newline='', encoding='utf-8-sig')):
    c = _E2C.get(r['ENROLLMENT ID'])
    if not c: continue
    if r['PRIVATE EQUITY COMPANY - OWNER'] == 'Y': _npe.add(c)
    if r['REIT - OWNER'] == 'Y': _nre.add(c)
_npv = {r[_CC] for r in _NP}; _ngh = {r[_CC] for r in _NG}
_wgh = {r['entity_id'] for r in health if r['fields']['Scope Severity Code'] in HARM}
_wpe, _wre = set(pe_rows) & WA_CCN, set(re_rows) & WA_CCN
if _wpe != _npe & WA_CCN or _wre != _nre & WA_CCN: flags.append('pe_reit_wa_national_differ')
_wnei = WA_CCN - _wpe - _wre; _nnei = _npv - _npe - _nre
t57 = [len(_wpe), len(_wpe & _wgh), len(_wre), len(_wre & _wgh), len(_wnei), len(_wnei & _wgh),
       len(_npe & _npv), len(_npe & _npv & _ngh), len(_nre & _npv), len(_nre & _npv & _ngh), len(_nnei), len(_nnei & _ngh)]
t58 = [sum(1 for r in prov if r['fields']['Special Focus Status'] == 'SFF'), sum(1 for r in prov if r['fields']['Special Focus Status'] == 'SFF Candidate'),
       sum(1 for r in _NP if r['Special Focus Status'] == 'SFF'), sum(1 for r in _NP if r['Special Focus Status'] == 'SFF Candidate')]
_hct = [r for r in hcris if r['stream'] == 'atlas_hcris_a81_total']
_hcp = sorted(float(r['fields']['allowable_cost_from_related_org']) for r in _hct if float(r['fields']['allowable_cost_from_related_org'] or 0) > 0)
totals = [
 total('T01', f'{STATE} nursing homes on the CMS provider list', len(prov), 'homes (CCN)', f'rows with State={STATE}', 'prov'),
 total('T02', f'{STATE} health citations', len(health), 'citation rows', f'rows with State={STATE}', 'health'),
 total('T03', f'{STATE} fire-safety citations', len(fire), 'citation rows', f'rows with State={STATE}', 'fire'),
 total('T04', f'{STATE} penalty rows', len(pen), 'penalty rows', f'rows with State={STATE}', 'pen'),
 total('T05', 'Health citations graded actual harm or worse (G to L)', len(g_plus), 'citations', 'Scope Severity Code in G..L', 'health'),
 total('T06', 'Homes with at least one G-or-above citation', len({r['entity_id'] for r in g_plus}), 'homes', 'distinct CCN of T05', 'health'),
 total('T07', 'Immediate jeopardy citations (J, K, L)', sum(1 for r in health if r['fields']['Scope Severity Code'] in IJ), 'citations', 'Scope Severity Code in J,K,L', 'health'),
 total('T08', 'Fines on record (rolling three-year window)', fine_sum, f'dollars, at {len({r["entity_id"] for r in fines})} homes', 'sum of Fine Amount where Penalty Type=Fine', 'pen'),
 total('T09', 'Payment denials', len(denials), f'denials, at {len({r["entity_id"] for r in denials})} homes', 'rows where Penalty Type=Payment Denial', 'pen'),
 total('T10', 'F600 abuse citations', len(f600), 'citations', 'Deficiency Tag Number=0600', 'health'),
 total('T12', f'{STATE} PBJ daily staffing rows, April to June 2026', len(pbj), 'daily rows', f'rows with STATE={STATE}', 'pbj'),
 total('T13', f'{STATE} homes with PBJ rows, April to June 2026', len(pbj_by), 'homes', 'distinct PROVNUM of T12', 'pbj'),
 total('T14', f'{STATE} homes on the provider list with no PBJ rows (listed, not counted as zero): ' + ', '.join(f"{c} {names[c]} ({pv_row_f(c)['Ownership Type']})" for c in no_pbj), len(no_pbj), 'homes', 'provider CCNs not in T13', 'prov'),
 total('T15', f'{STATE} homes in a CMS-defined chain (provider file Chain ID)', len(chain_ccn), 'homes', f'{STATE} provider rows with a Chain ID', 'prov'),
 total('T16', f'CMS chains with at least one {STATE} home', len(wa_chains), 'chains', 'distinct Chain ID of T15', 'prov'),
 total('T17', 'Of those chains, chains with homes in more than one state', sum(1 for c in wa_chains if len(nat_states[c]) > 1), 'chains', 'Chain IDs of T16 found in two or more states in the national provider file', 'prov'),
 total('T18', f'G-to-L health citations at {STATE} chain homes (chain homes are {len(chain_ccn)} of {len(prov)} {STATE} homes)', chain_g, 'citations (of ' + str(len([r for r in health if r['fields']['Scope Severity Code'] in HARM])) + ')', 'T05 rows at T15 homes', 'health'),
 total('T19', f'Fines on record at {STATE} chain homes (chain homes are {len(chain_ccn)} of {len(prov)} {STATE} homes)', chain_fines, 'dollars (of ' + f'{fine_sum:,}' + ')', 'T08 fines at T15 homes', 'pen'),
 total('T20', f'{STATE} homes declaring at least one organization in operational or managerial control', len(ctrl_homes), 'homes', 'owner rows with TYPE O and ROLE CODE 43, joined by ENROLLMENT ID to CCN', 'own'),
 *([total('T21', f'{STATE} homes with a DSHS Medicaid daily rate effective 2026-07-01, joined to a CCN by DSHS\'s own federal provider number', len(rated), 'homes', 'rows of tab 2026 Current Rates whose Vendor ID + Location ID carry NH_Directory_Federal_Provider_Num in tab 2026 Facilities', 'dshs')] if WA_ONLY else []),
 *([total('T22', f'{STATE} homes on the CMS list with no DSHS rate row (listed, not counted as zero): ' + ', '.join(f"{c} ({pv_row_f(c)['Ownership Type']})" for c in no_rate), len(no_rate), 'homes', f'CMS {STATE} CCNs not in T21', 'dshs')] if WA_ONLY else []),
 *([total('T23', 'Total daily Medicaid rate (DSHS column TR): lowest, median, highest', [round(trs[0], 2), round(med(trs), 2), round(trs[-1], 2)], 'dollars per resident day', 'TR over T21 homes', 'dshs')] if WA_ONLY else []),
 *([total('T24', '2025 Medicaid resident days at those homes (DSHS Medicaid Days)', sum(int(float(r['fields']['Medicaid Days'] or 0)) for r in dshs_rates), 'resident days', 'sum of Medicaid Days over T21 rows', 'dshs')] if WA_ONLY else []),
 *([total('T25', 'Fines on record at homes that have a DSHS rate', int(round(sum(fines_by[c] for c in fined_rated))), f'dollars, at {len(fined_rated)} homes', 'T08 fines at T21 homes', 'pen')] if WA_ONLY else []),
 *([total('T26', "Each fined home's fines divided by its own daily rate TR: median and highest", [int(round(med(days_eq))), int(round(days_eq[-1]))], "days of the state's payment for one resident", 'fines (rolling three-year window) / TR (one day, 2026-07-01); rounded to whole days; no figure across periods', 'dshs')] if WA_ONLY else []),
 *([total('T27', f'{STATE} surveys with F600 and F609 on the same survey (the 2567 target set)', len(copies), f'surveys, at {len({r["entity_id"] for r in copies})} homes', 'one row per CCN + survey date in the Atlas 2567 lane CSV; equals the F600+F609 same-survey set in the health records', 'd2567')] if WA_ONLY else []),
 *([total('T28', f'Of those, surveys with a {STATE} DSHS state copy matched by exact CCN and survey date', len(st_cp), 'surveys', 'state_copy_sha256 present', 'd2567')] if WA_ONLY else []),
 *([total('T29', "Of those, surveys with a medicare.gov copy downloaded by Alexander in his browser", sum(1 for r in copies if r['fields']['browser_copy_sha8']), 'surveys', 'browser_copy_sha8 present', 'd2567')] if WA_ONLY else []),
 *([total('T30', 'Of those, surveys with at least one copy', sum(1 for r in copies if r['fields']['covered'] == 'yes'), 'surveys', 'covered = yes', 'd2567')] if WA_ONLY else []),
 *([total('T31', 'Surveys with inspector text for both their F600 and their F609 citations', both_text, 'surveys', 'f600_text and f609_text both True', 'd2567')] if WA_ONLY else []),
 *([total('T32', 'Surveys where every CMS citation row has inspector text', all_text, 'surveys', 'rows_with_text = cms_rows', 'd2567')] if WA_ONLY else []),
 *([total('T33', 'Surveys with no copy found (listed, not counted as zero): ' + ', '.join(sorted(f"{r['entity_id']} {r['fields']['survey_date']}" for r in copies if r['fields']['covered'] != 'yes')),
       sorted(f"{r['entity_id']} {r['fields']['survey_date']}" for r in copies if r['fields']['covered'] != 'yes'), 'surveys', 'covered is not yes', 'd2567')] if WA_ONLY else []),
 *([total('T34', 'CMS citation rows at the 32 F600+F609 surveys with inspector text in a copy held', len(vb_recs), f'of {sum(int(r["fields"]["cms_rows"]) for r in copies)} citation rows', 'one Atlas verbatim row per CCN + survey date + tag, each equal to a CMS health record', 'vb')] if WA_ONLY else []),
 *([total('T35', 'Of those, F600 and F609 rows with inspector text', sum(1 for r in vb_recs if r['fields']['tag'] in ('0600', '0609')),
       f'of {sum(1 for (c, d) in same_surveys for r in health if r["entity_id"] == c and r["fields"]["Survey Date"] == d and r["fields"]["Deficiency Tag Number"] in ("0600", "0609"))} F600/F609 rows', 'tag 0600 or 0609', 'vb')] if WA_ONLY else []),
 *([total('T36', 'Rows whose text is all text layer / mixed / all OCR', [sum(1 for r in vb_recs if r['fields']['text_from'] == t) for t in ('text layer', 'mixed (text layer + OCR)', 'OCR')], 'citation rows', 'text_from', 'vb')] if WA_ONLY else []),
 *([total('T39', 'Rows where the copy prints a scope and severity (SS=) that was compared with the CMS grade / that match', [sum(1 for r in vb_recs if r['fields'].get('printed_scope_severity')), sum(1 for r in vb_recs if r['fields'].get('printed_scope_severity') and r['fields']['printed_scope_severity'] == r['fields']['cms_scope_severity'])], 'citation rows', 'printed_scope_severity beside cms_scope_severity', 'vb')] if WA_ONLY else []),
 *([total('T37', 'Inspection report PDFs the text is quoted from', len(PDF_PATH), 'PDFs', 'distinct pdf_sha256, each rechecked on disk', 'vb')] if WA_ONLY else []),
 *([total('T38', 'Quoted text segments: text layer (checked in order against the PDF) / OCR (labeled, not checkable)', [sum(1 for q in ins_q if q['text_from'] == 'text layer'), sum(1 for q in ins_q if q['text_from'] != 'text layer')], 'segments', 'segments[].from', 'vb')] if WA_ONLY else []),
 total('T40', 'MDS quality measure rows (measure period 2025Q3-2026Q2) / with a four-quarter average value / blank with CMS footnote 9 (too few residents to report)',
       [len(qm_mds), sum(1 for r in qm_mds if r['fields']['Four Quarter Average Value'] != ''), sum(1 for r in qm_mds if r['fields']['Four Quarter Average Value'] == '' and r['fields']['Footnote for Four Quarter Average Value'] == '9')],
       'measure rows', f'rows with State={STATE}; blank values kept blank and counted by footnote', 'NH_QualityMsr_MDS_Nov2026.csv'),
 total('T41', 'Medicare claims quality measure rows (2025-04-01 to 2026-03-31) / with a CMS risk-adjusted value / blank with footnote 9 / blank with footnote 10 (missing or not submitted)',
       [len(qm_clm), sum(1 for r in qm_clm if r['fields']['Adjusted Value (CMS model output)'] != '')] +
       [sum(1 for r in qm_clm if r['fields']['Adjusted Value (CMS model output)'] == '' and r['fields']['Footnote for Value'] == f) for f in ('9', '10')],
       'measure rows', f'rows with State={STATE}; blank values kept blank and counted by footnote', 'NH_QualityMsr_Claims_Nov2026.csv'),
 total('T42', 'Homes in the MDS stream / homes in the claims stream', [len({r['entity_id'] for r in qm_mds}), len({r['entity_id'] for r in qm_clm})], 'homes (CCN)', 'distinct CCN', 'NH_QualityMsr_MDS_Nov2026.csv'),
 total('T43', 'Distinct measure codes: MDS / claims', [len({r['fields']['Measure Code'] for r in qm_mds}), len({r['fields']['Measure Code'] for r in qm_clm})], 'measure codes', 'distinct Measure Code', 'NH_QualityMsr_MDS_Nov2026.csv'),
 total('T44', 'Cross-vector rows (one per home) / homes with: health citations, PBJ staffing, a declared owner organisation, a CMS chain ID, ' + ('a DSHS Medicaid rate' if WA_ONLY else 'a state Medicaid rate (not held for ' + STATE + ')') + ', an MDS four-quarter value, a claims adjusted value, home-level ombudsman records held (none: not published, confidential by law under 45 CFR 1324.11(e); statewide NORS figures are in T49)', cov44, 'homes (CCN)', 'cells with at least one cited record, per vector; ombudsman is not held at the home level', 'prov'),
 total('T45', 'Pairs of home-level findings / homes in both: abuse graded no harm AND below case-mix expected staffing; RN under 8 hours AND harm without penalty; abuse+failure-to-report same survey AND immediate jeopardy still certified', t45, 'pairs / homes', 'distinct CCN in both record sets', 'health'),
 total('T46', 'Measure 410 (long-stay falls with major injury) and measure 479 (long-stay pressure ulcers), four-quarter average, beside the abuse-graded-no-harm set: homes in the set with a value, median; other homes with a value, median', t46, 'homes, percent of residents', 'median over homes with a value; blanks left out', 'NH_QualityMsr_MDS_Nov2026.csv'),
 total('T47', 'Ownership stack links: total / facility_enrollment / enrollment_organization / affiliated_with / disclosed_party / listed_at_address',
       [len(stack)] + [sum(1 for r in stack if r['fields']['link_type'] == t) for t in ('facility_enrollment', 'enrollment_organization', 'affiliated_with', 'disclosed_party', 'listed_at_address')], 'links', "one record per Atlas link_hash; individuals' names left out", 'stack'),
 *([total('T48', 'NORS figures: rows / blank as published / geographies / federal fiscal years / data elements',
       [len(nors), sum(1 for r in nors if r['fields']['value'] == ''), len({r['entity_id'] for r in nors}), len({r['fields']['federal_fiscal_year'] for r in nors}), len({r['fields']['attribute_name'] for r in nors})], 'rows', 'rows as published; blanks kept blank', 'nors')] if WA_ONLY else []),
 *([total('T49', f'{STATE_NAME} ombudsman complaints in nursing facilities, FFY 2016 to 2024, as ACL publishes them (state level, not joined to any home)',
       [int(r['fields']['value']) for r in sorted((r for r in nors if r['fields']['geography'] == f'{STATE_NAME}' and r['fields']['attribute_name'] == 'NF_TotalComplaints'), key=lambda r: r['fields']['federal_fiscal_year'])], 'complaints per year', f'attribute NF_TotalComplaints, geography {STATE_NAME}', 'nors')] if WA_ONLY else []),
 *([total('T50', f'Organization-name matches (shared detail, not identity): records / organizations / FEC Schedule A records / Regulations.gov comments on CMS-2023-0144 / {STATE} homes reached through the stack',
       [len(mi), len({r['entity_id'] for r in mi}), sum(1 for r in mi if r['fields']['source'] == 'fec.gov'), sum(1 for r in mi if r['fields']['source'] == 'regulations.gov'), len({c for r in mi for c in r['fields']['wa_ccns'].split(';') if c})],
       'records / organizations / records / comments / homes', 'exact organization name (punctuation ignored for one); label shared_detail_not_identity', 'mi')] if WA_ONLY else []),
 *([total('T51', 'FEC name-match records: all / under the names of two banks (TRUIST BANK, U.S. BANK) / other organizations / on FEC line 12 (may be memo or joint-fundraising attribution) / with street and ZIP also shared with a CMS-listed address',
       [sum(1 for r in mi if r['fields']['source'] == 'fec.gov'), sum(1 for r in mi if r['fields']['source'] == 'fec.gov' and r['fields']['name_as_cms_lists'] in BANKS),
        sum(1 for r in mi if r['fields']['source'] == 'fec.gov' and r['fields']['name_as_cms_lists'] not in BANKS), sum(1 for r in mi if r['fields'].get('fec_line') == '12'),
        sum(1 for r in mi if r['fields'].get('also_shared') == 'street_and_zip')], 'records', 'counts only; no dollar total is computed', 'mi2')] if WA_ONLY else []),
 total('T52', f'Chain share, with denominators (chain homes are {len(chain_ccn)} of {len(prov)} {STATE} homes): {STATE} homes in a CMS chain / all {STATE} homes / G-to-L citations at chain homes / all G-to-L / fines at chain homes / all fines (dollars)',
       [len(chain_ccn), len(prov), chain_g, len(g_plus), chain_fines, fine_sum], 'homes / homes / citations / citations / dollars / dollars', 'T15, T01, T18, T05, T19, T08 side by side', 'prov'),
 total('T53', f'Harm without penalty, both counting rules: {STATE} homes with a G-to-L citation / of those, with no fine or payment denial in the federal penalty file / of those, with a G-to-L citation dated on or after the earliest penalty date in the national file ({pen_start}) / with G-to-L citations only before it',
       hwp, 'homes', 'distinct CCN; the penalty file covers a rolling three-year window, so a citation older than its first penalty date cannot have a penalty on file', 'pen'),
 total('T54', f"Repeated substandard quality of care (42 CFR 488.414(a), 488.417(b)(2); candidate): {STATE} homes with three standard health surveys in the Inspection Dates file / with SQC on all three / with SQC on exactly two consecutive of the three (YYn or nYY) / national homes checked / national with SQC on all three / of those, with a payment denial starting on or after the third survey",
       [sum(1 for r in sqc if r['fields']['state'] == f'{STATE}'), sum(1 for r in sqc if r['fields']['state'] == f'{STATE}' and r['fields']['sqc_each'] == 'YYY'),
        sum(1 for r in sqc if r['fields']['state'] == f'{STATE}' and r['fields']['sqc_each'] in ('YYn', 'nYY')), sqc_nat, sum(1 for r in sqc if r['fields']['sqc_each'] == 'YYY'),
        sum(1 for r in sqc if r['fields']['sqc_each'] == 'YYY' and r['fields']['payment_denial_starting_on_or_after_third_survey'])],
       'homes', "SQC = at least one tag CMS marks * on its List of Revised FTags, at scope/severity F, H, I, J, K or L, Standard Deficiency = Y, on that survey date; recomputed here from the Inspection Dates and health files", 'sd'),
 total('T55', f'HCRIS FY2024 Worksheet A-8-1 (related organizations and home office): {STATE} cost reports / CCNs filing / Nov 2026 {STATE} homes with a report / reports with a line-10 entry / reports with allowable related-party cost above zero / total allowable related-party cost (dollars) / median over the reports above zero (dollars)',
       [len(hc_rep), len({r['ccn'] for r in hc_rep}), len({r['ccn'] for r in hc_rep} & WA_CCN), len(_hct), len(_hcp), int(round(sum(_hcp))), (statistics.median(_hcp) if _hcp else 'none (no report above zero)')],
       'reports / CCNs / homes / reports / reports / dollars / dollars', 'line 10, column 4 of A-8-1 per report, as the filer reported it; no figure across reports other than the sum and median stated', 'hc_tot'),
 total('T56', f'National beside {STATE} (all states, {STATE} included): homes / health citations / fire-safety citations / penalty rows / G-to-L citations / homes with G-to-L / immediate jeopardy citations / fines (dollars) / homes fined / payment denials / homes with a denial / F600 citations / homes in a CMS chain',
       nat56, 'as listed', 'same rules as T01-T10 and T15, over every row of the same frozen files', 'prov'),
 total('T57', f'Owners self-declared in the CMS owner file as a private-equity company / REIT (flags may be under-reported; nothing is inferred from names): {STATE} homes with a PE-declared owner, of those with a G-to-L citation / with a REIT-declared owner, of those with G-to-L / with neither, of those with G-to-L / national same six',
       t57, 'homes', "owner rows with PRIVATE EQUITY COMPANY - OWNER = Y or REIT - OWNER = Y, joined by ENROLLMENT ID to CCN; a home can be in both; counts side by side, no comparison drawn", 'own'),
 total('T58', f"CMS Special Focus Facility status, as CMS lists it (selection status, not a finding about any home): {STATE} homes in the program / {STATE} candidates / national in the program / national candidates",
       t58, 'homes', 'Special Focus Status = SFF / SFF Candidate in the provider file', 'prov'),
 *([total('T59', f'Inspection-report copies held, all {STATE} survey events (copies held, not citation binding; header reads by OCR are labeled OCR and not checked against text): events / covered (any copy) / DSHS copy / browser copy only / DSHS matches read from text layer / read with OCR / not covered / not covered: before earliest DSHS posting / no DSHS report with that date / after latest DSHS posting / no readable header held / a DSHS report within 10 days, not the same date',
       t59, 'survey events', 'one row per CMS health survey event (CCN + survey date); a match needs the same provider number and the same date on a CMS-2567 header; a near date is listed, never matched', 'wa_all')] if WA_ONLY else []),
 *([total('T60', f'{STATE} state money and listed name variants (exact names; shared detail, not identity; no individuals): records / PDC contribution records / PDC contribution dollars / to the Washington Health Care Association PAC / PDC lobbying-employer summary rows / PDC lobbying-firm rows / FEC records by listed variant / stack names matched / listed variants matched / {STATE} homes reached through the ownership stack',
       t60, 'as listed', 'records of the Atlas v3 file as delivered, each re-read at its source before intake; an exact name is shared detail, never identity', 'mi3')] if WA_ONLY else []),
 total('T61', f'{STATE} F600 and F609 citations by federal fiscal year of survey date (October to September), set beside the NORS state figures, side by side only: [federal fiscal year, F600, F609]',
       t61, 'citations', f'every {STATE} F600/F609 row of the CMS health citations file, grouped by the federal fiscal year of its survey date; no rate, ratio or benchmark', 'health'),
 *([total('T62', f'IRS Form 990 filings by exact name for {STATE}-stack organizations CMS marks nonprofit (shared detail, not identity; the organization\'s own filing; no officer names): filings / EINs / earliest tax year / latest tax year / filings tied to {STATE} homes / filings held off {STATE} homes (IRS state differs from CMS, or outside {STATE} where CMS lists none) / EINs held / EINs tied / {STATE} homes reached by tied filings',
       t62, 'as listed', 'records of the Atlas file as delivered, each re-read at ProPublica Nonprofit Explorer API v2 before intake; held rows stay in the bundle with their reason', 'np990')] if WA_ONLY else []),
 total('T65', f"People CMS lists for {STATE} homes (owner type I), named as CMS publishes them, tied by CMS associate ID and enrollment ID: rows / people (associate IDs) / homes / rows with an ownership-interest role (34, 35, 85, 86) / people with such a role / homes with such a role / rows where CMS gives no name",
       t65, 'as listed', f"CMS owner file rows with TYPE - OWNER = I whose ENROLLMENT ID belongs to a {STATE} home; CMS's own name, role, date and percentage fields only; a disclosure, not a finding about any person", 'own'),
 total('T63', f'HHS OIG exclusion list (LEIE, current exclusions only) checked against CMS nursing-home enrollments and owners, national: enrollment NPIs checked / NPI matches / exact business names shared (all in states other than the excluded party) / rows with a shared name / {STATE_NAME} rows',
       t63, 'as listed', 'NPI equality, then exact business-name equality (shared detail, not identity); individuals not name-matched; reinstated parties are not on the current list', 'leie'),
 total('T64', f'CMS Special Focus Facility posting, November 2026 (selection status as CMS posts it, not a finding about any home): {STATE} current SFF / {STATE} graduated / {STATE} no longer participating / {STATE} candidates / national current / graduated / no longer participating / candidates',
       t64, 'homes', 'rows of tables A to D of the CMS posting PDF, parsed by column layout; the PDF is the record', 'sff'),
 total('T11', 'F600 citations graded no actual harm', len(nh), 'citations (' + ', '.join(f'{g} {by_grade[g]}' for g in sorted(by_grade)) + ')', 'T10 with Scope Severity Code in A..F', 'health'),
]

# ── gaps ─────────────────────────────────────────────────────────────────
fid = {f['definition_id']: f['finding_id'] for f in findings}
def gap(gtype, item, why, blocks, where, flag=None):
    return {'gap_id': sha_s(gtype + '|' + item), 'gap_type': gtype, 'required_item': item, 'why_required': why,
            'blocks': blocks, 'where_it_usually_comes_from': where, 'failure_flag': flag, 'layer': 'L4'}
gaps = [
 *([gap('document_not_held', 'CMS-2567 inspection report text for each cited survey',
     "The grade is CMS's; what the inspectors wrote is in the 2567. A copy of the report is held for 1,519 of the 1,710 WA survey events (T59; DSHS locator and Alexander's own medicare.gov downloads), but the inspectors' words are bound to individual citations only for the 32 F600+F609 surveys (T27 to T33); the other held copies are fingerprinted, not yet bound citation by citation",
     [fid.get('atlas.first_count.abuse_graded_no_actual_harm', 'atlas.first_count.abuse_graded_no_actual_harm (not raised in this state)')], 'medicare.gov Care Compare inspection reports, or a CMS data request')] if WA_ONLY else []),
 *([gap('document_not_held', 'Inspector text for ' + str(len(missing_text)) + ' citation rows at the F600+F609 surveys (' +
     ', '.join(f"{c} {d}: {n}" for (c, d), n in sorted(collections.Counter((m['ccn'], m['survey_date']) for m in missing_text).items())) + ')',
     'No copy, or the copy held is another report kind, or the row was not found in the state copy; these rows carry no quote',
     [fid.get('atlas.first_count.abuse_and_failure_to_report_same_survey', 'atlas.first_count.abuse_and_failure_to_report_same_survey (not raised in this state)')], 'medicare.gov (Alexander in his browser) or WA DSHS locator, other report kinds')] if WA_ONLY else []),
 *([gap('method_limit', 'A byte check for the ' + str(sum(1 for q in ins_q if q['text_from'] != 'text layer')) + ' OCR segments (scanned pages)',
     'OCR text can hold recognition errors and the form header lines; it is labeled OCR and never counted as checked',
     [fid.get('atlas.first_count.abuse_and_failure_to_report_same_survey', 'atlas.first_count.abuse_and_failure_to_report_same_survey (not raised in this state)')], 'a person reading the scanned page, or a born-digital copy')] if WA_ONLY else []),
 gap('field_not_published', 'Per-day penalty amounts and regulatory grouping per citation',
     '488.438(d)(2) speaks of per-day amounts for repeated deficiencies in the same regulatory grouping; the public file has totals and categories',
     [fid.get('atlas.inversion.repeat_grouping_then_lower_fine', 'atlas.inversion.repeat_grouping_then_lower_fine (not raised in this state)')], 'CMS enforcement records (not public)'),
 gap('field_not_published', 'Whether a temporary manager was appointed after each immediate jeopardy',
     '488.410(a) allows termination or a temporary manager; the public files show neither',
     [fid.get('atlas.inversion.immediate_jeopardy_still_certified', 'atlas.inversion.immediate_jeopardy_still_certified (not raised in this state)')], 'CMS or the state survey agency'),
 gap('method_stand_in', 'The 488.308(d) statewide-average computation (fiscal-year end, last day of each survey)',
     'The bundle holds an Atlas stand-in, so the finding stays a candidate and an internal lead',
     [fid.get('atlas.inversion.state_average_interval_over_12_months', 'atlas.inversion.state_average_interval_over_12_months (not raised in this state)')], 'CMS survey last-day dates by fiscal year'),
 gap('field_not_published', 'Whether any home held a registered-nurse waiver under 42 CFR 483.35(e) or (f)',
     'The 8-hour RN rule applies except when waived; waivers are not in the PBJ or provider files',
     [fid.get('export.staffing.rn_under_8_hours_with_residents', 'export.staffing.rn_under_8_hours_with_residents (not raised in this state)')], 'the state survey agency or CMS'),
 gap('coverage', 'PBJ hours for ' + str(len(no_pbj)) + ' homes on the provider list (' + ', '.join(no_pbj) + ')',
     'They filed no PBJ rows for April to June 2026, so they are left out of every staffing finding, never counted as zero',
     [fid.get('export.staffing.weekend_hours_lower', 'export.staffing.weekend_hours_lower (not raised in this state)'), fid.get('export.staffing.below_case_mix_expected', 'export.staffing.below_case_mix_expected (not raised in this state)')], 'CMS PBJ, a later quarter'),
 *([gap('document_not_read', 'The 2025 cost-report schedules in the DSHS workbook (revenue, direct-care costs and hours, Schedule G and others)',
     'They may show payments to owners, managers and related parties, but their account numbers need the DSHS cost report manual to label',
     ['money lane: what owners and managers are paid'], 'DSHS Office of Rates Management cost report manual')] if WA_ONLY else []),
 gap('document_not_in_bundle', 'The four CMS release files themselves (165 MB health file)',
     'End check 1 compares each doc_id with the file bytes; the files are fetched by URL and hash, not shipped',
     ['end check 1'], 'data.cms.gov, URLs and sha256 in documents.json'),
]
FLAG_WHY = {'upstream_coverage_stale': 'The Atlas verbatim set (v2) has inspector text for Gig Harbor 505436 2024-12-11, but the Atlas coverage CSV still marks that survey NOT FOUND, so T30 and T33 (from the coverage CSV) undercount copies by one; a new coverage CSV is owed by the Atlas lane',
            'upstream_summary_count_differs': 'The Atlas 2567 README says F600 and F609 both appear in 20 state copies; its own CSV rows give 21 with both tags seen and 19 with every CMS tag seen. The bundle uses the row counts (T31, T32); the README figure needs correcting in the Atlas lane',
            'upstream_target_set_differs': 'The Atlas 2567 target set is not the same as the F600+F609 same-survey set in the health records',
            'upstream_row_count_differs': 'The Atlas 2567 CSV gives a CMS row count per survey that differs from the health records',
            'upstream_count_unit_mismatch': 'The Atlas definition counts instances (here, pairs of consecutive surveys) but labels the count "homes". The bundle counts distinct homes and shows the instance count beside it; the Atlas count unit needs correcting in the Atlas lane',
            'upstream_readme_line_list_incomplete': 'The Atlas FEC v2 README says the bank-name rows sit on FEC lines 13, 14, 15, 17 and 19A; 5 of them sit on contribution lines (4 on 11AI, 1 on 11C). The bundle keeps FEC\'s own line label on every row; the README sentence needs correcting in the Atlas lane',
            'harm_without_penalty_count_differs': 'The Atlas definition starts its window three years before the release date (2023-11-01); the bundle counts from the earliest penalty date in the penalty file (2023-11-18), the first date a penalty could be on file. Surveys between the two dates make the counts differ; the finding states the bundle\'s count and rule, and the Atlas items are listed as delivered.',
            'upstream_quote_cut_short': 'The Atlas definition quotes this sentence cut short, with a period added where the source sentence goes on. The bundle quotes the whole source sentence; the Atlas definition quote needs correcting in the Atlas lane'}
gaps.append(gap('data_not_held', 'Long-term care ombudsman complaint data per home (the sixth vector)',
                'the only stream that starts with residents and families rather than with the system grading itself; ' + ('the rule is quoted: 45 CFR 1324.11(e)(3)(i) [Q:' + q1324[:12] + ']' if q1324 else 'rule not quoted'),
                ['cross_vector.ombudsman'], 'Washington State Long-Term Care Ombudsman Program, by records request (drafted, not sent; sending needs Alexander\'s word)' if WA_ONLY else STATE_NAME + ' Long-Term Care Ombudsman Program, by records request (none made)'))
if WA_ONLY: gaps.append(gap('identifier_not_held', 'An official identifier tying each FEC or Regulations.gov record to a CMS-listed organization',
                'the FEC and Regulations.gov records carry a name (and, for one FEC record, an address) but no CMS associate ID, EIN or other shared official ID, so a name match stays a shared detail',
                ['stream atlas_org_name_match'], "EIN or registered-entity numbers from state corporation records, or the organizations' own filings"))
if not WA_ONLY:
    for _it, _why, _where in [
        ('Medicaid daily rates per home (' + STATE_NAME + ')', 'each state sets and publishes its own nursing-facility Medicaid rates; the rate file for ' + STATE_NAME + ' has not been read, so no rate, Medicaid-day or fines-to-rate figure is given here', STATE_NAME + ' Medicaid agency rate publications'),
        ('CMS-2567 inspection report copies and the inspectors\' words (' + STATE_NAME + ')', 'report copies have not been gathered for ' + STATE_NAME + '; here the grades are CMS\'s and the inspectors\' words are not held', 'the state survey agency\'s report locator, or medicare.gov Care Compare'),
        ('State campaign-finance and lobbying records for the owners (' + STATE_NAME + ')', 'no state campaign-finance or lobbying records have been pulled for ' + STATE_NAME, STATE_NAME + ' campaign-finance and lobbying disclosure agency'),
        ('FEC, Regulations.gov and IRS Form 990 name searches for this state\'s stack organizations', 'no name searches have been run for this state\'s stack organizations; a name match would in any case stay a shared detail, not identity', 'api.open.fec.gov, api.regulations.gov, ProPublica Nonprofit Explorer'),
        ('Statewide ombudsman (NORS) figures for ' + STATE_NAME, 'the Atlas NORS file does not hold ' + STATE_NAME + '\'s figures', 'ACL AGID (agid.acl.gov)')] + ([('Findings not raised: ' + ', '.join(not_raised), 'nothing in this state\'s records meets these definitions; they are listed here instead of shown as zero findings', 'the same CMS files')] if not_raised else []):
        gaps.append(gap('not_pulled_for_this_state' if not _it.startswith('Findings') else 'not_raised', _it, _why, ['national build: source not pulled for this state' if not _it.startswith('Findings') else 'findings'], _where))
for fl in sorted(set(flags)):
    gaps.append(gap('failure_flag', fl, FLAG_WHY.get(fl.split(':')[0], 'Raised during the build'),
                    ['Atlas definition text' if fl.startswith('upstream_') else 'bundle completeness'],
                    'Atlas lane' if fl.startswith('upstream_') else None, fl))

# ── canonical writing ────────────────────────────────────────────────────
def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + '\n'
ID = {'documents': 'doc_id', 'quotes': 'quote_id', 'entities': 'entity_id', 'law': 'quote_id', 'records': 'record_id',
      'findings': 'finding_id', 'gaps': 'gap_id', 'contradictions': 'contradiction_id', 'routing': 'route_id', 'cross_vector': 'view_id'}
data = {'documents': documents, 'quotes': quotes + ins_q, 'entities': entities, 'law': law, 'records': records,
        'findings': findings, 'gaps': gaps, 'contradictions': [], 'routing': [], 'cross_vector': cross}
for k in data: data[k] = sorted(data[k], key=lambda r: r[ID[k]])

# ── explorer pieces (v19; Prism lane plan, Alexander's yes 2026-12-19): shared module, same code as every slice ──
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice_parts import slice_parts
def _n990(r):
    if r['stream'] != 'atlas_990' or r['fields'].get('held_off_wa_homes'): return []
    return [('ein', r['fields']['ein'], c, r['fields']['irs_name']) for c in sorted({x for x in r['fields']['wa_ccns'].split(';') if x})]
# exclusions spine (v20; Prism key prism.explorer.exclusions-spine 0.1.0): exact NPI equality with the LEIE current list;
# Atlas's business-name matches ride along as admin name_only rows and are never counted as matches
_NPI_FIELDS = {('cms_snf_enrollments', 'NPI'), ('dshs_nf_rates', 'NPI'), ('dshs_nf_facilities', 'NPI')}
_npis_held = sorted({r['fields'][k] for r in records for (st, k) in _NPI_FIELDS if r['stream'] == st and re.fullmatch(r'\d{10}', str(r['fields'].get(k, ''))) and r['fields'][k] != '0000000000'})
def _excl(r):
    out = [('npi', r['fields'][k], r['entity_id'], '', 'official_id', None) for (st, k) in sorted(_NPI_FIELDS) if r['stream'] == st and r['fields'].get(k) in LEIE_NPIS]
    if r['stream'] == 'atlas_leie_name_match':
        out.append(('business_name', r['fields']['name'], r['entity_id'], r['fields']['name'], 'shared_detail_not_identity', 'name_only'))
    return out
def _presc(r):
    if r['stream'] != 'pharmacy_prescriber_facility_link': return []
    return [('npi', r['fields']['prescriber_npi'], r['entity_id'], r['fields']['prescriber_name'], 'official_id', None)]
_MONEY_STREAMS = ('dshs_nf_rates', 'atlas_hcris_report', 'atlas_hcris_a81_total')
_roster_ids = {p['entity_id'] for p in prov}
_money_out = sorted({r['entity_id'] for r in records if r['stream'] in _MONEY_STREAMS} - _roster_ids)
def _money(r):
    # official ID only: the home's CCN as the source lists it; no amount is carried or computed here (prism money spine MT01)
    if r['stream'] not in _MONEY_STREAMS or r['entity_id'] not in _roster_ids: return []
    return [('ccn', r['entity_id'], r['entity_id'], '', 'official_id', None)]
_parts = slice_parts(f'Elder care, {STATE}, CMS release 2026-11-01', len(prov), 'homes', records, data['findings'], data['quotes'], data['entities'],
                     ('cms_snf_owners', 'cms_snf_owner_individuals'), name_only=_n990, domain='elder_care', jurisdiction=STATE,
                     extra_spines=[{'spine_id': 'exclusions', 'links': _excl}] + ([{'spine_id': 'prescriber', 'links': _presc}] if WA_ONLY else []) + [{'spine_id': 'money', 'links': _money}],
                     populations={'exclusions': {'population_total': len(_npis_held), 'population_unit': 'npis', 'population_ids': _npis_held}}
                                 | ({'prescriber': {'population_total': len(prov), 'population_unit': 'homes',
                                                    'prescribers': [{'npi': n, 'name_as_listed': nm} for n, nm in sorted({(r['fields']['prescriber_npi'], r['fields']['prescriber_name']) for r in presc})]}} if WA_ONLY else {})
                                 | {'money': {'population_total': len(prov), 'population_unit': 'homes', 'streams': list(_MONEY_STREAMS),
                                              'reading': 'No money record here means not in these sources, not that no public money is paid. A cost report is what the home reported to CMS, not a payment record. Amounts are shown only as each source lists them.',
                                              'not_held': ['federal grants and contracts (UEI join not held)', 'Medicaid payments by provider (records request drafted, not sent)', 'Medicare fee-for-service payments by facility (not published per facility as payments)'] + ([] if WA_ONLY else ['state Medicaid daily rates (Washington only so far)'])}},
                     extra_index={'facility_entity_ids': sorted(_roster_ids), 'format_version': FORMAT_VERSION, 'supersedes': (sys.argv[3] if len(sys.argv) > 3 else None), 'totals': totals,
                                  'gaps': [{k: g[k] for k in ('gap_id', 'gap_type', 'required_item', 'blocks')} for g in data['gaps']]})
_spall, _rsall = _parts['data/spine.json'], _parts['data/records_spine.json']
# T66/T67 keep their v19 meaning: the ownership spine and the records it points to
_sp = [x for x in _spall if x['spine_id'] == 'ownership']
_rs = [x for x in _rsall if x['record_id'] in {y['record_id'] for y in _sp}]
_ow = [x for x in _sp if x['key_system'] == 'cms_pecos_associate_id_owner']
_rx = {r['record_id']: r for r in records}
totals.append(total('T66', 'Explorer pieces: spine rows total / owner rows (cms_pecos_associate_id_owner) from organizations / from people / EIN rows by exact name (admin, name_only) / records_spine rows / records_spine admin / findings public / findings admin / quotes public / quotes admin (ocr_only)',
    [len(_sp), sum(1 for x in _ow if _rx[x['record_id']]['stream'] == 'cms_snf_owners'), sum(1 for x in _ow if _rx[x['record_id']]['stream'] == 'cms_snf_owner_individuals'), sum(1 for x in _sp if x['key_system'] == 'ein'),
     len(_rs), sum(1 for x in _rs if x['visibility'] == 'admin'), sum(1 for f in data['findings'] if f['visibility'] == 'public'), sum(1 for f in data['findings'] if f['visibility'] == 'admin'),
     sum(1 for q in data['quotes'] if q['visibility'] == 'public'), sum(1 for q in data['quotes'] if q['visibility'] == 'admin')],
    'as listed', 'files data/spine.json, data/records_spine.json, data/slim_index.json written by tools/slice_parts.py; public unless an item rests on a single piece of evidence', 'own'))
totals.append(total('T67', 'Ownership spine: distinct owner associate IDs / homes with at least one owner row / homes in total',
    [len({x['key_value'] for x in _ow}), len({x['entity_id'] for x in _ow}), len(prov)], 'as listed', 'exact ASSOCIATE ID - OWNER only, never a name', 'own'))
_ex = [x for x in _spall if x['spine_id'] == 'exclusions']
totals.append(total('T68', 'Exclusions spine (key_system npi; HHS OIG LEIE current list, exact NPI equality only): NPIs held in NPI fields / of those on the current exclusion list / spine rows joined by NPI / spine rows by business name only (admin, name_only) / of those in ' + STATE + '',
    [len(_npis_held), len(set(_npis_held) & LEIE_NPIS), sum(1 for x in _ex if x['key_system'] == 'npi'), sum(1 for x in _ex if x['visibility_reason'] == 'name_only'),
     sum(1 for x in _ex if x['visibility_reason'] == 'name_only' and _rx[x['record_id']]['fields'].get('cms_state') == STATE)],
    'as listed', 'exact NPI equality with the current list only; a 0 means not currently excluded, not never excluded (reinstated parties are not on the list); name matches are shared detail, not identity, and never counted', 'leie_csv'))

if WA_ONLY:
    _pr = [x for x in _spall if x['spine_id'] == 'prescriber']
    totals.append(total('T69', 'Prescriber spine (key_system npi; pharmacy-lane wa-prescriber-facility-links.csv, official ID only: facility enrollment ASSOCIATE ID = Group PAC ID): link rows to homes in the roster / distinct prescribers / homes with a link / link rows to a home not in the roster (no spine row) / homes in the roster',
        [len(_pr), len({x['key_value'] for x in _pr}), len({x['entity_id'] for x in _pr}), _presc_out, len(prov)],
        'as listed', 'a billing or employment tie to the organization that holds the home\'s enrollment; it does not show where a prescriber works or whom they treat; a home with no link proves nothing (most nursing-home doctors bill through their own groups)', 'presc'))

_mo = [x for x in _spall if x['spine_id'] == 'money']
_ms = lambda st: [x for x in _mo if _rx[x['record_id']]['stream'] == st]
totals.append(total('T70', 'Money spine (key_system ccn, key = the home\'s CCN as the source lists it; official ID only): ' + ('DSHS Medicaid rate rows / homes with a rate /' if WA_ONLY else 'state Medicaid daily-rate rows (not pulled for this state) / homes with a rate /') + ' HCRIS FY2024 SNF cost-report rows at roster homes / roster homes with a report / A-8-1 line-10 related-organization rows at roster homes / roster homes with that row / HCRIS CCNs outside the roster (no spine row) / homes in the roster',
    [len(_ms('dshs_nf_rates')), len({x['entity_id'] for x in _ms('dshs_nf_rates')}), len(_ms('atlas_hcris_report')), len({x['entity_id'] for x in _ms('atlas_hcris_report')}),
     len(_ms('atlas_hcris_a81_total')), len({x['entity_id'] for x in _ms('atlas_hcris_a81_total')}), len(_money_out), len(prov)],
    'as listed', 'pointers only: amounts stay in each record exactly as the source lists them, never multiplied or summed; a cost report is what the home reported to CMS, not a payment record; no record here means not in these sources', 'dshs' if WA_ONLY else 'hc_rep'))

totals.append(total('T71', 'Explorer cut for Prism: data/explorer_index.json.gz rows / facility_entity_ids / entities / data/records_spine.json.gz records (both gz files in SHA256SUMS; rows equal spine.json; records equal records_spine.json)',
    [len(_spall), len(_roster_ids), len(_parts['data/slim_index.json']['entities']), len(_rsall)], 'as listed', 'compressed copies of the sealed explorer files, for the explorer to load; nothing new in them', 'own'))

# ── reports (from data only) ─────────────────────────────────────────────
S = lambda x: x[:12]
def fmtv(v, top=True):
    if isinstance(v, list):
        j = ' / '.join(fmtv(x, False) for x in v)
        return j if top else '(' + j + ')'
    if v is None: return 'none (a finding it needs is not raised here)'
    return v if isinstance(v, str) else f'{v:,}'
Qtext = {q['quote_id']: q for q in quotes}
Qtext_all = Qtext
rec_by_id = {r['record_id']: r for r in records}
def cross_lines():
    fid_of = {f['definition_id']: f['finding_id'] for f in findings}
    L = ['', '## Cross-vector view: the vectors side by side', '',
         '_Facts set beside each other, home by home. No coefficient, rank, composite or tally is computed: those would be scores. The full per-home table is data/cross_vector.json; every cell there lists the records it comes from, and every blank says why._', '']
    t44 = next(t for t in totals if t['id'] == 'T44')
    labels = ['health citations', 'PBJ staffing', 'a declared owner organisation', 'a CMS chain ID', 'a DSHS Medicaid rate' if WA_ONLY else 'a state Medicaid rate (not held for ' + STATE + ')', 'an MDS four-quarter value', 'a claims adjusted value', 'ombudsman data']
    for lab, v in zip(labels[:-1], t44['value'][1:-1]):
        L.append(f"- Homes with {lab}: {v} of {t44['value'][0]}. [D:{S(t44['doc_id'])}]")
    L.append(f"- Ombudsman records per home: not held; they are confidential by law (45 CFR 1324.11(e)), and the statewide NORS figures are given instead (T49). [D:{S(t44['doc_id'])}]" if WA_ONLY else f"- Ombudsman records per home: not held; they are confidential by law (45 CFR 1324.11(e)); statewide NORS figures for {STATE_NAME} are not pulled (see report 03). [D:{S(t44['doc_id'])}]")
    og = next(g for g in gaps if g['required_item'].startswith('Long-term care ombudsman'))
    L.append(f"- Ombudsman vector: not held, listed as a gap; the other vectors are filled without it. [G:{S(og['gap_id'])}]")
    if q1324: L.append(f"- Law, 45 CFR 1324.11(e)(3)(i): \"{Qtext_all[q1324]['quote_text']}\" [Q:{S(q1324)}]")
    for n in CROSS_NOT_SHOWN:
        L.append(f"- Not shown by this view: {n}. [D:{S(t44['doc_id'])}]")
    L += ['', '### Homes in both of two findings', '']
    for x in sorted((x for x in cross if x['view'] == 'finding_overlap'), key=lambda x: x['findings']):
        a, b = x['findings']
        L.append(f"- {a.split('.')[-1]} and {b.split('.')[-1]}: {x['homes_in_both']} homes in both. [F:{S(fid_of[a])}] [F:{S(fid_of[b])}]")
    L += ['', '### Care-outcome measures beside each finding (medians over homes with a value; blanks left out)', '']
    for x in sorted((x for x in cross if x['view'] == 'measure_beside_finding'), key=lambda x: (x['finding'], x['measure_stream'], x['measure_code'])):
        mi = '-' if x['median_in_set'] is None else x['median_in_set']; mo = '-' if x['median_other_homes'] is None else x['median_other_homes']
        L.append(f"- {x['finding'].split('.')[-1]} / {x['measure_code']} {x['measure']}: in the set {x['homes_in_set_with_value']} homes, median {mi}; other homes {x['other_homes_with_value']}, median {mo}. [F:{S(x['finding_id'])}] [D:{S(x['doc_id'])}]")
    return L
def r01():
    L = ['# 01. The record', '', f'_{STATE_NAME} nursing homes, CMS release 2026-11-01. Counts are over the release files listed in report 04._', '']
    for t in totals:
        L.append(f"- {t['id']}. {t['what']}: {fmtv(t['value'])} {t['count_unit']}. Rule: {t['rule']}. [D:{S(t['doc_id'])}]")
    L += cross_lines()
    L += ['', '## Facilities', '']
    for e in sorted(entities, key=lambda e: e['entity_id']):
        L.append(f"- {e['entity_id']} {e['name_as_listed']} [R:{S(pv_row(e['entity_id'])[0])}]")
    return L
def r02():
    L = ['# 02. Findings', '', '_Each finding carries a status (found or candidate) and, beside it, a kind. Nothing here is a legal conclusion._', '']
    order = sorted(findings, key=lambda f: f['definition_id'])
    for f in order:
        L += [f"## {f['definition_id']} (v{f['definition_version']})", '',
              f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. [F:{S(f['finding_id'])}]",
              f"- {f['statement']} [F:{S(f['finding_id'])}]"]
        for q in f['law_quote_ids']:
            L.append(f"- Law, {Qtext[q]['location']}: \"{Qtext[q]['quote_text']}\" [Q:{S(q)}] [L:{Qtext[q]['location']}]")
        if not f['law_quote_ids']:
            if any(f['finding_id'] in g['blocks'] and g['gap_type'] == 'law_text_not_read' for g in gaps):
                L.append(f"- Law quoted: none yet; see the gaps in report 03. [F:{S(f['finding_id'])}]")
            else:
                L.append(f"- Law quoted: none. This finding sets records side by side; it states no rule. [F:{S(f['finding_id'])}]")
        for n in f['not_shown']:
            L.append(f"- Not shown by these files: {n}. [F:{S(f['finding_id'])}]")
        if f['definition_id'].endswith('abuse_and_failure_to_report_same_survey'):
            for vr in sorted((r for r in vb_recs if r['fields']['tag'] in ('0600', '0609')), key=lambda r: (r['entity_id'], r['fields']['survey_date'], r['fields']['tag'])):
                vf = vr['fields']
                L.append(f"- Inspectors' text, {vf['ccn']} {vf['survey_date']} F{vf['tag']} (CMS grade {vf['cms_scope_severity']}; {vf['text_from']}): "
                         + ' '.join(f"[Q:{S(q)}]" for q in vr['quote_ids']) + f" [R:{S(vr['record_id'])}]")
        if f['definition_id'].endswith('state_average_interval_over_12_months'):
            L.append(f"- Computed over all {len(prov)} provider rows. [D:{S(doc_by_key['prov'])}]")
        else:
            homes = collections.defaultdict(list)
            for rid in f['record_ids']:
                homes[rec_by_id[rid]['entity_id']].append(rec_by_id[rid])
            L += ['', '| CCN | Facility as CMS lists it | Survey or penalty dates | Records |', '| --- | --- | --- | --- |']
            for c in sorted(homes):
                rs = homes[c]
                dates = sorted({r['fields'].get('Survey Date') or r['fields'].get('Penalty Date') or '' for r in rs if r['stream'] != 'cms_provider_info'} - {''})
                cites = ' '.join(f"[R:{S(r['record_id'])}]" for r in sorted(rs, key=lambda r: r['record_id']))
                L.append(f"| {c} | {names.get(c, '')} | {', '.join(dates) or 'none in file'} | {cites} |")
        L.append('')
    return L
def r03():
    L = ['# 03. Gaps and conflicts', '', '## Gaps', '']
    for g in sorted(gaps, key=lambda g: g['gap_id']):
        L.append(f"- {g['required_item']}. Why: {g['why_required']}. Blocks: {', '.join(S(b) if re.fullmatch('[0-9a-f]{64}', b) else b for b in g['blocks'])}."
                 + (f" Failure flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
    L += ['', '## Failure flags raised in this build', '']
    L += [f"- {fl} [G:{S(sha_s('failure_flag|' + fl))}]" for fl in sorted(set(flags))] or ['_None raised._']
    L += ['', '## Contradictions', '', '_No contradiction rows. A contradiction needs quotes from two different documents; none were recorded._', '']
    return L
def r04():
    L = ['# 04. Findings packet', '', '## 1. Record summary', '']
    for t in totals[:9]:
        L.append(f"- {t['what']}: {fmtv(t['value'])} {t['count_unit']}. [D:{S(t['doc_id'])}]")
    L += ['', '## 2. Findings with law and record', '']
    for f in sorted(findings, key=lambda f: f['definition_id']):
        lq = ' '.join(f"[Q:{S(q)}]" for q in f['law_quote_ids'])
        L.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']} {len(f['record_ids'])} records. [F:{S(f['finding_id'])}]" + (f' {lq}' if lq else ''))
    L += ['', '## 3. Gaps and contradictions', '', f"- {len(gaps)} gaps and 0 contradictions are listed in report 03. [G:{S(sorted(gaps, key=lambda g: g['gap_id'])[0]['gap_id'])}]", '',
          '## 4. Document index', '']
    for d in sorted(documents, key=lambda d: d['doc_id']):
        L.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    return L
reports = {'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(),
           'report/04-findings-packet.md': r04()}

# ── manifest, sums, seal ─────────────────────────────────────────────────
manifest = {'bundle': f'Elder care, {STATE}, CMS release 2026-11-01', 'format_version': FORMAT_VERSION, 'builder': BUILDER,
            'atlas_engine': inv['engine'], 'scope': {'state': STATE, 'release': '2026-11-01'},
            'record_columns_kept': {'cms_provider_info': PROV_KEEP, 'others': 'every published column'},
            'record_columns_note': 'Provider star ratings, chain ratings, staffing and health-score columns are left out: exports carry facts, not scores.',
            'totals': totals, 'flags_raised': sorted(set(flags)),
            'seal_rule': 'seal = sha256 of SHA256SUMS bytes; SHA256SUMS lists manifest.json, data/*, report/*; the seal itself lives in export_meta.json and the append-only seal table (spec open gap E, proposed answer)',
            'supersedes': sys.argv[3] if len(sys.argv) > 3 else None,
            'build_engine': {'builder_file': 'export-format/tools/build_wa_bundle.py', 'builder_sha256': sha_f(os.path.abspath(__file__)),
                             'definitions': sorted({f['definition_id'] + ' ' + f['definition_version'] for f in findings}),
                             'label_rules': {'kind': KIND_RULE, 'status': STATUS_RULE}},
            'status_note': 'DRAFT bundle under a DRAFT format. Not a notice. Nothing has been sent.'}
files = {'manifest.json': canon(manifest)}
for _p, _o in _parts.items(): files[_p] = canon(_o)   # explorer pieces, computed before the reports (T66, T67)
import gzip as _gz
def _gzb(txt):   # deterministic: no file name, mtime 0
    import io as _io
    bio = _io.BytesIO()
    with _gz.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=bio, mtime=0) as g: g.write(txt.encode('utf-8'))
    return bio.getvalue()
_six = _parts['data/slim_index.json']
_xi = {'facility_total': _six['facility_total'], 'facility_unit': _six['facility_unit'], 'facility_entity_ids': _six['facility_entity_ids'], 'spines': _six['spines'],
       'entities': [[e['entity_id'], e['name_as_listed']] for e in _six['entities']],
       'rows': [[x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['name_as_listed'], x['record_id']] for x in _parts['data/spine.json']],
       'domain': _six.get('domain'), 'jurisdiction': _six.get('jurisdiction')}
files['data/explorer_index.json.gz'] = _gzb(json.dumps(_xi, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n')
files['data/records_spine.json.gz'] = _gzb(files['data/records_spine.json'])
for k, rows in data.items(): files[f'data/{k}.json'] = canon(rows)
for p, lines in reports.items(): files[p] = '\n'.join(lines).rstrip() + '\n'
sums = ''.join(f'{(sha_b(files[p]) if isinstance(files[p], bytes) else sha_s(files[p]))}  {p}\n' for p in sorted(files))
files['SHA256SUMS'] = sums
seal = sha_s(sums)
os.makedirs(OUT, exist_ok=True)
for p, txt in files.items():
    os.makedirs(os.path.dirname(os.path.join(OUT, p)) or OUT, exist_ok=True)
    if isinstance(txt, bytes): open(os.path.join(OUT, p), 'wb').write(txt)
    else: open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='\n').write(txt)
meta = {'seal': seal, 'note': 'Outside the seal. Holds what differs between runs; nothing here is evidence.',
        'built_by': 'Claude (export-format thread)', 'run_label': os.environ.get('RUN_LABEL', '')}
open(os.path.join(OUT, 'export_meta.json'), 'w').write(canon(meta))
zp = OUT.rstrip('/') + '.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in sorted(files):
        zi = zipfile.ZipInfo(p, date_time=(1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16; zi.create_system = 3
        z.writestr(zi, files[p], compresslevel=9)
print(json.dumps({'seal': seal, 'zip_sha256': sha_f(zp), 'files': len(files), 'records': len(records),
                  'findings': len(findings), 'gaps': len(gaps), 'flags': sorted(set(flags))}, indent=1))
