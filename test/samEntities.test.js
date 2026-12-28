import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { inspect } from 'node:util';
import { deflateRawSync } from 'node:zlib';
import axios from 'axios';
import { ingestSamEntities, normalizeSamEntity, readSamFile } from '../src/adapters/samEntitiesAdapter.js';

// Four lines of SAM.gov's December 2026 public file: a housing authority, one
// food bank with two registrations, and a registrant in Western Australia.
// The contact people's columns were emptied before saving.
const lines = readFileSync(new URL('./fixtures/sam-public-monthly-2026-12.txt', import.meta.url), 'utf8').trim().split('\n');
const housing = lines.find((line) => line.startsWith('C4A2K3QMMVR4'));
const foodBank = lines.find((line) => line.startsWith('CR7HBC9EBCM1'));

function zipEntry(name, body, method) {
  const header = Buffer.alloc(30);
  header.writeUInt32LE(0x04034b50, 0);
  header.writeUInt16LE(method, 8);
  header.writeUInt16LE(name.length, 26);
  return Buffer.concat([header, Buffer.from(name), method === 8 ? deflateRawSync(body) : body]);
}
// The way SAM.gov sends it: a zip inside a zip. Small pieces, as from a network.
function samFile(promised = lines.length) {
  const count = String(promised).padStart(7, '0');
  const text = `BOF PUBLIC V2 00000000 20261206 ${count} 0008423\n${lines.join('\n')}\nEOF PUBLIC V2 00000000 20261206 ${count} 0008423\n`;
  const zip = zipEntry('SAM.ZIP', zipEntry('SAM.dat', Buffer.from(text), 8), 0);
  return (async function* pieces() { for (let i = 0; i < zip.length; i += 7) yield zip.subarray(i, i + 7); }());
}

test('reads one state from the zip, and Western Australia is not Washington', async () => {
  const signals = await readSamFile(samFile(), { state: 'WA' });
  assert.equal(signals.length, 3);
  assert.equal(new Set(signals.map((signal) => signal.payload.external_id)).size, 3, 'each registration has its own ID');
  assert.deepEqual([...new Set(signals.map((signal) => signal.payload.uei))].sort(), ['C4A2K3QMMVR4', 'CR7HBC9EBCM1']);
});

test('the fields match what SAM.gov answers for the same housing authority', () => {
  const { payload, timestamp, not_stated_by_source: blank } = normalizeSamEntity(housing);
  assert.equal(payload.legal_name, 'HOUSING AUTHORITY SKAGIT COUNTY');
  assert.deepEqual([payload.cage_code, payload.registration_status, payload.registration_expires, payload.started], ['5AG58', 'active', '2027-07-08', '1979-11-07']);
  assert.deepEqual([payload.street, payload.city, payload.zip], ['1650 PORT DR', 'BURLINGTON', '98233']);
  assert.ok(payload.business_type_codes.includes('8B'));
  assert.match(timestamp, /^2026-07-10/);
  assert.deepEqual(blank, ['doing_business_as', 'division', 'incorporated_in']);
});

test("a sole proprietor's street is not kept", () => {
  const columns = foodBank.split('|');
  columns[27] = '2J';
  const { payload } = normalizeSamEntity(columns.join('|'));
  assert.deepEqual([payload.street, payload.city], [null, 'SEATTLE']);
});

test('a short file or a changed layout is an error', async () => {
  await assert.rejects(readSamFile(samFile(918786), { state: 'WA' }), /promises 918786 records and 4 were read/);
  await assert.rejects(readSamFile((async function* page() { yield Buffer.from('<html>'.padEnd(64)); }()), { state: 'WA' }), /not a zip file/);
  assert.throws(() => normalizeSamEntity(`${housing}|new`), /sam_layout_changed/);
});

test('one file a month, and a missing file is a failure only once it is overdue', async () => {
  const saved = [];
  let asked = 0;
  const run = (day, { open = async () => { asked += 1; return samFile(); }, status = 'completed', state = 'WA' } = {}) => ingestSamEntities({
    state, now: new Date(`${day}T09:00:00Z`), open,
    resumeStore: { load: async () => saved.at(-1) ?? null, save: async (_id, row) => { saved.push(row); } },
    post: async () => ({ accepted: true, status, ingested_count: 3, records_failed: status === 'partial' ? 1 : 0 }),
  });
  await run('2026-12-28', { status: 'partial' });
  assert.equal((await run('2026-12-29')).source_count, 3, 'a part-stored file is read again');
  assert.match((await run('2026-12-30')).nothing_new, /already stored/);
  assert.equal(asked, 2);
  await run('2026-12-30', { state: 'OR' });
  assert.equal(asked, 3, 'another state is read from the file, not taken as already stored');
  assert.match((await run('2027-01-02', { open: async () => null })).nothing_new, /not published the file for 2027-01/);
  await assert.rejects(run('2027-01-11', { open: async () => null }), /no file for 2027-01/);
});

test('a refused file, a wrong request, or a file cut off part way never shows the key', async (t) => {
  const key = 'a-key-that-must-not-show';
  const received = [];
  const answers = [
    (response) => response.writeHead(403).end('refused'),
    // SAM.gov's own answers on 2026-12-28, to a wrong request and to a month not yet published.
    (response) => response.writeHead(400).end('{"detail":"The parameter fileType provided in input is invalid.","errorCode":"DNS","httpStatus":"400 BAD_REQUEST","source":"Extracts Download API","title":"IIP"}'),
    (response) => response.writeHead(400).end('not an answer SAM.gov gives'),
    (response) => {
      response.writeHead(200, { 'content-length': '5000' });
      response.write(zipEntry('file.dat', Buffer.from(lines[0]), 0), () => response.destroy());
    },
  ];
  const server = createServer((request, response) => {
    received.push(new URL(request.url, 'http://local').searchParams.get('api_key'));
    answers[received.length - 1](response);
  }).listen(0, '127.0.0.1');
  await once(server, 'listening');
  const toServer = axios.interceptors.request.use((config) => ({ ...config, url: `http://127.0.0.1:${server.address().port}/`, proxy: false }));
  const before = process.env.SAM_API_KEY;
  process.env.SAM_API_KEY = key;
  t.after(() => {
    axios.interceptors.request.eject(toServer);
    server.close();
    if (before === undefined) delete process.env.SAM_API_KEY; else process.env.SAM_API_KEY = before;
  });
  answers.push((response) => response.writeHead(400).end('{"detail":"The File does not exist with the provided parameters.","errorCode":"IIE","httpStatus":"400 BAD_REQUEST","source":"Extracts Download API","title":"Invalid Parameters"}'));
  for (const said of [/not returned \(403\)/, /not returned \(400, SAM\.gov's code DNS\)/, /not returned \(400\)/, /aborted/]) {
    const error = await ingestSamEntities({ post: async () => assert.fail('nothing may be stored') }).then(() => null, (thrown) => thrown);
    assert.match(error.message, said);
    assert.ok(!inspect(error, { depth: null, showHidden: true }).includes(key));
  }
  const early = await ingestSamEntities({ now: new Date('2027-01-02T09:00:00Z'), post: async () => assert.fail('nothing may be stored') });
  assert.match(early.nothing_new, /not published the file for 2027-01/);
  assert.deepEqual(received, Array(5).fill(key));
});
