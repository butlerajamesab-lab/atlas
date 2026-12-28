#!/usr/bin/env node
/**
 * Run All Atlas Adapters
 *
 * Executes the runnable source-adapter registry sequentially and reports
 * normalized observation persistence. Adapter output is not a civic-signal count.
 * Usage: node scripts/run-all-adapters.mjs [--state WA] [--dry-run]
 */
import dotenv from 'dotenv';
import { assertCompleteAdapterReceipt, formatAdapterRunFailure } from '../src/services/adapterReceiptAcceptance.js';
import { pullOutcome } from '../src/services/pullOutcome.js';
import { pausedPull } from '../src/services/pausedPulls.js';
dotenv.config();

const STATE = process.argv.find((a, i) => process.argv[i - 1] === '--state') || 'WA';
const DRY_RUN = process.argv.includes('--dry-run');

const adapters = [
  { name: 'courtlistener', module: '../src/adapters/courtListenerAdapter.js', fn: 'runIngestCourtListener' },
  { name: 'openstates', module: '../src/adapters/openStatesAdapter.js', fn: 'ingestOpenStatesSignals' },
  { name: 'grants_gov', module: '../src/adapters/grantsGovAdapter.js', fn: 'ingestGrantsGovSignals' },
  // propublica retired 2026-12-22 (see scheduler.js); restore both entries together.
  { name: 'wa_ag_consumer_complaints', module: '../src/adapters/waAgConsumerComplaintsAdapter.js', fn: 'runScheduledWaAgComplaints', args: {} },
  { name: 'or_doj_consumer_complaints', module: '../src/adapters/oregonConsumerComplaintsAdapter.js', fn: 'ingestOregonConsumerComplaints', args: { limit: 5000 } },
  { name: 'nyc_311_service_requests', module: '../src/adapters/nyc311ServiceRequestsAdapter.js', fn: 'ingestNyc311ServiceRequests', args: { limit: 5000 } },
  { name: 'chicago_311_service_requests', module: '../src/adapters/chicago311ServiceRequestsAdapter.js', fn: 'ingestChicago311ServiceRequests', args: { limit: 5000 } },
  { name: 'census_acs', module: '../src/adapters/censusAcsAdapter.js', fn: 'ingestCensusSignals', args: { state: STATE === 'WA' ? '53' : STATE } },
  { name: 'usda_snap', module: '../src/adapters/usdaSnapAdapter.js', fn: 'ingestSnapSignals', args: { state: STATE } },
  { name: 'hud_fmr', module: '../src/adapters/hudHousingAdapter.js', fn: 'ingestHudSignals', args: { stateCode: STATE === 'WA' ? '53' : STATE } },
  { name: 'bls_employment', module: '../src/adapters/blsEmploymentAdapter.js', fn: 'ingestBlsSignals' },
  { name: 'regulations_gov', module: '../src/adapters/federalRegisterAdapter.js', fn: 'runScheduledFederalRules' },
  { name: 'regulations_gov_comments', module: '../src/adapters/regulationsGovAdapter.js', fn: 'ingestRegulationsDocketComments', args: {} },
  { name: 'fec_campaign_finance', module: '../src/adapters/fecCampaignFinanceAdapter.js', fn: 'runScheduledFecOrgReceipts', args: {} },
  { name: 'sec_edgar', module: '../src/adapters/secEdgarAdapter.js', fn: 'ingestSecCompanyFilings' },
  { name: 'usaspending_stack_awards', module: '../src/adapters/usaSpendingAdapter.js', fn: 'ingestUsaSpendingStackAwards', args: {} },
  { name: 'federal_audits', module: '../src/adapters/federalAuditAdapter.js', fn: 'runScheduledFederalAudits', args: { state: STATE } },
  { name: 'sam_entities', module: '../src/adapters/samEntitiesAdapter.js', fn: 'runScheduledSamEntities', args: { state: STATE } },
  { name: 'cfpb_complaints', module: '../src/adapters/cfpbComplaintsAdapter.js', fn: 'runScheduledCfpbComplaints', args: {} },
  { name: 'epa_echo', module: '../src/adapters/epaEchoAdapter.js', fn: 'ingestEpaSignals', args: { state: STATE } },
  { name: 'irs_eo_bmf', module: '../src/adapters/irsExemptOrgAdapter.js', fn: 'ingestIrsEoBmf', args: { state: STATE } },
  { name: 'osha_inspections', module: '../src/adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaSignals', args: { state: STATE } },
  { name: 'osha_wa_history', module: '../src/adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaStateHistory', args: { state: STATE } },
  { name: 'osha_violations', module: '../src/adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaCitationHistory', args: { state: STATE } },
  { name: 'opensecrets_lda', module: '../src/adapters/openSecretsAdapter.js', fn: 'ingestOpenSecretsSignals' },
  { name: 'fara_foreign_agents', module: '../src/adapters/faraForeignAgentsAdapter.js', fn: 'ingestFaraSignals' },
  { name: 'dol_whd_violations', module: '../src/adapters/dolWhdAdapter.js', fn: 'ingestWhdSignals' },
  { name: 'cms_nh_provider_info', module: '../src/adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsProviderInfoSignals' },
  { name: 'cms_nh_provider_info_national', module: '../src/adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsProviderInfoSignals', args: { national: true } },
  { name: 'cms_nh_health_deficiencies', module: '../src/adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsHealthDeficiencySignals' },
  { name: 'cms_nh_fire_safety_deficiencies', module: '../src/adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsFireSafetySignals' },
  { name: 'cms_nh_penalties', module: '../src/adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsPenaltySignals' },
];

console.log(`\n═══════════════════════════════════════════════════`);
console.log(`  ATLAS STREAMING ENGINE — RUNNABLE ADAPTERS`);
console.log(`  State: ${STATE} | Dry Run: ${DRY_RUN}`);
console.log(`  Adapters: ${adapters.length}`);
console.log(`═══════════════════════════════════════════════════\n`);

// The server marks older copies of a record after its own scheduled pulls. This
// runner posts records without going through that schedule, so it marks them
// itself. That needs the database settings; without them it says so once.
let markOlderCopies = async () => {};
if (!DRY_RUN && process.env.SUPABASE_URL && process.env.SUPABASE_SERVICE_ROLE_KEY) {
  const { supabase } = await import('../src/lib/supabaseClient.js');
  const { ADAPTER_STREAM_IDS } = await import('../src/services/scheduler.js');
  const { markReplacedRecords } = await import('../src/services/replacedRecords.js');
  markOlderCopies = async (name) => {
    for (const receipt of await markReplacedRecords(supabase, ADAPTER_STREAM_IDS[name])) {
      console.log(`  [MARK] ${receipt.stream_id} — ${receipt.error ? `failed: ${receipt.error}` : `older copies marked=${receipt.replaced}`}`);
    }
  };
} else if (!DRY_RUN) {
  console.log('  [NOTE] No database settings here, so older copies are not marked now. The next scheduled pull of each stream marks them.\n');
}

const results = [];
let success = 0;
let failed = 0;
let skipped = 0;
let paused = 0;

for (const adapter of adapters) {
  const start = Date.now();
  try {
    if (DRY_RUN) {
      console.log(`  [DRY] ${adapter.name} — would call ${adapter.fn}()`);
      skipped++;
      results.push({ name: adapter.name, status: 'dry_run' });
      continue;
    }

    const pause = pausedPull(adapter.name);
    if (pause) {
      console.log(`  [PAUSED] ${adapter.name} since ${pause.since}: ${pause.reason}`);
      paused++;
      results.push({ name: adapter.name, status: 'paused', ...pause });
      continue;
    }

    const mod = await import(adapter.module);
    const fn = mod[adapter.fn];
    if (!fn) {
      console.log(`  [SKIP] ${adapter.name} — function ${adapter.fn} not found`);
      skipped++;
      results.push({ name: adapter.name, status: 'missing_fn' });
      continue;
    }

    const result = await fn(adapter.args || {});
    assertCompleteAdapterReceipt(result);
    const elapsed = Date.now() - start;
    const inserted = Number(result?.ingested_count ?? result?.events_inserted ?? 0);
    const replayed = Number(result?.replayed_count ?? result?.replays_suppressed ?? 0);
    const { nothing_new: nothingNew } = pullOutcome(result, inserted);
    console.log(`  [OK]   ${adapter.name} — observations_inserted=${inserted} replayed=${replayed}${nothingNew ? ` (${nothingNew})` : ''} (${elapsed}ms)`);
    success++;
    results.push({ name: adapter.name, status: 'ok', observations_inserted: inserted, replayed, ms: elapsed });
  } catch (e) {
    const elapsed = Date.now() - start;
    const failure = formatAdapterRunFailure(adapter.name, e, elapsed);
    console.log(`  [FAIL] ${adapter.name} — ${failure.error?.slice(0, 160)} (${elapsed}ms)`);
    if (failure.source_hold) console.log(`  [HOLD] ${adapter.name} ${JSON.stringify(failure.source_hold)}`);
    failed++;
    results.push(failure);
  }
  // Also after a failed pull, which may have stored part of its records.
  await markOlderCopies(adapter.name);
}

console.log(`\n═══════════════════════════════════════════════════`);
console.log(`  RESULTS: ${success} OK | ${failed} FAILED | ${skipped} SKIPPED | ${paused} PAUSED`);
console.log(`═══════════════════════════════════════════════════\n`);

if (failed > 0) {
  console.log('Failed adapters:');
  results.filter((r) => r.status === 'error').forEach((r) => {
    console.log(`  - ${r.name}: ${r.error}`);
    if (r.source_hold) console.log(`    source_hold=${JSON.stringify(r.source_hold)}`);
  });
}

process.exit(failed > 0 || (skipped > 0 && !DRY_RUN) ? 1 : 0);
