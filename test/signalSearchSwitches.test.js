import test from 'node:test';
import assert from 'node:assert/strict';
import { ChildProcess, spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { PAUSED_SIGNAL_SEARCH, signalCopyingEnabled } from '../src/services/signalSearchSwitches.js';
import { executeLiveDataSignalCycle, runLiveDataSignalBridge } from '../src/services/liveDataSignalBridgeService.js';
import { startupJobsStatus, watchStartupJob } from '../src/services/startupJobs.js';

// Unreachable on purpose: anything that did start would have nothing to reach.
const env = { SUPABASE_URL: 'http://localhost:1', SUPABASE_SERVICE_ROLE_KEY: 'test-only' };
for (const [name, value] of Object.entries(env)) process.env[name] ||= value;
process.env.NODE_ENV = 'test';
process.env.ATLAS_CONTROL_TOKEN = 'test-control';
globalThis.WebSocket ??= class {};
const { getSchedulerStatus, startScheduler, triggerLiveDataSignalBridgeNow } = await import('../src/services/scheduler.js');
const { default: app } = await import('../src/server.js');

const realSpawn = ChildProcess.prototype.spawn;
let started = 0;
ChildProcess.prototype.spawn = function countedSpawn(...args) { started += 1; return realSpawn.apply(this, args); };

async function childrenStartedBy(run) {
  const before = started;
  const value = await run();
  return { value, children: started - before };
}

test('the child process counter sees a real one', async () => {
  const { children } = await childrenStartedBy(() => once(spawn(process.execPath, ['-e', '0']), 'close'));
  assert.equal(children, 1);
});

test('the pause says since when, why and what turns the search back on', () => {
  assert.equal(PAUSED_SIGNAL_SEARCH.since, '2026-12-24');
  assert.ok(PAUSED_SIGNAL_SEARCH.reason);
  assert.match(PAUSED_SIGNAL_SEARCH.resumes_when, /repaired and tested, and the coordinator approves/);
  assert.equal(getSchedulerStatus().live_data_signal_bridge.paused, PAUSED_SIGNAL_SEARCH);
  assert.equal(getSchedulerStatus().live_data_signal_bridge.copies_to_lighthouse, false);
});

test('the paused search starts no child process when triggered by hand', async () => {
  const { value, children } = await childrenStartedBy(() => triggerLiveDataSignalBridgeNow());
  assert.deepEqual(value, { status: 'skipped', outcome: 'signal_search_paused', paused: PAUSED_SIGNAL_SEARCH });
  assert.equal(children, 0);
});

test('the paused search starts no child process through its two web routes', async () => {
  const server = app.listen(0);
  await once(server, 'listening');
  try {
    for (const route of ['/scheduler/live-data-signals', '/operator-api/live-data-signals/run']) {
      const { value: response, children } = await childrenStartedBy(() => fetch(`http://127.0.0.1:${server.address().port}${route}`, {
        method: 'POST', headers: { authorization: 'Bearer test-control', 'content-type': 'application/json' }, body: '{}',
      }));
      await response.text();
      assert.notEqual(response.status, 401, route);
      assert.notEqual(response.status, 404, route);
      assert.equal(children, 0, route);
    }
  } finally {
    server.close();
  }
});

test('the paused search does nothing when either script is run by hand', () => {
  for (const script of ['run-domain3-bridge-cycle.mjs', 'run-live-data-signals.mjs']) {
    const run = spawnSync(process.execPath, [new URL(`../scripts/${script}`, import.meta.url).pathname], {
      env: { PATH: process.env.PATH, ...env }, encoding: 'utf8', timeout: 60_000,
    });
    assert.equal(run.status, 0, script);
    assert.match(run.stdout, /signal_search_paused/, script);
  }
});

test('the paused search makes no database call', async () => {
  const realFetch = globalThis.fetch;
  let requests = 0;
  globalThis.fetch = async () => { requests += 1; throw new Error('no request expected'); };
  try {
    const result = await runLiveDataSignalBridge(env);
    assert.equal(result.outcome, 'signal_search_paused');
    assert.equal(requests, 0);
  } finally {
    globalThis.fetch = realFetch;
  }
});

test('the scheduler sets no timer for the paused search and keeps the hourly stream status', () => {
  const real = { setTimeout: globalThis.setTimeout, setInterval: globalThis.setInterval };
  const delays = [];
  globalThis.setTimeout = (_run, delay) => { delays.push(delay); return 0; };
  globalThis.setInterval = (_run, delay) => { delays.push(delay); return 0; };
  try {
    startScheduler();
  } finally {
    Object.assign(globalThis, real);
  }
  assert.ok(delays.includes(75_000), 'hourly stream status');
  assert.ok(!delays.includes(12 * 60 * 1000), 'signal search');
});

function recordingClient(calls) {
  return {
    async rpc(name) {
      calls.push(name);
      return { data: { run_id: 'run-1', status: 'completed', candidates_seen: 0, retirements_seen: 0 }, error: null };
    },
  };
}
const oneRun = async () => ({ status: 'completed', runs: [{ run_id: 'run-2' }] });
const unchangedRun = async () => ({ status: 'skipped_no_change', last_run_ids: ['run-2'], runs: [] });

test('copying is off unless its own setting says true', () => {
  assert.equal(signalCopyingEnabled({}), false);
  assert.equal(signalCopyingEnabled({ ATLAS_SIGNAL_COPY_TO_LIGHTHOUSE_ENABLED: 'yes' }), false);
  assert.equal(signalCopyingEnabled({ ATLAS_SIGNAL_COPY_TO_LIGHTHOUSE_ENABLED: 'true' }), true);
});

test('with the search on and copying off, neither signals nor retirements are sent', async () => {
  for (const [populationDetector, status] of [[oneRun, 'completed'], [unchangedRun, 'skipped_no_change']]) {
    const calls = [];
    const result = await executeLiveDataSignalCycle({ atlasClient: recordingClient(calls), populationDetector });
    assert.deepEqual(calls, ['detect_propublica_unresolved_metadata_v1']);
    assert.equal(result.status, status);
    assert.equal(result.copied_to_lighthouse, false);
    assert.equal(result.bridge.bridged, 0);
    assert.equal(result.retirement_bridge.bridged, 0);
  }
});

test('with copying on, both are sent for every run', async () => {
  const calls = [];
  const result = await executeLiveDataSignalCycle({ atlasClient: recordingClient(calls), populationDetector: oneRun, copyToLighthouse: true });
  assert.equal(calls.filter((name) => name === 'bridge_live_data_signal_candidates_v1').length, 2);
  assert.equal(calls.filter((name) => name === 'bridge_live_data_signal_retirements_v1').length, 2);
  assert.equal(result.copied_to_lighthouse, true);
});

test('the status lists what else starts with the server, without changing it', async () => {
  assert.deepEqual(Object.keys(startupJobsStatus()), [
    'convergence_acceptance', 'civic_genome_legislative_projection', 'civic_genome_trait_accounting',
  ]);
  assert.equal(await watchStartupJob('convergence_acceptance', async () => null), null);
  assert.equal(await watchStartupJob('civic_genome_trait_accounting', async () => 'receipt'), 'receipt');
  await assert.rejects(watchStartupJob('civic_genome_legislative_projection', async () => { throw new Error('source unavailable'); }), /source unavailable/);
  const status = getSchedulerStatus();
  assert.equal(status.startup_jobs.convergence_acceptance.on, false);
  assert.equal(status.startup_jobs.convergence_acceptance.lastRun, null);
  assert.equal(status.startup_jobs.civic_genome_trait_accounting.lastResult.status, 'ok');
  assert.equal(status.startup_jobs.civic_genome_legislative_projection.lastResult.error, 'source unavailable');
  assert.ok('lastRun' in status.observation_summary_refresh);
});
