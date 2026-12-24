// The scheduled federal lobbying pull (2026-12-24). The fixture is three
// filings as lda.gov served them that day: a firm paid by a client, an
// organization lobbying for itself, and a registration with foreign owners.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { ingestOpenSecretsSignals, LDA_API_BASE, normalizeLobbyingFiling } from '../src/adapters/openSecretsAdapter.js';
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';

const { results: FILINGS } = JSON.parse(readFileSync(new URL('./fixtures/lobbying/lda-filings-2026-12-24.json', import.meta.url), 'utf8'));
const [paidByClient, ownExpenses, registration] = FILINGS.map((filing) => normalizeLobbyingFiling(filing));

function run({ pages, ...options }) {
  const requests = [];
  const posted = [];
  return ingestOpenSecretsSignals({
    readNewest: async () => '2026-11-07T20:56:16+00:00',
    httpGet: async (url, params) => { requests.push({ url, ...params }); return pages[params.page - 1]; },
    post: async (signals) => { posted.push(...signals); return { ingested_count: signals.length }; },
    sleep: async () => {},
    log: () => {},
    ...options,
  }).then((receipt) => ({ receipt, requests, posted }));
}

const PAGES = FILINGS.map((filing, i) => ({ count: 3, next: i < 2 ? 'more' : null, results: [filing] }));

test('a run reads every page since the newest filing held, from the new address', async () => {
  const { receipt, requests, posted } = await run({ pages: PAGES });
  assert.deepEqual(requests.map(({ page }) => page), [1, 2, 3]);
  assert.equal(requests[0].url, `${LDA_API_BASE}/filings/`);
  assert.equal(requests[0].filing_dt_posted_after, '2026-11-05');
  assert.equal(requests[0].ordering, 'dt_posted');
  assert.equal(posted.length, 3);
  assert.equal(receipt.filings_fetched, receipt.api_count);
  assertCompleteAdapterReceipt(receipt);
});

test('a run that stops before the last page is not reported as complete', async () => {
  const { receipt } = await run({ pages: PAGES, maxPages: 2 });
  assert.equal(receipt.next_page, 3);
  assert.throws(() => assertCompleteAdapterReceipt(receipt), /source_window_incomplete=true/);
});

test('a page Atlas stored only in part stops the run there', async () => {
  const { receipt, requests } = await run({
    pages: PAGES,
    post: async () => ({ ingested_count: 0, records_failed: 1, partial_completion: true }),
  });
  assert.deepEqual(requests.map(({ page }) => page), [1]);
  assert.equal(receipt.next_page, 1);
  assert.throws(() => assertCompleteAdapterReceipt(receipt), /records_failed=1/);
});

test('money: income and own expenses are told apart, and blank is not zero', () => {
  assert.deepEqual([paidByClient.payload.amount, paidByClient.payload.amount_basis], [36000, 'income']);
  assert.deepEqual([ownExpenses.payload.amount, ownExpenses.payload.amount_basis], [40000, 'expenses']);
  assert.deepEqual([registration.payload.amount, registration.payload.amount_basis], [null, null]);
});

test('only income is a payment from the client to the registrant', () => {
  assert.equal(paidByClient.payload.integrity_observation.amount, 36000);
  assert.equal(ownExpenses.payload.integrity_observation, null);
  assert.equal(registration.payload.integrity_observation, null);
});

test('each record keeps its place, period, lobbyists, foreign owners and a working link', () => {
  const { payload, provenance } = paidByClient;
  assert.equal(provenance.source_url, `https://lda.gov/filings/public/filing/${payload.filing_id}/print/`);
  assert.deepEqual([payload.client_state, payload.registrant_state], ['IA', 'KS']);
  assert.deepEqual([payload.filing_year, payload.filing_period], [2026, 'fourth_quarter']);
  assert.deepEqual(payload.activity_details[0].lobbyists[0], {
    lobbyist_source_id: 156048, name: 'CHELSEA GOOD', covered_position: null, newly_listed: false,
  });
  assert.equal(registration.payload.foreign_entities[0].name, 'INTERCONTINENTAL HOTELS GROUP PLC');
  assert.equal(registration.payload.foreign_entities[0].country, 'United Kingdom');
});
