import { stated, notStated } from './notStated.js';
import { daysAgo, recentWholeReading, saveWholeReading } from './weeklyReading.js';
import { supabaseResumeStore } from './courtListenerAdapter.js';
import { isFullyStored, postSignalsToAtlas } from './ingestClient.js';
import { fetchSocrataRows, firstValue, observationEnvelope, stableExternalId } from './socrataPublicDataAdapter.js';

export const WA_AG_API_URL = 'https://data.wa.gov/resource/gpri-47xz.json';
export const WA_AG_SOURCE_URL = 'https://data.wa.gov/Consumer-Protection/Attorney-General-Consumer-Complaints/gpri-47xz';

export function normalizeWaAgComplaint(record) {
  const openedDate = firstValue(record, ['openeddate']);
  const business = stated(record.business);
  const category = stated(record.businesscategory);
  const city = stated(record.businesscity);
  const state = stated(record.businessstate);
  const zip = stated(record.businesszip);
  const street1 = stated(record.businessstreetline1);
  const businessId = stated(record.business_id);
  const id = stableExternalId('wa_ag', record, ['id'], [openedDate, business, city, category]);
  const envelope = observationEnvelope({
    signalType: 'state_ag_consumer_complaint', timestamp: openedDate, jurisdiction: 'us_state_wa',
    region: 'us_state_wa', channel: 'wa_ag', sourceSystem: 'washington_attorney_general_consumer_protection', sourceUrl: WA_AG_SOURCE_URL,
    geography: { state, city, zip },
    payload: {
      external_id: id, complaint_id: firstValue(record, ['id']), business_name: business,
      // The Attorney General's own number for the business. It ties complaints
      // about one business together; it is not the state's UBI number.
      ag_business_id: businessId,
      business_category: category, naics: firstValue(record, ['naics']), naics_name: firstValue(record, ['naicsname']),
      status: firstValue(record, ['status']), opened_date: openedDate, opened_year: firstValue(record, ['openedyear']),
      estimated_savings: firstValue(record, ['estimatedsavings']), actual_savings: firstValue(record, ['actualsavings']),
      business_street_1: street1, business_street_2: stated(record.businessstreetline2),
      business_city: city, business_state: state, business_zip: zip, geocode: firstValue(record, ['geocode']),
      disclaimer: 'The existence of a complaint is not evidence of wrongdoing.',
    },
  });
  return {
    ...envelope,
    not_stated_by_source: notStated({
      business_name: business, ag_business_id: businessId, business_category: category, business_street_1: street1,
      business_city: city, business_state: state, business_zip: zip,
    }),
  };
}

const STREAM_ID = 'wa_ag_consumer_complaints';
const MOST_ROWS_IN_ONE_READING = 50000;

// Every day: complaints opened in the last 30 days. Once a week: every
// complaint opened since `coverageSince`, because a complaint's status and
// savings change for months after it is opened, and the source rewrites every
// row nightly, so it can't be asked which ones changed.
export async function ingestWaAgComplaints({
  coverageSince = '2026-01-01', now = new Date(), resumeStore = null, apiBaseUrl,
  fetchRows = fetchSocrataRows, post = postSignalsToAtlas,
} = {}) {
  const fullReading = !await recentWholeReading(resumeStore, STREAM_ID, { now, since: coverageSince });
  const since = fullReading ? coverageSince : daysAgo(now, 30);
  const rows = await fetchRows({ apiUrl: WA_AG_API_URL, where: `openeddate >= '${since}'`, order: 'id', limit: MOST_ROWS_IN_ONE_READING, pageSize: 1000 });
  if (rows.length >= MOST_ROWS_IN_ONE_READING) throw new Error(`wa_ag_reading_cut_short: ${rows.length} complaints since ${since}`);
  if (!rows.length) return { accepted: true, ingested_count: 0, source_count: 0, note: `No complaints returned since ${since}` };
  const receipt = await post({ sourceId: 'wa_ag', jurisdictionId: 'us_state_wa', moduleHint: 'consumer_protection', signals: rows.map(normalizeWaAgComplaint), apiBaseUrl });
  // A reading that was only partly stored doesn't count as done.
  if (fullReading && isFullyStored(receipt)) await saveWholeReading(resumeStore, STREAM_ID, { now, since, records: rows.length });
  return { ...receipt, source_count: rows.length, opened_since: since };
}

// Scheduler entry point.
export async function runScheduledWaAgComplaints(args = {}) {
  const { supabase } = await import('../lib/supabaseClient.js');
  return ingestWaAgComplaints({ ...args, resumeStore: supabaseResumeStore(supabase) });
}
