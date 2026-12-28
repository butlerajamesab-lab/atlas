import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ingestWaAgComplaints, normalizeWaAgComplaint } from '../src/adapters/waAgConsumerComplaintsAdapter.js';

const { rows } = JSON.parse(readFileSync(new URL('./fixtures/wa-ag-complaints-2026-12-28.json', import.meta.url), 'utf8'));

async function run(now, saved) {
  const asked = [];
  const receipt = await ingestWaAgComplaints({
    now: new Date(now),
    resumeStore: { load: async () => saved.at(-1) ?? null, save: async (_id, row) => { saved.push(row); } },
    fetchRows: async (request) => { asked.push(request.where); return rows; },
    post: async ({ signals }) => ({ accepted: true, status: 'completed', ingested_count: signals.length }),
  });
  return { receipt, asked };
}

test("the Attorney General's number for the business is kept, and a missing one is not stated", () => {
  for (const row of rows) assert.equal(normalizeWaAgComplaint(row).payload.ag_business_id, row.business_id);
  const { business_id: _, ...without } = rows[0];
  const signal = normalizeWaAgComplaint(without);
  assert.equal(signal.payload.ag_business_id, null);
  assert.ok(signal.not_stated_by_source.includes('ag_business_id'));
});

test('the whole period is read once a week, and the last 30 days on the other days', async () => {
  const saved = [];
  assert.deepEqual((await run('2026-12-28T09:00:00Z', saved)).asked, ["openeddate >= '2026-01-01'"]);
  assert.deepEqual((await run('2026-12-29T09:00:00Z', saved)).asked, ["openeddate >= '2026-11-29'"]);
  assert.equal(saved.length, 1);
  assert.deepEqual((await run('2027-01-04T09:00:00Z', saved)).asked, ["openeddate >= '2026-01-01'"]);
});

test('a longer period is read in full the first time, and a reading that reaches the row limit is an error', async () => {
  const saved = [{ window_since: '2026-01-01', window_started_at: '2026-12-28T09:00:00Z' }];
  const asked = [];
  const options = { coverageSince: '2025-01-01', now: new Date('2026-12-29T09:00:00Z'), resumeStore: { load: async () => saved[0], save: async () => { throw new Error('must not save'); } } };
  await assert.rejects(ingestWaAgComplaints({ ...options, fetchRows: async ({ where, limit }) => { asked.push(where); return Array(limit).fill(rows[0]); } }), /cut_short/);
  assert.deepEqual(asked, ["openeddate >= '2025-01-01'"]);
});

test('a reading that was only partly stored is done again', async () => {
  await ingestWaAgComplaints({
    now: new Date('2026-12-28T09:00:00Z'), fetchRows: async () => rows,
    resumeStore: { load: async () => null, save: async () => { throw new Error('must not save'); } },
    post: async () => ({ accepted: true, status: 'partial', ingested_count: 2, records_failed: 1 }),
  });
});
