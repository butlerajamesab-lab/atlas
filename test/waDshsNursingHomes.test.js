// Washington's nursing home list and state reports. Every fixture was served
// by the state on 2026-12-24; in the list, staff names were replaced with
// "(name)". The PDF is a fire inspection: the November revisit first, then
// the August inspection it answers.

import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';

import { postPrepared, prepare, readPrepared } from '../scripts/loadWaNursingHomeReports.mjs';
import {
  createFortressClient, ingestWaNursingHomeDirectory, ingestWaNursingHomeReports, isReadable, parseReportList,
} from '../src/adapters/waDshsNursingHomeAdapter.js';
import { assertCompleteAdapterReceipt } from '../src/services/adapterReceiptAcceptance.js';

const fixture = (name) => readFileSync(new URL(`./fixtures/wa-dshs-nursing-homes/${name}`, import.meta.url));
const LIST = fixture('home-list.csv');
const REPORTS = fixture('1737-report-list.html');
const PDF = fixture('1737-fire-inspection-819N21.pdf');
const FORM = Buffer.from('<input type="checkbox" name="county" value="Asotin"><input type="checkbox" name="county" value="Benton">');
const DOCUMENTS = parseReportList(REPORTS.toString('utf8'));
const FIRE = DOCUMENTS.find(({ file_name: name }) => name.includes('819N21'));
const TODAY = '2026-12-24T10:00:00.000Z';

// The state's site, answering from the saved files. `files` overrides one PDF's answer.
function site({ files = {}, etag = '"v1"' } = {}) {
  const asked = [];
  const fortress = async (method, url) => {
    asked.push(`${method} ${url}`);
    const ok = (bytes, headers = {}) => ({ status: 200, headers, bytes });
    if (url.endsWith('NHAdvLookup.aspx')) return ok(FORM);
    if (url.endsWith('NHAdvResults.aspx')) return ok(LIST);
    if (url.includes('NHForms.aspx')) return ok(REPORTS);
    const headers = { etag, 'last-modified': 'Mon, 01 Dec 2025 18:00:00 GMT', 'content-length': String(PDF.length) };
    return files[url] ?? ok(method === 'HEAD' ? Buffer.alloc(0) : PDF, headers);
  };
  return { fortress, asked };
}

function atlas() {
  const posted = [];
  return {
    posted,
    post: async (_, signals) => {
      posted.push(...signals);
      return { accepted: true, status: 'completed', ingested_count: signals.length, replayed_count: 0, records_seen: signals.length, records_failed: 0, partial_completion: false, receipts: [] };
    },
  };
}

const quiet = { log: () => {}, retrievedAt: TODAY };

test('the report list gives every file its kind, month and address', () => {
  // The page's one other PDF link is the footer's notice, not a report.
  assert.equal(REPORTS.toString('utf8').match(/\.pdf"/g).length, DOCUMENTS.length + 1);
  assert.ok(DOCUMENTS.every(({ kind, posted_month: month }) => kind !== 'other' && /^20\d\d-\d\d$/.test(month)));
  assert.equal(FIRE.kind, 'fire_inspection');
  assert.ok(!/ /.test(FIRE.url));
});

test('a report keeps its pages, both inspections, each citation and where it came from', async () => {
  const { fortress } = site();
  const { post, posted } = atlas();
  const receipt = await ingestWaNursingHomeReports({ ...quiet, fortress, post, readStored: async () => new Map(), licenses: ['1737'] });
  assertCompleteAdapterReceipt(receipt);
  assert.equal(posted.length, DOCUMENTS.length);
  const { payload, provenance, timestamp } = posted.find((signal) => signal.provenance.source_url === FIRE.url);
  assert.equal(payload.cms_certification_number_ccn, '505283');
  assert.equal(payload.pages.length + payload.pages_without_text.length + payload.pages_garbled.length, payload.page_count);
  assert.deepEqual(payload.forms.map(({ survey_date: date, citations }) => [date, citations.length]), [['2025-11-14', 0], ['2025-08-14', 8]]);
  assert.deepEqual(payload.forms[1].citations[0], { tag: 'K0100', scope_severity: 'F' });
  assert.doesNotMatch(payload.pages[0].text, /Locator website/);
  assert.match(provenance.source_file_sha256, /^[0-9a-f]{64}$/);
  assert.equal(provenance.source_file_bytes, PDF.length);
  assert.equal(timestamp, '2025-12-01T18:00:00.000Z');
});

test('a second run downloads nothing it holds, and stores a file the state replaced', async () => {
  const held = new Map(DOCUMENTS.map(({ url }) => [url, [{ etag: '"v1"', sha256: 'an earlier file' }]]));
  const same = site();
  const again = atlas();
  const receipt = await ingestWaNursingHomeReports({ ...quiet, ...same, ...again, readStored: async () => held, licenses: ['1737'] });
  assertCompleteAdapterReceipt(receipt);
  assert.equal(again.posted.length, 0);
  assert.ok(!same.asked.some((line) => /^GET .*\.pdf$/.test(line)));

  const replaced = atlas();
  await ingestWaNursingHomeReports({ ...quiet, ...site({ etag: '"v2"' }), ...replaced, readStored: async () => held, licenses: ['1737'] });
  assert.deepEqual(
    replaced.posted.map((signal) => signal.provenance.source_url).sort(),
    DOCUMENTS.filter(({ posted_month: month }) => month >= '2026-09').map(({ url }) => url).sort(),
  );
});

test('a listed file the state does not serve is named; an unreadable one holds the run', async () => {
  const gone = site({ files: { [FIRE.url]: { status: 200, headers: {}, bytes: REPORTS } } });
  const run = (options) => ingestWaNursingHomeReports({ ...quiet, ...atlas(), readStored: async () => new Map(), licenses: ['1737'], ...options });
  const receipt = await run(gone);
  assert.deepEqual(receipt.documents_listed_but_not_served, [FIRE.url]);
  assertCompleteAdapterReceipt(receipt);

  const broken = await run(site({ files: { [FIRE.url]: { status: 200, headers: {}, bytes: PDF.subarray(0, 300) } } }));
  assert.equal(broken.source_hold.held_refs[0].reason, 'pdf_not_readable');
  assert.throws(() => assertCompleteAdapterReceipt(broken));
  assert.throws(() => assertCompleteAdapterReceipt({ ...receipt, source_window_incomplete: true }));
});

test('a run that reaches its limit says how many files are waiting', async () => {
  const receipt = await ingestWaNursingHomeReports({ ...quiet, ...site(), ...atlas(), readStored: async () => new Map(), licenses: ['1737'], maxNewDocuments: 2 });
  assert.equal(receipt.documents_waiting, DOCUMENTS.length - 2);
  assert.throws(() => assertCompleteAdapterReceipt(receipt), /source_window_incomplete=true/);
});

test('a page whose font has no letter table is not taken for words', () => {
  assert.equal(isReadable(fixture('garbled-page.txt').toString('utf8')), false);
});

test('the directory stores a home once, then only when it changes, without staff names', async () => {
  const first = atlas();
  assertCompleteAdapterReceipt(await ingestWaNursingHomeDirectory({ ...quiet, ...site(), ...first, readStored: async () => new Map() }));
  assert.equal(first.posted.length, 3);
  assert.ok(!JSON.stringify(first.posted).includes('(name)'));
  assert.equal(first.posted[0].payload.telephone.length, 10);

  const stored = new Map(first.posted.map(({ payload }) => [payload.license_number, payload]));
  stored.set('1737', { ...stored.get('1737'), telephone: '5090000000' });
  stored.set('9999', stored.get('1383'));
  const second = atlas();
  const receipt = await ingestWaNursingHomeDirectory({ ...quiet, ...site(), ...second, readStored: async () => stored });
  assert.deepEqual(second.posted.map(({ payload }) => payload.license_number), ['1737']);
  assert.equal(receipt.homes_unchanged, 2);
  assert.deepEqual(receipt.homes_no_longer_listed, ['9999']);
});

test('the state is asked one request at a time, and asked again once after an error', async () => {
  const waits = [];
  const answers = [{ status: 503 }, { status: 200 }, { status: 200 }];
  const fortress = createFortressClient({ send: async () => answers.shift(), sleep: async (ms) => { waits.push(ms); } });
  assert.equal((await fortress('GET', 'a')).status, 200);
  assert.equal((await fortress('GET', 'b')).status, 200);
  assert.deepEqual(waits, [10_000, 1500, 1500]);
});

test('a prepared file resumes where it stopped and is posted only if unchanged', async () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'wa-nh-'));
  try {
    const file = path.join(dir, 'reports.jsonl');
    await prepare(file, { ...site(), ...quiet, licenses: ['1737'], maxNewDocuments: 2 });
    assert.equal(readPrepared(file).length, 2);
    await prepare(file, { ...site(), ...quiet, licenses: ['1737'] });
    const urls = readPrepared(file).map(({ provenance }) => provenance.source_url);
    assert.equal(new Set(urls).size, DOCUMENTS.length);
    assert.equal(urls.length, DOCUMENTS.length);
    await assert.rejects(postPrepared(file, 'not the fingerprint'), /prepared_file_fingerprint_differs/);
  } finally {
    rmSync(dir, { recursive: true });
  }
});
