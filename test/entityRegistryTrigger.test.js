import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const read = (path) => readFileSync(new URL(`../src/schema/${path}`, import.meta.url), 'utf8');
const statements = (path) => read(path).replace(/^--.*$/gm, '').split(';').map((text) => text.trim()).filter(Boolean);

test('the change only turns one trigger off, and the undo only turns it back on', () => {
  const only = (action) => ['begin', "set local lock_timeout = '5s'", `alter table atlas.entity_registry ${action} trigger trg_bridge_entity`, 'commit'];
  assert.deepEqual(statements('20261224_entity_registry_trigger_off.sql'), only('disable'));
  assert.deepEqual(statements('rollback/20261224_entity_registry_trigger_off_rollback.sql'), only('enable'));
});

test('each recorded definition still has the fingerprint the live database gave it', () => {
  const record = read('record/2026-06-search-order-change.sql');
  const md5 = (text) => createHash('md5').update(text).digest('hex');
  const functions = [...record.matchAll(/^-- function (\S+) fingerprint (\w{32})\n([\s\S]*?\n\$function\$);\n/gm)];
  const views = [...record.matchAll(/^-- view (\S+) fingerprint (\w{32})\nCREATE OR REPLACE VIEW .*\n([\s\S]*?;)\n(?=\n|$)/gm)];
  assert.equal(functions.length, 21);
  assert.equal(views.length, 22, '18 from June and 4 changed again since');
  for (const [, name, fingerprint, text] of functions) assert.equal(md5(`${text}\n`), fingerprint, name);
  for (const [, name, fingerprint, text] of views) assert.equal(md5(text), fingerprint, name);
});
