// Guide regulation watch: flags federal regulations that touch a CFR part the Luminari guides cite.
//
// Deterministic. No LLM, no scores, no confidence field. It never edits a guide and never
// writes to a database: it returns flags, and a person opens the source before any guide changes.
// Matching compares CFR title + part only, because the Federal Register API lists amended CFR
// references at part level. A flag says which guide lines cite that part.

const FR_API = 'https://www.federalregister.gov/api/v1/documents.json';
const ECFR_VERSIONS = (title) => `https://www.ecfr.gov/api/versioner/v1/versions/title-${title}.json`;
const FR_FIELDS = ['document_number', 'title', 'type', 'cfr_references', 'effective_on', 'publication_date', 'html_url', 'agencies'];
export const FLAG_STATUS = 'NOT VERIFIED until opened';

export function partKey(title, part) {
  return `${Number(title)} CFR ${String(part).trim()}`;
}

export function indexWatchlist(watchlist) {
  const index = new Map();
  for (const entry of watchlist.entries || []) {
    index.set(partKey(entry.title, entry.part), entry);
  }
  return index;
}

// One Federal Register document -> the watch-list entries it touches (by CFR title + part).
export function matchFederalRegisterDocument(doc, index) {
  const seen = new Set();
  const matches = [];
  for (const ref of doc.cfr_references || []) {
    if (ref == null || ref.title == null || ref.part == null) continue;
    const key = partKey(ref.title, ref.part);
    if (seen.has(key) || !index.has(key)) continue;
    seen.add(key);
    const entry = index.get(key);
    matches.push({ cite: key, sections_cited_in_guides: entry.sections, guides: entry.guides.map((g) => g.file) });
  }
  return matches;
}

export function flagFromFederalRegister(doc, matches, pulledAt) {
  return {
    flag_id: `fr_${doc.document_number}`,
    source: 'federal_register',
    document_number: doc.document_number,
    title: doc.title,
    type: doc.type,
    publication_date: doc.publication_date,
    effective_on: doc.effective_on || null,
    source_url: doc.html_url || `https://www.federalregister.gov/d/${doc.document_number}`,
    cfr_parts: (doc.cfr_references || []).map((r) => partKey(r.title, r.part)),
    matches,
    status: FLAG_STATUS,
    pulled_at: pulledAt,
  };
}

// eCFR versioner rows (one per changed section) -> watch-list matches, grouped by part.
// `to` (YYYY-MM-DD) keeps the report inside its own date range: rows issued after it are left out.
export function matchEcfrVersions(versionsJson, index, { to } = {}) {
  const byPart = new Map();
  for (const v of versionsJson.content_versions || []) {
    if (v.type && v.type !== 'section') continue;
    if (to && v.issue_date && v.issue_date > to) continue;
    const key = partKey(v.title, v.part);
    if (!index.has(key)) continue;
    if (!byPart.has(key)) byPart.set(key, { cite: key, sections_changed: [], guides: index.get(key).guides.map((g) => g.file) });
    const row = byPart.get(key);
    row.sections_changed.push({ section: v.identifier, amendment_date: v.amendment_date, issue_date: v.issue_date, removed: Boolean(v.removed) });
  }
  return [...byPart.values()].sort((a, b) => a.cite.localeCompare(b.cite));
}

export function runFederalRegisterMatch(docs, watchlist, pulledAt) {
  const index = indexWatchlist(watchlist);
  const flags = [];
  for (const doc of docs) {
    const matches = matchFederalRegisterDocument(doc, index);
    if (matches.length) flags.push(flagFromFederalRegister(doc, matches, pulledAt));
  }
  return flags.sort((a, b) => a.document_number.localeCompare(b.document_number));
}

async function getJson(url, fetchImpl) {
  const res = await fetchImpl(url, { headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`fetch_failed ${res.status} ${url}`);
  return res.json();
}

// Pulls by publication-date range (the API caps one query at 2,000 results, so keep ranges short).
// RULE and PRORULE are the Federal Register API's own document-type codes (final and proposed regulations); kept as the API spells them.
export async function fetchFederalRegister({ from, to, types = ['RULE', 'PRORULE'], fetchImpl = fetch }) {
  const params = new URLSearchParams();
  params.set('per_page', '1000');
  params.set('order', 'oldest');
  params.set('conditions[publication_date][gte]', from);
  params.set('conditions[publication_date][lte]', to);
  for (const t of types) params.append('conditions[type][]', t);
  for (const f of FR_FIELDS) params.append('fields[]', f);
  let url = `${FR_API}?${params.toString()}`;
  const docs = [];
  while (url) {
    const page = await getJson(url, fetchImpl);
    docs.push(...(page.results || []));
    url = page.next_page_url || null;
  }
  return docs;
}

export async function fetchEcfrVersions({ title, since, until, fetchImpl = fetch }) {
  const upper = until ? `&issue_date%5Blte%5D=${encodeURIComponent(until)}` : '';
  return getJson(`${ECFR_VERSIONS(title)}?issue_date%5Bgte%5D=${encodeURIComponent(since)}${upper}`, fetchImpl);
}

export function renderWeeklyList({ from, to, frFlags, ecfrMatches, pulledAt }) {
  const lines = [`# Guide regulation watch: ${from} to ${to}`, '', `Pulled ${pulledAt}. Every line is ${FLAG_STATUS}: open the source before changing any guide.`, ''];
  lines.push('## Federal Register', '');
  if (!frFlags.length) lines.push('No final or proposed regulation in this range touches a CFR part the guides cite.', '');
  for (const f of frFlags) {
    lines.push(`- **${f.document_number}** (${f.type}, published ${f.publication_date}${f.effective_on ? `, effective ${f.effective_on}` : ''}): ${f.title}. ${f.source_url}`);
    for (const m of f.matches) lines.push(`  - ${m.cite}: cited in ${m.guides.length} guide(s): ${m.guides.join('; ')}`);
  }
  lines.push('', '## eCFR section changes', '');
  if (!ecfrMatches.length) lines.push('No watched part changed in this range.');
  for (const m of ecfrMatches) {
    lines.push(`- **${m.cite}**: ${m.sections_changed.map((s) => `${s.section} (${s.amendment_date}${s.removed ? ', removed' : ''})`).join(', ')}`);
    lines.push(`  - guides: ${m.guides.join('; ')}`);
  }
  return lines.join('\n') + '\n';
}
