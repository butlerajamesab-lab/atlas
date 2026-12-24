import { readFileSync } from 'node:fs';
import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
import { stated } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
dotenv.config();

const SEC_EDGAR_BASE = 'https://efts.sec.gov/LATEST/search-index';
const SEC_FULL_TEXT = 'https://efts.sec.gov/LATEST/search';
const SEC_SUBMISSIONS = 'https://data.sec.gov/submissions';
// SEC refuses automated reads that don't declare a real contact (HTTP 403
// "undeclared automated tool"). The contact is the Prism mailbox
// (Alexander's decision, 2026-12-18); SEC_USER_AGENT overrides it.
const USER_AGENT = process.env.SEC_USER_AGENT || 'Luminari Atlas Prism@ColumbiaCityCustomLLC.com';

function secHeaders() {
  return { 'User-Agent': USER_AGENT, Accept: 'application/json' };
}

export function normalizeSecFiling(filing) {
  const form = filing.form || filing.formType || '';
  const company = stated(filing.companyName, filing.entity_name, filing.display_names?.[0]);
  const cik = filing.entity_id || filing.cik || '';
  const filedDate = filing.file_date || filing.filed || filing.dateFiled || '';
  const description = filing.display_description || filing.description || '';

  // Flag suspicious filings: insider trades (Form 4), 8-K material events, 13F institutional holdings
  const isInsiderTrade = ['4', '4/A'].includes(form);
  const isMaterialEvent = form.startsWith('8-K');
  const isInstitutional = form.startsWith('13F');

  let signalType = 'corporate_filing';
  if (isInsiderTrade) signalType = 'insider_trade';
  else if (isMaterialEvent) signalType = 'material_corporate_event';
  else if (isInstitutional) signalType = 'institutional_holdings';

  return {
    signal_type: signalType,
    timestamp: toIsoTimestamp(filedDate),
    spacetime: {
      region: 'us_federal',
      jurisdiction: 'us_federal',
    },
    provenance: {
      channel: 'sec_edgar',
      source_system: 'sec_edgar',
      source_url: filing.file_url || `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${cik}&type=${form}`,
    },
    payload: {
      external_id: `sec_${cik}_${form}_${filedDate}`,
      cik,
      company_name: company,
      form_type: form,
      filed_date: filedDate,
      description,
      is_insider_trade: isInsiderTrade,
      is_material_event: isMaterialEvent,
      is_institutional: isInstitutional,
      file_url: filing.file_url || null,
      accession_number: filing.accession_number || filing.accession_no || null,
    },
  };
}

export async function fetchRecentFilings({ formType = '4', dateRange = '30d', limit = 100 } = {}) {
  // Use EDGAR full-text search API
  const params = {
    q: '*',
    forms: formType,
    dateRange: `custom`,
    startdt: new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10),
    enddt: new Date().toISOString().slice(0, 10),
    hits: { n: limit },
  };

  try {
    const response = await axios.get(SEC_FULL_TEXT, {
      params: {
        q: '*',
        forms: formType,
        dateRange: 'custom',
        startdt: new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10),
        enddt: new Date().toISOString().slice(0, 10),
      },
      headers: secHeaders(),
      timeout: 30000,
    });
    const hits = response.data?.hits?.hits || response.data?.filings || [];
    return hits.map((hit) => normalizeSecFiling(hit._source || hit));
  } catch (e) {
    // Fallback: use the RSS feed approach
    console.warn(`SEC EDGAR search failed: ${e.message}. Trying RSS fallback.`);
    return fetchEdgarRss(formType, limit);
  }
}

async function fetchEdgarRss(formType = '4', limit = 40) {
  const url = `https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=${formType}&dateb=&owner=include&count=${limit}&search_text=&output=atom`;
  try {
    const response = await axios.get(url, { headers: secHeaders(), timeout: 30000 });
    // Parse basic info from atom feed entries
    const entries = response.data.match(/<entry>[\s\S]*?<\/entry>/g) || [];
    return entries.slice(0, limit).map((entry) => {
      const title = entry.match(/<title[^>]*>(.*?)<\/title>/)?.[1] || '';
      const updated = entry.match(/<updated>(.*?)<\/updated>/)?.[1] || '';
      const link = entry.match(/<link[^>]*href="([^"]+)"/)?.[1] || '';
      const [form, ...rest] = title.split(' - ');
      const company = rest.join(' - ').trim();
      return normalizeSecFiling({
        form: form.trim(),
        companyName: company,
        dateFiled: updated,
        file_url: link,
        cik: link.match(/CIK=(\d+)/)?.[1] || '',
      });
    });
  } catch (e) {
    // Finding 1 (rulebook audit 2026-11-09): the RSS feed is the
    // fallback for the search API; when BOTH doors fail that is a
    // source failure, not an empty result.
    throw new SourceFetchError('sec_edgar_rss', e);
  }
}

// --- Company filings by CIK -------------------------------------------
// The older draw above searched every company's Form 4 / 8-K / 13F filings
// of the last 30 days (q="*") and labeled them ("insider_trade",
// "material_corporate_event"). Nothing in it ties to Atlas's other lanes.
// This draw follows named parent companies by CIK through EDGAR's own
// submissions index (data.sec.gov/submissions/CIK##########.json): one
// record per filing, keyed by its accession number (EDGAR's official
// filing ID), dated by its filing date, placed by the company's business
// address state as EDGAR lists it. Every field is EDGAR's; no label.
export const SEC_FILINGS_SOURCE_ID = 'sec_edgar';

export function secArchiveUrl(cik, accession, primaryDocument) {
  const folder = String(accession || '').replace(/-/g, '');
  const doc = primaryDocument ? `/${primaryDocument}` : '';
  return `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${folder}${doc}`;
}

export function filingsFromSubmissions(submissions) {
  const recent = submissions?.filings?.recent;
  if (!recent || !Array.isArray(recent.accessionNumber)) {
    throw new Error('sec_submissions_unexpected: no filings.recent.accessionNumber array');
  }
  const cik = String(Number(submissions.cik));
  const company = submissions.name || '';
  const business = submissions.addresses?.business || {};
  const out = [];
  for (let i = 0; i < recent.accessionNumber.length; i += 1) {
    out.push({
      cik,
      company_name: company,
      business_state: business.stateOrCountry || '',
      business_city: business.city || '',
      accession_number: recent.accessionNumber[i],
      form: recent.form?.[i] ?? '',
      filing_date: recent.filingDate?.[i] ?? '',
      report_date: recent.reportDate?.[i] ?? '',
      acceptance_date_time: recent.acceptanceDateTime?.[i] ?? '',
      primary_document: recent.primaryDocument?.[i] ?? '',
      primary_doc_description: recent.primaryDocDescription?.[i] ?? '',
      items: recent.items?.[i] ?? '',
      file_number: recent.fileNumber?.[i] ?? '',
    });
  }
  return out;
}

export function normalizeCompanyFiling(f) {
  const state = /^[A-Z]{2}$/.test(f.business_state) ? f.business_state : '';
  return {
    signal_type: 'sec_filing',
    timestamp: toIsoTimestamp(f.filing_date),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      state,
      city: f.business_city,
    },
    provenance: {
      channel: 'sec_edgar',
      source_system: 'sec_edgar_submissions',
      source_url: secArchiveUrl(f.cik, f.accession_number, f.primary_document),
    },
    payload: {
      external_id: `sec_filing_${f.accession_number}`,
      ...f,
    },
  };
}

export async function fetchCompanySubmissions(cik, { httpGet = axios.get } = {}) {
  const url = `${SEC_SUBMISSIONS}/CIK${String(Number(cik)).padStart(10, '0')}.json`;
  try {
    const response = await httpGet(url, { headers: secHeaders(), timeout: 30000 });
    return response.data;
  } catch (e) {
    throw new SourceFetchError('sec_edgar_submissions', e);
  }
}

export async function ingestSecCompanyFilings({
  companies, apiBaseUrl, httpGet, post = postSignalsToAtlas, dryRun = false, sleepMs = 200,
} = {}) {
  const list = companies || JSON.parse(readFileSync(new URL('../reference/secParentCompanies.json', import.meta.url), 'utf8')).companies;
  const perCompany = [];
  const signals = [];
  const held = [];
  for (const { cik } of list) {
    const subs = await fetchCompanySubmissions(cik, { httpGet });
    const filings = filingsFromSubmissions(subs);
    let kept = 0;
    for (const f of filings) {
      if (!f.filing_date || Number.isNaN(new Date(f.filing_date).getTime())) {
        held.push({ cik: f.cik, accession_number: f.accession_number, reason: 'source_date_missing' });
        continue;
      }
      signals.push(normalizeCompanyFiling(f));
      kept += 1;
    }
    perCompany.push({ cik: String(Number(cik)), name: subs.name, filings: filings.length, kept });
    if (sleepMs) await new Promise((r) => { setTimeout(r, sleepMs); });
  }
  let posted = 0;
  const postReceipts = [];
  if (!dryRun && signals.length) {
    for (let i = 0; i < signals.length; i += 500) {
      postReceipts.push(await post({
        sourceId: SEC_FILINGS_SOURCE_ID,
        jurisdictionId: 'us_federal',
        moduleHint: 'corporate_finance',
        signals: signals.slice(i, i + 500),
        apiBaseUrl,
      }));
      posted += Math.min(500, signals.length - i);
    }
  }
  return {
    ...(dryRun ? {} : combineIngestReceipts(postReceipts)),
    ...(!dryRun && !signals.length ? { status: 'source_empty' } : {}),
    companies: perCompany, signals_built: signals.length, signals_posted: posted, held_count: held.length, held, dry_run: dryRun };
}

export async function ingestSecSignals({ formTypes = ['4', '8-K', '13F-HR'], apiBaseUrl } = {}) {
  const allSignals = [];
  for (const formType of formTypes) {
    const signals = await fetchRecentFilings({ formType, limit: 50 });
    allSignals.push(...signals);
  }

  if (!allSignals.length) {
    return { accepted: true, ingested_count: 0, note: 'No SEC filings returned' };
  }

  return postSignalsToAtlas({
    sourceId: 'sec_edgar',
    jurisdictionId: 'us_federal',
    moduleHint: 'corporate_finance',
    signals: allSignals,
    apiBaseUrl,
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const dryRun = process.argv.includes('--dry-run');
  console.log(`Fetching SEC filings for the followed parent companies${dryRun ? ' (dry run)' : ''}...`);
  const result = await ingestSecCompanyFilings({ dryRun });
  console.log(JSON.stringify({ ok: true, source: 'sec_edgar', result }, null, 2));
}
