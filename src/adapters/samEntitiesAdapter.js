import { createInterface } from 'node:readline';
import { pipeline, Readable } from 'node:stream';
import { createInflateRaw } from 'node:zlib';
import axios from 'axios';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas } from './ingestClient.js';
import { notStated, stated } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';

// Organizations registered to receive federal money, from SAM.gov's public
// monthly file. It gives each one its federal ID (UEI), so a housing
// authority or nonprofit held by name can be tied to its awards and audits.
const FILE_URL = 'https://api.sam.gov/data-services/v1/extracts';
const SITE_URL = 'https://sam.gov/entity/';
const STREAM_ID = 'sam_entities';
// The month's file appears in its first days (the first Sunday).
const LAST_DAY_TO_WAIT = 10;
// Columns of the public file, layout V2, checked on 2026-12-28 against
// SAM.gov's own answer for one registrant. Columns 46 to 109 are contact
// people and are never read.
const COLUMN = {
  uei: 0, eftIndicator: 2, cage: 3, status: 5, expires: 8, updated: 9, activated: 10, name: 11, dba: 12, division: 13,
  street1: 15, street2: 16, city: 17, state: 18, zip: 19, country: 21, started: 24, structure: 27, incorporatedIn: 28, businessTypes: 31, naics: 32,
};
const COLUMNS = 142;
const SOLE_PROPRIETOR = '2J';
const STATUS = { A: 'active', E: 'expired' };

const day = (text) => (/^\d{8}$/.test(text ?? '') ? `${text.slice(0, 4)}-${text.slice(4, 6)}-${text.slice(6)}` : null);

export function normalizeSamEntity(line) {
  const columns = line.split('|');
  if (columns.length !== COLUMNS) throw new Error(`sam_layout_changed: a line has ${columns.length} columns, not ${COLUMNS}`);
  const value = (name) => stated(columns[COLUMN[name]]);
  const uei = value('uei');
  const updated = day(value('updated'));
  if (!uei || !updated) throw new Error('sam_entity_without_uei_or_update_date');
  const eftIndicator = value('eftIndicator');
  // A sole proprietor's address is usually a home, so only the town is kept.
  const street = value('structure') === SOLE_PROPRIETOR ? null : [value('street1'), value('street2')].filter(Boolean).join(', ') || null;
  const said = {
    cage_code: value('cage'),
    doing_business_as: value('dba'),
    division: value('division'),
    registration_expires: day(value('expires')),
    activated: day(value('activated')),
    city: value('city'),
    zip: value('zip'),
    started: day(value('started')),
    entity_structure_code: value('structure'),
    incorporated_in: value('incorporatedIn'),
    primary_naics: value('naics'),
  };
  return {
    signal_type: 'federal_award_registration',
    timestamp: `${updated}T00:00:00.000Z`,
    spacetime: { region: `us_state_${columns[COLUMN.state].toLowerCase()}`, jurisdiction: 'us_federal', city: said.city },
    provenance: { channel: 'sam_gov', source_system: 'sam_public_monthly_file', source_url: `${SITE_URL}${uei}/coreData` },
    payload: {
      // One organization can hold several registrations, one per bank account.
      external_id: eftIndicator ? `sam_${uei}_${eftIndicator}` : `sam_${uei}`,
      uei,
      eft_indicator: eftIndicator,
      legal_name: value('name'),
      registration_status: STATUS[columns[COLUMN.status]] ?? columns[COLUMN.status],
      last_updated: updated,
      state: columns[COLUMN.state],
      street,
      business_type_codes: (value('businessTypes') ?? '').split('~').filter(Boolean),
      ...said,
      source_url: `${SITE_URL}${uei}/coreData`,
    },
    not_stated_by_source: notStated(said),
  };
}

// The bytes of a zip file's first entry, read as they arrive: the file is 560
// MB once open. SAM.gov puts a zip inside the zip, so an entry that is one is
// opened too.
export async function* firstZipEntry(chunks) {
  const source = chunks[Symbol.asyncIterator]();
  let head = Buffer.alloc(0);
  const need = async (size) => {
    while (head.length < size) {
      const { value, done } = await source.next();
      if (done) throw new SourceFetchError('sam_entities', 'the file ended before its first record');
      head = Buffer.concat([head, value]);
    }
  };
  await need(30);
  if (head.readUInt32LE(0) !== 0x04034b50) throw new SourceFetchError('sam_entities', 'the answer is not a zip file');
  const method = head.readUInt16LE(8);
  const nameEnd = 30 + head.readUInt16LE(26);
  const start = nameEnd + head.readUInt16LE(28);
  await need(start);
  const name = head.subarray(30, nameEnd).toString();
  async function* rest() {
    yield head.subarray(start);
    for (let next = await source.next(); !next.done; next = await source.next()) yield next.value;
  }
  let body = rest();
  if (method === 8) {
    body = createInflateRaw();
    pipeline(Readable.from(rest()), body, () => {});
  }
  yield* /\.zip$/i.test(name) ? firstZipEntry(body) : body;
}

// Every organization of one state. The file's first line says how many
// records it holds; reading a different number is an error.
export async function readSamFile(chunks, { state }) {
  const lines = createInterface({ input: Readable.from(firstZipEntry(chunks)), crlfDelay: Infinity });
  const signals = [];
  let promised = null;
  let read = 0;
  for await (const line of lines) {
    if (line.startsWith('BOF ')) {
      promised = Number(line.trim().split(/\s+/)[5]);
    } else if (!line.startsWith('EOF ') && line) {
      read += 1;
      const columns = line.split('|', COLUMN.country + 1);
      // "WA" is also Western Australia.
      if (columns[COLUMN.state] === state && columns[COLUMN.country] === 'USA') signals.push(normalizeSamEntity(line));
    }
  }
  if (!promised || read !== promised) throw new SourceFetchError('sam_entities', `the file promises ${promised} records and ${read} were read`);
  return signals;
}

// SAM.gov answers 400 both for a month it hasn't published and for a wrong
// request, and says which in a short JSON answer. Null when it can't be read.
async function answerOf(stream) {
  try {
    let text = '';
    for await (const chunk of stream) {
      text += chunk;
      if (text.length > 10000) return null;
    }
    return JSON.parse(text);
  } catch {
    return null;
  }
}

// The month's file as a stream, or null when it isn't published yet. The key
// travels in the address, so a failure is reported by its status alone.
async function openSamFile(month) {
  if (!process.env.SAM_API_KEY) throw new SourceFetchError('sam_entities', 'SAM_API_KEY is not set');
  const [year, number] = month.split('-');
  const params = { api_key: process.env.SAM_API_KEY, fileType: 'ENTITY', sensitivity: 'PUBLIC', frequency: 'MONTHLY', date: `${number}/${year}` };
  try {
    return (await axios.get(FILE_URL, { params, responseType: 'stream', timeout: 600000 })).data;
  } catch (error) {
    const status = error?.response?.status;
    const why = status === 400 ? await answerOf(error.response.data) : null;
    if (/^The File does not exist/i.test(why?.detail ?? '')) return null;
    const code = /^[A-Z]{2,5}$/.test(why?.errorCode ?? '') ? `, SAM.gov's code ${why.errorCode}` : '';
    throw new SourceFetchError('sam_entities', `the monthly file was not returned (${status ?? error?.code ?? 'no answer'}${code})`);
  }
}

// Once a month for each state, because the file is monthly.
export async function ingestSamEntities({ state = 'WA', now = new Date(), resumeStore = null, open = openSamFile, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const month = `${now.toISOString().slice(0, 7)}-01`;
  const nothing = (reason) => ({ accepted: true, ingested_count: 0, source_count: 0, nothing_new: reason });
  const last = resumeStore ? await resumeStore.load(STREAM_ID) : null;
  if (last?.scope === state && String(last.window_since).slice(0, 10) === month) return nothing(`the file for ${month.slice(0, 7)} is already stored`);
  const file = await open(month);
  if (!file) {
    if (now.getUTCDate() <= LAST_DAY_TO_WAIT) return nothing(`SAM.gov has not published the file for ${month.slice(0, 7)} yet`);
    throw new SourceFetchError('sam_entities', `SAM.gov has no file for ${month.slice(0, 7)}`);
  }
  const signals = await readSamFile(file, { state });
  const receipt = await post({ sourceId: STREAM_ID, jurisdictionId: 'us_federal', moduleHint: 'public_money', signals, apiBaseUrl });
  if (isFullyStored(receipt)) {
    await resumeStore?.save(STREAM_ID, {
      window_since: month, window_started_at: now.toISOString(), next_url: null, scope: state, hour_started_at: now.toISOString(),
      requests_this_hour: 0, pages_read: 1, records_read: signals.length, stopped_by: 'window_complete',
    });
  }
  return { ...receipt, source_count: signals.length, file_month: month.slice(0, 7) };
}

// Scheduler entry point.
export async function runScheduledSamEntities(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestSamEntities({ ...args, resumeStore: supabaseResumeStore(supabase) });
}
