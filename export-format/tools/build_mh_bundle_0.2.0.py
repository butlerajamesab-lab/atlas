#!/usr/bin/env python3
"""Mental health facilities bundle, WA with national counts beside it (CMS Q3 2026 files).

Domain plug-in on bundle_core.py. Written after the answer key
(WA_MENTAL_HEALTH_BUNDLE_KEY_v0.1.json, committed first) and without reading it.
v2 (0.2.0): written after key v0.2 was committed (atlas b65f376). Adds the other IPF measures
already held, WA hours beside the state totals, hospital cost-report pharmacy lines (the
mental-health side of the shared pharmacy lane), five law sections and six gaps. The national
'most states' organization list of v1 is replaced by the WA owner organizations in name
order: a list cut at the top 10 by count is a ranking.

Usage: python3 -I build_mh_bundle.py <inputs_dir> <private_dir> <out_dir>
  inputs_dir  : lane inputs (cms/, pdc/, law/, guidance/, api/)
  private_dir : public files kept out of the project because they name people
                (CMS hospital owners file, OIG LEIE); only organization rows and counts are used
"""
import csv, collections, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle_core as core
from bundle_core import Bundle, S, fmtv, markup_text, norm

IN, PRIV, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
P = lambda *a: os.path.join(IN, *a)
CMS, GOV, OFR, LRC = ('Centers for Medicare & Medicaid Services', 'U.S. Government Publishing Office (govinfo), United States Code 2024 edition',
                      'Office of the Federal Register (eCFR versioner API)', 'Office of the Law Revision Counsel')
ECFR = 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-07/title-42.xml?section='
USC = 'https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-'
PSY = {'04': 'Psychiatric', '24': "Medicaid Only Children's Psychiatric", '25': 'Medicaid Only Psychiatric Hospitals'}
AO = {'0': 'not accredited', '1': 'The Joint Commission (JC)', '2': 'AOA/HFAP', '3': 'DNV', '7': 'ACHC', '9': 'CIHQ'}
CTRL = {'01': 'church', '02': 'private not-for-profit', '03': 'other', '04': 'private for-profit', '05': 'federal',
        '06': 'state', '07': 'local', '08': 'hospital district or authority', '09': 'physician ownership', '10': 'tribal'}
TERM = {'00': 'active', '01': 'voluntary: merger, closure', '02': 'voluntary: dissatisfaction with reimbursement',
        '03': 'voluntary: risk of involuntary termination', '04': 'voluntary: other reason', '05': 'involuntary: failure to meet health/safety requirements',
        '06': 'involuntary: failure to meet agreement', '07': 'other: provider status change'}
FILE_DATE = '20261001'   # POS Q3 2026 processing date
ymd = lambda s: f'{s[:4]}-{s[4:6]}-{s[6:]}' if len(s) == 8 else s

b = Bundle('Mental health facilities, WA with national counts, CMS Q3 2026', os.path.abspath(__file__),
           'export.bundle_builder.mental_health_facilities', '0.2.0',
           {'state': 'WA', 'national_beside': True, 'facility_kinds': ['psychiatric hospital (POS subtypes 04, 24, 25)', 'psychiatric residential treatment facility (iQIES provider type 4)'],
            'answer_key': 'export.key.wa-mental-health-facilities-cms-2026q3 v0.2 (written and committed before this builder version)'})

# ── documents ────────────────────────────────────────────────────────────
D = b.doc
D('pos', P('cms', 'pos_qies_hospital_and_other_Q3_2026.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-10/e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv', 'POS Q3 2026 (file modified 2026-10-14)', '2026-12-18')
D('iqies', P('cms', 'pos_iqies_Q3_2026.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-10/d7e32873-6bf0-4719-9048-376972900d5c/POS_iQIES.DATA.Q3_2026.csv', 'POS iQIES Q3 2026 (processing date 10/01/2026)', '2026-12-18')
D('layout', P('cms', 'qies_pos_other_layout_MAR23.pdf'), 'cms_record_layout_pdf', CMS,
  'https://data.cms.gov/sites/default/files/2023-07/0ca58d5d-7914-4532-b22d-41741d3e6151/P.QWB.POSQ.OTHER.LAYOUT.MAR23.pdf', 'POS record layout dated 04/02/2023', '2026-12-18')
D('dict', P('cms', 'iqies_pos_data_dictionary_Oct2026.xlsx'), 'cms_data_dictionary_xlsx', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/dd404bad-f893-4c80-b472-ab600bee1405/iQIES%20POS%20Data%20Dictionary%20Oct2026.xlsx', 'iQIES POS data dictionary October 2026', '2026-12-18')
D('enr', P('cms', 'hospital_enrollments_2026.11.12.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/68a679e0-ec3c-4c6f-98cf-566084547755/Hospital_Enrollments_2026.11.12.csv', 'Hospital enrollments 2026-11-12', '2026-12-18')
D('own', os.path.join(PRIV, 'hospital_owners_2026.11.12.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/937b8468-6c43-423e-bdd0-853e3e969020/Hospital_Owners_2026.11.12.csv', 'Hospital all owners 2026-11-12', '2026-12-18')
D('ipf', P('pdc', 'ipf_quality_by_facility__q9vs-r7wp__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/e56cdbea2d002358610ebdb957cb35de_1792599830/IPFQR_QualityMeasures_Facility.csv', 'Provider Data Catalog q9vs-r7wp, modified 2026-10-19', '2026-12-18')
D('ipfs', P('pdc', 'ipf_quality_by_state__dc76-gh7x__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/aaf5b6168e889e217580d86b5c443c6d_1792599842/IPFQR_QualityMeasures_State.csv', 'Provider Data Catalog dc76-gh7x, modified 2026-10-19', '2026-12-18')
D('ipfn', P('pdc', 'ipf_quality_national__s5xg-sys6__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/463e16600bec8c0aeb75ebfaef253ab7_1792599837/IPFQR_QualityMeasures_National.csv', 'Provider Data Catalog s5xg-sys6, modified 2026-10-19', '2026-12-18')
D('leie', os.path.join(PRIV, 'leie_UPDATED.csv'), 'oig_release_file', 'HHS Office of Inspector General',
  'https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv', 'LEIE UPDATED.csv (file modified 2026-12-10)', '2026-12-18')
D('names', P('api', 'name_matches_2026-12-18.json'), 'derived_api_read', 'Derived in this lane from api.open.fec.gov (Schedule A, committees) and api.regulations.gov (v4 comments)',
  'https://api.open.fec.gov/v1/ ; https://api.regulations.gov/v4/', 'API reads 2026-12-18', '2026-12-18')
for sec in ['482.13', '482.60', '488.7', '489.53', '441.151', '483.374']:
    D('cfr' + sec, P('law', f'ecfr_42cfr_{sec}.xml'), 'ecfr_section_xml', OFR, ECFR + sec,
      'point in time 2026-12-07 (title 42 latest issue; same bytes at 2026-12-09 and 2026-12-15)', '2026-12-17' if sec in ('482.13', '482.60', '441.151', '483.374') else '2026-12-18')
D('usc1395bb', P('law', 'usc42_1395bb.htm'), 'us_code_section_html', GOV, USC + 'chap7-subchapXVIII-partE-sec1395bb.htm', 'United States Code, 2024 edition', '2026-12-18')
D('usc1396d', P('law', 'usc42_1396d.htm'), 'us_code_section_html', GOV, USC + 'chap7-subchapXIX-sec1396d.htm', 'United States Code, 2024 edition', '2026-12-18')
D('usc10805', P('law', 'usc42_10805.htm'), 'us_code_section_html', GOV, USC + 'chap114-subchapI-partA-sec10805.htm', 'United States Code, 2024 edition', '2026-12-17')
D('cfr412.433', P('law', 'ecfr_42cfr_412.433.xml'), 'ecfr_section_xml', OFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-15/title-42.xml?part=412&section=412.433',
  'point in time 2026-12-15', '2026-12-18')
WALEG = 'Washington State Legislature (app.leg.wa.gov)'
D('rcw71.24.035', P('law', 'rcw_71.24.035.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=71.24.035', 'RCW as served 2026-12-18', '2026-12-18')
D('rcw71.24.025', P('law', 'rcw_71.24.025.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=71.24.025', 'RCW as served 2026-12-18', '2026-12-18')
D('hcris', P('cms', 'HOSP10FY2024.ZIP'), 'cms_release_file', CMS, 'https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2024.ZIP',
  'HCRIS hospital cost reports, form 2552-10, fiscal year 2024 file (members dated 2026-10-02)', '2026-12-18')
D('form2552', P('guidance', 'R25P240f.pdf'), 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240f.pdf)',
  'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: form CMS-2552-10 (02-2026)', '2026-12-18')
D('instr2552', P('guidance', 'R25P240i.pdf'), 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240i.pdf)',
  'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: instructions', '2026-12-18')
D('cmspage', P('guidance', 'cms_psychiatric_hospitals_page.html'), 'cms_web_page', CMS,
  'https://www.cms.gov/medicare/health-safety-standards/certification-compliance/psychiatric-hospitals', 'page as served 2026-12-18 (Last-Modified header 2026-12-18 00:34 GMT)', '2026-12-18')
D('ai2005', P('guidance', 'admin-info-20-05-hospitalpsych.pdf'), 'cms_guidance_pdf', CMS,
  'https://cms.gov/files/document/admin-info-20-05-hospitalpsych.pdf', 'Admin Info 20-05-Hospital/Psych, January 13, 2020', '2026-12-18')
D('qso2519', P('guidance', 'qso-25-19-all.pdf'), 'cms_guidance_pdf', CMS,
  'https://www.cms.gov/files/document/qso-25-19-all.pdf', 'QSO-25-19-ALL, June 18, 2025', '2026-12-18')


def pdf_pages(path, layout=True):
    out = subprocess.run(['pdftotext'] + (['-layout'] if layout else []) + [path, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    return [norm(p) for p in out.split('\f')]


# ── quotes: law ─────────────────────────────────────────────────────────
XRULE = 'found in the file text with markup removed, entities unescaped and whitespace collapsed'
PRULE = 'found in poppler pdftotext -layout text of the cited page, whitespace collapsed'
T = {k: markup_text(b.doc_paths[k]) for k in b.doc_by_key if k.startswith(('cfr', 'usc', 'rcw')) or k == 'cmspage'}
L = b.law_row
L('42 U.S.C. 1395bb(b)', 'usc1395bb', '42 U.S.C. 1395bb(b) (Social Security Act section 1865(b))',
  'The Secretary may not disclose any accreditation survey (other than a survey with respect to a home health agency or, beginning on December 27, 2020, a hospice program) made and released to the Secretary by the American Osteopathic Association or any other national accreditation body, of an entity accredited by such body, except that the Secretary may disclose such a survey and information related to such a survey to the extent such survey and information relate to an enforcement action taken by the Secretary.',
  T['usc1395bb'], 'govinfo USCODE-2024, read 2026-12-18', XRULE)
L('42 CFR 488.7(b)', 'cfr488.7', '42 CFR 488.7(b)',
  "(b) With the exception of home health agency and hospice program surveys, general disclosure of an accrediting organization's survey information is prohibited under section 1865(b) of the Act. CMS may publicly disclose an accreditation survey and information related to the survey, upon written request, to the extent that the accreditation survey and survey information are related to an enforcement action taken by CMS.",
  T['cfr488.7'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 482.60', 'cfr482.60', '42 CFR 482.60',
  'Psychiatric hospital must— (a) Be primarily engaged in providing, by or under the supervision of a doctor of medicine or osteopathy, psychiatric services for the diagnosis and treatment of mentally ill persons; (b) Meet the conditions of participation specified in §§ 482.1 through 482.23 and §§ 482.25 through 482.57; (c) Maintain clinical records on all patients, including records sufficient to permit CMS to determine the degree and intensity of treatment furnished to Medicare beneficiaries, as specified in § 482.61; and (d) Meet the staffing requirements specified in § 482.62.',
  T['cfr482.60'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 482.13(e)', 'cfr482.13', '42 CFR 482.13(e)',
  '(e) Standard: Restraint or seclusion. All patients have the right to be free from physical or mental abuse, and corporal punishment. All patients have the right to be free from restraint or seclusion, of any form, imposed as a means of coercion, discipline, convenience, or retaliation by staff. Restraint or seclusion may only be imposed to ensure the immediate physical safety of the patient, a staff member, or others and must be discontinued at the earliest possible time.',
  T['cfr482.13'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 482.13(g)(1)', 'cfr482.13', '42 CFR 482.13(g) and (g)(1)',
  "(g) Standard: Death reporting requirements: Hospitals must report deaths associated with the use of seclusion or restraint. (1) With the exception of deaths described under paragraph (g)(2) of this section, the hospital must report the following information to CMS by telephone, facsimile, or electronically, as determined by CMS, no later than the close of business on the next business day following knowledge of the patient's death:",
  T['cfr482.13'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 489.53(a)', 'cfr489.53', '42 CFR 489.53(a) opening words',
  '(a) Basis for termination of agreement. CMS may terminate the agreement with any provider if CMS finds that any of the following failings is attributable to that provider,',
  T['cfr489.53'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 489.53(a)(3)', 'cfr489.53', '42 CFR 489.53(a)(3) first sentence',
  '(3) It no longer meets the appropriate conditions of participation or requirements (for SNFs and NFs) set forth elsewhere in this chapter.',
  T['cfr489.53'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 U.S.C. 1396d(i)', 'usc1396d', '42 U.S.C. 1396d(i)',
  'The term "institution for mental diseases" means a hospital, nursing facility, or other institution of more than 16 beds, that is primarily engaged in providing diagnosis, treatment, or care of persons with mental diseases, including medical attention, nursing care, and related services.',
  T['usc1396d'], 'govinfo USCODE-2024, read 2026-12-18', XRULE)
L('42 CFR 441.151(a)', 'cfr441.151', '42 CFR 441.151(a)(1)-(2)(ii)',
  '(a) Inpatient psychiatric services for individuals under age 21 must be: (1) Provided under the direction of a physician; (2) Provided by— (i) A psychiatric hospital that undergoes a State survey to determine whether the hospital meets the requirements for participation in Medicare as a psychiatric hospital as specified in § 482.60 of this chapter, or is accredited by a national organization whose psychiatric hospital accrediting program has been approved by CMS;',
  T['cfr441.151'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane)', XRULE)
L('42 CFR 483.374(b)', 'cfr483.374', '42 CFR 483.374(b) opening',
  "(b) Reporting of serious occurrences. The facility must report each serious occurrence to both the State Medicaid agency and, unless prohibited by State law, the State-designated Protection and Advocacy system. Serious occurrences that must be reported include a resident's death, a serious injury to a resident as defined in § 483.352 of this part, and a resident's suicide attempt.",
  T['cfr483.374'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane)', XRULE)
L('42 U.S.C. 10805(a)(1)', 'usc10805', '42 U.S.C. 10805(a)(1)(A)-(B)',
  'shall— (1) have the authority to— (A) investigate incidents of abuse and neglect of individuals with mental illness if the incidents are reported to the system or if there is probable cause to believe that the incidents occurred; (B) pursue administrative, legal, and other appropriate remedies to ensure the protection of individuals with mental illness who are receiving care or treatment in the State;',
  T['usc10805'], 'govinfo USCODE-2024, read 2026-12-17 (Prism lane)', XRULE)

L('42 CFR 483.374(c)', 'cfr483.374', '42 CFR 483.374(c)',
  "(c) Reporting of deaths. In addition to the reporting requirements contained in paragraph (b) of this section, facilities must report the death of any resident to the Centers for Medicare & Medicaid Services (CMS) regional office. (1) Staff must report the death of any resident to the CMS regional office by no later than close of business the next business day after the resident's death.",
  T['cfr483.374'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 412.433(a)', 'cfr412.433', '42 CFR 412.433(a)',
  '(a) Statutory authority. Section 1886(s)(4) of the Act requires the Secretary to implement a quality reporting program for inpatient psychiatric hospitals and psychiatric units. Under section 1886(s)(4) of the Act, for an IPF paid under the IPF PPS that fails to submit data required for the quality measures and standardized patient assessment data selected by the Secretary in a form and manner and at a time specified by the Secretary, we reduce the otherwise applicable annual update to the standard Federal rate by 2.0 percentage points with respect to the applicable fiscal year.',
  T['cfr412.433'], 'eCFR point in time 2026-12-15, read 2026-12-18', XRULE)
L('42 CFR 412.433(b)', 'cfr412.433', '42 CFR 412.433(b)',
  '(b) Participation in the IPFQR Program. To participate in the IPFQR Program, an IPF (as defined under § 412.402) that is paid under the IPF PPS must: (1) Register and maintain an account on the CMS-designated information system before beginning to report data, identification of a security official is necessary to complete such registration; and (2) Submit a notice of participation (NOP).',
  T['cfr412.433'], 'eCFR point in time 2026-12-15, read 2026-12-18', XRULE)
L('RCW 71.24.035(1)', 'rcw71.24.035', 'RCW 71.24.035(1)',
  '(1) The authority is designated as the state behavioral health authority which includes recognition as the single state authority for substance use disorders, state opioid treatment authority, and state mental health authority.',
  T['rcw71.24.035'], 'app.leg.wa.gov, read 2026-12-18', XRULE)
L('RCW 71.24.025(6)', 'rcw71.24.025', 'RCW 71.24.025(6)',
  '(6) "Authority" means the Washington state health care authority.',
  T['rcw71.24.025'], 'app.leg.wa.gov, read 2026-12-18', XRULE)

# ── quotes: CMS guidance and code meanings ───────────────────────────────
G = {}
G['cmspage'] = b.quote('cmspage', 'CMS Psychiatric Hospitals web page, paragraph on accredited psychiatric hospitals',
                       'Psychiatric hospitals participating in Medicare and accredited by AoA or JCAHO under their hospital accreditation programs or under JCAHO’s consolidated standards for adult psychiatric facilities are deemed to meet the Medicare requirements for hospitals, with the exception of the special medical record and staffing requirements.',
                       'cms_guidance', T['cmspage'], XRULE)
ai = pdf_pages(b.doc_paths['ai2005'])
G['ai2005'] = b.quote('ai2005', 'Admin Info 20-05-Hospital/Psych, page 1', 'Currently, the SA surveys the hospital requirements in all non- deemed psychiatric hospitals as well as during validation and complaint surveys of deemed psychiatric hospitals.',
                      'cms_guidance', ai[0], PRULE)
qso = pdf_pages(b.doc_paths['qso2519'])
G['qso2519'] = b.quote('qso2519', 'QSO-25-19-ALL, page 1', 'This guidance does not apply to Accrediting Organization (AO) survey findings, except those related to surveys of Hospice and Home Health Agencies.',
                       'cms_guidance', qso[0], PRULE)
lay = pdf_pages(b.doc_paths['layout'])
C = {}
C['sub'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "04=Psychiatric 05=Rehabilitation", 'code_meaning', lay[0], PRULE)
C['sub2'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "24=Medicaid Only Children's Psychiatric 25=Medicaid Only Psychiatric Hospitals", 'code_meaning', lay[0], PRULE)
C['term'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '00=ACTIVE PROVIDER 01=VOLUNTARY-MERGER, CLOSURE', 'code_meaning', lay[27], PRULE)
frm = ' '.join(pdf_pages(b.doc_paths['form2552'])); ins = ' '.join(pdf_pages(b.doc_paths['instr2552']))
C['hc15'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 15', '15 01500 Pharmacy', 'code_meaning', frm, PRULE)
C['hc73'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 73', '73 07300 Drugs Charged to Patients', 'code_meaning', frm, PRULE)
C['hccol7'] = b.quote('instr2552', 'section 4013, Worksheet A, column 7', 'Column 7--Adjust the amounts in column 5 by the amounts in column 6 (increase or decrease), and extend the net balances to column 7.', 'code_meaning', ins, PRULE)
C['term05'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '05=INVOLUNTARY-FAILURE TO MEET HEALTH/SAFETY REQ 06=INVOLUNTARY-FAILURE TO MEET AGREEMENT', 'code_meaning', lay[27], PRULE)
C['ctrl'] = b.quote('layout', 'PDF page 29 (hospital category 01, GNRL_CNTL_TYPE_CD)', '04=PRIVATE (FOR PROFIT) 05=FEDERAL 06=STATE 07=LOCAL', 'code_meaning', lay[28], PRULE)
C['acr'] = b.quote('layout', 'PDF page 32 (hospital category 01, ACRDTN_TYPE_CD)',
                   'Indicates an accrediting organization deeming the provider. If a provider is deemed by multiple accrediting organizations then the accrediting organization with the earliest active deeming effective date is displayed in this field.',
                   'code_meaning', lay[31], PRULE)
C['acr2'] = b.quote('layout', 'PDF page 32 (hospital category 01, ACRDTN_TYPE_CD)', 'VALUES: 0=NOT ACCREDITED 1=JC 2=AOA/HFAP 3=DNV 7=ACHC 9=CIHQ', 'code_meaning', lay[31], PRULE)
import zipfile as _z, xml.etree.ElementTree as _et
def xlsx_row_text(path, sheet_name, row_num):
    # minimal reader: shared strings + the named sheet, row text joined by ' | '
    z = _z.ZipFile(path); ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    sst = [norm(''.join(t.text or '' for t in si.iter('{%s}t' % ns['m']))) for si in _et.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns)]
    wb = _et.fromstring(z.read('xl/workbook.xml'))
    rels = _et.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rid = [s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id') for s in wb.find('m:sheets', ns) if s.get('name') == sheet_name][0]
    target = [r.get('Target') for r in rels if r.get('Id') == rid][0].lstrip('/')
    sh = _et.fromstring(z.read(target if target.startswith('xl/') else 'xl/' + target))
    for row in sh.iter('{%s}row' % ns['m']):
        if row.get('r') == str(row_num):
            vals = []
            for c in row.findall('m:c', ns):
                v = c.find('m:v', ns); isv = c.find('m:is', ns)
                if c.get('t') == 's' and v is not None: vals.append(sst[int(v.text)])
                elif isv is not None: vals.append(norm(''.join(t.text or '' for t in isv.iter('{%s}t' % ns['m']))))
                elif v is not None: vals.append(v.text)
            return ' | '.join(vals)
    return ''
C['prtf'] = b.quote('dict', 'sheet M1, row 3', '4 | Psychiatric Residential Treatment Facility', 'code_meaning',
                    xlsx_row_text(b.doc_paths['dict'], 'M1', 3), 'found in the cell values of the cited sheet row, joined with " | "')

# ── records ──────────────────────────────────────────────────────────────
def rows(path):
    enc = 'utf-8-sig' if path.endswith('.csv') and '/pdc/' in path else 'latin-1'
    with open(path, encoding=enc, newline='') as f:
        yield from csv.DictReader(f)

POS_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
            'TRMNTN_EXPRTN_DT', 'CRTFCTN_DT', 'CRTFCTN_ACTN_TYPE_CD', 'ORGNL_PRTCPTN_DT', 'GNRL_CNTL_TYPE_CD', 'ACRDTN_TYPE_CD',
            'ACRDTN_EFCTV_DT', 'ACRDTN_EXPRTN_DT', 'BED_CNT', 'CRTFD_BED_CNT', 'CHOW_CNT', 'CHOW_DT']
b.columns_kept['cms_pos_psych_hospital'] = POS_KEEP
pos = {}
for r in rows(b.doc_paths['pos']):
    if r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
        f = {k: r[k] for k in POS_KEEP}
        pos[r['PRVDR_NUM']] = (f, b.record('cms_pos_psych_hospital', 'POS Q3 2026', r['PRVDR_NUM'], 'cms_ccn', r['FAC_NAME'], f, 'pos'))
active = {c: v for c, v in pos.items() if v[0]['PGM_TRMNTN_CD'] == '00'}
wa_all = {c: v for c, v in pos.items() if v[0]['STATE_CD'] == 'WA'}
wa = {c: v for c, v in active.items() if v[0]['STATE_CD'] == 'WA'}
deemed = {c: v for c, v in active.items() if v[0]['ACRDTN_TYPE_CD'] not in ('0', '')}
wa_deemed = {c: v for c, v in wa.items() if c in deemed}
stale = {c for c, v in deemed.items() if v[0]['ACRDTN_EXPRTN_DT'] and v[0]['ACRDTN_EXPRTN_DT'] < FILE_DATE}

PRTF_KEEP = ['prvdr_num', 'fac_name', 'st_adr', 'city_name', 'state_cd', 'zip_cd', 'prvdr_type_id', 'prvdr_sbtyp_id', 'pgm_trmntn_cd',
             'trmntn_exprtn_dt', 'crtfctn_dt', 'orgnl_prtcptn_dt', 'acrdtn_type_cd', 'control_type', 'bed_cnt', 'crtfd_bed_cnt', 'processing_date']
b.columns_kept['cms_iqies_prtf'] = PRTF_KEEP
prtf = {}
for r in rows(b.doc_paths['iqies']):
    if r['prvdr_type_id'] == '4':
        f = {k: r[k] for k in PRTF_KEEP}
        prtf[r['prvdr_num']] = (f, b.record('cms_iqies_prtf', 'POS iQIES Q3 2026', r['prvdr_num'], 'cms_ccn', r['fac_name'], f, 'iqies'))
if len(prtf) != sum(1 for r in rows(b.doc_paths['iqies']) if r['prvdr_type_id'] == '4'):
    b.flag('duplicate_prtf_ccn')

# v2: the other measures CMS publishes in the same file (readmission columns are left out: they carry a CMS category label)
IPF_MORE = ('SMD ', 'SUB-2', 'SUB-3', 'TOB-3', 'TR-1 ', 'FAPH', 'MedCont', 'IMM-2')
IPF_MEAS = ['SMD %', 'SUB-2 %', 'SUB-3 %', 'TOB-3 %', 'TR-1 %', 'FAPH-7 %', 'FAPH-30 %', 'MedCont %', 'IMM-2 %']
IPF_KEEP_BASE = ['Facility ID', 'Facility Name', 'City/Town', 'State', 'ZIP Code', 'County/Parish']
ipf = {}
for r in rows(b.doc_paths['ipf']):
    keep = IPF_KEEP_BASE + [k for k in r if (k.startswith(('HBIPS-2 Overall', 'HBIPS-3 Overall') + IPF_MORE) or k in ('Start Date', 'End Date', 'Flu Season Start Date', 'Flu Season End Date'))
                            and not k.startswith('READM')]
    f = {k: r[k] for k in keep}
    ipf[r['Facility ID']] = (f, b.record('cms_ipf_quality_facility', 'IPFQR 2026-10-19', r['Facility ID'], 'cms_ccn', r['Facility Name'], f, 'ipf'))
b.columns_kept['cms_ipf_quality_facility'] = keep
area = {}
for r in rows(b.doc_paths['ipfs']):
    if r['State'] == 'WA':
        f = {k: r[k] for k in r if k == 'State' or 'HBIPS-2' in k or 'HBIPS-3' in k}
        area['WA'] = (f, b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'WA', 'usps_state', 'Washington', f, 'ipfs'))
for r in rows(b.doc_paths['ipfn']):
    f = {k: r[k] for k in r if 'HBIPS-2' in k or 'HBIPS-3' in k}
    area['US'] = (f, b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'US', 'nation', 'United States', f, 'ipfn'))
b.columns_kept['cms_ipf_quality_area'] = 'State plus every HBIPS-2 and HBIPS-3 column'

ENR_KEEP = ['ENROLLMENT ID', 'ENROLLMENT STATE', 'PROVIDER TYPE TEXT', 'NPI', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'DOING BUSINESS AS NAME',
            'INCORPORATION DATE', 'INCORPORATION STATE', 'ORGANIZATION TYPE STRUCTURE', 'PROPRIETARY NONPROFIT', 'CITY', 'STATE', 'ZIP CODE', 'SUBGROUP - PSYCHIATRIC']
b.columns_kept['cms_hospital_enrollment'] = ENR_KEEP
enr_all = [r for r in rows(b.doc_paths['enr']) if r['CCN'] in pos]
enr_by = collections.defaultdict(list)
for r in enr_all:
    enr_by[r['CCN']].append(r)
eid2ccn = {r['ENROLLMENT ID']: r['CCN'] for r in enr_all}
wa_enr = {}
for c in sorted(wa):
    for r in enr_by.get(c, []):
        f = {k: r[k] for k in ENR_KEEP}
        wa_enr.setdefault(c, []).append(b.record('cms_hospital_enrollment', '2026-11-12', c, 'cms_ccn', wa[c][0]['FAC_NAME'], f, 'enr'))

OWN_KEEP = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
            'ASSOCIATION DATE - OWNER', 'ORGANIZATION NAME - OWNER', 'DOING BUSINESS AS NAME - OWNER', 'CITY - OWNER', 'STATE - OWNER',
            'PERCENTAGE OWNERSHIP', 'CREATED FOR ACQUISITION - OWNER', 'CORPORATION - OWNER', 'LLC - OWNER', 'HOLDING COMPANY - OWNER',
            'INVESTMENT FIRM - OWNER', 'FOR PROFIT - OWNER', 'NON PROFIT - OWNER', 'PRIVATE EQUITY COMPANY - OWNER', 'REIT - OWNER',
            'CHAIN HOME OFFICE - OWNER', 'OWNED BY ANOTHER ORG OR IND - OWNER']
b.columns_kept['cms_hospital_owner_org'] = OWN_KEEP + ['(rows with TYPE - OWNER = I, individuals, are never carried; only their count)']
own_active = [r for r in rows(b.doc_paths['own']) if r['ENROLLMENT ID'] in eid2ccn and eid2ccn[r['ENROLLMENT ID']] in active]
CTRL_ROLES = ('34', '35', '43')
org_rows = [r for r in own_active if r['TYPE - OWNER'] == 'O' and r['ROLE CODE - OWNER'] in CTRL_ROLES]
org_ccns, org_states = collections.defaultdict(set), collections.defaultdict(set)
for r in org_rows:
    c = eid2ccn[r['ENROLLMENT ID']]
    org_ccns[r['ORGANIZATION NAME - OWNER']].add(c); org_states[r['ORGANIZATION NAME - OWNER']].add(active[c][0]['STATE_CD'])
wa_own = collections.defaultdict(list)
for r in own_active:
    c = eid2ccn[r['ENROLLMENT ID']]
    if c in wa and r['TYPE - OWNER'] == 'O':
        f = {k: r[k] for k in OWN_KEEP}
        wa_own[c].append(b.record('cms_hospital_owner_org', '2026-11-12', c, 'cms_ccn', wa[c][0]['FAC_NAME'], f, 'own'))
wa_ind_rows = sum(1 for r in own_active if eid2ccn[r['ENROLLMENT ID']] in wa and r['TYPE - OWNER'] == 'I')
wa_org_ctrl = [r for r in org_rows if eid2ccn[r['ENROLLMENT ID']] in wa]
pe_ccns = {eid2ccn[r['ENROLLMENT ID']] for r in own_active if r['PRIVATE EQUITY COMPANY - OWNER'] == 'Y'}
reit_ccns = {eid2ccn[r['ENROLLMENT ID']] for r in own_active if r['REIT - OWNER'] == 'Y'}

# OIG exclusion list, by NPI (an official identifier)
npis = {r['NPI'] for r in enr_all if r['NPI']}
leie_hits = [r for r in rows(b.doc_paths['leie']) if r['NPI'] in npis]

# name matches (shared detail, not identity)
nm = json.load(open(b.doc_paths['names']))
cms_owner_assoc = {r['ORGANIZATION NAME - OWNER']: r['ASSOCIATE ID - OWNER'] for r in own_active if r['TYPE - OWNER'] == 'O'}
canon_n = lambda s: re.sub(r'[^A-Z0-9 ]', '', ' '.join((s or '').upper().split())).strip()
assoc_by_canon = {canon_n(k): (k, v) for k, v in cms_owner_assoc.items()}
name_recs = []
for x in nm['fec_schedule_a']:
    for m in x['exact_matches']:
        cms_name, assoc = assoc_by_canon[canon_n(x['name_checked'])]
        f = {'source': 'FEC Schedule A', 'cms_name_as_listed': cms_name, 'api_name_as_listed': m['contributor_name'], 'api_entity_type': m['entity_type'],
             'recipient_committee_id': m['recipient_committee_id'], 'recipient_committee_name': m['recipient_committee_name'],
             'date': m['contribution_receipt_date'], 'amount_usd': m['contribution_receipt_amount'], 'fec_sub_id': m['sub_id'],
             'fec_image_number': m['image_number'], 'filing_pdf': m['pdf_url'], 'request': x['request']}
        name_recs.append(b.record('org_name_match', 'read 2026-12-18', assoc, 'cms_pecos_associate_id', cms_name, f, 'names',
                                  extra={'label': 'shared_detail_not_identity'}, layer='L2'))
for x in nm['regulations_gov']:
    for m in x['exact_matches']:
        cms_name, assoc = assoc_by_canon[canon_n(m['cms_name_equal'])]
        f = {'source': 'Regulations.gov comment', 'cms_name_as_listed': cms_name, 'api_name_as_listed': m['organization'],
             'comment_id': m['comment_id'], 'docket': m['docket'], 'date': m['posted_date'][:10], 'request': m['request']}
        rid = core.sha_s('org_name_match|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
        if rid not in b.rec_by_id:
            name_recs.append(b.record('org_name_match', 'read 2026-12-18', assoc, 'cms_pecos_associate_id', cms_name, f, 'names',
                                      extra={'label': 'shared_detail_not_identity'}, layer='L2'))
fec_rows = sum(len(x['exact_matches']) for x in nm['fec_schedule_a'])
fec_cmte = sum(len(x['exact_matches']) for x in nm['fec_committees'])
regs_rows = len({m['comment_id'] for x in nm['regulations_gov'] for m in x['exact_matches']})

# HCRIS hospital cost reports (mental-health side of the shared pharmacy lane): lines as filed, blanks kept blank
import zipfile as _zf, io as _io
hc_rpt, hc_val = {}, collections.defaultdict(dict)
with _zf.ZipFile(b.doc_paths['hcris']) as z:
    names = {n.split('_')[-1].split('.')[0]: n for n in z.namelist()}
    for row in csv.reader(_io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')):
        if row[2] in wa_all:
            hc_rpt[row[0]] = row
    for row in csv.reader(_io.TextIOWrapper(z.open(names['nmrc']), encoding='latin-1')):
        if row[0] in hc_rpt and row[1] == 'A000000' and row[2] in ('01500', '07300') and row[3] == '00700':
            hc_val[row[0]][row[2]] = row[4]
HC_STATUS = {'1': 'as submitted', '2': 'settled without audit', '3': 'settled with audit', '4': 'reopened', '5': 'amended'}
hc = {}
for rn, row in sorted(hc_rpt.items(), key=lambda x: (x[1][2], x[1][5])):
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         'Wkst A line 15 Pharmacy, col 7 net expenses for allocation': hc_val[rn].get('01500', ''),
         'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation': hc_val[rn].get('07300', '')}
    hc[rn] = (f, b.record('hcris_hosp_pharmacy_lines', 'HCRIS FY2024 (2552-10)', row[2], 'cms_ccn', wa_all[row[2]][0]['FAC_NAME'], f, 'hcris',
                         extra={'code_quote_ids': [C['hc15'], C['hc73'], C['hccol7']]}))
b.columns_kept['hcris_hosp_pharmacy_lines'] = 'report header fields and Worksheet A column 7 of lines 15 and 73 only; blank means no amount on that line, not zero'
hc_without = sorted(c for c in wa_all if c not in {v[0]['CCN'] for v in hc.values()})

# ── totals (report 01) ───────────────────────────────────────────────────
cnt = collections.Counter
wa_ctrl = cnt(v[0]['GNRL_CNTL_TYPE_CD'] for v in wa.values())
wa_term = {c: v for c, v in wa_all.items() if c not in wa}
ao = cnt(v[0]['ACRDTN_TYPE_CD'] for v in deemed.values())
term = cnt(v[0]['PGM_TRMNTN_CD'] for v in pos.values())
ipf_wa = [i for i, v in ipf.items() if v[0]['State'] == 'WA']
act_no_ipf = sorted(c for c in active if c not in ipf)
term_ipf = sorted(c for c in pos if c not in active and c in ipf)
prtf_act = {c: v for c, v in prtf.items() if v[0]['pgm_trmntn_cd'] == '00'}
rule_pos = 'POS hospital file, PRVDR_CTGRY_CD 01 and PRVDR_CTGRY_SBTYP_CD in 04, 24, 25'
b.total('T01', 'WA psychiatric hospital CCNs on the POS hospital file, all statuses', len(wa_all), 'hospitals (CCN)', rule_pos + '; STATE_CD WA', ['pos'])
b.total('T02', 'WA psychiatric hospitals active (termination code 00)', len(wa), 'hospitals (CCN)', 'T01 with PGM_TRMNTN_CD 00: ' + ', '.join(sorted(wa)), ['pos'])
b.total('T03', 'Beds listed (BED_CNT) at the active WA psychiatric hospitals', sum(int(v[0]['BED_CNT'] or 0) for v in wa.values()), 'beds', 'sum of BED_CNT over T02', ['pos'])
b.total('T04', 'WA active by ownership type code: private for-profit (04) / private not-for-profit (02) / state (06)', [wa_ctrl['04'], wa_ctrl['02'], wa_ctrl['06']], 'hospitals (CCN)', 'GNRL_CNTL_TYPE_CD over T02', ['pos', 'layout'])
b.total('T05', 'WA active deemed by an accrediting organization / of active (accreditation code ' + ', '.join(sorted({v[0]['ACRDTN_TYPE_CD'] for v in wa_deemed.values()})) + ' = ' + ', '.join(sorted({AO[v[0]['ACRDTN_TYPE_CD']] for v in wa_deemed.values()})) + ')',
        [len(wa_deemed), len(wa)], 'hospitals (CCN)', 'ACRDTN_TYPE_CD not 0 over T02', ['pos', 'layout'])
b.total('T06', 'WA psychiatric hospital CCNs terminated / of those code 05 involuntary health-safety / code 01 voluntary merger-closure',
        [len(wa_term), sum(1 for v in wa_term.values() if v[0]['PGM_TRMNTN_CD'] == '05'), sum(1 for v in wa_term.values() if v[0]['PGM_TRMNTN_CD'] == '01')], 'hospitals (CCN)', 'T01 with PGM_TRMNTN_CD not 00: ' + ', '.join(sorted(wa_term)), ['pos', 'layout'])
b.total('T07', 'National psychiatric hospital CCNs all statuses / active / jurisdictions with an active one', [len(pos), len(active), len({v[0]['STATE_CD'] for v in active.values()})], 'hospitals (CCN); jurisdictions', rule_pos, ['pos'])
b.total('T08', 'National active deemed / not deemed / deemed by The Joint Commission / DNV / CIHQ / ACHC', [len(deemed), len(active) - len(deemed), ao['1'], ao['3'], ao['9'], ao['7']], 'hospitals (CCN)', 'ACRDTN_TYPE_CD over active', ['pos', 'layout'])
b.total('T09', 'National psychiatric hospital CCNs with termination code 05 (involuntary, health/safety) / code 06 (involuntary, agreement)', [term['05'], term['06']], 'hospitals (CCN)', 'PGM_TRMNTN_CD over all statuses', ['pos', 'layout'])
b.total('T10', 'National active state-run (06) / of those deemed / active private for-profit (04)', [sum(1 for v in active.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '06'), sum(1 for v in deemed.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '06'), sum(1 for v in active.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '04')], 'hospitals (CCN)', 'GNRL_CNTL_TYPE_CD over active', ['pos', 'layout'])
b.total('T11', 'IPF quality file facility rows national / WA / WA rows that are psychiatric hospitals / WA rows that are general-hospital psychiatric units', [len(ipf), len(ipf_wa), sum(1 for i in ipf_wa if i in pos), sum(1 for i in ipf_wa if i not in pos)], 'facility rows (CCN)', 'Facility ID joined to the POS psychiatric hospital CCNs', ['ipf', 'pos'])
b.total('T12', 'Active psychiatric hospitals with an IPF quality row / without one / WA without one', [len(active) - len(act_no_ipf), len(act_no_ipf), sum(1 for c in act_no_ipf if c in wa)], 'hospitals (CCN)', 'active CCN found as Facility ID', ['ipf', 'pos'])
b.total('T13', 'Terminated psychiatric hospital CCNs that still have an IPF quality row (measure period ' + next(iter(ipf.values()))[0].get('Start Date', '?') + ' to ' + next(iter(ipf.values()))[0].get('End Date', '?') + '); termination dates ' + ', '.join(f"{c} {ymd(pos[c][0]['TRMNTN_EXPRTN_DT'])}" for c in term_ipf),
        [len(term_ipf)], 'hospitals (CCN)', 'CCN with PGM_TRMNTN_CD not 00 found as Facility ID', ['ipf', 'pos'])
wa_a, us_a = area['WA'][0], area['US'][0]
b.total('T14', 'Hours of physical restraint (HBIPS-2) and seclusion (HBIPS-3) per 1,000 patient hours as CMS published them: WA state HBIPS-2 / WA state HBIPS-3 / national HBIPS-2 / national HBIPS-3',
        [wa_a['S HBIPS-2 Overall Rate Per 1000'], wa_a['S HBIPS-3 Overall Rate Per 1000'], us_a['N HBIPS-2 Overall Rate Per 1000'], us_a['N HBIPS-3 Overall Rate Per 1000']],
        'hours per 1,000 patient hours (CMS published value)', 'published state and national rows, values copied, not recomputed', ['ipfs', 'ipfn'])
b.total('T15', 'Psychiatric Residential Treatment Facilities on the iQIES POS file: national rows / active / states with an active one / WA rows', [len(prtf), len(prtf_act), len({v[0]['state_cd'] for v in prtf_act.values()}), sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')], 'facilities (CCN); states', 'prvdr_type_id 4; active = pgm_trmntn_cd 00', ['iqies', 'dict'])
b.total('T16', 'Active psychiatric hospitals with a CMS enrollment row / of active / distinct organization owners (owner type O, roles 34, 35, 43) / of those named at hospitals in more than one state', [sum(1 for c in active if c in enr_by), len(active), len(org_ccns), sum(1 for s in org_states.values() if len(s) > 1)], 'hospitals (CCN); organizations', 'enrollment CCN; owner rows joined by ENROLLMENT ID; organization name as listed', ['enr', 'own'])
b.total('T17', 'WA active hospitals with organization owner rows / of active / distinct organizations / individual owner rows (names never carried)', [len({eid2ccn[r['ENROLLMENT ID']] for r in wa_org_ctrl}), len(wa), len({r['ORGANIZATION NAME - OWNER'] for r in wa_org_ctrl}), wa_ind_rows], 'hospitals (CCN); organizations; owner rows', 'roles 34, 35, 43 for organizations; individual rows counted only', ['enr', 'own'])
b.total('T18', 'Active psychiatric hospitals with any owner self-declared as a private-equity company / as a REIT', [len(pe_ccns), len(reit_ccns)], 'hospitals (CCN)', 'PRIVATE EQUITY COMPANY - OWNER = Y / REIT - OWNER = Y; a blank box proves nothing', ['own'])
b.total('T19', 'Psychiatric hospital enrollment NPIs checked against the OIG exclusion list / found there', [len(npis), len(leie_hits)], 'NPIs', 'exact NPI equality', ['enr', 'leie'])
b.total('T20', 'Exact organization-name matches: FEC Schedule A contributor rows / FEC committees naming the organization / Regulations.gov comments whose filer organization equals the name', [fec_rows, fec_cmte, regs_rows], 'records (shared_detail_not_identity)', 'punctuation-insensitive equality of organization names only', ['names'])
b.total('T21', 'Active deemed hospitals whose accreditation expiry date in the file is before 2026-10-01: national / WA', [len(stale), sum(1 for c in stale if c in wa)], 'hospitals (CCN)', 'ACRDTN_EXPRTN_DT before the file processing date; still counted as deemed', ['pos'])

# v2 totals (key v0.2)
wa_ipf_rows = [ipf[i][0] for i in sorted(ipf_wa)]
b.total('T22', 'WA IPF quality rows with a published value, per held measure: ' + ', '.join(m.replace(' %', '') for m in IPF_MEAS),
        [sum(1 for f in wa_ipf_rows if re.fullmatch(r'[0-9.]+', f.get(m, '') or '')) for m in IPF_MEAS], 'rows (of 18)', 'a numeric value in the measure column; blanks and footnoted rows not counted', ['ipf'])
wa_a0 = area['WA'][0]
b.total('T23', 'WA hours of physical restraint: CMS state file / sum of the 18 WA facility rows / 500064 Harborview',
        [wa_a0['S HBIPS-2 Overall Num'], f"{sum(float(f['HBIPS-2 Overall Num'] or 0) for f in wa_ipf_rows):.2f}", ipf['500064'][0]['HBIPS-2 Overall Num']],
        'hours', 'HBIPS-2 Overall Num as CMS published it; the state figure pools all 18 WA rows', ['ipfs', 'ipf'])
b.total('T24', 'WA hours of seclusion: CMS state file / sum of the 18 WA facility rows / 500064 Harborview / 504004 Eastern State',
        [wa_a0['S HBIPS-3 Overall Num'], f"{sum(float(f['HBIPS-3 Overall Num'] or 0) for f in wa_ipf_rows):.2f}", ipf['500064'][0]['HBIPS-3 Overall Num'], ipf['504004'][0]['HBIPS-3 Overall Num']],
        'hours', 'HBIPS-3 Overall Num as CMS published it; the state figure pools all 18 WA rows', ['ipfs', 'ipf'])
wa_stale = sorted(c for c in stale if c in wa)
b.total('T25', 'Active deemed WA psychiatric hospitals whose accreditation expiry field reads before 2026-10-01: ' + ', '.join(f"{c} {wa[c][0]['FAC_NAME']} (field reads {ymd(wa[c][0]['ACRDTN_EXPRTN_DT'])})" for c in wa_stale),
        len(wa_stale), 'hospitals (CCN)', 'ACRDTN_EXPRTN_DT before the file date; ACRDTN_TYPE_CD still names the accreditor, so it stays deemed', ['pos'])
b.total('T26', 'HCRIS FY2024 hospital cost reports (form 2552-10) for WA psychiatric hospital CCNs: reports / CCNs with a report; without one: ' + ', '.join(hc_without),
        [len(hc), len({v[0]['CCN'] for v in hc.values()})], 'reports / hospitals (CCN)', 'PRVDR_NUM in the RPT file equal to a WA psychiatric hospital CCN', ['hcris', 'pos'])
b.total('T27', 'Of those reports, ones with a value on Worksheet A column 7: line 15 Pharmacy / line 73 Drugs Charged to Patients',
        [sum(1 for v in hc.values() if v[0]['Wkst A line 15 Pharmacy, col 7 net expenses for allocation']), sum(1 for v in hc.values() if v[0]['Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'])],
        'reports', 'NMRC rows A000000, lines 01500 and 07300, column 00700; a hospital may carry drug costs on other lines', ['hcris', 'form2552', 'instr2552'])

# ── findings ─────────────────────────────────────────────────────────────
F = {}
F['deemed'] = b.finding(
    'export.mh.deemed_psych_hospital_survey_not_disclosable', '1.0.0', 'found', ['legislative_gap'], ['law', 'record'],
    f"All {len(wa_deemed)} of the {len(wa)} active WA psychiatric hospitals are deemed through an accrediting organization ({', '.join(sorted({AO[v[0]['ACRDTN_TYPE_CD']] for v in wa_deemed.values()}))}), "
    f"and federal law bars CMS from disclosing an accrediting organization's survey except where it relates to a CMS enforcement action; nationally {len(deemed)} of {len(active)} active psychiatric hospitals are deemed.",
    [b.law_qid('42 U.S.C. 1395bb(b)'), b.law_qid('42 CFR 488.7(b)')], [v[1] for v in wa_deemed.values()], len(wa_deemed), 'hospitals (CCN)',
    ["what the accrediting organization's surveys of these hospitals found: by law those reports are not public unless tied to a CMS enforcement action",
     'whether a state validation or complaint survey took place at each hospital, and what it found (CMS-2567 reports were not reachable from the build machine)',
     'the CMS contractor surveys of the special psychiatric medical record and staffing conditions (42 CFR 482.61, 482.62), which deeming does not cover'],
    extra={'guidance_quote_ids': [G['cmspage'], G['ai2005'], G['qso2519']], 'code_quote_ids': [C['acr'], C['acr2']], 'of': len(wa), 'national': {'count': len(deemed), 'of': len(active)}})
t2 = {c: v for c, v in wa_all.items() if v[0]['PGM_TRMNTN_CD'] == '05'}
def term_desc(c):
    f = pos[c][0]
    return f"{c} {f['FAC_NAME'].title()} ({CTRL[f['GNRL_CNTL_TYPE_CD']]}, terminated {f['TRMNTN_EXPRTN_DT'][:4]}-{f['TRMNTN_EXPRTN_DT'][4:6]}-{f['TRMNTN_EXPRTN_DT'][6:]}, {int(f['BED_CNT']):,} beds listed, {int(f['CRTFD_BED_CNT']):,} certified)"
F['term'] = b.finding(
    'export.mh.psych_hospital_terminated_health_safety', '1.0.0', 'found', ['documented_anomaly'], ['law', 'record'],
    f"{len(t2)} WA psychiatric hospital CCNs carry CMS termination code 05, involuntary termination for failure to meet health and safety requirements: "
    + '; '.join(term_desc(c) for c in sorted(t2)) + f". Neither has a row in the CMS psychiatric quality file. Nationally {term['05']} psychiatric hospital CCNs carry code 05.",
    [b.law_qid('42 CFR 489.53(a)'), b.law_qid('42 CFR 489.53(a)(3)')], [v[1] for v in t2.values()], len(t2), 'hospitals (CCN)',
    ['whether either hospital operates today, under what license, and under what state oversight (WA Department of Health records were not reachable)',
     'the survey findings that led to each termination (CMS-2567 reports were not reachable)',
     'whether the patients of either hospital are now served under another CCN'],
    extra={'code_quote_ids': [C['term'], C['term05'], C['ctrl']], 'ipf_row_absent': sorted(c for c in t2 if c not in ipf)})
F['noipf'] = b.finding(
    'export.mh.active_psych_no_ipf_quality_row', '1.0.0', 'candidate', ['documented_anomaly'], ['record'],
    f"{len(act_no_ipf)} active psychiatric hospitals nationally ({sum(1 for c in act_no_ipf if c in wa)} in WA) have no row in the CMS psychiatric quality file, so no published restraint or seclusion hours exist for them.",
    [], [active[c][1] for c in act_no_ipf], len(act_no_ipf), 'hospitals (CCN)',
    ['why each hospital has no row (a new hospital, not reporting, or withheld by CMS); the files do not say',
     '42 CFR 412.433 sets the duty to register and report, and a 2.0 percentage-point update reduction for an IPF paid under the IPF PPS that fails to; it does not say why any one hospital has no row'],
    extra={'states': dict(sorted(cnt(active[c][0]['STATE_CD'] for c in act_no_ipf).items()))})

# ── gaps ─────────────────────────────────────────────────────────────────
GP = {}
GP['doh'] = b.gap('source_not_reachable', 'WA state licensing and complaint records for psychiatric hospitals and youth residential settings',
                  'State licensing is the other half of oversight; doh.wa.gov and data.wa.gov refused the build machine',
                  [F['term'], 'whether 504003 and 504010 operate today and under what license'], 'WA Department of Health (Alexander in his browser, or a host added to the environment)')
GP['ao'] = b.gap('closed_by_law', 'Accrediting organization survey reports for the deemed hospitals',
                 'The surveys behind deemed status; 42 U.S.C. 1395bb(b) and 42 CFR 488.7(b) close them to the public except where tied to a CMS enforcement action',
                 [F['deemed']], 'a written request to CMS, only where an enforcement action exists')
GP['2567'] = b.gap('source_not_reachable', 'CMS-2567 statements of deficiencies for psychiatric hospitals (validation and complaint surveys)',
                   'QSO-25-19-ALL says CMS-2567s are releasable; qcor.cms.gov refused the build machine',
                   [F['deemed'], F['term']], 'QCOR (qcor.cms.gov) or a FOIA request to CMS')
GP['death'] = b.gap('not_published', 'Reports of deaths associated with restraint or seclusion (42 CFR 482.13(g))',
                    'Hospitals must report these deaths to CMS; no public CMS file held for this bundle carries them',
                    ['deaths per hospital associated with restraint or seclusion'], 'CMS (FOIA), or CMS-2567s where a survey followed')
GP['prtfocc'] = b.gap('not_published', 'PRTF serious occurrence reports (42 CFR 483.374(b))',
                      'They go to the State Medicaid agency and the State-designated Protection and Advocacy system, not to a public file',
                      ['deaths, serious injuries and suicide attempts at PRTFs'], 'State Medicaid agency and the P&A system of each state')
GP['prtfwa'] = b.gap('scope_limit', 'WA youth residential mental health settings that are not federal PRTFs',
                     f"The federal iQIES file lists {sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')} PRTF rows in WA, so WA youth settings sit under state law only and their records were not reachable",
                     ['the PRTF routing path for WA (domain brief MH-1 and MH-3)'], 'WA Department of Health / Health Care Authority')
GP['pa'] = b.gap('document_not_read', 'Directory of the Protection and Advocacy systems for each state',
                 'Needed to name the P&A recipient per state; www.acl.gov and ndrn.org refused the build machine and the acl.gov page read holds no list',
                 ['routing to the P&A system (42 U.S.C. 10805)'], 'Administration for Community Living / NDRN directory')
GP['stale'] = b.gap('upstream_field_stale', f'A current accreditation expiry date for {len(stale)} active deemed hospitals ({sum(1 for c in stale if c in wa)} in WA)',
                    'Their ACRDTN_EXPRTN_DT in the Q3 2026 file is before the file date; the type code still names the accreditor, so they stay counted as deemed',
                    [F['deemed']], 'CMS POS file maintenance / the accrediting organization', flag='upstream_field_stale:acrdtn_exprtn_dt')
GP['ipfqr'] = b.gap('reason_not_published', 'Why each active hospital without a quality row has none; the participation rule (42 CFR 412.433) is now read',
                    'The rule sets the duty to register and report and the payment reduction for not reporting; it does not say which hospitals were excluded, withdrew or were withheld', [F['noipf']], 'CMS (Hospital Quality Reporting participation lists are not public)')
GP['ident'] = b.gap('identifier_not_held', 'An official identifier linking FEC and Regulations.gov filers to CMS enrollments',
                    'Name matches are text only; without a shared identifier they are a shared detail, not identity, and never a finding',
                    ['any statement that a hospital owner made a donation or filed a comment'], 'none public; the filer would have to state its CMS enrollment')
GP['sma'] = b.gap('document_not_read', 'WA operator of the state psychiatric hospitals: RCW 71.24.035(1) and 71.24.025(6) name the Health Care Authority as state mental health authority; which agency operates Western and Eastern State is not yet quoted from law',
                  "The POS file codes both as state-run (06) without naming the agency; Alexander's deep dive names DSHS Behavioral Health Administration as operator",
                  ['naming the operator of the state psychiatric hospitals as a recipient'], 'RCW Title 72 (app.leg.wa.gov), not yet read')
# v2 gaps: pharmacy lane, mental-health side
GP['sdud'] = b.gap('source_not_reachable', 'Medicaid State Drug Utilization Data for WA (data.medicaid.gov not allowed from the build machine)',
                   'Statewide counts of outpatient and discharge prescriptions paid by WA Medicaid, by drug; state totals only, never per facility',
                   ['state-level Medicaid psychotropic drug totals'], 'data.medicaid.gov (host can be added to the environment)')
GP['pqac'] = b.gap('source_not_reachable', 'WA Pharmacy Quality Assurance Commission inspection records for hospital pharmacies',
                   'Inpatient drugs are paid inside the daily rate, so pharmacy inspections are the record of drug handling on the ward; doh.wa.gov refused the build machine',
                   ['pharmacy inspection findings at the WA psychiatric hospitals'], 'WA Department of Health (site or records request under RCW 42.56)')
GP['pmp'] = b.gap('source_not_reachable', 'WA Prescription Monitoring Program aggregate dispensing reports',
                  'Aggregate controlled-substance dispensing by area; individual records are closed; doh.wa.gov refused the build machine',
                  ['controlled-substance dispensing totals'], 'WA Department of Health (published reports or a records request)')
GP['stateprn'] = b.gap('not_published', 'State psychiatric hospital pharmacy and as-needed medication administration totals (records request only)',
                       'Western and Eastern State are state-run; their as-needed and emergency medication counts are not in any federal file',
                       ['drug use on the ward at the two state psychiatric hospitals'], 'DSHS, by a records request under RCW 42.56 (draft only; nothing sent without Alexander)')
GP['48225'] = b.gap('source_not_reachable', 'Hospital pharmaceutical-services citations under 42 CFR 482.25 and chemical-restraint citations under 482.13(e)',
                    'No public hospital citation file was reachable (qcor.cms.gov refused the build machine)', ['citations about drugs at the WA psychiatric hospitals'], 'CMS QCOR, or the CMS-2567 by FOIA')
GP['partd'] = b.gap('held_for_decision', 'Medicare Part D prescriber records (held: naming individual prescribers is Alexander\'s call)',
                    'Part D prescriber files name doctors and show outpatient and discharge prescriptions only, never ward orders; the lane holds until Alexander decides whether names appear',
                    ['any prescriber-level view'], 'data.cms.gov Part D Prescribers by Provider and Drug (decision card in the thread)')

# ── reports ──────────────────────────────────────────────────────────────
DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"
RI = lambda r: f"[R:{S(r)}]"
law_by = {x['cite']: x for x in b.law}
qtext = {q['quote_id']: q for q in b.quotes}


def r01():
    out = ['# 01. The record', '', '_Mental health facilities: WA with national counts beside it. CMS Provider of Services Q3 2026, CMS enrollment and owner files 2026-11-12, CMS psychiatric quality files 2026-10-19. Each count names its rule; values stand side by side and carry no comparison._', '']
    for t in b.totals:
        out.append(f"- {t['id']}. {t['what']}: {fmtv(t['value'])} {t['count_unit']}. Rule: {t['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t['doc_ids']))
    out += ['', '## WA psychiatric hospitals, every CCN on the file (held rows visible)', '',
            '| CCN | Name as listed | City | Ownership type | Beds listed | Accrediting organization | Status | Psychiatric quality row | Records |', '|---|---|---|---|---|---|---|---|---|']
    for c in sorted(wa_all):
        f, rid = wa_all[c]
        st = 'active' if c in wa else f"terminated {f['TRMNTN_EXPRTN_DT'][:4]}-{f['TRMNTN_EXPRTN_DT'][4:6]}-{f['TRMNTN_EXPRTN_DT'][6:]}, code {f['PGM_TRMNTN_CD']} ({TERM[f['PGM_TRMNTN_CD']]})"
        q = ('yes ' + RI(ipf[c][1])) if c in ipf else 'no row'
        out.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {CTRL.get(f['GNRL_CNTL_TYPE_CD'], f['GNRL_CNTL_TYPE_CD'])} | {int(f['BED_CNT'] or 0):,} | {AO.get(f['ACRDTN_TYPE_CD'], f['ACRDTN_TYPE_CD'])} | {st} | {q} | {RI(rid)} |")
    out += ['', '## WA rows in the CMS psychiatric quality file (hours per 1,000 patient hours as CMS published them)', '']
    for i in sorted(ipf_wa):
        f, rid = ipf[i]
        kind = 'psychiatric hospital' if i in pos else 'general-hospital psychiatric unit'
        out.append(f"- {i} {f['Facility Name']} ({kind}): physical restraint {f['HBIPS-2 Overall Rate Per 1000'] or 'blank'}, seclusion {f['HBIPS-3 Overall Rate Per 1000'] or 'blank'}"
                   + (f" (footnotes {f['HBIPS-2 Overall Footnote'] or '-'} / {f['HBIPS-3 Overall Footnote'] or '-'})" if (f['HBIPS-2 Overall Footnote'] or f['HBIPS-3 Overall Footnote']) else '') + f". {RI(rid)}")
    out.append(f"- WA state row: physical restraint {wa_a['S HBIPS-2 Overall Rate Per 1000']} ({wa_a['S HBIPS-2 Overall Num']} hours over {int(wa_a['S HBIPS-2 Overall Den']):,} patient hours); seclusion {wa_a['S HBIPS-3 Overall Rate Per 1000']} ({wa_a['S HBIPS-3 Overall Num']} over {int(wa_a['S HBIPS-3 Overall Den']):,}). {RI(area['WA'][1])}")
    out.append(f"- National row: physical restraint {us_a['N HBIPS-2 Overall Rate Per 1000']} ({us_a['N HBIPS-2 Overall Num']} hours over {int(us_a['N HBIPS-2 Overall Den']):,} patient hours); seclusion {us_a['N HBIPS-3 Overall Rate Per 1000']} ({us_a['N HBIPS-3 Overall Num']} over {int(us_a['N HBIPS-3 Overall Den']):,}). {RI(area['US'][1])}")
    out += ['', '## Psychiatric Residential Treatment Facilities (under 21)', '',
            f"- WA has {sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')} PRTF rows on the federal iQIES file; youth residential settings in WA are outside this federal list. {DI('iqies')} [G:{S(GP['prtfwa'])}]",
            f"- Provider type 4 means: \"{qtext[C['prtf']]['quote_text']}\". [Q:{S(C['prtf'])}]",
            '- Active PRTFs by state: ' + ', '.join(f'{s} {n}' for s, n in sorted(cnt(v[0]['state_cd'] for v in prtf_act.values()).items())) + f". {DI('iqies')}", '',
            '## WA ownership (organizations only; individual owners are counted, never named)', '']
    for c in sorted(wa):
        orgs = sorted({(b.rec_by_id[r]['fields']['ORGANIZATION NAME - OWNER'], b.rec_by_id[r]['fields']['ROLE TEXT - OWNER'], b.rec_by_id[r]['fields']['PERCENTAGE OWNERSHIP']) for r in wa_own.get(c, [])})
        if orgs:
            out.append(f"- {c} {wa[c][0]['FAC_NAME']}: " + '; '.join(f"{o} ({role}{', ' + pct + '%' if pct else ''})" for o, role, pct in orgs) + '. ' + ' '.join(RI(r) for r in wa_own[c][:3]) + (f' and {len(wa_own[c]) - 3} more rows' if len(wa_own[c]) > 3 else ''))
        else:
            out.append(f"- {c} {wa[c][0]['FAC_NAME']}: no organization owner rows in the CMS owner file. " + ' '.join(RI(r) for r in wa_enr.get(c, [])) + f" {DI('own')}")
    out += ['', '## WA owner organizations, in name order, with the national count of active psychiatric hospitals each is listed on (roles 34, 35, 43)', '']
    wa_org_names = sorted({b.rec_by_id[r]['fields']['ORGANIZATION NAME - OWNER'] for c in wa for r in wa_own.get(c, [])})
    for name in wa_org_names:
        out.append(f"- {name}: {len(org_ccns.get(name, []))} active psychiatric hospitals in {len(org_states.get(name, []))} states. {DI('own')}")
    out += ['', '## WA rows: the other measures CMS publishes in the same quality file (values as published; blank = no value or footnoted)', '',
            '| CCN | ' + ' | '.join(IPF_MEAS) + ' | Records |', '|---|' + '---|' * len(IPF_MEAS) + '---|']
    for i in sorted(ipf_wa):
        f, rid = ipf[i]
        out.append(f"| {i} | " + ' | '.join((f.get(m) or 'blank') for m in IPF_MEAS) + f" | {RI(rid)} |")
    out += ['', f"- Measure names as CMS describes them in the file: " + '; '.join(f"{m.split(' ')[0]}: \"{next(iter(ipf.values()))[0].get(k, '')}\"" for m, k in
            [('SMD', 'SMD Measure Description'), ('TR-1', 'TR-1 Measure Description'), ('FAPH', 'FAPH Measure Description'), ('MedCont', 'MedCont Measure Desc')] if next(iter(ipf.values()))[0].get(k)) + f". {DI('ipf')}",
            '', '## WA restraint and seclusion hours beside the state total (T23, T24)', '',
            f"- The CMS state figure pools all 18 WA rows: {wa_a0['S HBIPS-2 Overall Num']} hours of physical restraint, of which 500064 Harborview reported {ipf['500064'][0]['HBIPS-2 Overall Num']}; {wa_a0['S HBIPS-3 Overall Num']} hours of seclusion, of which Harborview reported {ipf['500064'][0]['HBIPS-3 Overall Num']} and 504004 Eastern State {ipf['504004'][0]['HBIPS-3 Overall Num']}. {RI(area['WA'][1])} {RI(ipf['500064'][1])} {RI(ipf['504004'][1])}",
            '', '## Hospital cost reports: pharmacy lines as filed (form 2552-10, Worksheet A column 7; mental-health side of the shared pharmacy lane)', '',
            f"- Line meanings from the CMS form and instructions: \"{qtext[C['hc15']]['quote_text']}\", \"{qtext[C['hc73']]['quote_text']}\", \"{qtext[C['hccol7']]['quote_text']}\" [Q:{S(C['hc15'])}] [Q:{S(C['hc73'])}] [Q:{S(C['hccol7'])}]",
            '- Amounts are what each hospital reported, unaudited unless the status says so. A blank line means no amount was entered on that line, not zero; a hospital can carry drug costs on other lines. No per-day or per-bed figure is computed.' + f" {DI('hcris')}", '',
            '| CCN | Name as listed | Fiscal year | Status | Line 15 Pharmacy | Line 73 Drugs Charged to Patients | Records |', '|---|---|---|---|---|---|---|']
    for rn, (f, rid) in sorted(hc.items(), key=lambda x: (x[1][0]['CCN'], x[1][0]['Fiscal year begin'][-4:] + x[1][0]['Fiscal year begin'][:5])):
        l15 = f['Wkst A line 15 Pharmacy, col 7 net expenses for allocation']; l73 = f['Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation']
        out.append(f"| {f['CCN']} | {wa_all[f['CCN']][0]['FAC_NAME']} | {f['Fiscal year begin']} to {f['Fiscal year end']} | {HC_STATUS.get(f['Report status code'], f['Report status code'])} | {('$' + format(int(float(l15)), ',')) if l15 else 'blank'} | {('$' + format(int(float(l73)), ',')) if l73 else 'blank'} | {RI(rid)} |")
    out.append(f"- WA psychiatric hospital CCNs with no FY2024 hospital cost report in the file: {', '.join(hc_without)}. {DI('hcris')}")
    return out


def r02():
    out = ['# 02. Findings', '', '_Each finding carries a status (found or candidate) and, beside it, a kind. Nothing here is a legal conclusion._', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        tok = f"[F:{S(f['finding_id'])}]"
        out += [f"## {f['definition_id']} (v{f['definition_version']})", '',
                f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. Count: {f['count']} {f['count_unit']}. {tok}",
                f"- {f['statement']} {tok}"]
        for q in f['law_quote_ids']:
            cite = [x['cite'] for x in b.law if x['quote_id'] == q][0]
            out.append(f"- Law, {cite}: \"{qtext[q]['quote_text']}\" [Q:{S(q)}] [L:{cite}]")
        for q in f.get('guidance_quote_ids', []):
            out.append(f"- CMS guidance ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        for q in f.get('code_quote_ids', []):
            out.append(f"- CMS code meaning ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        ents = sorted({b.rec_by_id[r]['entity_id'] for r in f['record_ids']})
        if len(ents) <= 12:
            for r in f['record_ids']:
                rr = b.rec_by_id[r]
                out.append(f"- Record: {rr['entity_id']} {rr['fields'].get('FAC_NAME', '')}, {rr['fields'].get('CITY_NAME', '')} {rr['fields'].get('STATE_CD', '')}. {RI(r)}")
        else:
            out.append(f"- Records: {len(ents)} CCNs, by state " + ', '.join(f'{k} {v}' for k, v in f.get('states', {}).items()) + f". {tok}")
        for ns in f['not_shown']:
            out.append(f"- Not shown: {ns}. {tok}")
        out.append(f"- How the label is given: kind = {f['label_rule']['kind']}; status = {f['label_rule']['status']}. {tok}")
        out.append('')
    return out


def r03():
    out = ['# 03. Gaps and conflicts', '', '## Gaps', '']
    for g in sorted(b.gaps, key=lambda x: x['gap_id']):
        bl = ', '.join(('finding ' + S(x)) if re.fullmatch('[0-9a-f]{64}', x) else x for x in g['blocks'])
        out.append(f"- {g['required_item']}. Why: {g['why_required']}. Blocks: {bl}. Where it usually comes from: {g['where_it_usually_comes_from']}."
                   + (f" Failure flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
    out += ['', '## Failure flags raised in this build', '']
    for fl in sorted(b.flags):
        gid = [g['gap_id'] for g in b.gaps if g['failure_flag'] == fl][0]
        out.append(f"- {fl} [G:{S(gid)}]")
    out += ['', '## Contradictions', '', '_No contradiction rows. A contradiction needs quotes from two different documents that conflict; none were recorded._', '',
            f"- The {len(term_ipf)} terminated psychiatric hospital CCNs that still have a quality row are not listed as contradictions: each terminated on or after "
            f"{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[:4]}-{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[4:6]}-{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[6:]}, inside or after the 2024 measure period. {DI('pos')} {DI('ipf')}"]
    return out


def r04():
    out = ['# 04. Findings packet', '', '## 1. Findings with law and record', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        lq = ' '.join(f"[Q:{S(q)}]" for q in f['law_quote_ids'])
        out.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']} {len(f['record_ids'])} records. [F:{S(f['finding_id'])}]" + (f' {lq}' if lq else ''))
    out += ['', '## 2. Organization-name matches (shared detail, not identity; never a finding)', '',
            f"- Names checked: {len(nm['fec_schedule_a'])} with FEC, {len(nm['regulations_gov'])} with Regulations.gov on the five psychiatric facility payment rule dockets. {DI('names')}"]
    for r in name_recs:
        rr = b.rec_by_id[r]; f = rr['fields']
        if f['source'] == 'FEC Schedule A':
            out.append(f"- FEC: \"{f['api_name_as_listed']}\" ({f['api_entity_type']}) to {f['recipient_committee_name']} ({f['recipient_committee_id']}), {f['date']}, ${f['amount_usd']:,.0f}; equals CMS owner name \"{f['cms_name_as_listed']}\" (associate ID {rr['entity_id']}). Label: {rr['label']}. {RI(r)}")
        else:
            out.append(f"- Regulations.gov: comment {f['comment_id']} on docket {f['docket']}, {f['date']}, filer \"{f['api_name_as_listed']}\"; equals CMS owner name \"{f['cms_name_as_listed']}\" (associate ID {rr['entity_id']}). Label: {rr['label']}. {RI(r)}")
    out.append(f"- Filer organizations found by the searches whose names equal no CMS owner or enrollment name, held and not joined: {len(nm['filer_names_found_not_equal_to_any_cms_name'])} comments ("
               + ', '.join(f'{k} {v}' for k, v in sorted(cnt(x['organization'] for x in nm['filer_names_found_not_equal_to_any_cms_name']).items())) + f"). {DI('names')} [G:{S(GP['ident'])}]")
    out += ['', '## 3. Law read for this domain', '']
    for x in sorted(b.law, key=lambda x: x['cite']):
        out.append(f"- {x['cite']}: \"{qtext[x['quote_id']]['quote_text']}\" ({x['read_on']}) [Q:{S(x['quote_id'])}] [L:{x['cite']}]")
    out += ['', '## 4. Gaps', '', f"- {len(b.gaps)} gaps and 0 contradictions are listed in report 03. [G:{S(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id'])}]", '',
            '## 5. Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        out.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    return out


reports = {'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(), 'report/04-findings-packet.md': r04()}
res = b.write(OUT, reports, {'supersedes': 'wa-mental-health-facilities-cms-2026q3-v1, seal d32179fffe3d97f96155e9056af06818849aa669bdd6396361b9dadd8e9da6cd', 'record_columns_note': 'No star rating, overall rating, readmission category or comparison column is carried: exports carry facts, not scores.',
                             'individuals_note': 'Owner rows for individuals are never carried; the blocked-name check runs outside the bundle.'})
print(json.dumps(res, indent=1))
