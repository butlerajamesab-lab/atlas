import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { stated } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
dotenv.config();

const OPENSECRETS_API_BASE = 'https://www.opensecrets.org/api/';
const OPENSECRETS_API_KEY = process.env.OPENSECRETS_API_KEY || '';

// Federal lobbying filings (Lobbying Disclosure Act), no key needed. The
// service moved from lda.senate.gov to lda.gov with the same paths and filing
// ids. It serves at most 25 filings a page whatever page_size asks for, and
// allows 15 requests a minute without a key (https://lda.gov/api/tos/).
export const LDA_API_BASE = 'https://lda.gov/api/v1';
export const LDA_PAGE_SIZE = 25;
const LDA_REQUEST_SPACING_MS = 4_200;
const DAY_MS = 86_400_000;
const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

function osParams(method, extra = {}) {
  return { method, output: 'json', apikey: OPENSECRETS_API_KEY, ...extra };
}

export function normalizeLobbyingFiling(filing) {
  const registrantName = stated(filing.registrant_name, filing.registrant?.name);
  const clientName = filing.client_name || filing.client?.name || '';
  // A firm reports income from its client; an organization lobbying for itself
  // reports its own expenses. A filing with neither says nothing about money,
  // which is not the same as reporting zero.
  const amountBasis = ['income', 'expenses'].find((field) => filing[field] != null && filing[field] !== '') || null;
  const amount = amountBasis ? parseFloat(filing[amountBasis]) : null;
  const filingDate = filing.dt_posted || filing.filing_date || filing.received || '';
  const filingId = filing.filing_uuid || filing.id || '';
  const registrantId = filing.registrant?.id || filing.registrant_id || filing.registrant_uuid || null;
  const clientId = filing.client?.id || filing.client_id || filing.client_uuid || null;
  const issues = filing.lobbying_activities?.map(a => a.general_issue_code)?.join(', ') || filing.specific_issues || '';

  // The filing's substance lives on its lobbying activities: each
  // carries the lobbyist's own free-text description of the specific
  // activity and the government entities lobbied. Keeping only the
  // general issue codes (TRD, TOR, BAN…) reduces the record to a
  // category label with nothing researchable behind it — preserve
  // the per-activity detail verbatim (length-capped per activity).
  const activityDetails = (filing.lobbying_activities || []).map((activity) => ({
    general_issue_code: activity?.general_issue_code || null,
    general_issue_code_display: activity?.general_issue_code_display || null,
    description: activity?.description ? String(activity.description).slice(0, 4000) : null,
    government_entities: (activity?.government_entities || [])
      .map((entity) => (typeof entity === 'string' ? entity : entity?.name))
      .filter(Boolean),
    foreign_entity_issues: activity?.foreign_entity_issues || null,
    lobbyists: (activity?.lobbyists || []).map(({ lobbyist, covered_position: position, new: isNew }) => ({
      lobbyist_source_id: lobbyist?.id ?? null,
      name: [lobbyist?.first_name, lobbyist?.middle_name, lobbyist?.last_name, lobbyist?.suffix_display].filter(Boolean).join(' '),
      covered_position: position || null, // the government job they held before
      newly_listed: isNew ?? null,
    })),
  }));
  const activityGovernmentEntities = [...new Set(
    activityDetails.flatMap((activity) => activity.government_entities),
  )].sort();

  const isLarge = amount === null ? null : amount > 500000;

  return {
    signal_type: isLarge ? 'large_lobbying_expenditure' : 'lobbying_disclosure',
    timestamp: toIsoTimestamp(filingDate),
    spacetime: {
      region: 'us_federal',
      jurisdiction: 'us_federal',
    },
    provenance: {
      channel: 'senate_lda',
      source_system: 'senate_lobbying_disclosure',
      source_url: filing.filing_document_url || `https://lda.gov/filings/public/filing/${filingId}/print/`,
    },
    payload: {
      external_id: `lda_${filingId}`,
      filing_id: filingId,
      registrant_name: registrantName,
      client_name: clientName,
      amount,
      amount_basis: amountBasis,
      expenses_method: filing.expenses_method_display || null,
      filing_date: filingDate,
      filing_year: filing.filing_year ?? null,
      filing_period: filing.filing_period || null,
      termination_date: filing.termination_date || null,
      registrant_state: filing.registrant?.state || null,
      client_state: filing.client?.state || null,
      client_description: filing.client?.general_description || null,
      client_is_government: filing.client?.client_government_entity ?? null,
      foreign_entities: (filing.foreign_entities || []).map((entity) => ({
        name: entity.name,
        country: entity.country_display || entity.country || null,
        ownership_percentage: entity.ownership_percentage ?? null,
        contribution: entity.contribution ?? null,
      })),
      affiliated_organizations: (filing.affiliated_organizations || []).map((entity) => ({
        name: entity.name,
        state: entity.state || null,
        country: entity.country_display || entity.country || null,
      })),
      issues,
      activity_details: activityDetails,
      is_large: isLarge,
      filing_type: filing.filing_type || filing.type || null,
      filing_type_label: filing.filing_type_display || null,
      government_entities: filing.government_entities?.map(e => e.name)?.join(', ')
        || (activityGovernmentEntities.length ? activityGovernmentEntities.join(', ') : null),
      registrant_source_id: registrantId,
      client_source_id: clientId,
      integrity_identity_gaps: [
        !clientId ? 'missing_exact_client_id' : null,
        !registrantId ? 'missing_exact_registrant_id' : null,
      ].filter(Boolean),
      // Only income is money moving from the client to the registrant. An
      // organization's own expenses would read as a payment to itself.
      integrity_observation: amountBasis === 'income' && clientId && registrantId && amount > 0 && filingDate ? {
        kind: 'lobbying_disclosure',
        transfer_id: `lda_${filingId}`,
        from_entity_id: `senate_lda:client:${clientId}`,
        to_entity_id: `senate_lda:registrant:${registrantId}`,
        from_entity_name: clientName,
        to_entity_name: registrantName,
        amount,
        occurred_at: filingDate,
        purpose_tags: filing.lobbying_activities?.map(a => a.general_issue_code).filter(Boolean) || [],
        jurisdiction_id: 'us_federal',
      } : null,
    },
  };
}

export function normalizeTopDonor(donor, cycle = '2024') {
  const name = donor.donor_name || donor['@attributes']?.org_name || donor.organization || 'Unknown';
  const total = parseFloat(donor.total || donor['@attributes']?.total || 0);
  const pacs = parseFloat(donor.pacs || donor['@attributes']?.pacs || 0);
  const indivs = parseFloat(donor.indivs || donor['@attributes']?.indivs || 0);

  return {
    signal_type: 'top_political_donor',
    timestamp: toIsoTimestamp(`${cycle}-01-01`),
    spacetime: {
      region: 'us_federal',
      jurisdiction: 'us_federal',
    },
    provenance: {
      channel: 'opensecrets',
      source_system: 'center_responsive_politics',
      source_url: `https://www.opensecrets.org/orgs/summary?cycle=${cycle}`,
    },
    payload: {
      external_id: `os_donor_${name.replace(/\s+/g, '_').slice(0, 40)}_${cycle}`,
      organization_name: name,
      total_contributions: total,
      pac_contributions: pacs,
      individual_contributions: indivs,
      cycle,
    },
  };
}

// Reads every filing posted in a window, oldest first, and stores each page as
// it goes. If a run stops partway, what it stored is where the next one starts.
export async function pullLobbyingFilings({
  from,
  to = null,
  fromPage = 1,
  maxPages = 1500,
  apiBaseUrl,
  post = postLobbyingFilings,
  sleep = wait,
  httpGet = (url, params) => getLdaPage(url, params, sleep),
  log = console.log,
} = {}) {
  let page = fromPage;
  let pagesPosted = 0;
  let filingsFetched = 0;
  let apiCount = null;
  let exhausted = false;
  const totals = { ingested_count: 0, replayed_count: 0, records_failed: 0 };

  while (pagesPosted < maxPages) {
    if (page > fromPage) await sleep(LDA_REQUEST_SPACING_MS);
    const params = { filing_dt_posted_after: from, ordering: 'dt_posted', page_size: LDA_PAGE_SIZE, page };
    if (to) params.filing_dt_posted_before = to;
    const data = await httpGet(`${LDA_API_BASE}/filings/`, params);
    if (!Array.isArray(data?.results)) {
      throw new Error(`lda_unrecognised_payload: page ${page} carried no results array, refusing to read it as zero filings`);
    }
    apiCount = data.count ?? apiCount;
    if (data.results.length) {
      const result = await post(data.results.map(normalizeLobbyingFiling), apiBaseUrl);
      for (const key of Object.keys(totals)) totals[key] += result[key] ?? 0;
      filingsFetched += data.results.length;
      pagesPosted += 1;
      log(`[lda] page ${page}: ${data.results.length} filings, new=${result.ingested_count ?? 0} already held=${result.replayed_count ?? 0} failed=${result.records_failed ?? 0}`);
      // Newer pages must not be stored past a gap: the next run starts from
      // the newest filing held and would never come back for what failed.
      if (result.records_failed > 0 || result.partial_completion) break;
    }
    if (!data.next || !data.results.length) { exhausted = true; break; }
    page += 1;
  }

  return {
    source: 'senate_lda',
    window: { from, to },
    api_count: apiCount,
    pages_posted: pagesPosted,
    filings_fetched: filingsFetched,
    ...totals,
    next_page: exhausted ? null : page,
    exhausted,
  };
}

async function getLdaPage(url, params, sleep) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      const { data } = await axios.get(url, { params, timeout: 60_000, headers: { Accept: 'application/json' } });
      return data;
    } catch (e) {
      const status = e.response?.status;
      if (attempt === 3 || (status && status !== 429 && status < 500)) throw new SourceFetchError('senate_lda', e);
      await sleep(Math.min(120, Number(e.response?.headers?.['retry-after']) || 30) * 1000);
    }
  }
}

function postLobbyingFilings(signals, apiBaseUrl) {
  return postSignalsToAtlas({
    sourceId: 'senate_lda',
    jurisdictionId: 'us_federal',
    moduleHint: 'lobbying',
    signals,
    apiBaseUrl,
  });
}

async function newestStoredFilingDate() {
  const { supabase } = await import('../lib/supabaseClient.js');
  const { data, error } = await supabase.from('signal_events').select('timestamp')
    .eq('stream_id', 'open_secrets').order('timestamp', { ascending: false }).limit(1);
  if (error) throw error;
  return data[0]?.timestamp ?? null;
}

export async function fetchTopDonors(cycle = '2024') {
  if (!OPENSECRETS_API_KEY) {
    console.warn('OPENSECRETS_API_KEY not set. Get one free at https://www.opensecrets.org/api/admin/index.php?function=signup');
    return [];
  }
  try {
    const response = await axios.get(OPENSECRETS_API_BASE, {
      params: osParams('getOrgs', { cycle }),
      timeout: 30000,
    });
    const orgs = response.data?.response?.organizations?.organization || [];
    return (Array.isArray(orgs) ? orgs : [orgs]).map((o) => normalizeTopDonor(o, cycle));
  } catch (e) {
    throw new SourceFetchError('opensecrets_donors', e);
  }
}

export async function ingestOpenSecretsSignals({ apiBaseUrl, readNewest = newestStoredFilingDate, ...options } = {}) {
  // The currently registered canonical stream is the public federal LDA feed:
  // streams.stream_id=open_secrets, source_id=senate_lda, module_hint=lobbying.
  // Do not mix OpenSecrets donor records into that source identity. A separate
  // registered stream is required before donor records may be persisted.
  //
  // Each run starts two days before the newest filing held, so a run that
  // failed or was missed leaves no gap behind it.
  const newest = await readNewest();
  const start = newest ? new Date(newest).getTime() - 2 * DAY_MS : Date.now() - 90 * DAY_MS;
  const result = await pullLobbyingFilings({ from: new Date(start).toISOString().slice(0, 10), apiBaseUrl, ...options });
  return { accepted: true, status: 'completed', source_window_incomplete: !result.exhausted, ...result };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log('Fetching federal lobbying disclosures...');
  const result = await ingestOpenSecretsSignals();
  console.log(JSON.stringify({ ok: true, source: 'senate_lda', result }, null, 2));
}
