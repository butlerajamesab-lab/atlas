// SourceFetchError — a failed upstream fetch is a FAILURE, not an
// empty result (rulebook audit 2026-11-09, Finding 1).
//
// Five adapter fetch paths used to warn-and-return-[] when their
// source failed. Downstream, that empty array reads exactly like a
// healthy draw over unchanging data: the scheduler receipts the run
// as completed/unexpectedly_zero and the outage is invisible — the
// Senate LDA outage hid for two days behind this pattern. Throwing
// this error instead lets the failure propagate to the scheduler,
// which receipts the run as outcomeStatus 'failed' with the error
// attached: a failed fetch is now distinguishable from an empty
// result in the durable record, which is the entire point.
//
// A source answering successfully with zero records still returns
// [] — empty is a data fact; failure is an event. Never conflate
// them.

// A failed axios request keeps the whole request on the error: headers and
// address, and so any key sent in them. Printing such an error, or any error
// whose `cause` it is, prints the key. This keeps what explains the failure
// (message, code, status) and leaves the request and response behind.
export function withoutRequest(error) {
  if (!(error instanceof Error) || !(error.isAxiosError || error.config || error.request || error.response)) return error;
  const safe = new Error(error.message);
  safe.name = error.name;
  if (error.code !== undefined) safe.code = error.code;
  const status = error.response?.status ?? error.status;
  if (status !== undefined) safe.status = status;
  return safe;
}

export class SourceFetchError extends Error {
  constructor(source, cause) {
    const causeMessage = cause instanceof Error ? cause.message : String(cause ?? 'unknown');
    super(`source_fetch_failed: ${source}: ${causeMessage}`);
    this.name = 'SourceFetchError';
    this.source = source;
    this.cause = withoutRequest(cause);
  }
}
