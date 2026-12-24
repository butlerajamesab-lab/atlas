/**
 * Two separate switches for the Domain 3 signal search.
 *
 * 1. The search itself. While PAUSED_SIGNAL_SEARCH has an entry, nothing starts
 *    it: not the scheduler's timer, not an operator, not a script. To turn it
 *    back on, meet `resumes_when`, then set PAUSED_SIGNAL_SEARCH to null.
 * 2. Copying its results to Lighthouse. Off unless the environment says
 *    ATLAS_SIGNAL_COPY_TO_LIGHTHOUSE_ENABLED=true. Turning the search on does
 *    not turn copying on: results are then saved in Atlas only.
 *
 * Results already stored are not touched by either switch.
 */
export const PAUSED_SIGNAL_SEARCH = Object.freeze({
  since: '2026-12-24',
  reason: 'It reads stored records in a way that is too slow to finish. Its twelve full rules have saved nothing since 2026-11-08: each start is stopped at 30 minutes, after keeping the database busy the whole time. Only its small first rule, on nonprofit filings with missing details, still finished, and it is paused with the rest.',
  resumes_when: 'Its page reading is repaired and tested, and the coordinator approves turning it on. Copying to Lighthouse stays off until the coordinator approves that separately.',
});

export function pausedSignalSearch() {
  return PAUSED_SIGNAL_SEARCH;
}

export function signalSearchPausedResult(paused) {
  return { status: 'skipped', outcome: 'signal_search_paused', paused };
}

export function signalCopyingEnabled(env = process.env) {
  return env.ATLAS_SIGNAL_COPY_TO_LIGHTHOUSE_ENABLED === 'true';
}
