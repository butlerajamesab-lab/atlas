/**
 * Pulls that are switched off on purpose: since when, why, and what turns each
 * one back on. The scheduler, its status page and the manual runner all read
 * this list. A paused pull is not scheduled and can't be started by hand.
 *
 * To turn one back on, meet its `resumes_when`, then delete its entry.
 * Records already stored are not touched by a pause.
 */
const SINCE = '2026-12-24';

const INSPECTIONS = Object.freeze({
  since: SINCE,
  reason: 'No page or evidence lane uses workplace inspections yet, and this dataset carries no penalty, violation type or case status.',
  resumes_when: 'A page or evidence lane asks for workplace inspections, with their citations beside them.',
});

export const PAUSED_PULLS = Object.freeze({
  epa_echo: Object.freeze({
    since: SINCE,
    reason: 'It reads only some versions of each permit, so its violation counts are too low, and it stores "not in significant noncompliance" on every facility whatever EPA says.',
    resumes_when: "The EPA lane's new permit pull replaces it. That pull must store EPA's compliance code exactly as printed, with its meaning and quarter, on the permit EPA files it under, never copied from the facility, and pass a check against EPA's own files.",
  }),
  osha_inspections: INSPECTIONS,
  osha_wa_history: INSPECTIONS,
  fara_foreign_agents: Object.freeze({
    since: SINCE,
    reason: 'The list it reads names each registered agent but not the foreign principal or the country, which is the part that matters.',
    resumes_when: "The pull also reads each registrant's foreign principals and their countries.",
  }),
  or_doj_consumer_complaints: Object.freeze({
    since: SINCE,
    reason: 'Oregon no longer adds to this list, so a daily read brings nothing new.',
    resumes_when: 'Oregon starts adding complaints to the list again.',
  }),
});

export function pausedPull(adapterName) {
  return Object.hasOwn(PAUSED_PULLS, adapterName) ? PAUSED_PULLS[adapterName] : null;
}
