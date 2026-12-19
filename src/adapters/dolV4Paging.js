// Shared paging for the DOL Open Data API v4 (apiprod.dol.gov), used by the
// WHD and OSHA adapters when a run needs every row of a filtered set rather
// than the scheduled newest-100 draw.
//
// API facts this relies on (DOL API User Guide; verified against the live
// catalog 2026-11-01 and 2026-12-19):
//   - limit is at most 10,000 records per request, offset pages; the user guide
//     names a 5 MB cap, and the live gateway refuses a page over 6 MB with
//     HTTP 413 (2026-12-19), which the pager answers by halving the page;
//   - sort ("asc"/"desc") + sort_by (one field) order the rows;
//   - filter_object is a JSON string of {field, operator, value}
//     conditions (eq, neq, gt, lt, in, not_in, like), combinable under
//     {"and": [...]} / {"or": [...]};
//   - the key is the X-API-KEY QUERY parameter (the header is ignored).
// The gateway answers some requests with a bare 502 {"message": "Internal
// server error"} and the same request a few seconds later succeeds (seen
// 2026-12-19), so a 502/503/504 or a network error is retried with backoff.
// It also answers 429 in bursts, and once answered a WHD page that had
// succeeded with identical parameters an hour earlier (offset 320,000) with
// a 500 "There was a server error querying the dataset" (2026-12-19). The
// same 500 text comes back for a query DOL cannot run, such as an offset far
// past the end, so a 500 is retried too: a request that keeps failing is
// still thrown once the retries run out, never mapped to an empty page.
// Any other failure is thrown at once.

export const DOL_V4_MAX_LIMIT = 10000;

const RETRYABLE_STATUS = new Set([429, 500, 502, 503, 504]);

export function isRetryableDolError(error) {
  const status = error?.status ?? error?.response?.status ?? null;
  if (status === null) return true; // network error, no HTTP answer
  return RETRYABLE_STATUS.has(Number(status));
}

const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

// Read one v4 HTTP response into the payload the adapters parse. DOL answers
// a page past the last row with HTTP 204 No Content and an empty body (seen
// 2026-12-19: WHD offset 370,964 of 370,964 rows). That is the API's own
// "no rows here" answer, so it becomes an empty page ({ data: [] }). Any other
// empty or non-JSON body is passed through unchanged, and the adapters still
// refuse it as an unrecognised payload; an offset far past the end answers
// HTTP 500, which axios throws as an error, never an empty page.
export function readDolV4Response(response) {
  const body = response?.data;
  if (response?.status === 204 && (body === '' || body === null || body === undefined)) return { data: [] };
  return body;
}

// Run one page request with retries. fetchOnce() must throw on failure.
// Eight retries back off 2 s, 4 s, ... 256 s (about 8.5 minutes in all): the
// gateway's 429 throttle on 2026-12-19 outlasted five retries (62 s).
export async function withDolRetries(fetchOnce, { retries = 8, baseDelayMs = 2000, sleep = wait } = {}) {
  let attempt = 0;
  for (;;) {
    try {
      return await fetchOnce();
    } catch (error) {
      attempt += 1;
      if (attempt > retries || !isRetryableDolError(error)) throw error;
      await sleep(baseDelayMs * 2 ** (attempt - 1));
    }
  }
}

// Page through a filtered set. fetchPage({ limit, offset }) resolves to the
// record array of one page. The next offset is the previous offset plus the
// rows actually returned, and only an EMPTY page ends the run: a page may
// hold fewer rows than limit mid-set, and treating that short page as the end
// (or advancing by limit) would silently drop rows.
// DOL refuses a page over its payload cap with HTTP 413 ("exceeds the current
// maximum payload size of 6 MB", seen 2026-12-19 on a 10,000-row OSHA
// inspection page). On a 413 the page size is halved and the same offset is
// asked again; the smaller size is kept for the rest of the set, and each
// halving is reported to onShrink and listed in shrinks. A 413 at one row is
// thrown.
// With onRows(rows, { offset }) the rows are handed over page by page and not
// kept (a national draw is hundreds of thousands of rows); without it they
// are collected into records. pages: [{ offset, count, first, last }] keeps
// each page's first and last row so boundary values can be found either way.
// maxPages bounds an accidental unfiltered run; reaching it is an error,
// never a silent truncation.
export async function fetchAllDolPages(fetchPage, {
  pageSize = 5000, maxPages = 500, onRows = null, onPage = null, onShrink = null,
} = {}) {
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > DOL_V4_MAX_LIMIT) {
    throw new Error(`dol_v4_page_size_invalid: ${pageSize} (1..${DOL_V4_MAX_LIMIT})`);
  }
  const records = onRows ? null : [];
  const pages = [];
  const shrinks = [];
  let limit = pageSize;
  let offset = 0;
  let total = 0;
  for (;;) {
    if (pages.length >= maxPages) {
      throw new Error(`dol_v4_max_pages_reached: ${maxPages} pages without an empty page; refusing to truncate`);
    }
    let rows;
    try {
      rows = await fetchPage({ limit, offset });
    } catch (error) {
      const status = Number(error?.status ?? error?.response?.status);
      if (status === 413 && limit > 1) {
        const to = Math.ceil(limit / 2);
        shrinks.push({ offset, from: limit, to });
        if (onShrink) onShrink({ offset, from: limit, to });
        limit = to;
        continue;
      }
      throw error;
    }
    if (!Array.isArray(rows)) throw new Error(`dol_v4_page_not_array at offset ${offset}`);
    if (!rows.length) break;
    pages.push({ offset, count: rows.length, first: rows[0], last: rows[rows.length - 1] });
    if (onRows) await onRows(rows, { offset });
    else records.push(...rows);
    total += rows.length;
    if (onPage) onPage({ offset, count: rows.length, total });
    offset += rows.length;
  }
  return { records, pages, total, shrinks, page_size_final: limit };
}

// Values of `field` that sit on either side of a page boundary. When the
// sort key is not unique per row (WHD case_id), rows sharing a boundary
// value can be split across pages in an order the server does not promise
// to repeat, so those values are fetched again whole by the caller.
export function boundaryValues(pages, field) {
  const values = new Set();
  for (let p = 0; p < pages.length - 1; p += 1) {
    values.add(String(pages[p].last?.[field]));
    values.add(String(pages[p + 1].first?.[field]));
  }
  return [...values].sort();
}

// Every row for a list of values of a non-unique sort key, drawn in one
// filtered set (fetchKeysPage(values, { limit, offset }) filters on those
// values with `in`). One request per list instead of one per value: on
// 2026-12-19 a run that drew 74 boundary cases one by one was throttled (HTTP
// 429) until its retries ran out. Paged to an empty page like any set. If the
// rows fill more than one page, their order across pages is not promised, so
// the list is split in half and each half drawn again; a single value whose
// own rows fill more than one page throws rather than keep a partial set.
// Returns a Map of key value (as a string) -> rows, for the requested values
// only; a value with no rows is absent.
export async function fetchKeysWhole(fetchKeysPage, values, { field = 'key' } = {}) {
  const wanted = values.map((v) => String(v));
  if (!wanted.length) return new Map();
  const res = await fetchAllDolPages((p) => fetchKeysPage(wanted, p), { pageSize: DOL_V4_MAX_LIMIT, maxPages: 50 });
  if (res.pages.length > 1) {
    if (wanted.length === 1) {
      throw new Error(`dol_v4_key_spans_pages: ${field} ${wanted[0]} returned ${res.total} rows over ${res.pages.length} pages`);
    }
    const half = Math.ceil(wanted.length / 2);
    const a = await fetchKeysWhole(fetchKeysPage, wanted.slice(0, half), { field });
    const b = await fetchKeysWhole(fetchKeysPage, wanted.slice(half), { field });
    return new Map([...a, ...b]);
  }
  const keep = new Set(wanted);
  const byKey = new Map();
  for (const r of res.records) {
    const k = String(r[field]);
    if (!keep.has(k)) continue;
    if (!byKey.has(k)) byKey.set(k, []);
    byKey.get(k).push(r);
  }
  return byKey;
}

// Every row of a filtered set sorted by a key that is not unique per row
// (WHD case_id, OSHA citation activity_nr). The set is paged to an empty page
// (fetchAllDolPages); then the key values on page boundaries are drawn again
// whole, up to 100 per request (fetchKeysWhole), and their rows replace what
// the paged pass held for them.
// keep(row) picks the rows held; onRows/onPage pass through to the pager.
// Returns byKey (key value as a string -> rows), pages, total and boundary.
export async function fetchKeyedSet(fetchPage, fetchKeysPage, {
  field, pageSize = 5000, maxPages = 500, keep = () => true, onRows = null, onPage = null, onShrink = null,
} = {}) {
  if (!field) throw new Error('dol_v4_keyed_set_needs_field');
  const byKey = new Map();
  const res = await fetchAllDolPages(fetchPage, {
    pageSize,
    maxPages,
    onPage,
    onShrink,
    onRows: async (rows, ctx) => {
      if (onRows) await onRows(rows, ctx);
      for (const r of rows) {
        if (!keep(r)) continue;
        const k = String(r[field]);
        if (!byKey.has(k)) byKey.set(k, []);
        byKey.get(k).push(r);
      }
    },
  });
  const boundary = boundaryValues(res.pages, field);
  await redrawBoundary(fetchKeysPage, boundary, { field, keep, byKey });
  return { byKey, pages: res.pages, total: res.total, boundary, shrinks: res.shrinks };
}

// Draw boundary values again whole, up to batchSize per request, and replace
// their rows in byKey (a value with no kept rows is removed). onBatch, if
// given, hears { done, total, rows } after each request list.
export async function redrawBoundary(fetchKeysPage, boundary, { field, keep = () => true, byKey, batchSize = 100, onBatch = null }) {
  for (let i = 0; i < boundary.length; i += batchSize) {
    const values = boundary.slice(i, i + batchSize);
    const drawn = await fetchKeysWhole(fetchKeysPage, values, { field });
    let rows = 0;
    for (const v of values) {
      const kept = (drawn.get(String(v)) || []).filter(keep);
      rows += kept.length;
      if (kept.length) byKey.set(String(v), kept); else byKey.delete(String(v));
    }
    if (onBatch) onBatch({ done: i + values.length, total: boundary.length, rows });
  }
}

// Build a filter_object value. conditions: array of {field, operator, value};
// one condition is sent bare, several are wrapped in {join: [...]}.
export function dolFilter(conditions, join = 'and') {
  if (!Array.isArray(conditions) || !conditions.length) return null;
  if (conditions.length === 1) return conditions[0];
  return { [join]: conditions };
}
