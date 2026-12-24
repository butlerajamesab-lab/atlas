/**
 * Pull turns: decides which source pull runs next, and when.
 *
 * The scheduler used to keep its timers only in memory, so every
 * restart of Atlas ran every pull again. On 2026-12-21 that came to 504
 * runs; a day with no restart had 27. Here the time of the last run
 * comes from Atlas's own run records (public.atlas_action_receipt), so
 * a restart waits out the time that is left instead of starting over.
 *
 * Rules:
 * - A pull is due one full interval after its last recorded start,
 *   whether that run succeeded, failed or was skipped. A failing source
 *   waits for its next turn; it is not retried on every restart.
 * - Pulls take turns, one at a time, with a pause between them. A pull
 *   still going after maxTurnMs stops holding up the others; it is not
 *   started a second time while it is still going.
 * - The record is read again just before a pull starts, so a run finished
 *   by another copy of Atlas during a deploy counts.
 * - If the record can't be read, the pull does not run. It is tried
 *   again at the next look.
 *
 * Known limit: a run is recorded when it ends. One that is cut off partway
 * leaves no record and is due again after the restart, and two overlapping
 * copies of Atlas can both start a pull that neither has finished.
 */

const MINUTE = 60 * 1000;

export const LOOK_EVERY_MS = MINUTE;
export const FIRST_LOOK_MS = 30 * 1000;
export const PAUSE_BETWEEN_PULLS_MS = 20 * 1000;
export const MAX_TURN_MS = 3 * 60 * MINUTE;

export function rememberRunsEnabled(env = process.env) {
  return env.ATLAS_SCHEDULER_REMEMBER_RUNS !== 'false';
}

// When a pull is next due, in epoch milliseconds. No usable record means
// it is due now. A start time ahead of this clock is not usable: counting
// from it would hold the pull back until the clock caught up.
export function nextDueAt({ lastStartedAt, intervalMs, now }) {
  const started = lastStartedAt ? Date.parse(lastStartedAt) : NaN;
  if (!Number.isFinite(started) || started > now) return now;
  return started + intervalMs;
}

// The recorded run of one pull that started last, or null if it has none.
// Ordered by start, not end: when two copies of Atlas overlap, an older,
// slower run can finish after a newer one. Records dated ahead of `now`
// are passed over, so one bad date can't hide the real last run.
// Keyed by adapter name, because two pulls can share one stream.
export async function readLastRun(supabase, adapterName, now = Date.now()) {
  const { data, error } = await supabase
    .from('atlas_action_receipt')
    .select('requested_at,completed_at,result_json')
    .eq('action_type', 'adapter_run')
    .eq('request_json->>adapter_name', adapterName)
    .lte('requested_at', new Date(now).toISOString())
    .order('requested_at', { ascending: false })
    .limit(1);
  if (error) throw new Error(`last_run_read_failed:${error.message}`);
  return data?.[0] ?? null;
}

export function createPullTurns({
  adapters,
  readLast,
  run,
  onLastRun = () => {},
  onChecked = () => {},
  now = Date.now,
  sleep = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); }),
  pauseMs = PAUSE_BETWEEN_PULLS_MS,
  maxTurnMs = MAX_TURN_MS,
  log = console,
}) {
  const dueAt = new Map(adapters.map((adapter) => [adapter.name, 0]));
  const stillGoing = new Set();
  let looking = false;

  async function takeTurn(adapter) {
    stillGoing.add(adapter.name);
    let timer;
    const work = Promise.resolve()
      .then(() => run(adapter))
      .catch((error) => log.error(`[scheduler] ${adapter.name}: ${error?.message ?? error}`))
      .finally(() => stillGoing.delete(adapter.name));
    const limit = new Promise((resolve) => {
      timer = setTimeout(() => resolve('over_time'), maxTurnMs);
    });
    const outcome = await Promise.race([work, limit]);
    clearTimeout(timer);
    if (outcome === 'over_time') {
      log.error(`[scheduler] ${adapter.name} is still going after ${Math.round(maxTurnMs / MINUTE)} minutes; the next pull takes its turn`);
    }
  }

  async function look() {
    if (looking) return { status: 'already_looking' };
    looking = true;
    const ran = [];
    try {
      for (const adapter of adapters) {
        if (stillGoing.has(adapter.name) || dueAt.get(adapter.name) > now()) continue;

        let last;
        try {
          last = await readLast(adapter.name);
        } catch (error) {
          log.error(`[scheduler] ${adapter.name} held: ${String(error?.message ?? error).slice(0, 180)}`);
          continue;
        }
        if (last) onLastRun(adapter, last);

        const due = nextDueAt({ lastStartedAt: last?.requested_at, intervalMs: adapter.intervalMs, now: now() });
        if (due > now()) {
          dueAt.set(adapter.name, due);
          onChecked(adapter);
          continue;
        }

        if (ran.length > 0) await sleep(pauseMs);
        // Set before the run, so a run whose record fails to save is
        // still not repeated by this process.
        dueAt.set(adapter.name, now() + adapter.intervalMs);
        await takeTurn(adapter);
        ran.push(adapter.name);
        onChecked(adapter);
      }
    } finally {
      looking = false;
    }
    return { status: 'ok', ran };
  }

  return {
    look,
    // null until the run record has been read once for this pull.
    nextDue: (name) => (dueAt.get(name) ? new Date(dueAt.get(name)).toISOString() : null),
  };
}
