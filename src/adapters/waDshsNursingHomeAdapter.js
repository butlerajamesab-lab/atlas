// Washington DSHS nursing homes: two pulls, one for each use.
//
//   directory  who and where the homes are (name, address, phone,
//              licensee, beds). For contact surfaces.
//              Stream wa_dshs_nh_directory.
//   reports    every report the state posts for each home: inspections,
//              complaint investigations, fire inspections, enforcement
//              letters, dispute results and nurse waivers, with the
//              words on the page. For evidence surfaces.
//              Stream wa_dshs_nh_reports.
//
// Why the reports pull exists: Medicare's citation files give the rule
// that was broken, never what the inspector saw. The narrative is only in
// the CMS-2567 form. medicare.gov refuses scripts, so the federal stream
// (cms_nh_2567_documents) has stayed empty; the state posts the same forms
// on its public locator, and answers plain GET requests.
//
// Facts measured on the live locator, 2026-12-24:
//   - the nursing home list answers as CSV in about 5 seconds (195 homes,
//     193 with a Medicare number, 194 with reports);
//   - each home has one page listing its files as "MM/YYYY - <kind>";
//   - about 100 files are added a month, the oldest posted December 2023;
//   - folder names vary ("inspection", "inspections"), so the kind is
//     normalized and the folder is kept as the state wrote it;
//   - a file the state lists but no longer serves answers HTTP 200 with an
//     HTML page (two of 3,806). Only bytes that start with %PDF- are
//     stored; the rest are named in the receipt and asked for again next time.
//
// What this does not do: read scanned pages. A page with no text layer is
// listed in pages_without_text, and one whose text layer is gibberish in
// pages_garbled, so a reader always knows which words are missing.

import { createHash } from 'node:crypto';

import { cmsProviderEntityId } from './cmsNursingHomeAdapter.js';
import { extractForm2567Pages, FORM_2567_TEXT_EXTRACTOR } from './cmsForm2567Text.js';
import { combineIngestReceipts, postSignalsToAtlas } from './ingestClient.js';
import { buildFortressCsvFormBody, extractFortressCounties, WA_DSHS_JURISDICTION_ID, WA_DSHS_SOURCE_ID } from './waDshsAdapter.js';

const ORIGIN = 'https://fortress.wa.gov';
const LOOKUP = `${ORIGIN}/dshs/adsaapps/lookup`;
const USER_AGENT = 'Atlas-research/1.0 (public records; one request at a time)';

export const WA_NH_DIRECTORY_STREAM_ID = 'wa_dshs_nh_directory';
export const WA_NH_DIRECTORY_MODULE_HINT = 'nursing_home_directory';
export const WA_NH_REPORTS_STREAM_ID = 'wa_dshs_nh_reports';
export const WA_NH_REPORTS_MODULE_HINT = 'nursing_home_state_report';
export const WA_NH_REPORT_READER = Object.freeze({
  name: FORM_2567_TEXT_EXTRACTOR.name,
  version: FORM_2567_TEXT_EXTRACTOR.version,
  parser: 'atlas.wa_dshs_nh_report.v1',
});

export const WA_NH_REQUIRED_COLUMNS = Object.freeze([
  'nf_license_num', 'nf_fed_provider_num', 'nf_name', 'nf_loc_street_address', 'nf_loc_city',
  'nf_loc_zip_cde', 'nf_loc_phone_num', 'NF_County_Name', 'Has Reports?', 'Reports Location',
]);

const REPORT_KINDS = Object.freeze({
  inspection: 'inspection',
  investigation: 'complaint_investigation',
  'fire inspection': 'fire_inspection',
  'enforcement letter': 'enforcement_letter',
  'informal dispute resolution letter': 'dispute_resolution_letter',
  'registered nurse exception letter': 'nurse_waiver_letter',
});

const text = (value) => (value === null || value === undefined ? '' : String(value).trim());
const count = (value) => (/^\d+$/.test(text(value)) ? Number(text(value)) : null);
const sha256 = (value) => createHash('sha256').update(value).digest('hex');
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function waNhEntityId(licenseNumber) {
  return text(licenseNumber) ? `wa_dshs_license:NH:${text(licenseNumber)}` : null;
}

// ---------- the state's website ----------

async function request(method, url, { body, timeout = 120_000 } = {}) {
  const response = await fetch(url, {
    method,
    body,
    signal: AbortSignal.timeout(timeout),
    headers: {
      'User-Agent': USER_AGENT,
      ...(body ? { 'Content-Type': 'application/x-www-form-urlencoded' } : {}),
    },
  });
  return { status: response.status, headers: Object.fromEntries(response.headers), bytes: Buffer.from(await response.arrayBuffer()) };
}

// One request at a time, spaced out, with one retry when the state's site
// drops the connection or answers with a server error.
export function createFortressClient({ delayMs = 1500, retryDelayMs = 10_000, send = request, sleep = pause } = {}) {
  let first = true;
  return async function fortress(method, url, options) {
    for (let attempt = 1; ; attempt += 1) {
      if (!first) await sleep(delayMs);
      first = false;
      try {
        const answer = await send(method, url, options);
        if (answer.status < 500 || attempt === 2) return answer;
      } catch (error) {
        if (attempt === 2) return { status: null, headers: {}, bytes: Buffer.alloc(0), error: text(error?.message ?? error).slice(0, 200) };
      }
      await sleep(retryDelayMs);
    }
  };
}

function parseCsv(body) {
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  const source = body.replace(/^\uFEFF/, '');
  for (let i = 0; i < source.length; i += 1) {
    const char = source[i];
    if (quoted) {
      if (char === '"' && source[i + 1] === '"') { field += '"'; i += 1; } else if (char === '"') quoted = false;
      else field += char;
    } else if (char === '"') quoted = true;
    else if (char === ',') { row.push(field); field = ''; } else if (char === '\n') {
      row.push(field.replace(/\r$/, ''));
      rows.push(row);
      row = [];
      field = '';
    } else field += char;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  return rows.filter((values) => values.some((value) => value !== ''));
}

// Every home the state licenses. All counties on the live form are asked
// for by name, so a county the state adds is picked up by itself.
export async function fetchWaNursingHomes(fortress) {
  const form = await fortress('GET', `${LOOKUP}/NHAdvLookup.aspx`);
  const counties = extractFortressCounties(form.bytes.toString('utf8'));
  if (form.status !== 200 || !counties.length) throw new Error(`wa_dshs_nh_form_unreadable: status=${form.status} counties=${counties.length}`);
  const answer = await fortress('POST', `${LOOKUP}/NHAdvResults.aspx`, { body: buildFortressCsvFormBody(counties), timeout: 600_000 });
  const [headers = [], ...rows] = parseCsv(answer.bytes.toString('utf8'));
  const missing = WA_NH_REQUIRED_COLUMNS.filter((column) => !headers.includes(column));
  if (answer.status !== 200 || missing.length) {
    throw new Error(`wa_dshs_nh_list_unreadable: status=${answer.status} missing columns: ${missing.join(', ')}`);
  }
  const homes = rows.map((values) => Object.fromEntries(headers.map((header, i) => [header, values[i] ?? '']).filter(([header]) => header)));
  if (!homes.length) throw new Error('wa_dshs_nh_list_empty: the state answered with no homes');
  const withHomes = new Set(homes.map((home) => text(home.NF_County_Name)));
  return {
    homes,
    source_file_sha256: sha256(answer.bytes),
    counties_asked: counties.length,
    counties_without_homes: counties.filter((county) => !withHomes.has(county)),
  };
}

// ---------- pull 1: the directory ----------

export function normalizeWaNursingHome(home, { retrievedAt, sourceFileSha256 }) {
  const license = text(home.nf_license_num);
  const ccn = text(home.nf_fed_provider_num);
  return {
    signal_type: 'wa_dshs_nursing_home',
    // The state's list carries no date of its own, so this is the day it
    // was read, and says so.
    timestamp: retrievedAt,
    spacetime: {
      region: WA_DSHS_JURISDICTION_ID,
      jurisdiction: WA_DSHS_JURISDICTION_ID,
      city: text(home.nf_loc_city),
      state: 'WA',
      zip: text(home.nf_loc_zip_cde),
    },
    provenance: {
      channel: 'wa_dshs_rcs',
      source_system: 'wa_dshs_fortress_lookup',
      source_url: `${LOOKUP}/NHAdvLookup.aspx`,
      source_file_sha256: sourceFileSha256,
      timestamp_basis: 'date_read',
    },
    payload: {
      external_id: `wa_dshs_nh_directory_${license}`,
      canonical_entity_id: waNhEntityId(license),
      cms_entity_id: cmsProviderEntityId(ccn),
      license_number: license,
      cms_certification_number_ccn: ccn || null,
      facility_name: text(home.nf_name),
      licensee_name: text(home.nf_licensee_name),
      ownership_type: text(home.nf_ownership_type_desc),
      address: text(home.nf_loc_street_address),
      city: text(home.nf_loc_city),
      zip: text(home.nf_loc_zip_cde),
      county: text(home.NF_County_Name),
      telephone: text(home.nf_loc_phone_num),
      fax: text(home.nf_loc_fax_num),
      total_beds: count(home.TOTAL_Beds_nf_bed_count),
      medicare_beds: count(home.XVIII_Beds_nf_bed_count),
      medicaid_beds: count(home.XIX_Beds_nf_bed_count),
      medicare_medicaid_beds: count(home.T1819_Beds_nf_bed_count),
      has_reports: text(home['Has Reports?']) === 'Yes',
      // The state's row as served, without the three columns that name staff.
      raw: Object.fromEntries(Object.entries(home).filter(([column]) => !column.startsWith('nf_staff_'))),
    },
  };
}

const canonical = (value) => JSON.stringify(value, (_, inner) => (
  inner && typeof inner === 'object' && !Array.isArray(inner)
    ? Object.fromEntries(Object.entries(inner).sort(([a], [b]) => (a < b ? -1 : 1)))
    : inner));

// Stores a home only when something about it changed, so the stream reads
// as a history of changes and not one full copy per month. A home missing
// from the list is reported, never removed.
export async function ingestWaNursingHomeDirectory({
  fortress = createFortressClient(),
  readStored = readStoredDirectory,
  post = postToAtlas,
  retrievedAt = new Date().toISOString(),
} = {}) {
  const list = await fetchWaNursingHomes(fortress);
  const stored = await readStored();
  const signals = [];
  const seen = new Set();
  let unchanged = 0;
  let withoutLicense = 0;
  for (const home of list.homes) {
    const signal = normalizeWaNursingHome(home, { retrievedAt, sourceFileSha256: list.source_file_sha256 });
    const license = signal.payload.license_number;
    if (!license) { withoutLicense += 1; continue; }
    if (seen.has(license)) continue;
    seen.add(license);
    if (canonical(stored.get(license)) === canonical(signal.payload)) unchanged += 1;
    else signals.push(signal);
  }
  const posted = await post(WA_NH_DIRECTORY_MODULE_HINT, signals);
  return {
    ...posted,
    // Unchanged homes were compared field by field with the stored record.
    replayed_count: posted.replayed_count + unchanged,
    source_count: list.homes.length,
    homes_unchanged: unchanged,
    homes_without_license: withoutLicense,
    homes_no_longer_listed: [...stored.keys()].filter((license) => !seen.has(license)).sort(),
    counties_asked: list.counties_asked,
    counties_without_homes: list.counties_without_homes,
    source_file_sha256: list.source_file_sha256,
  };
}

// ---------- pull 2: the reports ----------

const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
const unescapeHtml = (value) => value.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (whole, name) => {
  if (name[0] !== '#') return ENTITIES[name.toLowerCase()] ?? whole;
  return String.fromCodePoint(/^#x/i.test(name) ? parseInt(name.slice(2), 16) : Number(name.slice(1)));
});

export function parseReportList(html) {
  const documents = new Map();
  for (const [, href, inner] of String(html).matchAll(/<a[^>]*href="([^"]+\.pdf)"[^>]*>([\s\S]*?)<\/a>/gi)) {
    const path = unescapeHtml(href);
    const match = /\/RCSForms\/NH\/([^/]+)\/([^/]+)\/(.+)$/i.exec(path);
    if (!match) continue;
    const label = unescapeHtml(inner.replace(/<[^>]+>/g, '')).replace(/\s+/g, ' ').trim();
    const posted = /^(\d{2})\/(\d{4})\b/.exec(label);
    const folder = match[2];
    documents.set(path, {
      path,
      url: ORIGIN + path.split('/').map(encodeURIComponent).join('/'),
      file_name: match[3].split('/').pop(),
      folder,
      kind: REPORT_KINDS[folder.trim().toLowerCase().replace(/s$/, '')] ?? 'other',
      label,
      posted_month: posted ? `${posted[2]}-${posted[1]}` : null,
    });
  }
  return [...documents.values()];
}

// The locator prints a line up the right-hand margin of every page.
const STAMP = /^(This document|(This document )?was prepared by Residential Care Services for the Locator website\.?)$/;

// One page as the reader sees it: a line per row of print, with columns
// held apart by spaces, so the inspector's column and the home's reply
// beside it stay separate.
export function layoutPage(items) {
  const rows = [];
  for (const item of [...items].sort((a, b) => b.y - a.y || a.x - b.x)) {
    if (item.x > 560 && STAMP.test(item.str.trim())) continue;
    const last = rows.at(-1);
    if (last && last.y - item.y <= 2) last.items.push(item);
    else rows.push({ y: item.y, items: [item] });
  }
  return rows.map(({ items: cells }) => {
    let line = '';
    for (const cell of cells.sort((a, b) => a.x - b.x)) {
      const column = Math.round(cell.x / 5);
      if (line.length < column) line = line.padEnd(column);
      line += cell.str;
    }
    // Postgres cannot store NUL in JSON; the other control characters carry no words.
    return line.replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, ' ').trimEnd();
  }).filter(Boolean).join('\n').toWellFormed();
}

// Some of the state's files print in a font with no letter table: the page
// looks right on screen, but its text comes out as ")*#+$'", in every PDF
// reader. Measured on 1,727 pages of 120 files, readable pages have at least
// 7% of these everyday words and are mostly letters; garbled ones have
// neither. The few pages with very little on them can land on either side.
const EVERYDAY = new Set(('the of and to in for was is on or with not from by that be at as this no were are state date page name '
  + 'if you any an has have had it their your resident facility').split(' '));

export function isReadable(page) {
  const printed = page.replace(/\s/g, '');
  const words = page.toLowerCase().match(/[a-z]{2,}/g) ?? [];
  return (printed.match(/[A-Za-z]/g) ?? []).length >= printed.length * 0.5
    && words.filter((word) => EVERYDAY.has(word)).length >= words.length * 0.06;
}

const isoDate = (month, day, year) => `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}`;

// The header every page of a deficiency form repeats. Two forms share the
// layout: the federal CMS-2567 prints the home's Medicare number, and the
// state's own form (WAC rules, L tags) prints its license number. Null when
// the page is neither. A header that does not give exactly one number or
// one date leaves that field null: it is never guessed. Some text layers
// are the state's own machine reading of a scan, with stray spaces, so the
// wording is matched with the spaces taken out.
export function readFormHeader(page) {
  const squashed = page.replace(/\s/g, '');
  if (!/STATEMENTOFDEFICIENC/i.test(squashed) || !/IDENTIFICATIONNUM/i.test(squashed)) return null;
  const top = page.split(/\(X4\)|SUMMARY STATEMENT/)[0].replace(/PRINTED:?\s*\d{1,2}\/\d{1,2}\/\d{4}/gi, '');
  const only = (values) => (new Set(values).size === 1 ? values[0] : null);
  const ccn = only([...top.matchAll(/(?<![\w-])(50[0-9A-Z]\d{3})(?![\w-])/g)].map((m) => m[1]));
  const stateForm = !ccn && /STATEFORM|WashingtonDepartmentofSocialandHealthServices/i.test(squashed);
  return {
    form: ccn ? 'cms_2567' : stateForm ? 'wa_state_form' : 'unidentified',
    cms_certification_number_ccn: ccn,
    survey_date: only([...top.matchAll(/\b(\d{1,2})\/(\d{1,2})\/(20\d{2})\b/g)].map((m) => isoDate(m[1], m[2], m[3]))),
    event_id: /Event ID:\s*([0-9A-Z]+(?:-[0-9A-Z]+)?)/.exec(page)?.[1] ?? null,
  };
}

function readTags(page) {
  const tags = [];
  const lines = page.split('\n');
  const heading = lines.findIndex((line) => /REGULATORYORLSC/i.test(line.replace(/\s/g, '')));
  for (const line of heading < 0 ? [] : lines.slice(heading + 1)) {
    const tag = /^\s{0,12}\{?([A-Z]) ?(\d{3,4})\}?(?=\s|$)/.exec(line);
    if (tag) {
      const id = `${tag[1]}${tag[2].padStart(4, '0')}`;
      if (tags.at(-1)?.tag !== id) tags.push({ tag: id, scope_severity: null });
    }
    const grade = /^\s{0,12}SS ?= ?([A-L])\b/.exec(line);
    if (grade && tags.length) tags.at(-1).scope_severity ??= grade[1];
  }
  return tags;
}

// Groups pages into the forms they belong to. One file often holds several:
// the revisit first, then the original inspection.
export function readReport(pages) {
  const forms = [];
  const printed = [];
  const withoutText = [];
  const garbled = [];
  for (const { number, items } of pages) {
    const page = layoutPage(items);
    if (page.replace(/\s/g, '').length < 40) { withoutText.push(number); continue; }
    if (!isReadable(page)) { garbled.push(number); continue; }
    printed.push({ page: number, text: page });
    const header = readFormHeader(page);
    if (!header) continue;
    const key = canonical(header);
    let form = forms.find((candidate) => candidate.key === key);
    if (!form) forms.push(form = { key, ...header, pages: [], citations: [] });
    form.pages.push(number);
    for (const found of readTags(page)) {
      if (/^[A-Z]0000$/.test(found.tag)) continue; // opening comments, not a citation
      const known = form.citations.find((citation) => citation.tag === found.tag);
      if (known) known.scope_severity ??= found.scope_severity;
      else form.citations.push(found);
    }
  }
  return {
    page_count: pages.length,
    pages_without_text: withoutText,
    pages_garbled: garbled,
    forms: forms.map(({ key, ...form }) => form),
    pages: printed,
  };
}

export function normalizeWaNursingHomeReport({ home, document, bytes, headers = {}, report }) {
  const license = text(home.nf_license_num);
  const ccn = text(home.nf_fed_provider_num);
  const modified = Date.parse(text(headers['last-modified']));
  const fileDate = Number.isNaN(modified) ? null : new Date(modified).toISOString();
  if (!fileDate && !document.posted_month) throw new Error(`wa_dshs_nh_report_undated: ${document.path}`);
  return {
    signal_type: 'wa_dshs_nursing_home_report',
    timestamp: fileDate ?? `${document.posted_month}-01T00:00:00.000Z`,
    spacetime: {
      region: WA_DSHS_JURISDICTION_ID,
      jurisdiction: WA_DSHS_JURISDICTION_ID,
      city: text(home.nf_loc_city),
      state: 'WA',
      zip: text(home.nf_loc_zip_cde),
    },
    provenance: {
      channel: 'wa_dshs_rcs',
      source_system: 'wa_dshs_fortress_lookup',
      source_url: document.url,
      source_page_url: `${LOOKUP}/NHForms.aspx?ref=adv&Lic=${encodeURIComponent(license)}`,
      source_file_sha256: sha256(bytes),
      source_file_bytes: bytes.length,
      source_file_modified: fileDate,
      source_etag: text(headers.etag) || null,
      timestamp_basis: fileDate ? 'file_modified' : 'posted_month',
    },
    payload: {
      external_id: `wa_dshs_nh_report_${license}_${sha256(document.path).slice(0, 16)}`,
      canonical_entity_id: waNhEntityId(license),
      cms_entity_id: cmsProviderEntityId(ccn),
      license_number: license,
      cms_certification_number_ccn: ccn || null,
      facility_name: text(home.nf_name),
      report_kind: document.kind,
      state_folder: document.folder,
      state_label: document.label,
      posted_month: document.posted_month,
      file_name: document.file_name,
      reader: WA_NH_REPORT_READER,
      ...report,
    },
  };
}

function monthsAgo(retrievedAt, months) {
  const date = new Date(retrievedAt);
  return new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() - months, 1)).toISOString().slice(0, 7);
}

// Reads each home's list and downloads only the files Atlas does not hold.
// Files posted in the last `recheckMonths` are also asked, without a
// download, whether they changed; a changed file is stored beside the old
// one. Files that leave the state's site stay in Atlas and are counted.
export async function ingestWaNursingHomeReports({
  fortress = createFortressClient(),
  readStored = readStoredReports,
  post = postToAtlas,
  readPages = extractForm2567Pages,
  maxNewDocuments = 300,
  recheckMonths = 3,
  licenses = null,
  retrievedAt = new Date().toISOString(),
  log = console.log,
} = {}) {
  const list = await fetchWaNursingHomes(fortress);
  const homes = list.homes.filter((home) => text(home['Has Reports?']) === 'Yes'
    && (!licenses || licenses.includes(text(home.nf_license_num))));
  const stored = await readStored();
  const recheckFrom = monthsAgo(retrievedAt, recheckMonths);
  const receipts = [];
  const held = [];
  const notServed = [];
  const listed = new Set();
  let alreadyStored = 0;
  let waiting = 0;
  let queued = 0;
  let batch = [];
  const flush = async () => {
    if (batch.length) receipts.push(await post(WA_NH_REPORTS_MODULE_HINT, batch));
    batch = [];
  };

  for (const home of homes) {
    const license = text(home.nf_license_num);
    const index = await fortress('GET', `${LOOKUP}/NHForms.aspx?ref=adv&Lic=${encodeURIComponent(license)}`);
    const page = index.bytes.toString('utf8');
    if (index.status !== 200 || !/NH Reports/.test(page)) {
      held.push({ license_number: license, reason: 'report_list_not_answered', status: index.status });
      continue;
    }
    for (const document of parseReportList(page)) {
      listed.add(document.url);
      const known = stored.get(document.url);
      if (known) {
        const recent = document.posted_month && document.posted_month >= recheckFrom;
        const head = recent ? await fortress('HEAD', document.url) : null;
        const etag = text(head?.headers?.etag);
        if (!head || head.status !== 200 || !etag || known.some((version) => version.etag === etag)) { alreadyStored += 1; continue; }
      }
      if (queued >= maxNewDocuments) { waiting += 1; continue; }
      const file = await fortress('GET', document.url);
      // The state answered, and what it answered is not the file. That is the
      // state's gap, so it is reported without failing every later run.
      if (file.status === 200 && file.bytes.subarray(0, 5).toString('latin1') !== '%PDF-') { notServed.push(document.url); continue; }
      if (file.status !== 200) {
        held.push({ license_number: license, reason: 'file_not_answered', status: file.status, source_url: document.url });
        continue;
      }
      if (known?.some((version) => version.sha256 === sha256(file.bytes))) { alreadyStored += 1; continue; }
      let report;
      try {
        report = readReport(await readPages(file.bytes));
      } catch (error) {
        held.push({ license_number: license, reason: 'pdf_not_readable', detail: text(error?.message).slice(0, 160), source_url: document.url });
        continue;
      }
      queued += 1;
      batch.push(normalizeWaNursingHomeReport({ home, document, bytes: file.bytes, headers: file.headers, report }));
      if (batch.length >= 5) await flush();
    }
    log(`[wa-nh-reports] ${license} listed=${listed.size} new=${queued} held=${held.length}`);
  }
  await flush();

  const posted = combineIngestReceipts(receipts);
  return {
    ...posted,
    replayed_count: posted.replayed_count + alreadyStored,
    source_count: listed.size,
    homes_read: homes.length,
    documents_already_stored: alreadyStored,
    documents_waiting: waiting,
    documents_listed_but_not_served: notServed,
    documents_no_longer_listed: licenses ? null : [...stored.keys()].filter((url) => !listed.has(url)).length,
    // The runner reports a run with anything held as held, not finished.
    ...(waiting ? { source_window_incomplete: true } : {}),
    ...(held.length ? {
      source_hold_count: held.length,
      source_hold: { source: WA_NH_REPORTS_STREAM_ID, reason: 'documents_not_read', held_count: held.length, held_refs: held.slice(0, 25) },
    } : {}),
  };
}

// ---------- Atlas ----------

function postToAtlas(moduleHint, signals) {
  return postSignalsToAtlas({
    sourceId: WA_DSHS_SOURCE_ID,
    jurisdictionId: WA_DSHS_JURISDICTION_ID,
    moduleHint,
    signals,
    batchSize: moduleHint === WA_NH_REPORTS_MODULE_HINT ? 5 : 25,
    timeoutMs: 180_000,
  });
}

async function readStream(streamId, columns) {
  const { supabase } = await import('../lib/supabaseClient.js');
  const rows = [];
  for (let from = 0; ; from += 500) {
    const { data, error } = await supabase.from('signal_events').select(columns)
      .eq('stream_id', streamId).order('ingested_at').order('event_identity_hash').range(from, from + 499);
    if (error) throw error;
    rows.push(...data);
    if (data.length < 500) return rows;
  }
}

async function readStoredDirectory() {
  const rows = await readStream(WA_NH_DIRECTORY_STREAM_ID, 'payload');
  return new Map(rows.map(({ payload }) => [payload.license_number, payload])); // newest last
}

async function readStoredReports() {
  const rows = await readStream(WA_NH_REPORTS_STREAM_ID, 'url:provenance->>source_url,etag:provenance->>source_etag,sha256:provenance->>source_file_sha256');
  const byUrl = new Map();
  for (const { url, etag, sha256: digest } of rows) byUrl.set(url, [...(byUrl.get(url) ?? []), { etag, sha256: digest }]);
  return byUrl;
}
