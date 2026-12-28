import axios from 'axios';
import dotenv from 'dotenv';
import { stated, statedNumber, notStated } from './notStated.js';
import { postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
import { readDolV4Response, fetchAllDolPages, withDolRetries } from './dolV4Paging.js';
import { withoutRequest } from './sourceFetchError.js';
dotenv.config();

// OSHA enforcement data via the DOL Open Data API (v4)
// ROUTE STATUS (verified 2026-11-01):
// - The old enforcedata.dol.gov API was decommissioned (DOL retired the
//   enforcement data service on 2026-02-23); every path now answers
//   301 -> https://data.dol.gov/ (the portal homepage, HTML).
// - The Socrata fallback host data.dol.gov no longer serves the Socrata
//   API either: /resource/8emu-7hor.json returns the same portal HTML,
//   and the domain is gone from the Socrata catalog. Both dead routes
//   were removed in this rewrite; nothing here falls back to them.
// - The successor is the DOL Open Data API v4 at apiprod.dol.gov
//   (DOL API User Guide, data.dol.gov, last updated 2024-08-05):
//     GET https://apiprod.dol.gov/v4/get/<agency>/<endpoint>/json
//   with the dataset's api_url from the Datasets catalog
//   (https://apiprod.dol.gov/v4/datasets, no key required there).
//   For OSHA inspections the catalog entry (verified live 2026-11-01)
//   is tablename OSHA_inspection, agency abbreviation OSHA,
//   api_url "inspection", so the data URL is
//     https://apiprod.dol.gov/v4/get/OSHA/inspection/json
// - Auth: a registered API key is a REQUIRED query parameter on every
//   metadata and data request, sent as X-API-KEY (guide, "Parameters").
//   Register at https://dataportal.dol.gov/registration; the key
//   belongs in Atlas's env as DOL_API_KEY. A missing or incorrect key
//   is answered HTTP 401 with a plain-text explanation (verified live
//   2026-11-01 against the exact URL above).
// - Query parameters (guide, "Parameters" / "Conditional Filtering"):
//   limit (default 10, max 10,000 records or 5 MB per request),
//   offset (default 0), fields (comma-separated), sort ("asc"/"desc"),
//   sort_by (field name), and filter_object, a JSON string of
//   {field, operator, value} conditions (operators: eq, neq, gt, lt,
//   in, not_in, like), combinable under {"and": [...]} / {"or": [...]}.
// - The key is read from the environment at call time, never at module
//   load and never hardcoded, so a rotated key needs no code change
//   and tests can stub the environment. It is never written into
//   error messages or logs: errors name the dataset URL (which carries
//   no query string) plus the HTTP status and the API's own detail.
const DOL_OSHA_INSPECTION_URL = 'https://apiprod.dol.gov/v4/get/OSHA/inspection/json';

export function normalizeInspection(inspection) {
  const id = inspection.activity_nr || inspection.inspection_id || '';
  const estabName = stated(inspection.estab_name, inspection.establishment_name);
  const state = inspection.site_state || inspection.state || '';
  const city = inspection.site_city || inspection.city || '';
  const zip = inspection.site_zip || '';
  const openDate = inspection.open_date || inspection.inspection_date || '';
  // Two different dates: the closing conference is a meeting during the
  // inspection; the case closes later, sometimes years later.
  const closeDate = stated(inspection.close_case_date, inspection.close_date);
  const closingConferenceDate = stated(inspection.close_conf_date);
  // The inspection dataset has none of these three, nor a case status. They
  // are blank unless a row really carries them.
  const violationType = stated(inspection.viol_type, inspection.violation_type);
  const penalty = statedNumber(inspection.total_current_penalty, inspection.penalty);
  const gravity = stated(inspection.gravity);
  const caseStatus = stated(inspection.case_status);
  const sic = inspection.sic_code || '';
  const naics = inspection.naics_code || '';

  // Yes when a stated value says so, no only when all three are stated and none
  // does, and otherwise unanswered.
  const severeByStatedValue = penalty > 50000 || gravity === 'High' || violationType === 'Willful';
  const allStated = penalty !== null && gravity !== null && violationType !== null;
  const isSevere = severeByStatedValue || (allStated ? false : null);

  return {
    signal_type: isSevere ? 'severe_workplace_violation' : 'workplace_safety_inspection',
    timestamp: toIsoTimestamp(openDate),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: state ? `us_state_${state}` : 'us_federal',
      city,
      state,
      zip,
    },
    provenance: {
      channel: 'osha',
      source_system: 'osha_enforcement',
      source_url: `https://www.osha.gov/pls/imis/establishment.inspection_detail?id=${id}`,
    },
    payload: {
      external_id: `osha_${id}`,
      activity_nr: id,
      establishment_name: estabName,
      city,
      state,
      zip,
      open_date: openDate,
      close_date: closeDate,
      closing_conference_date: closingConferenceDate,
      violation_type: violationType,
      total_penalty: penalty,
      gravity,
      sic_code: sic,
      naics_code: naics,
      is_severe: isSevere,
      inspection_type: inspection.insp_type || null,
      case_status: caseStatus,
    },
    not_stated_by_source: notStated({
      establishment_name: estabName, close_date: closeDate, closing_conference_date: closingConferenceDate,
      violation_type: violationType, total_penalty: penalty, gravity, is_severe: isSevere, case_status: caseStatus,
    }),
  };
}

// Build the v4 query parameters for one page of OSHA inspections in a
// state. The state filter uses the guide's filter_object form against
// site_state, the same field both dead routes filtered on.
export function buildInspectionParams({ state = 'WA', limit = 100, offset = 0, apiKey } = {}) {
  return {
    limit,
    offset,
    sort: 'desc',
    sort_by: 'open_date',
    filter_object: JSON.stringify({ field: 'site_state', operator: 'eq', value: state }),
    'X-API-KEY': apiKey,
  };
}

// Default transport: one axios GET, resolving to the parsed JSON body.
// Tests inject a stub httpGet with this same shape
// (url, { params }) -> Promise<payload>; a stub that throws an
// axios-shaped error ({ response: { status, data } }) exercises the
// failure path exactly as a real HTTP error would.
async function defaultHttpGet(url, { params } = {}) {
  const response = await axios.get(url, {
    params,
    timeout: 30000,
    headers: { Accept: 'application/json' },
  });
  return response.data;
}

// Filtered v4 draws page to an empty page, and DOL's empty page past the last
// row is an HTTP 204 with no body: readDolV4Response turns only that into an
// empty page. The scheduled draw above keeps its own getter unchanged.
async function filteredHttpGet(url, { params } = {}) {
  const response = await axios.get(url, {
    params,
    timeout: 30000,
    headers: { Accept: 'application/json' },
  });
  return readDolV4Response(response);
}

// Extract the record array from a v4 payload. Returns null when the
// payload is not inspection data at all (e.g. an HTML error page, or an
// envelope whose shape this adapter does not recognise), so an
// unexpected response is treated as a failure instead of being
// silently mapped to zero records. The recognised object envelopes
// are a tolerance, NOT a verified fact: the datasets catalog endpoint
// answers under a named key ({"datasets": [...], "meta": {...}}), but
// the data endpoint's exact envelope could not be verified without a
// key (the metadata endpoint requires one). First live run with data
// settles it; an unrecognised shape fails loudly below and names the
// keys it actually saw.
const RECORD_ARRAY_KEYS = ['OSHA_inspection', 'data', 'records', 'results', 'inspection'];

export function extractInspectionRecords(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && typeof payload === 'object') {
    for (const key of RECORD_ARRAY_KEYS) {
      if (Array.isArray(payload[key])) return payload[key];
    }
  }
  return null;
}

function payloadShape(payload) {
  if (Array.isArray(payload)) return 'array';
  if (payload && typeof payload === 'object') return `object keys=[${Object.keys(payload).join(',')}]`;
  return typeof payload;
}

// Surface the API's own error detail, as the CourtListener repair did:
// axios's generic message ("Request failed with status code 401")
// hides the cause DOL states in its response body. The dataset URL
// printed here carries no query string, so the API key (a query
// parameter) can never leak into an error or a log line.
function dolRequestError(error) {
  const status = error?.response?.status ?? null;
  const body = error?.response?.data;
  const detail = typeof body === 'string'
    ? body
    : body?.error || body?.detail || body?.message || error?.message || String(error);
  const wrapped = new Error(
    `osha_dol_request_failed url=${DOL_OSHA_INSPECTION_URL}` +
    `${status ? ` status=${status}` : ''}` +
    ` detail=${String(detail).slice(0, 300)}`
  );
  wrapped.status = status;
  wrapped.cause = withoutRequest(error);
  return wrapped;
}

export async function fetchInspections(options = {}) {
  const rows = await fetchInspectionRows(options);
  return splitOshaInspections(rows).postable.map(normalizeInspection);
}

export async function fetchInspectionRows({ state = 'WA', limit = 100, offset = 0, httpGet = defaultHttpGet } = {}) {
  // Fail before any request when the key is absent: the API answers
  // unauthenticated calls with a guaranteed 401, and a credential
  // block must read as a failure in the run receipts (the scheduler
  // records a thrown adapter error as outcome "failed"), never as a
  // silent zero.
  const apiKey = process.env.DOL_API_KEY;
  if (!apiKey) {
    throw new Error(
      'osha_dol_request_failed: DOL_API_KEY is not set. The DOL Open Data API requires a ' +
      'registered API key as the X-API-KEY query parameter (register at ' +
      'https://dataportal.dol.gov/registration); refusing to issue a request that would ' +
      'fail with HTTP 401.'
    );
  }

  let payload;
  try {
    payload = await httpGet(DOL_OSHA_INSPECTION_URL, {
      params: buildInspectionParams({ state, limit, offset, apiKey }),
    });
  } catch (e) {
    throw dolRequestError(e);
  }

  const results = extractInspectionRecords(payload);
  if (results === null) {
    throw new Error(
      `osha_dol_unexpected_payload: response from ${DOL_OSHA_INSPECTION_URL} was not ` +
      `inspection data (payload shape: ${payloadShape(payload)}). Refusing to map an ` +
      'unrecognised payload to zero records.'
    );
  }
  return results;
}

// --- Filtered full draws (inspection and violation datasets) ----------
// For runs that need every row of a set rather than the scheduled
// newest-100 draw. Same key placement and loud failures as above.
// Catalog facts (apiprod.dol.gov/v4/datasets, read 2026-12-19):
//   OSHA_inspection  id 10334  api_url "inspection"  daily
//   OSHA_violation   id 10338  api_url "violation"   daily
// The inspection dataset has NO penalty or violation-type field (its 36
// fields end at close_case_date and load_dt), so normalizeInspection leaves
// total_penalty blank on v4 data. Penalties and violation types
// live in OSHA_violation (current_penalty, initial_penalty, viol_type,
// gravity), keyed by activity_nr.
export const DOL_OSHA_DATASET_URLS = Object.freeze({
  inspection: DOL_OSHA_INSPECTION_URL,
  violation: 'https://apiprod.dol.gov/v4/get/OSHA/violation/json',
});

export function buildOshaQueryParams({
  filter = null, fields = null, limit = 10000, offset = 0, sortBy = 'activity_nr', sort = 'asc', apiKey,
} = {}) {
  const params = { limit, offset, sort, sort_by: sortBy };
  if (filter) params.filter_object = JSON.stringify(filter);
  if (fields && fields.length) params.fields = fields.join(',');
  params['X-API-KEY'] = apiKey;
  return params;
}

const OSHA_RECORD_KEYS = {
  inspection: RECORD_ARRAY_KEYS,
  violation: ['OSHA_violation', 'data', 'records', 'results', 'violation'],
};

export async function fetchOshaFilteredRecords({
  dataset = 'inspection', filter = null, fields = null, limit = 10000, offset = 0,
  sortBy = 'activity_nr', sort = 'asc', httpGet = filteredHttpGet,
} = {}) {
  const url = DOL_OSHA_DATASET_URLS[dataset];
  if (!url) throw new Error(`osha_dol_unknown_dataset: ${dataset}`);
  const apiKey = process.env.DOL_API_KEY;
  if (!apiKey) {
    throw new Error(
      'osha_dol_request_failed: DOL_API_KEY is not set. The DOL Open Data API requires a ' +
      'registered API key as the X-API-KEY query parameter; refusing to issue a request ' +
      'that would fail with HTTP 401.'
    );
  }
  let payload;
  try {
    payload = await httpGet(url, { params: buildOshaQueryParams({ filter, fields, limit, offset, sortBy, sort, apiKey }) });
  } catch (error) {
    const status = error?.response?.status ?? null;
    const body = error?.response?.data;
    const detail = typeof body === 'string'
      ? body
      : body?.error || body?.detail || body?.message || error?.message || String(error);
    const wrapped = new Error(
      `osha_dol_request_failed url=${url}${status ? ` status=${status}` : ''} detail=${String(detail).slice(0, 300)}`
    );
    wrapped.status = status;
    wrapped.cause = withoutRequest(error);
    throw wrapped;
  }
  let results = null;
  if (Array.isArray(payload)) results = payload;
  else if (payload && typeof payload === 'object') {
    for (const key of OSHA_RECORD_KEYS[dataset]) {
      if (Array.isArray(payload[key])) { results = payload[key]; break; }
    }
  }
  if (results === null) {
    throw new Error(
      `osha_dol_unexpected_payload: response from ${url} was not ${dataset} data ` +
      `(payload shape: ${payloadShape(payload)}). Refusing to map an unrecognised payload to zero records.`
    );
  }
  return results;
}

// Hold, don't post, an inspection whose open date can't stand as its
// event time: no open_date, one that isn't a date, or one after DOL's own
// load_dt for the row (the same holds as the WHD adapter). The check is
// against the source's load date, never the clock. A held inspection is
// listed back by activity number and reason; a good inspection normalizes
// exactly as before, so records already stored keep their identity.
export function oshaSourceDateHold(inspection) {
  const used = inspection?.open_date || inspection?.inspection_date || '';
  if (!used) return 'source_date_missing';
  const eventMs = new Date(used).getTime();
  if (Number.isNaN(eventMs)) return 'source_date_invalid';
  const loadMs = inspection?.load_dt ? new Date(inspection.load_dt).getTime() : NaN;
  if (Number.isFinite(loadMs) && eventMs > loadMs) return 'source_date_after_load';
  return null;
}

export function splitOshaInspections(rows) {
  const postable = [];
  const held = [];
  for (const row of rows || []) {
    const reason = oshaSourceDateHold(row);
    if (reason) {
      held.push({
        activity_nr: row?.activity_nr ?? null,
        reason,
        open_date: row?.open_date ?? null,
        load_dt: row?.load_dt ?? null,
      });
    } else {
      postable.push(row);
    }
  }
  return { postable, held };
}

// Every inspection DOL holds for one state, not the newest 100: pages the
// whole site_state set in activity_nr order until DOL answers an empty
// page (fetchAllDolPages refuses to truncate). activity_nr is unique per
// inspection, so the order is stable across pages.
export async function fetchAllStateInspections({ state = 'WA', fetchPage = fetchOshaFilteredRecords, retry = {}, onPage = null } = {}) {
  const filter = { field: 'site_state', operator: 'eq', value: state };
  const result = await fetchAllDolPages(
    ({ limit, offset }) => withDolRetries(
      () => fetchPage({ dataset: 'inspection', filter, limit, offset, sortBy: 'activity_nr', sort: 'asc' }),
      retry,
    ),
    { pageSize: 10000, maxPages: 500, onPage },
  );
  return { ...result, filter };
}

// The full state draw posted in batches. Scheduled runs keep the
// newest-100 draw (ingestOshaSignals); this is the history fill.
export async function ingestOshaStateHistory({
  state = 'WA', apiBaseUrl, fetchPage, post = postSignalsToAtlas, batchSize = 500, dryRun = false, onPage = null,
} = {}) {
  const drawn = await fetchAllStateInspections({ state, fetchPage, onPage });
  const { postable, held } = splitOshaInspections(drawn.records);
  const signals = postable.map(normalizeInspection);
  let posted = 0;
  const postReceipts = [];
  if (!dryRun) {
    for (let i = 0; i < signals.length; i += batchSize) {
      postReceipts.push(await post({
        sourceId: 'osha_inspections',
        jurisdictionId: `us_state_${state}`,
        moduleHint: 'workplace_safety',
        signals: signals.slice(i, i + batchSize),
        apiBaseUrl,
      }));
      posted += Math.min(batchSize, signals.length - i);
    }
  }
  return {
    ...(dryRun ? {} : combineIngestReceipts(postReceipts)),
    ...(!dryRun && !signals.length ? { status: 'source_empty' } : {}),
    state,
    filter: drawn.filter,
    pages: drawn.pages.length,
    rows_drawn: drawn.total,
    held_count: held.length,
    held,
    signals_built: signals.length,
    signals_posted: posted,
    dry_run: dryRun,
  };
}

// --- OSHA citations (OSHA_violation) as their own records ----------------
// The inspection table carries no penalty; citations and penalties live in
// OSHA_violation, one row per citation item, keyed by activity_nr +
// citation_id. That table has no state field, so a state's citations are
// drawn by its inspections' activity numbers, 100 per request (keeps the
// address short), each batch paged to an empty page. Every field is kept
// as DOL publishes it: no severity label is derived. delete_flag "X" means
// DOL marks the citation deleted; the record keeps the flag.
// Event time = issuance_date (the date the citation was issued). The same
// source-date holds apply: missing, not a date, or after DOL's load_dt.
export const OSHA_CITATION_SOURCE_ID = 'osha_violations';

export function oshaCitationDateHold(row) {
  const used = row?.issuance_date || '';
  if (!used) return 'source_date_missing';
  const eventMs = new Date(used).getTime();
  if (Number.isNaN(eventMs)) return 'source_date_invalid';
  const loadMs = row?.load_dt ? new Date(row.load_dt).getTime() : NaN;
  if (Number.isFinite(loadMs) && eventMs > loadMs) return 'source_date_after_load';
  return null;
}

export function normalizeCitation(row, { state }) {
  const activity = row.activity_nr ?? '';
  const citation = row.citation_id ?? '';
  return {
    signal_type: 'osha_citation',
    timestamp: toIsoTimestamp(row.issuance_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: state ? `us_state_${state}` : 'us_federal',
      state: state || '',
    },
    provenance: {
      channel: 'osha',
      source_system: 'osha_enforcement',
      source_url: `https://www.osha.gov/pls/imis/establishment.inspection_detail?id=${activity}`,
    },
    payload: {
      external_id: `osha_citation_${activity}_${citation}`,
      activity_nr: activity,
      citation_id: citation,
      issuance_date: row.issuance_date ?? null,
      state_of_inspection: state || '',
      deleted_by_dol: row.delete_flag === 'X',
      dol_row: row,
    },
  };
}

export async function fetchCitationsForInspections(activityNrs, {
  fetchPage = fetchOshaFilteredRecords, batchSize = 100, retry = {}, onBatch = null,
} = {}) {
  const rows = new Map();
  const ids = [...new Set((activityNrs || []).map((v) => Number(v)).filter((v) => Number.isSafeInteger(v)))].sort((a, b) => a - b);
  for (let i = 0; i < ids.length; i += batchSize) {
    const batch = ids.slice(i, i + batchSize);
    const filter = { field: 'activity_nr', operator: 'in', value: batch };
    const res = await fetchAllDolPages(
      ({ limit, offset }) => withDolRetries(
        () => fetchPage({ dataset: 'violation', filter, limit, offset, sortBy: 'citation_id', sort: 'asc' }),
        retry,
      ),
      { pageSize: 10000, maxPages: 500 },
    );
    for (const r of res.records) rows.set(`${r.activity_nr}|${r.citation_id}`, r);
    if (onBatch) onBatch({ batch: i / batchSize + 1, inspections: batch.length, rows: res.total });
  }
  return [...rows.values()];
}

export async function ingestOshaCitationHistory({
  state = 'WA', activityNrs = null, apiBaseUrl, fetchPage, post = postSignalsToAtlas,
  postBatchSize = 500, dryRun = false, onBatch = null,
} = {}) {
  let ids = activityNrs;
  if (!ids) {
    const drawn = await fetchAllStateInspections({ state, fetchPage });
    ids = drawn.records.map((r) => r.activity_nr);
  }
  const rows = await fetchCitationsForInspections(ids, { fetchPage, onBatch });
  const postable = [];
  const held = [];
  for (const row of rows) {
    const reason = oshaCitationDateHold(row);
    if (reason) held.push({ activity_nr: row.activity_nr ?? null, citation_id: row.citation_id ?? null, reason, issuance_date: row.issuance_date ?? null, load_dt: row.load_dt ?? null });
    else postable.push(row);
  }
  const signals = postable.map((row) => normalizeCitation(row, { state }));
  let posted = 0;
  const postReceipts = [];
  if (!dryRun) {
    for (let i = 0; i < signals.length; i += postBatchSize) {
      postReceipts.push(await post({
        sourceId: OSHA_CITATION_SOURCE_ID,
        jurisdictionId: `us_state_${state}`,
        moduleHint: 'workplace_safety',
        signals: signals.slice(i, i + postBatchSize),
        apiBaseUrl,
      }));
      posted += Math.min(postBatchSize, signals.length - i);
    }
  }
  return {
    ...(dryRun ? {} : combineIngestReceipts(postReceipts)),
    ...(!dryRun && !signals.length ? { status: 'source_empty' } : {}),
    state,
    inspections_asked: ids.length,
    citation_rows: rows.length,
    held_count: held.length,
    held,
    signals_built: signals.length,
    signals_posted: posted,
    dry_run: dryRun,
  };
}

export async function ingestOshaSignals({ state = 'WA', apiBaseUrl, httpGet } = {}) {
  const rows = await fetchInspectionRows({ state, httpGet });
  const { postable, held } = splitOshaInspections(rows);
  const signals = postable.map(normalizeInspection);
  if (!signals.length) {
    return {
      accepted: true,
      ingested_count: 0,
      held_count: held.length,
      held,
      note: rows.length ? 'Every OSHA inspection returned was held for its source dates' : 'No OSHA inspections returned',
    };
  }
  const result = await postSignalsToAtlas({
    sourceId: 'osha_inspections',
    jurisdictionId: `us_state_${state}`,
    moduleHint: 'workplace_safety',
    signals,
    apiBaseUrl,
  });
  return { ...result, held_count: held.length, held };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const state = process.argv[2] || 'WA';
  const history = process.argv.includes('--all');
  const citations = process.argv.includes('--citations');
  const dryRun = process.argv.includes('--dry-run');
  console.log(`Fetching ${history ? 'every' : 'the newest'} OSHA inspection${history ? '' : 's'} for ${state}${dryRun ? ' (dry run, nothing posted)' : ''}...`);
  const result = citations
    ? await ingestOshaCitationHistory({ state, dryRun, onBatch: ({ batch, rows }) => { if (batch % 50 === 0) console.log(`  batch ${batch} rows ${rows}`); } })
    : history
    ? await ingestOshaStateHistory({ state, dryRun, onPage: ({ offset, count, total }) => console.log(`  offset ${offset} rows ${count} total ${total}`) })
    : await ingestOshaSignals({ state });
  console.log(JSON.stringify({ ok: true, source: 'osha', state, result }, null, 2));
}
