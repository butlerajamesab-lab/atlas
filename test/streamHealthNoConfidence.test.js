import test from 'node:test';
import assert from 'node:assert/strict';
import { evaluateStreamHealth } from '../src/services/streamHealthInvestigation.js';

const stream = { stream_id: 'cms_nursing_home_deficiencies_wa', module_hint: 'atlas', jurisdiction_id: 'us-wa' };
const now = Date.now();
const event = (minutesAgo) => ({
  timestamp: new Date(now - minutesAgo * 60000).toISOString(),
  provenance: { channel: 'external', source_system: 'cms' },
});

test('a fresh stream whose records carry no confidence is healthy, with no pattern', () => {
  const { alert, patterns } = evaluateStreamHealth({ stream, events: [event(30), event(10)], fromOffset: 0, toOffset: 1 });
  assert.equal(alert.severity, 'info');
  assert.equal(patterns.length, 0);
  assert.equal('confidence' in alert.evidence, false);
});

test('a stale stream still raises a high alert, and the pattern carries no confidence value', () => {
  const { alert, patterns } = evaluateStreamHealth({ stream, events: [event(3 * 24 * 60)], fromOffset: 0, toOffset: 0 });
  assert.equal(alert.severity, 'high');
  assert.equal(patterns.length, 1);
  assert.equal('confidence' in patterns[0], false);
});
