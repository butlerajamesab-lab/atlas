import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ingestGrantsGovSignals, normalizeGrantsGovOpportunity } from '../src/adapters/grantsGovAdapter.js';

// Three open grant notices as Grants.gov returned them.
const { notices } = JSON.parse(readFileSync(new URL('./fixtures/grants-gov-open-2026-12-28.json', import.meta.url), 'utf8'));
const grantsGov = (hitCount = notices.length) => async ({ rows, startRecordNum }) => ({ errorcode: 0, data: { hitCount, oppHits: notices.slice(startRecordNum, startRecordNum + rows) } });
const post = async ({ signals }) => ({ accepted: true, status: 'completed', ingested_count: signals.length, sent: signals });

test('every open grant is read, page by page from the first one, and stored once', async () => {
  const receipt = await ingestGrantsGovSignals({ httpPost: grantsGov(), pageSize: 2, post });
  assert.deepEqual(receipt.sent.map((signal) => signal.payload.external_id), notices.map((notice) => notice.id));
  assert.equal(receipt.source_count, 3);
});

test('fewer grants than Grants.gov lists, or an answer without a list, is an error', async () => {
  await assert.rejects(ingestGrantsGovSignals({ httpPost: grantsGov(803), post }), /lists 803 open grants and 3 were read/);
  await assert.rejects(ingestGrantsGovSignals({ httpPost: async () => ({ errorcode: 0, data: { hitCount: 0 } }), post }), /unexpected_response_shape/);
});

test('the notice number, agency and program numbers are kept, and a missing closing date is not stated', () => {
  for (const notice of notices) {
    const { payload, not_stated_by_source: blank } = normalizeGrantsGovOpportunity(notice);
    assert.equal(payload.opportunity_number, notice.number);
    assert.equal(payload.agency, notice.agency);
    assert.deepEqual(payload.assistance_listings, notice.cfdaList);
    assert.equal(blank.includes('close_date'), !notice.closeDate);
  }
});
