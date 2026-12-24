import test from 'node:test';
import assert from 'node:assert/strict';
import { createPullTurns, nextDueAt, readLastRun, rememberRunsEnabled } from '../src/services/pullTurns.js';

const HOUR = 60 * 60 * 1000;
const START = Date.parse('2026-12-21T00:00:00Z');
const quiet = { error() {}, log() {} };

// The live schedule's shape on 2026-12-24: 25 daily, 1 hourly, 3 weekly.
const SCHEDULE = [
  { name: 'hourly', intervalMs: HOUR },
  ...Array.from({ length: 25 }, (_, i) => ({ name: `daily_${i}`, intervalMs: 24 * HOUR })),
  ...Array.from({ length: 3 }, (_, i) => ({ name: `weekly_${i}`, intervalMs: 7 * 24 * HOUR })),
];

// One Atlas process over a shared run record and a clock the test moves.
function atlas({ clock, records, adapters = SCHEDULE, readLast, run, ...rest }) {
  return createPullTurns({
    adapters,
    readLast: readLast ?? (async (name) => records.filter((r) => r.name === name).at(-1) ?? null),
    run: run ?? (async (adapter) => {
      records.push({ name: adapter.name, requested_at: new Date(clock.now).toISOString() });
      clock.now += 60 * 1000;
    }),
    now: () => clock.now,
    sleep: async (ms) => { clock.now += ms; },
    log: quiet,
    ...rest,
  });
}

test('next due is one interval after the last start; no record means now', () => {
  const now = START;
  const at = (ms) => new Date(ms).toISOString();
  assert.equal(nextDueAt({ lastStartedAt: at(now - HOUR), intervalMs: 24 * HOUR, now }), now + 23 * HOUR);
  assert.equal(nextDueAt({ lastStartedAt: null, intervalMs: HOUR, now }), now);
  assert.equal(nextDueAt({ lastStartedAt: 'not a date', intervalMs: HOUR, now }), now);
  assert.equal(nextDueAt({ lastStartedAt: at(now + 90 * HOUR), intervalMs: HOUR, now }), now + HOUR);
});

test('ten restarts in a row repeat no pull', async () => {
  const clock = { now: START };
  const records = [];
  await atlas({ clock, records }).look();
  assert.equal(records.length, 29);
  const runsAfterFirstStart = records.length;
  for (let i = 0; i < 10; i += 1) {
    clock.now += 60 * 1000;
    await atlas({ clock, records }).look();
  }
  const repeated = records.slice(runsAfterFirstStart).filter((r) => r.name !== 'hourly');
  assert.deepEqual(repeated, []);
});

test('a restart every 20 minutes for a week stays within 52 runs a day', async () => {
  const clock = { now: START };
  const records = [];
  while (clock.now < START + 7 * 24 * HOUR) {
    const process = atlas({ clock, records });
    const restartAt = clock.now + 20 * 60 * 1000;
    while (clock.now < restartAt) {
      await process.look();
      clock.now += 60 * 1000;
    }
  }
  const perDay = new Map();
  for (const r of records) perDay.set(r.requested_at.slice(0, 10), (perDay.get(r.requested_at.slice(0, 10)) ?? 0) + 1);
  assert.ok(Math.max(...perDay.values()) <= 52, JSON.stringify([...perDay]));
  for (const { name, intervalMs } of SCHEDULE) {
    const starts = records.filter((r) => r.name === name).map((r) => Date.parse(r.requested_at));
    assert.ok(starts.length > 0, `${name} never ran`);
    for (let i = 1; i < starts.length; i += 1) assert.ok(starts[i] - starts[i - 1] >= intervalMs, `${name} ran early`);
  }
});

test('pulls never overlap, and a second look does not start while one is going', async () => {
  const clock = { now: START };
  const records = [];
  let going = 0;
  let most = 0;
  const turns = atlas({
    clock,
    records,
    run: async () => {
      going += 1;
      most = Math.max(most, going);
      await new Promise((resolve) => { setImmediate(resolve); });
      going -= 1;
    },
  });
  const [, second] = await Promise.all([turns.look(), turns.look()]);
  assert.equal(most, 1);
  assert.equal(second.status, 'already_looking');
});

test('a failed run waits for its next turn, across restarts too', async () => {
  const clock = { now: START };
  const records = [{ name: 'lobbying', requested_at: new Date(START - HOUR).toISOString(), result_json: { status: 'error' } }];
  const adapters = [{ name: 'lobbying', intervalMs: 24 * HOUR }];
  assert.deepEqual((await atlas({ clock, records, adapters }).look()).ran, []);
  clock.now += 23 * HOUR;
  assert.deepEqual((await atlas({ clock, records, adapters }).look()).ran, ['lobbying']);
});

test('an unreadable record holds the pull, and the next look tries again', async () => {
  const clock = { now: START };
  const records = [];
  let down = true;
  const turns = atlas({
    clock,
    records,
    adapters: [{ name: 'a', intervalMs: HOUR }],
    readLast: async () => { if (down) throw new Error('database unavailable'); return null; },
  });
  assert.deepEqual((await turns.look()).ran, []);
  assert.equal(turns.nextDue('a'), null);
  down = false;
  assert.deepEqual((await turns.look()).ran, ['a']);
});

test('a run whose record fails to save is not repeated by the same process', async () => {
  const clock = { now: START };
  const turns = atlas({ clock, records: [], adapters: [{ name: 'a', intervalMs: 24 * HOUR }], run: async () => {} });
  assert.deepEqual((await turns.look()).ran, ['a']);
  clock.now += HOUR;
  assert.deepEqual((await turns.look()).ran, []);
});

test('a pull that hangs stops holding up the others and is not started twice', async () => {
  const clock = { now: START };
  const started = [];
  const turns = atlas({
    clock,
    records: [],
    adapters: [{ name: 'stuck', intervalMs: HOUR }, { name: 'next', intervalMs: HOUR }],
    maxTurnMs: 5,
    run: (adapter) => {
      started.push(adapter.name);
      return adapter.name === 'stuck' ? new Promise(() => {}) : Promise.resolve();
    },
  });
  await turns.look();
  clock.now += 2 * HOUR;
  await turns.look();
  assert.deepEqual(started, ['stuck', 'next', 'next']);
});

test('the last run is looked up by pull name, newest first', async () => {
  const calls = [];
  const query = {
    select: (...a) => { calls.push(['select', ...a]); return query; },
    eq: (...a) => { calls.push(['eq', ...a]); return query; },
    order: (...a) => { calls.push(['order', ...a]); return query; },
    limit: async (n) => { calls.push(['limit', n]); return { data: [{ requested_at: 'x' }], error: null }; },
  };
  const client = { from: (table) => { calls.push(['from', table]); return query; } };
  assert.deepEqual(await readLastRun(client, 'osha_wa_history'), { requested_at: 'x' });
  assert.deepEqual(calls[0], ['from', 'atlas_action_receipt']);
  assert.ok(calls.some((c) => c[1] === 'request_json->>adapter_name' && c[2] === 'osha_wa_history'));
  assert.ok(calls.some((c) => c[0] === 'order' && c[1] === 'completed_at' && c[2].ascending === false));

  query.limit = async () => ({ data: null, error: { message: 'timeout' } });
  await assert.rejects(readLastRun(client, 'a'), /last_run_read_failed:timeout/);
});

test('only the word false turns it off', () => {
  assert.equal(rememberRunsEnabled({}), true);
  assert.equal(rememberRunsEnabled({ ATLAS_SCHEDULER_REMEMBER_RUNS: 'true' }), true);
  assert.equal(rememberRunsEnabled({ ATLAS_SCHEDULER_REMEMBER_RUNS: 'false' }), false);
});
