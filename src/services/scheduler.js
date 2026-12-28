/**
 * Atlas Internal Scheduler Service
 * Source adapters persist observations. Domain 3 derives civic signal candidates later.
 */
import dotenv from 'dotenv';
dotenv.config();

import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

import { supabase } from '../lib/supabaseClient.js';
import { countStreamEvents, recordActionReceipt } from './actionReceiptService.js';
import { projectStreamRuntimeSnapshot } from './streamRuntimeProjectionService.js';
import { assertCompleteAdapterReceipt } from './adapterReceiptAcceptance.js';
import { notReached, pullOutcome, recordsFromSource } from './pullOutcome.js';
import { pausedPull } from './pausedPulls.js';
import { markReplacedRecords } from './replacedRecords.js';
import { pausedSignalSearch, signalCopyingEnabled, signalSearchPausedResult } from './signalSearchSwitches.js';
import { startupJobsStatus } from './startupJobs.js';
import {
  createPullTurns, readLastRun, rememberRunsEnabled, FIRST_LOOK_MS, LOOK_EVERY_MS,
} from './pullTurns.js';

const STATE = process.env.ATLAS_STATE || 'WA';
const STATE_FIPS = STATE === 'WA' ? '53' : STATE;
const HOUR = 60 * 60 * 1000;

// A pull named in pausedPulls.js stays in this list and is not run. A pull
// whose `needsKey` is not set on the server is recorded as not run.
const ADAPTER_REGISTRY = [
  {
    name: 'courtlistener',
    module: '../adapters/courtListenerAdapter.js',
    // Once a day since 2026-12-24: at most 40 pages a run, continuing from the
    // saved cursor when there is more (see courtListenerAdapter.js).
    fn: 'runScheduledCourtListener',
    args: {},
    intervalMs: 24 * HOUR,
    priority: 'high',
  },
  {
    name: 'openstates',
    module: '../adapters/openStatesAdapter.js',
    fn: 'ingestOpenStatesSignals',
    args: { jurisdiction: STATE.toLowerCase() },
    intervalMs: 24 * HOUR,
    priority: 'high',
  },
  // propublica: retired from the daily runs 2026-12-22. It held every run
  // (source metadata it can't verify) and is replaced by irs_eo_bmf (IRS
  // exempt-organization file by EIN, PR 177) plus the Form 990 filings read
  // from the returns themselves. The adapter file stays; restore this entry
  // to bring it back.
  {
    name: 'cfpb_complaints',
    module: '../adapters/cfpbComplaintsAdapter.js',
    fn: 'runScheduledCfpbComplaints',
    args: {},
    intervalMs: 24 * HOUR,
    priority: 'high',
  },
  {
    name: 'wa_ag_consumer_complaints',
    module: '../adapters/waAgConsumerComplaintsAdapter.js',
    fn: 'runScheduledWaAgComplaints',
    args: {},
    intervalMs: 24 * HOUR,
    priority: 'high',
  },
  {
    name: 'or_doj_consumer_complaints',
    module: '../adapters/oregonConsumerComplaintsAdapter.js',
    fn: 'ingestOregonConsumerComplaints',
    args: { limit: 5000 },
    intervalMs: 24 * HOUR,
    priority: 'high',
  },
  {
    name: 'nyc_311_service_requests',
    module: '../adapters/nyc311ServiceRequestsAdapter.js',
    fn: 'ingestNyc311ServiceRequests',
    args: { limit: 5000 },
    intervalMs: 24 * HOUR,
    priority: 'medium',
  },
  {
    name: 'chicago_311_service_requests',
    module: '../adapters/chicago311ServiceRequestsAdapter.js',
    fn: 'ingestChicago311ServiceRequests',
    args: { limit: 5000 },
    intervalMs: 24 * HOUR,
    priority: 'medium',
  },
  { name: 'regulations_gov', module: '../adapters/federalRegisterAdapter.js', fn: 'runScheduledFederalRules', args: {}, intervalMs: 24 * HOUR, priority: 'medium' },
  { name: 'regulations_gov_comments', module: '../adapters/regulationsGovAdapter.js', fn: 'ingestRegulationsDocketComments', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'grants_gov', module: '../adapters/grantsGovAdapter.js', fn: 'ingestGrantsGovSignals', args: {}, intervalMs: 24 * HOUR, priority: 'medium' },
  { name: 'osha_inspections', module: '../adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaSignals', args: { state: STATE }, intervalMs: 24 * HOUR, priority: 'medium' },
  { name: 'osha_wa_history', module: '../adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaStateHistory', args: { state: STATE }, intervalMs: 7 * 24 * HOUR, priority: 'low' },
  { name: 'osha_violations', module: '../adapters/oshaInspectionsAdapter.js', fn: 'ingestOshaCitationHistory', args: { state: STATE }, intervalMs: 7 * 24 * HOUR, priority: 'low' },
  { name: 'dol_whd_violations', module: '../adapters/dolWhdAdapter.js', fn: 'ingestWhdSignals', args: {}, intervalMs: 24 * HOUR, priority: 'medium' },
  { name: 'cms_nh_provider_info', module: '../adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsProviderInfoSignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'cms_nh_provider_info_national', module: '../adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsProviderInfoSignals', args: { national: true }, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'cms_nh_health_deficiencies', module: '../adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsHealthDeficiencySignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'cms_nh_fire_safety_deficiencies', module: '../adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsFireSafetySignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'cms_nh_penalties', module: '../adapters/cmsNursingHomeAdapter.js', fn: 'ingestCmsPenaltySignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'epa_echo', module: '../adapters/epaEchoAdapter.js', fn: 'ingestEpaSignals', args: { state: STATE }, intervalMs: 24 * HOUR, priority: 'medium' },
  { name: 'census_acs', module: '../adapters/censusAcsAdapter.js', fn: 'ingestCensusSignals', args: { state: STATE_FIPS }, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'usda_snap', module: '../adapters/usdaSnapAdapter.js', fn: 'ingestSnapSignals', args: { state: STATE }, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'hud_fmr', module: '../adapters/hudHousingAdapter.js', fn: 'ingestHudSignals', args: { stateCode: STATE_FIPS }, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'bls_employment', module: '../adapters/blsEmploymentAdapter.js', fn: 'ingestBlsSignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'fec_campaign_finance', module: '../adapters/fecCampaignFinanceAdapter.js', fn: 'runScheduledFecOrgReceipts', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'sec_edgar', module: '../adapters/secEdgarAdapter.js', fn: 'ingestSecCompanyFilings', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'usaspending_stack_awards', module: '../adapters/usaSpendingAdapter.js', fn: 'ingestUsaSpendingStackAwards', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'federal_audits', module: '../adapters/federalAuditAdapter.js', fn: 'runScheduledFederalAudits', args: { state: STATE }, needsKey: 'FAC_API_KEY', intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'sam_entities', module: '../adapters/samEntitiesAdapter.js', fn: 'runScheduledSamEntities', args: { state: STATE }, needsKey: 'SAM_API_KEY', intervalMs: 24 * HOUR, priority: 'low' },
  { name: 'irs_eo_bmf', module: '../adapters/irsExemptOrgAdapter.js', fn: 'ingestIrsEoBmf', args: { state: STATE }, intervalMs: 7 * 24 * HOUR, priority: 'low' },
  { name: 'opensecrets_lda', module: '../adapters/openSecretsAdapter.js', fn: 'ingestOpenSecretsSignals', args: {}, intervalMs: 7 * 24 * HOUR, priority: 'low' },
  { name: 'fara_foreign_agents', module: '../adapters/faraForeignAgentsAdapter.js', fn: 'ingestFaraSignals', args: {}, intervalMs: 24 * HOUR, priority: 'low' },
];

const ADAPTER_STREAM_IDS = Object.freeze({
  courtlistener: 'court_listener',
  openstates: 'open_states',
  propublica: 'pro_publica',
  cfpb_complaints: 'cfpb_complaints',
  wa_ag_consumer_complaints: 'wa_ag_consumer_complaints',
  or_doj_consumer_complaints: 'or_doj_consumer_complaints',
  nyc_311_service_requests: 'nyc_311_service_requests',
  chicago_311_service_requests: 'chicago_311_service_requests',
  regulations_gov: 'regulations_gov',
  regulations_gov_comments: 'regulations_gov_comments',
  grants_gov: 'grants_gov',
  osha_inspections: 'osha_inspections',
  osha_wa_history: 'osha_inspections',
  osha_violations: 'osha_violations',
  dol_whd_violations: 'dol_whd_violations',
  cms_nh_provider_info: 'cms_nh_provider_info',
  cms_nh_provider_info_national: 'cms_nh_provider_info_national',
  cms_nh_health_deficiencies: 'cms_nh_health_deficiencies',
  cms_nh_fire_safety_deficiencies: 'cms_nh_fire_safety_deficiencies',
  cms_nh_penalties: 'cms_nh_penalties',
  epa_echo: 'epa_echo',
  census_acs: 'census_acs',
  usda_snap: 'usda_snap',
  hud_fmr: 'hud_housing',
  bls_employment: 'bls_employment',
  fec_campaign_finance: 'fec_schedule_a_receipts',
  sec_edgar: 'sec_edgar',
  usa_spending: 'usa_spending',
  usaspending_stack_awards: 'usaspending_stack_awards',
  federal_audits: 'federal_audits',
  sam_entities: 'sam_entities',
  irs_eo_bmf: 'irs_eo_bmf',
  opensecrets_lda: 'open_secrets',
  fara_foreign_agents: 'fara_foreign_agents',
});

// Pulls that save a source's published files and load no records, so they have
// no stream. They take turns with the others and can be paused the same way.
// The file's own check for a new release makes a weekly look cheap.
const FILE_PULLS = [
  { name: 'exclusion_files_federal', module: '../adapters/exclusionListFiles.js', fn: 'saveExclusionListFiles', args: { list: 'federal' }, intervalMs: 7 * 24 * HOUR, priority: 'low', filesOnly: true },
  { name: 'exclusion_files_washington', module: '../adapters/exclusionListFiles.js', fn: 'saveExclusionListFiles', args: { list: 'washington' }, intervalMs: 7 * 24 * HOUR, priority: 'low', filesOnly: true },
];
const ALL_PULLS = [...ADAPTER_REGISTRY, ...FILE_PULLS];

const scheduledAdapters = () => ALL_PULLS.filter((adapter) => !pausedPull(adapter.name));

const adapterState = new Map();
let schedulerRunning = false;
let schedulerStartedAt = null;
let domain3State = { running: false, lastRun: null, lastResult: null, errors: 0 };
let streamProjectionState = { running: false, lastRun: null, lastResult: null, errors: 0 };
let observationSummaryState = { running: false, lastRun: null, lastResult: null, errors: 0 };

function summarizeAdapterResult(result) {
  return {
    ingested_count: Number(result?.ingested_count ?? result?.events_inserted ?? result?.count ?? 0),
    replayed_count: Number(result?.replayed_count ?? result?.replays_suppressed ?? 0),
    source_count: recordsFromSource(result),
    status: result?.status ?? null,
  };
}

async function persistRunReceipt(params) {
  try {
    return await recordActionReceipt(params);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(`[scheduler] receipt ${params.targetId}: ${message.slice(0, 180)}`);
    return { action_receipt_hash: null, receipt_error: message.slice(0, 500) };
  }
}

// One run of a pull that saves files only: no stream, no event counts.
export async function runFilePull(adapter, state, initiator) {
  const start = Date.now();
  let run;
  try {
    const mod = await import(adapter.module);
    run = await mod[adapter.fn](adapter.args);
  } catch (error) {
    run = { status: 'failed', error: error instanceof Error ? error.message : String(error) };
  }
  const [status, outcomeStatus, outcome] = {
    completed: ['ok', 'completed', run.saved > 0 ? 'files_saved' : 'no_new_files'],
    held: ['skipped', 'skipped', run.reason],
  }[run.status] ?? ['error', 'failed', 'failed'];
  const failures = (run.files ?? []).filter((file) => file.outcome === 'failed').map((file) => `${file.file ?? 'storage'}: ${file.reason}`);
  const error = run.error ?? (failures.join('; ') || null);
  const completedAt = new Date().toISOString();
  const result = {
    status, outcome, ...(error ? { error: error.slice(0, 500) } : {}),
    saved: run.saved ?? 0, unchanged: run.unchanged ?? 0, failed: run.failed ?? 0, files: run.files ?? [],
    elapsed: Date.now() - start,
  };
  const receipt = await persistRunReceipt({
    actionType: 'adapter_run', initiator, targetId: adapter.name, requestedAt: new Date(start).toISOString(), completedAt,
    outcomeStatus, request: { adapter_name: adapter.name }, result,
  });
  state.lastRun = completedAt;
  state.lastResult = { ...result, action_receipt_hash: receipt.action_receipt_hash, receipt_error: receipt.receipt_error ?? null };
  state.errors = status === 'error' ? (state.errors || 0) + 1 : 0;
  console.log(`[scheduler] [files] ${adapter.name} outcome=${outcome} saved=${result.saved} unchanged=${result.unchanged} failed=${result.failed}`);
  return state.lastResult;
}

async function runAdapter(adapter, { initiator = 'scheduler' } = {}) {
  const start = Date.now();
  const requestedAt = new Date(start).toISOString();
  const streamId = ADAPTER_STREAM_IDS[adapter.name];
  const state = adapterState.get(adapter.name) || { running: false, lastRun: null, lastResult: null, errors: 0 };
  if (state.running) return { status: 'already_running' };
  const paused = pausedPull(adapter.name);
  if (paused) return { status: 'skipped', outcome: 'pull_paused', stream_id: streamId ?? null, paused };

  state.running = true;
  adapterState.set(adapter.name, state);
  let beforeEventCount = null;

  try {
    if (adapter.filesOnly) return await runFilePull(adapter, state, initiator);
    if (!streamId) throw new Error(`Adapter ${adapter.name} has no canonical stream binding`);
    const { data: stream, error: streamError } = await supabase
      .from('streams')
      .select('stream_id,status')
      .eq('stream_id', streamId)
      .maybeSingle();
    if (streamError) throw streamError;

    const missingKey = adapter.needsKey && !process.env[adapter.needsKey] ? adapter.needsKey : null;
    if (!stream || stream.status !== 'active' || missingKey) {
      beforeEventCount = stream ? await countStreamEvents(streamId) : null;
      const completedAt = new Date().toISOString();
      const result = {
        status: 'skipped',
        outcome: !stream ? 'stream_not_registered' : stream.status !== 'active' ? `stream_${stream.status}` : 'not_run_key_missing',
        ...(missingKey ? { missing_key: missingKey } : {}),
        stream_id: streamId,
        elapsed: Date.now() - start,
      };
      const receipt = await persistRunReceipt({
        actionType: 'adapter_run', initiator, targetId: streamId, requestedAt, completedAt,
        outcomeStatus: 'skipped', beforeEventCount, afterEventCount: beforeEventCount,
        request: { adapter_name: adapter.name }, result,
      });
      state.lastRun = completedAt;
      state.lastResult = { ...result, action_receipt_hash: receipt.action_receipt_hash, receipt_error: receipt.receipt_error ?? null };
      return state.lastResult;
    }

    beforeEventCount = await countStreamEvents(streamId);
    const mod = await import(adapter.module);
    const fn = mod[adapter.fn];
    if (!fn) throw new Error(`Function ${adapter.fn} not found in ${adapter.module}`);
    const adapterResult = await fn(adapter.args || {});
    assertCompleteAdapterReceipt(adapterResult);
    const elapsed = Date.now() - start;
    const afterEventCount = await countStreamEvents(streamId);
    const eventDelta = afterEventCount - beforeEventCount;
    const replacedRecords = await markReplacedRecords(supabase, streamId);
    const summary = summarizeAdapterResult(adapterResult);
    const { outcome, nothing_new: nothingNew } = pullOutcome(adapterResult, eventDelta);
    const missing = notReached(adapterResult);
    const completedAt = new Date().toISOString();
    const result = {
      status: 'ok', outcome, stream_id: streamId,
      reported_inserted: summary.ingested_count,
      reported_replayed: summary.replayed_count,
      source_count: summary.source_count,
      before_event_count: beforeEventCount,
      after_event_count: afterEventCount,
      event_delta: eventDelta,
      ...(nothingNew ? { nothing_new: nothingNew } : {}),
      ...(missing ? { not_reached: missing } : {}),
      ...(replacedRecords.length ? { replaced_records: replacedRecords } : {}),
      elapsed,
    };
    const receipt = await persistRunReceipt({
      actionType: 'adapter_run', initiator, targetId: streamId, requestedAt, completedAt,
      outcomeStatus: 'completed', beforeEventCount, afterEventCount,
      request: { adapter_name: adapter.name }, result,
    });
    state.lastRun = completedAt;
    state.lastResult = { ...result, action_receipt_hash: receipt.action_receipt_hash, receipt_error: receipt.receipt_error ?? null };
    state.errors = 0;
    console.log(`[scheduler] [OK] ${adapter.name} event_delta=${eventDelta} source_count=${summary.source_count} outcome=${outcome}`);
    return state.lastResult;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const completedAt = new Date().toISOString();
    let afterEventCount = beforeEventCount;
    if (beforeEventCount !== null && streamId) {
      try { afterEventCount = await countStreamEvents(streamId); } catch { /* preserve before count */ }
    }
    const partialPersisted = beforeEventCount !== null && afterEventCount !== null
      && afterEventCount > beforeEventCount;
    if (partialPersisted) await markReplacedRecords(supabase, streamId);
    const result = {
      status: 'error',
      error: message.slice(0, 500),
      stream_id: streamId ?? null,
      elapsed: Date.now() - start,
      outcome: error?.outcome ?? (error?.source_hold ? (partialPersisted ? 'partial_held' : 'held') : 'failed'),
      source_hold: error?.source_hold ?? null,
    };
    const receipt = await persistRunReceipt({
      actionType: 'adapter_run', initiator, targetId: streamId ?? adapter.name, requestedAt, completedAt,
      outcomeStatus: 'failed', beforeEventCount, afterEventCount,
      request: { adapter_name: adapter.name }, result,
    });
    state.lastRun = completedAt;
    state.lastResult = { ...result, action_receipt_hash: receipt.action_receipt_hash, receipt_error: receipt.receipt_error ?? null };
    state.errors = (state.errors || 0) + 1;
    console.error(`[scheduler] [FAIL] ${adapter.name}: ${message.slice(0, 180)}`);
    return state.lastResult;
  } finally {
    state.running = false;
    adapterState.set(adapter.name, state);
  }
}

const DOMAIN3_CHILD_TIMEOUT_MS = 30 * 60 * 1000;

// One Domain 3 cycle runs in a child process (see
// scripts/run-domain3-bridge-cycle.mjs): the replay window's heap
// never enters this long-lived web process, and the OS reclaims
// it whole when the child exits. The child prints one receipt
// line; everything else on its stdout (dotenv tips, logs) is
// ignored.
function runDomain3BridgeInChild() {
  return new Promise((resolve, reject) => {
    const scriptPath = fileURLToPath(new URL('../../scripts/run-domain3-bridge-cycle.mjs', import.meta.url));
    const child = spawn(process.execPath, [scriptPath], { env: process.env, stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    const timer = setTimeout(() => { child.kill('SIGKILL'); }, DOMAIN3_CHILD_TIMEOUT_MS);
    child.stdout.on('data', (chunk) => { if (stdout.length < 4_000_000) stdout += chunk; });
    child.stderr.on('data', (chunk) => { if (stderr.length < 20_000) stderr += chunk; });
    child.on('error', (spawnError) => {
      clearTimeout(timer);
      reject(spawnError);
    });
    child.on('close', (code) => {
      clearTimeout(timer);
      const receiptLine = stdout.split('\n').filter((line) => line.startsWith('BRIDGE_CYCLE_RESULT ')).pop();
      if (!receiptLine) {
        reject(new Error(`Domain 3 child exited (code ${code}) without a result receipt. stderr tail: ${stderr.slice(-300)}`));
        return;
      }
      try {
        const receipt = JSON.parse(receiptLine.slice('BRIDGE_CYCLE_RESULT '.length));
        if (!receipt.ok) {
          reject(new Error(receipt.error || 'Domain 3 child reported failure'));
          return;
        }
        resolve(receipt.result);
      } catch (parseError) {
        reject(new Error(`Domain 3 child receipt unparseable: ${parseError.message}`));
      }
    });
  });
}

async function runDomain3Bridge() {
  const paused = pausedSignalSearch();
  if (paused) return signalSearchPausedResult(paused);
  if (domain3State.running) return { status: 'already_running' };
  domain3State.running = true;
  const start = Date.now();
  try {
    const result = await runDomain3BridgeInChild();
    const bridgeFailed = Number(result?.bridge?.failed ?? 0);
    const retirementFailed = Number(result?.retirement_bridge?.failed ?? 0);
    const partial = result?.status !== 'completed' || bridgeFailed > 0 || retirementFailed > 0;
    domain3State.lastRun = new Date().toISOString();
    domain3State.lastResult = {
      status: partial ? 'partial' : 'ok',
      elapsed: Date.now() - start,
      detection_run_id: result?.bridge?.detection_run_id ?? result?.detection?.run_id ?? null,
      candidates_seen: Number(result?.bridge?.candidates_seen ?? 0),
      bridged: Number(result?.bridge?.bridged ?? 0),
      idempotent: Number(result?.bridge?.idempotent ?? 0),
      failed: bridgeFailed + retirementFailed,
      bridge_failed: bridgeFailed,
      retirement_failed: retirementFailed,
    };
    domain3State.errors = partial ? domain3State.errors + 1 : 0;
    return domain3State.lastResult;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    domain3State.lastRun = new Date().toISOString();
    domain3State.lastResult = { status: 'error', error: message.slice(0, 500), elapsed: Date.now() - start };
    domain3State.errors += 1;
    return domain3State.lastResult;
  } finally {
    domain3State.running = false;
  }
}

async function runObservationSummaryRefresh() {
  if (observationSummaryState.running) return { status: 'already_running' };
  observationSummaryState.running = true;
  const start = Date.now();
  try {
    // The Supabase front door intermittently returns 520s tonight
    // (the same flakiness hits adapter receipt persists), so a
    // failed refresh retries before it reports: the summary simply
    // stays at its previous refresh until one attempt lands.
    const retryDelaysMs = [0, 10_000, 30_000];
    let data = null;
    let lastError = null;
    for (let attempt = 0; attempt < retryDelaysMs.length; attempt += 1) {
      if (retryDelaysMs[attempt] > 0) {
        await new Promise((resolve) => setTimeout(resolve, retryDelaysMs[attempt]));
      }
      const result = await supabase.rpc('refresh_atlas_observation_type_summary_v1');
      if (!result?.error) {
        data = result.data;
        lastError = null;
        break;
      }
      lastError = result.error;
    }
    if (lastError) throw lastError;
    observationSummaryState.lastRun = new Date().toISOString();
    observationSummaryState.lastResult = { status: 'ok', elapsed: Date.now() - start, groups: data ?? null };
    observationSummaryState.errors = 0;
    console.log(`[scheduler] [observation-summary] refreshed groups=${data ?? '?'} elapsed=${Date.now() - start}ms`);
    return observationSummaryState.lastResult;
  } catch (error) {
    const message = String(error?.message || error?.code || 'unknown_error').replace(/\s+/g, ' ').slice(0, 500);
    observationSummaryState.lastRun = new Date().toISOString();
    observationSummaryState.lastResult = { status: 'error', error: message, elapsed: Date.now() - start };
    observationSummaryState.errors += 1;
    console.error(`[scheduler] [observation-summary] ${message.slice(0, 180)}`);
    return observationSummaryState.lastResult;
  } finally {
    observationSummaryState.running = false;
  }
}

async function runStreamRuntimeProjection() {
  if (streamProjectionState.running) return { status: 'already_running' };
  streamProjectionState.running = true;
  const start = Date.now();
  try {
    const result = await projectStreamRuntimeSnapshot({
      adapterRegistry: ADAPTER_REGISTRY,
      adapterStreamIds: ADAPTER_STREAM_IDS,
    });
    streamProjectionState.lastRun = new Date().toISOString();
    streamProjectionState.lastResult = { status: 'ok', elapsed: Date.now() - start, ...result };
    streamProjectionState.errors = 0;
    console.log(`[scheduler] [stream-projection] projected=${result.stream_count ?? result.streams_registered ?? 0} hash=${String(result.snapshot_hash || '').slice(0,12)}`);
    return streamProjectionState.lastResult;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    streamProjectionState.lastRun = new Date().toISOString();
    streamProjectionState.lastResult = { status: 'error', error: message.slice(0, 500), elapsed: Date.now() - start };
    streamProjectionState.errors += 1;
    console.error(`[scheduler] [stream-projection] ${message.slice(0,180)}`);
    return streamProjectionState.lastResult;
  } finally {
    streamProjectionState.running = false;
  }
}

export function adapterInitialDelayMs(priority, tierIndex = 0) {
  const base = priority === 'high' ? 30_000 : priority === 'medium' ? 120_000 : 300_000;
  const index = Number.isFinite(tierIndex) && tierIndex > 0 ? Math.floor(tierIndex) : 0;
  return base + index * 20_000;
}

// The daily observation summary refresh is coordinated with ingestion
// (Codex review, PR #121): it starts once every adapter has completed its
// first run of this process, so the day's new observations are summarized
// the same day instead of waiting for the next daily tick. A fallback
// timer starts the cycle anyway if an adapter hangs.
let adaptersAwaitingFirstRun = new Set();
let observationSummaryCycleStarted = false;

function startObservationSummaryCycle() {
  if (observationSummaryCycleStarted) return;
  observationSummaryCycleStarted = true;
  const observationSummaryIntervalMs = 24 * HOUR;
  console.log('[scheduler] Observation summary refresh scheduled every 24h');
  runObservationSummaryRefresh();
  setInterval(() => runObservationSummaryRefresh(), observationSummaryIntervalMs);
}

function noteAdapterFirstRunComplete(adapterName) {
  if (!adaptersAwaitingFirstRun.delete(adapterName)) return;
  if (adaptersAwaitingFirstRun.size === 0) startObservationSummaryCycle();
}

function scheduleAdapter(adapter, tierIndex = 0) {
  const initialDelay = adapterInitialDelayMs(adapter.priority, tierIndex);
  setTimeout(async () => {
    try {
      await runAdapter(adapter);
    } finally {
      noteAdapterFirstRunComplete(adapter.name);
    }
    setInterval(() => runAdapter(adapter), adapter.intervalMs);
  }, initialDelay);
  console.log(`[scheduler] Scheduled ${adapter.name} (${adapter.priority})`);
}

// Pulls take turns from the recorded time of their last run (see
// pullTurns.js). ATLAS_SCHEDULER_REMEMBER_RUNS=false brings back the
// earlier behaviour: in-memory timers, every pull run on every start.
let pullTurns = null;

function restoreLastRun(adapter, last) {
  const state = adapterState.get(adapter.name) || { running: false, lastRun: null, lastResult: null, errors: 0 };
  if (state.lastRun) return;
  adapterState.set(adapter.name, { ...state, lastRun: last.completed_at, lastResult: last.result_json ?? null });
}

function startPullTurns() {
  pullTurns = createPullTurns({
    adapters: scheduledAdapters(),
    readLast: (name) => readLastRun(supabase, name),
    run: (adapter) => runAdapter(adapter),
    onLastRun: restoreLastRun,
    onChecked: (adapter) => noteAdapterFirstRunComplete(adapter.name),
  });
  console.log(`[scheduler] ${scheduledAdapters().length} pulls take turns from their last recorded run; ${ALL_PULLS.length - scheduledAdapters().length} paused`);
  setTimeout(() => pullTurns.look(), FIRST_LOOK_MS);
  setInterval(() => pullTurns.look(), LOOK_EVERY_MS);
}

export function startScheduler() {
  if (schedulerRunning) return;
  schedulerRunning = true;
  schedulerStartedAt = new Date().toISOString();
  adaptersAwaitingFirstRun = new Set(scheduledAdapters().map((adapter) => adapter.name));
  observationSummaryCycleStarted = false;
  if (rememberRunsEnabled()) {
    startPullTurns();
  } else {
    const tierCounters = {};
    for (const adapter of scheduledAdapters()) {
      const tierIndex = tierCounters[adapter.priority] ?? 0;
      tierCounters[adapter.priority] = tierIndex + 1;
      scheduleAdapter(adapter, tierIndex);
    }
  }

  // Daily (2026-11-17): the refresh rebuilds the 161-row summary by scanning
  // all of signal_events (~6.5s); at every-15m it ran 96x/day for data that
  // only changes when an adapter ingests, and adapters are daily now too.
  // The cycle starts when the last adapter finishes its first run (see
  // startObservationSummaryCycle); this fallback only fires if one hangs.
  const observationSummaryFallbackDelayMs = 60 * 60 * 1000;
  setTimeout(() => startObservationSummaryCycle(), observationSummaryFallbackDelayMs);

  const streamProjectionIntervalMs = 60 * 60 * 1000;
  const streamProjectionInitialDelayMs = 75_000;
  console.log('[scheduler] Atlas→Lighthouse stream runtime projection scheduled every 60m');
  setTimeout(async () => {
    await runStreamRuntimeProjection();
    setInterval(() => runStreamRuntimeProjection(), streamProjectionIntervalMs);
  }, streamProjectionInitialDelayMs);

  if (pausedSignalSearch()) {
    console.log('[scheduler] Domain 3 signal search paused, not scheduled');
  } else {
    const domain3IntervalMs = 24 * HOUR;
    const domain3InitialDelayMs = 12 * 60 * 1000;
    console.log('[scheduler] Domain 3 detection/bridge scheduled every 24h');
    setTimeout(async () => {
      await runDomain3Bridge();
      setInterval(() => runDomain3Bridge(), domain3IntervalMs);
    }, domain3InitialDelayMs);
  }
}

export async function triggerLiveDataSignalBridgeNow() {
  return runDomain3Bridge();
}

export async function triggerStreamRuntimeProjectionNow() {
  return runStreamRuntimeProjection();
}

export async function triggerBridgeDrainNow() {
  return { processed: 0, bridged: 0, errors: 0, quarantined: true, reason: 'legacy_mixed_signal_transport_disabled_use_domain3_bridge' };
}

export function getSchedulerStatus() {
  return {
    running: schedulerRunning,
    started_at: schedulerStartedAt,
    remembers_last_runs: pullTurns !== null,
    state: STATE,
    adapters: ALL_PULLS.map((adapter) => ({
      name: adapter.name,
      files_only: adapter.filesOnly === true,
      stream_id: ADAPTER_STREAM_IDS[adapter.name] ?? null,
      priority: adapter.priority,
      interval_hours: Math.round(adapter.intervalMs / HOUR),
      next_due_at: pullTurns?.nextDue(adapter.name) ?? null,
      paused: pausedPull(adapter.name),
      ...adapterState.get(adapter.name),
    })),
    live_data_signal_bridge: {
      ...domain3State,
      paused: pausedSignalSearch(),
      copies_to_lighthouse: signalCopyingEnabled(),
    },
    stream_runtime_projection: streamProjectionState,
    observation_summary_refresh: { on: schedulerRunning, ...observationSummaryState },
    startup_jobs: startupJobsStatus(),
    legacy_bridge: { scheduled: false, quarantined: true, reason: 'legacy_mixed_signal_transport_disabled' },
  };
}

export function triggerAdapterNow(adapterName, options = {}) {
  const adapter = ALL_PULLS.find((candidate) => candidate.name === adapterName);
  if (!adapter) throw new Error(`Unknown adapter: ${adapterName}`);
  return runAdapter(adapter, { initiator: options.initiator ?? 'operator' });
}

export { ADAPTER_REGISTRY, ADAPTER_STREAM_IDS };
