// Reference tables (engine atlas.reference_tables 1.0.0).
//
// A reference table is a file Atlas holds that describes facilities
// but is not a stream of dated events, so it does not pass the
// foundation gate as a lane: inspection-report copies and their
// coverage, the inspectors' printed words, CMS quality measures, the
// CMS Special Focus list, cost-report related-party lines. Each one
// joins to the lanes by an official ID only (the CMS Certification
// Number), never by name.
//
// Every table is pinned by the full sha256 of the file the Atlas lane
// filed. loadReferenceTable() refuses a file whose bytes differ, a
// file missing a declared column, and a file with two rows under one
// key, so a table can never change under a sealed result unnoticed.
// A corrected file is a new table version with a new pin; the old pin
// stays in this registry's history (git).
//
// Labels travel with the rows: OCR text is "OCR, not checkable";
// a CMS label or rating is a claim to be tested against the record,
// never a description of a home (Alexander's rule, 2026-12-18).

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

export const REFERENCE_ENGINE = Object.freeze({ engine_id: 'atlas.reference_tables', engine_version: '1.0.0' });

const T = (table) => Object.freeze({ ...table, columns: Object.freeze(table.columns), key_fields: Object.freeze(table.key_fields), required_values: Object.freeze(table.required_values ?? {}) });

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
// may pass an entry pinned to a fixture). Returns rows, rows by CCN
// and a receipt; throws on any mismatch.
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
  rows.forEach((row, i) => {
    const key = table.key_fields.map((f) => String(row[f] ?? '').trim()).join('|');
    if (seen.has(key)) throw new Error(`reference_table_duplicate_key: ${table.table_id} ${key} (rows ${seen.get(key)} and ${i})`);
    seen.set(key, i);
    for (const [field, wanted] of Object.entries(table.required_values ?? {})) {
      if (String(row[field] ?? '') !== wanted) throw new Error(`reference_table_required_value: ${table.table_id} row ${i} ${field}=${row[field]}`);
    }
    const raw = table.ccn_field ? String(row[table.ccn_field] ?? '').trim() : '';
    const ccns = table.ccn_list_separator ? raw.split(table.ccn_list_separator).map((c) => c.trim()).filter(Boolean) : [raw];
    for (const ccn of table.ccn_field ? ccns : []) {
      if (!byCcn.has(ccn)) byCcn.set(ccn, []);
      byCcn.get(ccn).push(row);
    }
  });
  return {
    table_id: table.table_id,
    rows,
    by_ccn: byCcn,
    receipt: { table_id: table.table_id, project_file: table.project_file, sha256: sha, rows: rows.length, ccns: byCcn.size, engine: REFERENCE_ENGINE },
  };
}

export function loadReferenceTable(tableId, path) {
  return loadReferenceRows(referenceTable(tableId), readFileSync(path));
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
