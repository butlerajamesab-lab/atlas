/**
 * The federal rows are the only two in December 2026's list that name a
 * business and carry no birth date, no UPIN and no street address. The
 * Washington rows are businesses on its December 2026 list. No private field
 * of the real files is in this repository; the last test reads the real files
 * when ATLAS_EXCLUSION_FILES_DIR names a folder holding them.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { deflateRawSync } from 'node:zlib';
import { join } from 'node:path';

process.env.SUPABASE_URL ||= 'http://localhost:1';
process.env.SUPABASE_SERVICE_ROLE_KEY ||= 'test-only';
globalThis.WebSocket ??= class {};
const { openPrivateBucket, saveExclusionListFiles, supplementFiles } = await import('../src/adapters/exclusionListFiles.js');
const { crc32 } = await import('../src/services/workbookRows.js');
const { runFilePull, triggerAdapterNow } = await import('../src/services/scheduler.js');

const HEADER = 'LASTNAME,FIRSTNAME,MIDNAME,BUSNAME,GENERAL,SPECIALTY,UPIN,NPI,DOB,ADDRESS,CITY,STATE,ZIP,EXCLTYPE,EXCLDATE,REINDATE,WAIVERDATE,WVRSTATE';
const DAY_OPTICAL = '"","","","DAY OPTICAL","OPTOMETRIC PRACTICE","","","0000000000","","","SHERMAN","TX","75401","1128a1","19880331","00000000","00000000",""';
const SOUTHERN = '"","","","SOUTHERN TRANSFER SERVICE","TRANSPORTATION CO","","","0000000000","","","DEQUEENS","OK","72956","1128a1","19900325","00000000","00000000",""';
const csv = (...lines) => Buffer.from(lines.map((line) => `${line}\r\n`).join(''));
const fingerprintOf = (bytes) => createHash('sha256').update(bytes).digest('hex');
const FULL = csv(HEADER, DAY_OPTICAL, SOUTHERN);
const PAGE = Buffer.from('<a href="https://oig.hhs.gov/exclusions/downloadables/2026/2611rein.csv">Reinstatements</a> <a href="https://oig.hhs.gov/exclusions/downloadables/2026/2611excl.csv">Exclusions</a>');

const HCA_COLUMNS = ['Name', 'License #', 'NPI # or P1 #', 'Date of Exclusion', 'Action'];
const HCA_ROWS = [
  ['Provider Termination and Exclusion List'], ['Updated 12/10/2026'], [], HCA_COLUMNS,
  ['Emerald Medical Services LLC', 'NA', '1578584306', '41822', 'OIG Exclusion'],
  ['King Pharmacy ', 'CF00058681', '1831116664', '39861', 'License Suspended'],
];
const DSHS_COLUMNS = ['Name ', 'Location Address', 'DSHS License Number', 'Date of Exclusion', 'P1 ID'];

// A workbook laid out the way Washington's is: shared text, empty cells.
function workbook(rows, damage = (bytes) => bytes) {
  const shared = [];
  const sheet = rows.map((row, r) => `<row r="${r + 1}" spans="1:5">${row.map((value, c) => {
    const ref = `${'ABCDE'[c]}${r + 1}`;
    if (/^\d+$/.test(value)) return `<c r="${ref}" s="2"><v>${value}</v></c>`;
    return `<c r="${ref}" s="1" t="s"><v>${shared.push(value) - 1}</v></c>`;
  }).join('')}<c r="F${r + 1}" s="1"/></row>`.replace(/<c r="F\d+" s="1"\/>/, '')).join('');
  const parts = {
    'xl/worksheets/sheet1.xml': `<worksheet><sheetData>${sheet}</sheetData></worksheet>`,
    'xl/sharedStrings.xml': `<sst>${shared.map((text) => `<si><t xml:space="preserve">${text}</t></si>`).join('')}</sst>`,
  };
  const locals = [];
  const directory = [];
  let offset = 0;
  for (const [name, text] of Object.entries(parts)) {
    const whole = Buffer.from(text);
    const packed = deflateRawSync(damage(whole));
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt16LE(8, 8); local.writeUInt32LE(packed.length, 18); local.writeUInt16LE(name.length, 26);
    const entry = Buffer.alloc(46);
    entry.writeUInt32LE(0x02014b50, 0); entry.writeUInt16LE(8, 10); entry.writeUInt32LE(crc32(whole), 16); entry.writeUInt32LE(whole.length, 24); entry.writeUInt32LE(packed.length, 20); entry.writeUInt16LE(name.length, 28); entry.writeUInt32LE(offset, 42);
    locals.push(local, Buffer.from(name), packed);
    directory.push(entry, Buffer.from(name));
    offset += 30 + name.length + packed.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(2, 8); end.writeUInt16LE(2, 10);
  end.writeUInt32LE(Buffer.concat(directory).length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, ...directory, end]);
}

function memoryStore() {
  const kept = new Map();
  return {
    kept,
    async folders(path) {
      return [...new Set([...kept.keys()].filter((key) => key.startsWith(`${path}/`)).map((key) => key.slice(path.length + 1).split('/')[0]))];
    },
    async read(path) { return kept.get(path); },
    async write(path, bytes) { if (!kept.has(path)) kept.set(path, Buffer.from(bytes)); },
  };
}

const DATED = 'Thu, 10 Dec 2026 14:38:09 GMT';
// Answers like the source: the file, or "not changed" when the date asked about is its own.
function source(files, lastModified = DATED) {
  const asked = [];
  const fetchFile = async (url, { since } = {}) => {
    asked.push(url);
    const bytes = files[url.split('/').pop()] ?? PAGE;
    if (since === lastModified) return { unchanged: true };
    return { bytes, lastModified };
  };
  return { asked, fetchFile };
}

const federalFiles = (full = FULL) => ({ 'UPDATED.csv': full, '2611excl.csv': csv(HEADER, SOUTHERN), '2611rein.csv': csv(HEADER, DAY_OPTICAL) });
const run = (list, store, { fetchFile }, now = '2026-12-24T14:00:00Z') => saveExclusionListFiles({ list }, {
  bucketName: 'a-private-bucket', openStore: async () => store, fetchFile, now: () => new Date(now), sleep: async () => {},
});
const outcomeOf = (result, file) => result.files.find((entry) => entry.file === file);

test('saves each federal file unchanged, with a receipt of where and when it came from', async () => {
  const store = memoryStore();
  const result = await run('federal', store, source(federalFiles()));
  assert.deepEqual([result.status, result.saved, result.failed], ['completed', 3, 0]);
  const { path, entries, sha256 } = outcomeOf(result, 'UPDATED.csv');
  assert.equal(entries, 2);
  assert.match(path, /^federal\/UPDATED\.csv\/2026-12-10T143809Z_[0-9a-f]{12}$/);
  assert.ok(store.kept.get(`${path}/UPDATED.csv`).equals(FULL));
  assert.deepEqual(JSON.parse(store.kept.get(`${path}/receipt.json`)), {
    list: 'federal', file: 'UPDATED.csv', source_address: 'https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv',
    last_modified: DATED, read_at: '2026-12-24T14:00:00.000Z', bytes: FULL.length, entries: 2,
    sha256: fingerprintOf(FULL),
  });
  assert.equal(sha256, fingerprintOf(FULL));
});

test('a second look saves nothing, whether the source says so or sends the same file again', async () => {
  const store = memoryStore();
  await run('federal', store, source(federalFiles()));
  const before = store.kept.size;
  const second = await run('federal', store, source(federalFiles()));
  assert.deepEqual([second.status, second.saved, second.unchanged], ['completed', 0, 3]);
  const redated = await run('federal', store, source(federalFiles(), 'Mon, 14 Dec 2026 09:00:00 GMT'));
  assert.deepEqual([redated.saved, redated.unchanged], [0, 3]);
  assert.equal(store.kept.size, before);
});

test('a new release is saved beside the earlier copy, which stays as it was', async () => {
  const store = memoryStore();
  const first = outcomeOf(await run('federal', store, source(federalFiles())), 'UPDATED.csv');
  const newer = csv(HEADER, SOUTHERN, DAY_OPTICAL);
  const second = outcomeOf(await run('federal', store, source(federalFiles(newer), 'Fri, 08 Jan 2027 14:00:00 GMT')), 'UPDATED.csv');
  assert.equal(second.outcome, 'saved');
  assert.match(second.path, /2027-01-08T140000Z_/);
  assert.ok(store.kept.get(`${first.path}/UPDATED.csv`).equals(FULL));
  assert.ok(store.kept.get(`${second.path}/UPDATED.csv`).equals(newer));
});

test('two releases on one day: the later one is the copy the next is measured against', async () => {
  const store = memoryStore();
  const at = (hour, bytes) => run('federal', store, source(federalFiles(bytes), `Fri, 08 Jan 2027 ${hour}:00:00 GMT`));
  const four = csv(HEADER, ...Array(4).fill(DAY_OPTICAL));
  // The later release has the lower fingerprint, so an order that looks at the
  // day and the fingerprint alone would pick the earlier one.
  const six = [0, 1, 2, 3, 4, 5, 6].map((n) => csv(HEADER, ...Array(n).fill(SOUTHERN), ...Array(6 - n).fill(DAY_OPTICAL)))
    .find((bytes) => fingerprintOf(bytes) < fingerprintOf(four));
  await at(10, four);
  await at(11, six);
  assert.equal(outcomeOf(await at(12, csv(HEADER, ...Array(5).fill(SOUTHERN))), 'UPDATED.csv').reason, 'much_smaller_than_last_copy:5_of_6');
});

test('a file that is cut short, empty, much smaller or laid out differently is a failure and is not kept', async () => {
  const cases = [
    [FULL.subarray(0, FULL.length - 40), /^file_cut_short$/],
    [Buffer.alloc(0), /^file_empty$/],
    [csv(HEADER), /^no_entries$/],
    [csv(HEADER, DAY_OPTICAL), /^much_smaller_than_last_copy:1_of_2$/],
    [csv(HEADER.replace('NPI,', ''), DAY_OPTICAL, SOUTHERN), /^columns_changed$/],
    [csv(HEADER, DAY_OPTICAL, SOUTHERN.replace('"TRANSPORTATION CO",', '')), /^row_with_wrong_number_of_columns$/],
  ];
  for (const [bytes, reason] of cases) {
    const store = memoryStore();
    await run('federal', store, source(federalFiles()));
    const before = store.kept.size;
    const result = await run('federal', store, source(federalFiles(bytes), 'Fri, 08 Jan 2027 14:00:00 GMT'));
    assert.equal(result.status, 'failed');
    assert.match(outcomeOf(result, 'UPDATED.csv').reason, reason);
    assert.equal(result.unchanged, 2, 'the other files are still looked at');
    assert.equal(store.kept.size, before);
  }
});

test('Washington is read from its workbooks and kept in its own place', async () => {
  const store = memoryStore();
  const files = {
    'termination-exclusion.xlsx': workbook(HCA_ROWS),
    'termination-exclusion-dshs.xlsx': workbook([DSHS_COLUMNS]),
  };
  const web = source(files);
  const result = await run('washington', store, web);
  assert.equal(outcomeOf(result, 'termination-exclusion.xlsx').entries, 2);
  assert.equal(outcomeOf(result, 'termination-exclusion-dshs.xlsx').reason, 'no_entries');
  assert.ok([...store.kept.keys()].every((key) => key.startsWith('washington/')));
  assert.ok(web.asked.every((url) => url.startsWith('https://www.hca.wa.gov/')));

  const moved = workbook([[...HCA_COLUMNS].reverse(), ...HCA_ROWS.slice(4)]);
  const later = await run('washington', memoryStore(), source({ ...files, 'termination-exclusion.xlsx': moved }));
  assert.equal(outcomeOf(later, 'termination-exclusion.xlsx').reason, 'columns_changed');
  const cut = await run('washington', memoryStore(), source({ ...files, 'termination-exclusion.xlsx': workbook(HCA_ROWS).subarray(0, 300) }));
  assert.equal(outcomeOf(cut, 'termination-exclusion.xlsx').reason, 'workbook_unreadable');

  // One changed letter in a name, with the zip's own checksum left as it was.
  const altered = workbook(HCA_ROWS, (bytes) => Buffer.from(bytes.toString().replace('King Pharmacy', 'Ring Pharmacy')));
  const damaged = await run('washington', memoryStore(), source({ ...files, 'termination-exclusion.xlsx': altered }));
  assert.equal(outcomeOf(damaged, 'termination-exclusion.xlsx').reason, 'workbook_unreadable');
  assert.equal(crc32(Buffer.from('123456789')), 0xcbf43926, 'the published check value for this checksum');
});

test('nothing from inside a file reaches the run record or an error', async () => {
  const good = await run('federal', memoryStore(), source(federalFiles()));
  const bad = await run('federal', memoryStore(), source(federalFiles(FULL.subarray(0, FULL.length - 40))));
  const state = await run('washington', memoryStore(), source({ 'termination-exclusion.xlsx': workbook(HCA_ROWS) }));
  const recorded = JSON.stringify([good, bad, state]);
  for (const value of ['DAY OPTICAL', 'SOUTHERN', 'SHERMAN', '75401', 'Emerald', 'CF00058681']) assert.ok(!recorded.includes(value), value);
});

test('with no storage place set, or one that is missing or public, nothing is fetched', async () => {
  const web = source(federalFiles());
  const look = (options) => saveExclusionListFiles({ list: 'federal' }, { fetchFile: web.fetchFile, sleep: async () => {}, ...options });
  assert.equal((await look({ bucketName: '' })).reason, 'storage_place_not_set');

  const bucket = (answer) => ({ bucketName: 'x', openStore: (name) => openPrivateBucket({ storage: { getBucket: async () => answer, from: () => assert.fail('opened') } }, name) });
  const missing = await look(bucket({ data: null, error: { message: 'Bucket not found' } }));
  assert.deepEqual([missing.status, missing.files[0].reason], ['failed', 'storage_place_not_found']);
  const open = await look(bucket({ data: { public: true }, error: null }));
  assert.deepEqual([open.status, open.files[0].reason], ['failed', 'storage_place_is_public']);
  assert.deepEqual(web.asked, []);
});

test('a save cut off before its receipt is finished on the next look', async () => {
  const store = memoryStore();
  const { path } = outcomeOf(await run('federal', store, source(federalFiles())), 'UPDATED.csv');
  store.kept.delete(`${path}/receipt.json`);
  assert.equal(outcomeOf(await run('federal', store, source(federalFiles())), 'UPDATED.csv').outcome, 'saved');
  assert.ok(store.kept.has(`${path}/receipt.json`));
});

test('a stored file that does not read back the same is a failure with no receipt', async () => {
  const store = memoryStore();
  const read = store.read;
  store.read = async (path) => (path.endsWith('UPDATED.csv') ? FULL.subarray(1) : read(path));
  assert.equal(outcomeOf(await run('federal', store, source(federalFiles())), 'UPDATED.csv').reason, 'stored_copy_differs');
  assert.ok(![...store.kept.keys()].some((key) => /UPDATED\.csv\/.*receipt\.json$/.test(key)));
});

test('a page that lists no monthly files is a failure, not an empty month', () => {
  assert.deepEqual(supplementFiles(PAGE.toString()).map(({ file }) => file), ['2611excl.csv', '2611rein.csv']);
  assert.throws(() => supplementFiles('<p>Moved</p>'), /supplements_page_lists_no_files/);
});

test('both pulls are paused, even when started by hand', async () => {
  for (const name of ['exclusion_files_federal', 'exclusion_files_washington']) {
    assert.equal((await triggerAdapterNow(name)).outcome, 'pull_paused', name);
  }
});

test('a run is recorded in the words the status page counts: skipped when held, error when it fails', async () => {
  const runs = async (list) => {
    const state = {};
    await runFilePull({ name: 'test', module: '../adapters/exclusionListFiles.js', fn: 'saveExclusionListFiles', args: { list } }, state, 'operator');
    return state;
  };
  const held = await runs('washington');
  assert.deepEqual([held.lastResult.status, held.lastResult.outcome, held.errors], ['skipped', 'storage_place_not_set', 0]);
  const broken = await runs('no such list');
  assert.deepEqual([broken.lastResult.status, broken.lastResult.error, broken.errors], ['error', 'exclusion_list_unknown', 1]);
});

const real = process.env.ATLAS_EXCLUSION_FILES_DIR;
test('the real December 2026 files read back with their known size, entries and fingerprint', { skip: !real && 'ATLAS_EXCLUSION_FILES_DIR is not set' }, async () => {
  const files = Object.fromEntries(['UPDATED.csv', '2611excl.csv', '2611rein.csv', 'termination-exclusion.xlsx', 'termination-exclusion-dshs.xlsx']
    .filter((file) => existsSync(join(real, file))).map((file) => [file, readFileSync(join(real, file))]));
  const store = memoryStore();
  const federal = await run('federal', store, source(files));
  const { entries, bytes, sha256 } = outcomeOf(federal, 'UPDATED.csv');
  assert.deepEqual([entries, bytes, sha256], [84316, 15666672, 'af5addad6153c81b10233b3b29bf7b4c9890a4a9010898a60a97e3aab17c8992']);
  const washington = await run('washington', store, source(files));
  assert.deepEqual(washington.files.map((file) => file.entries), [234, 1]);
  const again = await run('federal', store, source(files));
  assert.deepEqual([again.saved, again.failed], [0, 0]);
  const cut = await run('federal', store, source({ ...files, 'UPDATED.csv': files['UPDATED.csv'].subarray(0, 8_000_000) }, 'Fri, 08 Jan 2027 14:00:00 GMT'));
  assert.equal(outcomeOf(cut, 'UPDATED.csv').outcome, 'failed');
});
