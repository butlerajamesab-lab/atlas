import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fetchFederalRules, ingestFederalRules, normalizeFederalRegisterDocument } from '../src/adapters/federalRegisterAdapter.js';

// Documents as the Federal Register returned them.
const { documents } = JSON.parse(readFileSync(new URL('./fixtures/federal-register-2026.json', import.meta.url), 'utf8'));
const airspace = documents.find((doc) => doc.document_number === '2026-26347');
const mammals = documents.find((doc) => doc.document_number === '2026-00396');

test('the effective date, code part and docket numbers are kept as printed', () => {
  const { payload, timestamp } = normalizeFederalRegisterDocument(airspace);
  assert.equal(payload.effective_date, '2026-10-06');
  // This correction prints December 24 in its text; both stay as printed.
  assert.match(payload.dates_as_printed, /remains 0901 UTC, December 24, 2026/);
  assert.deepEqual(payload.code_parts, ['14 CFR 71']);
  assert.deepEqual(payload.docket_ids, ['Docket No. FAA-2026-8054', 'Airspace Docket No. 26-AGL-15']);
  assert.match(timestamp, /^2026-12-28/);
});

test('what a document leaves out stays blank, and the Regulations.gov number ties it to its docket', () => {
  const { payload, not_stated_by_source: blank } = normalizeFederalRegisterDocument(mammals);
  assert.equal(payload.effective_date, null);
  assert.equal(payload.regulations_gov_document_id, 'NOAA-NMFS-2026-0100-0005');
  assert.deepEqual(blank, ['effective_date', 'comment_end_date', 'docket_ids', 'abstract', 'action', 'dates_as_printed']);
});

test('reads every page of rules and proposed rules, and a short reading is an error', async () => {
  const register = (count) => async (url) => {
    const query = new URL(url).searchParams;
    assert.deepEqual(query.getAll('conditions[type][]'), ['RULE', 'PRORULE']);
    const page = Number(query.get('page'));
    return { count, total_pages: documents.length, results: documents.slice(page - 1, page) };
  };
  assert.equal((await fetchFederalRules('2026-01-01', { httpGet: register(documents.length), pageSize: 1 })).length, documents.length);
  await assert.rejects(fetchFederalRules('2026-01-01', { httpGet: register(4707), pageSize: 1 }), /4707 documents are listed/);
  await assert.rejects(fetchFederalRules('2026-01-01', { httpGet: async () => ({}) }), /did not say how many/);
});

test('the year is read whole once a week, and the last 30 days on the other days', async () => {
  const saved = [];
  const asked = [];
  const run = (day) => ingestFederalRules({
    now: new Date(`${day}T09:00:00Z`), read: async (since) => { asked.push(since); return documents; },
    resumeStore: { load: async () => saved.at(-1) ?? null, save: async (_id, row) => { saved.push(row); } },
    post: async ({ signals }) => ({ accepted: true, status: 'completed', ingested_count: signals.length }),
  });
  for (const day of ['2026-12-28', '2026-12-29', '2027-01-04']) await run(day);
  assert.deepEqual(asked, ['2026-01-01', '2026-11-29', '2026-01-01']);
});
