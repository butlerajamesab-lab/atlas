/**
 * What one finished pull amounts to, read from its own receipt.
 *
 * A source can refuse a request and still answer "200 OK": the food store
 * list did it on all 277 recorded runs ("Token Required"), and the refusal
 * read as an empty list and was recorded as a success. So a run that stored
 * nothing, and met nothing it already held, is a failure.
 *
 * Two kinds of pull can reach that point:
 * - Most ask for a whole list, or for the newest records. An answer always
 *   holds records, and when nothing has changed they are ones already held
 *   (replayed_count). No records at all means the source did not answer.
 * - A few ask only for what is new, or about named records, and a true answer
 *   can be "none". Such a pull says so itself, in `nothing_new`, and only after
 *   checking that every request was answered. Today: courtlistener,
 *   openstates, fec_campaign_finance, usaspending_stack_awards,
 *   regulations_gov_comments and federal_audits.
 */
const whole = (value) => (Number.isFinite(Number(value)) ? Number(value) : 0);

export function recordsFromSource(receipt) {
  const counted = [receipt?.source_count, receipt?.records_fetched, receipt?.fetched_count, receipt?.filings_fetched, receipt?.records_seen]
    .map(whole).find((count) => count > 0);
  return counted ?? whole(receipt?.ingested_count ?? receipt?.events_inserted) + whole(receipt?.replayed_count ?? receipt?.replays_suppressed);
}

export class StoredNothingError extends Error {
  constructor(receipt) {
    const seen = recordsFromSource(receipt);
    const held = whole(receipt?.held_count);
    const why = seen > 0 || held > 0
      ? `the source sent records (read ${seen}, held back ${held}) and none was stored`
      : 'the source sent no records, and this pull always expects some';
    super(`pull_stored_nothing: ${why}${receipt?.note ? `. ${receipt.note}` : ''}`);
    this.name = 'StoredNothingError';
    this.outcome = 'unexpectedly_zero';
  }
}

const NAMES_KEPT = 100;

/**
 * What a finished run did not get, for its run record. A pull that asks name by
 * name can store records and still have names the source never answered, so
 * "completed" alone would say more than is true. Null when nothing is missing.
 */
export function notReached(receipt) {
  const list = (value) => (Array.isArray(value) ? value : []);
  const unanswered = list(receipt?.names_unanswered);
  const cutShort = list(receipt?.names_truncated);
  const missing = {
    ...(receipt?.stopped_early ? { stopped_early: String(receipt.stopped_early).slice(0, 300) } : {}),
    ...(receipt?.next_name ? { continues_from: receipt.next_name } : {}),
    ...(unanswered.length ? { unanswered_count: unanswered.length, unanswered: unanswered.slice(0, NAMES_KEPT) } : {}),
    ...(cutShort.length ? { cut_short_count: cutShort.length, cut_short: cutShort.slice(0, NAMES_KEPT) } : {}),
    ...(whole(receipt?.held_count) ? { held_count: whole(receipt.held_count) } : {}),
  };
  return Object.keys(missing).length ? missing : null;
}

/** Throws when the run stored nothing and can't show that nothing was due. */
export function pullOutcome(receipt, stored) {
  if (stored > 0) return { outcome: 'productive' };
  if (whole(receipt?.replayed_count ?? receipt?.replays_suppressed) > 0) return { outcome: 'completed_no_change' };
  if (typeof receipt?.nothing_new === 'string' && receipt.nothing_new) {
    return { outcome: 'completed_no_change', nothing_new: receipt.nothing_new };
  }
  throw new StoredNothingError(receipt);
}
