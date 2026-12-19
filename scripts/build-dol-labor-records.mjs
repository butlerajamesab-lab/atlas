#!/usr/bin/env node
// DOL labor records for one state's nursing homes (key docs/keys/wa-dol-labor-records.key.json).
// Writes files only; nothing here touches any database.
//
//   probe  -> four tiny DOL requests that show the API answers, honours `fields`, and accepts
//             the filters this run uses. Prints shapes and counts, never the key.
//   pull   -> pages DOL (needs DOL_API_KEY in the environment) and saves the selected raw rows:
//             node scripts/build-dol-labor-records.mjs pull --raw-dir DIR --stack-links links.jsonl [--state WA]
//               [--reuse-whd-pass]  (reuse the national WHD pass saved in DIR by an earlier run that
//               stopped later; its rows are checked against the saved sha256 first)
//   build  -> builds every output from the saved raw rows only (no network):
//             node scripts/build-dol-labor-records.mjs build --raw-dir DIR --cms-provider NH_ProviderInfo.csv
//               --stack-links links.jsonl --key docs/keys/wa-dol-labor-records.key.json --out DIR [--twice]
//
// The key is read from DOL_API_KEY by the adapters at call time, sent only as the X-API-KEY query
// parameter, and never printed: progress lines name datasets, offsets and counts only.
import { createReadStream, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { parseCsvRows } from './loadCmsNationalBulk.mjs';
import { fetchWhdFilteredRecords } from '../src/adapters/dolWhdAdapter.js';
import { fetchOshaFilteredRecords } from '../src/adapters/oshaInspectionsAdapter.js';
import { fetchAllDolPages, boundaryValues, fetchKeyedSet, redrawBoundary, withDolRetries } from '../src/adapters/dolV4Paging.js';
import {
  WHD_FIELDS, OSHA_INSPECTION_FIELDS, OSHA_VIOLATION_FIELDS, inWhdNursingSet, isWhdNearScope, inOshaNursingSet,
  oshaNursingFilter, oshaStateCareFilter, oshaNameParts, stackOrgNames, stackTies, buildCmsIndex, dedupeRows,
  whdRecord, oshaRecord, summarize, checkDolKey, orgNameForm, DOL_LABOR_RECORDS_VERSION,
} from '../src/lanes/dolLaborRecords.js';

const arg = (n, d = null) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const flag = (n) => process.argv.includes(`--${n}`);
const sha256 = (s) => createHash('sha256').update(s).digest('hex');
const sha256File = (p) => new Promise((res, rej) => {
  const h = createHash('sha256');
  createReadStream(p).on('data', (d) => h.update(d)).on('end', () => res(h.digest('hex'))).on('error', rej);
});
const log = (...a) => console.log(...a);
const str = (v) => (v === null || v === undefined ? '' : String(v).trim());

export function readJsonl(path) {
  return readFileSync(path, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
}
const toJsonl = (rows) => rows.map((r) => JSON.stringify(r)).join('\n') + (rows.length ? '\n' : '');
const numericOr = (v) => (/^[0-9]+$/.test(String(v)) ? Number(v) : v);

export async function readCmsStateRows(path, state) {
  const rows = [];
  let header = null;
  for await (const cells of parseCsvRows(createReadStream(path))) {
    if (!header) { header = cells.map((h) => h.replace(/^\uFEFF/, '')); continue; }
    if (cells.length === 1 && cells[0] === '') continue;
    const row = Object.fromEntries(header.map((h, i) => [h, cells[i] ?? '']));
    if (row.State === state) rows.push(row);
  }
  return rows;
}

// --- probe -----------------------------------------------------------------
async function probe({ state }) {
  const show = (label, rows, requested) => {
    const keys = rows[0] ? Object.keys(rows[0]).sort() : [];
    const extra = requested ? keys.filter((k) => !requested.includes(k)) : [];
    log(JSON.stringify({ probe: label, rows: rows.length, fields_returned: keys.length, fields_not_requested: extra.length }));
  };
  log(JSON.stringify({ probe: 'env', DOL_API_KEY_present: Boolean(process.env.DOL_API_KEY) }));
  const whd = await withDolRetries(() => fetchWhdFilteredRecords({ fields: [...WHD_FIELDS], limit: 2 }));
  show('whd_fields', whd, WHD_FIELDS);
  if (whd.length) {
    const w = await withDolRetries(() => fetchWhdFilteredRecords({
      fields: [...WHD_FIELDS], limit: 50, filter: { field: 'case_id', operator: 'in', value: whd.map((r) => numericOr(r.case_id)) },
    }));
    show('whd_in_filter', w, WHD_FIELDS);
  }
  const o1 = await withDolRetries(() => fetchOshaFilteredRecords({ filter: oshaNursingFilter({ state }), fields: [...OSHA_INSPECTION_FIELDS], limit: 2 }));
  show('osha_nursing_filter', o1, OSHA_INSPECTION_FIELDS);
  const o2 = await withDolRetries(() => fetchOshaFilteredRecords({ filter: oshaStateCareFilter(state), fields: [...OSHA_INSPECTION_FIELDS], limit: 2 }));
  show('osha_in_filter', o2, OSHA_INSPECTION_FIELDS);
  const first = o1[0] || o2[0];
  if (first) {
    const v = await withDolRetries(() => fetchOshaFilteredRecords({
      dataset: 'violation', fields: [...OSHA_VIOLATION_FIELDS], limit: 50,
      filter: { field: 'activity_nr', operator: 'in', value: [numericOr(first.activity_nr)] },
    }));
    show('osha_violation_in_filter', v, OSHA_VIOLATION_FIELDS);
  }
}

// --- pull --------------------------------------------------------------------
async function pull({ state, rawDir, stackLinks, pageSize, reuseWhdPass = false }) {
  if (!process.env.DOL_API_KEY) throw new Error('DOL_API_KEY is not set in this session; nothing was requested.');
  mkdirSync(rawDir, { recursive: true });
  const stack = stackOrgNames(readJsonl(stackLinks));
  const manifest = { version: DOL_LABOR_RECORDS_VERSION, state, started_at: new Date().toISOString(), requests: [] };

  // WHD: every row nationwide, sorted by case_id; keep only the rows this run uses.
  const keepWhd = (r) => inWhdNursingSet(r, state) || isWhdNearScope(r, state) || str(r.naic_cd) === '623110'
    || stackTies([r.legal_name, r.trade_nm].filter(Boolean), stack).length > 0;
  const selected = new Map(); // case_id -> rows
  const holdWhd = (r) => { const k = str(r.case_id); if (!selected.has(k)) selected.set(k, []); selected.get(k).push(r); };
  // The national pass (about 75 pages, ~9 minutes) is saved before anything
  // else is asked of DOL, so a later stop does not throw it away:
  // whd-pass.jsonl holds the kept rows, whd-pass.json the pass's counts.
  const passFile = `${rawDir}/whd-pass.json`;
  const passRowsFile = `${rawDir}/whd-pass.jsonl`;
  // Which rows the pass keeps depends on the state, the version and the stack
  // names (keepWhd), so a saved pass is reused only when all three match.
  const stackNamesSha256 = sha256([...stack].sort().join('\n'));
  let pass;
  if (reuseWhdPass) {
    pass = JSON.parse(readFileSync(passFile, 'utf8'));
    const text = readFileSync(passRowsFile, 'utf8');
    if (pass.version !== DOL_LABOR_RECORDS_VERSION || pass.state !== state) {
      throw new Error(`whd_pass_not_reusable: saved for ${pass.version}/${pass.state}, this run is ${DOL_LABOR_RECORDS_VERSION}/${state}`);
    }
    if (pass.stack_names_sha256 !== stackNamesSha256) {
      throw new Error('whd_pass_not_reusable: the stack names differ from the ones the saved pass selected with; pull the national pass again');
    }
    if (sha256(text) !== pass.rows_kept_sha256) throw new Error('whd_pass_rows_changed_since_saved');
    for (const r of text.split('\n').filter(Boolean).map((l) => JSON.parse(l))) holdWhd(r);
    log(`whd pass reused (saved ${pass.finished_at}): ${pass.rows_pulled} rows pulled, ${pass.boundary.length} boundary cases`);
  } else {
    const allCases = new Set();
    const streamHash = createHash('sha256');
    let pulled = 0;
    let retries = 0;
    const whdPage = ({ limit, offset }) => withDolRetries(() => fetchWhdFilteredRecords({ fields: [...WHD_FIELDS], limit, offset }), {
      sleep: (ms) => { retries += 1; return new Promise((r) => setTimeout(r, ms)); },
    });
    const whd = await fetchAllDolPages(whdPage, {
      pageSize,
      maxPages: 2000,
      onRows: (rows) => {
        for (const r of rows) {
          pulled += 1;
          allCases.add(str(r.case_id));
          streamHash.update(`${JSON.stringify(r)}\n`);
          if (keepWhd(r)) holdWhd(r);
        }
      },
      onPage: ({ offset, count, total }) => log(`whd offset ${offset} rows ${count} total ${total}`),
    });
    const text = toJsonl([...selected.values()].flat());
    pass = {
      version: DOL_LABOR_RECORDS_VERSION, state, finished_at: new Date().toISOString(), pages: whd.pages.length,
      rows_pulled: pulled, distinct_cases_pulled: allCases.size, retried_requests: retries,
      pulled_stream_sha256: streamHash.digest('hex'), boundary: boundaryValues(whd.pages, 'case_id'),
      rows_kept_sha256: sha256(text), stack_names_sha256: stackNamesSha256,
    };
    writeFileSync(passRowsFile, text);
    writeFileSync(passFile, `${JSON.stringify(pass, null, 2)}\n`);
    log(`whd pass saved: ${pulled} rows, ${pass.boundary.length} boundary cases`);
  }
  // Rows of a case_id that straddles a page boundary are drawn again whole,
  // up to 100 cases per request.
  const whdCasesPage = (ids, { limit, offset }) => withDolRetries(() => fetchWhdFilteredRecords({
    fields: [...WHD_FIELDS], limit, offset, filter: { field: 'case_id', operator: 'in', value: ids.map(numericOr) },
  }));
  await redrawBoundary(whdCasesPage, pass.boundary, {
    field: 'case_id', keep: keepWhd, byKey: selected,
    onBatch: ({ done, total, rows }) => log(`whd boundary cases ${done}/${total} kept rows ${rows}`),
  });
  const whdRows = [...selected.values()].flat();
  manifest.requests.push({
    dataset: 'WHD_enforcement', filter: null, fields: WHD_FIELDS.length, sort_by: 'case_id', pages: pass.pages,
    rows_pulled: pass.rows_pulled, distinct_cases_pulled: pass.distinct_cases_pulled, boundary_cases_refetched: pass.boundary.length,
    retried_requests: pass.retried_requests, pulled_stream_sha256: pass.pulled_stream_sha256, rows_kept: whdRows.length,
    national_pass_finished_at: pass.finished_at, national_pass_reused: reuseWhdPass,
  });

  // OSHA inspections: national nursing pool + the state's care pool, by activity_nr.
  const inspections = new Map();
  for (const [label, filter] of [['national_nursing', oshaNursingFilter()], ['state_care', oshaStateCareFilter(state)]]) {
    let n = 0;
    const res = await fetchAllDolPages(({ limit, offset }) => withDolRetries(() => fetchOshaFilteredRecords({
      filter, fields: [...OSHA_INSPECTION_FIELDS], limit, offset,
    })), {
      pageSize: 10000, maxPages: 500,
      onRows: (rows) => { for (const r of rows) { n += 1; inspections.set(str(r.activity_nr), r); } },
      onPage: ({ offset, count, total }) => log(`osha ${label} offset ${offset} rows ${count} total ${total}`),
      onShrink: ({ offset, from, to }) => log(`osha ${label} offset ${offset}: DOL size cap (413), page ${from} -> ${to} rows`),
    });
    manifest.requests.push({
      dataset: 'OSHA_inspection', pool: label, filter, pages: res.pages.length, rows_pulled: n,
      page_size_final: res.page_size_final, size_cap_shrinks: res.shrinks.length,
    });
  }
  const keepOsha = (r) => inOshaNursingSet(r, state) || stackTies([oshaNameParts(r.estab_name).name], stack).length > 0;
  const oshaRows = [...inspections.values()].filter(keepOsha);

  // OSHA citations for every kept inspection, 100 inspections per filter (to
  // keep the address short). Each batch is paged to an EMPTY page, so a page
  // that comes back short, or is refused with 413 over DOL's size cap, does not
  // end the batch; an inspection whose citations straddle a page break is
  // drawn again whole (fetchKeyedSet).
  const ids = oshaRows.map((r) => str(r.activity_nr)).sort((a, b) => Number(a) - Number(b));
  const violations = [];
  let violationPages = 0;
  let violationBoundary = 0;
  const violationPage = (filter) => ({ limit, offset }) => withDolRetries(() => fetchOshaFilteredRecords({
    dataset: 'violation', fields: [...OSHA_VIOLATION_FIELDS], limit, offset, filter,
  }));
  const inspectionsPage = (list, page) => violationPage({ field: 'activity_nr', operator: 'in', value: list.map(numericOr) })(page);
  for (let i = 0; i < ids.length; i += 100) {
    const batch = ids.slice(i, i + 100);
    const res = await fetchKeyedSet(
      violationPage({ field: 'activity_nr', operator: 'in', value: batch.map(numericOr) }),
      inspectionsPage,
      {
        field: 'activity_nr', pageSize: 10000, maxPages: 500,
        onShrink: ({ offset, from, to }) => log(`osha violations offset ${offset}: DOL size cap (413), page ${from} -> ${to} rows`),
      },
    );
    const rows = [...res.byKey.values()].flat();
    violations.push(...rows);
    violationPages += res.pages.length;
    violationBoundary += res.boundary.length;
    log(`osha violations batch ${i / 100 + 1} inspections ${batch.length} pages ${res.pages.length} rows ${rows.length}`);
  }
  manifest.requests.push({
    dataset: 'OSHA_violation', inspections: ids.length, batch_size: 100, pages: violationPages,
    boundary_inspections_refetched: violationBoundary, rows_pulled: violations.length,
  });

  const files = {
    'whd-selected.jsonl': toJsonl(whdRows),
    'osha-inspections-selected.jsonl': toJsonl(oshaRows),
    'osha-violations-selected.jsonl': toJsonl(violations),
  };
  manifest.files = {};
  for (const [name, text] of Object.entries(files)) {
    writeFileSync(`${rawDir}/${name}`, text);
    manifest.files[name] = { rows: text ? text.split('\n').length - 1 : 0, sha256: sha256(text) };
  }
  manifest.finished_at = new Date().toISOString();
  writeFileSync(`${rawDir}/manifest.json`, `${JSON.stringify(manifest, null, 2)}\n`);
  log(JSON.stringify({ pulled_whd_rows: pass.rows_pulled, kept_whd_rows: whdRows.length, kept_osha_inspections: oshaRows.length, osha_violations: violations.length }));
}

// --- build -------------------------------------------------------------------
export async function buildOutputs({ state, rawDir, cmsProvider, stackLinks, key }) {
  const pin = key.sources.cms_provider_info.sha256;
  const got = await sha256File(cmsProvider);
  if (got !== pin) throw new Error(`cms_provider_file_differs_from_key_pin: ${got}`);
  const manifest = JSON.parse(readFileSync(`${rawDir}/manifest.json`, 'utf8'));
  for (const [name, f] of Object.entries(manifest.files)) {
    const h = sha256(readFileSync(`${rawDir}/${name}`, 'utf8'));
    if (h !== f.sha256) throw new Error(`raw_file_changed_since_pull: ${name}`);
  }
  const cmsRows = await readCmsStateRows(cmsProvider, state);
  const cmsIndex = buildCmsIndex(cmsRows);
  const stack = stackOrgNames(readJsonl(stackLinks));

  const rawWhd = dedupeRows(readJsonl(`${rawDir}/whd-selected.jsonl`), 'case_id');
  const seq = new Map();
  const whd = [];
  const whdRawByCase = new Map();
  const nearScope = [];
  const withheld = new Set();
  // Every name of every output record, raw and as shown, for the key's name
  // checks (T1, T13). declared = matches a stack organization exactly, or the
  // row ties to one CMS home. Read from the raw names and the stack, not from
  // the name rule being checked.
  const nameChecks = [];
  let national623110Rows = 0;
  const national623110Cases = new Set();
  for (const r of rawWhd.rows) {
    const cid = str(r.case_id);
    if (str(r.naic_cd) === '623110') { national623110Rows += 1; national623110Cases.add(cid); }
    if (isWhdNearScope(r, state)) nearScope.push(r);
    const rec = whdRecord(r, { state, cmsIndex, stack, rowSeq: (seq.get(cid) || 0) + 1 });
    if (!rec.in_state_nursing_set && !rec.stack_name_ties.length) continue;
    seq.set(cid, rec.row_seq);
    whd.push(rec);
    if (rec.employer_legal_name_withheld) withheld.add(str(r.legal_name));
    if (rec.employer_trade_name_withheld) withheld.add(str(r.trade_nm));
    const cmsTied = rec.cms_shared_detail?.status === 'tied';
    nameChecks.push({
      source: 'dol_whd',
      id: cid,
      names: [[r.legal_name, rec.employer_legal_name, rec.employer_legal_name_withheld], [r.trade_nm, rec.employer_trade_name, rec.employer_trade_name_withheld]]
        .filter(([raw]) => str(raw))
        .map(([raw, shown, why]) => ({ raw: str(raw), shown, withheld: why, declared: cmsTied || stack.has(orgNameForm(raw)) })),
    });
    if (rec.in_state_nursing_set) { if (!whdRawByCase.has(cid)) whdRawByCase.set(cid, []); whdRawByCase.get(cid).push(r); }
  }
  const vByAct = new Map();
  for (const v of readJsonl(`${rawDir}/osha-violations-selected.jsonl`)) {
    const k = str(v.activity_nr);
    if (!vByAct.has(k)) vByAct.set(k, []);
    vByAct.get(k).push(v);
  }
  const osha = readJsonl(`${rawDir}/osha-inspections-selected.jsonl`)
    .sort((a, b) => Number(a.activity_nr) - Number(b.activity_nr))
    .map((r) => {
      const rec = oshaRecord(r, vByAct.get(str(r.activity_nr)) || [], { state, cmsIndex, stack });
      const name = oshaNameParts(r.estab_name).name;
      if (rec.establishment_name_withheld) withheld.add(name);
      if (str(name)) {
        nameChecks.push({
          source: 'dol_osha',
          id: str(r.activity_nr),
          names: [{
            raw: str(name), shown: rec.establishment_name ? oshaNameParts(rec.establishment_name).name : null,
            withheld: rec.establishment_name_withheld, declared: rec.cms_shared_detail?.status === 'tied' || stack.has(orgNameForm(name)),
          }],
        });
      }
      return rec;
    });
  const withheldNames = [...withheld].filter(Boolean).sort();

  const summary = summarize({
    whd, osha, nearScope, cmsHomes: cmsIndex.homes.size, stackNames: stack.size,
    whdPulled: manifest.requests.find((q) => q.dataset === 'WHD_enforcement')?.rows_pulled ?? null,
    whdDuplicatesDropped: rawWhd.dropped,
    national623110: { rows: national623110Rows, cases: national623110Cases.size },
  });
  summary.pull = {
    dol_requests: manifest.requests,
    raw_files: manifest.files,
    gaps: [
      'OSHA inspections of a stack organization filed under another industry outside the state are not searched.',
      'WHD findings dates are the period WHD findings cover; DOL does not publish case open or close dates.',
      'DOL publishes no CMS number and no employer ID: every CMS or stack tie is shared detail, never identity.',
    ],
  };

  const nearRows = nearScope.map((r) => ({ case_id: str(r.case_id), naic_cd: str(r.naic_cd), naics_code_description: str(r.naics_code_description), city: str(r.cty_nm) }))
    .sort((a, b) => Number(a.case_id) - Number(b.case_id));
  const held = [
    ...whd.filter((r) => r.cms_shared_detail?.status === 'ambiguous_held').map((r) => ({ source: 'dol_whd', id: r.case_id, row_seq: r.row_seq, reason: 'cms_tie_ambiguous', ccns: r.cms_shared_detail.ccns })),
    ...osha.filter((r) => r.cms_shared_detail?.status === 'ambiguous_held').map((r) => ({ source: 'dol_osha', id: r.activity_nr, reason: 'cms_tie_ambiguous', ccns: r.cms_shared_detail.ccns })),
    ...whd.filter((r) => r.employer_legal_name_withheld || r.employer_trade_name_withheld).map((r) => ({ source: 'dol_whd', id: r.case_id, row_seq: r.row_seq, reason: 'name_withheld_no_organization_word' })),
    ...osha.filter((r) => r.establishment_name_withheld).map((r) => ({ source: 'dol_osha', id: r.activity_nr, reason: 'name_withheld_no_organization_word' })),
    ...whd.filter((r) => r.date_flags.length).map((r) => ({ source: 'dol_whd', id: r.case_id, row_seq: r.row_seq, reason: r.date_flags.join(',') })),
  ];
  const files = {
    'whd-state-nursing.jsonl': toJsonl(whd.filter((r) => r.in_state_nursing_set)),
    'whd-stack-name-ties.jsonl': toJsonl(whd.filter((r) => r.stack_name_ties.length)),
    'osha-state-nursing.jsonl': toJsonl(osha.filter((r) => r.in_state_nursing_set)),
    'osha-stack-name-ties.jsonl': toJsonl(osha.filter((r) => r.stack_name_ties.length)),
    'whd-near-scope.jsonl': toJsonl(nearRows),
    'held.jsonl': toJsonl(held),
    'summary.json': `${JSON.stringify(summary, null, 2)}\n`,
  };
  const outputsText = Object.values(files).join('\n');
  const keyResult = checkDolKey({ summary, whd, osha, whdRawByCase, withheldNames, nameChecks, outputsText, keyValue: process.env.DOL_API_KEY || '' }, key);
  files['key-result.json'] = `${JSON.stringify(keyResult, null, 2)}\n`;
  return { files, summary, keyResult };
}

function writeOut(outDir, files) {
  mkdirSync(outDir, { recursive: true });
  const sums = [];
  for (const name of Object.keys(files).sort()) {
    writeFileSync(`${outDir}/${name}`, files[name]);
    sums.push(`${sha256(files[name])}  ${name}`);
  }
  writeFileSync(`${outDir}/SHA256SUMS`, `${sums.join('\n')}\n`);
  return sums.join('\n');
}

async function main() {
  const cmd = process.argv[2];
  const state = arg('state', 'WA');
  if (cmd === 'probe') return probe({ state });
  if (cmd === 'pull') {
    return pull({
      state, rawDir: arg('raw-dir'), stackLinks: arg('stack-links'), pageSize: Number(arg('page-size', '5000')),
      reuseWhdPass: flag('reuse-whd-pass'),
    });
  }
  if (cmd === 'build') {
    const key = JSON.parse(readFileSync(arg('key', 'docs/keys/wa-dol-labor-records.key.json'), 'utf8'));
    const opts = { state, rawDir: arg('raw-dir'), cmsProvider: arg('cms-provider'), stackLinks: arg('stack-links'), key };
    const a = await buildOutputs(opts);
    const sumsA = writeOut(arg('out'), a.files);
    if (flag('twice')) {
      const b = await buildOutputs(opts);
      const sumsB = Object.keys(b.files).sort().map((n) => `${sha256(b.files[n])}  ${n}`).join('\n');
      log(JSON.stringify({ deterministic: sumsA === sumsB }));
      if (sumsA !== sumsB) process.exitCode = 1;
    }
    log(JSON.stringify({ key_pass: a.keyResult.pass, passed: a.keyResult.passed, total: a.keyResult.total }));
    for (const i of a.keyResult.items.filter((x) => !x.pass)) log(`FAIL ${i.id}: ${i.detail}`);
    // The files stay written so a failure can be read, but a run that misses
    // the answer key must not look like a success to whatever started it.
    if (!a.keyResult.pass) process.exitCode = 1;
    return null;
  }
  throw new Error('usage: build-dol-labor-records.mjs probe|pull|build (see the header)');
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(String(e?.message || e)); process.exit(1); });
}

