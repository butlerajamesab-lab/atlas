// CMS "Skilled Nursing Facility Change of Ownership" (data.cms.gov,
// dataset f557a6ed for the 2026-09-01 edition; file SNF_CHOW_<date>.csv)
// and its extra-NPI companion (SNF_CHOW_NPIs_<date>.csv).
//
// One row per change of ownership that created a current Medicare
// enrollment: buyer and seller, each with enrollment ID, enrollment
// state, NPI, CCN, associate ID (PAC ID), organization name and
// doing-business-as name, plus the type of change and its effective
// date (written MM/DD/YYYY by CMS, read as YYYY-MM-DD).
//
// It is not a full sale history: a home sold twice shows only the
// change behind its current enrollment. Sellers' enrollments are
// mostly closed, so a seller is followed by its associate ID, never by
// name. Values are kept as CMS writes them; nothing here scores,
// ranks or judges.

export const CHOW_STREAM = 'cms_snf_chow_national';
export const CHOW_NPI_STREAM = 'cms_snf_chow_npis_national';
export const CHOW_SOURCE = 'https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/skilled-nursing-facility-change-of-ownership';

// CMS column -> Atlas field. Every column must be present; an unknown
// column fails loudly instead of being dropped.
export const CHOW_HEADERS = Object.freeze({
  'ENROLLMENT ID - BUYER': 'buyer_enrollment_id',
  'ENROLLMENT STATE - BUYER': 'buyer_enrollment_state',
  'PROVIDER TYPE CODE - BUYER': 'buyer_provider_type_code',
  'PROVIDER TYPE TEXT - BUYER': 'buyer_provider_type_text',
  'NPI - BUYER': 'buyer_npi',
  'MULTIPLE NPI FLAG - BUYER': 'buyer_multiple_npi_flag',
  'CCN - BUYER': 'buyer_ccn',
  'ASSOCIATE ID - BUYER': 'buyer_associate_id',
  'ORGANIZATION NAME - BUYER': 'buyer_organization_name',
  'DOING BUSINESS AS NAME - BUYER': 'buyer_doing_business_as_name',
  'CHOW TYPE CODE': 'chow_type_code',
  'CHOW TYPE TEXT': 'chow_type_text',
  'EFFECTIVE DATE': 'effective_date_as_written',
  'ENROLLMENT ID - SELLER': 'seller_enrollment_id',
  'ENROLLMENT STATE - SELLER': 'seller_enrollment_state',
  'PROVIDER TYPE CODE - SELLER': 'seller_provider_type_code',
  'PROVIDER TYPE TEXT - SELLER': 'seller_provider_type_text',
  'NPI - SELLER': 'seller_npi',
  'MULTIPLE NPI FLAG - SELLER': 'seller_multiple_npi_flag',
  'CCN - SELLER': 'seller_ccn',
  'ASSOCIATE ID - SELLER': 'seller_associate_id',
  'ORGANIZATION NAME - SELLER': 'seller_organization_name',
  'DOING BUSINESS AS NAME - SELLER': 'seller_doing_business_as_name',
});

export const CHOW_NPI_HEADERS = Object.freeze({ 'ENROLLMENT ID': 'enrollment_id', NPI: 'npi' });

function text(value) {
  return value === null || value === undefined ? '' : String(value).trim();
}

// MM/DD/YYYY -> YYYY-MM-DD; an ISO date passes through; anything else
// is kept as written and left for the gate to hold.
export function chowDate(value) {
  const t = text(value);
  const us = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(t);
  if (us) return `${us[3]}-${us[1]}-${us[2]}`;
  return t;
}

export function chowHeaderIndex(values, headers = CHOW_HEADERS) {
  const names = values.map((h) => text(h).replace(/^\uFEFF/, ''));
  const unknown = names.filter((h) => !headers[h]);
  const missing = Object.keys(headers).filter((h) => !names.includes(h));
  if (unknown.length || missing.length) {
    throw new Error(`cms_chow_header_mismatch: unknown=${unknown.join('|')} missing=${missing.join('|')}`);
  }
  return names.map((h) => headers[h]);
}

export function normalizeCmsChow(values, fields, { sourceFile, sourceSha256, release }) {
  const payload = {};
  fields.forEach((field, i) => { payload[field] = text(values[i]); });
  payload.effective_date = chowDate(payload.effective_date_as_written);
  payload.release = release;
  payload.source_file = sourceFile;
  payload.source_sha256 = sourceSha256;
  return {
    signal_type: 'cms_snf_change_of_ownership',
    timestamp: payload.effective_date,
    provenance: { source: CHOW_SOURCE, file: sourceFile, sha256: sourceSha256 },
    payload,
  };
}

export function normalizeCmsChowNpi(values, fields, { sourceFile, sourceSha256, release }) {
  const payload = {};
  fields.forEach((field, i) => { payload[field] = text(values[i]); });
  payload.release = release;
  payload.source_file = sourceFile;
  payload.source_sha256 = sourceSha256;
  return { signal_type: 'cms_snf_change_of_ownership_npi', payload };
}
