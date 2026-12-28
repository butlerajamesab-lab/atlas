import axios from 'axios';
import { postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { stated, notStated } from './notStated.js';

const GRANTS_GOV_SEARCH_URL = 'https://api.grants.gov/v1/api/search2';
const PAGE_SIZE = 1000;
const MAX_PAGES = 10;

export function normalizeGrantsGovOpportunity(opportunity) {
  if (!opportunity?.id) throw new Error('grants_gov_opportunity_without_id');
  const sourceUrl = `https://www.grants.gov/search-results-detail/${opportunity.id}`;
  const agency = stated(opportunity.agency);
  // Some notices have no closing date, because they stay open or don't say.
  const closeDate = stated(opportunity.closeDate);
  return {
    signal_type: 'grant_opportunity',
    timestamp: toIsoTimestamp(opportunity.openDate),
    spacetime: { region: 'us_federal', jurisdiction: 'us_federal', agency, close_date: closeDate },
    provenance: { channel: 'grants_gov', source_system: 'grants_gov', source_url: sourceUrl },
    payload: {
      external_id: String(opportunity.id),
      opportunity_number: stated(opportunity.number),
      title: stated(opportunity.title),
      agency,
      agency_code: stated(opportunity.agencyCode),
      open_date: stated(opportunity.openDate),
      close_date: closeDate,
      status: stated(opportunity.oppStatus),
      // Federal program numbers, e.g. 93.777. They tie a notice to its awards.
      assistance_listings: opportunity.cfdaList ?? [],
      source_url: sourceUrl,
    },
    not_stated_by_source: notStated({ close_date: closeDate }),
  };
}

async function defaultHttpPost(body) {
  return (await axios.post(GRANTS_GOV_SEARCH_URL, body, { timeout: 60000 })).data;
}

// Every grant notice open today. Grants.gov says how many there are; reading
// fewer is an error, not a shorter list.
export async function fetchOpenGrants({ httpPost = defaultHttpPost, pageSize = PAGE_SIZE } = {}) {
  const byId = new Map();
  let listed = 0;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const answer = await httpPost({ oppStatuses: 'posted', rows: pageSize, startRecordNum: page * pageSize });
    const hits = answer?.data?.oppHits;
    if (answer?.errorcode !== 0 || !Array.isArray(hits)) throw new Error(`grants_gov_unexpected_response_shape: ${String(answer?.msg ?? 'no list of grants').slice(0, 200)}`);
    listed = Number(answer.data.hitCount);
    for (const hit of hits) byId.set(String(hit.id), hit);
    if (hits.length < pageSize) break;
  }
  if (!(byId.size >= listed)) throw new Error(`grants_gov_reading_cut_short: Grants.gov lists ${listed} open grants and ${byId.size} were read`);
  return [...byId.values()];
}

export async function ingestGrantsGovSignals({ httpPost, pageSize, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const grants = await fetchOpenGrants({ httpPost, pageSize });
  const receipt = await post({
    sourceId: 'grants_gov', jurisdictionId: 'us_federal', moduleHint: 'grants',
    signals: grants.map(normalizeGrantsGovOpportunity), apiBaseUrl,
  });
  return { ...receipt, source_count: grants.length };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log(JSON.stringify({ ok: true, source: 'grants_gov', result: await ingestGrantsGovSignals() }, null, 2));
}
