import axios from 'axios';
import dotenv from 'dotenv';
import { combineIngestReceipts, postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { notStated, stated, statedNumber } from './notStated.js';
import { withoutRequest } from './sourceFetchError.js';
dotenv.config();

// CMS nursing home data via the Provider Data Catalog API
// (data.cms.gov/provider-data), the public API behind Care Compare.
//
// Why this source (Alexander's direction, 2026-11-08): nursing-home
// records in the WHD class — inspectors who went in, wrote graded
// findings, and dated the corrections — not counts of complaints.
// The scope document (~/workspace/luminari-recovery/
// CMS-NURSING-HOME-SCOPE-2026-11-08.md) verified every dataset and
// field below against the live API on 2026-11-08, and Kline
// Galland's own record (CCN 505442) was re-pulled first-hand.
//
// Four datasets, four streams, one tuple family (source_id 'cms_nh',
// jurisdiction 'us_state_WA' — the draw is Washington-first per the
// state-by-state reset; national volumes are ~419k health citations
// and are a separate deliberate choice, not a default):
//   Provider Information   4pq5-n9py -> cms_nh_provider_info
//   Health Deficiencies    r5ix-sfxw -> cms_nh_health_deficiencies
//   Fire Safety Defic.     ifjz-ge4w -> cms_nh_fire_safety_deficiencies
//   Penalties              g6vv-u9sr -> cms_nh_penalties
//
// What a deficiency row carries: the F-tag (or fire-safety tag), the
// text of the requirement (deficiency_description), the
// scope/severity grade (single letter A-L: A-C no harm/potential,
// D-F no actual harm with potential for more than minimal harm,
// G-I actual harm, J-L immediate jeopardy), whether the citation
// came from a standard survey or a complaint, and its correction
// status and date. What it does NOT carry: the surveyor's Form 2567
// narrative of what was observed — the API publishes the standard's
// text, not the observation narrative. Records here are graded
// findings, labeled as such; a citation is not a narrative.
//
// Draw shape: the source refreshes monthly (current release
// processed 2026-10-01; next 2026-12-02), so each run re-draws the
// full WA slice (193 facilities; ~9.6k health + ~6.3k fire rows;
// penalties are few) and replay dedupe absorbs the overlap. The
// datastore is paged with a stable sort (CCN, then survey date,
// then tag) so offset paging inside one run is deterministic.
// National expansion (Alexander's direction, 2026-11-08, "we want
// the whole country"): four more streams carry every other state
// under the federal tuple (source_id 'cms_nh', jurisdiction
// 'us_federal' — the WHD pattern), one stream per dataset:
//   cms_nh_provider_info_national
//   cms_nh_health_deficiencies_national
//   cms_nh_fire_safety_deficiencies_national
//   cms_nh_penalties_national
// Washington is deliberately NOT re-posted into them: WA already
// lives in the four us_state_WA streams above, and the whole
// country is the union of the two families with zero double-count.
// Every record still carries its own state's spacetime jurisdiction
// (us_state_<XX> derived from the row) and the same
// cms_provider:<ccn> canonical identity — CCNs are nationally
// unique, so a facility joins across both families. National
// volumes (live API counts, 2026-11-08): 14,686 providers,
// 418,682 health citations, 200,387 fire-safety citations, 15,007
// penalties. The national streams are job-driven through
// scripts/backfillCmsNational.mjs (state-legged, resumable), not
// scheduler-driven: the source is monthly and a full national
// cycle is ~632k posts beyond WA. The exception, since 2026-12-28, is
// cms_nh_provider_info_national (one row a home, ~14,500 a release),
// which is scheduled and reads a release once.

const CMS_PDC_BASE = 'https://data.cms.gov/provider-data/api/1';

export const CMS_DATASETS = Object.freeze({
  provider_info: '4pq5-n9py',
  health_deficiencies: 'r5ix-sfxw',
  fire_safety_deficiencies: 'ifjz-ge4w',
  penalties: 'g6vv-u9sr',
});

const STATE = 'WA';
const JURISDICTION_ID = 'us_state_WA';

// The federal tuple the national streams post under (the WHD
// pattern: one stream per dataset, the record's own state carried
// per signal).
export const NATIONAL_JURISDICTION_ID = 'us_federal';

export function jurisdictionIdForState(state) {
  const value = text(state);
  return value ? `us_state_${value}` : NATIONAL_JURISDICTION_ID;
}

function asNumber(value) {
  if (value === null || value === undefined || value === '') return null;
  const parsed = parseFloat(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function text(value) {
  return value === null || value === undefined ? '' : String(value).trim();
}

// The canonical provider identity every CMS stream joins on: the
// federal certification number. Lane A's catalog keys entities by
// typed identifiers; this is the nursing-home one.
export function cmsProviderEntityId(ccn) {
  const value = text(ccn);
  return value ? `cms_provider:${value}` : null;
}

function baseSpacetime(record) {
  // The spacetime jurisdiction is the record's own state, WA rows
  // included (us_state_WA) — so a signal reads identically in the
  // WA family and the national family.
  const jurisdiction = jurisdictionIdForState(record.state);
  return {
    region: jurisdiction,
    jurisdiction,
    city: text(record.citytown),
    state: text(record.state) || null,
    zip: text(record.zip_code),
  };
}

function baseProvenance(datasetId) {
  return {
    channel: 'cms_nh',
    source_system: 'cms_provider_data_catalog',
    source_url: `${CMS_PDC_BASE}/datastore/query/${datasetId}/0`,
  };
}

// What Atlas asks Medicare for about each home, the same for every state.
// Star ratings, Medicare's scores and its case-mix or adjusted hours are not
// asked for: those are Medicare's own grades and estimates, not records.
// Until 2026-12-28 homes outside Washington were stored from a shorter list
// that left out the phone, the county and the ownership-change mark.
const PROVIDER_TEXT_FIELDS = Object.freeze([
  'provider_name', 'legal_business_name', 'provider_address', 'citytown', 'state', 'zip_code',
  'countyparish', 'provider_ssa_county_code', 'telephone_number', 'geocoding_footnote',
  'ownership_type', 'provider_changed_ownership_in_last_12_months', 'chain_name', 'chain_id',
  'provider_type', 'provider_resides_in_hospital', 'continuing_care_retirement_community',
  'date_first_approved_to_provide_medicare_and_medicaid_services',
  'with_a_resident_and_family_council', 'automatic_sprinkler_systems_in_all_required_areas',
  'special_focus_status', 'abuse_icon', 'most_recent_health_inspection_more_than_2_years_ago',
  'rating_cycle_1_standard_survey_health_date', 'rating_cycle_2_standard_health_survey_date',
  'processing_date',
]);
const PROVIDER_NUMBER_FIELDS = Object.freeze([
  'latitude', 'longitude', 'number_of_facilities_in_chain',
  'number_of_certified_beds', 'average_number_of_residents_per_day',
  'reported_nurse_aide_staffing_hours_per_resident_per_day', 'reported_lpn_staffing_hours_per_resident_per_day',
  'reported_rn_staffing_hours_per_resident_per_day', 'reported_licensed_staffing_hours_per_resident_per_day',
  'reported_total_nurse_staffing_hours_per_resident_per_day',
  'registered_nurse_hours_per_resident_per_day_on_the_weekend',
  'reported_physical_therapist_staffing_hours_per_resident_per_day',
  'total_nursing_staff_turnover', 'registered_nurse_turnover', 'number_of_administrators_who_have_left_the_nursing_home',
  'number_of_fines', 'total_amount_of_fines_in_dollars', 'number_of_payment_denials', 'total_number_of_penalties',
  'rating_cycle_1_total_number_of_health_deficiencies', 'rating_cycle_23_total_number_of_health_deficiencies',
]);
export const PROVIDER_FIELDS = Object.freeze(['cms_certification_number_ccn', ...PROVIDER_TEXT_FIELDS, ...PROVIDER_NUMBER_FIELDS]);

// Named on every record, so a release read with an older list can be told from
// one read with this list. Change it when the list above changes.
export const PROVIDER_FIELD_LIST = 'home-facts-2026-12-28';

export function normalizeCmsProvider(record) {
  const ccn = text(record.cms_certification_number_ccn);
  const facts = {
    ...Object.fromEntries(PROVIDER_TEXT_FIELDS.map((field) => [field, stated(record[field])])),
    ...Object.fromEntries(PROVIDER_NUMBER_FIELDS.map((field) => [field, statedNumber(record[field])])),
  };
  return {
    signal_type: 'cms_nursing_home_provider',
    timestamp: toIsoTimestamp(record.processing_date),
    spacetime: baseSpacetime(record),
    provenance: baseProvenance(CMS_DATASETS.provider_info),
    payload: {
      external_id: `cms_nh_provider_${ccn}`,
      canonical_entity_id: cmsProviderEntityId(ccn),
      cms_certification_number_ccn: ccn,
      field_list: PROVIDER_FIELD_LIST,
      ...facts,
      // The names other CMS records in Atlas use for the same two facts.
      city: facts.citytown,
      zip: facts.zip_code,
    },
    not_stated_by_source: notStated({
      telephone_number: facts.telephone_number,
      countyparish: facts.countyparish,
      provider_changed_ownership_in_last_12_months: facts.provider_changed_ownership_in_last_12_months,
    }),
  };
}

function normalizeDeficiency(record, { datasetId, streamKind }) {
  const ccn = text(record.cms_certification_number_ccn);
  const tag = `${text(record.deficiency_prefix)}${text(record.deficiency_tag_number).padStart(4, '0')}`;
  const surveyDate = text(record.survey_date);
  const fire = streamKind === 'fire_safety';
  return {
    signal_type: fire ? 'cms_nursing_home_fire_safety_deficiency' : 'cms_nursing_home_health_deficiency',
    timestamp: toIsoTimestamp(surveyDate || record.processing_date),
    spacetime: baseSpacetime(record),
    provenance: baseProvenance(datasetId),
    payload: {
      external_id: `cms_nh_${fire ? 'fire' : 'def'}_${ccn}_${surveyDate}_${tag}`,
      canonical_entity_id: cmsProviderEntityId(ccn),
      cms_certification_number_ccn: ccn,
      provider_name: text(record.provider_name),
      provider_address: text(record.provider_address),
      city: text(record.citytown),
      state: text(record.state),
      zip: text(record.zip_code),
      survey_date: surveyDate,
      survey_type: text(record.survey_type),
      survey_footnote: text(record.survey_footnote),
      deficiency_prefix: text(record.deficiency_prefix),
      deficiency_tag_number: text(record.deficiency_tag_number),
      deficiency_tag: tag,
      deficiency_category: text(record.deficiency_category),
      deficiency_description: text(record.deficiency_description),
      scope_severity_code: text(record.scope_severity_code),
      deficiency_corrected: text(record.deficiency_corrected),
      correction_date: text(record.correction_date),
      inspection_cycle: asNumber(record.inspection_cycle),
      standard_deficiency: text(record.standard_deficiency),
      complaint_deficiency: text(record.complaint_deficiency),
      infection_control_inspection_deficiency: text(record.infection_control_inspection_deficiency),
      citation_under_idr: text(record.citation_under_idr),
      citation_under_iidr: text(record.citation_under_iidr),
      processing_date: text(record.processing_date),
      raw: record,
    },
  };
}

export function normalizeCmsHealthDeficiency(record) {
  return normalizeDeficiency(record, { datasetId: CMS_DATASETS.health_deficiencies, streamKind: 'health' });
}

export function normalizeCmsFireSafetyDeficiency(record) {
  return normalizeDeficiency(record, { datasetId: CMS_DATASETS.fire_safety_deficiencies, streamKind: 'fire_safety' });
}

export function normalizeCmsPenalty(record) {
  const ccn = text(record.cms_certification_number_ccn);
  const fineId = text(record.fine_id);
  return {
    signal_type: 'cms_nursing_home_penalty',
    timestamp: toIsoTimestamp(record.penalty_date || record.processing_date),
    spacetime: baseSpacetime(record),
    provenance: baseProvenance(CMS_DATASETS.penalties),
    payload: {
      external_id: `cms_nh_penalty_${fineId || `${ccn}_${text(record.penalty_date)}_${text(record.penalty_type)}`}`,
      canonical_entity_id: cmsProviderEntityId(ccn),
      cms_certification_number_ccn: ccn,
      provider_name: text(record.provider_name),
      provider_address: text(record.provider_address),
      city: text(record.citytown),
      state: text(record.state),
      zip: text(record.zip_code),
      fine_id: fineId,
      penalty_type: text(record.penalty_type),
      penalty_date: text(record.penalty_date),
      fine_amount: asNumber(record.fine_amount),
      payment_denial_start_date: text(record.payment_denial_start_date),
      payment_denial_length_in_days: asNumber(record.payment_denial_length_in_days),
      processing_date: text(record.processing_date),
      raw: record,
    },
  };
}

// Build the datastore query URL for one page. The DKAN datastore API
// takes conditions/sorts as bracketed query parameters; the sort
// (CCN, survey date, tag — properties that exist on the deficiency
// datasets; CCN alone on the others) keeps offset paging stable
// within a run against a monthly-static release.
export function buildCmsDatastoreUrl(datasetId, { state = STATE, everyStateBut = null, limit = 500, offset = 0, sortProperties = ['cms_certification_number_ccn'], properties = [] } = {}) {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  params.set('count', 'true');
  params.set('results', 'true');
  params.set('conditions[0][property]', 'state');
  params.set('conditions[0][value]', everyStateBut ?? state);
  params.set('conditions[0][operator]', everyStateBut ? '<>' : '=');
  properties.forEach((property, index) => params.set(`properties[${index}]`, property));
  sortProperties.forEach((property, index) => {
    params.set(`sorts[${index}][property]`, property);
    params.set(`sorts[${index}][order]`, 'asc');
  });
  return `${CMS_PDC_BASE}/datastore/query/${datasetId}/0?${params.toString()}`;
}

// Default transport: one axios GET resolving to the parsed JSON
// body. Tests inject a stub httpGet with this same shape.
async function defaultHttpGet(url) {
  const response = await axios.get(url, {
    timeout: 60000,
    headers: { Accept: 'application/json' },
  });
  return response.data;
}

function cmsRequestError(error, datasetId) {
  const status = error?.response?.status ?? null;
  const body = error?.response?.data;
  const detail = typeof body === 'string'
    ? body
    : body?.message || body?.error || error?.message || String(error);
  const wrapped = new Error(
    `cms_nh_request_failed dataset=${datasetId}` +
    `${status ? ` status=${status}` : ''}` +
    ` detail=${String(detail).slice(0, 300)}`
  );
  wrapped.status = status;
  wrapped.cause = withoutRequest(error);
  return wrapped;
}

// Fetch the full WA slice of one dataset, page by page. An
// unrecognised envelope fails loudly — an unexpected response is a
// failure, never a silent zero.
export async function fetchCmsDataset(datasetId, { state = STATE, pageSize = 500, maxPages = 100, httpGet = defaultHttpGet, sortProperties } = {}) {
  const records = [];
  for (let page = 0; page < maxPages; page += 1) {
    const url = buildCmsDatastoreUrl(datasetId, {
      state,
      limit: pageSize,
      offset: page * pageSize,
      ...(sortProperties ? { sortProperties } : {}),
    });
    let payload;
    try {
      payload = await httpGet(url);
    } catch (e) {
      throw cmsRequestError(e, datasetId);
    }
    if (!payload || !Array.isArray(payload.results)) {
      throw new Error(
        `cms_nh_unexpected_payload: response for dataset ${datasetId} carried no results ` +
        `array (shape: ${payload && typeof payload === 'object' ? `object keys=[${Object.keys(payload).join(',')}]` : typeof payload}). ` +
        'Refusing to map an unrecognised payload to zero records.'
      );
    }
    records.push(...payload.results);
    if (payload.results.length < pageSize) break;
  }
  return records;
}

const DEFICIENCY_SORT = ['cms_certification_number_ccn', 'survey_date', 'deficiency_tag_number'];

async function ingestStream({ datasetId, moduleHint, normalize, sortProperties, httpGet, apiBaseUrl, state = STATE, jurisdictionId = JURISDICTION_ID, maxPages }) {
  const records = await fetchCmsDataset(datasetId, { state, httpGet, ...(sortProperties ? { sortProperties } : {}), ...(maxPages ? { maxPages } : {}) });
  const signals = records.map(normalize);
  if (!signals.length) {
    return { accepted: true, ingested_count: 0, note: `No CMS nursing-home records returned for dataset ${datasetId}` };
  }
  return postSignalsToAtlas({
    sourceId: 'cms_nh',
    jurisdictionId,
    moduleHint,
    signals,
    apiBaseUrl,
    // The governed ingest answers per-signal work synchronously and
    // the client's default batch (500) is too big for wide rows: the
    // first live provider post — one 193-signal, 604 KB batch —
    // exceeded the 60 s timeout on 2026-11-08 (ECONNABORTED, zero
    // records landed). 25 is the WHD backfill's proven shape.
    batchSize: 25,
  });
}

// How many homes of one release are already stored with today's field list.
async function countStoredHomes(streamId, release) {
  const { supabase } = await import('../lib/supabaseClient.js');
  const { count, error } = await supabase.from('signal_events')
    .select('offset', { count: 'exact', head: true })
    .eq('stream_id', streamId).eq('timestamp', toIsoTimestamp(release)).eq('payload->>field_list', PROVIDER_FIELD_LIST);
  if (error) throw new Error(`cms_nh_stored_count_failed: ${error.message}`);
  return count ?? 0;
}

async function tryThreeTimes(work, sleep) {
  for (let attempt = 1; ; attempt += 1) {
    try { return await work(); } catch (error) {
      if (attempt === 3) throw error;
      await sleep(attempt * 5000);
    }
  }
}

// Medicare replaces this file about once a month. One small request asks which
// release is out and how many homes it lists; the homes are read only when that
// release isn't fully stored. Each page is stored before the next is read, so
// a run that is cut off is finished by the next one.
//
// Washington and the other states are separate streams, so each call reads one
// or the other and no home is stored in both.
export async function ingestCmsProviderInfoSignals({
  national = false,
  httpGet = defaultHttpGet, apiBaseUrl, pageSize = 500, countStored = countStoredHomes, post = postSignalsToAtlas,
  sleep = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); }),
} = {}) {
  const [streamId, jurisdictionId] = national
    ? ['cms_nh_provider_info_national', NATIONAL_JURISDICTION_ID] : ['cms_nh_provider_info', JURISDICTION_ID];
  const ask = async (options) => {
    const url = buildCmsDatastoreUrl(CMS_DATASETS.provider_info, { ...(national ? { everyStateBut: STATE } : {}), ...options });
    let payload;
    try {
      payload = await tryThreeTimes(() => httpGet(url), sleep);
    } catch (e) {
      throw cmsRequestError(e, CMS_DATASETS.provider_info);
    }
    if (!Array.isArray(payload?.results)) throw new Error('cms_nh_unexpected_payload: the answer carried no results array');
    return payload;
  };

  const first = await ask({ limit: 1, properties: ['processing_date'] });
  const release = stated(first.results[0]?.processing_date);
  const homes = Number(first.count);
  if (!release || !(homes > 0)) throw new Error('cms_nh_unexpected_payload: the answer named no release date or no homes');
  if (await countStored(streamId, release) >= homes) {
    return { ...combineIngestReceipts([]), nothing_new: `the ${release} release is already stored for all ${homes} homes` };
  }

  const receipts = [];
  const read = new Set();
  for (let offset = 0; offset < homes; offset += pageSize) {
    const { results } = await ask({ limit: pageSize, offset, properties: PROVIDER_FIELDS });
    for (const row of results) {
      if (row.processing_date !== release) throw new Error(`cms_nh_release_changed: ${release} became ${row.processing_date} during the read`);
      read.add(row.cms_certification_number_ccn);
    }
    if (!results.length) break;
    const signals = results.map(normalizeCmsProvider);
    // 25 a batch, as for the other CMS records: wide rows time out in larger ones.
    receipts.push(await tryThreeTimes(() => post({
      sourceId: 'cms_nh', jurisdictionId, moduleHint: 'nursing_home_provider', signals, apiBaseUrl, batchSize: 25,
    }), sleep));
  }
  if (read.size !== homes) throw new Error(`cms_nh_incomplete_read: Medicare lists ${homes} homes and ${read.size} were read`);
  return { ...combineIngestReceipts(receipts), source_count: homes, release };
}

export async function ingestCmsHealthDeficiencySignals({ httpGet, apiBaseUrl, state, jurisdictionId, maxPages } = {}) {
  return ingestStream({
    datasetId: CMS_DATASETS.health_deficiencies,
    moduleHint: 'nursing_home_deficiency',
    normalize: normalizeCmsHealthDeficiency,
    sortProperties: DEFICIENCY_SORT,
    httpGet,
    apiBaseUrl,
    ...(state ? { state } : {}),
    ...(jurisdictionId ? { jurisdictionId } : {}),
    ...(maxPages ? { maxPages } : {}),
  });
}

export async function ingestCmsFireSafetySignals({ httpGet, apiBaseUrl, state, jurisdictionId, maxPages } = {}) {
  return ingestStream({
    datasetId: CMS_DATASETS.fire_safety_deficiencies,
    moduleHint: 'nursing_home_fire_safety',
    normalize: normalizeCmsFireSafetyDeficiency,
    sortProperties: DEFICIENCY_SORT,
    httpGet,
    apiBaseUrl,
    ...(state ? { state } : {}),
    ...(jurisdictionId ? { jurisdictionId } : {}),
    ...(maxPages ? { maxPages } : {}),
  });
}

export async function ingestCmsPenaltySignals({ httpGet, apiBaseUrl, state, jurisdictionId, maxPages } = {}) {
  return ingestStream({
    datasetId: CMS_DATASETS.penalties,
    moduleHint: 'nursing_home_penalty',
    normalize: normalizeCmsPenalty,
    sortProperties: ['cms_certification_number_ccn', 'penalty_date'],
    httpGet,
    apiBaseUrl,
    ...(state ? { state } : {}),
    ...(jurisdictionId ? { jurisdictionId } : {}),
    ...(maxPages ? { maxPages } : {}),
  });
}

// One state's full draw (the three dated datasets) under the national
// tuple. The homes themselves are read by ingestCmsProviderInfoSignals. Used by scripts/backfillCmsNational.mjs, which legs the
// country state by state. maxPages 200 (100k rows) clears the
// largest state's deficiency files with headroom.
export async function ingestCmsStateSignals(state, { httpGet, apiBaseUrl } = {}) {
  const options = { httpGet, apiBaseUrl, state, jurisdictionId: NATIONAL_JURISDICTION_ID, maxPages: 200 };
  const results = {};
  results.health_deficiencies = await ingestCmsHealthDeficiencySignals(options);
  results.fire_safety = await ingestCmsFireSafetySignals(options);
  results.penalties = await ingestCmsPenaltySignals(options);
  return results;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // Standalone runs (Render jobs) are separate containers: the
  // ingest client's default base URL is the in-service loopback,
  // which does not exist there. Post through the public URL, the
  // same door the WHD backfill uses.
  const apiBaseUrl = process.env.ATLAS_PUBLIC_URL || 'https://atlas.columbiacitycustomllc.com';
  console.log('Fetching CMS nursing-home WA slices (providers, deficiencies, fire safety, penalties)...');
  const results = {};
  results.providers = await ingestCmsProviderInfoSignals({ apiBaseUrl });
  results.health_deficiencies = await ingestCmsHealthDeficiencySignals({ apiBaseUrl });
  results.fire_safety = await ingestCmsFireSafetySignals({ apiBaseUrl });
  results.penalties = await ingestCmsPenaltySignals({ apiBaseUrl });
  console.log(JSON.stringify({ ok: true, source: 'cms_nh', results }, null, 2));
}
