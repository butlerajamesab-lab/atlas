// A real slice of EDGAR's submissions index for Ensign Group (CIK 1125376),
// read from data.sec.gov on Dec 21, 2026: two 8-K filings and one Form 4.
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import {
  filingsFromSubmissions,
  ingestSecCompanyFilings,
  normalizeCompanyFiling,
  secArchiveUrl,
} from '../src/adapters/secEdgarAdapter.js';
import { LANES } from '../src/foundation/laneRegistry.js';

const SUBS = JSON.parse(readFileSync(new URL('./fixtures/sec-submissions-ensign-sample.json', import.meta.url), 'utf8'));
const LIST = JSON.parse(readFileSync(new URL('../src/reference/secParentCompanies.json', import.meta.url), 'utf8'));

test('one record per filing, keyed by accession number, dated by filing date, no labels', () => {
  const filings = filingsFromSubmissions(SUBS);
  assert.equal(filings.length, 3);
  const s = normalizeCompanyFiling(filings[0]);
  assert.equal(s.signal_type, 'sec_filing');
  assert.equal(s.timestamp, '2026-12-09T00:00:00.000Z');
  assert.equal(s.payload.external_id, 'sec_filing_0001125376-26-000050');
  assert.equal(s.payload.cik, '1125376');
  assert.equal(s.payload.form, '8-K');
  assert.equal(s.payload.items, '7.01,8.01,9.01');
  assert.equal(s.payload.business_state, 'CA');
  assert.equal(s.provenance.source_url, 'https://www.sec.gov/Archives/edgar/data/1125376/000112537626000050/ensg-20261208.htm');
  for (const k of ['is_insider_trade', 'is_material_event', 'is_institutional']) assert.equal(k in s.payload, false);
});

test('archive URL drops the dashes from the accession number', () => {
  assert.equal(secArchiveUrl('0001125376', '0001125376-26-000052', 'x.xml'), 'https://www.sec.gov/Archives/edgar/data/1125376/000112537626000052/x.xml');
});

test('every followed company comes from a frozen key with a 1-10 digit CIK', () => {
  assert.equal(LIST.companies.length, 21);
  for (const c of LIST.companies) {
    assert.match(c.cik, /^\d{1,10}$/);
    assert.ok(readFileSync(new URL(`../${c.from_key}`, import.meta.url), 'utf8').includes(`/edgar/data/${c.cik}/`), c.name);
  }
});

test('the company draw reads the submissions index and posts to sec_edgar', async () => {
  const urls = [];
  const posts = [];
  const r = await ingestSecCompanyFilings({
    companies: [{ cik: '1125376' }], sleepMs: 0,
    httpGet: async (url, opts) => { urls.push([url, opts.headers['User-Agent']]); return { data: SUBS }; },
    post: async (b) => { posts.push(b); return { accepted: true }; },
  });
  assert.equal(urls[0][0], 'https://data.sec.gov/submissions/CIK0001125376.json');
  assert.match(urls[0][1], /@/);
  assert.equal(r.signals_posted, 3);
  assert.equal(posts[0].sourceId, 'sec_edgar');
  assert.equal(assertCompleteAdapterReceipt(r).accepted, true);
});

test("the SEC lane admits the stream on the record's own date and place fields", () => {
  const lane = LANES.find((l) => l.lane_id === 'sec_filing');
  const s = normalizeCompanyFiling(filingsFromSubmissions(SUBS)[0]);
  assert.ok(s.payload[lane.date_field]);
  assert.ok(s.payload[lane.place_field]);
});
