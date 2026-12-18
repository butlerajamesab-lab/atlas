// CMS Payroll Based Journal (PBJ) daily nurse staffing and CMS
// "Inspection Dates" (NH_SurveyDates): normalizers for the bulk
// release files CMS publishes on data.cms.gov.
//
// PBJ: one row per nursing home (CCN, "provnum") per calendar day,
// with the MDS resident census for that day and paid hours by job
// category, split into employee and contract hours. CMS publishes one
// file per calendar quarter. The column names drift between quarters
// (case, "hrs_rn_donadmin" in 2017 Q1, "hrs_lpn_admin" and
// "hrs_na_trn" in 2017, "Hrs_RNDON" in recent files, an extra
// "incomplete" column in 2021 Q4). canonicalPbjHeaders() maps every
// spelling seen in the 38 quarters held (2017 Q1 to 2026 Q2) to one
// set of field names and reports any column it does not know, so a
// new spelling fails loudly instead of being read as zero.
//
// Inspection Dates: one row per CCN per survey date per survey type
// (Health Standard, Health Complaint, Fire Safety Standard, ...),
// including surveys that found nothing. The file carries no state, so
// the state is attached from the same release's Provider Information
// file by CCN, and the record says so (state_source).
//
// Nothing here scores, ranks or judges. Values are read as the source
// writes them; a blank hour cell stays null, never 0.

const PBJ_SOURCE = 'https://data.cms.gov/quality-of-care/payroll-based-journal-daily-nurse-staffing';
const SURVEY_DATES_SOURCE = 'https://data.cms.gov/provider-data/dataset/svdt-c123';

function text(value) {
  return value === null || value === undefined ? '' : String(value).trim();
}

function hours(value) {
  const t = text(value);
  if (!t) return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}

// Canonical PBJ field -> every spelling seen in the CMS files (lower
// case). Order matters only for 2017 Q2, which carries both
// "hrs_rndon" and "hrs_rn_donadmin": the first spelling present wins
// and the other is reported in duplicate_columns.
export const PBJ_FIELD_SPELLINGS = Object.freeze({
  provnum: ['provnum'],
  provname: ['provname'],
  city: ['city'],
  state: ['state'],
  county_name: ['county_name'],
  county_fips: ['county_fips'],
  cy_qtr: ['cy_qtr'],
  workdate: ['workdate'],
  mdscensus: ['mdscensus'],
  hrs_rndon: ['hrs_rndon', 'hrs_rn_donadmin'],
  hrs_rndon_emp: ['hrs_rndon_emp'],
  hrs_rndon_ctr: ['hrs_rndon_ctr'],
  hrs_rnadmin: ['hrs_rnadmin'],
  hrs_rnadmin_emp: ['hrs_rnadmin_emp'],
  hrs_rnadmin_ctr: ['hrs_rnadmin_ctr'],
  hrs_rn: ['hrs_rn'],
  hrs_rn_emp: ['hrs_rn_emp'],
  hrs_rn_ctr: ['hrs_rn_ctr'],
  hrs_lpnadmin: ['hrs_lpnadmin', 'hrs_lpn_admin'],
  hrs_lpnadmin_emp: ['hrs_lpnadmin_emp'],
  hrs_lpnadmin_ctr: ['hrs_lpnadmin_ctr'],
  hrs_lpn: ['hrs_lpn'],
  hrs_lpn_emp: ['hrs_lpn_emp'],
  hrs_lpn_ctr: ['hrs_lpn_ctr'],
  hrs_cna: ['hrs_cna'],
  hrs_cna_emp: ['hrs_cna_emp'],
  hrs_cna_ctr: ['hrs_cna_ctr'],
  hrs_natrn: ['hrs_natrn', 'hrs_na_trn'],
  hrs_natrn_emp: ['hrs_natrn_emp'],
  hrs_natrn_ctr: ['hrs_natrn_ctr'],
  hrs_medaide: ['hrs_medaide'],
  hrs_medaide_emp: ['hrs_medaide_emp'],
  hrs_medaide_ctr: ['hrs_medaide_ctr'],
  incomplete: ['incomplete'],
});

const PBJ_REQUIRED = ['provnum', 'state', 'cy_qtr', 'workdate', 'mdscensus', 'hrs_rn', 'hrs_lpn', 'hrs_cna'];
export const PBJ_HOUR_FIELDS = Object.freeze(Object.keys(PBJ_FIELD_SPELLINGS).filter((f) => f.startsWith('hrs_')));

// headers: the file's header row as written. Returns the column index
// for each canonical field, the columns it could not place, and the
// canonical fields the file does not carry (2017 Q2 has no
// hrs_medaide_ctr). Throws if a required field is missing.
export function canonicalPbjHeaders(headers) {
  const lower = headers.map((h) => text(h).replace(/^\uFEFF/, '').toLowerCase());
  const index = {};
  const used = new Set();
  const duplicateColumns = [];
  for (const [field, spellings] of Object.entries(PBJ_FIELD_SPELLINGS)) {
    for (const spelling of spellings) {
      const i = lower.indexOf(spelling);
      if (i === -1) continue;
      if (index[field] === undefined) { index[field] = i; used.add(i); }
      else { duplicateColumns.push(headers[i]); used.add(i); }
    }
  }
  const missingRequired = PBJ_REQUIRED.filter((f) => index[f] === undefined);
  if (missingRequired.length) throw new Error(`cms_pbj_header_missing: ${missingRequired.join(',')}`);
  return {
    index,
    unknown_columns: headers.filter((_, i) => !used.has(i)),
    duplicate_columns: duplicateColumns,
    absent_fields: Object.keys(PBJ_FIELD_SPELLINGS).filter((f) => index[f] === undefined && f !== 'incomplete'),
  };
}

// PBJ writes the work date as YYYYMMDD. The gate wants YYYY-MM-DD; any
// other shape is passed through unchanged so the gate holds it as
// source_date_invalid instead of this code guessing.
export function pbjWorkDate(value) {
  const t = text(value);
  const m = /^(\d{4})(\d{2})(\d{2})$/.exec(t);
  return m ? `${m[1]}-${m[2]}-${m[3]}` : t;
}

export function normalizePbjDailyNurseStaffing(values, header, { sourceFile = '', sourceSha256 = '' } = {}) {
  const get = (field) => (header.index[field] === undefined ? '' : values[header.index[field]]);
  const ccn = text(get('provnum'));
  const workDate = pbjWorkDate(get('workdate'));
  const payload = {
    external_id: `cms_pbj_nurse_${ccn}_${workDate}`,
    canonical_entity_id: ccn ? `cms_provider:${ccn}` : null,
    cms_certification_number_ccn: ccn,
    provider_name: text(get('provname')),
    city: text(get('city')),
    state: text(get('state')),
    county_name: text(get('county_name')),
    county_fips: text(get('county_fips')),
    calendar_quarter: text(get('cy_qtr')),
    work_date: workDate,
    work_date_as_written: text(get('workdate')),
    mds_census: hours(get('mdscensus')),
    source_file: sourceFile,
    source_file_sha256: sourceSha256,
  };
  for (const field of PBJ_HOUR_FIELDS) payload[field] = header.index[field] === undefined ? null : hours(get(field));
  if (header.index.incomplete !== undefined) payload.incomplete_flag = text(get('incomplete'));
  return {
    signal_type: 'cms_pbj_daily_nurse_staffing',
    provenance: { channel: 'cms_pbj', source_system: 'cms_data_catalog', source_url: PBJ_SOURCE },
    payload,
  };
}

export const SURVEY_DATES_HEADERS = Object.freeze({
  'CMS Certification Number (CCN)': 'cms_certification_number_ccn',
  'Survey Date': 'survey_date',
  'Survey Footnote': 'survey_footnote',
  'Type of Survey': 'type_of_survey',
  'Survey Cycle': 'survey_cycle',
  'Processing Date': 'processing_date',
});

// stateByCcn: Map(ccn -> state) from the same release's Provider
// Information file. A CCN not in it gets a blank state, which the gate
// holds as no_place (with its count reported), never a guessed state.
export function normalizeCmsSurveyDate(record, { stateByCcn, stateSource, sourceSha256 = '' }) {
  const ccn = text(record.cms_certification_number_ccn);
  const surveyDate = text(record.survey_date);
  const type = text(record.type_of_survey);
  return {
    signal_type: 'cms_nursing_home_survey_event',
    provenance: { channel: 'cms_nh', source_system: 'cms_provider_data_catalog', source_url: SURVEY_DATES_SOURCE },
    payload: {
      external_id: `cms_nh_survey_${ccn}_${surveyDate}_${type.replace(/\s+/g, '_').toLowerCase()}`,
      canonical_entity_id: ccn ? `cms_provider:${ccn}` : null,
      cms_certification_number_ccn: ccn,
      survey_date: surveyDate,
      type_of_survey: type,
      survey_cycle: text(record.survey_cycle),
      survey_footnote: text(record.survey_footnote),
      processing_date: text(record.processing_date),
      state: stateByCcn.get(ccn) ?? '',
      state_source: stateSource,
      source_file_sha256: sourceSha256,
    },
  };
}
