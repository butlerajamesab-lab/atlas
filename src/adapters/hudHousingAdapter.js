import axios from 'axios';
import dotenv from 'dotenv';
import { postSignalsToAtlas, toIsoTimestamp } from './ingestClient.js';
import { stated, statedNumber } from './notStated.js';
dotenv.config();

/**
 * HUD fair market rents: one record per county, every bedroom size, for the
 * fiscal year HUD's answer names.
 *
 * Corrected 2026-12-28. The pull kept only the studio rent, because HUD
 * spells the others "One-Bedroom" and the code looked for "One_Bedroom". It
 * also asked for no year and stored the answer as 2024, so the rents HUD
 * published for fiscal 2027 were filed under 2024.
 *
 * In areas HUD marks smallarea_status 1 (Seattle-Bellevue in Washington),
 * HUD publishes a rent for each ZIP code beside the county figure. HUD lists
 * the ZIP codes for the whole area, not county by county. They are
 * kept on the record of each county in it.
 */

const HUD_API_BASE = 'https://www.huduser.gov/hudapi/public';
const HUD_API_KEY = process.env.HUD_API_KEY || '';
const BEDROOMS = { fmr_0br: 'Efficiency', fmr_1br: 'One-Bedroom', fmr_2br: 'Two-Bedroom', fmr_3br: 'Three-Bedroom', fmr_4br: 'Four-Bedroom' };

// Every bedroom size, or an error. HUD states all five on every row, so a
// missing one means its field names changed, as they once did unnoticed.
function rents(row, where) {
  return Object.fromEntries(Object.entries(BEDROOMS).map(([field, printed]) => {
    const rent = statedNumber(row[printed]);
    if (rent === null) throw new Error(`hud_unexpected_response_shape: no ${printed} rent for ${where}`);
    return [field, rent];
  }));
}

export function normalizeHudFmr(county, { year, zipRows = null }) {
  const fips = stated(county.fips_code);
  if (!fips) throw new Error('hud_unexpected_response_shape: a county has no fips_code');
  const state = stated(county.statecode);
  const fiscalYear = Number(year);

  return {
    signal_type: 'housing_affordability',
    // HUD's fiscal year starts on October 1 of the year before.
    timestamp: toIsoTimestamp(`${fiscalYear - 1}-10-01`),
    spacetime: {
      region: `us_county_${fips}`,
      jurisdiction: state ? `us_state_${state}` : 'us_federal',
      county_name: stated(county.county_name),
      state,
    },
    provenance: {
      channel: 'hud_fmr',
      source_system: 'hud_user_api',
      source_url: 'https://www.huduser.gov/portal/datasets/fmr.html',
    },
    payload: {
      external_id: `hud_fmr_fy${fiscalYear}_${fips}`,
      county_name: stated(county.county_name),
      town_name: stated(county.town_name),
      metro_name: stated(county.metro_name),
      state,
      fips,
      fiscal_year: fiscalYear,
      ...rents(county, fips),
      fmr_percentile: statedNumber(county['FMR Percentile']),
      small_area_status: stated(county.smallarea_status),
      area_zip_rents: zipRows
        ? zipRows.map((row) => ({ zip_code: row.zip_code, ...rents(row, `${fips} ${row.zip_code}`) }))
        : null,
    },
  };
}

// The HUD FMR API addresses states by postal abbreviation
// (statedata/WA). The scheduler hands this adapter the FIPS code
// (STATE_FIPS, '53' for Washington), and statedata/53 answers
// HTTP 400 "Missing or invalid value in the query parameter(s)"
// even with a valid token — the pinned cause of the hud_housing
// failures verified live on 2026-10-31 (same token: /53 -> 400,
// /WA -> 200 with all 39 counties). Translate before requesting.
const STATE_ABBR_BY_FIPS = { '53': 'WA' };

export function resolveStateAbbr(stateCode) {
  const raw = String(stateCode || '').trim();
  if (/^[A-Za-z]{2}$/.test(raw)) return raw.toUpperCase();
  return STATE_ABBR_BY_FIPS[raw] || raw;
}

async function hudGet(path) {
  const url = `${HUD_API_BASE}/fmr/${path}`;
  try {
    const response = await axios.get(url, { timeout: 30000, headers: { Authorization: `Bearer ${HUD_API_KEY}` } });
    return response.data?.data ?? {};
  } catch (e) {
    // Surface HUD's own error body: axios's generic message ("Request
    // failed with status code 400") hid the parameter cause of this
    // stream's failures throughout the 2026-10-31 repair session.
    const status = e?.response?.status ?? null;
    const body = e?.response?.data;
    const detail = typeof body === 'string' ? body : body?.error || body?.detail || null;
    // The original error isn't attached: it carries the request, token included.
    throw new Error(
      `hud_request_failed url=${url}` +
      `${status ? ` status=${status}` : ''}` +
      `${detail ? ` detail=${String(detail).slice(0, 240)}` : ` ${e?.message ?? ''}`}`
    );
  }
}

// With no year in the request, HUD answers with the fiscal year in force and
// names it. The ZIP rents are asked for that same year.
export async function fetchHudFmr(stateCode = '53', { get = hudGet } = {}) {
  // The HUD User API rejects every request without a token (401), so say so
  // instead of sending one that can't work.
  if (get === hudGet && !HUD_API_KEY) {
    throw new Error('hud_credentials_missing: HUD_API_KEY is required for HUD FMR; no source request was attempted');
  }

  const data = await get(`statedata/${resolveStateAbbr(stateCode)}`);
  if (!Array.isArray(data.counties)) throw new Error('hud_unexpected_response_shape: expected a counties array');
  if (!/^20\d\d$/.test(String(data.year))) throw new Error('hud_unexpected_response_shape: the answer names no fiscal year');

  const signals = [];
  for (const county of data.counties) {
    let zipRows = null;
    if (String(county.smallarea_status) === '1') {
      const area = await get(`data/${county.fips_code}?year=${data.year}`);
      if (String(area.year) !== String(data.year) || !Array.isArray(area.basicdata)) {
        throw new Error(`hud_unexpected_response_shape: no ${data.year} ZIP code rents for ${county.fips_code}`);
      }
      // The row HUD calls "MSA level" repeats the county figure.
      zipRows = area.basicdata.filter((row) => /^\d{5}$/.test(String(row.zip_code)));
      if (!zipRows.length) throw new Error(`hud_unexpected_response_shape: no ZIP code rows for ${county.fips_code}`);
    }
    signals.push(normalizeHudFmr(county, { year: data.year, zipRows }));
  }
  return signals;
}

export async function ingestHudSignals({ stateCode = '53', apiBaseUrl } = {}) {
  const signals = await fetchHudFmr(stateCode);
  if (!signals.length) {
    return { accepted: true, status: 'source_empty', ingested_count: 0, note: 'HUD API returned an empty county array' };
  }
  return postSignalsToAtlas({
    sourceId: 'hud_fmr',
    jurisdictionId: `us_state_${resolveStateAbbr(stateCode)}`,
    moduleHint: 'housing',
    signals,
    apiBaseUrl,
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const stateCode = process.argv[2] || '53';
  console.log(`Fetching HUD Fair Market Rents for state ${stateCode}...`);
  const result = await ingestHudSignals({ stateCode });
  console.log(JSON.stringify({ ok: true, source: 'hud_fmr', stateCode, result }, null, 2));
}
