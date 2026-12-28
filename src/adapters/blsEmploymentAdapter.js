import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { notStated, statedNumber } from './notStated.js';
import { SourceFetchError } from './sourceFetchError.js';
dotenv.config();

const BLS_API_BASE = 'https://api.bls.gov/publicAPI/v2/timeseries/data/';
const BLS_API_KEY = process.env.BLS_API_KEY || '';

// Local Area Unemployment Statistics: Washington, the Seattle area, and all 39
// counties. County series carry the county's own FIPS code, the same number the
// Census pull stores. Six older entries for other metro areas never returned a
// single month and are gone; the counties cover those places.
const RATE = '0000000003';
const COUNTIES = Array.from({ length: 39 }, (_, i) => String(53001 + 2 * i));
export const WA_SERIES = Object.freeze({
  WA_state_unemployment: 'LASST530000000000003',
  WA_state_labor_force: 'LASST530000000000006',
  Seattle_unemployment: 'LAUMT534266000000003',
  ...Object.fromEntries(COUNTIES.map((fips) => [`County_${fips}_unemployment`, `LAUCN${fips}${RATE}`])),
});
const NAME_OF = new Map(Object.entries(WA_SERIES).map(([name, id]) => [id, name]));
// Without a key, BLS takes 25 series in one request.
const SERIES_PER_REQUEST = 25;

export function normalizeBlsSeries(seriesId, seriesName, dataPoints) {
  const fips = seriesId.match(/^LAUCN(\d{5})/)?.[1] ?? null;
  // M13 is the yearly average, not a month.
  return dataPoints.filter((point) => /^M(0[1-9]|1[0-2])$/.test(point.period)).map((point) => {
    const month = point.period.slice(1);
    // BLS prints "-" for a month it has no figure for.
    const value = statedNumber(point.value);
    return {
      signal_type: 'employment_metric',
      timestamp: toIsoTimestamp(`${point.year}-${month}-01`),
      spacetime: {
        region: fips ? `us_county_${fips}` : 'us_state_WA',
        jurisdiction: 'us_state_WA',
        area: seriesName.replace(/_/g, ' '),
        ...(fips ? { county_fips: fips } : {}),
      },
      provenance: {
        channel: 'bls_laus',
        source_system: 'bureau_of_labor_statistics',
        source_url: `https://data.bls.gov/timeseries/${seriesId}`,
      },
      payload: {
        external_id: `bls_${seriesId}_${point.year}_${month}`,
        series_id: seriesId,
        series_name: seriesName,
        year: point.year,
        month,
        value,
        period_name: point.periodName || null,
        // The newest month is preliminary and is corrected later.
        preliminary: (point.footnotes ?? []).some((note) => note?.code === 'P'),
      },
      not_stated_by_source: notStated({ value }),
    };
  });
}

export async function fetchBlsData(seriesIds, startYear, endYear, { httpPost = axios.post } = {}) {
  const body = {
    seriesid: seriesIds,
    startyear: startYear,
    endyear: endYear,
  };
  if (BLS_API_KEY) body.registrationkey = BLS_API_KEY;

  const response = await httpPost(BLS_API_BASE, body, {
    timeout: 30000,
    headers: { 'Content-Type': 'application/json' },
  });

  // BLS refuses with "200 OK", for instance past its daily limit.
  const { status, message, Results } = response.data ?? {};
  if (status !== 'REQUEST_SUCCEEDED' || !Array.isArray(Results?.series)) {
    throw new SourceFetchError('bls', `${status ?? 'no status'}: ${[].concat(message ?? []).join(' ') || 'no series in the answer'}`);
  }
  return Results.series;
}

// From 2023 to this year, every time: BLS corrects earlier months each spring.
export async function ingestBlsSignals({ startYear = '2023', endYear = String(new Date().getUTCFullYear()), httpPost, post = postSignalsToAtlas, apiBaseUrl } = {}) {
  const wanted = Object.values(WA_SERIES);
  const signals = [];
  const empty = [];
  for (let from = 0; from < wanted.length; from += SERIES_PER_REQUEST) {
    const ids = wanted.slice(from, from + SERIES_PER_REQUEST);
    const answered = new Map((await fetchBlsData(ids, startYear, endYear, { httpPost })).map((series) => [series.seriesID, series.data ?? []]));
    for (const id of ids) {
      const points = answered.get(id) ?? [];
      if (!points.length) empty.push(id);
      signals.push(...normalizeBlsSeries(id, NAME_OF.get(id), points));
    }
  }
  const receipt = await post({ sourceId: 'bls_laus', jurisdictionId: 'us_state_WA', moduleHint: 'employment', signals, apiBaseUrl });
  // What came back is stored. A series that returns nothing is a wrong number,
  // not an area without figures, so the run says so and counts as failed.
  if (empty.length) throw new SourceFetchError('bls', `no figures for ${empty.join(', ')}`);
  return { ...receipt, source_count: signals.length };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [, , startYear, endYear] = process.argv;
  const result = await ingestBlsSignals({ startYear, endYear });
  console.log(JSON.stringify({ ok: true, source: 'bls_laus', result }, null, 2));
}
