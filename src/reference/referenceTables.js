// Reference tables (engine atlas.reference_tables 1.1.0).
//
// A reference table is a file Atlas holds that describes facilities
// or prescribers but is not a stream of dated events, so it does not
// pass the foundation gate as a lane: inspection-report copies and
// their coverage, the inspectors' printed words, CMS quality measures,
// the CMS Special Focus list, cost-report related-party lines, and the
// shared pharmacy lane's tables. Each one joins by an official ID only
// (the CMS Certification Number for a facility, the NPI for a
// prescriber), never by name. A state-level table declares its state.
//
// Every table is pinned by the full sha256 of the file its lane
// filed. loadReferenceRows() refuses a file whose bytes differ, a
// file missing a declared column, and a file with two rows under one
// key, so a table can never change under a sealed result unnoticed.
// A corrected file is a new table version with a new pin; the old pin
// stays in this registry's history (git).
//
// Labels travel with the rows: OCR text is "OCR, not checkable";
// a CMS label or rating is a claim to be tested against the record,
// never a description of a home (Alexander's rule, 2026-12-18).
//
// 1.1.0 (2026-12-18): adds npi_field, the by_npi index and
// referencesForNpi(), so the pharmacy lane's prescriber tables join by
// NPI as facility tables join by CCN. A blank ID is no longer indexed
// (none of the 1.0.0 tables has one, so their receipts are unchanged
// apart from the engine version). Registers the pharmacy lane's 12
// published tables, on Alexander's go of 2026-12-18 19:49 UTC (step 5
// of the lane plan). Prescribers are named (decided 04:49 UTC);
// patients never appear in any table. Also registers the lane's
// hospital drug citations (step 7), a CCN table like the others, and
// its WA Medicaid drug rows (step 8), a WA state-level table: new
// tables, no engine change. The 53-state SDUD totals file is not
// registered: state-level tables here join by the constant WA. Step 6
// adds nursing-homes v2 (eight drug tags, PHARMACY_LANE_KEY_v0.2) as a
// new table beside v1's, which keeps its pin. The owner-to-prescriber
// ID bridge (OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1), moved to the lane on
// Alexander's card "Clean slice first" (2026-12-19 09:24 UTC), adds two
// tables: the national owner PAC ID to NPI bridge (NPI index) and the
// WA prescribers' owner-file roles (NPI and facility CCN index, every
// row labeled official_id_pac_npi). No engine change.
//
// 2026-12-20: loadReferenceTableFromStorage() reads a table's file from
// a Supabase Storage bucket by the same relative path, with the same
// checks, so the platform (not project files) can be the source.
// Alexander decided 2026-12-20 09:02 UTC: a new private bucket in Atlas's
// own Supabase (atlas-reference) holds the files at their project_file
// paths. The operator route /reference-api/storage-receipts reads every
// table back from it and reports fingerprints only, never rows.

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

export const REFERENCE_ENGINE = Object.freeze({ engine_id: 'atlas.reference_tables', engine_version: '1.1.0' });

const T = (table) => Object.freeze({ npi_field: null, ...table, columns: Object.freeze(table.columns), key_fields: Object.freeze(table.key_fields), required_values: Object.freeze(table.required_values ?? {}) });

const PHARMACY = 'pharmacy-lane'; // project files folder of the shared pharmacy lane

export const REFERENCE_TABLES = Object.freeze([
  T({
    table_id: 'cms_2567_coverage_wa',
    label: 'WA inspection-report copies held, one row per CMS survey event (1,710 events)',
    project_file: 'atlas-2567-wa-all/v1/wa-2567-coverage-all-1710.csv',
    sha256: 'c8949e28428cac9539891daf7edca7ef52918b8aa10c188651ffc0912d0f0f39',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['ccn', 'survey_date'],
    columns: ['ccn', 'survey_date', 'kinds', 'cms_rows', 'dshs_files', 'read_by', 'sha256', 'status', 'browser_copy', 'not_found_reason', 'covered_any'],
    labels: { read_by: 'text = text layer checked; ocr = OCR, not checkable' },
    limits: 'Copies come from the WA DSHS locator and the user\'s own medicare.gov downloads. A not-found row carries its reason. Reason counts in the README were corrected 2026-12-18 (CORRECTION-2026-12-18-reason-counts.md); the CSV is unchanged.',
  }),
  T({
    table_id: 'cms_2567_verbatim_wa',
    label: 'Inspectors\' printed words for the F600/F609 surveys (one row per CCN, survey date and tag)',
    project_file: 'atlas-2567-verbatim/wa-f600-f609-citations-verbatim.jsonl',
    sha256: '769215abbe2a3eb881f986352f97a41e350a72d1c81e92903577b04a9fe8f25b',
    format: 'jsonl',
    ccn_field: 'ccn',
    key_fields: ['ccn', 'survey_date', 'tag'],
    columns: ['ccn', 'survey_date', 'tag', 'cms_scope_severity', 'source', 'pdf_sha256', 'pages', 'text_from', 'deficiency_text', 'printed_scope_severity'],
    labels: { text_from: "'text layer' is checkable against the PDF; 'OCR' and 'mixed (text layer + OCR)' are OCR, not checkable" },
    limits: '285 of 300 CMS rows have text; the 15 without are Seattle Medical 505311, 2023-06-02 (no copy found).',
  }),
  T({
    table_id: 'cms_qm_mds_wa',
    label: 'CMS MDS quality measures, WA, four quarters 2025 Q3 to 2026 Q2 (Nov 2026 release)',
    project_file: 'atlas-care-outcomes-qm/v1/wa-qm-mds-2025Q3-2026Q2.csv',
    sha256: '338446a7b3951a90d778cd6386bda81cc75bc3cb8e00337c984506763f6ed3fd',
    format: 'csv',
    ccn_field: 'CMS Certification Number (CCN)',
    key_fields: ['CMS Certification Number (CCN)', 'Measure Code'],
    columns: ['CMS Certification Number (CCN)', 'Measure Code', 'Measure Description', 'Resident type', 'Four Quarter Average Score', 'Footnote for Four Quarter Average Score', 'Measure Period', 'Processing Date'],
    labels: { 'Four Quarter Average Score': 'the value CMS publishes for the measure ("score" is CMS\'s column name; Atlas reads it as a value, never a rating of the home)' },
    limits: 'Self-reported resident assessments (MDS) as CMS computes them.',
  }),
  T({
    table_id: 'cms_qm_claims_wa',
    label: 'CMS claims-based quality measures, WA, 2025-04-01 to 2026-03-31 (Nov 2026 release)',
    project_file: 'atlas-care-outcomes-qm/v1/wa-qm-claims-20250401-20260331.csv',
    sha256: 'f0211d8d8e81013e149491d9bd296342b11141ca0baa01a73b288bdfdf0be435',
    format: 'csv',
    ccn_field: 'CMS Certification Number (CCN)',
    key_fields: ['CMS Certification Number (CCN)', 'Measure Code'],
    columns: ['CMS Certification Number (CCN)', 'Measure Code', 'Measure Description', 'Resident type', 'Adjusted Score', 'Observed Score', 'Expected Score', 'Footnote for Score', 'Measure Period', 'Processing Date'],
    labels: { 'Adjusted Score': 'CMS model output (risk adjustment is CMS\'s); Observed Score is the plain rate' },
    limits: 'Medicare claims only.',
  }),
  T({
    table_id: 'cms_sff_nov2026',
    label: 'CMS Special Focus Facility list, November 2026, all four tables (national)',
    project_file: 'atlas-cms-sff/v1/sff-november-2026-all-tables.csv',
    sha256: '30a66cc7b9e17010bfc2c71c12482eba07abb4a0bc40863830b19dfa1121c9ba',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['table', 'ccn'],
    columns: ['table', 'ccn', 'name', 'city', 'state', 'zip', 'rest_as_printed', 'parse_note'],
    labels: { table: 'CMS\'s list placement, kept as the claim CMS makes; never a score' },
    limits: 'Parsed from the CMS PDF (sha256 581c28e5...); rest_as_printed keeps CMS\'s text for each line.',
  }),
  T({
    table_id: 'hcris_a81_part_a_wa',
    label: 'Cost report Worksheet A-8-1 Part A (costs from related organizations), WA SNFs, FY2024 file',
    project_file: 'atlas-hcris-related-party/v1/wa-a81-partA-costs.csv',
    sha256: 'f48b8d322b90d054c62d48e9eb844656573ae8ada68ec82e57779f24ef4c7524',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['rpt_rec_num', 'line'],
    columns: ['rpt_rec_num', 'ccn', 'fy_begin', 'fy_end', 'report_status', 'line', 'cost_center', 'expense_item', 'allowable_cost_from_related_org', 'amount_in_wkst_a', 'adjustment'],
    labels: {},
    limits: 'Records as filed; no finding. CMS HCRIS SNF10FY2024.ZIP (sha256 a9937de2...).',
  }),
  T({
    table_id: 'hcris_a81_part_b_wa',
    label: 'Cost report Worksheet A-8-1 Part B (related organizations and ownership shares), WA SNFs, FY2024 file',
    project_file: 'atlas-hcris-related-party/v1/wa-a81-partB-relationships.csv',
    sha256: '16f9656f2798dab79b628ceb0aa28f4d31a7092a03b5a5ba85f7859b5d7302f4',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['rpt_rec_num', 'line'],
    columns: ['rpt_rec_num', 'ccn', 'fy_begin', 'fy_end', 'line', 'symbol', 'pct_ownership_in_provider', 'related_org_name', 'related_org_name_status', 'pct_ownership_in_related_org', 'type_of_business'],
    labels: { related_org_name_status: "'kept' = reads as an organization; 'withheld: may name a person' = name not kept" },
    limits: 'Part B column 2 (who holds the interest) is never kept; it can name people.',
  }),
  T({
    table_id: 'hcris_a81_totals_wa',
    label: 'Cost report Worksheet A-8-1 Part A totals line (line 10), WA SNFs, FY2024 file',
    project_file: 'atlas-hcris-related-party/v1/wa-a81-totals.csv',
    sha256: '718193e3258c02e06fa4aa72fe99447072b34a74a9f1915e2faa811e7618982d',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['rpt_rec_num', 'line'],
    columns: ['rpt_rec_num', 'ccn', 'fy_begin', 'fy_end', 'line', 'allowable_cost_from_related_org', 'amount_in_wkst_a', 'adjustment'],
    labels: {},
    limits: 'The README median was corrected 2026-12-17 (CORRECTION-2026-12-17-median.md: 2 blanks had been counted as zero); the CSV is unchanged.',
  }),
  T({
    table_id: 'money_name_match_fec_wa_stack',
    label: 'FEC receipts matched to WA ownership-stack organization names (523 names queried), with the CMS side of each match',
    project_file: 'atlas-money-influence/v2/wa-stack-org-fec-matches.csv',
    sha256: 'ff1c4938514a2815a0fd0792b6f1399f62e3b17d04fd2d7a297fb8dce6e38152',
    format: 'csv',
    ccn_field: 'wa_ccns',
    ccn_list_separator: ';',
    key_fields: ['source', 'record_id'],
    columns: ['source', 'record_id', 'record_url', 'name_as_source_lists', 'name_as_cms_lists', 'cms_kind', 'match_basis', 'cms_nodes', 'wa_ccns', 'event_date', 'fec_line', 'amount', 'recipient', 'label'],
    required_values: { label: 'shared_detail_not_identity' },
    labels: { label: 'every row is a name match: shared detail, not identity; never a finding until an official ID ties them' },
    limits: 'Organization names only (individual contributors are never kept). Bank rows are interest, not giving (CORRECTION-2026-12-17-bank-rows.md); Line 17 rows are receipts into PAC non-contribution accounts.',
  }),
  T({
    table_id: 'money_name_match_pdc_wa_stack',
    label: 'WA PDC contributions and lobbying, plus FEC variant-name rows, matched to WA ownership-stack names (exact and CMS-listed variants)',
    project_file: 'atlas-money-influence/v3/wa-stack-org-pdc-and-variant-matches.csv',
    sha256: 'fc7b37198a15ada170e41efbfcb3a4e8ba6a164943a4053a58eafdc8675b876c',
    format: 'csv',
    ccn_field: 'wa_ccns',
    ccn_list_separator: ';',
    key_fields: ['source', 'dataset', 'record_id'],
    columns: ['source', 'dataset', 'record_id', 'record_url', 'name_as_source_lists', 'name_as_cms_lists', 'variant_of', 'match_basis', 'cms_nodes', 'wa_ccns', 'year', 'event_date', 'amount', 'recipient', 'label'],
    required_values: { label: 'shared_detail_not_identity' },
    labels: { label: 'every row is a name match: shared detail, not identity', dataset: 'lobby_* rows are annual totals with no event date, so they stay here and are not a dated lane' },
    limits: 'Exact names and CMS-listed DBA variants only; no fuzzy matching.',
  }),
  T({
    table_id: 'oig_leie_exact_name_matches',
    label: 'OIG exclusion list (LEIE) business names that exactly equal a CMS nursing-home owner or enrolled organization name, national',
    project_file: 'atlas-oig-leie/v1/leie-exact-name-matches-national.csv',
    sha256: 'fcd0ad2c025c15dab9f5434e44f32d342d72a2b994974d0b12231d834950f775',
    format: 'csv',
    ccn_field: 'cms_ccn',
    key_fields: ['cms_enrollment_id', 'cms_ccn', 'leie_busname', 'leie_excldate', 'cms_role', 'cms_field', 'leie_city'],
    columns: ['match_basis', 'label', 'cms_field', 'cms_enrollment_id', 'cms_role', 'cms_ccn', 'cms_state', 'leie_busname', 'leie_npi', 'leie_city', 'leie_state', 'leie_excltype', 'leie_excldate', 'leie_reindate'],
    required_values: { label: 'shared_detail_not_identity' },
    labels: { label: 'name equality only: shared detail, not identity. No NPI matched (0 NPI matches nationally), so no row ties an excluded party to a home by an official ID' },
    limits: 'LEIE file sha256 af5addad..., 84,316 rows; the raw file is not kept because it names individuals. Business names only. WA: 0 matches.',
  }),
  T({
    table_id: 'acl_nors_wa_context_by_ffy',
    label: 'ACL NORS Washington ombudsman complaint totals beside CMS WA F600/F609 citation counts, by federal fiscal year (state context only)',
    project_file: 'atlas-ombudsman-nors/context-table-v2/wa-nors-beside-cms-f600-f609-by-ffy.csv',
    sha256: 'f853a84847a0141fb8301170eb0db615579ea6c5589e36eaec7d9ca79729495e',
    format: 'csv',
    ccn_field: null,
    join_field: 'state',
    join_constant: 'WA',
    key_fields: ['federal_fiscal_year'],
    columns: ['federal_fiscal_year', 'nors_wa_nf_total_complaints', 'nors_wa_nf_abuse_gross_neglect_exploitation_complaints', 'nors_wa_nf_complaints_referred_to_licensing_certification_agency', 'cms_wa_f600_citations', 'cms_wa_f609_citations', 'cms_year_coverage', 'nors_coverage'],
    required_values: {},
    labels: { federal_fiscal_year: 'two counts side by side; no rate, ratio or benchmark is computed (the two sources count different things)' },
    limits: 'State totals only: federal law (45 CFR 1324.11(e)(3)) keeps ombudsman records by facility confidential. v2 corrects v1 by adding FFY2027.',
  }),
  // Shared pharmacy lane (owner: the thread "Build independent pharmaceutical lane"). Each file sits in the
  // release where it first appeared; later releases carry the same bytes (pharmacy-lane/README.md).
  T({
    table_id: 'pharmacy_nh_drug_citations_wa',
    label: 'WA nursing-home citations for F605/F756/F757/F758 (CMS Nov 2026 release), with the inspectors\' printed words where held',
    project_file: `${PHARMACY}/wa-2026-12-v1/nursing-homes/wa-f605-f756-f757-f758-citations-verbatim.jsonl`,
    sha256: '6a236e899ce4805881f07a634e78460519606e074e44d472eee768349024261d',
    format: 'jsonl',
    ccn_field: 'ccn',
    key_fields: ['ccn', 'survey_date', 'tag'],
    columns: ['ccn', 'survey_date', 'tag', 'cms_tag', 'cms_scope_severity', 'status', 'source', 'pdf_path', 'pdf_sha256', 'pages', 'scanned_pages_not_read', 'printed_scope_severity', 'printed_grade_matches_cms', 'segments', 'deficiency_text', 'extractor', 'printed_grade_source'],
    labels: { status: "'text layer' is checkable against the PDF; 'mixed (text layer + OCR)' is OCR, not checkable; 'held: ...' rows have no words yet and give the reason" },
    limits: 'PHARMACY_LANE_KEY_v0.1, 9/9. 368 citations at 159 of 193 homes; words for 233, 135 held with reasons. Residents appear only by the report\'s own labels. Tag meanings are CMS\'s Deficiency Description.',
  }),
  T({
    table_id: 'pharmacy_nh_drug_citations_8tags_wa',
    label: 'WA nursing-home citations for F605/F755/F756/F757/F758/F759/F760/F761 (CMS Nov 2026 release), with the inspectors\' printed words where held (nursing-homes v2)',
    project_file: `${PHARMACY}/wa-2026-12-v2/nursing-homes/wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl`,
    sha256: '4a61e81cc94f72badaaf30f075d5bbf77c519b72afaa26ed4266735ea8c71213',
    format: 'jsonl',
    ccn_field: 'ccn',
    key_fields: ['ccn', 'survey_date', 'tag'],
    columns: ['ccn', 'survey_date', 'tag', 'cms_tag', 'cms_scope_severity', 'status'],
    labels: {
      status: "'text layer' is checkable against the PDF; 'mixed (text layer + OCR)' and 'OCR (scanned pages)' are OCR, not checkable; 'held: ...' rows have no words and give the reason",
      scanned_page_binding: 'on new rows: how each scanned page was tied to the survey (header, continuation, start page, tag set)',
      begins_mid_citation: 'true when the words start partway into the citation (first page missing)',
    },
    limits: 'PHARMACY_LANE_KEY_v0.2, 18/18, replay identical. 937 citations at 184 of 193 homes; words for 804 (318 text layer, 281 mixed, 205 OCR), 133 held with reasons (128 no copy). v1\'s 286 finished rows carried byte for byte. 35 rows with words lack their first page (14 new, 21 v1). OCR can misread or miss a line. Residents appear only by the report\'s own labels. Tag meanings are CMS\'s Deficiency Description.',
  }),
  T({
    table_id: 'pharmacy_snf_hcris_drug_lines_wa',
    label: 'Cost report Worksheet A column 7, lines 11 (pharmacy) and 49 (drugs charged to patients), WA SNFs, FY2024 file',
    project_file: `${PHARMACY}/wa-2026-12-v1/nursing-homes/wa-snf-hcris-fy2024-pharmacy-lines.csv`,
    sha256: 'a8c7c030a212be0fdac03e41cad66c77caf57e502ef4ebceb9fb14b44bd6c4ec',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['report_record_number'],
    columns: ['ccn', 'provider_name', 'report_record_number', 'fy_begin', 'fy_end', 'report_status_code', 'wkst_A_line11_pharmacy_col7', 'wkst_A_line49_drugs_charged_to_patients_col7'],
    labels: {},
    limits: 'Records as filed; a blank line stays blank. 194 reports for 185 homes (some homes filed twice). CMS HCRIS SNF10FY2024.ZIP (sha256 a9937de2...).',
  }),
  T({
    table_id: 'pharmacy_prescribers_partd_wa_2024',
    label: 'WA Part D prescribers, data year 2024 (CMS Part D Prescribers by Provider), named, with CMS\'s own counts',
    project_file: `${PHARMACY}/wa-2026-12-v1/prescribers/wa-prescribers-partd-2024.csv`,
    sha256: '68070431e0c886b3518970802508106869864ab512b2db1154767559d5ab86ca',
    format: 'csv',
    ccn_field: null,
    npi_field: 'Prscrbr_NPI',
    key_fields: ['Prscrbr_NPI'],
    columns: ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'Prscrbr_Zip5', 'Tot_Clms', 'Tot_Benes', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes', 'Opioid_LA_Tot_Clms', 'Antpsyct_GE65_Sprsn_Flag', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Bene_Suprsn_Flag', 'Antpsyct_GE65_Tot_Benes'],
    labels: { Tot_Benes: 'a blank count is CMS suppression (1 to 10), never zero' },
    limits: 'PRESCRIBER_LANE_KEY_v0.1, 7/7. 33,339 WA individuals. Part D covers outpatient and discharge prescriptions under Medicare drug plans only. Same bytes carried in v2 and v3.',
  }),
  T({
    table_id: 'pharmacy_prescriber_facility_links_wa',
    label: 'WA prescribers linked to WA psychiatric hospitals and nursing homes by official ID (reassignment Group PAC ID = facility enrollment ASSOCIATE ID)',
    project_file: `${PHARMACY}/wa-2026-12-v1/prescribers/wa-prescriber-facility-links.csv`,
    sha256: '58ce1d32a1f2b563777b927f2b40b80b18582084d6279a53ccf2ff6a63dc385f',
    format: 'csv',
    ccn_field: 'facility_ccn',
    npi_field: 'prescriber_npi',
    key_fields: ['prescriber_npi', 'group_enrollment_id', 'facility_ccn'],
    columns: ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'group_pac_id', 'group_enrollment_id', 'group_legal_business_name', 'facility_ccn', 'facility_name_as_listed', 'facility_kind', 'cms_record_type', 'link'],
    labels: { link: 'CMS record type as the CMS dictionary defines it (Reassignment = benefits reassigned; Physician Assistant = employment); a link never shows where the prescriber works or which patients they treat' },
    limits: '962 links; only 4 of 193 homes link at all, so no link proves nothing. Reassignment file 2026-12-01 release. Same bytes carried in v2 and v3.',
  }),
  T({
    table_id: 'pharmacy_prescriber_address_links_wa',
    label: 'WA prescribers whose NPPES address key equals a WA psychiatric hospital or nursing home address (shared detail)',
    project_file: `${PHARMACY}/wa-2026-12-v2/prescribers/wa-prescriber-address-links.csv`,
    sha256: '2187d97e0e4708c7c3198b7a034f3600d00c792e182b1eceed564c772dd1b8f1',
    format: 'csv',
    ccn_field: 'facility_ccn',
    npi_field: 'prescriber_npi',
    key_fields: ['prescriber_npi', 'facility_ccn'],
    columns: ['prescriber_npi', 'name_in_nppes', 'credential_in_nppes', 'taxonomies_matched', 'facility_ccn', 'facility_name_as_listed', 'facility_kind', 'facility_street_as_listed', 'facility_city_as_listed', 'nppes_location_kind', 'nppes_location_line_1', 'nppes_location_city', 'address_key', 'link_basis', 'link'],
    required_values: { link_basis: 'shared_detail' },
    labels: { link_basis: 'every row is an address match: shared detail, not identity; never a finding until an official ID ties them' },
    limits: 'PRESCRIBER_LANE_KEY_v0.2, 15/15. 585 rows (557 at 30 of 36 roster hospitals, 28 at 11 of 193 homes). NPPES December 2026. Same bytes carried in v3.',
  }),
  T({
    table_id: 'pharmacy_prescriber_flagged_drugs_wa_2024',
    label: 'CMS-flagged antipsychotic and opioid Part D by-drug rows (2024) for the WA prescribers linked to a facility',
    project_file: `${PHARMACY}/wa-2026-12-v2/prescribers/wa-linked-prescribers-flagged-drugs-2024.csv`,
    sha256: '377c11005ebc4fddab5d92a68cd9093fa1318cb958a0204351122ef9a5a78958',
    format: 'csv',
    ccn_field: 'facility_ccns_by_official_id',
    ccn_list_separator: '|',
    npi_field: 'Prscrbr_NPI',
    key_fields: ['Prscrbr_NPI', 'Brnd_Name', 'Gnrc_Name'],
    columns: ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_City', 'Prscrbr_Type', 'Brnd_Name', 'Gnrc_Name', 'Tot_Clms', 'Tot_30day_Fills', 'Tot_Day_Suply', 'Tot_Drug_Cst', 'Tot_Benes', 'GE65_Sprsn_Flag', 'GE65_Tot_Clms', 'GE65_Tot_30day_Fills', 'GE65_Tot_Drug_Cst', 'GE65_Tot_Day_Suply', 'GE65_Bene_Sprsn_Flag', 'GE65_Tot_Benes', 'cms_drug_flag', 'link_basis', 'facility_ccns_by_official_id', 'facility_ccns_by_shared_address'],
    labels: { cms_drug_flag: 'CMS\'s own drug flag (antipsychotic or opioid) from its Part D drug lists', facility_ccns_by_official_id: 'indexed by CCN; facility_ccns_by_shared_address is shared detail and is not indexed' },
    limits: '1,875 rows for 1,403 linked prescribers. CMS publishes a by-drug row only with 11 or more claims, so a missing row does not mean never prescribed. Same bytes carried in v3.',
  }),
  T({
    table_id: 'pharmacy_prescriber_rates_wa_2024',
    label: 'Each WA prescriber\'s CMS opioid rate, opioid claims per opioid patient and antipsychotic (65+) claims per patient, beside the WA median for the same CMS specialty',
    project_file: `${PHARMACY}/wa-2026-12-v3/prescribers/wa-prescriber-rates-2024.csv`,
    sha256: 'dbe9a063ea544b95a024c291edd51dd6cc2a6fd5b371a8b911d71ba6bf1a0d31',
    format: 'csv',
    ccn_field: null,
    npi_field: 'Prscrbr_NPI',
    key_fields: ['Prscrbr_NPI'],
    columns: ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'opioid_prescribing_rate_cms', 'wa_specialty_median_opioid_prescribing_rate_cms', 'wa_specialty_prescribers_with_a_value_opioid_prescribing_rate_cms', 'opioid_claims_per_opioid_patient', 'wa_specialty_median_opioid_claims_per_opioid_patient', 'wa_specialty_prescribers_with_a_value_opioid_claims_per_opioid_patient', 'antipsychotic_ge65_claims_per_patient', 'wa_specialty_median_antipsychotic_ge65_claims_per_patient', 'wa_specialty_prescribers_with_a_value_antipsychotic_ge65_claims_per_patient'],
    labels: { wa_specialty_median_opioid_prescribing_rate_cms: 'two numbers side by side; no rank, difference or ratio is computed, and a value above the median is not a finding' },
    limits: 'PRESCRIBER_LANE_KEY_v0.3, 9/9. No median for a specialty with fewer than 11 values. A CMS blank stays blank.',
  }),
  T({
    table_id: 'pharmacy_specialty_medians_wa_2024',
    label: 'WA medians by CMS specialty for the three prescriber rate measures, data year 2024 (state context only)',
    project_file: `${PHARMACY}/wa-2026-12-v3/prescribers/wa-specialty-medians-2024.csv`,
    sha256: '62a801a6f1cc70433ae38fafc0d3dda16857548238513646a70f3ce379f53f8b',
    format: 'csv',
    ccn_field: null,
    join_field: 'state',
    join_constant: 'WA',
    key_fields: ['Prscrbr_Type', 'measure'],
    columns: ['Prscrbr_Type', 'measure', 'prescribers_with_a_value', 'wa_specialty_median'],
    labels: { wa_specialty_median: 'blank when fewer than 11 prescribers have a value' },
    limits: 'PRESCRIBER_LANE_KEY_v0.3. 209 rows.',
  }),
  T({
    table_id: 'pharmacy_prescriber_industry_payments_wa_2024',
    label: 'Each WA prescriber\'s CMS Open Payments records for 2024 (general, research, ownership), beside their Part D rates',
    project_file: `${PHARMACY}/wa-2026-12-v1/industry-payments/wa-prescriber-industry-payments-2024.csv`,
    sha256: 'f42280c40b2634f47c99d9ef2fccd00f059123e2299f5824c4aab462f0540918',
    format: 'csv',
    ccn_field: null,
    npi_field: 'Prscrbr_NPI',
    key_fields: ['Prscrbr_NPI'],
    columns: ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'general_payment_records', 'general_payment_total_usd', 'general_paying_companies', 'general_records_naming_a_drug_or_biological', 'research_records_as_recipient', 'research_total_usd_as_recipient', 'research_records_named_as_investigator', 'ownership_records', 'ownership_total_invested_usd', 'ownership_value_of_interest_usd', 'opioid_prescribing_rate_cms', 'wa_specialty_median_opioid_prescribing_rate_cms', 'wa_specialty_prescribers_with_a_value_opioid_prescribing_rate_cms', 'opioid_claims_per_opioid_patient', 'wa_specialty_median_opioid_claims_per_opioid_patient', 'wa_specialty_prescribers_with_a_value_opioid_claims_per_opioid_patient', 'antipsychotic_ge65_claims_per_patient', 'wa_specialty_median_antipsychotic_ge65_claims_per_patient', 'wa_specialty_prescribers_with_a_value_antipsychotic_ge65_claims_per_patient'],
    labels: { general_payment_total_usd: 'blank when there is no published record: some payments are excluded from reporting (42 CFR 403.904(i)), so no record is not proof of no money', general_payment_records: 'CMS: a financial tie does not necessarily indicate an improper relationship' },
    limits: 'PRESCRIBER_PAYMENTS_KEY_v0.1, 15/15. Joined by NPI only. Open Payments program year 2024, publication of 2026-06-30.',
  }),
  T({
    table_id: 'pharmacy_prescriber_general_payments_wa_2024',
    label: 'CMS Open Payments 2024 general payment records for WA Part D prescribers (one row per record)',
    project_file: `${PHARMACY}/wa-2026-12-v1/industry-payments/wa-prescriber-general-payments-2024.csv`,
    sha256: 'bb65b6c720d7dd85178a015f6a268bf5e212b78d8c0714bed4f2d54d3c47c0ec',
    format: 'csv',
    ccn_field: null,
    npi_field: 'Covered_Recipient_NPI',
    key_fields: ['Record_ID'],
    columns: ['Covered_Recipient_NPI', 'Record_ID', 'Change_Type', 'Covered_Recipient_Type', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name', 'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name', 'Total_Amount_of_Payment_USDollars', 'Date_of_Payment', 'Number_of_Payments_Included_in_Total_Amount', 'Form_of_Payment_or_Transfer_of_Value', 'Nature_of_Payment_or_Transfer_of_Value', 'City_of_Travel', 'State_of_Travel', 'Country_of_Travel', 'Physician_Ownership_Indicator', 'Third_Party_Payment_Recipient_Indicator', 'Name_of_Third_Party_Entity_Receiving_Payment_or_Transfer_of_Value', 'Charity_Indicator', 'Third_Party_Equals_Covered_Recipient_Indicator', 'Dispute_Status_for_Publication', 'Related_Product_Indicator', 'Covered_or_Noncovered_Indicator_1', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_1', 'Product_Category_or_Therapeutic_Area_1', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_1', 'Associated_Drug_or_Biological_NDC_1', 'Associated_Device_or_Medical_Supply_PDI_1', 'Covered_or_Noncovered_Indicator_2', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_2', 'Product_Category_or_Therapeutic_Area_2', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_2', 'Associated_Drug_or_Biological_NDC_2', 'Associated_Device_or_Medical_Supply_PDI_2', 'Covered_or_Noncovered_Indicator_3', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_3', 'Product_Category_or_Therapeutic_Area_3', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_3', 'Associated_Drug_or_Biological_NDC_3', 'Associated_Device_or_Medical_Supply_PDI_3', 'Covered_or_Noncovered_Indicator_4', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_4', 'Product_Category_or_Therapeutic_Area_4', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_4', 'Associated_Drug_or_Biological_NDC_4', 'Associated_Device_or_Medical_Supply_PDI_4', 'Covered_or_Noncovered_Indicator_5', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_5', 'Product_Category_or_Therapeutic_Area_5', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_5', 'Associated_Drug_or_Biological_NDC_5', 'Associated_Device_or_Medical_Supply_PDI_5', 'Program_Year', 'Payment_Publication_Date'],
    labels: { Nature_of_Payment_or_Transfer_of_Value: 'CMS\'s own category, as printed' },
    limits: '132,078 records for 11,358 prescribers. CMS columns as printed; no recipient address or Contextual_Information.',
  }),
  T({
    table_id: 'pharmacy_prescriber_research_payments_wa_2024',
    label: 'CMS Open Payments 2024 research records naming a WA Part D prescriber as recipient or principal investigator (one row per record and role)',
    project_file: `${PHARMACY}/wa-2026-12-v1/industry-payments/wa-prescriber-research-payments-2024.csv`,
    sha256: '3a3bed9c319005832a8c6467b374b9897f58036276c64f8479cab62f2c1e2943',
    format: 'csv',
    ccn_field: 'Teaching_Hospital_CCN',
    npi_field: 'Prscrbr_NPI',
    key_fields: ['Prscrbr_NPI', 'Record_ID', 'role'],
    columns: ['Prscrbr_NPI', 'role', 'Record_ID', 'Change_Type', 'Covered_Recipient_Type', 'Covered_Recipient_NPI', 'Noncovered_Recipient_Entity_Name', 'Teaching_Hospital_CCN', 'Teaching_Hospital_Name', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name', 'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name', 'Total_Amount_of_Payment_USDollars', 'Date_of_Payment', 'Form_of_Payment_or_Transfer_of_Value', 'Expenditure_Category1', 'Expenditure_Category2', 'Expenditure_Category3', 'Expenditure_Category4', 'Expenditure_Category5', 'Expenditure_Category6', 'Preclinical_Research_Indicator', 'Name_of_Study', 'ClinicalTrials_Gov_Identifier', 'Research_Information_Link', 'Dispute_Status_for_Publication', 'Related_Product_Indicator', 'Covered_or_Noncovered_Indicator_1', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_1', 'Product_Category_or_Therapeutic_Area_1', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_1', 'Associated_Drug_or_Biological_NDC_1', 'Associated_Device_or_Medical_Supply_PDI_1', 'Covered_or_Noncovered_Indicator_2', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_2', 'Product_Category_or_Therapeutic_Area_2', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_2', 'Associated_Drug_or_Biological_NDC_2', 'Associated_Device_or_Medical_Supply_PDI_2', 'Covered_or_Noncovered_Indicator_3', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_3', 'Product_Category_or_Therapeutic_Area_3', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_3', 'Associated_Drug_or_Biological_NDC_3', 'Associated_Device_or_Medical_Supply_PDI_3', 'Covered_or_Noncovered_Indicator_4', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_4', 'Product_Category_or_Therapeutic_Area_4', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_4', 'Associated_Drug_or_Biological_NDC_4', 'Associated_Device_or_Medical_Supply_PDI_4', 'Covered_or_Noncovered_Indicator_5', 'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_5', 'Product_Category_or_Therapeutic_Area_5', 'Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_5', 'Associated_Drug_or_Biological_NDC_5', 'Associated_Device_or_Medical_Supply_PDI_5', 'Program_Year', 'Payment_Publication_Date'],
    labels: { role: 'principal_investigator_N: the money went to the record\'s recipient (often an institution), not to the prescriber', Teaching_Hospital_CCN: 'the teaching hospital that received the payment, indexed by CCN' },
    limits: '11,261 rows. Context_of_Research not carried.',
  }),
  T({
    table_id: 'pharmacy_prescriber_ownership_interests_wa_2024',
    label: 'CMS Open Payments 2024 ownership and investment interests held by WA Part D prescribers (or an immediate family member) in drug and device companies',
    project_file: `${PHARMACY}/wa-2026-12-v1/industry-payments/wa-prescriber-ownership-interests-2024.csv`,
    sha256: 'f7c53de8110aa4a4b0608cb77d90350c05b45fe96c175d7cf3fc2040e10c0fc4',
    format: 'csv',
    ccn_field: null,
    npi_field: 'Physician_NPI',
    key_fields: ['Record_ID'],
    columns: ['Physician_NPI', 'Record_ID', 'Change_Type', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID', 'Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name', 'Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name', 'Total_Amount_Invested_USDollars', 'Value_of_Interest', 'Terms_of_Interest', 'Interest_Held_by_Physician_or_an_Immediate_Family_Member', 'Dispute_Status_for_Publication', 'Program_Year', 'Payment_Publication_Date'],
    labels: { Interest_Held_by_Physician_or_an_Immediate_Family_Member: 'as CMS prints it; the family member is never named' },
    limits: '73 records for 70 prescribers.',
  }),
  T({
    table_id: 'pharmacy_hospital_drug_citations_wa',
    label: 'WA hospital CMS-2567 citations under the drug provisions (42 CFR 482.23(c), 482.25, 485.618(b)(1), 485.635(a)(3)(iv), (a)(3)(v), (d)(3)), QCOR file 2010 to 2026, with the statement text',
    project_file: `${PHARMACY}/wa-2026-12-v1/hospitals/wa-hospital-drug-citations.csv`,
    sha256: 'c49828bd0c3b66327e4f3e26725cad4f3d33ac127308cf7e14beb75b894196d4',
    format: 'csv',
    ccn_field: 'ccn',
    key_fields: ['ccn', 'survey_event_id', 'deficiency_tag'],
    columns: ['ccn', 'facility_name', 'hospital_subtype', 'city', 'survey_event_id', 'survey_date', 'survey_type', 'deficiency_tag', 'cms_deficiency_description', 'deficiency_tag_type', 'provision', 'statement_text', 'status'],
    labels: { provision: "the lane's mapping from tag to regulation; each tag's citations quote that provision's text", status: "'published', or 'held: ...' (the nursing-home name screen hit; text left blank, row counted)" },
    limits: 'HOSPITAL_DRUG_CITATIONS_KEY_v0.1, 17/17. 242 citations at 74 hospitals. QCOR files a citation under the whole hospital\'s CCN, so a psychiatric unit inside a general hospital is not separable. No severity column in the hospital file. Patients appear only by the report\'s own labels.',
  }),
  T({
    table_id: 'pharmacy_medicaid_sdud_wa_2024',
    label: 'CMS State Drug Utilization Data 2024, every WA row (by NDC, quarter, fee-for-service or managed care), with the FDA NDC Directory record and drug group for each NDC (state context only)',
    project_file: `${PHARMACY}/wa-2026-12-v1/medicaid-sdud/wa-medicaid-sdud-2024-by-ndc.csv`,
    sha256: '5e7f0d8d4c84906531d2e5be7a798306112b14ad3b8ddfa7cda0bc311c402599',
    format: 'csv',
    ccn_field: null,
    join_field: 'state',
    join_constant: 'WA',
    key_fields: ['NDC', 'Utilization Type', 'Quarter'],
    columns: ['Utilization Type', 'State', 'NDC', 'Labeler Code', 'Product Code', 'Package Size', 'Year', 'Quarter', 'Suppression Used', 'Product Name', 'Units Reimbursed', 'Number of Prescriptions', 'Total Amount Reimbursed', 'Medicaid Amount Reimbursed', 'Non Medicaid Amount Reimbursed', 'fda_record', 'fda_proprietary_name', 'fda_nonproprietary_name', 'fda_substance_name', 'fda_pharm_classes', 'fda_dea_schedule', 'lane_groups'],
    labels: { lane_groups: "from FDA's Established Pharmacologic Class terms on the NDC's record, never a drug name; an NDC can be in two groups", 'Suppression Used': "'true' rows have prescriptions and dollars blanked by CMS: blank, never zero" },
    limits: 'MEDICAID_SDUD_KEY_v0.1, 13/13. 105,898 rows, 55,882 suppressed. Amounts before rebates. No prescriber, pharmacy, facility or patient. No per-enrollee figure (no enrollment held).',
  }),
  T({
    table_id: 'pharmacy_owner_pac_npi_bridge_national',
    label: 'Every individual in the six CMS All Owners files (hospital, SNF, home health, hospice, FQHC, rural health clinic) whose owner PAC ID is the PECOS associate control ID of an NPI in the Medicare enrollment extract, nationwide (IDs only, no names)',
    project_file: `${PHARMACY}/wa-2026-12-v1/owner-id-bridge/owner-individual-pac-npi-bridge-national.csv`,
    sha256: 'f3e67f150bde9a55f20239f3f4857951c0ee41b92db9edbd511db9cbf4fbab69',
    format: 'csv',
    ccn_field: null,
    npi_field: 'npi',
    key_fields: ['owner_pac_id', 'npi'],
    columns: ['owner_pac_id', 'npi', 'ppef_provider_types', 'ppef_states', 'owner_files', 'owner_role_rows', 'wa_partd_prescriber_2024'],
    labels: { owner_pac_id: 'joins to ASSOCIATE ID - OWNER in any CMS owner file; an owner with no row here is not an enrolled provider in the 2026-09-29 extract, so no NPI can be given' },
    limits: 'OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1, 9/9, replay identical. 18,009 of 152,035 owner-file individuals. Owner files 2026-11-12 (hospital, SNF) and 2026-09-29 (others); enrollment extract 2026-09-29.',
  }),
  T({
    table_id: 'pharmacy_prescriber_owner_roles_official_id_wa',
    label: 'Owner-file roles held by WA Part D 2024 prescribers at facilities in any state, matched by official ID (owner PAC ID = PECOS associate control ID of the NPI)',
    project_file: `${PHARMACY}/wa-2026-12-v1/owner-id-bridge/wa-prescriber-owner-roles-official-id.csv`,
    sha256: '776e984b0f6165050991816f97420219f742528979d7cd92067fde8dda36c210',
    format: 'csv',
    ccn_field: 'facility_ccn',
    npi_field: 'prescriber_npi',
    key_fields: ['prescriber_npi', 'owner_file', 'enrollment_id', 'role_code'],
    columns: ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'owner_pac_id', 'owner_name_as_published', 'names_agree', 'owner_file', 'owner_file_release', 'enrollment_id', 'facility_ccn', 'facility_name_as_published', 'facility_city', 'facility_enrollment_state', 'role_code', 'role_text', 'title_as_published', 'association_date', 'percentage_ownership', 'link', 'visibility'],
    required_values: { link: 'official_id_pac_npi' },
    labels: { role_text: 'what CMS records, not a finding about the person; SNF role 72 ADP = Additional Disclosable Party (CMS SNF ADP data dictionary)', names_agree: 'only whether the two files spell the name the same way; the ID decides identity', association_date: 'the role is in the 2026 owner file; Part D is 2024, so a row does not say the role was held in 2024' },
    limits: '543 rows, 139 prescribers, 277 facility enrollments (468 rows at WA facilities). Name-only matches are counted in lane-result.json and never written. No owner address, ZIP or phone.',
  }),
  T({
    table_id: 'pharmacy_wa_pmp_dispensing_by_ndc_quarter',
    label: 'WA Prescription Monitoring Program public use data (DOH, data.wa.gov 8y5c-ekcc): human Schedule II-V dispensing records summed by quarter, NDC, DOH drug, class and schedule, with MME sums and the FDA record and drug group of each NDC (state context only)',
    project_file: `${PHARMACY}/wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-ndc-quarter.csv`,
    sha256: '2fb95e376a14993827f4ed399d315dca1f7d3d3705186d5ff1ab281156902b12',
    format: 'csv',
    ccn_field: null,
    join_field: 'state',
    join_constant: 'WA',
    key_fields: ['yearqtr', 'ndc', 'drug', 'genericdrugname', 'drugclass', 'schedule', 'longshortacting'],
    columns: ['yearqtr', 'ndc', 'drug', 'genericdrugname', 'drugclass', 'schedule', 'longshortacting', 'records', 'records_with_totalmme', 'quantity', 'dayssupply', 'totalmme', 'fda_record', 'fda_pharm_classes', 'lane_groups'],
    labels: { records: 'dispensing records as DOH publishes them, not people', totalmme: "DOH's MME (strengthperunit x quantity x mmefactor) summed; blank when no record in the row carries one, never zero", quantity: 'units depend on the form (tablets, mL, g): read by NDC, not across forms', lane_groups: "from FDA's Established Pharmacologic Class terms on the NDC's record, never a drug name" },
    limits: 'WA_PMP_DISPENSING_KEY_v0.1, 8/8, replay identical. 138,952 rows, 148,144,129 human records, 2012Q1-2026Q2; DOH file has no 2025Q3. DOH removed patient, prescriber, dispenser and requestor; no place. Excludes hospital-administered, <=24 h, out-of-state, DOC and OTP dispensing. Dataset pinned at rowsUpdatedAt 2026-10-23.',
  }),
  T({
    table_id: 'pharmacy_wa_pmp_dispensing_by_class_quarter',
    label: 'WA Prescription Monitoring Program public use data: human dispensing records summed by quarter, DOH drug class and schedule, with MME sums (state context only)',
    project_file: `${PHARMACY}/wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv`,
    sha256: '1aa359f0b77c99c841723adb4bc282bfae519f004cce7654e3c2804a5f8c691a',
    format: 'csv',
    ccn_field: null,
    join_field: 'state',
    join_constant: 'WA',
    key_fields: ['yearqtr', 'drugclass', 'schedule'],
    columns: ['yearqtr', 'drugclass', 'schedule', 'records', 'records_with_totalmme', 'quantity', 'dayssupply', 'totalmme'],
    labels: { drugclass: "DOH's class as printed (Opioid, Benzodiazepine, CNS Stimulant, Sedative, Other CS, Anabolic Stimulant, Not Classed, blank)", totalmme: "DOH's MME summed; blank when none, never zero" },
    limits: 'WA_PMP_DISPENSING_KEY_v0.1, 8/8. 1,135 rows, computed from the NDC table and equal to DOH server sums by quarter, class and schedule (key recount). No 2025Q3 in DOH file.',
  }),
]);

export function referenceTable(tableId) {
  const table = REFERENCE_TABLES.find((t) => t.table_id === tableId);
  if (!table) throw new Error(`reference_table_unknown: ${tableId}`);
  return table;
}

// RFC 4180 CSV over a whole string (the tables are small).
export function parseCsvText(textIn) {
  const text = textIn.replace(/^\uFEFF/, '');
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i += 1; }
      else if (ch === '"') inQuotes = false;
      else field += ch;
    } else if (ch === '"') inQuotes = true;
    else if (ch === ',') { row.push(field); field = ''; }
    else if (ch === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (ch !== '\r') field += ch;
  }
  if (inQuotes) throw new Error('reference_csv_unterminated_quote');
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  const [header, ...data] = rows;
  return data.filter((r) => !(r.length === 1 && r[0] === '')).map((r) => Object.fromEntries(header.map((h, i) => [h, r[i] ?? ''])));
}

// bytes: the file's contents (Buffer). table: a registry entry (tests
// may pass an entry pinned to a fixture). Returns rows, rows by CCN,
// rows by NPI and a receipt; throws on any mismatch. A blank ID is
// not indexed.
export function loadReferenceRows(table, bytes) {
  const sha = createHash('sha256').update(bytes).digest('hex');
  if (sha !== table.sha256) throw new Error(`reference_table_sha256_mismatch: ${table.table_id} expected ${table.sha256} got ${sha}`);
  const text = bytes.toString('utf8');
  const rows = table.format === 'jsonl'
    ? text.split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
    : parseCsvText(text);
  if (!rows.length) throw new Error(`reference_table_empty: ${table.table_id}`);
  const missing = table.columns.filter((c) => !(c in rows[0]));
  if (missing.length) throw new Error(`reference_table_column_missing: ${table.table_id} ${missing.join(',')}`);
  const seen = new Map();
  const byCcn = new Map();
  const byNpi = new Map();
  rows.forEach((row, i) => {
    const key = table.key_fields.map((f) => String(row[f] ?? '').trim()).join('|');
    if (seen.has(key)) throw new Error(`reference_table_duplicate_key: ${table.table_id} ${key} (rows ${seen.get(key)} and ${i})`);
    seen.set(key, i);
    for (const [field, wanted] of Object.entries(table.required_values ?? {})) {
      if (String(row[field] ?? '') !== wanted) throw new Error(`reference_table_required_value: ${table.table_id} row ${i} ${field}=${row[field]}`);
    }
    const raw = table.ccn_field ? String(row[table.ccn_field] ?? '').trim() : '';
    const ccns = table.ccn_list_separator ? raw.split(table.ccn_list_separator).map((c) => c.trim()) : [raw];
    for (const ccn of table.ccn_field ? ccns.filter(Boolean) : []) {
      if (!byCcn.has(ccn)) byCcn.set(ccn, []);
      byCcn.get(ccn).push(row);
    }
    const npi = table.npi_field ? String(row[table.npi_field] ?? '').trim() : '';
    if (npi) {
      if (!byNpi.has(npi)) byNpi.set(npi, []);
      byNpi.get(npi).push(row);
    }
  });
  const receipt = { table_id: table.table_id, project_file: table.project_file, sha256: sha, rows: rows.length, ccns: byCcn.size };
  if (table.npi_field) receipt.npis = byNpi.size;
  receipt.engine = REFERENCE_ENGINE;
  return { table_id: table.table_id, rows, by_ccn: byCcn, by_npi: byNpi, receipt };
}

export function loadReferenceTable(tableId, path) {
  return loadReferenceRows(referenceTable(tableId), readFileSync(path));
}

// The object URL of a table's file in a Supabase Storage bucket: the
// same relative path the registry pins (project_file), under an
// optional prefix, each path segment URL-encoded. Private buckets are
// read through the authenticated object route.
export function referenceStorageUrl(table, { supabaseUrl, bucket, prefix = '' }) {
  if (!supabaseUrl || !bucket) throw new Error('reference_storage_config_missing: supabaseUrl and bucket are required');
  const object = `${prefix}${table.project_file}`.split('/').filter(Boolean).map(encodeURIComponent).join('/');
  return `${supabaseUrl.replace(/\/+$/, '')}/storage/v1/object/authenticated/${encodeURIComponent(bucket)}/${object}`;
}

// Reads a table's file from Supabase Storage instead of a local folder
// (Alexander, 2026-12-20: the platform is the home for this data, not
// project files). Read-only (one GET). The bytes go through
// loadReferenceRows() unchanged, so the sha256 pin, column and key
// checks are the same as for a file on disk, and a file that differs
// by one byte is refused. No engine change: only where the bytes come
// from. The receipt adds where they were read.
export async function loadReferenceTableFromStorage(tableOrId, { supabaseUrl, key, bucket, prefix = '', fetchImpl = globalThis.fetch }) {
  const table = typeof tableOrId === 'string' ? referenceTable(tableOrId) : tableOrId;
  if (!key) throw new Error('reference_storage_config_missing: key is required');
  const url = referenceStorageUrl(table, { supabaseUrl, bucket, prefix });
  const res = await fetchImpl(url, { headers: { Authorization: `Bearer ${key}`, apikey: key } });
  if (!res.ok) throw new Error(`reference_storage_read_failed: ${table.table_id} HTTP ${res.status}`);
  const loaded = loadReferenceRows(table, Buffer.from(await res.arrayBuffer()));
  loaded.receipt.read_from = { kind: 'supabase_storage', bucket, object: `${prefix}${table.project_file}` };
  return loaded;
}

// Checks a table's file in Supabase Storage against its pin without
// parsing it: the bytes are hashed as they stream in, so a 44 MB file
// costs no more memory than one chunk. The same pinned bytes passed the
// column and key checks when the lane filed them, so a match here means
// the platform holds exactly what was graded. Read-only (one GET).
export async function verifyReferenceTableInStorage(tableOrId, { supabaseUrl, key, bucket, prefix = '', fetchImpl = globalThis.fetch }) {
  const table = typeof tableOrId === 'string' ? referenceTable(tableOrId) : tableOrId;
  if (!key) throw new Error('reference_storage_config_missing: key is required');
  const res = await fetchImpl(referenceStorageUrl(table, { supabaseUrl, bucket, prefix }), { headers: { Authorization: `Bearer ${key}`, apikey: key } });
  if (!res.ok) return { table_id: table.table_id, object: `${prefix}${table.project_file}`, matches: false, error: `HTTP ${res.status}` };
  const hash = createHash('sha256');
  let bytes = 0;
  if (res.body && typeof res.body[Symbol.asyncIterator] === 'function') {
    for await (const chunk of res.body) { hash.update(chunk); bytes += chunk.length; }
  } else {
    const b = Buffer.from(await res.arrayBuffer());
    hash.update(b); bytes = b.length;
  }
  const sha = hash.digest('hex');
  return { table_id: table.table_id, object: `${prefix}${table.project_file}`, bytes, sha256: sha, pinned_sha256: table.sha256, matches: sha === table.sha256 };
}

// For one CCN, the rows each loaded table holds (an empty list means
// the table was loaded and has no row for it, which is different from
// a table that was not loaded at all: that one is absent from the
// result and listed in not_loaded).
export function referencesForCcn(ccn, loaded) {
  const out = {};
  for (const t of loaded) out[t.table_id] = t.by_ccn.get(String(ccn)) ?? [];
  return {
    ccn: String(ccn),
    tables: out,
    not_loaded: REFERENCE_TABLES.map((t) => t.table_id).filter((id) => !(id in out)),
  };
}

// For one NPI, the rows each loaded table holds, kept apart in the same
// way: an NPI-keyed table that was loaded and has no row gives an empty
// list; a table without an NPI field is not asked.
export function referencesForNpi(npi, loaded) {
  const out = {};
  for (const t of loaded) if (referenceTable(t.table_id).npi_field) out[t.table_id] = t.by_npi.get(String(npi)) ?? [];
  return {
    npi: String(npi),
    tables: out,
    not_loaded: REFERENCE_TABLES.filter((t) => t.npi_field).map((t) => t.table_id).filter((id) => !(id in out)),
  };
}
