// Fetch CMS Form 2567 documents from Care Compare (pilot +
// document layer), Alexander's 2567 build, 2026-11-09.
//
// Two modes:
//   --probe   Try every declared candidate URL per target and
//             receipt the outcome (status, bytes, sha256, PDF
//             magic). Posts nothing. This is how the unverified
//             kind slugs get verified or eliminated from clean
//             egress (Render), because medicare.gov refuses this
//             workspace's sandbox egress with a 403.
//   (default) For each target, take the FIRST candidate that
//             answers with a real PDF, hash the bytes, and post a
//             document signal through the governed ingest door
//             under (cms_nh / us_state_WA) — the pilot tuple; the
//             national document family mirrors the deficiency
//             families' split when it is built.
//
// A target no candidate answers for is reported in the summary's
// failures and exits non-zero — unknown stays unknown, labeled.
//
// Usage:
//   node scripts/fetchCms2567.mjs --ccn 505442 \
//     --target health:2026-03-04 --target fire:2026-03-04 [--probe]
//

import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';

import axios from 'axios';

import {
  buildForm2567Url,
  form2567Candidates,
  isPdfBytes,
  normalizeForm2567Document,
  FORM_2567_MODULE_HINT,
} from '../src/adapters/cmsForm2567Adapter.js';
import { readForm2567Text, bindForm2567Citations } from '../src/adapters/cmsForm2567Text.js';
import { postSignalsToAtlas } from '../src/adapters/ingestClient.js';
import { readFileSync, writeFileSync } from 'node:fs';
import { withRetry } from './loadCmsNationalBulk.mjs';

async function defaultHttpGetBytes(url) {
  try {
    const response = await axios.get(url, {
      responseType: 'arraybuffer',
      timeout: 90000,
      headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)' },
      validateStatus: () => true,
    });
    return { status: response.status, bytes: Buffer.from(response.data) };
  } catch (error) {
    return { status: null, bytes: Buffer.alloc(0), error: String(error?.message ?? error).slice(0, 200) };
  }
}

// Probe every candidate for one target. Returns the receipts and
// the first answering PDF (if any) so fetch mode never downloads
// twice.
export async function probeForm2567Target({ ccn, category, surveyDate, httpGetBytes = defaultHttpGetBytes }) {
  const receipts = [];
  let found = null;
  for (const { kind, url } of form2567Candidates(ccn, category, surveyDate)) {
    const { status, bytes, error } = await httpGetBytes(url);
    const isPdf = status === 200 && isPdfBytes(bytes);
    const receipt = {
      kind,
      url,
      status,
      bytes: bytes?.length ?? 0,
      is_pdf: isPdf,
      sha256: isPdf ? createHash('sha256').update(bytes).digest('hex') : null,
      ...(error ? { error } : {}),
    };
    receipts.push(receipt);
    if (isPdf && !found) found = { ...receipt, body: bytes };
  }
  return { ccn, category, survey_date: surveyDate, receipts, found };
}

export async function runForm2567({ ccn, targets, probe = false, apiBaseUrl, state = 'WA', httpGetBytes, post = null, log = console.log, retrievedAt = new Date().toISOString() }) {
  const results = [];
  const failures = [];
  for (const { category, surveyDate } of targets) {
    const outcome = await probeForm2567Target({ ccn, category, surveyDate, httpGetBytes });
    for (const r of outcome.receipts) {
      log(`[cms-2567] ${ccn} ${category} ${surveyDate} ${r.kind}: status=${r.status} bytes=${r.bytes} pdf=${r.is_pdf}${r.sha256 ? ` sha256=${r.sha256}` : ''}`);
    }
    // The per-candidate receipts ride in the summary itself:
    // stdout log lines scroll out of a job's retrievable log
    // window, the closing summary does not.
    const candidateReceipts = outcome.receipts.map(({ body, ...receipt }) => receipt);
    if (!outcome.found) {
      failures.push({ category, survey_date: surveyDate, error: 'no candidate answered with a PDF' });
      results.push({ category, survey_date: surveyDate, found: false, candidates: candidateReceipts });
      continue;
    }
    const entry = {
      category,
      survey_date: surveyDate,
      found: true,
      kind: outcome.found.kind,
      source_url: outcome.found.url,
      bytes: outcome.found.bytes,
      sha256: outcome.found.sha256,
      candidates: candidateReceipts,
    };
    if (!probe) {
      const signal = normalizeForm2567Document({
        ccn,
        state,
        surveyDate,
        category,
        kind: outcome.found.kind,
        sourceUrl: outcome.found.url,
        sha256: outcome.found.sha256,
        bytes: outcome.found.bytes,
        retrievedAt,
      });
      const poster = post ?? (async (signals) => withRetry(() => postSignalsToAtlas({
        sourceId: 'cms_nh',
        jurisdictionId: 'us_state_WA',
        moduleHint: FORM_2567_MODULE_HINT,
        signals,
        apiBaseUrl,
        batchSize: 25,
      })));
      const result = await poster([signal]);
      entry.ingested_count = result.ingested_count ?? 0;
      entry.replayed_count = result.replayed_count ?? 0;
      entry.records_failed = result.records_failed ?? 0;
    }
    results.push(entry);
  }
  return { ccn, probe, results, failures };
}

export function parseForm2567Args(argv) {
  const args = { ccn: null, targets: [], probe: false, state: 'WA' };
  for (let i = 0; i < argv.length; i += 1) {
    const flag = argv[i];
    const value = argv[i + 1];
    if (flag === '--ccn' && value) {
      args.ccn = value;
      i += 1;
    } else if (flag === '--target' && value) {
      const [category, surveyDate] = value.split(':');
      if (!category || !/^\d{4}-\d{2}-\d{2}$/.test(surveyDate ?? '')) {
        throw new Error(`cms_2567_bad_target: ${value} (want category:YYYY-MM-DD)`);
      }
      args.targets.push({ category, surveyDate });
      i += 1;
    } else if (flag === '--state' && value) {
      args.state = value.toUpperCase();
      i += 1;
    } else if (flag === '--probe') {
      args.probe = true;
    } else if (flag.startsWith('--')) {
      throw new Error(`cms_2567_unknown_flag: ${flag}`);
    }
  }
  if (!args.ccn) throw new Error('cms_2567_ccn_required: pass --ccn');
  if (!args.targets.length) throw new Error('cms_2567_targets_required: pass at least one --target');
  return args;
}

// ---------------------------------------------------------------
// Document lane batch (2026-12-10): fetch every report in a targets
// file (scripts/build-2567-targets.mjs), read its text, bind each
// citation to its CMS row, and post one document signal per report.
//   --targets-file F   targets JSON (required for batch)
//   --only CCN:DATE    restrict to one target (repeatable)
//   --limit N          first N targets after --only
//   --delay-ms N       pause between requests (default 1500)
//   --dry-run          fetch and read, post nothing
//   --out F            write the run report (receipts per target)
// Unknown stays unknown: a report that no kind answers for is a
// labeled failure in the run report, never a guess.
// ---------------------------------------------------------------

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function runForm2567Batch({
  targets,
  state = 'WA',
  dryRun = false,
  delayMs = 1500,
  httpGetBytes = defaultHttpGetBytes,
  post = null,
  apiBaseUrl,
  readText = readForm2567Text,
  log = console.log,
  retrievedAt = () => new Date().toISOString(),
}) {
  const results = [];
  let first = true;
  for (const target of targets) {
    const rows = target.rows.map(([tag, grade]) => ({ ccn: target.ccn, survey_date: target.survey_date, tag, scope_severity: grade }));
    const entry = { ccn: target.ccn, survey_date: target.survey_date, attempts: [], documents: [], text_errors: [], quarantined: [] };
    const seen = new Set();
    for (const kind of target.kinds) {
      if (!first && delayMs > 0) await sleep(delayMs);
      first = false;
      const url = buildForm2567Url(target.ccn, 'health', kind, target.survey_date);
      const { status, bytes, error } = await httpGetBytes(url);
      const isPdf = status === 200 && isPdfBytes(bytes);
      const sha256 = isPdf ? createHash('sha256').update(bytes).digest('hex') : null;
      entry.attempts.push({ kind, url, status, bytes: bytes?.length ?? 0, is_pdf: isPdf, sha256, ...(error ? { error } : {}) });
      if (!isPdf || seen.has(sha256)) continue;
      seen.add(sha256);
      let textLayer = null;
      let binding = null;
      try {
        textLayer = await readText(bytes);
        binding = bindForm2567Citations(textLayer, rows);
      } catch (err) {
        // An unreadable PDF is a receipt, not a document: it never
        // counts toward documents read or targets served.
        entry.text_errors.push({ kind, sha256, error: String(err?.message ?? err).slice(0, 200) });
        continue;
      }
      const doc = {
        kind,
        sha256,
        source_url: url,
        header_matches_target: textLayer.header.ccn === target.ccn && textLayer.header.survey_date === target.survey_date,
        citations: textLayer.citations.length,
        bound: binding.bound.filter((b) => b.row).length,
        checks_failed: binding.bound.flatMap((b) => b.checks.filter((c) => c.pass === false).map((c) => `${b.tag}:${c.check}`)),
        checks_unmapped: binding.bound.flatMap((b) => b.checks.filter((c) => c.pass === null).map((c) => `${b.tag}:${c.check}`)),
        rows_without_text: binding.rows_without_text.map((r) => r.tag),
        unread: textLayer.unread,
      };
      // A report whose own header names another home or another date
      // is never posted under this target's identity: it is held with
      // its receipt, and the run counts it.
      if (!doc.header_matches_target) {
        entry.quarantined.push({ ...doc, reason: 'header_mismatch', header: { ccn: textLayer.header.ccn, survey_date: textLayer.header.survey_date } });
        continue;
      }
      if (!dryRun) {
        const signal = normalizeForm2567Document({
          ccn: target.ccn, state, surveyDate: target.survey_date, category: 'health', kind,
          sourceUrl: url, sha256, bytes: bytes.length, retrievedAt: retrievedAt(), textLayer, binding,
        });
        const poster = post ?? (async (signals) => withRetry(() => postSignalsToAtlas({
          sourceId: 'cms_nh', jurisdictionId: 'us_state_WA', moduleHint: FORM_2567_MODULE_HINT, signals, apiBaseUrl, batchSize: 1,
        })));
        const result = await poster([signal]);
        doc.ingested_count = result.ingested_count ?? 0;
        doc.replayed_count = result.replayed_count ?? 0;
        doc.records_failed = result.records_failed ?? 0;
      }
      entry.documents.push(doc);
    }
    if (!entry.documents.length) {
      entry.failure = entry.quarantined.length ? 'report header did not match the target'
        : entry.text_errors.length ? 'PDF arrived but its text could not be read'
          : 'no kind answered with a PDF';
    }
    log(`[cms-2567] ${entry.ccn} ${entry.survey_date}: ${entry.documents.length ? entry.documents.map((d) => `${d.kind} citations=${d.citations} bound=${d.bound}${d.checks_failed?.length ? ` FAILED=${d.checks_failed.join(',')}` : ''}`).join('; ') : entry.failure}`);
    results.push(entry);
  }
  const docs = results.flatMap((r) => r.documents);
  return {
    targets: results.length,
    targets_with_document: results.filter((r) => r.documents.length).length,
    targets_failed: results.filter((r) => r.failure).length,
    documents: docs.length,
    citations_read: docs.reduce((n, d) => n + (d.citations ?? 0), 0),
    citations_bound: docs.reduce((n, d) => n + (d.bound ?? 0), 0),
    documents_with_failed_checks: docs.filter((d) => d.checks_failed?.length).length,
    documents_quarantined: results.reduce((n, r) => n + r.quarantined.length, 0),
    text_errors: results.reduce((n, r) => n + r.text_errors.length, 0),
    dry_run: dryRun,
    results,
  };
}

export function parseBatchArgs(argv) {
  const args = { targetsFile: null, only: [], limit: null, delayMs: 1500, dryRun: false, out: null, state: 'WA' };
  for (let i = 0; i < argv.length; i += 1) {
    const flag = argv[i];
    const value = argv[i + 1];
    if (flag === '--targets-file') { args.targetsFile = value; i += 1; }
    else if (flag === '--only') { args.only.push(value); i += 1; }
    else if (flag === '--limit') { args.limit = Number(value); i += 1; }
    else if (flag === '--delay-ms') { args.delayMs = Number(value); i += 1; }
    else if (flag === '--out') { args.out = value; i += 1; }
    else if (flag === '--state') { args.state = value.toUpperCase(); i += 1; }
    else if (flag === '--dry-run') args.dryRun = true;
    else throw new Error(`cms_2567_unknown_flag: ${flag}`);
  }
  if (!args.targetsFile) throw new Error('cms_2567_targets_file_required');
  return args;
}

export function selectTargets(all, { only = [], limit = null } = {}) {
  let picked = all;
  if (only.length) {
    const wanted = new Set(only);
    picked = all.filter((t) => wanted.has(`${t.ccn}:${t.survey_date}`));
  }
  return Number.isInteger(limit) && limit > 0 ? picked.slice(0, limit) : picked;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv.includes('--targets-file')) {
    const args = parseBatchArgs(process.argv.slice(2));
    const file = JSON.parse(readFileSync(args.targetsFile, 'utf8'));
    const targets = selectTargets(file.targets, args);
    const apiBaseUrl = process.env.ATLAS_PUBLIC_URL || 'https://atlas.columbiacitycustomllc.com';
    const summary = await runForm2567Batch({ targets, state: args.state, dryRun: args.dryRun, delayMs: args.delayMs, apiBaseUrl });
    const report = { source: 'cms_2567_document_lane', built_from: file.built_from, ...summary };
    if (args.out) writeFileSync(args.out, `${JSON.stringify(report, null, 1)}\n`);
    const { results, ...totals } = report;
    console.log(JSON.stringify(totals, null, 2));
    process.exit(0);
  }
  const args = parseForm2567Args(process.argv.slice(2));
  const apiBaseUrl = process.env.ATLAS_PUBLIC_URL || 'https://atlas.columbiacitycustomllc.com';
  const summary = await runForm2567({ ...args, apiBaseUrl });
  console.log(JSON.stringify({ ok: summary.failures.length === 0, source: 'cms_2567', ...summary }, null, 2));
  if (summary.failures.length) process.exitCode = 1;
}
