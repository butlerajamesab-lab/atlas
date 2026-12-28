import axios from 'axios';
import dotenv from 'dotenv';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { isBlank, stated } from './notStated.js';
import { daysAgo, recentWholeReading, saveWholeReading } from './weeklyReading.js';
dotenv.config();

// Canonical server declared by the CFPB ccdb5-api OpenAPI contract.
const CFPB_API_URL = process.env.CFPB_API_URL || 'https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/';
const CFPB_PAGE_SIZE = 1000;

export function normalizeComplaint(complaint) {
  const id = complaint.complaint_id || complaint._id || complaint.id || '';
  if (!id) throw new Error('cfpb_complaint_id_required');
  const product = complaint.product || '';
  const subProduct = complaint.sub_product || '';
  const issue = complaint.issue || '';
  const company = stated(complaint.company);
  const state = complaint.state || '';
  const dateReceived = complaint.date_received || complaint.created_date || '';
  const timely = complaint.timely || '';
  const response = complaint.company_response || '';

  return {
    signal_type: 'consumer_complaint',
    timestamp: toIsoTimestamp(dateReceived),
    spacetime: {
      region: state ? `us_state_${String(state).toLowerCase()}` : 'us_federal',
      jurisdiction: state ? `us_state_${String(state).toLowerCase()}` : 'us_federal',
      state,
      zip: complaint.zip_code || null,
    },
    provenance: {
      channel: 'cfpb',
      source_system: 'cfpb_complaints_database',
      source_url: `https://www.consumerfinance.gov/data-research/consumer-complaints/search/detail/${id}`,
    },
    payload: {
      external_id: `cfpb_${id}`,
      complaint_id: id,
      product,
      sub_product: subProduct,
      issue,
      sub_issue: complaint.sub_issue || null,
      company,
      company_response: response,
      state,
      zip_code: complaint.zip_code || null,
      date_received: dateReceived,
      date_sent_to_company: complaint.date_sent_to_company || null,
      submitted_via: complaint.submitted_via || null,
      timely_response: isBlank(timely) ? null : timely === 'Yes',
      company_public_response: complaint.company_public_response || null,
      tags: complaint.tags || null,
      disclaimer: 'A published consumer complaint is not by itself evidence of wrongdoing.',
    },
  };
}

const STREAM_ID = 'cfpb_complaints';
const DAYS_REREAD = 90;
const MAX_PAGES = 100;

async function defaultHttpGet(params) {
  const response = await axios.get(CFPB_API_URL, { params, timeout: 90000, headers: { Accept: 'application/json' } });
  return response.data;
}

// Every complaint the CFPB lists for one question, page by page, following the
// source's own page marks. It must end with as many complaints as the source
// says there are; fewer is an error, not a shorter list.
export async function fetchComplaints(question, { httpGet = defaultHttpGet, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), tries = 3 } = {}) {
  const byId = new Map();
  let after = null;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const params = { ...question, size: CFPB_PAGE_SIZE, sort: 'created_date_desc', no_aggs: true, ...(after ? { frm: page * CFPB_PAGE_SIZE, search_after: after } : {}) };
    let data;
    for (let attempt = 1; ; attempt += 1) {
      try { data = await httpGet(params); break; } catch (error) {
        const status = error?.response?.status;
        if (attempt >= tries || (status && status < 500 && status !== 429)) throw new Error(`cfpb_request_failed: ${error.message}`);
        await sleep(attempt * 20000);
      }
    }
    const hits = data?.hits?.hits;
    const listed = data?.hits?.total?.value;
    if (!Array.isArray(hits) || !Number.isFinite(listed)) throw new Error('cfpb_unexpected_response_shape: no list of complaints');
    for (const hit of hits) byId.set(String(hit._source.complaint_id), hit._source);
    if (hits.length < CFPB_PAGE_SIZE) {
      if (byId.size < listed) throw new Error(`cfpb_reading_cut_short: the CFPB lists ${listed} complaints and ${byId.size} were read`);
      return [...byId.values()];
    }
    after = hits.at(-1).sort.join('_');
  }
  throw new Error(`cfpb_reading_cut_short: more than ${MAX_PAGES} pages`);
}

// Mortgage complaints, once a week: every one from Washington, and every
// state's from the last 90 days, read again because the company's answer
// arrives weeks after the complaint is published.
export async function ingestCfpbMortgageComplaints({ now = new Date(), resumeStore = null, read = fetchComplaints, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const recent = await recentWholeReading(resumeStore, STREAM_ID, { now });
  if (recent) {
    return { accepted: true, ingested_count: 0, source_count: 0, nothing_new: `mortgage complaints were read in full on ${String(recent.window_started_at).slice(0, 10)}; they are read once a week` };
  }
  const since = daysAgo(now, DAYS_REREAD);
  const byId = new Map();
  for (const question of [{ product: 'Mortgage', state: 'WA' }, { product: 'Mortgage', date_received_min: since }]) {
    for (const complaint of await read(question)) byId.set(String(complaint.complaint_id), complaint);
  }
  const receipt = await post({
    sourceId: 'cfpb_complaints', jurisdictionId: 'us_federal', moduleHint: 'consumer_protection',
    signals: [...byId.values()].map(normalizeComplaint), apiBaseUrl,
  });
  if (isFullyStored(receipt)) await saveWholeReading(resumeStore, STREAM_ID, { now, since, records: byId.size });
  return { ...receipt, source_count: byId.size, all_states_since: since };
}

// Scheduler entry point.
export async function runScheduledCfpbComplaints(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestCfpbMortgageComplaints({ ...args, resumeStore: supabaseResumeStore(supabase) });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log(JSON.stringify({ ok: true, source: 'cfpb', result: await runScheduledCfpbComplaints() }, null, 2));
}
