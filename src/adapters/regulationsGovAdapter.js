import axios from 'axios';
import { readFileSync } from 'node:fs';
import dotenv from 'dotenv';
import { stated, statedNumber, notStated } from './notStated.js';
import { postSignalsToAtlas, sourceUrlFrom, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
dotenv.config();

const REGULATIONS_API_BASE = 'https://api.regulations.gov/v4';
const REGULATIONS_API_KEY = process.env.REGULATIONS_GOV_API_KEY || '';

function apiHeaders() {
  return REGULATIONS_API_KEY
    ? { 'X-Api-Key': REGULATIONS_API_KEY, Accept: 'application/json' }
    : { Accept: 'application/json' };
}

export function normalizeDocument(doc) {
  const attrs = doc.attributes || doc;
  const id = doc.id || attrs.documentId || attrs.objectId;
  const title = stated(attrs.title);
  const agencyId = stated(attrs.agencyId, attrs.agency_id);
  const documentType = stated(attrs.documentType, attrs.document_type);
  const postedDate = attrs.postedDate || attrs.posted_date;
  const docketId = attrs.docketId || attrs.docket_id || null;
  // The list this pull reads has no comment count; only the single-document
  // page does. Until that is read, the count is blank, not 0.
  const commentCount = statedNumber(attrs.numberOfCommentsReceived);
  const withdrawn = stated(attrs.withdrawn);

  return {
    signal_type: 'federal_rulemaking',
    timestamp: toIsoTimestamp(postedDate),
    spacetime: {
      region: 'us_federal',
      jurisdiction: 'us_federal',
      agency: agencyId,
    },
    provenance: {
      channel: 'regulations_gov',
      source_system: 'regulations_gov_api',
      source_url: `https://www.regulations.gov/document/${id}`,
    },
    payload: {
      external_id: `regsgov_${id}`,
      document_id: id,
      title,
      agency_id: agencyId,
      document_type: documentType,
      docket_id: docketId,
      posted_date: postedDate,
      comment_count: commentCount,
      comment_start_date: attrs.commentStartDate || null,
      comment_end_date: attrs.commentEndDate || null,
      withdrawn,
      source_url: `https://www.regulations.gov/document/${id}`,
    },
    not_stated_by_source: notStated({
      title, agency_id: agencyId, document_type: documentType, docket_id: docketId,
      comment_count: commentCount, withdrawn,
    }),
  };
}

export async function fetchRecentDocuments({ agency = null, documentType = 'Rule', limit = 100, page = 1 } = {}) {
  if (!REGULATIONS_API_KEY) {
    throw new Error('regulations_gov_credentials_missing: REGULATIONS_GOV_API_KEY is required');
  }

  const params = {
    'filter[documentType]': documentType,
    'page[size]': Math.min(limit, 250),
    'page[number]': page,
    sort: '-postedDate',
  };
  if (agency) params['filter[agencyId]'] = agency;

  const response = await axios.get(`${REGULATIONS_API_BASE}/documents`, {
    params,
    headers: apiHeaders(),
    timeout: 30000,
  });

  return (response.data?.data || []).map(normalizeDocument);
}

export async function ingestRegulationsSignals({ agency = null, documentType = 'Rule', limit = 100, apiBaseUrl } = {}) {
  const signals = await fetchRecentDocuments({ agency, documentType, limit });
  if (!signals.length) {
    return { accepted: true, status: 'source_empty', ingested_count: 0, note: 'Regulations.gov API returned an empty documents array' };
  }
  return postSignalsToAtlas({
    sourceId: 'regulations_gov',
    jurisdictionId: 'us_federal',
    moduleHint: 'regulatory',
    signals,
    apiBaseUrl,
  });
}

// ---------------------------------------------------------------------------
// Docket comments filed by organizations (Atlas data-pulls plan, Dec 20 2026).
// One record per public comment whose filer typed an organization. The comment
// text and every personal field (names, email, phone, address, submitter rep)
// are never read into the record. A comment filed as an individual is counted
// in the run summary and not stored.
// ---------------------------------------------------------------------------
export const REGS_COMMENTS_SOURCE_ID = 'regulations_gov_comments';
const REGS_COMMENT_INDEX_URL = new URL('../reference/regsDocketCommentIndex.json', import.meta.url);

// Typed values that say "no organization" rather than naming one.
const NOT_AN_ORGANIZATION = /^(n\/?a|none|self|myself|me|individual|private|private citizen|citizen|concerned citizen|retired|retiree|na|no|-|\.|unknown|anonymous|personal|family|family member)$/i;
const INDIVIDUAL_CATEGORY = /individual|citizen|anonymous/i;

function cleanText(v) {
  return typeof v === 'string' ? v.replace(/\s+/g, ' ').trim() : '';
}

// Why a comment is not stored as an organization filing, or null if it is.
export function regsCommentSkipReason(attrs) {
  const org = cleanText(attrs.organization);
  if (!org) return 'no_organization_typed';
  if (NOT_AN_ORGANIZATION.test(org)) return 'organization_field_says_none';
  if (INDIVIDUAL_CATEGORY.test(cleanText(attrs.category))) return 'filed_as_individual';
  const person = [cleanText(attrs.firstName), cleanText(attrs.lastName)].filter(Boolean).join(' ');
  if (person && org.toLowerCase() === person.toLowerCase()) return 'organization_is_filer_name';
  return null;
}

export function regsCommentDateHold(attrs, { now = new Date() } = {}) {
  const raw = attrs.postedDate;
  if (!raw) return 'source_date_missing';
  const t = Date.parse(raw);
  if (Number.isNaN(t)) return 'source_date_invalid';
  if (t > now.getTime()) return 'source_date_after_fetch';
  return null;
}

export function normalizeRegsComment(doc) {
  const a = doc.attributes || {};
  const id = doc.id;
  const url = `https://www.regulations.gov/comment/${id}`;
  return {
    signal_type: 'regulations_gov_comment',
    timestamp: toIsoTimestamp(a.postedDate),
    spacetime: {
      region: 'us_federal',
      jurisdiction: 'us_federal',
      agency: a.agencyId || null,
    },
    provenance: {
      channel: 'regulations_gov',
      source_system: 'regulations_gov_api_v4_comments',
      source_url: url,
      api_request: `https://api.regulations.gov/v4/comments/${id}`,
    },
    payload: {
      external_id: `regsgov_comment_${id}`,
      record_id: id,
      document_id: id,
      docket_id: a.docketId || null,
      agency_id: a.agencyId || null,
      comment_on_document_id: a.commentOnDocumentId || null,
      organization: cleanText(a.organization),
      category: a.category || null,
      gov_agency: a.govAgency || null,
      gov_agency_type: a.govAgencyType || null,
      state_province_region: a.stateProvinceRegion || null,
      country: a.country || null,
      event_date: a.postedDate ? String(a.postedDate).slice(0, 10) : null,
      posted_date: a.postedDate || null,
      receive_date: a.receiveDate || null,
      document_type: a.documentType || null,
      subtype: a.subtype || null,
      tracking_number: a.trackingNbr || null,
      withdrawn: Boolean(a.withdrawn),
      page_count: a.pageCount ?? null,
      duplicate_comments: a.duplicateComments ?? null,
      organization_meaning: 'the organization the filer typed on the comment form, as Regulations.gov shows it; not checked against any registry',
      source_url: url,
    },
  };
}

export function readRegsCommentIndex(path = REGS_COMMENT_INDEX_URL) {
  const ref = JSON.parse(readFileSync(path, 'utf8'));
  const ids = [];
  for (const d of ref.dockets) {
    for (const n of d.comment_number_suffixes) ids.push(`${d.docket_id}-${String(n).padStart(d.suffix_width, '0')}`);
  }
  return { ids, source: { file: 'src/reference/regsDocketCommentIndex.json', dockets: ref.dockets.map((d) => ({ docket_id: d.docket_id, listed_at: d.listed_at, comments: d.comment_number_suffixes.length })) } };
}

export function regsCommentSlice(ids, { sliceSize = 500, now = new Date() } = {}) {
  if (!ids.length) return { start: 0, ids: [] };
  const slices = Math.ceil(ids.length / sliceSize);
  const day = Math.floor(now.getTime() / 86400000);
  const start = (day % slices) * sliceSize;
  return { start, ids: ids.slice(start, start + sliceSize) };
}

export async function fetchRegsComment(id, {
  httpGet = async (url) => (await axios.get(url, { headers: apiHeaders(), timeout: 60000 })).data,
  sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  tries = 5,
} = {}) {
  let lastErr;
  for (let t = 0; t < tries; t += 1) {
    try {
      const data = await httpGet(`${REGULATIONS_API_BASE}/comments/${encodeURIComponent(id)}`);
      if (data?.data) return data.data;
      lastErr = new Error(`regulations_gov_unexpected_response_shape: comment ${id} came back without its record`);
      break;
    } catch (err) {
      lastErr = err;
      const status = err?.response?.status;
      if (status === 404) return null;
      if (status && status < 500 && status !== 429) throw err;
      await sleep(status === 429 ? 60000 : 10000 * (t + 1));
    }
  }
  throw lastErr;
}

export async function ingestRegulationsDocketComments({
  ids = null,
  sliceSize = 500,
  now = new Date(),
  fetchComment = fetchRegsComment,
  sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  pauseMs = 3700,
  post = (signals) => postSignalsToAtlas({ sourceId: REGS_COMMENTS_SOURCE_ID, jurisdictionId: 'us_federal', moduleHint: 'regulatory', signals }),
  dryRun = false,
} = {}) {
  let list = ids;
  let sliceStart = 0;
  let listSource = null;
  if (!list) {
    const ref = readRegsCommentIndex();
    listSource = ref.source;
    const slice = regsCommentSlice(ref.ids, { sliceSize, now });
    list = slice.ids;
    sliceStart = slice.start;
  }
  const signals = [];
  const held = [];
  const notFound = [];
  const skipped = {};
  for (let i = 0; i < list.length; i += 1) {
    const id = list[i];
    const doc = await fetchComment(id);
    if (!doc) { notFound.push(id); }
    else {
      const attrs = doc.attributes || {};
      const reason = regsCommentSkipReason(attrs);
      if (reason) skipped[reason] = (skipped[reason] || 0) + 1;
      else {
        const hold = regsCommentDateHold(attrs, { now });
        if (hold) held.push({ record_id: id, reason: hold, posted_date: attrs.postedDate ?? null });
        else signals.push(normalizeRegsComment(doc));
      }
    }
    if (pauseMs && i < list.length - 1) await sleep(pauseMs);
  }
  const summary = {
    list_source: listSource,
    slice_start: sliceStart,
    comments_read: list.length,
    organization_filings: signals.length,
    not_stored_counts: skipped,
    not_found: notFound,
    held_count: held.length,
    held,
  };
  if (dryRun) return { ...summary, dry_run: true, record_ids: signals.map((s) => s.payload.record_id), organizations: signals.map((s) => ({ record_id: s.payload.record_id, organization: s.payload.organization })) };
  if (!signals.length) {
    // Comments no organization sent are left out on purpose, so a slice can
    // hold none to store. That is only shown by comments that were read.
    const read = Object.values(skipped).reduce((n, count) => n + count, 0);
    const answered = read > 0 && !held.length;
    return { ...combineIngestReceipts([]), status: 'source_empty', ...summary, ...(answered ? { nothing_new: `${read} of ${list.length} comments read: none is filed by an organization` } : {}) };
  }
  const result = await post(signals);
  return { ...combineIngestReceipts([result]), ...summary };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // node src/adapters/regulationsGovAdapter.js [agency]
  // node src/adapters/regulationsGovAdapter.js --comments [--ids-file f.json] [--dry-run]
  const argv = process.argv.slice(2);
  if (argv.includes('--comments')) {
    const i = argv.indexOf('--ids-file');
    const ids = i >= 0 ? JSON.parse(readFileSync(argv[i + 1], 'utf8')) : null;
    const result = await ingestRegulationsDocketComments({ ids, dryRun: argv.includes('--dry-run') });
    console.log(JSON.stringify({ ok: true, source: REGS_COMMENTS_SOURCE_ID, ...result }, null, 2));
  } else {
    const agency = argv[0] || null;
    console.log(`Fetching Regulations.gov documents${agency ? ` for ${agency}` : ''}...`);
    const result = await ingestRegulationsSignals({ agency });
    console.log(JSON.stringify({ ok: true, source: 'regulations_gov', agency, result }, null, 2));
  }
}
