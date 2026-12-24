#!/usr/bin/env node
/**
 * Proves src/schema/20261224_entity_registry_trigger_off.sql on an EMPTY test
 * database. The trigger, its two functions and the public view come from
 * src/schema/record/2026-06-search-order-change.sql, word for word; the three
 * tables have the live column names and types.
 *   - before: adding an organization fails, with the error seen live;
 *   - after: it can be added and changed, and nothing scores it;
 *   - undo: the trigger is back and the write fails again.
 *
 * Usage: TEST_DATABASE_URL=postgresql://... node scripts/verify-entity-registry-trigger.mjs
 * It creates schemas, so never point it at a live database.
 */
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const url = process.env.TEST_DATABASE_URL;
if (!url) throw new Error('TEST_DATABASE_URL is required: an empty test database');
const read = (path) => readFileSync(new URL(`../src/schema/${path}`, import.meta.url), 'utf8');
const sql = (text) => execFileSync('psql', [url, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-f', '-'], { input: text, encoding: 'utf8', stdio: 'pipe' }).trim();

assert.equal(sql("select count(*) from pg_namespace where nspname = 'atlas'"), '0', 'the test database must be empty');

const record = read('record/2026-06-search-order-change.sql');
const recorded = (name) => {
  const block = record.split(/^(?=-- (?:function|view|=====) )/m).find((part) => part.startsWith(`-- ${name} `));
  assert.ok(block, name);
  return block;
};
const trigger = /^CREATE TRIGGER trg_bridge_entity .*;$/m.exec(record)[0];

sql(`
create schema atlas;
create table atlas.civic_map_signals (signal_id bigserial primary key, signal_type varchar(64) not null, geography_key varchar(64),
  severity_score numeric(5,2) default 0.0, metadata_json jsonb default '{}', source_table varchar(128), source_record_id varchar(256),
  detected_at timestamptz default now(), created_at timestamptz default now());
create table atlas.entity_registry (entity_id varchar(128) primary key, entity_type varchar(32) not null, primary_name varchar(512) not null,
  canonical_address varchar(512), canonical_email varchar(256), canonical_phone varchar(32), first_seen_jurisdiction varchar(128),
  jurisdiction_count integer default 0, source_systems jsonb default '[]', is_active boolean default true,
  last_verified timestamptz default now(), created_at timestamptz default now(), updated_at timestamptz default now());
create table atlas.lighthouse_entities (entity_id varchar(128) primary key, entity_type varchar(32), primary_name varchar(512),
  canonical_address varchar(512), canonical_email varchar(256), canonical_phone varchar(32), jurisdiction_count integer, source_systems jsonb,
  first_seen_jurisdiction varchar(128), last_verified timestamptz, is_active boolean, atlas_updated_at timestamptz,
  lighthouse_ingested_at timestamptz default now(), risk_score numeric(3,2), risk_tier varchar(16), watchlist_status varchar(32) default 'none');
${recorded('view public.civic_map_signals')}
${recorded('function atlas.compute_entity_risk_tier')}
${recorded('function atlas.bridge_sync_entity_to_lighthouse')}
${trigger}
`);

// A state office as the list held it on December 24, 2026.
const add = `insert into atlas.entity_registry (entity_id, entity_type, primary_name, canonical_address, first_seen_jurisdiction, source_systems)
  values ('005463160e6f8ab43ec6cd69b139d4571c04c56e1b95fdba65f61a1276e2aa3d', 'government_agency', 'Pierce South Community Services Office', '1301 E 72nd St', 'wa', '["benefits_wa"]')`;
const count = (table) => Number(sql(`select count(*) from atlas.${table}`));

assert.throws(() => sql(add), /column "severity_score" does not exist/);
assert.equal(count('entity_registry'), 0);

sql(read('20261224_entity_registry_trigger_off.sql'));
sql(add);
sql("update atlas.entity_registry set updated_at = now()");
assert.equal(count('entity_registry'), 1);
assert.equal(count('lighthouse_entities'), 0, 'nothing is scored or copied');

const stored = () => sql('select md5(string_agg(r::text, \'|\')) from atlas.entity_registry r');
const before = stored();
sql(read('rollback/20261224_entity_registry_trigger_off_rollback.sql'));
assert.equal(stored(), before);
assert.throws(() => sql("update atlas.entity_registry set updated_at = now()"), /column "severity_score" does not exist/);

console.log('organization list: a write failed before, works with the trigger off, and the undo puts the trigger back with every row unchanged');
