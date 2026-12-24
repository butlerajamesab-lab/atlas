/**
 * Exclusion lists: saves the published files, and nothing else.
 *
 * Two lists, never added together:
 * - federal: the Inspector General's full list, and each month's exclusions
 *   and reinstatements;
 * - washington: the Health Care Authority's list, and the DSHS list.
 *
 * Private. The files hold birth dates, street addresses and old physician
 * numbers (UPIN) of named people. They are written only to the private storage
 * bucket named by ATLAS_EXCLUSION_FILES_BUCKET. This code does not create the
 * bucket. No name or other value from inside a file is ever logged, put in a
 * run record, or put in an error message; those carry counts, dates and
 * fingerprints only.
 *
 * Each published copy gets its own folder, so an earlier copy is never
 * overwritten or removed:
 *   <list>/<file>/<source's date and time>_<first 12 of the fingerprint>/<file>
 *                                                                       /receipt.json
 * A copy counts as held once its receipt is there, and the receipt is written
 * last, after the stored file has been read back and matches.
 */
import { createHash } from 'node:crypto';
import { supabase } from '../lib/supabaseClient.js';
import { readWorkbookRows } from '../services/workbookRows.js';

const OIG = 'https://oig.hhs.gov/exclusions';
const HCA = 'https://www.hca.wa.gov/assets/billers-and-providers';
const SUPPLEMENTS_PAGE = `${OIG}/leie-database-supplement-downloads/`;
const RECEIPT = 'receipt.json';
const LEIE_COLUMNS = [
  'LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME', 'GENERAL', 'SPECIALTY', 'UPIN', 'NPI', 'DOB',
  'ADDRESS', 'CITY', 'STATE', 'ZIP', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE',
];

// `leastShare`: a new copy with fewer entries than this share of the last one
// is not saved as good. The full federal list loses only reinstated people.
const FILES = {
  federal: [
    { file: 'UPDATED.csv', url: `${OIG}/downloadables/UPDATED.csv`, format: 'csv', columns: LEIE_COLUMNS, leastShare: 0.9 },
  ],
  washington: [
    { file: 'termination-exclusion.xlsx', url: `${HCA}/termination-exclusion.xlsx`, format: 'xlsx', columns: ['Name', 'License #', 'NPI # or P1 #', 'Date of Exclusion', 'Action'], leastShare: 0.5 },
    { file: 'termination-exclusion-dshs.xlsx', url: `${HCA}/termination-exclusion-dshs.xlsx`, format: 'xlsx', columns: ['Name', 'Location Address', 'DSHS License Number', 'Date of Exclusion', 'P1 ID'], leastShare: 0.5 },
  ],
};

/** A failure whose message is safe to record: a code, never file contents. */
class ExclusionFileError extends Error {}
const fail = (code) => { throw new ExclusionFileError(code); };
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');

/** Counts entries without keeping any of their text. */
function countCsvEntries(bytes, columns) {
  const firstLine = bytes.subarray(0, bytes.indexOf(0x0a)).toString('utf8').replace(/^\uFEFF/, '').trim();
  if (firstLine !== columns.join(',')) fail('columns_changed');
  if (bytes.at(-1) !== 0x0a) fail('file_cut_short');
  let rows = 0;
  let commas = 0;
  let quoted = false;
  for (const byte of bytes) {
    if (byte === 0x22) quoted = !quoted;
    else if (quoted) continue;
    else if (byte === 0x2c) commas += 1;
    else if (byte === 0x0a) {
      if (commas !== columns.length - 1) fail('row_with_wrong_number_of_columns');
      rows += 1;
      commas = 0;
    }
  }
  if (quoted) fail('file_cut_short');
  return rows - 1;
}

function countWorkbookEntries(bytes, columns) {
  let rows;
  try {
    rows = readWorkbookRows(bytes);
  } catch {
    return fail('workbook_unreadable');
  }
  const cell = (value) => (value ?? '').replace(/\s+/g, ' ').trim();
  const header = rows.findIndex((row) => row.length === columns.length && columns.every((name, i) => cell(row[i]) === name));
  if (header < 0) fail('columns_changed');
  return rows.slice(header + 1).filter((row) => row.some((value) => cell(value))).length;
}

export function countEntries({ format, columns }, bytes) {
  if (bytes.length === 0) fail('file_empty');
  const rows = format === 'csv' ? countCsvEntries(bytes, columns) : countWorkbookEntries(bytes, columns);
  if (rows === 0) fail('no_entries');
  return rows;
}

/** The monthly files the source lists today, oldest first. */
export function supplementFiles(html) {
  const links = new Map([...html.matchAll(/exclusions\/downloadables\/(\d{4}\/(\d{4}(?:excl|rein)\.csv))/g)]
    .map(([, path, file]) => [file, path]));
  if (links.size === 0) fail('supplements_page_lists_no_files');
  return [...links].sort(([a], [b]) => a.localeCompare(b)).map(([file, path]) => ({
    file, url: `${OIG}/downloadables/${path}`, format: 'csv', columns: LEIE_COLUMNS, leastShare: 0.5,
  }));
}

export async function fetchPublished(url, { since } = {}) {
  let response;
  try {
    response = await fetch(url, {
      headers: { 'User-Agent': 'AtlasStreamingEngine/1.0', 'Accept-Encoding': 'identity', ...(since ? { 'If-Modified-Since': since } : {}) },
      signal: AbortSignal.timeout(5 * 60 * 1000),
    });
    if (response.status === 304) return { unchanged: true };
    if (!response.ok) fail(`source_answered_${response.status}`);
    const bytes = Buffer.from(await response.arrayBuffer());
    const stated = response.headers.get('content-length');
    if (stated !== null && !response.headers.get('content-encoding') && Number(stated) !== bytes.length) fail('file_cut_short');
    return { bytes, lastModified: response.headers.get('last-modified') };
  } catch (error) {
    if (error instanceof ExclusionFileError) throw error;
    return fail('source_not_reached');
  }
}

/** The private bucket, opened with the server key. Refuses one that is missing or public. */
export async function openPrivateBucket(client, bucketName) {
  const { data, error } = await client.storage.getBucket(bucketName);
  if (error || !data) fail('storage_place_not_found');
  if (data.public !== false) fail('storage_place_is_public');
  const files = client.storage.from(bucketName);
  return {
    async folders(path) {
      const names = [];
      for (let offset = 0; ; offset += 100) {
        const page = await files.list(path, { limit: 100, offset });
        if (page.error) fail('storage_list_failed');
        names.push(...page.data.map((entry) => entry.name));
        if (page.data.length < 100) return names;
      }
    },
    async read(path) {
      const { data: blob, error: readError } = await files.download(path);
      if (readError) fail('storage_read_failed');
      return Buffer.from(await blob.arrayBuffer());
    },
    // Never replaces a stored file. One already there is read back by the caller.
    async write(path, bytes, contentType) {
      const { error: writeError } = await files.upload(path, bytes, { contentType, upsert: false });
      if (writeError && !/exist|duplicate/i.test(`${writeError.message} ${writeError.error ?? ''}`)) fail('storage_write_failed');
    },
  };
}

/** The receipt of the newest copy held, or null. Folder names sort by the source's time. A folder with no receipt is an unfinished save. */
async function lastCopy(store, folder) {
  for (const name of (await store.folders(folder)).sort().reverse()) {
    if ((await store.folders(`${folder}/${name}`)).includes(RECEIPT)) {
      return JSON.parse((await store.read(`${folder}/${name}/${RECEIPT}`)).toString('utf8'));
    }
  }
  return null;
}

async function saveIfNew(list, source, { store, fetchFile, now }) {
  const folder = `${list}/${source.file}`;
  const last = await lastCopy(store, folder);
  const { unchanged, bytes, lastModified } = await fetchFile(source.url, { since: last?.last_modified });
  if (unchanged) return { file: source.file, outcome: 'unchanged' };

  const fingerprint = sha256(bytes);
  if (fingerprint === last?.sha256) return { file: source.file, outcome: 'unchanged' };
  const entries = countEntries(source, bytes);
  if (last && entries < last.entries * source.leastShare) fail(`much_smaller_than_last_copy:${entries}_of_${last.entries}`);

  const readAt = now().toISOString();
  const dated = lastModified && Number.isFinite(Date.parse(lastModified)) ? new Date(lastModified).toISOString() : null;
  const path = `${folder}/${(dated ?? readAt).slice(0, 19).replaceAll(':', '')}Z_${fingerprint.slice(0, 12)}`;
  // Held already under the same date, though it isn't the copy looked at above.
  if ((await store.folders(path)).includes(RECEIPT)) return { file: source.file, outcome: 'unchanged' };
  const receipt = {
    list, file: source.file, source_address: source.url,
    last_modified: dated ? lastModified : null, read_at: readAt,
    bytes: bytes.length, entries, sha256: fingerprint,
  };
  await store.write(`${path}/${source.file}`, bytes, source.format === 'csv' ? 'text/csv' : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  if (sha256(await store.read(`${path}/${source.file}`)) !== fingerprint) fail('stored_copy_differs');
  await store.write(`${path}/${RECEIPT}`, Buffer.from(`${JSON.stringify(receipt, null, 2)}\n`), 'application/json');
  return { file: source.file, outcome: 'saved', path, source_date: dated, bytes: bytes.length, entries, sha256: fingerprint };
}

/**
 * Looks at one list and saves each file that is new. One file failing does not
 * stop the others; the failure is in the result. With no storage place set, or
 * one that is missing or public, nothing is fetched.
 */
export async function saveExclusionListFiles({ list }, {
  bucketName = process.env.ATLAS_EXCLUSION_FILES_BUCKET,
  openStore = (name) => openPrivateBucket(supabase, name),
  fetchFile = fetchPublished,
  now = () => new Date(),
  sleep = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); }),
} = {}) {
  if (!Object.hasOwn(FILES, list)) throw new Error('exclusion_list_unknown');
  if (!bucketName) return { list, status: 'held', reason: 'storage_place_not_set', saved: 0, unchanged: 0, failed: 0, files: [] };

  const files = [];
  const attempt = async (file, run) => {
    try {
      return await run();
    } catch (error) {
      files.push({ file, outcome: 'failed', reason: error instanceof ExclusionFileError ? error.message : 'unexpected_error' });
      return null;
    }
  };
  const store = await attempt(null, () => openStore(bucketName));
  if (store) {
    const sources = [...FILES[list]];
    if (list === 'federal') {
      const listed = await attempt('supplements page', async () => supplementFiles((await fetchFile(SUPPLEMENTS_PAGE)).bytes.toString('utf8')));
      sources.push(...(listed ?? []));
    }
    for (const source of sources) {
      const outcome = await attempt(source.file, () => saveIfNew(list, source, { store, fetchFile, now }));
      if (outcome) files.push(outcome);
      await sleep(1000);
    }
  }
  const count = (outcome) => files.filter((file) => file.outcome === outcome).length;
  const failed = count('failed');
  return { list, status: failed ? 'failed' : 'completed', saved: count('saved'), unchanged: count('unchanged'), failed, files };
}
