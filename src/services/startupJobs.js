/**
 * What the one-time jobs that start with the server did, for the scheduler's
 * status. It only watches: whether and when a job runs is decided by the job.
 * A job that returns nothing was not asked to run by its settings.
 */
const jobs = new Map([
  'convergence_acceptance',
  'civic_genome_legislative_projection',
  'civic_genome_trait_accounting',
].map((name) => [name, { on: null, running: false, lastRun: null, lastResult: null }]));

export async function watchStartupJob(name, run) {
  jobs.set(name, { on: null, running: true, lastRun: null, lastResult: null });
  try {
    const receipt = await run();
    jobs.set(name, receipt
      ? { on: true, running: false, lastRun: new Date().toISOString(), lastResult: { status: 'ok', receipt } }
      : { on: false, running: false, lastRun: null, lastResult: null });
    return receipt;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    jobs.set(name, {
      on: true, running: false, lastRun: new Date().toISOString(), lastResult: { status: 'error', error: message.slice(0, 500) },
    });
    throw error;
  }
}

export function startupJobsStatus() {
  return Object.fromEntries([...jobs].map(([name, state]) => [name, { ...state }]));
}
