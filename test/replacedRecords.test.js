import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ONE_RECORD_STREAMS, loadReplacedRecords, markReplacedRecords } from '../src/services/replacedRecords.js';

const migration = readFileSync(new URL('../src/schema/20261224_replaced_records.sql', import.meta.url), 'utf8');

test('the code and the database list the same streams', () => {
  const list = /<> all \(array\[([^\]]+)\]\)/.exec(migration)[1];
  assert.deepEqual([...list.matchAll(/'([^']+)'/g)].map((match) => match[1]), [...ONE_RECORD_STREAMS]);
});

test('the migration never changes a stored record', () => {
  const statements = migration.replace(/--.*$/gm, '');
  assert.doesNotMatch(statements, /(update|delete from|insert into|alter table|truncate)\s+(public\.signal_events|atlas\.signal_event_identity)\b/i);
});

test('rows without a record ID are never marked, and the manual runner marks too', () => {
  assert.match(migration, /btrim\(coalesce\(event\.payload->>'external_id', ''\)\) <> ''/);
  const runner = readFileSync(new URL('../scripts/run-all-adapters.mjs', import.meta.url), 'utf8');
  assert.match(runner, /await markOlderCopies\(adapter\.name\)/);
});

test('a pull marks its own stream, the wage pull marks its declarations too, others mark nothing', async () => {
  const asked = [];
  const client = { rpc: async (name, args) => { asked.push(args.p_stream_id); return { data: { stream_id: args.p_stream_id, replaced: 0 }, error: null }; } };
  await markReplacedRecords(client, 'wa_ag_consumer_complaints');
  await markReplacedRecords(client, 'dol_whd_violations');
  assert.deepEqual(await markReplacedRecords(client, 'cms_nh_provider_info'), []);
  assert.deepEqual(asked, ['wa_ag_consumer_complaints', 'dol_whd_violations', 'atlas_integrity_observations']);
});

test('a marking failure is reported and does not fail the pull', async () => {
  const receipts = await markReplacedRecords({ rpc: async () => ({ data: null, error: { message: 'timeout' } }) }, 'court_listener');
  assert.deepEqual(receipts, [{ stream_id: 'court_listener', error: 'timeout' }]);
});

test('the signal search can tell an older copy, and notices when a mark moves', async () => {
  const load = (data) => loadReplacedRecords({ rpc: async () => ({ data, error: null }) });
  const first = await load({ a: [3, 1] });
  assert.equal(first.count, 2);
  assert.ok(first.has({ stream_id: 'a', offset: '3' }));
  assert.ok(!first.has({ stream_id: 'a', offset: 2 }) && !first.has({ stream_id: 'b', offset: 3 }));
  assert.equal((await load({ a: [1, 3] })).fingerprint, first.fingerprint);
  assert.notEqual((await load({ a: [1, 2] })).fingerprint, first.fingerprint);
});

test('the signal search stops when the marks cannot be read', async () => {
  await assert.rejects(loadReplacedRecords({ rpc: async () => ({ data: null, error: { message: 'no function' } }) }), /replaced_records_read_failed/);
});
