import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fetchComplaints, ingestCfpbMortgageComplaints, normalizeComplaint } from '../src/adapters/cfpbComplaintsAdapter.js';

// Three Washington mortgage complaints as the CFPB returned them.
const { rows } = JSON.parse(readFileSync(new URL('./fixtures/cfpb-wa-mortgage-2026-12-28.json', import.meta.url), 'utf8'));
const hit = (row, i) => ({ _id: row.complaint_id, _source: row, sort: [1000 - i, row.complaint_id] });
const now = new Date('2026-12-28T09:00:00Z');

test('asks for every Washington mortgage complaint, and every state since 90 days ago, and stores each once', async () => {
  const asked = [];
  const saved = [];
  let sent;
  const receipt = await ingestCfpbMortgageComplaints({
    now,
    resumeStore: { load: async () => null, save: async (_id, row) => { saved.push(row); } },
    read: async (question) => { asked.push(question); return rows; },
    post: async ({ signals }) => { sent = signals; return { accepted: true, status: 'completed', ingested_count: signals.length }; },
  });
  assert.deepEqual(asked, [{ product: 'Mortgage', state: 'WA' }, { product: 'Mortgage', date_received_min: '2026-09-29' }]);
  assert.equal(sent.length, 3);
  assert.ok(sent.every((signal) => signal.payload.product === 'Mortgage' && signal.payload.state === 'WA'));
  assert.equal(receipt.source_count, 3);
  assert.equal(saved.length, 1);
});

test('is read once a week, and a part-stored reading is done again', async () => {
  const load = async () => ({ window_started_at: '2026-12-22T09:00:00Z' });
  const early = await ingestCfpbMortgageComplaints({ now, resumeStore: { load }, read: async () => { throw new Error('must not ask'); } });
  assert.match(early.nothing_new, /2026-12-22/);
  await ingestCfpbMortgageComplaints({
    now, read: async () => rows, post: async () => ({ accepted: true, status: 'partial', records_failed: 1 }),
    resumeStore: { load: async () => null, save: async () => { throw new Error('must not save'); } },
  });
});

test('follows the page marks, and fewer complaints than the source lists is an error', async () => {
  const full = Array.from({ length: 1000 }, (_, i) => hit({ ...rows[0], complaint_id: `${i}` }, i));
  const answers = (total) => { const asked = []; return { asked, httpGet: async (params) => { asked.push(params); return { hits: { total: { value: total }, hits: asked.length === 1 ? full : [hit(rows[1], 0)] } }; } }; };
  const whole = answers(1001);
  assert.equal((await fetchComplaints({ product: 'Mortgage' }, whole)).length, 1001);
  assert.equal(whole.asked[1].search_after, '1_999');
  await assert.rejects(fetchComplaints({ product: 'Mortgage' }, answers(1002)), /lists 1002 complaints and 1001 were read/);
});

test("the company's answer is kept as printed", () => {
  for (const row of rows) assert.equal(normalizeComplaint(row).payload.company_response, row.company_response);
});
