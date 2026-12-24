// First load of the Washington nursing home report stream, and one-off
// runs of the same pull the scheduler makes every two weeks.
//
//   node scripts/loadWaNursingHomeReports.mjs --prepare OUT.jsonl [--held DIR]
//       Runs the pull and writes the records to a file; posts nothing.
//       With --held, a file already downloaded to DIR/<license>/<folder>/...
//       is used when its size equals what the state serves today, so the
//       state is asked for its headers only. Stops and resumes: records
//       already in OUT.jsonl are not read again.
//   node scripts/loadWaNursingHomeReports.mjs --post FILE.jsonl[.gz] --sha256 HEX
//       Posts prepared records. Refuses a file whose fingerprint differs.
//   node scripts/loadWaNursingHomeReports.mjs [--license 1383] [--max N]
//       Pulls from the state and posts.

import { createHash } from 'node:crypto';
import { appendFileSync, existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { gunzipSync } from 'node:zlib';

import { combineIngestReceipts, postSignalsToAtlas } from '../src/adapters/ingestClient.js';
import { createFortressClient, ingestWaNursingHomeReports, WA_NH_REPORTS_MODULE_HINT } from '../src/adapters/waDshsNursingHomeAdapter.js';
import { WA_DSHS_JURISDICTION_ID, WA_DSHS_SOURCE_ID } from '../src/adapters/waDshsAdapter.js';
import { evaluateAdapterCliReceipt } from '../src/services/adapterReceiptAcceptance.js';

// Answers a PDF request from disk when the held copy is still the one the
// state serves. Everything else goes to the state.
export function heldFilesFirst(fortress, directory) {
  return async (method, url, options) => {
    const held = /\/RCSForms\/NH\/(.+\.pdf)$/i.exec(decodeURIComponent(new URL(url).pathname));
    const file = held && path.join(directory, held[1]);
    if (method !== 'GET' || !file || !existsSync(file)) return fortress(method, url, options);
    const head = await fortress('HEAD', url);
    const bytes = readFileSync(file);
    if (head.status === 200 && Number(head.headers['content-length']) === bytes.length) return { ...head, bytes };
    return fortress(method, url, options);
  };
}

export function readPrepared(file) {
  if (!existsSync(file)) return [];
  const bytes = readFileSync(file);
  const body = file.endsWith('.gz') ? gunzipSync(bytes) : bytes;
  return body.toString('utf8').split('\n').filter(Boolean).map((line) => JSON.parse(line));
}

export async function prepare(out, { held, fortress = createFortressClient(), ...options } = {}) {
  const stored = new Map();
  for (const { provenance } of readPrepared(out)) {
    stored.set(provenance.source_url, [{ etag: provenance.source_etag, sha256: provenance.source_file_sha256 }]);
  }
  return ingestWaNursingHomeReports({
    fortress: held ? heldFilesFirst(fortress, held) : fortress,
    readStored: async () => stored,
    post: async (_, signals) => {
      appendFileSync(out, signals.map((signal) => `${JSON.stringify(signal)}\n`).join(''));
      return { accepted: true, status: 'completed', ingested_count: signals.length, records_seen: signals.length };
    },
    maxNewDocuments: Infinity,
    recheckMonths: -1, // a resumed run trusts the records already written
    ...options,
  });
}

export async function postPrepared(file, expectedSha256, { post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const actual = createHash('sha256').update(readFileSync(file)).digest('hex');
  if (actual !== expectedSha256) throw new Error(`prepared_file_fingerprint_differs: expected ${expectedSha256}, read ${actual}`);
  const signals = readPrepared(file);
  const receipts = [];
  for (let i = 0; i < signals.length; i += 100) {
    receipts.push(await post({
      sourceId: WA_DSHS_SOURCE_ID,
      jurisdictionId: WA_DSHS_JURISDICTION_ID,
      moduleHint: WA_NH_REPORTS_MODULE_HINT,
      signals: signals.slice(i, i + 100),
      apiBaseUrl,
      batchSize: 5,
      timeoutMs: 180_000,
    }));
  }
  return combineIngestReceipts(receipts);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const argv = process.argv.slice(2);
  const value = (flag) => (argv.includes(flag) ? argv[argv.indexOf(flag) + 1] : undefined);
  const apiBaseUrl = process.env.ATLAS_PUBLIC_URL || 'https://atlas.columbiacitycustomllc.com';
  const licenses = value('--license')?.split(',') ?? null;
  const post = (moduleHint, signals) => postSignalsToAtlas({
    sourceId: WA_DSHS_SOURCE_ID, jurisdictionId: WA_DSHS_JURISDICTION_ID, moduleHint, signals, apiBaseUrl, batchSize: 5, timeoutMs: 180_000,
  });
  let receipt;
  if (value('--prepare')) receipt = await prepare(value('--prepare'), { held: value('--held'), licenses });
  else if (value('--post')) receipt = await postPrepared(value('--post'), value('--sha256'), { apiBaseUrl });
  else receipt = await ingestWaNursingHomeReports({ licenses, post, maxNewDocuments: Number(value('--max') ?? 300) });
  const { receipts: _, ...summary } = receipt;
  console.log(JSON.stringify(summary, null, 2));
  process.exitCode = evaluateAdapterCliReceipt(receipt).exit_code;
}
