import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { normalizeWhdCase } from '../src/adapters/dolWhdAdapter.js';
import { normalizeFaraRegistrant } from '../src/adapters/faraForeignAgentsAdapter.js';
import { normalizeLobbyingFiling } from '../src/adapters/openSecretsAdapter.js';
import { normalizeInspection } from '../src/adapters/oshaInspectionsAdapter.js';
import { normalizeDocument } from '../src/adapters/regulationsGovAdapter.js';
import { normalizeFederalRegisterDocument } from '../src/adapters/federalRegisterAdapter.js';
import { normalizeWaAgComplaint } from '../src/adapters/waAgConsumerComplaintsAdapter.js';
import { ONE_RECORD_STREAMS, loadReplacedRecords, markReplacedRecords } from '../src/services/replacedRecords.js';

const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), 'utf8'));
const migration = readFileSync(new URL('../src/schema/20261228_replaced_records_without_identity.sql', import.meta.url), 'utf8');

// What the database takes for the source's own number, per stream.
const ownNumber = Object.fromEntries([...migration.matchAll(/^    when '([^']+)' then '([^']+)'$/gm)].map((match) => [match[1], new RegExp(match[2])]));

test('the code and the database list the same streams', () => {
  assert.deepEqual(Object.keys(ownNumber), [...ONE_RECORD_STREAMS]);
});

test('the migration never changes a stored record', () => {
  const statements = migration.replace(/--.*$/gm, '');
  assert.doesNotMatch(statements, /(update|delete from|insert into|alter table|truncate)\s+(public\.signal_events|atlas\.signal_event_identity)\b/i);
});

test('only an ID that holds the source\'s own number can be marked', () => {
  const source = fixture('source-rows-2026-12-24.json');
  const [lobbyingFiling] = Object.values(fixture('lobbying/lda-filings-2026-12-24.json')).flat().filter((row) => row?.filing_uuid);
  const id = (signal) => String(signal.payload.external_id);
  const withNumber = {
    atlas_integrity_observations: 'whd_decl_findings_end_1766129',
    bls_employment: 'bls_LASST530000000000003_2023_01',
    census_acs: 'census_acs_2022_53001',
    cfpb_complaints: 'cfpb_25175204',
    court_listener: id(fixture('court-opinion-moved-case-page-2026-11-05.json')[0]),
    dol_whd_violations: id(normalizeWhdCase(source.whd_zero_penalty_and_no_legal_name)),
    fara_foreign_agents: id(normalizeFaraRegistrant(source.fara)),
    fec_schedule_a_receipts: 'fec_sa_1111920250265862517',
    federal_audits: '2024-06-GSAFAC-0000359788',
    grants_gov: '103313',
    hud_housing: 'hud_fmr_fy2027_5303399999',
    open_secrets: id(normalizeLobbyingFiling(lobbyingFiling)),
    or_doj_consumer_complaints: 'or_doj_FF0380-19',
    osha_inspections: id(normalizeInspection(source.osha_open)),
    regulations_gov: id(normalizeDocument(source.regulation)),
    sam_entities: 'sam_CR7HBC9EBCM1_1803',
    wa_ag_consumer_complaints: id(normalizeWaAgComplaint(source.wa_ag_complete)),
  };
  assert.deepEqual(Object.keys(withNumber), [...ONE_RECORD_STREAMS]);
  for (const [stream, value] of Object.entries(withNumber)) assert.match(value, ownNumber[stream]);
  // The other document number shapes stored on Dec 24, 2026.
  for (const number of ['ACF_FRDOC_0001-0167', 'EPA-R01-OAR-2025-0656-0019', 'EERE-2009-BT-BC-0021-2686']) assert.match(`regsgov_${number}`, ownNumber.regulations_gov);
  // The same federal rule from the Federal Register, its newer and its older kind of number.
  const { federal_register: rule2027, stored_from_regulations_gov: olderRow } = fixture('federal-rule-held-both-ways.json');
  const fromRegister = normalizeFederalRegisterDocument(rule2027).payload;
  assert.match(fromRegister.external_id, ownNumber.regulations_gov);
  assert.match('fr_C1-2026-00147', ownNumber.regulations_gov);
  assert.equal(`regsgov_${fromRegister.regulations_gov_document_id}`, olderRow.payload.external_id);
  // The HUD rows of Nov 1, 2026 say 2024 and hold 2027's studio rent. No other year was stored that way.
  assert.match('hud_fmr_2024_5300199999', ownNumber.hud_housing);
  assert.doesNotMatch('hud_fmr_2023_5300199999', ownNumber.hud_housing);

  // The number left out of the same rows, and an ID an earlier version made up.
  const { id: _a, ...complaint } = source.wa_ag_complete;
  const { case_id: _b, ...wageCase } = source.whd_zero_penalty_and_no_legal_name;
  const { activity_nr: _c, ...inspection } = source.osha_open;
  const { Registration_Number: _d, ...registrant } = source.fara;
  const { id: _e, ...rule } = source.regulation;
  assert.doesNotMatch(id(normalizeWaAgComplaint(complaint)), ownNumber.wa_ag_consumer_complaints);
  assert.doesNotMatch(id(normalizeWhdCase(wageCase)), ownNumber.dol_whd_violations);
  assert.doesNotMatch(id(normalizeInspection(inspection)), ownNumber.osha_inspections);
  assert.doesNotMatch(id(normalizeFaraRegistrant(registrant)), ownNumber.fara_foreign_agents);
  assert.doesNotMatch(id(normalizeDocument(rule)), ownNumber.regulations_gov);
  assert.doesNotMatch('atlas-cfpb-1778317220801-0', ownNumber.cfpb_complaints);
});

test('rows without an identity record are marked too, and never lower the identity count', () => {
  assert.match(migration, /left join atlas\.signal_event_identity identity\s+on identity\.stream_id = p_stream_id and identity\.canonical_offset = event\."offset"/);
  assert.match(migration, /order by one_record\.last_seen_at desc, one_record\.has_identity desc, one_record\.canonical_offset desc/);
  assert.match(migration, /stored\.identity_count - coalesce\(replaced\.identity_count, 0\)/);
});

test('the undo puts both functions back as they were', () => {
  const read = (path) => readFileSync(new URL(`../src/schema/${path}`, import.meta.url), 'utf8');
  const body = (sql, name) => sql.slice(sql.indexOf(`create or replace function public.${name}`)).split('$function$')[1];
  const undo = read('rollback/20261228_replaced_records_without_identity_rollback.sql');
  for (const [name, before] of [
    ['atlas_mark_replaced_signal_events_v1', '20261228_replaced_records_more_streams.sql'],
    ['refresh_atlas_observation_type_summary_v1', '20261224_replaced_records.sql'],
  ]) assert.equal(body(undo, name), body(read(before), name));
});

test('the manual runner marks too', () => {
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
