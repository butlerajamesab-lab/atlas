/**
 * Remembers when a pull last read its whole list, so it does that once a week
 * and not every day. One row per stream in public.atlas_adapter_resume_position,
 * the table the court pull already uses.
 */
const DAY = 86400000;

// The last whole reading, if it reached back to `since`, covered the same scope
// (a state, for a pull that reads one) and is under a week old. Null means the whole list is due.
export async function recentWholeReading(store, streamId, { now, since = null, scope = null, days = 7 }) {
  const row = store ? await store.load(streamId) : null;
  if (!row || (row.scope ?? null) !== scope || (since && String(row.window_since) > since)) return null;
  return now - new Date(row.window_started_at) < days * DAY ? row : null;
}

// A whole list with nothing in it is a failed reading: it stays due tomorrow.
export async function saveWholeReading(store, streamId, { now, since, scope = null, records }) {
  if (!records) return;
  await store?.save(streamId, {
    window_since: since, window_started_at: now.toISOString(), next_url: null, scope,
    hour_started_at: now.toISOString(), requests_this_hour: 0, pages_read: 0, records_read: records,
    stopped_by: 'window_complete',
  });
}

export const daysAgo = (now, days) => new Date(now - days * DAY).toISOString().slice(0, 10);
