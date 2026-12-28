import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, sourceUrlFrom, toIsoTimestamp } from './ingestClient.js';
import { stated, statedNumber } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
dotenv.config();

const CENSUS_API_BASE = 'https://api.census.gov/data';
const CENSUS_API_KEY = process.env.CENSUS_API_KEY || '';

// ACS 5-year estimates: poverty, population, median income by county
const VARIABLES = [
  'B01003_001E', // total population
  'B17001_002E', // below poverty level
  'B17001_001E', // people whose poverty status is known: what the poverty rate is out of
  'B19013_001E', // median household income
  'B25077_001E', // median home value
  'B23025_005E', // unemployed
  'B23025_002E', // in labor force
  'B23025_003E', // in civilian labor force: what the unemployment rate is out of
  'NAME',
];

function buildUrl(state, year) {
  const vars = VARIABLES.join(',');
  const key = CENSUS_API_KEY ? `&key=${CENSUS_API_KEY}` : '';
  return `${CENSUS_API_BASE}/${year}/acs/acs5?get=${vars}&for=county:*&in=state:${state}${key}`;
}

export function normalizeCensusCounty(row, headers, year) {
  const get = (varName) => {
    const idx = headers.indexOf(varName);
    return idx >= 0 ? row[idx] : null;
  };
  // The Census Bureau prints large negative codes (-666666666 and others)
  // where it has no estimate. None of these measures can be below zero.
  const estimate = (varName) => {
    const value = statedNumber(get(varName));
    return value === null || value < 0 ? null : value;
  };
  const population = estimate('B01003_001E');
  const belowPoverty = estimate('B17001_002E');
  const medianIncome = estimate('B19013_001E');
  const medianHomeValue = estimate('B25077_001E');
  const unemployed = estimate('B23025_005E');
  const laborForce = estimate('B23025_002E');
  const povertyUniverse = estimate('B17001_001E');
  const civilianLaborForce = estimate('B23025_003E');
  const name = stated(get('NAME'));
  const state = stated(get('state'));
  const county = stated(get('county'));
  if (!state || !county) throw new Error('census_row_without_geography: a county row must carry its state and county codes');
  // A rate needs both of its numbers.
  const percent = (part, whole) => (part === null || !whole ? null : Math.round((part / whole) * 10000) / 100);
  const fips = `${state}${county}`;

  return {
    signal_type: 'demographic_baseline',
    timestamp: toIsoTimestamp(`${year}-01-01`),
    spacetime: {
      region: `us_county_${fips}`,
      jurisdiction: `us_state_${state}`,
      county_fips: fips,
      county_name: name,
    },
    provenance: {
      channel: 'census_acs',
      source_system: 'us_census_bureau',
      source_url: `https://data.census.gov/table?g=050XX00US${fips}`,
    },
    payload: {
      external_id: `census_acs_${year}_${fips}`,
      county_name: name,
      fips,
      population,
      poverty_status_known: povertyUniverse,
      below_poverty: belowPoverty,
      poverty_rate: percent(belowPoverty, povertyUniverse),
      median_household_income: medianIncome,
      median_home_value: medianHomeValue,
      unemployed,
      labor_force: laborForce,
      civilian_labor_force: civilianLaborForce,
      unemployment_rate: percent(unemployed, civilianLaborForce),
      acs_year: year,
    },
  };
}

// The newest five-year release the Census Bureau has published. Each comes out
// around the end of the following year, so the newest possible one is asked for
// first; the Bureau answers 404 for a release that isn't out yet.
export async function fetchCensusCounties(state = '53', { now = new Date(), httpGet = (url) => axios.get(url, { timeout: 30000 }) } = {}) {
  const newest = now.getUTCFullYear() - 1;
  for (let year = newest; year > newest - 3; year -= 1) {
    let response;
    try {
      response = await httpGet(buildUrl(state, year));
    } catch (error) {
      if (error?.response?.status === 404) continue;
      // The message only: the request itself carries the key.
      throw new SourceFetchError('census_acs', error.message);
    }
    const [headers, ...rows] = Array.isArray(response.data) ? response.data : [];
    if (!Array.isArray(headers) || !headers.includes('B01003_001E')) throw new SourceFetchError('census_acs', `the ${year} answer was not a table of counties`);
    return rows.map((row) => normalizeCensusCounty(row, headers, String(year)));
  }
  throw new SourceFetchError('census_acs', `no five-year release found for ${newest - 2} to ${newest}`);
}

export async function ingestCensusSignals({ state = '53', apiBaseUrl } = {}) {
  const signals = await fetchCensusCounties(state);
  return postSignalsToAtlas({
    sourceId: 'census_acs',
    jurisdictionId: `us_state_${state}`,
    moduleHint: 'demographic',
    signals,
    apiBaseUrl,
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const state = process.argv[2] || '53'; // WA = 53
  console.log(`Fetching Census ACS data for state FIPS ${state}...`);
  const result = await ingestCensusSignals({ state });
  console.log(JSON.stringify({ ok: true, source: 'census_acs', state, result }, null, 2));
}
