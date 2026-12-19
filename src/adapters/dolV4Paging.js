// Shared paging for the DOL Open Data API v4 (apiprod.dol.gov), used by the
// WHD and OSHA adapters when a run needs every row of a filtered set rather
// than the scheduled newest-100 draw.
//
// API facts this relies on (DOL API User Guide; verified against the live
// catalog 2026-11-01 and 2026-12-19):
//   - limit is at most 10,000 records or 5 MB per request, offset pages;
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
export async function withDolRetries(fetchOnce, { retries = 5, baseDelayMs = 2000, sleep = wait } = {}) {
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
// rows actually returned, and only an EMPTY page ends the run: the 5 MB cap
// can return fewer rows than limit mid-set, and treating that short page as
// the end (or advancing by limit) would silently drop rows.
// With onRows(rows, { offset }) the rows are handed over page by page and not
// kept (a national draw is hundreds of thousands of rows); without it they
// are collected into records. pages: [{ offset, count, first, last }] keeps
// each page's first and last row so boundary values can be found either way.
// maxPages bounds an accidental unfiltered run; reaching it is an error,
// never a silent truncation.
export async function fetchAllDolPages(fetchPage, { pageSize = 5000, maxPages = 500, onRows = null, onPage = null } = {}) {
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > DOL_V4_MAX_LIMIT) {
    throw new Error(`dol_v4_page_size_invalid: ${pageSize} (1..${DOL_V4_MAX_LIMIT})`);
  }
  const records = onRows ? null : [];
  const pages = [];
  let offset = 0;
  let total = 0;
  for (let page = 0; ; page += 1) {
    if (page >= maxPages) {
      throw new Error(`dol_v4_max_pages_reached: ${maxPages} pages without an empty page; refusing to truncate`);
    }
    const rows = await fetchPage({ limit: pageSize, offset });
    if (!Array.isArray(rows)) throw new Error(`dol_v4_page_not_array at offset ${offset}`);
    if (!rows.length) break;
    pages.push({ offset, count: rows.length, first: rows[0], last: rows[rows.length - 1] });
    if (onRows) await onRows(rows, { offset });
    else records.push(...rows);
    total += rows.length;
    if (onPage) onPage({ offset, count: rows.length, total });
    offset += rows.length;
  }
  return { records, pages, total };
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

// Every row for ONE value of a non-unique sort key, drawn on its own
// (fetchKeyPage(value, { limit, offset }) filters on that value). Paged to an
// empty page like any set. If that one value's rows fill more than one page,
// their order across pages is not promised either, so this throws rather
// than keep a set that may be partial.
export async function fetchKeyWhole(fetchKeyPage, value, { field = 'key' } = {}) {
  const one = await fetchAllDolPages((p) => fetchKeyPage(value, p), { pageSize: DOL_V4_MAX_LIMIT, maxPages: 50 });
  if (one.pages.length > 1) {
    throw new Error(`dol_v4_key_spans_pages: ${field} ${value} returned ${one.total} rows over ${one.pages.length} pages`);
  }
  return one.records;
}

// Every row of a filtered set sorted by a key that is not unique per row
// (WHD case_id, OSHA citation activity_nr). The set is paged to an empty page
// (fetchAllDolPages); then each key value on a page boundary is drawn again
// whole (fetchKeyWhole) and its rows replace what the paged pass held for it.
// keep(row) picks the rows held; onRows/onPage pass through to the pager.
// Returns byKey (key value as a string -> rows), pages, total and boundary.
export async function fetchKeyedSet(fetchPage, fetchKeyPage, {
  field, pageSize = 5000, maxPages = 500, keep = () => true, onRows = null, onPage = null,
} = {}) {
  if (!field) throw new Error('dol_v4_keyed_set_needs_field');
  const byKey = new Map();
  const hold = (k, rows) => { if (rows.length) byKey.set(k, rows); else byKey.delete(k); };
  const res = await fetchAllDolPages(fetchPage, {
    pageSize,
    maxPages,
    onPage,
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
  for (const value of boundary) {
    hold(value, (await fetchKeyWhole(fetchKeyPage, value, { field })).filter(keep));
  }
  return { byKey, pages: res.pages, total: res.total, boundary };
}

// Build a filter_object value. conditions: array of {field, operator, value};
// one condition is sent bare, several are wrapped in {join: [...]}.
export function dolFilter(conditions, join = 'and') {
  if (!Array.isArray(conditions) || !conditions.length) return null;
  if (conditions.length === 1) return conditions[0];
  return { [join]: conditions };
}
