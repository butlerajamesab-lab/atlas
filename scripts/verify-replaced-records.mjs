#!/usr/bin/env node
/**
 * Proves src/schema/20261224_replaced_records.sql on an EMPTY test database,
 * using the repository's own save functions and real source rows:
 *   - 25 different federal rules stored without a record ID all stay counted;
 *   - a corrected record is counted once, and its older copy is untouched;
 *   - complaints that arrive without their number are never taken for copies;
 *   - a court opinion whose link changed is still one opinion;
 *   - going back to the earlier code moves the mark back;
 *   - the undo takes the marks away and leaves every stored row identical.
 *
 * Usage: TEST_DATABASE_URL=postgresql://... node scripts/verify-replaced-records.mjs
 * It creates schemas and roles, so never point it at a live database.
 */
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { normalizeWaAgComplaint } from '../src/adapters/waAgConsumerComplaintsAdapter.js';

const url = process.env.TEST_DATABASE_URL;
if (!url) throw new Error('TEST_DATABASE_URL is required: an empty test database');
const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');
const PSQL = [url, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-f', '-'];
const sql = (text) => execFileSync('psql', PSQL, { input: text, encoding: 'utf8', stdio: 'pipe' }).trim();
const cut = (source, start, end) => {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  assert.ok(from >= 0 && to > from, start);
  return source.slice(from, to + end.length);
};

assert.equal(sql("select count(*) from pg_namespace where nspname = 'atlas'"), '0', 'the test database must be empty');

const identity = read('src/schema/20260731_signal_event_identity_and_live_data_detection.sql');
sql(`
create role anon; create role authenticated; create role service_role;
create schema atlas; create schema private; create schema extensions; create extension pgcrypto schema extensions;
create table public.signal_events (stream_id text not null, "offset" bigint not null, "timestamp" timestamptz not null,
  signal_type text not null, spacetime jsonb not null, provenance jsonb not null, payload jsonb not null default '{}',
  source_id text not null, jurisdiction_id text not null, module_hint text not null,
  ingested_at timestamptz not null default now(), event_identity_hash text, primary key (stream_id, "offset"));
create table atlas.signal_event_ingest_run (run_id uuid primary key, stream_id text, status text not null, records_seen integer,
  events_inserted integer, replays_suppressed integer, cursor_before bigint, cursor_after bigint,
  partial_completion boolean, error_message text, started_at timestamptz default now(), completed_at timestamptz);
create table public.atlas_observation_type_summary_mat (stream_id text, observation_classification text, module_hint text,
  jurisdiction_id text, observation_count bigint, identity_bound_observation_count bigint, first_observed_at timestamptz,
  latest_observed_at timestamptz, latest_ingested_at timestamptz, refreshed_at timestamptz not null default now());
create table private.lighthouse_stream_export_allowlist (stream_id text primary key, export_enabled boolean not null default true);
insert into private.lighthouse_stream_export_allowlist values ('court_listener'), ('regulations_gov'), ('wa_ag_consumer_complaints');
${cut(identity, 'create or replace function atlas.signal_event_identity_hash_v1(', '$function$;')}
${cut(identity, 'create or replace function atlas.signal_event_source_record_key_v1(', '$function$;')}
${cut(identity, 'create table if not exists atlas.signal_event_identity (', '\n);')}
`);
sql(read('src/schema/20261219_no_confidence_identity_hash_v2.sql'));
const migration = read('src/schema/20261224_replaced_records.sql');
sql(migration);

const save = (rows) => {
  const receipt = JSON.parse(sql(`select public.persist_signal_event_batch_v2($rows$${JSON.stringify(rows)}$rows$::jsonb);`));
  assert.equal(receipt.status, 'completed', receipt.error_message);
  return receipt.events_inserted;
};
const mark = (stream) => JSON.parse(sql(`select public.atlas_mark_replaced_signal_events_v1('${stream}');`)).replaced;
const counted = (stream) => {
  sql('select public.refresh_atlas_observation_type_summary_v1();');
  const summary = Number(sql(`select coalesce(sum(observation_count), 0) from public.atlas_observation_type_summary_mat where stream_id = '${stream}';`));
  const copied = Number(sql(`select count(*) from public.get_lighthouse_signal_events('${stream}', 0, 1000);`));
  assert.equal(summary, copied, 'the summary and the copy function count the same');
  return summary;
};

// 25 different rules, read May 10, 2026, all stored without a record ID.
const rules = JSON.parse(read('test/fixtures/regulations-stored-without-id-2026-05-10.json'));
assert.equal(save(rules), 25);
assert.equal(sql("select count(distinct source_record_key) from atlas.signal_event_identity where stream_id = 'regulations_gov'"), '1');
assert.equal(mark('regulations_gov'), 0);
assert.equal(counted('regulations_gov'), 25);

// Complaint 745402 names no business. The earlier code stored a made-up name.
const complaint = JSON.parse(read('test/fixtures/source-rows-2026-12-24.json')).wa_ag_no_business;
const asStored = (record) => {
  const { not_stated_by_source: _blank, ...signal } = normalizeWaAgComplaint(record);
  return { ...signal, stream_id: 'wa_ag_consumer_complaints', source_id: 'wa_ag', jurisdiction_id: 'us_state_WA', module_hint: 'consumer' };
};
const corrected = asStored(complaint);
const earlier = { ...corrected, payload: { ...corrected.payload, business_name: 'Unknown Business' } };
const markedNameIsBlank = () => sql(`select payload->>'business_name' is null from public.signal_events
  join atlas.signal_event_replaced using (stream_id, "offset") where stream_id = 'wa_ag_consumer_complaints'`);
assert.equal(save([earlier]), 1);
assert.equal(save([corrected]), 1);
assert.equal(mark('wa_ag_consumer_complaints'), 1);
assert.equal(markedNameIsBlank(), 'f', 'the made-up name is the older copy');
assert.equal(counted('wa_ag_consumer_complaints'), 1);
assert.equal(save([earlier]), 0);
assert.equal(mark('wa_ag_consumer_complaints'), 1);
assert.equal(markedNameIsBlank(), 't', 'the mark moves back when the earlier version is read again');
assert.equal(counted('wa_ag_consumer_complaints'), 1);

// The same complaint with its number left out: Atlas makes an ID from the date,
// business, city and category, which another complaint could share. Two such
// rows with different statuses stay two, though their made-up ID is the same.
const { id: _number, ...unnumbered } = complaint;
const withoutNumber = [asStored(unnumbered), asStored({ ...unnumbered, status: null })];
assert.equal(withoutNumber[0].payload.external_id, withoutNumber[1].payload.external_id);
assert.equal(save(withoutNumber), 2);
assert.equal(mark('wa_ag_consumer_complaints'), 1);
assert.equal(counted('wa_ag_consumer_complaints'), 3);

// One opinion was read twice on Nov 5, 2026, after it moved to another
// case page, so its link and its record key changed. It is one opinion.
// Its case name and numbers here are made up.
const [beforeMove, afterMove] = JSON.parse(read('test/fixtures/court-opinion-moved-case-page-2026-11-05.json'));
assert.equal(save([beforeMove]), 1);
assert.equal(save([afterMove]), 1);
assert.equal(sql("select count(distinct source_record_key) from atlas.signal_event_identity where stream_id = 'court_listener'"), '2');
assert.equal(mark('court_listener'), 1);
assert.equal(sql(`select payload->>'cluster_id' from public.signal_events join atlas.signal_event_replaced using (stream_id, "offset") where stream_id = 'court_listener'`), '20311');
assert.equal(counted('court_listener'), 1);

assert.throws(() => mark('sec_edgar'), /stream_not_listed/);
assert.equal(sql(`select has_function_privilege('anon', 'public.atlas_mark_replaced_signal_events_v1(text)', 'execute')
  or has_function_privilege('authenticated', 'public.atlas_replaced_signal_events_v1()', 'execute')`), 'f');

const stored = () => sql(`select md5(string_agg(event::text, '|' order by stream_id, "offset")) from public.signal_events event`);
const before = stored();
sql(read('src/schema/rollback/20261224_replaced_records_rollback.sql'));
assert.equal(stored(), before);
assert.equal(sql("select to_regclass('atlas.signal_event_replaced') is null"), 't');
assert.equal(counted('wa_ag_consumer_complaints'), 4);
sql(migration);
console.log('replaced records: 25 rules without an ID all counted; a corrected record counted once; complaints without a number all counted; a moved opinion counted once; undo leaves stored rows identical');
