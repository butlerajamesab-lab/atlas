#!/usr/bin/env node
// WA pharmacy ownership: NPPES pharmacy organizations against SEC Exhibit 21 lists, by exact
// name (listed name form only). Local files only; writes nothing to any database.
// node scripts/build-pharmacy-ownership.mjs --nppes-zip <NPPES dissemination zip> --sec-dir <folder>
//   --key docs/keys/wa-pharmacy-ownership.key.json [--out file]
// --sec-dir holds every Exhibit 21 file under the name the key's source_files gives it.
import { createReadStream, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { exhibit21Lines } from '../src/stack/widerOwnership.js';
import { pharmacyFromNppesRow, pharmacyTies, checkPharmacyKey } from '../src/stack/pharmacyOwnership.js';

const arg = (n) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : null; };
const sha256File = (p) => new Promise((res, rej) => {
  const h = createHash('sha256');
  createReadStream(p).on('data', (d) => h.update(d)).on('end', () => res(h.digest('hex'))).on('error', rej);
});

async function parseLine(line) {
  for await (const row of parseCsvRows([line])) return row;
  return [];
}

// Lines of one CSV entry, streamed from the zip (unzip -p). Every NPPES field is quoted.
function zipLines(zipPath, entry) {
  const child = spawn('unzip', ['-p', zipPath, entry], { stdio: ['ignore', 'pipe', 'inherit'] });
  return createInterface({ input: child.stdout, crlfDelay: Infinity });
}

// The NPPES main file read line by line. A WA pharmacy line must hold both '"WA"' and
// '"3336', so only those lines are parsed; the rule itself is applied in pharmacyFromNppesRow.
export async function readPharmacies(zipPath, { state, npidataEntry, othernameEntry }) {
  let header = null;
  const pharmacies = new Map();
  const needle = `"${state}"`;
  for await (const line of zipLines(zipPath, npidataEntry)) {
    if (!header) { header = await parseLine(line); continue; }
    if (!line.includes(needle) || !line.includes('"3336')) continue;
    const cells = await parseLine(line);
    if (cells.length !== header.length) throw new Error(`nppes_row_width ${cells.length} != ${header.length}`);
    const row = Object.fromEntries(header.map((h, i) => [h, cells[i]]));
    const p = pharmacyFromNppesRow(row, { state });
    if (p) pharmacies.set(p.npi, p);
  }
  if (!header) throw new Error('nppes_header_missing');
  let oh = null;
  for await (const line of zipLines(zipPath, othernameEntry)) {
    if (!oh) { oh = await parseLine(line); continue; }
    const npi = line.slice(1, 11);
    if (!pharmacies.has(npi)) continue;
    const cells = await parseLine(line);
    const name = cells[oh.indexOf('Provider Other Organization Name')];
    if (name && name !== '<UNAVAIL>') pharmacies.get(npi).other_names.push(name);
  }
  return [...pharmacies.values()];
}

export async function verifyPharmacySources(key, { zipPath, secDir }) {
  const bad = [];
  const pins = key.source_files;
  if ((await sha256File(zipPath)) !== pins['nppes-2026-12.zip'].sha256) bad.push('NPPES zip differs from the pin');
  for (const [name, pin] of Object.entries(pins)) {
    if (!pin.ticker) continue;
    let got = null;
    try { got = await sha256File(`${secDir}/${name}`); } catch { /* missing */ }
    if (got !== pin.sha256) bad.push(`${name} differs from the pin or is missing`);
  }
  if (bad.length) throw new Error(`pharmacy_source_mismatch: ${bad.join('; ')}`);
}

export function filersFromPins(key, secDir) {
  return Object.entries(key.source_files).filter(([, p]) => p.ticker).map(([name, p]) => ({
    ticker: p.ticker, file: name, registrant_name: p.registrant_name || null,
    lines: exhibit21Lines(readFileSync(`${secDir}/${name}`, 'utf8')),
  }));
}

async function main() {
  const key = JSON.parse(readFileSync(arg('key'), 'utf8'));
  const zipPath = arg('nppes-zip'); const secDir = arg('sec-dir');
  await verifyPharmacySources(key, { zipPath, secDir });
  const [npidataEntry, othernameEntry] = key.source_files['nppes-2026-12.zip'].entries;
  const pharmacies = await readPharmacies(zipPath, { state: key.state, npidataEntry, othernameEntry });
  const result = pharmacyTies(pharmacies, filersFromPins(key, secDir));
  const out = { ...result, state: key.state, key_check: checkPharmacyKey(result, key) };
  if (arg('out')) writeFileSync(arg('out'), JSON.stringify(out, null, 2) + '\n');
  console.log(JSON.stringify(out.key_check), `pharmacies ${pharmacies.length} active ${result.active_pharmacies} tied ${result.with_any_tie}`);
  if (!out.key_check.pass) process.exit(1);
}
if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e.message); process.exit(1); });
