import axios from 'axios';
import crypto from 'node:crypto';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp, combineIngestReceipts } from './ingestClient.js';
import { parseCsvText } from '../reference/referenceTables.js';
import { SourceFetchError } from './sourceFetchError.js';
dotenv.config();

// Exempt Organizations data - 527 political orgs and 501(c)(4) groups
// SOURCE STATUS (verified live 2026-10-31):
// - IRS EOS API (apps.irs.gov/app/eos/api): answers 403 Access Denied to
//   programmatic access. NOT used as a fetch path anymore.
// - ProPublica 527 Explorer API (projects.propublica.org/527s): retired,
//   answers 404.
// - ProPublica Nonprofit Explorer does not index 527 organizations
//   (search with c_code 27 returns 404 / zero results), so no verified
//   public API source for the 527 leg currently exists; see
//   fetch527Orgs.
// - 501(c)(4) data comes from the ProPublica Nonprofit Explorer API v2,
//   which is live, keyless, and returns the record shape the
//   normalizers below were written for.
const PROPUBLICA_NONPROFIT_API = 'https://projects.propublica.org/nonprofits/api/v2';

export function normalize527Org(org) {
  const name = org.name || org.org_name || org.organization_name || 'Unknown';
  const ein = org.ein || org.EIN || '';
  const state = org.state || org.STATE || '';
  const totalReceipts = parseFloat(org.total_receipts || org.receipts || org.Total_Receipts || 0);
  const totalExpenditures = parseFloat(org.total_expenditures || org.expenditures || 0);
  const purpose = org.purpose || org.exempt_purpose || '';
  const filingDate = org.filing_date || org.date || '';

  // 527s are political organizations - they're the primary dark money vehicle
  const isLargeDarkMoney = totalReceipts > 500000;

  return {
    signal_type: isLargeDarkMoney ? 'large_dark_money_org' : 'political_527_org',
    timestamp: toIsoTimestamp(filingDate),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      state,
    },
    provenance: {
      channel: 'irs_527',
      source_system: 'irs_political_org_filings',
      source_url: ein ? `https://projects.propublica.org/527s/orgs/${ein}` : null,
    },
    payload: {
      external_id: `irs527_${ein || name.replace(/\s+/g, '_').slice(0, 30)}`,
      ein,
      organization_name: name,
      state,
      total_receipts: totalReceipts,
      total_expenditures: totalExpenditures,
      purpose: purpose.slice(0, 500),
      is_large_dark_money: isLargeDarkMoney,
      filing_date: filingDate,
      org_type: '527',
    },
  };
}

export function normalize501c4(org) {
  const name = org.name || org.organization_name || org.org_name || 'Unknown';
  const ein = org.ein || org.EIN || '';
  const state = org.state || org.STATE || '';
  const revenue = parseFloat(org.revenue_amount || org.total_revenue || 0);
  const assets = parseFloat(org.asset_amount || org.total_assets || 0);
  const nteeCode = org.ntee_code || org.NTEE || '';
  const subsection = org.subsection_code ?? org.subsection ?? org.subseccd ?? '';

  // 501(c)(4) "social welfare" orgs are the other dark money vehicle
  const isLarge = revenue > 1000000;

  return {
    signal_type: isLarge ? 'large_social_welfare_org' : 'social_welfare_501c4',
    timestamp: toIsoTimestamp(org.ruling_date || org.tax_period),
    spacetime: {
      region: state ? `us_state_${state}` : 'us_federal',
      jurisdiction: 'us_federal',
      state,
    },
    provenance: {
      channel: 'irs_exempt_org',
      source_system: 'irs_exempt_organizations',
      // The record actually served by the ProPublica Nonprofit
      // Explorer (the live source for this leg since 2026-10-31).
      source_url: ein ? `https://projects.propublica.org/nonprofits/organizations/${ein}` : null,
    },
    payload: {
      external_id: `irs501c4_${ein}`,
      ein,
      organization_name: name,
      state,
      revenue,
      assets,
      ntee_code: nteeCode,
      subsection_code: subsection,
      is_large: isLarge,
      org_type: '501c4',
    },
  };
}

export async function fetch527Orgs(state = 'WA', limit = 100) {
  // No verified live source (see header): ProPublica's 527 API is
  // retired (404), the IRS EOS API blocks automation (403), and the
  // Nonprofit Explorer does not index 527 organizations. Both dead
  // routes were removed rather than left to fail silently; restore
  // this leg here when a working 527 source is verified.
  console.warn('527 orgs: no live source — ProPublica 527 API retired (404), IRS EOS blocks automation (403), Nonprofit Explorer does not index 527s. Skipping 527 leg.');
  return [];
}

export async function fetch501c4Orgs(state = 'WA', limit = 100) {
  try {
    // ProPublica Nonprofit Explorer for 501(c)(4)s. The subsection
    // filter must be sent as c_code[id]; the plain c_code parameter
    // makes the API answer HTTP 500 (verified 2026-10-31).
    const hits = [];
    let page = 0;
    while (hits.length < limit) {
      const response = await axios.get(`${PROPUBLICA_NONPROFIT_API}/search.json`, {
        params: { 'state[id]': state, 'c_code[id]': 4, page },
        timeout: 30000,
      });
      const orgs = response.data?.organizations || [];
      hits.push(...orgs);
      if (!orgs.length || page >= (response.data?.num_pages ?? 1) - 1) break;
      page += 1;
    }

    // The search endpoint returns no financials; the organization
    // detail endpoint returns the full record (revenue_amount,
    // asset_amount, ruling_date, subsection_code) the normalizer
    // expects. Fall back to the search-level record if a detail
    // fetch fails.
    const records = await Promise.all(hits.slice(0, limit).map(async (hit) => {
      try {
        const detail = await axios.get(`${PROPUBLICA_NONPROFIT_API}/organizations/${hit.ein}.json`, { timeout: 30000 });
        return detail.data?.organization || hit;
      } catch (e) {
        return hit;
      }
    }));
    return records.map(normalize501c4);
  } catch (e) {
    // Finding 1 (rulebook audit 2026-11-09): the search-level
    // failure surfaces; the per-record detail fallback above stays
    // (a single record's detail failing degrades that record, it
    // does not hide a source outage).
    throw new SourceFetchError('propublica_nonprofit_501c4', e);
  }
}

export async function ingestIrsExemptSignals({ state = 'WA', apiBaseUrl } = {}) {
  const [orgs527, orgs501c4] = await Promise.all([
    fetch527Orgs(state),
    fetch501c4Orgs(state),
  ]);

  const signals = [...orgs527, ...orgs501c4];
  if (!signals.length) {
    return { accepted: true, ingested_count: 0, note: 'No IRS exempt org data returned' };
  }

  return postSignalsToAtlas({
    sourceId: 'irs_exempt_orgs',
    jurisdictionId: `us_state_${state}`,
    moduleHint: 'dark_money',
    signals,
    apiBaseUrl,
  });
}

// ---------------------------------------------------------------------------
// IRS Exempt Organizations Business Master File extract (Atlas data-pulls plan,
// Dec 20 2026): the IRS's own list, one row per EIN, published monthly per
// state at https://www.irs.gov/pub/irs-soi/eo_<state>.csv. Replaces the
// ProPublica sample above as the scheduled pull; stored rows of the old pull
// stay as they are. The record is the IRS listing as published. The ICO
// ("in care of") column names a person and is never read into the record.
// The file's release (Last-Modified) is reported in the run summary, not in
// the record, so an unchanged listing is recognized as already stored.
// ---------------------------------------------------------------------------
export const IRS_BMF_SOURCE_ID = 'irs_eo_bmf';
export const IRS_BMF_COLUMNS = ['EIN', 'NAME', 'ICO', 'STREET', 'CITY', 'STATE', 'ZIP', 'GROUP', 'SUBSECTION', 'AFFILIATION', 'CLASSIFICATION', 'RULING', 'DEDUCTIBILITY', 'FOUNDATION', 'ACTIVITY', 'ORGANIZATION', 'STATUS', 'TAX_PERIOD', 'ASSET_CD', 'INCOME_CD', 'FILING_REQ_CD', 'PF_FILING_REQ_CD', 'ACCT_PD', 'ASSET_AMT', 'INCOME_AMT', 'REVENUE_AMT', 'NTEE_CD', 'SORT_NAME'];

export function irsBmfUrl(state) {
  if (!/^[A-Za-z]{2}$/.test(state)) throw new Error(`irs_bmf_state_invalid: ${state}`);
  return `https://www.irs.gov/pub/irs-soi/eo_${state.toLowerCase()}.csv`;
}

// RULING is the month the IRS ruling or determination letter was issued,
// written YYYYMM; 000000 means the file gives none.
export function irsBmfRulingHold(row) {
  const r = String(row.RULING || '').trim();
  if (!r || /^0+$/.test(r)) return 'source_date_missing';
  if (!/^\d{6}$/.test(r)) return 'source_date_invalid';
  const m = Number(r.slice(4));
  if (m < 1 || m > 12) return 'source_date_invalid';
  return null;
}

const num = (v) => (v === undefined || v === null || String(v).trim() === '' ? null : Number(v));
const txt = (v) => { const t = String(v ?? '').trim(); return t === '' ? null : t; };

export function normalizeIrsBmfRow(row, { state }) {
  const ein = String(row.EIN).trim();
  const ruling = String(row.RULING).trim();
  const url = irsBmfUrl(state);
  return {
    signal_type: 'irs_exempt_org_listing',
    timestamp: toIsoTimestamp(`${ruling.slice(0, 4)}-${ruling.slice(4)}-01T00:00:00Z`),
    spacetime: {
      region: `us_state_${txt(row.STATE) || state}`,
      jurisdiction: 'us_federal',
      state: txt(row.STATE),
      city: txt(row.CITY),
      zip: txt(row.ZIP),
    },
    provenance: {
      channel: 'irs_eo_bmf',
      source_system: 'irs_exempt_organizations_business_master_file',
      source_url: url,
    },
    payload: {
      external_id: `irs_bmf_${ein}`,
      record_id: ein,
      ein,
      name: txt(row.NAME),
      sort_name: txt(row.SORT_NAME),
      street: txt(row.STREET),
      city: txt(row.CITY),
      state: txt(row.STATE),
      zip: txt(row.ZIP),
      group_exemption_number: txt(row.GROUP),
      subsection_code: txt(row.SUBSECTION),
      affiliation_code: txt(row.AFFILIATION),
      classification_code: txt(row.CLASSIFICATION),
      ruling_month: ruling,
      event_date: `${ruling.slice(0, 4)}-${ruling.slice(4)}`,
      date_precision: 'month',
      date_meaning: 'month the IRS ruling or determination letter was issued (RULING)',
      deductibility_code: txt(row.DEDUCTIBILITY),
      foundation_code: txt(row.FOUNDATION),
      activity_codes: txt(row.ACTIVITY),
      organization_code: txt(row.ORGANIZATION),
      exempt_status_code: txt(row.STATUS),
      tax_period: txt(row.TAX_PERIOD),
      asset_code: txt(row.ASSET_CD),
      income_code: txt(row.INCOME_CD),
      filing_requirement_code: txt(row.FILING_REQ_CD),
      pf_filing_requirement_code: txt(row.PF_FILING_REQ_CD),
      accounting_period: txt(row.ACCT_PD),
      asset_amount: num(row.ASSET_AMT),
      income_amount: num(row.INCOME_AMT),
      revenue_amount: num(row.REVENUE_AMT),
      ntee_code: txt(row.NTEE_CD),
      codes_meaning: 'IRS codes as published; see the IRS EO BMF data dictionary (Publication 78 / eo_info.pdf)',
      source_url: url,
    },
  };
}

export async function fetchIrsBmfFile(state, {
  httpGet = async (url) => {
    const res = await axios.get(url, { responseType: 'arraybuffer', timeout: 180000 });
    return { bytes: Buffer.from(res.data), lastModified: res.headers['last-modified'] || null };
  },
} = {}) {
  const url = irsBmfUrl(state);
  try {
    return { url, ...(await httpGet(url)) };
  } catch (e) {
    throw new SourceFetchError('irs_eo_bmf', e);
  }
}

export function parseIrsBmf(bytes) {
  const rows = parseCsvText(Buffer.from(bytes).toString('latin1'));
  if (!rows.length) throw new Error('irs_bmf_empty');
  const missing = IRS_BMF_COLUMNS.filter((c) => !(c in rows[0]));
  if (missing.length) throw new Error(`irs_bmf_column_missing: ${missing.join(',')}`);
  return rows;
}

export async function ingestIrsEoBmf({
  state = 'WA',
  fetchFile = fetchIrsBmfFile,
  post = (signals) => postSignalsToAtlas({ sourceId: IRS_BMF_SOURCE_ID, jurisdictionId: 'us_federal', moduleHint: 'nonprofit_registry', signals }),
  dryRun = false,
} = {}) {
  const file = await fetchFile(state);
  const rows = parseIrsBmf(file.bytes);
  const sha256 = crypto.createHash('sha256').update(file.bytes).digest('hex');
  const seen = new Set();
  const signals = [];
  const held = [];
  const duplicate = [];
  for (const row of rows) {
    const ein = String(row.EIN || '').trim();
    if (!/^\d{9}$/.test(ein)) { held.push({ record_id: ein || null, reason: 'ein_invalid' }); continue; }
    if (seen.has(ein)) { duplicate.push(ein); continue; }
    seen.add(ein);
    const reason = irsBmfRulingHold(row);
    if (reason) { held.push({ record_id: ein, reason, ruling: row.RULING ?? null }); continue; }
    signals.push(normalizeIrsBmfRow(row, { state }));
  }
  const summary = {
    state,
    source_url: file.url,
    source_last_modified: file.lastModified,
    source_sha256: sha256,
    rows_read: rows.length,
    listings: signals.length,
    duplicate_ein_rows: duplicate.length,
    held_count: held.length,
    held,
  };
  if (dryRun) return { ...summary, dry_run: true, sample: signals.slice(0, 2) };
  if (!signals.length) return { ...combineIngestReceipts([]), status: 'source_empty', ...summary };
  const result = await post(signals);
  return { ...combineIngestReceipts([result]), ...summary };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  // node src/adapters/irsExemptOrgAdapter.js --bmf [STATE] [--dry-run]
  const argv = process.argv.slice(2);
  if (argv.includes('--bmf')) {
    const state = argv.find((a) => /^[A-Za-z]{2}$/.test(a)) || 'WA';
    const result = await ingestIrsEoBmf({ state, dryRun: argv.includes('--dry-run') });
    const { held, ...rest } = result;
    console.log(JSON.stringify({ ok: true, source: IRS_BMF_SOURCE_ID, ...rest, held_reasons: (held || []).reduce((m, h) => ({ ...m, [h.reason]: (m[h.reason] || 0) + 1 }), {}) }, null, 2));
  } else {
    const state = argv[0] || 'WA';
    console.log(`Fetching IRS 527/501(c)(4) dark money orgs for ${state}...`);
    const result = await ingestIrsExemptSignals({ state });
    console.log(JSON.stringify({ ok: true, source: 'irs_exempt_orgs', state, result }, null, 2));
  }
}
