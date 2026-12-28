import axios from 'axios';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { notStated, stated } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
import { daysAgo, recentWholeReading, saveWholeReading } from './weeklyReading.js';

// Rules and proposed rules from the Federal Register, the official daily
// record. It carries what the Regulations.gov list leaves out: the effective
// date, the comment deadline and the parts of the federal code that change.
const SOURCE_URL = 'https://www.federalregister.gov/api/v1/documents.json';
const STREAM_ID = 'regulations_gov';
const PAGE_SIZE = 1000;
// The search never shows more than 10,000 documents for one question.
const MAX_PAGES = 10;
const FIELDS = [
  'document_number', 'type', 'title', 'abstract', 'action', 'agencies', 'publication_date', 'effective_on',
  'comments_close_on', 'dates', 'docket_ids', 'cfr_references', 'regulation_id_numbers', 'regulations_dot_gov_info',
  'citation', 'correction_of', 'html_url',
];

export function normalizeFederalRegisterDocument(doc) {
  if (!doc?.document_number) throw new Error('federal_register_document_without_number');
  // A department and its office are both listed; the office comes last.
  const agencies = (doc.agencies ?? []).map((agency) => stated(agency.name, agency.raw_name)).filter(Boolean);
  const said = {
    effective_date: stated(doc.effective_on),
    comment_end_date: stated(doc.comments_close_on),
    docket_ids: (doc.docket_ids ?? []).length ? doc.docket_ids : null,
    code_parts: (doc.cfr_references ?? []).length ? doc.cfr_references.map(({ title, part }) => (part ? `${title} CFR ${part}` : `${title} CFR`)) : null,
    abstract: stated(doc.abstract),
    action: stated(doc.action),
    dates_as_printed: stated(doc.dates),
  };
  return {
    signal_type: 'federal_rulemaking',
    timestamp: toIsoTimestamp(doc.publication_date),
    spacetime: { region: 'us_federal', jurisdiction: 'us_federal', agency: agencies.at(-1) ?? null },
    provenance: { channel: 'federal_register', source_system: 'federal_register_api', source_url: doc.html_url },
    payload: {
      external_id: `fr_${doc.document_number}`,
      document_number: doc.document_number,
      citation: stated(doc.citation),
      document_type: doc.type,
      title: stated(doc.title),
      agencies,
      publication_date: doc.publication_date,
      ...said,
      regulation_id_numbers: doc.regulation_id_numbers ?? [],
      regulations_gov_document_id: stated(doc.regulations_dot_gov_info?.document_id),
      correction_of: stated(doc.correction_of),
      source_url: doc.html_url,
    },
    not_stated_by_source: notStated(said),
  };
}

async function defaultHttpGet(url) {
  return (await axios.get(url, { timeout: 90000 })).data;
}

// Every rule and proposed rule published from `since` on. The Federal Register
// says how many there are; reading fewer is an error, not a shorter list.
export async function fetchFederalRules(since, { httpGet = defaultHttpGet, pageSize = PAGE_SIZE } = {}) {
  const byNumber = new Map();
  for (let page = 1; page <= MAX_PAGES; page += 1) {
    const query = new URLSearchParams([
      ['per_page', pageSize], ['page', page], ['order', 'oldest'], ['conditions[publication_date][gte]', since],
      ['conditions[type][]', 'RULE'], ['conditions[type][]', 'PRORULE'], ...FIELDS.map((field) => ['fields[]', field]),
    ]);
    const answer = await httpGet(`${SOURCE_URL}?${query}`);
    if (!Number.isFinite(answer?.count)) throw new SourceFetchError('federal_register', 'the answer did not say how many documents there are');
    for (const doc of answer.results ?? []) byNumber.set(doc.document_number, doc);
    if (page >= (answer.total_pages ?? 0)) {
      if (byNumber.size < answer.count) throw new SourceFetchError('federal_register', `${answer.count} documents are listed and ${byNumber.size} were read`);
      return [...byNumber.values()];
    }
  }
  throw new SourceFetchError('federal_register', `more than ${MAX_PAGES} pages since ${since}`);
}

// Every day: the last 30 days. Once a week: everything since `coverageSince`,
// because a document's links and dates can be corrected after it is published.
export async function ingestFederalRules({ coverageSince = '2026-01-01', now = new Date(), resumeStore = null, read = fetchFederalRules, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const wholeReading = !await recentWholeReading(resumeStore, STREAM_ID, { now, since: coverageSince });
  const since = wholeReading ? coverageSince : daysAgo(now, 30);
  const documents = await read(since);
  const receipt = await post({
    sourceId: 'regulations_gov', jurisdictionId: 'us_federal', moduleHint: 'regulatory',
    signals: documents.map(normalizeFederalRegisterDocument), apiBaseUrl,
  });
  if (wholeReading && isFullyStored(receipt)) await saveWholeReading(resumeStore, STREAM_ID, { now, since, records: documents.length });
  return { ...receipt, source_count: documents.length, published_since: since };
}

// Scheduler entry point.
export async function runScheduledFederalRules(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestFederalRules({ ...args, resumeStore: supabaseResumeStore(supabase) });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log(JSON.stringify({ ok: true, source: 'federal_register', result: await runScheduledFederalRules() }, null, 2));
}
