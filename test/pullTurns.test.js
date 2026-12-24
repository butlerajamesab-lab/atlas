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
  assert.equal(nextDueAt({ lastStartedAt: at(now + 90 * HOUR), intervalMs: HOUR, now }), now);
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

// Answers the way the database does: filters, sorts and limits real rows.
function recordTable(rows) {
  const value = (row, column) => (column === 'request_json->>adapter_name' ? row.request_json.adapter_name : row[column]);
  return {
    from(table) {
      assert.equal(table, 'atlas_action_receipt');
      let found = [...rows];
      const query = {
        select: () => query,
        eq: (column, wanted) => { found = found.filter((row) => value(row, column) === wanted); return query; },
        lte: (column, limit) => { found = found.filter((row) => value(row, column) <= limit); return query; },
        order: (column, { ascending }) => {
          found.sort((a, b) => (value(a, column) < value(b, column) ? -1 : 1) * (ascending ? 1 : -1));
          return query;
        },
        limit: async (n) => ({ data: found.slice(0, n), error: null }),
      };
      return query;
    },
  };
}

const record = (name, startedAt, completedAt) => ({
  action_type: 'adapter_run',
  request_json: { adapter_name: name },
  requested_at: new Date(startedAt).toISOString(),
  completed_at: new Date(completedAt).toISOString(),
});

test('the last run is the latest start, even when an older run finished later', async () => {
  const MINUTE = 60 * 1000;
  const older = record('courts', START, START + 50 * MINUTE);
  const newer = record('courts', START + 30 * MINUTE, START + 40 * MINUTE);
  const other = record('osha_inspections', START + 45 * MINUTE, START + 46 * MINUTE);
  const last = await readLastRun(recordTable([newer, older, other]), 'courts', START + HOUR);
  assert.equal(last.requested_at, newer.requested_at);
  assert.equal(await readLastRun(recordTable([other]), 'courts', START + HOUR), null);
});

test('an unreadable record raises instead of looking like a first run', async () => {
  const query = {};
  for (const step of ['select', 'eq', 'lte', 'order']) query[step] = () => query;
  query.limit = async () => ({ data: null, error: { message: 'timeout' } });
  await assert.rejects(readLastRun({ from: () => query }, 'a'), /last_run_read_failed:timeout/);
});

test('a record dated 90 hours ahead neither holds the pull back nor makes it repeat', async () => {
  const clock = { now: START };
  const rows = [record('courts', START + 90 * HOUR, START + 90 * HOUR)];
  const starts = [];
  const turns = atlas({
    clock,
    adapters: [{ name: 'courts', intervalMs: HOUR }],
    readLast: (name) => readLastRun(recordTable(rows), name, clock.now),
    run: async () => {
      starts.push(clock.now);
      rows.push(record('courts', clock.now, clock.now));
    },
  });
  while (clock.now < START + 5 * HOUR) {
    await turns.look();
    clock.now += 60 * 1000;
  }
  assert.deepEqual(starts, [0, 1, 2, 3, 4].map((h) => START + h * HOUR));
});

test('only the word false turns it off', () => {
  assert.equal(rememberRunsEnabled({}), true);
  assert.equal(rememberRunsEnabled({ ATLAS_SCHEDULER_REMEMBER_RUNS: 'true' }), true);
  assert.equal(rememberRunsEnabled({ ATLAS_SCHEDULER_REMEMBER_RUNS: 'false' }), false);
});
