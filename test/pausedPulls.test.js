import test from 'node:test';
import assert from 'node:assert/strict';
import { PAUSED_PULLS, pausedPull } from '../src/services/pausedPulls.js';

// The schedule's file opens a database client when it loads. Nothing here uses it.
process.env.SUPABASE_URL ||= 'http://localhost:1';
process.env.SUPABASE_SERVICE_ROLE_KEY ||= 'test-only';
globalThis.WebSocket ??= class {}; // Node 18 and 20 have none, and the client asks for one
const { getSchedulerStatus, triggerAdapterNow } = await import('../src/services/scheduler.js');

test('every paused pull exists, and says since when, why and what turns it back on', () => {
  const names = new Set(getSchedulerStatus().adapters.map((adapter) => adapter.name));
  assert.deepEqual(Object.keys(PAUSED_PULLS).sort(), ['epa_echo', 'exclusion_files_federal', 'exclusion_files_washington', 'fara_foreign_agents', 'or_doj_consumer_complaints', 'osha_inspections', 'osha_wa_history']);
  for (const [name, entry] of Object.entries(PAUSED_PULLS)) {
    assert.ok(names.has(name), name);
    assert.match(entry.since, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(entry.reason && entry.resumes_when, name);
  }
  assert.equal(pausedPull('regulations_gov'), null);
  assert.equal(pausedPull('constructor'), null);
});

test('a paused pull does not run, even when started by hand', async () => {
  const result = await triggerAdapterNow('epa_echo');
  assert.equal(result.status, 'skipped');
  assert.equal(result.outcome, 'pull_paused');
  assert.equal(result.paused, PAUSED_PULLS.epa_echo);
});

test('the status page data shows the pause', () => {
  const adapters = Object.fromEntries(getSchedulerStatus().adapters.map((adapter) => [adapter.name, adapter]));
  assert.equal(adapters.epa_echo.paused, PAUSED_PULLS.epa_echo);
  assert.equal(adapters.regulations_gov.paused, null);
});
