/**
 * The court pull once a day, replayed on real opinions: every one CourtListener
 * added for Washington's Court of Appeals and its two federal district courts
 * from December 21 to the morning of December 24, 2026, as Atlas stored them:
 * the court and the time each was added, to the second, numbered 1 to 120 in
 * the source's own order.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  COURTLISTENER_PAGES_PER_HOUR, courtListenerDayFor, runCourtListenerInBatches,
} from '../src/adapters/courtListenerAdapter.js';
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';

process.env.SUPABASE_URL ||= 'http://localhost:1';
process.env.SUPABASE_SERVICE_ROLE_KEY ||= 'test-only';
globalThis.WebSocket ??= class {};
const { getSchedulerStatus } = await import('../src/services/scheduler.js');

const OPINIONS = readFileSync(new URL('./fixtures/wa-court-opinions-added-2026-12-21-to-24.csv', import.meta.url), 'utf8')
  .trim().split('\n').slice(1).map((line) => {
    const [id, added, court] = line.split(',');
    return { id: Number(id), added, court };
  });
const addedBy = (time) => OPINIONS.filter((opinion) => Date.parse(opinion.added) <= Date.parse(time)).map(({ id }) => id).sort();

// Answers as CourtListener does: newest first, 20 to a page, a link to the
// next page, and a bare date read as midnight Pacific.
function courtListenerAt(time) {
  const requests = [];
  const fetchPage = async (_jurisdiction, _token, nextUrl, since, params) => {
    requests.push({ nextUrl, since, params });
    const link = nextUrl && new URL(nextUrl).searchParams;
    const court = link ? link.get('court') : params.cluster__docket__court;
    const from = Date.parse(`${link ? link.get('since') : since}T00:00:00-08:00`);
    const left = OPINIONS
      .filter((opinion) => opinion.court === court && Date.parse(opinion.added) >= from && Date.parse(opinion.added) <= Date.parse(time))
      .filter((opinion) => !link || opinion.id < Number(link.get('before')))
      .sort((a, b) => b.id - a.id);
    const results = left.slice(0, 20).map(({ id, added }) => ({ id, date_created: added }));
    const next = left.length > 20
      ? `https://www.courtlistener.com/api/rest/v4/opinions/?${new URLSearchParams({ court, since: link ? link.get('since') : since, before: String(results.at(-1).id) })}`
      : null;
    return { results, next };
  };
  return { fetchPage, requests };
}

function atlas(lastWindowStartedAt) {
  let row = { window_since: '2026-12-20', window_started_at: lastWindowStartedAt, next_url: null, scope: 'federal_appellate', hour_started_at: lastWindowStartedAt, requests_this_hour: 5, last_stopped_by: 'window_complete' };
  const stored = new Set();
  return {
    stored: () => [...stored].sort(),
    position: () => row,
    async run(time, options = {}) {
      const source = courtListenerAt(time);
      const result = await runCourtListenerInBatches({
        token: 'fixture-token', pauseMs: 0, now: new Date(time), fetchPage: source.fetchPage,
        resumeStore: { load: async () => row, save: async (_stream, { stopped_by: stoppedBy, ...rest }) => { row = { ...rest, last_stopped_by: stoppedBy }; } },
        postSignals: async ({ signals }) => {
          for (const signal of signals) stored.add(signal.payload.external_id);
          return { accepted: true, status: 'completed', ingested_count: signals.length };
        },
        ...options,
      });
      assertCompleteAdapterReceipt(result);
      return source.requests;
    },
  };
}

test('the court pull is due once a day and stays inside the account limits', () => {
  const court = getSchedulerStatus().adapters.find((adapter) => adapter.name === 'courtlistener');
  assert.equal(court.interval_hours, 24);
  assert.ok(COURTLISTENER_PAGES_PER_HOUR <= 50, '50 requests an hour');
  assert.ok(COURTLISTENER_PAGES_PER_HOUR <= 125, '125 requests a day');
});

test('each daily run stores everything added since the last one, at any hour of the day', async () => {
  for (const hour of ['00:30', '06:00', '07:59', '08:01', '14:20', '23:30']) {
    const runs = atlas(`2026-12-21T${hour}:00Z`);
    for (const day of ['22', '23', '24', '25']) {
      const time = `2026-12-${day}T${hour}:00Z`;
      await runs.run(time);
      assert.deepEqual(runs.stored(), addedBy(time), time);
      assert.equal(runs.position().last_stopped_by, 'window_complete');
    }
    assert.equal(runs.stored().length, 120);
  }
});

test('an opinion added late is caught by the day it was added, not the day it was signed', async () => {
  // A Western Washington opinion signed December 1 and added the evening of December 22.
  const late = 39;
  const runs = atlas('2026-12-22T06:00:00Z');
  await runs.run('2026-12-23T06:00:00Z');
  assert.ok(!runs.stored().includes(late));
  const requests = await runs.run('2026-12-24T06:00:00Z');
  assert.ok(runs.stored().includes(late));
  assert.ok(requests.every(({ params }) => !Object.keys(params).some((name) => name.includes('date_filed'))));
});

test('each run prints the page limit it is using', async () => {
  const lines = [];
  const print = console.log;
  console.log = (line) => lines.push(String(line));
  try { await atlas('2026-12-22T14:20:00Z').run('2026-12-24T14:20:00Z'); } finally { console.log = print; }
  assert.equal(lines[0], `[courtlistener] run started: at most ${COURTLISTENER_PAGES_PER_HOUR} pages this run, 10 pages a batch`);
});

test('a run follows every page of a court, not only the first', async () => {
  const runs = atlas('2026-12-22T14:20:00Z');
  const requests = await runs.run('2026-12-24T14:20:00Z');
  assert.equal(requests.filter(({ params }) => params.cluster__docket__court === 'wawd').length, 4, '79 opinions, 20 to a page');
  assert.equal(OPINIONS.filter(({ court, id }) => court === 'wawd' && !runs.stored().includes(id)).length, 0);
});

test('a day past the page limit keeps its place, and the next run finishes it before reading the new day', async () => {
  const runs = atlas('2026-12-21T06:00:00Z');
  await runs.run('2026-12-24T06:00:00Z', { pagesPerHour: 6, pagesPerBatch: 2 });
  assert.equal(runs.position().last_stopped_by, 'hourly_budget');
  assert.ok(runs.position().next_url, 'the next page is kept');
  assert.ok(runs.stored().length < addedBy('2026-12-24T06:00:00Z').length);

  await runs.run('2026-12-25T06:00:00Z');
  assert.equal(runs.position().last_stopped_by, 'window_complete');
  assert.equal(runs.position().window_started_at, '2026-12-25T06:00:00.000Z', 'the new day was read in the same run');
  assert.equal(runs.stored().length, 120);
});

test('a window starts from the Pacific day, with the hour before it', () => {
  assert.equal(courtListenerDayFor('2026-12-24T07:59:00Z'), '2026-12-23');
  assert.equal(courtListenerDayFor('2026-12-24T08:30:00Z'), '2026-12-23');
  assert.equal(courtListenerDayFor('2026-12-24T09:00:00Z'), '2026-12-24');
  assert.equal(courtListenerDayFor('2026-07-01T08:00:00Z'), '2026-07-01');
});
