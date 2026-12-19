// Alexander's rule: no confidence scores. Atlas records say where they came from,
// never how sure anyone is of them. These tests pin that no adapter writes a
// confidence value, and that the ingest path neither stores one sent by a caller
// nor defaults one.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

process.env.SUPABASE_URL = process.env.SUPABASE_URL || 'http://localhost:54321';
process.env.SUPABASE_SERVICE_ROLE_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY || 'test-key';
if (typeof globalThis.WebSocket === 'undefined') {
  globalThis.WebSocket = class InertWebSocket { addEventListener() {} removeEventListener() {} send() {} close() {} };
}
const { buildRowsForIngest, __setStreamDbOpsForTests, invalidateStreamRegistryCache } = await import('../src/services/streamStore.js');
const { validateSchema } = await import('../src/lib/validators.js');

const STREAM = { stream_id: 'alpha_stream', source_id: 'alpha', jurisdiction_id: 'us_state_wa', module_hint: 'consumer_protection', governance_contract_id: 'gov-alpha', status: 'active' };
__setStreamDbOpsForTests({
  async fetchRegistry() { return [STREAM]; },
  async fetchStreamById(id) { return id === STREAM.stream_id ? STREAM : null; },
  async fetchStreamsBySource(src) { return src === STREAM.source_id ? [STREAM] : []; },
});

test('no adapter source writes a confidence field', () => {
  const dir = new URL('../src/adapters/', import.meta.url);
  const offenders = readdirSync(dir).filter((f) => f.endsWith('.js') && !f.endsWith('.test.js'))
    .filter((f) => /\bconfidence(_basis)?\s*:/.test(readFileSync(new URL(f, dir), 'utf8')));
  assert.deepEqual(offenders, []);
});

test('ingest drops a confidence sent by a caller and defaults none', async () => {
  invalidateStreamRegistryCache();
  const signals = [
    { timestamp: '2026-12-01T00:00:00Z', provenance: { channel: 'api', confidence: 0.95, confidence_basis: 'x' }, payload: { external_id: 'a', confidence: 0.4 } },
    { timestamp: '2026-12-01T00:00:00Z', provenance: { channel: 'api' }, payload: { external_id: 'b' } },
    { timestamp: '2026-12-01T00:00:00Z', payload: { external_id: 'c' } },
  ];
  const rows = await buildRowsForIngest({ source_id: 'alpha', jurisdiction_id: 'us_state_wa', module_hint: 'consumer_protection', signals });
  assert.equal(rows.length, 3);
  for (const row of rows) {
    assert.equal('confidence' in row.provenance, false);
    assert.equal('confidence_basis' in row.provenance, false);
  }
});

test('the signal event schema refuses a provenance that carries confidence', () => {
  const base = {
    stream_id: 's', offset: 0, timestamp: '2026-12-01T00:00:00.000Z', signal_type: 't',
    spacetime: { region: 'us_state_wa' }, payload: {}, source_id: 'a', jurisdiction_id: 'us_state_wa', module_hint: 'm',
  };
  assert.equal(validateSchema('signal_event.json', { ...base, provenance: { channel: 'api' } }).ok, true);
  assert.equal(validateSchema('signal_event.json', { ...base, provenance: { channel: 'api', confidence: 1 } }).ok, false);
});
