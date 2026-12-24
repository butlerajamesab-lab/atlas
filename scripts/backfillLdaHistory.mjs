// Backfill for Senate LDA lobbying filings through the FIXED
// normalizer (PR #105, 2026-11-08).
//
// Why this exists (measured 2026-11-09): the open_secrets stream
// holds 1,680 events spanning posted dates 2026-08-17 → 2026-11-07,
// and ZERO of them carry activity_details — the whole held set
// predates the PR #105 deploy, and the adapter's draw at the time was
// only the 25 most recent filings of a rolling 90-day window, so
// busy days were sampled rather than covered: 1,655 of the 27,432
// filings posted in that window are held (counted 2026-12-24). The
// scheduled pull now reads every filing posted since the newest one
// held; this script fills the window behind it. It pages the
// full held window through the fixed normalizer and posts it
// through the same governed door (senate_lda / us_federal /
// lobbying). Enriched filings carry a new identity (their payload
// changed) and land alongside the thin originals; retirement of
// the thin set is the derivation layer's business, not the
// backfill's.
//
// Execution: one-off Render jobs in the Atlas service's own
// environment. Posts go to the service's public URL
// (ATLAS_PUBLIC_URL, defaulting to the Atlas custom domain).
// Inert in the deployed service: nothing imports it.
//
// Usage:
//   node scripts/backfillLdaHistory.mjs [--from 2026-08-17]
//        [--to 2026-11-09] [--from-page 13] [--max-pages 500]
//

import { pathToFileURL } from 'node:url';

import { pullLobbyingFilings } from '../src/adapters/openSecretsAdapter.js';

export const LDA_BACKFILL_DEFAULT_FROM = '2026-08-17';

// The scheduled pull and this script read and store filings the same way.
export function runLdaBackfill(options = {}) {
  return pullLobbyingFilings({ from: LDA_BACKFILL_DEFAULT_FROM, ...options });
}

export function parseLdaBackfillArgs(argv) {
  const args = { from: LDA_BACKFILL_DEFAULT_FROM, to: null, fromPage: 1, maxPages: 1500 };
  const dateRe = /^\d{4}-\d{2}-\d{2}$/;
  for (let i = 0; i < argv.length; i += 1) {
    const flag = argv[i];
    const value = argv[i + 1];
    if (flag === '--from' && value) {
      if (!dateRe.test(value)) throw new Error(`lda_backfill_bad_from_date: ${value}`);
      args.from = value; i += 1;
    } else if (flag === '--to' && value) {
      if (!dateRe.test(value)) throw new Error(`lda_backfill_bad_to_date: ${value}`);
      args.to = value; i += 1;
    } else if (flag === '--from-page' && value) {
      args.fromPage = Math.max(1, parseInt(value, 10) || 1); i += 1;
    } else if (flag === '--max-pages' && value) {
      args.maxPages = Math.max(1, parseInt(value, 10) || 1500); i += 1;
    } else if (flag.startsWith('--')) {
      throw new Error(`lda_backfill_unknown_flag: ${flag}`);
    }
  }
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = parseLdaBackfillArgs(process.argv.slice(2));
  const apiBaseUrl = process.env.ATLAS_PUBLIC_URL || 'https://atlas.columbiacitycustomllc.com';
  const summary = await runLdaBackfill({ ...args, apiBaseUrl });
  console.log(JSON.stringify({ ok: summary.records_failed === 0, ...summary }, null, 2));
  if (summary.records_failed > 0) process.exitCode = 1;
}
