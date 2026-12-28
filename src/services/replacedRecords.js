/**
 * Replaced records: older stored copies of a record Atlas has read again since.
 *
 * The marks live in atlas.signal_event_replaced and are worked out by the
 * database (src/schema/20261224_replaced_records.sql, list and matching as of
 * 20261228_replaced_records_without_identity.sql). Stored records are never
 * changed. This file asks for the marks after a pull, and reads them for the
 * signal search so it counts each record once.
 */
import { createHash } from 'node:crypto';

// Streams where one source number is one official record. The database function
// holds the same list, with what each source's number looks like, and refuses
// any other stream; a test keeps them equal.
export const ONE_RECORD_STREAMS = Object.freeze([
  'atlas_integrity_observations',
  'bls_employment',
  'census_acs',
  'cfpb_complaints',
  'court_listener',
  'dol_whd_violations',
  'fara_foreign_agents',
  'fec_schedule_a_receipts',
  'federal_audits',
  'grants_gov',
  'hud_housing',
  'open_secrets',
  'or_doj_consumer_complaints',
  'osha_inspections',
  'regulations_gov',
  'sam_entities',
  'wa_ag_consumer_complaints',
]);

// The wage pull also writes one declared observation per case.
const ALSO_WRITES = Object.freeze({ dol_whd_violations: ['atlas_integrity_observations'] });

// Marks the older copies in every stream one pull writes. Returns one receipt
// per stream; a failure is returned, not thrown, because the pull itself has
// already been stored and the next run works the marks out again.
export async function markReplacedRecords(client, streamId) {
  const streams = [streamId, ...(ALSO_WRITES[streamId] ?? [])].filter((id) => ONE_RECORD_STREAMS.includes(id));
  const receipts = [];
  for (const id of streams) {
    try {
      const { data, error } = await client.rpc('atlas_mark_replaced_signal_events_v1', { p_stream_id: id });
      if (error) throw new Error(error.message);
      if (!data || data.stream_id !== id) throw new Error('invalid receipt');
      receipts.push(data);
    } catch (error) {
      const message = String(error?.message ?? error).slice(0, 300);
      console.error(`[replaced-records] ${id}: ${message}`);
      receipts.push({ stream_id: id, error: message });
    }
  }
  return receipts;
}

// A test for "is this stored row an older copy?". Throws when the marks can't
// be read: a search that counted both copies would be wrong without saying so.
export async function loadReplacedRecords(client) {
  const { data, error } = await client.rpc('atlas_replaced_signal_events_v1');
  if (error) throw new Error(`replaced_records_read_failed: ${error.message}`);
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('replaced_records_read_failed: invalid answer');
  const marks = new Map(Object.entries(data).map(([id, offsets]) => [id, new Set(offsets.map(Number))]));
  return {
    // Changes whenever any mark moves, also when the number stays the same.
    fingerprint: createHash('sha256').update(JSON.stringify([...marks.keys()].sort().map((id) => [id, [...marks.get(id)].sort((a, b) => a - b)]))).digest('hex'),
    count: [...marks.values()].reduce((sum, offsets) => sum + offsets.size, 0),
    has: (row) => marks.get(row.stream_id)?.has(Number(row.offset)) ?? false,
  };
}

// Pages that list stored records show older copies too, except here: an audit
// its owner has taken off the public site must not stay on show.
const NEWEST_COPY_ONLY = Object.freeze(['federal_audits']);

export async function withoutHiddenCopies(client, streamId, rows) {
  if (!NEWEST_COPY_ONLY.includes(streamId) || !rows.length) return rows;
  const replaced = await loadReplacedRecords(client);
  return rows.filter((row) => !replaced.has({ stream_id: streamId, offset: row.offset }));
}
